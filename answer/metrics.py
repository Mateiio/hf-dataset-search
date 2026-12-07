"""How well the answer agent does: every metric, in one place.

Every number on the results pages and in notebook 0 comes from the functions in
this file. Each metric is a short function with a docstring that says what it
measures; read the code to see exactly how.

    from answer import metrics
    runs = metrics.load_runs("examples")      # every saved run under examples/
    metrics.per_run(runs)                     # table: one row per run, one column per metric
    metrics.scorecard(runs)                   # table: one row per question, model and batch
    metrics.describe()                        # what each metric means
    metrics.show_code("data_agreement")       # the code behind one metric

When a run ends, the agent saves run_metrics(run) into its run.json and answer.md.
When a batch ends, it prints the scorecard for that batch.

    python -m answer.metrics examples             print the scorecard
    python -m answer.metrics examples --runs      print one row per run
    python -m answer.metrics examples --csv scorecard.csv

A run is one question asked once; it is read from the run.json the agent writes
into each run folder. The metrics only measure what the runs did. Whether an
answer is right is for people who know the data to judge.
"""
from __future__ import annotations

import argparse
import inspect
import json
import re
import statistics
import sys
from itertools import combinations
from pathlib import Path

from answer.sandbox import MODEL_CODE_MARK   # where the model's code starts in a script

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
QUESTION_LIST = EXAMPLES / "test-questions.json"
GRADES = EXAMPLES / "ai-judge-grades.json"


# ---------------------------------------------------------------- loading

def test_questions(path=QUESTION_LIST) -> list[dict]:
    """The listed test questions, in order: [{"question", "short", "source", "added"}]."""
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))["questions"] if p.exists() else []


def short_label(question: str) -> str:
    """The question's short label from test-questions.json, else its first words."""
    for q in test_questions():
        if q["question"] == question:
            return q.get("short") or question
    words = question.split()
    return " ".join(words[:6]) + ("..." if len(words) > 6 else "")


def load_runs(*folders) -> list[dict]:
    """Every run under these folders (any run.json, at any depth), as dicts.

    Adds three keys: _dir (the run folder), _q (the question's number: listed test
    questions first, then others in the order first seen) and _batch (batch_id; runs
    from before batches existed get "dec3-v1" or their date)."""
    order = [q["question"] for q in test_questions()]
    runs = []
    for rj in sorted({p for f in folders for p in Path(f).rglob("run.json")}):
        r = json.loads(rj.read_text(encoding="utf-8"))
        q = (r.get("question") or "").strip()
        if not q:
            continue
        if q not in order:
            order.append(q)
        r["question"] = q
        r["_dir"] = rj.parent
        r["_q"] = order.index(q)
        r["_batch"] = r.get("batch_id") or ("dec3-v1" if r["run_dir"].startswith("20261203") else r["run_dir"][:15])
        runs.append(r)
    return runs


class Grades(dict):
    """question text -> {dataset: (grade from judge A, grade from judge B)}.
    A question without grades gives an empty dict."""
    def __missing__(self, question):
        return {}


def load_grades(path=GRADES) -> Grades:
    """The AI judges' dataset grades (3 core, 2 useful, 1 marginal, 0 not relevant)."""
    p = Path(path)
    if not p.exists():
        return Grades()
    data = json.loads(p.read_text(encoding="utf-8"))
    return Grades({q["question"]: {d: tuple(g) for d, g in q["grades"].items()} for q in data["questions"]})


def core_datasets(question: str, grades: Grades | None = None) -> set[str]:
    """Datasets that BOTH AI judges graded 3 (core) for this question."""
    grades = load_grades() if grades is None else grades
    return {d for d, (a, b) in grades[question].items() if a == 3 and b == 3}


# ---------------------------------------------------------------- metrics for one run

def finished(run) -> bool:
    """Finished: the agent ended by handing in a complete answer (stop == "answered")."""
    return run.get("stop") == "answered"


def datasets_analyzed(run) -> set[str]:
    """Datasets analyzed: datasets whose tables the run downloaded; if it downloaded
    none, the datasets it cited in its answer."""
    downloaded = {t["dataset"] for t in run.get("tables") or [] if isinstance(t, dict) and t.get("dataset")}
    return downloaded or set(run.get("datasets") or [])


