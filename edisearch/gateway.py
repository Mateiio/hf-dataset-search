"""The search track's model gateway: one prompt, several models, side by side.

    python -m edisearch.gateway --check                       which models can be used here
    python -m edisearch.gateway "prompt" --models claude-haiku-5-5,ollama:gpt-oss:20b

A model is named the way the agent's gateway (hf_analyst/gateway.py) names it:

- `claude-...` (for example claude-haiku-5-5, claude-sonnet-5-5, claude-opus-5-5):
  the Claude API, with ANTHROPIC_API_KEY from the environment or from .env;
- `ollama:<model>` (for example ollama:gpt-oss:20b): the local Ollama server
  that also serves the bge-m3 embeddings;
- `none`: no model; returns the prompt's `text` unchanged. The baseline, so
  "no rewriting" is compared on equal terms with each model.

ask_many() sends the same prompt to every model at once (one thread each) and
returns one Reply per model, in the order given. A model that can't be used
here (no key, Ollama down, model not pulled) gets a Reply with ok=False and the
reason; nothing is spent on it. Nothing here prints or returns a key.

Secrets: load_env() reads KEY=value lines from .env at the repo root (git
ignores .env) into the environment, without overriding variables already set.
Put the key there yourself; see .env.example. A key made outside a workspace
also needs ANTHROPIC_WORKSPACE_ID (wrkspc_...), sent as the anthropic-workspace-id header.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass

from edisearch.paths import ROOT
from hf_search import ollama

NONE = "none"
DEFAULT_MAX_TOKENS = 1024
TIMEOUT_S = 120            # per request, Claude and Ollama alike
OLLAMA_TIMEOUT_S = 600     # a local model on CPU is slow


@dataclass
class Reply:
    model: str
    ok: bool
    text: str = ""
    error: str = ""
    seconds: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None


def load_env(path=None) -> list[str]:
    """Read KEY=value lines from .env into os.environ (existing values win).
    Returns the names it set, never the values."""
    path = path or ROOT / ".env"
    if not path.exists():
        return []
    set_now = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.removeprefix("export ").split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value
            set_now.append(key)
    return set_now


def is_local(model: str) -> bool:
    return model.startswith("ollama:")


def problem(model: str) -> str | None:
    """Why this model can't be used here, or None. Spends nothing."""
    if model == NONE:
        return None
    if is_local(model):
        name = model.removeprefix("ollama:")
        if not ollama.available():
            return "Ollama is not running"
        if not ollama.has_model(name):
            return f"Ollama has no model {name} (pull it inside the container first)"
        return None
    if model.startswith("claude-"):
        load_env()
        if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
            return "no ANTHROPIC_API_KEY in the environment or in .env"
        return None
    return f"unknown model name {model!r} (use claude-..., ollama:<model> or none)"


_CLIENT = None


def _claude():
    global _CLIENT
    if _CLIENT is None:
        import anthropic
        ws = os.environ.get("ANTHROPIC_WORKSPACE_ID", "").strip()
        # a key made outside a workspace must name the workspace with every request
        _CLIENT = anthropic.Anthropic(timeout=TIMEOUT_S, max_retries=2,
                                      default_headers={"anthropic-workspace-id": ws} if ws else None)
    return _CLIENT


def _ask_claude(model: str, prompt: str, system: str | None, max_tokens: int) -> Reply:
    import anthropic
    kw = {"system": system} if system else {}
    try:
        r = _claude().messages.create(model=model, max_tokens=max_tokens,
                                      messages=[{"role": "user", "content": prompt}], **kw)
    except anthropic.AuthenticationError:
        return Reply(model, False, error="the API key was refused (check ANTHROPIC_API_KEY in .env)")
    except anthropic.NotFoundError:
        return Reply(model, False, error=f"the API does not know the model {model}")
    except anthropic.RateLimitError:
        return Reply(model, False, error="rate limited, still after retries")
    except anthropic.APIConnectionError:
        return Reply(model, False, error="could not reach the Claude API (network)")
    except anthropic.APIStatusError as e:
        msg = getattr(e, "message", "") or str(e)
        if "credit balance" in msg.lower():
            msg = "the account has no credits left (add credits in the Claude Console)"
        return Reply(model, False, error=f"API error {e.status_code}: {msg[:200]}")
    text = "".join(b.text for b in r.content if b.type == "text").strip()
    if r.stop_reason == "refusal":
        return Reply(model, False, text=text, error="the model declined",
                     input_tokens=r.usage.input_tokens, output_tokens=r.usage.output_tokens)
    return Reply(model, True, text=text, input_tokens=r.usage.input_tokens,
                 output_tokens=r.usage.output_tokens,
                 error="cut off at max_tokens" if r.stop_reason == "max_tokens" else "")


def _ask_ollama(model: str, prompt: str, system: str | None, max_tokens: int) -> Reply:
    msgs = ([{"role": "system", "content": system}] if system else []) + \
        [{"role": "user", "content": prompt}]
    body = json.dumps({"model": model.removeprefix("ollama:"), "messages": msgs, "stream": False,
                       "options": {"num_predict": max_tokens}}).encode()
    req = urllib.request.Request(f"{ollama.OLLAMA_HOST}/api/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=OLLAMA_TIMEOUT_S) as resp:
            out = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError) as e:
        return Reply(model, False, error=f"Ollama error: {str(e)[:200]}")
    return Reply(model, True, text=(out.get("message") or {}).get("content", "").strip(),
                 input_tokens=out.get("prompt_eval_count"), output_tokens=out.get("eval_count"))


def ask(model: str, prompt: str, system: str | None = None, text: str = "",
        max_tokens: int = DEFAULT_MAX_TOKENS) -> Reply:
    """One model's reply. `text` is what the `none` model returns."""
    t0 = time.perf_counter()
    why = problem(model)
    if why:
        r = Reply(model, False, error=why)
    elif model == NONE:
        r = Reply(model, True, text=text)
    elif is_local(model):
        r = _ask_ollama(model, prompt, system, max_tokens)
    else:
        r = _ask_claude(model, prompt, system, max_tokens)
    r.seconds = round(time.perf_counter() - t0, 2)
    return r


def ask_many(models: list[str], prompt: str, system: str | None = None, text: str = "",
             max_tokens: int = DEFAULT_MAX_TOKENS) -> list[Reply]:
    """The same prompt to every model at once; one Reply per model, in order."""
    load_env()
    with ThreadPoolExecutor(max_workers=max(1, len(models))) as pool:
        futures = [pool.submit(ask, m, prompt, system, text, max_tokens) for m in models]
        return [f.result() for f in futures]


DEFAULT_MODELS = ["none", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5",
                  "ollama:gpt-oss:20b"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("prompt", nargs="?")
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS))
    ap.add_argument("--check", action="store_true", help="which models can be used; spends nothing")
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    a = ap.parse_args(argv)
    models = [m.strip() for m in a.models.split(",") if m.strip()]
    load_env()
    if a.check or not a.prompt:
        for m in models:
            why = problem(m)
            print(f"{m:22s} {'usable' if not why else 'not usable: ' + why}")
        return 0
    for r in ask_many(models, a.prompt, text=a.prompt, max_tokens=a.max_tokens):
        print(json.dumps(asdict(r), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
