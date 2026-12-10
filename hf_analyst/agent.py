"""The agent loop: a model plus the six tools, until it calls final_answer.

With Claude, the loop is the Anthropic SDK's tool runner. Claude decides which
tool to call next; the runner calls it here and sends the result back. The
loop stops when Claude calls final_answer with an answer that passes its
checks, or after `max_steps` model turns. If Claude stops calling tools before
final_answer, it is reminded once to finish with final_answer (the same
reminder local models get), and the run ends if it stops again.

A model named "ollama:<name>" runs on this computer instead, through the loop
in hf_analyst/local.py, with the same tools, run folder and report.

`ask(listener=...)` hands every transcript entry to a function as it is
written, which is how the web page (hf_analyst/web.py) shows a run live. Setting
`run.stop_requested` ends a run after the current step.

Settings used on every Claude request:

- adaptive thinking (Claude decides how much to think), with summaries of its
  reasoning kept in transcript.jsonl
- effort from config.EFFORT, "high" by default
- prompt caching, so each turn re-reads the earlier ones from the cache
- server-side refusal fallbacks ("default"): if the model declines a request
  for policy reasons, the API retries it on a fallback model in the same call
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

import anthropic

from hf_analyst import config, local, report
from hf_analyst.prompt import NO_IMAGES, SEES_IMAGES, SYSTEM
from hf_analyst.tools import Search, check_final, final_record, make_tools

FALLBACK_BETA = "server-side-fallback-2026-07-01"


def _slug(text: str, words: int = 6) -> str:
    w = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(w[:words]) or "question"


def model_tag(model: str) -> str:
    """A short model name for folder names: opus-5-5, gpt-oss-20b."""
    name = local.local_name(model) if local.is_local(model) else model.removeprefix("claude-")
    return _slug(name, words=4)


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
    reminders: int = 0                              # times told to call final_answer
    usage: dict = field(default_factory=lambda: {
        "input": 0, "output": 0, "cache_write": 0, "cache_read": 0, "requests": 0})
    # Called as listener(run, entry) after each transcript entry is written.
    listener: Callable | None = field(default=None, repr=False)
    stop_requested: bool = False                    # set from another thread to stop
    batch_id: str = ""                              # runs started by one --batch command
    repeat: int = 0                                 # 1..N with --repeat N, else 0

    @classmethod
    def create(cls, question: str, runs_dir: Path = config.RUNS, **kw) -> "Run":
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base = f"{stamp}-{_slug(question)}-{model_tag(kw.get('model', config.MODEL))}"
        d, n = Path(runs_dir) / base, 1
        while d.exists():                           # same question and model, same second
            n += 1
            d = Path(runs_dir) / f"{base}-{n}"
        d.mkdir(parents=True)
        (d / "question.txt").write_text(question + "\n", encoding="utf-8")
        return cls(question=question, dir=d, **kw)

    def log(self, kind: str, **data) -> None:
        entry = {"t": round(time.time() - self.started, 2), "kind": kind, **data}
        with open(self.dir / "transcript.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
        if self.listener is not None:
            try:
                self.listener(self, entry)
            except Exception as e:                  # noqa: BLE001 - never stop a run
                self.echo(f"(the listener failed: {type(e).__name__}: {e})")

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
        if local.is_local(self.model):
            return 0.0
        p = config.PRICES.get(self.model)
        if p is None:
            return None
        u = self.usage
        return round((u["input"] * p[0] + u["output"] * p[1] + u["cache_write"] * p[2]
                      + u["cache_read"] * p[3]) / 1e6, 4)


class SetupError(RuntimeError):
    """A model can't be used yet; the message says what to do."""


def new_client() -> anthropic.Anthropic:
    """An Anthropic client. A key that is not scoped to a workspace needs the
    workspace id with every request: set ANTHROPIC_WORKSPACE_ID (in .env) and
    it is sent as the anthropic-workspace-id header."""
    workspace = os.environ.get("ANTHROPIC_WORKSPACE_ID", "").strip()
    if workspace:
        return anthropic.Anthropic(default_headers={"anthropic-workspace-id": workspace})
    return anthropic.Anthropic()


