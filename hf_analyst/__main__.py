"""Command line for the answer agent.

    python -m hf_analyst "How has soil temperature changed at Harvard Forest?"
    python -m hf_analyst --confirm "..."         approve each script before it runs
    python -m hf_analyst --batch questions.txt   one question per line; writes a CSV
    python -m hf_analyst --batch questions.txt --repeat 5   each question 5 times
    python -m hf_analyst --batch examples/test-questions.json --repeat 5   every test question
    python -m hf_analyst --rerun runs/<folder>   re-run a saved run's scripts, no model

    python -m hf_analyst --model ollama:gpt-oss:20b "..."               a free local model
    python -m hf_analyst --model claude-opus-5-5,ollama:gpt-oss:20b "..."   both, in turn

    python -m hf_analyst --route claude "..."    through the model gateway: opus, falling
                                             back to sonnet, then haiku (hf_analyst/gateway.py)
    python -m hf_analyst --route cheap-first --batch examples/test-questions.json
                                             cascade: haiku first, escalate if no answer

    python -m hf_analyst.web                     the same agent on a page in your browser

Claude models need an Anthropic API key in ANTHROPIC_API_KEY (or an
`ant auth login` profile). A .env file at the repo root (ignored by git) is read
first: put ANTHROPIC_API_KEY=... there, never in a tracked file. Models named ollama:<name> run on this computer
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

from hf_analyst import config


def _client_or_exit(model: str):
    """A checked Anthropic client (key and model name; no tokens), or exit
    saying what to fix."""
    from hf_analyst.agent import SetupError, claude_client
    try:
        return claude_client(model)
    except SetupError as e:
        sys.exit(str(e))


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
    from hf_analyst import local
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
    from hf_analyst import local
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


BATCH_COLUMNS = ["question", "model", "batch_id", "repeat", "code_version", "run_dir", "stop", "can_answer", "datasets",
                 "tables", "scripts", "scripts_failed", "model_turns", "tool_calls",
                 "reminders", "seconds", "input_tokens", "cache_read_tokens",
                 "output_tokens", "est_cost_usd", "numbers_found", "numbers_not_found",
                 "answer"]


def _batch_row(s: dict) -> dict:
    return {
        "question": s["question"], "model": s["model"], "batch_id": s["batch_id"],
        "repeat": s["repeat"], "code_version": s["code_version"], "run_dir": s["run_dir"],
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


def batch(questions: list[str], args) -> Path:
    """Ask every question with every model, `args.repeat` times, and write one
    CSV row per run. Rounds go question by question, so repeats of one
    question are spread over the whole batch rather than back to back. All
    runs share a batch_id, and each records its repeat number (1..N)."""
    from hf_analyst.agent import ask
    from hf_analyst.report import summary
    from hf_analyst.tools import Search
    route = None
    if args.route:
        from hf_analyst import gateway
        route = gateway.parse(args.route)
        clients = gateway.prepare(route)
        print(gateway.describe(route), flush=True)
        models = [route.name]
    else:
        models = _models(args.model)
        clients = _prepare(models)
    search = Search()
    repeats = max(1, args.repeat)
    batch_id = f"batch-{time.strftime('%Y%m%d-%H%M%S')}"
    out = Path(args.runs_dir) / f"{batch_id}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    total, n = len(questions) * len(models) * repeats, 0
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=BATCH_COLUMNS)
        w.writeheader()
        for r in range(1, repeats + 1):
            for q in questions:
                for m in models:
                    n += 1
                    print(f"\n[{n}/{total}] {q}"
                          + (f"  ({m})" if len(models) > 1 else "")
                          + (f"  repeat {r} of {repeats}" if repeats > 1 else ""), flush=True)
                    kw = dict(effort=args.effort, max_steps=args.max_steps,
                              confirm=args.confirm, quiet=args.quiet,
                              runs_dir=Path(args.runs_dir), search=search,
                              batch_id=batch_id, repeat=r if repeats > 1 else 0)
                    if route is not None:
                        run, _ = gateway.ask(q, route, clients, **kw)
                    else:
                        run = ask(q, model=m, client=clients[m], **kw)
                    _show(run)
                    w.writerow(_batch_row(summary(run)))
                    f.flush()
    print(f"\nBatch table: {out}")
    _batch_scorecard(Path(args.runs_dir), batch_id)
    return out


def _batch_scorecard(runs_dir: Path, batch_id: str) -> None:
    """Print this batch's scorecard, from hf_analyst/metrics.py, and save it as CSV."""
    from hf_analyst import metrics
    runs = [r for r in metrics.load_runs(runs_dir) if r.get("batch_id") == batch_id]
    if not runs:
        return
    card = metrics.scorecard(runs)
    print("\nScorecard for this batch (hf_analyst/metrics.py):")
    print(card.drop(columns=["when"]).to_string())
    path = runs_dir / f"scorecard-{batch_id}.csv"
    card.to_csv(path, index=False)
    print(f"Scorecard table: {path}")


