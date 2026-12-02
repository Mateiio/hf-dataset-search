"""The agent loop: Claude plus the five tools, until it calls final_answer.

The loop is the Anthropic SDK's tool runner. Claude decides which tool to call
next; the runner calls it here and sends the result back. The loop stops when
Claude calls final_answer with an answer that passes its checks, when Claude
stops calling tools, or after `max_steps` model turns.

Settings used on every request:

- adaptive thinking (Claude decides how much to think), with summaries of its
  reasoning kept in transcript.jsonl
- effort from config.EFFORT, "high" by default
- prompt caching, so each turn re-reads the earlier ones from the cache
- server-side refusal fallbacks ("default"): if the model declines a request
  for policy reasons, the API retries it on a fallback model in the same call
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import anthropic

from answer import config, report
from answer.fetch import normalize_id
from answer.prompt import SYSTEM
from answer.tools import Search, check_final, make_tools

FALLBACK_BETA = "server-side-fallback-2026-07-01"


def _slug(text: str, words: int = 6) -> str:
    w = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(w[:words]) or "question"


@dataclass
class Run:
    question: str
    dir: Path
    model: str = config.MODEL
    effort: str = config.EFFORT
    max_steps: int = config.MAX_STEPS
    confirm: bool = False
    quiet: bool = False
    started: float = field(default_factory=time.time)
    search_engine: str = ""
    loaded: list = field(default_factory=list)      # (dataset id, file name, bytes)
    scripts: list = field(default_factory=list)     # sandbox.Result, in order
    outputs: list = field(default_factory=list)     # printed output of scripts that ran
    final: dict | None = None
    stop: str = ""
    tool_calls: int = 0
    usage: dict = field(default_factory=lambda: {
        "input": 0, "output": 0, "cache_write": 0, "cache_read": 0, "requests": 0})

    @classmethod
    def create(cls, question: str, runs_dir: Path = config.RUNS, **kw) -> "Run":
        stamp = time.strftime("%Y%m%d-%H%M%S")
        d = Path(runs_dir) / f"{stamp}-{_slug(question)}"
        d.mkdir(parents=True, exist_ok=False)
        (d / "question.txt").write_text(question + "\n", encoding="utf-8")
        return cls(question=question, dir=d, **kw)

    def log(self, kind: str, **data) -> None:
        entry = {"t": round(time.time() - self.started, 2), "kind": kind, **data}
        with open(self.dir / "transcript.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    def echo(self, text: str) -> None:
        if not self.quiet:
            print(f"  {text}", flush=True)

    def approve(self, code: str, step: int) -> bool:
        print(f"\n---- step {step}: the model wants to run this script ----\n{code}\n"
              "-------------------------------------------------------")
        return input("Run it? [y/N] ").strip().lower() in ("y", "yes")

    def count(self, message) -> None:
        u = message.usage
        self.usage["requests"] += 1
        self.usage["input"] += u.input_tokens or 0
        self.usage["output"] += u.output_tokens or 0
        self.usage["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
        self.usage["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0

    def cost(self) -> float | None:
        p = config.PRICES.get(self.model)
        if p is None:
            return None
        u = self.usage
        return round((u["input"] * p[0] + u["output"] * p[1] + u["cache_write"] * p[2]
                      + u["cache_read"] * p[3]) / 1e6, 4)


def final_record(inp: dict) -> dict:
    """A final_answer call's input, cleaned, as kept in run.final."""
    return {"answer": (inp.get("answer") or "").strip(),
            "can_answer": inp.get("can_answer", ""),
            "datasets": [normalize_id(d) for d in inp.get("datasets") or []],
            "figures": list(inp.get("figures") or []),
            "caveats": list(inp.get("caveats") or [])}


def _blocks_for_log(message) -> list:
    out = []
    for b in message.content:
        if b.type == "text":
            out.append({"type": "text", "text": b.text})
        elif b.type == "thinking":
            out.append({"type": "thinking", "summary": b.thinking})
        elif b.type == "tool_use":
            out.append({"type": "tool_use", "name": b.name, "input": b.input})
        else:
            out.append({"type": b.type})
    return out


def ask(question: str, *, model: str = config.MODEL, effort: str = config.EFFORT,
        max_steps: int = config.MAX_STEPS, confirm: bool = False, quiet: bool = False,
        runs_dir: Path = config.RUNS, client: anthropic.Anthropic | None = None,
        search: Search | None = None) -> Run:
    """Answer one question. Returns the Run; its folder holds answer.md."""
    run = Run.create(question, runs_dir, model=model, effort=effort,
                     max_steps=max_steps, confirm=confirm, quiet=quiet)
    search = search or Search()
    run.search_engine = search.engine
    tools = make_tools(run, search)
    system = SYSTEM.format(n_datasets=len(search.records), today=date.today().isoformat(),
                           max_steps=max_steps)
    run.log("start", question=question, model=model, effort=effort,
            max_steps=max_steps, search_engine=search.engine)
    run.echo(f"run folder: {run.dir}")

    client = client or anthropic.Anthropic()
    runner = client.beta.messages.tool_runner(
        model=model,
        max_tokens=config.MAX_TOKENS,
        system=system,
        tools=tools,
        messages=[{"role": "user", "content": question}],
        thinking={"type": "adaptive", "display": "summarized"},
        output_config={"effort": effort},
        cache_control={"type": "ephemeral"},
        betas=[FALLBACK_BETA],
        fallbacks="default",
        max_iterations=max_steps,
    )
    last_text = ""
    try:
        for message in runner:
            run.count(message)
            run.log("model", stop_reason=message.stop_reason, model=message.model,
                    content=_blocks_for_log(message))
            if run.final is not None:
                # final_answer was called alongside other tools in the previous
                # turn and recorded the answer when the runner ran it.
                run.stop = "answered"
                break
            calls = [b for b in message.content if b.type == "tool_use"]
            run.tool_calls += len(calls)
            texts = [b.text for b in message.content if b.type == "text" and b.text.strip()]
            if texts:
                last_text = texts[-1]
            if message.stop_reason == "refusal":
                details = getattr(message, "stop_details", None)
                run.stop = "the model declined to continue" + (
                    f" ({details.category})" if details and details.category else "")
                break
            if [b.name for b in calls] == ["final_answer"]:
                inp = dict(calls[0].input)
                if not check_final(run, inp.get("answer", ""), inp.get("datasets", []),
                                   inp.get("figures") or []):
                    run.final = final_record(inp)
                    run.stop = "answered"
                    break
                # Otherwise the runner calls final_answer, whose error tells the
                # model what to fix, and the loop goes on.
            if message.stop_reason == "max_tokens":
                run.echo("a model turn hit the output limit; continuing")
            if not calls:
                run.stop = "the model stopped without calling final_answer"
                break
        else:
            if run.final is not None:
                run.stop = "answered"
            else:
                run.stop = run.stop or f"step limit reached ({max_steps} model turns)"
    except anthropic.APIError as e:
        run.stop = f"API error: {type(e).__name__}: {getattr(e, 'message', e)}"
        run.log("error", error=run.stop)
    if run.final is None and last_text and "without calling final_answer" in run.stop:
        run.final = {"answer": last_text.strip(), "can_answer": "", "datasets": [],
                     "figures": [], "caveats": []}
    run.log("end", stop=run.stop, usage=run.usage, est_cost_usd=run.cost())
    report.write(run)
    return run
