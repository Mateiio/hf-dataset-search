"""Command line for the answer agent.

    python -m answer "How has soil temperature changed at Harvard Forest?"
    python -m answer --confirm "..."         approve each script before it runs
    python -m answer --batch questions.txt   one question per line; writes a CSV
    python -m answer --rerun runs/<folder>   re-run a saved run's scripts, no model

    python -m answer --model ollama:gpt-oss:20b "..."               a free local model
    python -m answer --model claude-opus-5-5,ollama:gpt-oss:20b "..."   both, in turn

Claude models need an Anthropic API key in ANTHROPIC_API_KEY (or an
`ant auth login` profile). Models named ollama:<name> run on this computer
through Ollama and need no key. Searching by meaning also needs Ollama running
with bge-m3, as for the search engine; without it, search falls back to
keywords.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from answer import config


def _client_or_exit(model: str):
    import anthropic
    try:
        client = anthropic.Anthropic()
        client.models.retrieve(model)          # checks the key and the model name; no tokens
        return client
    except anthropic.AuthenticationError:
        sys.exit("The Anthropic API rejected the key. Set ANTHROPIC_API_KEY to a key "
                 "from https://console.anthropic.com and try again.")
    except anthropic.NotFoundError:
        sys.exit(f"The API does not know the model {model!r}. Pass --model with a "
                 "current model id, such as claude-opus-5-5.")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach the Anthropic API. Check the internet connection.")
    except anthropic.APIStatusError as e:
        sys.exit(f"The Anthropic API answered with an error: {e.status_code} {e.message}")
    except Exception as e:                       # noqa: BLE001 - no key configured at all
        sys.exit(f"Could not set up the Anthropic client ({e}). Set ANTHROPIC_API_KEY "
                 "to a key from https://console.anthropic.com.")


def _models(text: str) -> list[str]:
    """--model "a, b" -> ["a", "b"], in order, without repeats."""
    out = []
    for m in (x.strip() for x in text.split(",")):
        if m and m not in out:
            out.append(m)
    return out


def _prepare(models: list[str]) -> dict:
    """Check every model before any question is asked. Returns a client for
    each Claude model and None for each local one; exits on a problem."""
    from answer import local
    clients = {}
    for m in models:
        if local.is_local(m):
            why = local.problem(m)
            if why:
                sys.exit(why)
            clients[m] = None
        else:
            clients[m] = _client_or_exit(m)
    return clients


def _show(run) -> None:
    from answer import local
    final = run.final or {}
    print()
    print(final.get("answer") or f"No answer. The run ended because: {run.stop}.")
    if final.get("can_answer"):
        print(f"\nCan the data answer it? {final['can_answer']}")
    for f in final.get("figures", []):
        print(f"Figure: {run.dir / f}")
    cost = run.cost()
    money = ("" if cost is None else ", no cost (ran on this computer)"
             if local.is_local(run.model) else f", about ${cost:.2f} (estimate)")
    print(f"\nFull report: {run.dir / 'answer.md'}")
    print(f"{run.usage['requests']} model turns, {len(run.scripts)} scripts, "
          f"{time.time() - run.started:.0f} s{money}")


BATCH_COLUMNS = ["question", "model", "run_dir", "stop", "can_answer", "datasets",
                 "tables", "scripts", "scripts_failed", "model_turns", "tool_calls",
                 "reminders", "seconds", "input_tokens", "cache_read_tokens",
                 "output_tokens", "est_cost_usd", "numbers_found", "numbers_not_found",
                 "answer"]


def _batch_row(s: dict) -> dict:
    return {
        "question": s["question"], "model": s["model"], "run_dir": s["run_dir"],
        "stop": s["stop"],
        "can_answer": s["can_answer"], "datasets": " ".join(s["datasets"]),
        "tables": " ".join(t["file"] for t in s["tables"]),
        "scripts": len(s["scripts"]),
        "scripts_failed": sum(not x["ok"] for x in s["scripts"]),
        "model_turns": s["model_turns"], "tool_calls": s["tool_calls"],
        "reminders": s["reminders"],
        "seconds": s["seconds"], "input_tokens": s["tokens"]["input"],
        "cache_read_tokens": s["tokens"]["cache_read"],
        "output_tokens": s["tokens"]["output"], "est_cost_usd": s["est_cost_usd"],
        "numbers_found": len(s["numbers_found"]),
        "numbers_not_found": " ".join(s["numbers_not_found"]),
        "answer": s["answer"],
    }


def batch(path: Path, args) -> Path:
    from answer.agent import ask
    from answer.report import summary
    from answer.tools import Search
    questions = [q.strip() for q in path.read_text(encoding="utf-8").splitlines()
                 if q.strip() and not q.lstrip().startswith("#")]
    models = _models(args.model)
    clients = _prepare(models)
    search = Search()
    out = Path(args.runs_dir) / f"batch-{time.strftime('%Y%m%d-%H%M%S')}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=BATCH_COLUMNS)
        w.writeheader()
        for i, q in enumerate(questions, 1):
            for m in models:
                print(f"\n[{i}/{len(questions)}] {q}"
                      + (f"  ({m})" if len(models) > 1 else ""), flush=True)
                run = ask(q, model=m, effort=args.effort, max_steps=args.max_steps,
                          confirm=args.confirm, quiet=args.quiet,
                          runs_dir=Path(args.runs_dir), client=clients[m], search=search)
                _show(run)
                w.writerow(_batch_row(summary(run)))
                f.flush()
    print(f"\nBatch table: {out}")
    return out


def rerun(run_dir: Path) -> int:
    """Run a finished run's scripts again and compare what they print."""
    from answer import fetch, sandbox
    info = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    for t in info.get("tables", []):
        fetch.fetch(t["dataset"], t["file"])
    scripts = sorted(run_dir.glob("step-*.py"))
    same = 0
    for s in scripts:
        saved_file = s.with_suffix(".out.txt")
        saved = (saved_file.read_text(encoding="utf-8").split("\n--- errors ---\n")[0]
                 if saved_file.exists() else None)
        res = sandbox.execute(s, save=False)
        match = saved is not None and res.stdout.strip() == saved.strip()
        same += match
        print(f"{s.name}: " + ("same output" if match else
                               "no saved output to compare" if saved is None else
                               "DIFFERENT output") + f" ({res.seconds:.1f} s)")
    print(f"\n{same} of {len(scripts)} scripts printed exactly what they printed before.")
    return 0 if same == len(scripts) else 1


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        # UTF-8 even when output goes to a log file on Windows, so degree
        # signs and other non-ASCII text survive.
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="python -m answer", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="?", help="the question, in quotes")
    ap.add_argument("--batch", type=Path, help="text file with one question per line")
    ap.add_argument("--rerun", type=Path, help="a run folder to re-run without the model")
    ap.add_argument("--model", default=config.MODEL,
                    help="a Claude model id, or ollama:<name> for a free model on this "
                         "computer; several, separated by commas, ask each in turn "
                         f"(default {config.MODEL})")
    ap.add_argument("--effort", default=config.EFFORT,
                    choices=["low", "medium", "high", "xhigh", "max"],
                    help="how hard the model thinks; for gpt-oss, low, medium or high "
                         "reasoning (xhigh and max count as high)")
    ap.add_argument("--max-steps", type=int, default=config.MAX_STEPS,
                    help="most model turns per question")
    ap.add_argument("--confirm", action="store_true",
                    help="show each script and ask before running it")
    ap.add_argument("--runs-dir", default=str(config.RUNS))
    ap.add_argument("--quiet", action="store_true", help="don't print each step")
    args = ap.parse_args(argv)
    if not _models(args.model):
        ap.error("--model needs at least one model name")

    if args.rerun:
        return rerun(args.rerun)
    if args.batch:
        batch(args.batch, args)
        return 0
    if not args.question:
        ap.print_help()
        return 2
    from answer.agent import ask
    models = _models(args.model)
    clients = _prepare(models)
    answered = 0
    for m in models:
        if len(models) > 1:
            print(f"\n=== {m} ===", flush=True)
        run = ask(args.question, model=m, effort=args.effort,
                  max_steps=args.max_steps, confirm=args.confirm, quiet=args.quiet,
                  runs_dir=Path(args.runs_dir), client=clients[m])
        _show(run)
        answered += run.stop == "answered"
    return 0 if answered == len(models) else 1


if __name__ == "__main__":
    sys.exit(main())