def read_questions(path: Path) -> list[str]:
    if path.suffix == ".json":   # examples/test-questions.json
        return [q["question"] for q in json.loads(path.read_text(encoding="utf-8"))["questions"]]
    return [q.strip() for q in path.read_text(encoding="utf-8").splitlines()
            if q.strip() and not q.lstrip().startswith("#")]


def _manifest() -> dict:
    """Checksums of the tables the saved example runs used (examples/data-manifest.json)."""
    p = config.ROOT / "examples" / "data-manifest.json"
    return json.loads(p.read_text(encoding="utf-8"))["tables"] if p.exists() else {}


def _moved_script(code: str, run_dir: Path, work: Path) -> str:
    """The script, for running from `work` instead of `run_dir`. The header
    finds DATA by a relative path, (OUT / '../../data/answer-cache').resolve():
    the only way in scripts from before Dec 5, and the fallback outside the
    repository in later ones. That path is rewritten to reach the same folder
    from `work`. The model's code is not touched."""
    import os
    import re
    from hf_analyst.sandbox import MODEL_CODE_MARK
    header, mark, body = code.partition(MODEL_CODE_MARK)
    if not mark:
        return code

    def moved(m):
        target = (run_dir / m.group(2)).resolve()
        return f"{m.group(1)}{Path(os.path.relpath(target, work)).as_posix()!r}{m.group(3)}"
    header = re.sub(r"(\(OUT / )'([^']*)'(\)\.resolve\(\))", moved, header)
    # scripts from before the package was renamed (answer -> hf_analyst) find the
    # repository by its package folder; find it by the data folder instead
    header = header.replace('if (p / "answer").is_dir()', 'if (p / "data" / "answer-cache").is_dir()')
    return header + mark + body


