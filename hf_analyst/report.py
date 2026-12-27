"""What a run leaves behind: answer.md for people, run.json for code.

`trace_numbers()` is the run's own check on its answer: every number in the
answer should appear in the printed output of a script that ran without error.
A number it cannot find is listed under "Checks" in answer.md, to look at by
hand. It matches after rounding, so "0.31" is found in "0.3127", and it ignores
sign, so "fell by 0.3" is found in "-0.3".
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from hf_analyst import config, fetch, local

_NUM = r"[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?"
STRICT = re.compile(r"(?<![\w.])" + _NUM + r"(?![\w])")   # skips hf001, 10cm
LOOSE = re.compile(_NUM)
THRESHOLD = re.compile(r"\bp\s*(?:[<>≤≥]=?)\s*$")  # "p < 0.05" is not a result


def _numbers(text: str, strict: bool) -> list[tuple[str, float, int]]:
    """(as written, value, decimals) for each number in the text."""
    out = []
    for m in (STRICT if strict else LOOSE).finditer(text):
        raw = m.group(0)
        if strict and THRESHOLD.search(text[max(0, m.start() - 12):m.start()]):
            continue
        clean = raw.replace(",", "").replace("−", "-")
        mantissa = re.split(r"[eE]", clean)[0]
        decimals = len(mantissa.split(".")[1]) if "." in mantissa else 0
        out.append((raw, float(clean), decimals))
    return out


def question_numbers(question: str) -> set[float]:
    """Numbers the question itself gives ("0.1 ha", "10 years"): an answer may
    repeat them without a script printing them."""
    return {abs(v) for _, v, _ in _numbers(question or "", strict=False)}


def trace_numbers(answer: str, outputs: list[str], question: str = "") -> tuple[list[str], list[str]]:
    """Numbers in the answer that are, and are not, in the scripts' output.
    Numbers the question gives are in neither list."""
    printed = {abs(v) for text in outputs for _, v, _ in _numbers(text, strict=False)}
    asked = question_numbers(question)
    found, missing = [], []
    for raw, value, decimals in _numbers(answer, strict=True):
        if abs(value) in asked:
            continue
        a = abs(value)
        tol = 0.5 * 10 ** -decimals + 1e-9
        ok = any(abs(p - a) <= tol or abs(p * 100 - a) <= tol for p in printed)
        (found if ok else missing).append(raw)
    return found, missing


def _money(usd: float | None) -> str:
    return "not estimated" if usd is None else f"${usd:.2f}"


def _table(dataset: str, file: str, size: int) -> dict:
    path = fetch.local_path(dataset, file)
    return {"dataset": dataset, "file": file, "bytes": size,
            "sha256": fetch.sha256(path) if path.exists() else None}


def _script_tables(run) -> list[dict]:
    """Tables the run's scripts name but the run did not load itself (they were
    already in the cache). `--rerun` downloads these too."""
    loaded = {(d, f) for d, f, _ in run.loaded}
    texts = [r.script.read_text(encoding="utf-8") for r in run.scripts if r.script.exists()]
    out = []
    for d, f in fetch.tables_named_in(texts):
        if (d, f) not in loaded:
            path = fetch.local_path(d, f)
            out.append(_table(d, f, path.stat().st_size if path.exists() else 0))
    return out


def summary(run) -> dict:
    """Everything a batch table or a later script needs, as plain data."""
    final = run.final or {}
    found, missing = trace_numbers(final.get("answer", ""), run.outputs, run.question)
    return {
        "question": run.question,
        "run_dir": run.dir.name,
        "asked": time.strftime("%Y-%m-%d %H:%M", time.localtime(run.started)),
        "model": run.model,
        "effort": run.effort,
        "search_engine": run.search_engine,
        "code_version": config.code_version(),
        "environment": config.environment(),
        "batch_id": run.batch_id,
        "repeat": run.repeat,
        "stop": run.stop,
        "can_answer": final.get("can_answer", ""),
        "answer": final.get("answer", ""),
        "datasets": final.get("datasets", []),
        "figures": final.get("figures", []),
        "caveats": final.get("caveats", []),
        "key_results": final.get("key_results"),
        "tables": [_table(d, f, b) for d, f, b in run.loaded],
        "tables_read_by_scripts": _script_tables(run),
        "scripts": [{"file": r.script.name, "ok": r.ok, "seconds": round(r.seconds, 2)}
                    for r in run.scripts],
        "tool_calls": run.tool_calls,
        "reminders": run.reminders,
        "model_turns": run.usage["requests"],
        "seconds": round(time.time() - run.started, 1),
        "tokens": {k: v for k, v in run.usage.items() if k != "requests"},
        "est_cost_usd": run.cost(),
        "numbers_found": found,
        "numbers_not_found": missing,
    }


def with_metrics(s: dict) -> dict:
    """The summary plus this run's own metrics, from hf_analyst/metrics.py."""
    from hf_analyst import metrics
    return s | {"metrics": metrics.run_metrics(s)}