def used_core_dataset(run, grades: Grades | None = None):
    """Used the core dataset: the run analyzed at least one dataset that both AI
    judges rated core for its question. None if the question has no grades."""
    core = core_datasets(run["question"], grades)
    if not core:
        return None
    return bool(datasets_analyzed(run) & core)


def search_hits(run) -> list[str]:
    """Search hits: every dataset the agent's searches returned in this run, in the
    order first seen (read from transcript.jsonl in the run folder)."""
    t = Path(run.get("_dir", "")) / "transcript.jsonl"
    if not run.get("_dir") or not t.exists():
        return []
    seen = []
    for line in t.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e.get("kind") == "tool" and e.get("name") == "search_datasets":
            for d in re.findall(r"^\s*\d+\.\s*(hf\d{3})", e.get("result", ""), re.M | re.I):
                if d.lower() not in seen:
                    seen.append(d.lower())
    return seen


def search_found_core(run, grades: Grades | None = None):
    """Search found the core dataset: at least one of the agent's searches returned a
    dataset both AI judges rated core. Together with used_core_dataset this says
    where a miss happened: search never showed it, or the agent saw it and chose
    other data. None if the question has no grades or the run has no transcript."""
    core = core_datasets(run["question"], grades)
    hits = search_hits(run)
    if not core or not hits:
        return None
    return bool(set(hits) & core)


def relevant_datasets(question: str, grades: Grades | None = None) -> set[str]:
    """Relevant datasets: those whose two AI-judge grades add up to 4 or more
    (core + useful, or both useful) for this question."""
    grades = load_grades() if grades is None else grades
    return {d for d, (a, b) in grades[question].items() if a + b >= 4}




def datasets_read(run) -> set[str]:
    """Datasets read: datasets whose id (hfNNN, as a DATA folder or in a table's
    file name) appears in the code the model wrote in this run's scripts. Unlike
    datasets_analyzed, it leaves out tables downloaded but never read, and counts
    tables a script read from the cache without downloading them in this run."""
    folder = Path(run.get("_dir", ""))
    if not run.get("_dir"):
        return set()
    found = set()
    for script in sorted(folder.glob("step-*.py")):
        code = script.read_text(encoding="utf-8").split(MODEL_CODE_MARK)[-1]
        found |= {d.lower() for d in re.findall(r"(?<![a-z0-9])(hf\d{3})(?!\d)", code, re.I)}
    return found


def relevant_read(run, grades: Grades | None = None):
    """Relevant datasets read: (relevant datasets the scripts read, relevant
    datasets for the question). None if the question has no grades."""
    relevant = relevant_datasets(run["question"], grades)
    if not relevant:
        return None
    return len(datasets_read(run) & relevant), len(relevant)


def read_precision(run, grades: Grades | None = None):
    """Share of read datasets that are relevant: relevant datasets read divided by
    all datasets read. 1 means every dataset the scripts read is relevant. None if
    the question has no grades or the scripts read no dataset."""
    relevant = relevant_datasets(run["question"], grades)
    read = datasets_read(run)
    if not relevant or not read:
        return None
    return len(read & relevant) / len(read)


def relevant_seen_not_read(run, grades: Grades | None = None) -> list[str]:
    """Relevant datasets the agent's searches showed it but its scripts never read."""
    relevant = relevant_datasets(run["question"], grades)
    read = datasets_read(run)
    return [d for d in search_hits(run) if d in relevant and d not in read]


def relevant_not_seen(run, grades: Grades | None = None) -> list[str] | None:
    """Relevant datasets no search in this run returned. None without a transcript."""
    hits = search_hits(run)
    if not hits:
        return None
    return sorted(relevant_datasets(run["question"], grades) - set(hits))


def numbers_traced(run) -> tuple[int, int]:
    """Numbers traced: (numbers in the answer found in what the scripts printed,
    all numbers in the answer). The agent's report.py does the matching when the
    run ends; it allows rounding and ignores sign."""
    found = len(run.get("numbers_found") or [])
    return found, found + len(run.get("numbers_not_found") or [])


def scripts_failed(run) -> int:
    """Scripts that stopped with an error (the agent may have fixed them in a later script)."""
    return sum(1 for s in run.get("scripts") or [] if isinstance(s, dict) and s.get("ok") is False)


def seconds(run) -> float:
    """Time from question to answer, in seconds."""
    return run.get("seconds") or 0.0