def claude_client(model: str) -> anthropic.Anthropic:
    """An Anthropic client, checked against the API: the key and the model
    name (no tokens are used). Raises SetupError saying what to fix."""
    try:
        client = new_client()
        client.models.retrieve(model)
        return client
    except anthropic.AuthenticationError:
        raise SetupError("The Anthropic API rejected the key. Set ANTHROPIC_API_KEY "
                         "to a key from https://console.anthropic.com and try again.")
    except anthropic.NotFoundError:
        raise SetupError(f"The API does not know the model {model!r}. Use a current "
                         "model id, such as claude-opus-5-5.")
    except anthropic.APIConnectionError:
        raise SetupError("Could not reach the Anthropic API. Check the internet "
                         "connection.")
    except anthropic.APIStatusError as e:
        hint = (" Set ANTHROPIC_WORKSPACE_ID in .env to the key's workspace id "
                "(wrkspc_..., from the Anthropic Console)."
                if "workspace" in str(e.message) and not os.environ.get("ANTHROPIC_WORKSPACE_ID") else "")
        raise SetupError(f"The Anthropic API answered with an error: {e.status_code} "
                         f"{e.message}{hint}")
    except TypeError:                                # the SDK found no key at all
        raise SetupError("No Anthropic API key found. Set ANTHROPIC_API_KEY to a key from "
                         "https://console.anthropic.com in the window that starts this, "
                         "or use a free model.")
    except Exception as e:                           # noqa: BLE001
        raise SetupError(f"Could not set up the Anthropic client ({e}). Set "
                         "ANTHROPIC_API_KEY to a key from https://console.anthropic.com.")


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
        search: Search | None = None, listener: Callable | None = None,
        batch_id: str = "", repeat: int = 0) -> Run:
    """Answer one question. Returns the Run; its folder holds answer.md.

    `model` is a Claude model id, or "ollama:<name>" for a free model that
    runs on this computer (then `client` is not used). `listener(run, entry)`
    is called with each transcript entry as it is written."""
    run = Run.create(question, runs_dir, model=model, effort=effort,
                     max_steps=max_steps, confirm=confirm, quiet=quiet,
                     listener=listener, batch_id=batch_id, repeat=repeat)
    search = search or Search()
    run.search_engine = search.engine
    tools = make_tools(run, search)
    on_this_computer = local.is_local(model)
    system = SYSTEM.format(n_datasets=len(search.records), today=date.today().isoformat(),
                           max_steps=max_steps,
                           image_note=NO_IMAGES if on_this_computer else SEES_IMAGES)
    run.log("start", question=question, model=model, effort=effort,
            max_steps=max_steps, search_engine=search.engine, run_dir=run.dir.name)
    run.echo(f"run folder: {run.dir}")

    if on_this_computer:
        last_text = local.run_loop(run, tools, system, question, max_steps)
    else:
        last_text = _claude_loop(run, tools, system, question, client or new_client())
    if run.final is None and last_text and run.stop == config.NO_FINAL_ANSWER:
        # Keep what the model last wrote, so the report shows something.
        run.final = final_record(run, {"answer": last_text})
    run.log("end", stop=run.stop, usage=run.usage, est_cost_usd=run.cost())
    report.write(run)
    return run


def _claude_loop(run: Run, tools: list, system: str, question: str,
                 client: anthropic.Anthropic) -> str:
    """Drive one run with Claude. Returns the last text Claude wrote.

    The SDK runner ends as soon as Claude replies without a tool call. If that
    happens before final_answer, the conversation so far plus one reminder
    goes to a new runner, with the model turns that are left."""
    messages: list = [{"role": "user", "content": question}]
    last_text = ""
    turns = 0
    try:
        while True:
            runner = client.beta.messages.tool_runner(
                model=run.model,
                max_tokens=config.MAX_TOKENS,
                system=system,
                tools=tools,
                messages=list(messages),
                thinking={"type": "adaptive", "display": "summarized"},
                output_config={"effort": run.effort},
                cache_control={"type": "ephemeral"},
                betas=[FALLBACK_BETA],
                fallbacks="default",
                max_iterations=run.max_steps - turns,
            )
            run.stop = ""
            for message in runner:
                turns += 1
                run.count(message)
                run.log("model", stop_reason=message.stop_reason, model=message.model,
                        content=_blocks_for_log(message))
                if run.final is not None:
                    # final_answer was called alongside other tools in the previous
                    # turn and recorded the answer when the runner ran it.
                    run.stop = config.ANSWERED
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
                        run.final = final_record(run, inp)
                        run.log("tool", name="final_answer", input=inp, result="recorded")
                        run.stop = config.ANSWERED
                        break
                    # Otherwise the runner calls final_answer, whose error tells the
                    # model what to fix, and the loop goes on.
                if run.stop_requested:
                    # Leaving the loop here means this turn's tool calls never run.
                    run.stop = config.STOPPED
                    break
                if message.stop_reason == "max_tokens":
                    run.echo("a model turn hit the output limit; continuing")
                messages.append(message.to_param())
                if not calls:
                    run.stop = config.NO_FINAL_ANSWER
                    break
                # The runner runs the tools once and caches the result, so asking
                # for it here does not run them twice. Kept for a reminder.
                results = runner.generate_tool_call_response()
                if results is not None:
                    messages.append(results)
            else:
                if run.final is not None:
                    run.stop = config.ANSWERED
                elif turns >= run.max_steps:
                    run.stop = config.STEP_LIMIT.format(run.max_steps)
                else:                        # the runner ended without a reply
                    run.stop = config.NO_FINAL_ANSWER
            if (run.stop == config.NO_FINAL_ANSWER and run.reminders < local.REMINDERS
                    and turns < run.max_steps):
                run.reminders += 1
                run.log("reminder", text=local.REMINDER)
                run.echo("the model stopped without final_answer; reminding it")
                messages.append({"role": "user", "content": local.REMINDER})
                continue
            break
    except anthropic.APIError as e:
        run.stop = f"API error: {type(e).__name__}: {getattr(e, 'message', e)}"
        run.log("error", error=run.stop)
    return last_text
