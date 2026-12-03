"""The same agent on a free model that runs on this computer, through Ollama.

    ollama pull gpt-oss:20b                       # about 14 GB, fits a 16 GB GPU
    python -m answer --model ollama:gpt-oss:20b "..."

The tools, run folder and report are the same as with Claude; the loop is
different. It talks to Ollama's own /api/chat endpoint, which takes tool
definitions and returns tool calls for models that support them.

Differences from the Claude loop:

- The model doesn't see its figures (most local models can't read images), so
  run_python's result names each figure instead of showing it, and the system
  prompt asks the model to print the numbers a figure shows.
- If the model stops without calling final_answer, it is reminded once to
  finish with final_answer. The report counts reminders.
- No prompt caching or refusal fallbacks; Ollama keeps its own cache.
- Cost is zero; time depends on the GPU.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from anthropic.lib.tools import ToolError

from answer import config
from hf_search.paths import OLLAMA_HOST

PREFIX = "ollama:"
CONTEXT = int(os.environ.get("ANSWER_OLLAMA_CTX", "32768"))   # tokens; Ollama's default is too small
TIMEOUT_S = 1800                                             # one model turn on a slow machine
REMINDERS = 1                                                # times the model is told to finish
REMINDER = ("You stopped without calling final_answer. Use the tools if you need "
            "more, and finish by calling final_answer.")
# WSL stops a Linux distro soon after its last Windows-started process ends,
# and Ollama inside it stops too, even when it runs as a service.
WSL_HINT = ("If Ollama runs in WSL, keep an Ubuntu window open while the agent "
            "runs: WSL stops when idle, and Ollama with it.")


# Chat-template tokens that a model sometimes writes out when it loses track
# of whose turn it is, such as "<|im_start|>". Text from there on is noise.
_CONTROL = re.compile(r"<\|[a-z_]+\|>")


def clean(text: str) -> str:
    """A model's text up to the first chat-template token, stripped."""
    m = _CONTROL.search(text or "")
    return (text[:m.start()] if m else text or "").strip()


def is_local(model: str) -> bool:
    return model.startswith(PREFIX)


def local_name(model: str) -> str:
    return model[len(PREFIX):]


def _get(path: str) -> dict:
    with urllib.request.urlopen(f"{OLLAMA_HOST}{path}", timeout=10) as r:
        return json.loads(r.read())