def cost_usd(run) -> float:
    """Estimated cost in US dollars, from list prices in answer/config.py (0 for a local model)."""
    return run.get("est_cost_usd") or 0.0


def how_it_ended(run) -> str:
    """How the run ended, in plain words."""
    stop = run.get("stop") or "?"
    if stop == "answered":
        return "answered"
    if stop.startswith("step limit"):
        return "hit the step limit"
    if "without calling final_answer" in stop:
        return "stopped without handing in"
    if stop.startswith("Ollama error"):
        return "Ollama error"
    return stop[:40]


# ---------------------------------------------------------------- metrics for repeats of one question

def data_agreement(runs) -> float | None:
    """Same data each run: for every pair of runs, the datasets both analyzed divided
    by the datasets either analyzed (Jaccard), averaged over all pairs. 1 means every
    run used exactly the same data, 0 means no two runs shared any. None for one run."""
    pairs = list(combinations([datasets_analyzed(r) for r in runs], 2))
    if not pairs:
        return None
    return statistics.mean(len(a & b) / len(a | b) if a | b else 1.0 for a, b in pairs)


def run_metrics(run) -> dict:
    """The metrics that depend only on this one run, as plain data. The agent
    saves these into run.json and answer.md when each run ends. Metrics that
    depend on the AI judges' grades or on other runs (used_core_dataset,
    data_agreement) are left out, because those can change after the run."""
    found, total = numbers_traced(run)
    return {
        "finished": finished(run),
        "how_it_ended": how_it_ended(run),
        "datasets_analyzed": sorted(datasets_analyzed(run)),
        "numbers_traced": f"{found} of {total}",
        "scripts_failed": scripts_failed(run),
        "seconds": seconds(run),
        "cost_usd": cost_usd(run),
    }


RUN_METRICS = [finished, datasets_analyzed, search_found_core, used_core_dataset,
               datasets_read, relevant_read, read_precision, relevant_seen_not_read, relevant_not_seen,
               numbers_traced, scripts_failed, seconds, cost_usd, how_it_ended]
GROUP_METRICS = [data_agreement]


# ---------------------------------------------------------------- tables

def _label(run):
    m = run.get("model") or "?"
    model = "Claude Opus 5.5" if "opus" in m else ("gpt-oss:20b (local)" if "gpt-oss" in m else m)
    b = run["_batch"]
    if b == "dec3-v1":
        return model, "Dec 3 (first version)"
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    h = int(b[15:17])
    return model, f"{months[int(b[10:12]) - 1]} {int(b[12:14])}, {h % 12 or 12}:{b[17:19]} {'PM' if h >= 12 else 'AM'}"


def per_run(runs, grades: Grades | None = None):
    """A pandas table with one row per run and one column per run metric."""
    import pandas as pd
    grades = load_grades() if grades is None else grades
    rows = []
    for r in sorted(runs, key=lambda r: (r["_q"], r["_batch"], r.get("repeat") or 0)):
        found, total = numbers_traced(r)
        rows.append({
            "question": short_label(r["question"]), "model": _label(r)[0], "batch": r["_batch"],
            "repeat": r.get("repeat"), "finished": finished(r),
            "search found core": search_found_core(r, grades),
            "used core dataset": used_core_dataset(r, grades),
            "datasets analyzed": ", ".join(sorted(datasets_analyzed(r))),
            "datasets read": ", ".join(sorted(datasets_read(r))),
            "relevant read": _of(relevant_read(r, grades)),
            "share read relevant": _round(read_precision(r, grades)),
            "relevant seen, not read": ", ".join(relevant_seen_not_read(r, grades)),
            "numbers found": found, "numbers in answer": total,
            "scripts failed": scripts_failed(r), "seconds": round(seconds(r)),
            "cost $": round(cost_usd(r), 3), "ended": how_it_ended(r), "folder": r["_dir"].name,
        })
    table = pd.DataFrame(rows, index=range(1, len(rows) + 1))
    table["repeat"] = table["repeat"].astype("Int64")
    return table


def _of(pair) -> str:
    return "not graded" if pair is None else f"{pair[0]} of {pair[1]}"


def _round(x, digits=2):
    return None if x is None else round(x, digits)


