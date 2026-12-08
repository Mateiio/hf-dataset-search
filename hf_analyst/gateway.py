"""The model gateway: the one place that decides which model answers a question.

A route is an ordered list of models plus a rule for moving down the list:

- fallback (every route): a model that can't be used here is skipped, with the
  reason recorded (no API key, a model id the API doesn't know, Ollama not
  running or the model not pulled). A run that ends in an API error (outage,
  overload, rate limit) is followed by a run on the next model.
- cascade (routes marked cascade): a run that ends WITHOUT an answer (no
  final_answer, step limit) is also followed by a run on the next model. Use it
  to try a cheap or free model first and escalate only when it fails.

A run the user stopped is never retried. Every attempt is its own run folder,
and each run.json gets a "gateway" entry: the route, the attempt number and
every attempt so far with its outcome, so a result always says which model made
it and why that model was picked.

Routes are named in ROUTES, or written out: "claude-opus-5-5>claude-sonnet-5-5"
(fallback) or "cascade:ollama:gpt-oss:20b>claude-sonnet-5-5".

Secrets: load_env() reads KEY=value lines from a .env file at the repo root
(git ignores .env) into the environment, without overriding variables that are
already set. Put ANTHROPIC_API_KEY there; never in code or in a tracked file.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from hf_analyst import config, local

ROUTES: dict[str, tuple[list[str], bool]] = {
    # name: (models in order, cascade)
    "claude": (["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"], False),
    "cheap-first": (["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"], True),
    "free-first": (["ollama:gpt-oss:20b", "claude-sonnet-5-5", "claude-opus-5-5"], True),
}

API_ERROR = "API error"            # how agent.ask marks a run that an API error ended


@dataclass
class Route:
    name: str
    models: list[str]
    cascade: bool = False
    skipped: dict = field(default_factory=dict)     # model -> why it can't be used here


def parse(spec: str) -> Route:
    """A Route from a name in ROUTES or a written-out list (see the module doc)."""
    spec = spec.strip()
    if spec in ROUTES:
        models, cascade = ROUTES[spec]
        return Route(spec, list(models), cascade)
    cascade = spec.startswith("cascade:")
    body = spec.removeprefix("cascade:")
    models = []
    for m in (x.strip() for x in body.split(">")):
        if m and m not in models:
            models.append(m)
    if not models:
        raise ValueError(f"route {spec!r} names no model. Known routes: {', '.join(ROUTES)}")
    return Route(spec, models, cascade)


def load_env(path: Path | None = None) -> list[str]:
    """Read KEY=value lines from .env into os.environ (existing values win).
    Returns the names it set, never the values."""
    path = path or config.ROOT / ".env"
    if not path.exists():
        return []
    set_now = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.removeprefix("export ").split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            set_now.append(key)
    return set_now


def _claude_client(model: str):
    from hf_analyst.agent import claude_client
    return claude_client(model)


def prepare(route: Route, claude_client: Callable = _claude_client,
            local_problem: Callable = local.problem) -> dict:
    """Check every model on the route once (no tokens used). Returns a client
    for each usable Claude model and None for each usable local one; unusable
    models go into route.skipped with the reason. Raises SystemExit only when
    no model on the route can be used."""
    from hf_analyst.agent import SetupError
    clients = {}
    for m in route.models:
        if local.is_local(m):
            why = local_problem(m)
            if why:
                route.skipped[m] = why
            else:
                clients[m] = None
            continue
        try:
            clients[m] = claude_client(m)
        except SetupError as e:
            route.skipped[m] = str(e)
    if not clients:
        raise SystemExit("No model on the route can be used here:\n"
                         + "\n".join(f"- {m}: {why}" for m, why in route.skipped.items()))
    return clients


def _next_step(stop: str, cascade: bool) -> bool:
    """After a run that ended with `stop`, should the next model try?"""
    if stop == config.ANSWERED or stop == config.STOPPED:
        return False
    if stop.startswith(API_ERROR):
        return True                                     # fallback
    return cascade                                      # no answer: escalate if cascading


def _stamp(run, route: Route, attempts: list) -> None:
    """Add the gateway entry to the run's run.json."""
    p = run.dir / "run.json"
    if not p.exists():
        return
    info = json.loads(p.read_text(encoding="utf-8"))
    info["gateway"] = {"route": route.name, "cascade": route.cascade,
                       "attempt": sum(1 for a in attempts if "run_dir" in a),
                       "attempts": attempts}
    p.write_text(json.dumps(info, indent=2), encoding="utf-8")


def ask(question: str, route: Route, clients: dict, ask_fn: Callable | None = None,
        **kw):
    """Answer one question along the route. Returns (last run, attempts).
    `kw` goes to agent.ask (effort, max_steps, runs_dir, search, batch_id, ...)."""
    if ask_fn is None:
        from hf_analyst.agent import ask as ask_fn
    attempts = [{"model": m, "outcome": "skipped", "why": why}
                for m, why in route.skipped.items()]
    run = None
    for m in route.models:
        if m not in clients:
            continue
        run = ask_fn(question, model=m, client=clients[m], **kw)
        attempts.append({"model": m, "run_dir": run.dir.name, "outcome": run.stop})
        _stamp(run, route, attempts)
        if not _next_step(run.stop, route.cascade):
            break
        if not kw.get("quiet"):
            print(f"\n[gateway] {m} ended with: {run.stop}. Trying the next model.",
                  flush=True)
    return run, attempts


def describe(route: Route) -> str:
    """A few lines saying what the route will do, for the start of a run."""
    rule = "cascade (no answer or API error -> next)" if route.cascade else \
           "fallback (API error -> next)"
    lines = [f"Route {route.name}: {' > '.join(route.models)}, {rule}"]
    lines += [f"  skipped {m}: {why}" for m, why in route.skipped.items()]
    return "\n".join(lines)