def _post(path: str, payload: dict, timeout: float) -> dict:
    req = urllib.request.Request(f"{OLLAMA_HOST}{path}", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def capabilities(name: str) -> list | None:
    """What Ollama says the model can do ("tools", "thinking", ...), or None if
    this Ollama version doesn't say."""
    try:
        return _post("/api/show", {"model": name}, timeout=30).get("capabilities")
    except Exception:                                   # noqa: BLE001
        return None


def tool_models() -> list[str] | None:
    """The models this Ollama has that can call tools, by name, or None if
    Ollama isn't running. Embedding models such as bge-m3 are left out."""
    try:
        names = sorted(m["name"] for m in _get("/api/tags").get("models", []))
    except Exception:                                   # noqa: BLE001
        return None
    out = []
    for name in names:
        caps = capabilities(name)
        if caps is None or "tools" in caps:
            out.append(name.removesuffix(":latest"))
    return out


def problem(model: str) -> str | None:
    """Why this model can't run here, or None if it can."""
    name = local_name(model)
    try:
        have = [m["name"] for m in _get("/api/tags").get("models", [])]
    except Exception:                                   # noqa: BLE001
        return (f"Ollama isn't running at {OLLAMA_HOST}. Start the Ollama app "
                f"(or run `ollama serve`) and try again. {WSL_HINT}")
    if name not in have and f"{name}:latest" not in have:
        return f"Ollama doesn't have {name} yet. Download it with:  ollama pull {name}"
    caps = capabilities(name)
    if caps is not None and "tools" not in caps:
        return (f"{name} can't call tools, so it can't run the agent. Use a model "
                "that can, such as gpt-oss:20b or qwen3:14b.")
    return None


def chat(model: str, messages: list, tools: list, think=None) -> dict:
    payload = {"model": model, "messages": messages, "tools": tools, "stream": False,
               "options": {"num_ctx": CONTEXT}}
    if think is not None:
        payload["think"] = think
    return _post("/api/chat", payload, timeout=TIMEOUT_S)


def _plain(schema):
    """A JSON schema without the parts that small models and older Ollama
    versions trip on: titles, and `anyOf [X, null]` for optional arguments."""
    if isinstance(schema, list):
        return [_plain(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    out = {}
    for k, v in schema.items():
        if k == "title":
            continue
        if k == "properties" and isinstance(v, dict):
            out[k] = {name: _plain(p) for name, p in v.items()}
        else:
            out[k] = _plain(v)
    options = out.get("anyOf")
    if isinstance(options, list):
        real = [o for o in options if not (isinstance(o, dict) and o.get("type") == "null")]
        if len(real) == 1 and len(real) < len(options) and isinstance(real[0], dict):
            del out["anyOf"]
            if "default" in out and out["default"] is None:
                del out["default"]
            out = {**real[0], **out}
    return out


def schemas(tools) -> list:
    """The SDK tool definitions, in the shape Ollama expects."""
    out = []
    for t in tools:
        d = t.to_dict()
        out.append({"type": "function", "function": {
            "name": d["name"], "description": d.get("description", ""),
            "parameters": _plain(d["input_schema"])}})
    return out


def as_text(result) -> str:
    """A tool's result as plain text; figures are named, not shown."""
    if isinstance(result, str):
        return result
    parts = []
    for b in result or []:
        if b.get("type") == "text":
            parts.append(b["text"])
    if any(b.get("type") == "image" for b in result or []):
        parts.append("(The figures were saved to OUT. You can't see them here, so "
                     "print the numbers a figure shows if you need to check it.)")
    return "\n".join(p for p in parts if not p.endswith(".png:"))


def _error_text(e: Exception) -> str:
    if isinstance(e, ToolError):
        content = e.content
        return "Error: " + (content if isinstance(content, str) else as_text(content))
    cause = f" ({e.__cause__})" if e.__cause__ else ""
    return f"Error: {type(e).__name__}: {e}{cause}"[:2000]


def _think(name: str, effort: str, caps: list | None):
    """gpt-oss takes a reasoning level; other thinking models just think."""
    if name.startswith("gpt-oss"):
        return {"low": "low", "medium": "medium"}.get(effort, "high")
    if caps is not None and "thinking" in caps:
        return True
    return None


def _approx_tokens(messages: list) -> int:
    """A rough size of the conversation (about 4 characters a token)."""
    chars = sum(len(str(m.get("content") or "")) + len(str(m.get("thinking") or ""))
                + len(json.dumps(m.get("tool_calls") or [], default=str)) for m in messages)
    return chars // 4


def run_loop(run, tools, system: str, question: str, max_steps: int) -> str:
    """Drive one run to the end. Returns the last text the model wrote."""
    name = local_name(run.model)
    by_name = {t.name: t for t in tools}
    defs = schemas(tools)
    think = _think(name, run.effort, capabilities(name))
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": question}]
    last_text, warned = "", False
    for _ in range(max_steps):
        if run.stop_requested:
            run.stop = config.STOPPED
            return last_text
        try:
            resp = chat(name, messages, defs, think=think)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            run.stop = f"Ollama error: HTTP {e.code} {body}"
            run.log("error", error=run.stop)
            return last_text
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            run.stop = f"could not reach Ollama: {getattr(e, 'reason', e)}. {WSL_HINT}"
            run.log("error", error=run.stop)
            return last_text
        msg = resp.get("message") or {}
        run.usage["requests"] += 1
        run.usage["input"] += resp.get("prompt_eval_count") or 0
        run.usage["output"] += resp.get("eval_count") or 0
        calls = msg.get("tool_calls") or []
        raw = (msg.get("content") or "").strip()
        content = clean(raw)
        if content:
            last_text = content
        run.log("model", model=name, content=[
            *([{"type": "thinking", "summary": msg["thinking"]}] if msg.get("thinking") else []),
            *([{"type": "text", "text": raw}] if raw else []),          # as written
            *[{"type": "tool_use", "name": (c.get("function") or {}).get("name"),
               "input": (c.get("function") or {}).get("arguments")} for c in calls]])
        run.tool_calls += len(calls)
        messages.append({**{k: v for k, v in msg.items() if k in
                            ("role", "thinking", "tool_calls")},
                         "role": "assistant", "content": content})
        if run.stop_requested:                          # before this turn's tools run
            run.stop = config.STOPPED
            return last_text
        if not calls:
            if run.reminders < REMINDERS:
                run.reminders += 1
                run.log("reminder", text=REMINDER)
                run.echo("the model stopped without final_answer; reminding it")
                messages.append({"role": "user", "content": REMINDER})
                continue
            run.stop = "the model stopped without calling final_answer"
            return last_text
        for c in calls:
            fn = c.get("function") or {}
            tool_name, args = fn.get("name", ""), fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            tool = by_name.get(tool_name)
            if tool is None:
                text = (f"Error: there is no tool named {tool_name!r}. The tools are: "
                        + ", ".join(by_name))
                run.log("tool", name=tool_name, input=args, error=text)
            else:
                try:
                    text = as_text(tool.call(args))
                except Exception as e:                 # noqa: BLE001
                    text = _error_text(e)
            messages.append({"role": "tool", "content": text, "tool_name": tool_name})
        if run.final is not None:
            run.stop = "answered"
            return last_text
        if not warned and _approx_tokens(messages) > 0.8 * CONTEXT:
            warned = True
            note = (f"the conversation is near the model's context window ({CONTEXT:,} "
                    "tokens), beyond which Ollama drops the oldest parts. Set "
                    "ANSWER_OLLAMA_CTX higher if the GPU has room.")
            run.log("warning", text=note)
            run.echo(note)
    run.stop = f"step limit reached ({max_steps} model turns)"
    return last_text