def group_runs(runs) -> dict:
    """{(question number, model, batch): [runs]}: the repeats of one question."""
    groups = {}
    for r in runs:
        groups.setdefault((r["_q"], r.get("model"), r["_batch"]), []).append(r)
    return dict(sorted(groups.items()))


def summarize(group, grades: Grades | None = None) -> dict:
    """Every metric for one group of repeats, as plain numbers."""
    grades = load_grades() if grades is None else grades
    core = [used_core_dataset(r, grades) for r in group]
    found = [search_found_core(r, grades) for r in group]
    traced = [numbers_traced(r) for r in group]
    return {
        "runs": len(group),
        "finished": sum(finished(r) for r in group),
        "search found core": None if all(f is None for f in found) else sum(bool(f) for f in found),
        "used core dataset": None if core[0] is None else sum(core),
        "same data each run": data_agreement(group),
        "relevant read": [relevant_read(r, grades) for r in group],
        "share read relevant": [read_precision(r, grades) for r in group],
        "relevant seen, not read": sorted({d for r in group for d in relevant_seen_not_read(r, grades)}),
        "numbers found": sum(f for f, _ in traced),
        "numbers in answer": sum(t for _, t in traced),
        "scripts failed": sum(scripts_failed(r) for r in group),
        "median seconds": statistics.median(seconds(r) for r in group),
        "median cost $": statistics.median(cost_usd(r) for r in group),
    }


def _counts_of(pairs) -> str:
    """[(2, 14), (3, 14)] -> "2, 3 of 14": one count per repeat."""
    pairs = [p for p in pairs if p is not None]
    if not pairs:
        return "not graded"
    return ", ".join(str(k) for k, _ in pairs) + f" of {pairs[0][1]}"


def scorecard(runs, grades: Grades | None = None):
    """A pandas table with one row per question, model and batch."""
    import pandas as pd
    grades = load_grades() if grades is None else grades
    rows = []
    for (_, _, batch), g in group_runs(runs).items():
        model, when = _label(g[0])
        s = summarize(g, grades)
        rows.append({
            "question": short_label(g[0]["question"]), "model": model, "when": when,
            "runs": s["runs"],
            "finished": f"{s['finished']} of {s['runs']}",
            "search found core": "not graded" if s["search found core"] is None
                                 else f"{s['search found core']} of {s['runs']}",
            "used core dataset": "not graded" if s["used core dataset"] is None
                                 else f"{s['used core dataset']} of {s['runs']}",
            "same data each run": "-" if s["same data each run"] is None else round(s["same data each run"], 2),
            "relevant read": _counts_of(s["relevant read"]),
            "share read relevant": "-" if not [x for x in s["share read relevant"] if x is not None]
                                   else round(statistics.mean(x for x in s["share read relevant"] if x is not None), 2),
            "relevant seen, not read": ", ".join(s["relevant seen, not read"]) or "-",
            "numbers traced": f"{s['numbers found']} of {s['numbers in answer']}",
            "median seconds": round(s["median seconds"]),
            "median cost $": round(s["median cost $"], 2),
        })
    return pd.DataFrame(rows, index=range(1, len(rows) + 1))


def describe() -> str:
    """Every metric's name and what it measures (the first paragraph of its docstring)."""
    lines = []
    for f in RUN_METRICS + GROUP_METRICS:
        first = " ".join(inspect.getdoc(f).split("\n\n")[0].split())
        lines.append(f"{f.__name__}\n    {first}")
    return "\n".join(lines)


def show_code(name: str) -> str:
    """The source code of one metric, by name, such as show_code("finished")."""
    return inspect.getsource(globals()[name])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m answer.metrics", description="Print the answer agent's metrics.")
    ap.add_argument("folders", nargs="+", help="folders holding run folders, such as examples or runs")
    ap.add_argument("--runs", action="store_true", help="one row per run instead of the scorecard")
    ap.add_argument("--csv", help="also write the table to this CSV file")
    a = ap.parse_args(argv)
    runs = load_runs(*a.folders)
    if not runs:
        sys.exit("No runs found in " + ", ".join(a.folders))
    table = per_run(runs) if a.runs else scorecard(runs)
    import pandas as pd
    with pd.option_context("display.max_rows", None, "display.max_columns", None, "display.width", 200):
        print(table.to_string())
    if a.csv:
        table.to_csv(a.csv, index=False)
        print(f"\nWrote {a.csv}")


if __name__ == "__main__":
    main()