def write(run) -> Path:
    """Write answer.md and run.json into the run folder; return answer.md."""
    s = with_metrics(summary(run))
    (run.dir / "run.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
    recs = fetch.records()
    can = {"yes": "Yes", "partly": "Partly", "no": "No"}.get(s["can_answer"], "Unknown")
    md = [f"# {run.question}", ""]
    if s["answer"]:
        md += [s["answer"], ""]
    else:
        md += [f"No final answer. The run ended because: {run.stop or 'unknown'}.", ""]
    for i, f in enumerate(s["figures"], 1):
        md += [f"![Figure {i}]({f})", ""]
    md += [f"**Can the data answer it?** {can}", ""]
    k = s.get("key_results")
    if k:
        h = k["headline"]
        yrs = f", {h['years'][0]} to {h['years'][1]}" if h.get("years") else ""
        md += [f"**Main result:** {h['value']:g} {h['unit']} ({h['what']}; {h['dataset']}{yrs})", ""]

    # Years come from the table itself: a dataset's description can claim more years
    # than the table holds (hf008 says 1988 to 2023, its foliage table ends in 2011).
    from hf_analyst import datachecks
    md += ["## Data used", "", "| # | Dataset | Table | Years in the table |", "|---|---|---|---|"]
    used = [t for t in s["tables"] if t["dataset"] in s["datasets"]] or s["tables"]
    for i, t in enumerate(used, 1):
        rec = recs.get(t["dataset"])
        title = rec.title if rec else ""
        span = datachecks.profile(t["dataset"], t["file"]).span
        years = f"{span[0]} to {span[1]}" if span else ""
        md.append(f"| {i} | [{t['dataset']}]({fetch.page_url(t['dataset'])}) {title} | "
                  f"{t['file']} | {years} |")
    if not used:
        md.append("| 1 | none loaded | | |")
    md.append("")

    if s["caveats"]:
        md += ["## Caveats", ""] + [f"{i}. {c}" for i, c in enumerate(s["caveats"], 1)] + [""]

    md += ["## How it was worked out", "", "| Step | Script | Result |", "|---|---|---|"]
    for r in run.scripts:
        status = ("ran" if r.ok else "stopped at the time limit" if r.returncode is None
                  else "error, not used")
        md.append(f"| {r.step} | [{r.script.name}]({r.script.name}) | {status}, "
                  f"{r.seconds:.1f} s |")
    if not run.scripts:
        md.append("| | no scripts ran | |")
    md += ["", "Each script's printed output is next to it as step-NN.out.txt. "
           "Every model turn and tool call is in transcript.jsonl.", ""]

    total = len(s["numbers_found"]) + len(s["numbers_not_found"])
    md += ["## Checks", "",
           f"- Numbers in the answer found in the scripts' printed output: "
           f"{len(s['numbers_found'])} of {total}."]
    if s["numbers_not_found"]:
        md.append("- Not found, check by hand: " + ", ".join(s["numbers_not_found"]) + ".")
    md.append("")

    m = s["metrics"]
    md += ["## Metrics", "", "Worked out by hf_analyst/metrics.py when the run ended.", "",
           "| # | Metric | Value |", "|---|---|---|",
           f"| 1 | Finished | {'yes' if m['finished'] else 'no'} ({m['how_it_ended']}) |",
           f"| 2 | Datasets analyzed | {', '.join(m['datasets_analyzed']) or 'none'} |",
           f"| 3 | Numbers traced | {m['numbers_traced']} |",
           f"| 4 | Scripts failed | {m['scripts_failed']} |",
           f"| 5 | Time | {m['seconds']:.0f} s |",
           f"| 6 | Estimated cost | {_money(m['cost_usd'])} |", ""]

    t = s["tokens"]
    md += ["## Run details", "",
           f"- Asked: {s['asked']}",
           f"- Model: {s['model']}, effort {s['effort']}",
           f"- Search engine: {s['search_engine']}",
           f"- Model turns: {s['model_turns']}, tool calls: {s['tool_calls']}, "
           f"scripts: {len(run.scripts)}, time: {s['seconds']:.0f} s"]
    if local.is_local(run.model):
        md += [f"- Tokens: {t['input']:,} input, {t['output']:,} output (as Ollama "
               "counts them)",
               "- Cost: none (a free model on this computer)"]
    else:
        md += [f"- Tokens: {t['input']:,} input, {t['cache_read']:,} read from cache, "
               f"{t['cache_write']:,} written to cache, {t['output']:,} output",
               f"- Estimated cost: {_money(s['est_cost_usd'])} (list prices in "
               "hf_analyst/config.py; check current pricing)"]
    if s["reminders"]:
        md.append(f"- Reminders to call final_answer: {s['reminders']}")
    md += [f"- Ended: {s['stop']}", ""]
    path = run.dir / "answer.md"
    path.write_text("\n".join(md), encoding="utf-8")
    return path