def rerun(run_dir: Path) -> int:
    """Run a finished run's scripts again and compare what they print.

    The scripts run in a fresh copy, runs/_rerun/<run folder>, never in the saved
    folder: files a re-run writes (figures, working files, folders) would change
    the saved run and what the next re-run reads."""
    import shutil
    from hf_analyst import compare, fetch, sandbox
    info = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    manifest = _manifest()
    changed = 0
    for t in info.get("tables", []):
        path = fetch.fetch(t["dataset"], t["file"])
        want = t.get("sha256") or manifest.get(f"{t['dataset']}/{t['file']}", {}).get("sha256")
        if want and fetch.sha256(path) != want:
            changed += 1
            print(f"DATA CHANGED: {t['dataset']}/{t['file']} is not the file this run used "
                  "(the archive has updated it, or the cache holds another copy).")
    if not changed and info.get("tables"):
        print(f"Data: {len(info['tables'])} table(s), "
              + ("same checksums as when the run was made." if any(
                  t.get("sha256") or f"{t['dataset']}/{t['file']}" in manifest for t in info["tables"])
                 else "no checksums saved for this run, so a change in the archive would not show."))
    scripts = sorted(run_dir.glob("step-*.py"))
    # Scripts can read tables that were already in the cache when the run was
    # made, which run.json's "tables" does not list. Fetch those too, so a
    # fresh machine has everything the scripts read.
    listed = {(t["dataset"], t["file"]) for t in info.get("tables", [])}
    saved = {(t["dataset"], t["file"]): t.get("sha256")
             for t in info.get("tables_read_by_scripts", [])}
    named = fetch.tables_named_in(s.read_text(encoding="utf-8") for s in scripts)
    extra = sorted((set(named) | set(saved)) - listed)
    for d, f in extra:
        try:
            path = fetch.fetch(d, f)
        except fetch.FetchError as e:
            print(f"Could not fetch {d}/{f}, which a script reads: {e}")
            continue
        want = saved.get((d, f)) or manifest.get(f"{d}/{f}", {}).get("sha256")
        if want and fetch.sha256(path) != want:
            print(f"DATA CHANGED: {d}/{f} is not the file this run's scripts read.")
    if extra:
        print(f"Also fetched {len(extra)} table(s) the scripts read that run.json "
              f"does not list: {', '.join(f for _, f in extra)}")
    work = config.RUNS / "_rerun" / run_dir.resolve().name
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for s in scripts:
        (work / s.name).write_text(_moved_script(s.read_text(encoding="utf-8"), run_dir, work),
                                   encoding="utf-8")
    names = [run_dir.resolve().name, info.get("run_dir")]
    exact, same, allowed, missing_table = 0, 0, {}, 0
    for s in scripts:
        saved_file = s.with_suffix(".out.txt")
        text = saved_file.read_text(encoding="utf-8") if saved_file.exists() else None
        saved, _, saved_err = (text or "").partition("\n--- errors ---\n")
        res = sandbox.execute(work / s.name, save=False)
        if text is None:
            print(f"{s.name}: no saved output to compare ({res.seconds:.1f} s)")
            continue
        c = compare.compare(saved, res.stdout, names)
        exact += c.exact
        same += c.same
        for k in c.allowed:
            allowed[k] = allowed.get(k, 0) + 1
        note = ""
        if not c.same and compare.failed_for_missing_table(saved_err):
            missing_table += 1
            note = " (when the run was made, this script stopped: a table was not downloaded yet)"
        print(f"{s.name}: {c.describe()}{note} ({res.seconds:.1f} s)")
    print(f"\n{exact} of {len(scripts)} scripts printed exactly what they printed before.")
    if same > exact:
        print(f"{same - exact} more printed the same apart from: "
              + ", ".join(f"{k} ({n})" for k, n in allowed.items())
              + ". These differences are allowed; see hf_analyst/compare.py.")
    if missing_table:
        print(f"{missing_table} stopped when the run was made because a table was not downloaded yet, "
              "and run now.")
    print(f"{len(scripts) - same} of {len(scripts)} scripts print something different.")
    print(f"Figures and files from this re-run: {work}")
    return 0 if same == len(scripts) else 1


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        # UTF-8 even when output goes to a log file on Windows, so degree
        # signs and other non-ASCII text survive.
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="python -m hf_analyst", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="?", help="the question, in quotes")
    ap.add_argument("--batch", type=Path, help="text file with one question per line, or examples/test-questions.json")
    ap.add_argument("--rerun", type=Path, help="a run folder to re-run without the model")
    ap.add_argument("--model", default=config.MODEL,
                    help="a Claude model id, or ollama:<name> for a free model on this "
                         "computer; several, separated by commas, ask each in turn "
                         f"(default {config.MODEL})")
    ap.add_argument("--route", default="",
                    help="send questions through the model gateway instead of --model: "
                         "a route name (claude, cheap-first, free-first) or models joined "
                         "by '>', e.g. claude-opus-5-5>claude-sonnet-5-5; prefix cascade: to "
                         "also move on when a model gives no answer (hf_analyst/gateway.py)")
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
    ap.add_argument("--repeat", type=int, default=1,
                    help="ask each question this many times (with --batch, or one "
                         "question); the runs share a batch_id and number their repeats")
    args = ap.parse_args(argv)
    from hf_analyst import gateway
    gateway.load_env()
    if not _models(args.model):
        ap.error("--model needs at least one model name")

    if args.rerun:
        return rerun(args.rerun)
    if args.batch:
        batch(read_questions(args.batch), args)
        return 0
    if args.question and args.repeat > 1:
        batch([args.question], args)
        return 0
    if not args.question:
        ap.print_help()
        return 2
    if args.route:
        route = gateway.parse(args.route)
        clients = gateway.prepare(route)
        print(gateway.describe(route), flush=True)
        run, attempts = gateway.ask(args.question, route, clients, effort=args.effort,
                                    max_steps=args.max_steps, confirm=args.confirm,
                                    quiet=args.quiet, runs_dir=Path(args.runs_dir))
        _show(run)
        print("Gateway attempts: " + "; ".join(
            f"{a['model']} -> {a['outcome']}" for a in attempts))
        return 0 if run.stop == config.ANSWERED else 1
    from hf_analyst.agent import ask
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
        answered += run.stop == config.ANSWERED
    return 0 if answered == len(models) else 1


if __name__ == "__main__":
    sys.exit(main())
