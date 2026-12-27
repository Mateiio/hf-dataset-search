"""How well the answer agent does: every metric, in one place.

Every number on the results pages and in notebook 0 comes from the functions in
this file. Each metric is a short function with a docstring that says what it
measures; read the code to see exactly how.

    from hf_analyst import metrics
    runs = metrics.load_runs("examples")      # every saved run under examples/
    metrics.per_run(runs)                     # table: one row per run, one column per metric
    metrics.scorecard(runs)                   # table: one row per question, model and batch
    metrics.describe()                        # what each metric means
    metrics.show_code("data_agreement")       # the code behind one metric

When a run ends, the agent saves run_metrics(run) into its run.json and answer.md.
When a batch ends, it prints the scorecard for that batch.

    python -m hf_analyst.metrics examples             print the scorecard
    python -m hf_analyst.metrics examples --runs      print one row per run
    python -m hf_analyst.metrics examples --csv scorecard.csv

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

from hf_analyst.sandbox import MODEL_CODE_MARK   # where the model's code starts in a script

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
QUESTION_LIST = EXAMPLES / "test-questions.json"
GRADES = EXAMPLES / "ai-judge-grades.json"
KEY_RESULTS = EXAMPLES / "key-results.json"
KNOWN_ISSUES = EXAMPLES / "known-issues.json"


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
    run ends; it allows rounding and ignores sign. Numbers the question gives
    ("0.1 ha", "10 years") are left out, also for runs saved before report.py
    left them out itself."""
    from hf_analyst.report import _numbers, question_numbers
    asked = question_numbers(run.get("question") or "")

    def given(n):
        return any(abs(v) in asked for _, v, _ in _numbers(n, strict=False))
    found = [n for n in run.get("numbers_found") or [] if not given(n)]
    missing = [n for n in run.get("numbers_not_found") or [] if not given(n)]
    return len(found), len(found) + len(missing)


def scripts_failed(run) -> int:
    """Scripts that stopped with an error (the agent may have fixed them in a later script)."""
    return sum(1 for s in run.get("scripts") or [] if isinstance(s, dict) and s.get("ok") is False)


def seconds(run) -> float:
    """Time from question to answer, in seconds."""
    return run.get("seconds") or 0.0


def cost_usd(run) -> float:
    """Estimated cost in US dollars, from list prices in hf_analyst/config.py (0 for a local model)."""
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


# ---------------------------------------------------------------- main results, from the answer

def load_key_results(path=KEY_RESULTS) -> dict:
    """examples/key-results.json: {"years_asked": {...}, "runs": {run folder: {...}}}."""
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"years_asked": {}, "runs": {}}


_KEY = None


def key_result(run, key_results: dict | None = None) -> dict | None:
    """The run's main result: headline (value, unit, what, dataset, years), direction,
    verdict and named estimates. New runs report it in final_answer (run.json
    "key_results"); for saved runs it was read from the answer into key-results.json."""
    global _KEY
    if run.get("key_results"):
        return run["key_results"]
    if key_results is None:
        _KEY = _KEY or load_key_results()
        key_results = _KEY
    return key_results["runs"].get(Path(run.get("_dir", "")).name)


def _most_common_share(values):
    """(count of the most common value, how many values), ignoring None."""
    values = [v for v in values if v is not None]
    if not values:
        return None
    from collections import Counter
    return Counter(values).most_common(1)[0][1], len(values)


def norm_unit(unit: str) -> str:
    """A unit in one spelling, so that "% N per decade", "%N per decade" and
    "% nitrogen (dry mass) per decade" compare equal."""
    u = re.sub(r"\([^)]*\)", "", (unit or "").lower())
    u = re.sub(r"\bnitrogen\b", "n", u).replace("°", "").replace("deg", "")
    return re.sub(r"\s+", "", u)


def lead_dataset(headline: dict) -> str:
    """The dataset a main result rests on first: the first of "hf005+hf001"."""
    return re.split(r"[+,;&\s]+", (headline.get("dataset") or "").strip().lower())[0]


def same_headline(runs, key_results=None):
    """Same main result: how many repeats lead with the same figure, that is the same
    lead dataset and the same unit (spelled alike), out of the repeats that handed in
    an answer. (count, of). The model's own words for the measure are not compared:
    they differ from run to run even when the figure is the same."""
    heads = [key_result(r, key_results) for r in runs]
    return _most_common_share([(lead_dataset(h["headline"]), norm_unit(h["headline"]["unit"]))
                               if h else None for h in heads])


def same_direction(runs, key_results=None):
    """Same direction: how many repeats agree on the direction of the main result
    (up, down, none; found or none found), out of those that answered. (count, of)."""
    return _most_common_share([(key_result(r, key_results) or {}).get("direction") for r in runs])


def same_verdict(runs, key_results=None):
    """Same conclusion: how many repeats reach the same one-line conclusion, out of those that answered."""
    return _most_common_share([(key_result(r, key_results) or {}).get("verdict") for r in runs])


def headline_range(runs, key_results=None):
    """Range of the main result across repeats: (lowest, highest, unit), when all share a unit."""
    heads = [h["headline"] for h in (key_result(r, key_results) for r in runs) if h]
    if not heads or len({norm_unit(h["unit"]) for h in heads}) > 1:
        return None
    vals = [h["value"] for h in heads]
    return min(vals), max(vals), heads[0]["unit"]


def estimate_ranges(runs, key_results=None) -> dict:
    """For each named estimate (the same quantity in several repeats):
    {name: (lowest, highest, number of repeats that report it)}."""
    by = {}
    for r in runs:
        for name, e in ((key_result(r, key_results) or {}).get("estimates") or {}).items():
            by.setdefault(name, []).append(e["value"])
    return {n: (min(v), max(v), len(v)) for n, v in by.items()}


# ---------------------------------------------------------------- years

def _run_year(run) -> int:
    m = re.match(r"(\d{4})", run.get("run_dir") or Path(run.get("_dir", "")).name)
    return int(m.group(1)) if m else 2026


def years_asked(run, key_results=None):
    """Years asked: the span the question asks about, as (first, last), from
    "the past N years" in key-results.json; None when the question sets no span."""
    key_results = key_results or load_key_results()
    n = (key_results.get("years_asked", {}).get(run["question"]) or {}).get("last_years")
    if not n:
        return None
    y = _run_year(run)
    return y - n + 1, y


def years_analyzed(run, key_results=None) -> list[int]:
    """Years analyzed: the years of data behind the main result, without the years the
    run left out inside that span."""
    h = key_result(run, key_results)
    if not h or not h["headline"].get("years"):
        return []
    a, b = h["headline"]["years"]
    left_out = set()
    for e in (h.get("estimates") or {}).values():
        if e.get("years") == [a, b] and e.get("excluded"):
            x, z = e["excluded"]
            left_out |= set(range(x, z + 1))
    return [y for y in range(a, b + 1) if y not in left_out]


def years_available(run, key_results=None) -> list[int]:
    """Years available: years present in the tables of the main result's dataset(s)
    that the run's scripts read (from the data, not the dataset's description)."""
    from hf_analyst import datachecks
    h = key_result(run, key_results)
    if not h:
        return []
    datasets = set(h["headline"]["dataset"].split("+"))
    years = set()
    for d, f in tables_read(run):
        if d in datasets:
            years |= set(datachecks.profile(d, f).years)
    return sorted(years)


def tables_read(run) -> list[tuple[str, str]]:
    """(dataset, file) of every table named in the run's scripts."""
    from hf_analyst import fetch
    folder = Path(run.get("_dir", ""))
    if not run.get("_dir"):
        return []
    return fetch.tables_named_in(s.read_text(encoding="utf-8").split(MODEL_CODE_MARK)[-1]
                                 for s in sorted(folder.glob("step-*.py")))


def time_coverage(run, key_results=None) -> dict | None:
    """Time coverage of the main result, as counts of years:
    asked (in the span the question asks about), available (in the data, inside that
    span), analyzed (used for the main result, inside that span). When the question
    sets no span, the span is all years the data holds. None without a main result."""
    analyzed = set(years_analyzed(run, key_results))
    if not analyzed:
        return None
    available = set(years_available(run, key_results))
    asked = years_asked(run, key_results)
    window = set(range(asked[0], asked[1] + 1)) if asked else (available or analyzed)
    return {"asked": asked, "asked_years": len(window),
            "available": len(available & window), "analyzed": len(analyzed & window),
            "available_not_analyzed": sorted((available & window) - analyzed)}


# ---------------------------------------------------------------- data checks

def data_warnings(run) -> list[str]:
    """Data warnings: problems found in the tables this run's scripts read (dates that
    contradict the year column, treatment groups, groups missing in some years), in
    plain sentences. See hf_analyst/datachecks.py."""
    from hf_analyst import datachecks
    out = []
    for d, f in tables_read(run):
        out += [s for s in datachecks.describe(datachecks.profile(d, f))[1:]]
    return out


def model_code(run) -> str:
    """All code the model wrote in this run, scripts in order."""
    folder = Path(run.get("_dir", ""))
    if not run.get("_dir"):
        return ""
    return "\n".join(s.read_text(encoding="utf-8").split(MODEL_CODE_MARK)[-1]
                     for s in sorted(folder.glob("step-*.py")))


def _mentions(code: str, column: str) -> bool:
    c = re.escape(column)
    return bool(re.search(rf"""['"]{c}['"]|\.{c}\b""", code))


def _last_script_reading(run, file: str) -> tuple[str, str] | None:
    """(script name, model code) of the last script that names this table: normally
    the one behind the reported figures."""
    last = None
    for s in sorted(Path(run["_dir"]).glob("step-*.py")):
        code = s.read_text(encoding="utf-8").split(MODEL_CODE_MARK)[-1]
        if file in code:
            last = (s.name, code)
    return last


def data_handling(run) -> list[tuple[bool, str]]:
    """Data handling: for each problem data_warnings finds, whether the run dealt with
    it, as (handled, sentence). Checks two things:
    - a date column that gives another year than the year column: not handled when the
      last script reading the table takes years or months from the date column
      (.dt. or parse_dates) without rebuilding dates from the year column;
    - a table split into treatment groups: not handled when no script mentions the
      group column (so the groups were probably pooled).
    A plain look at the code: it can miss a fix written another way."""
    from hf_analyst import datachecks
    if not run.get("_dir"):
        return []
    code = model_code(run)
    out = []
    for d, f in tables_read(run):
        p = datachecks.profile(d, f)
        if p.date_year_mismatch:
            last = _last_script_reading(run, f)
            if last:
                name, c = last
                dc, yc = re.escape(p.date_column), re.escape(p.year_column)
                uses_date = re.search(rf"""(\.{dc}|\[['"]{dc}['"]\])\.dt\.|parse_dates=\[?['"]{dc}""", c)
                rebuilds = re.search(rf"""['".]{yc}\b""", c) and not uses_date
                if uses_date:
                    out.append((False, f"{name} takes years or months from the {p.date_column} column of {f}, "
                                f"which gives the wrong year in {p.date_year_mismatch:.0%} of rows."))
                elif rebuilds:
                    out.append((True, f"{name} uses the {p.year_column} column of {f}, not its "
                                f"{p.date_column} column, which gives the wrong year in "
                                f"{p.date_year_mismatch:.0%} of rows."))
        for col, vals in p.groups.items():
            if len(vals) > 1:
                if _mentions(code, col):
                    out.append((True, f"Scripts use the {col} column of {f} ({len(vals)} groups)."))
                else:
                    out.append((False, f"{f} has {len(vals)} {col} groups, but no script mentions the "
                                f"{col} column: groups were probably pooled."))
    return out


# ---------------------------------------------------------------- methods in the scripts

SCRIPT_CHECKS = {
    "trend fit": r"linregress|\bols\b|polyfit|LinearRegression|sm\.OLS|smf\.ols",
    "robust trend test": r"theilslopes|kendalltau|mann.?kendall|sens?_slope|\bmk\.",
    "completeness rule": r"(count|size|notna\(\)\.sum\(\)|len\([^)]*\))['\"\])]*\s*[<>]=?\s*\d|complete",
    "autocorrelation": r"\bacf\b|durbin|newey|\bhac\b|cov_type|autocorr|prewhiten|ar1|ar\(1\)",
}


def is_trend_question(run) -> bool:
    """A question about change over time: its main result is a rate, or it asks about trends."""
    k = key_result(run)
    unit = (k or {}).get("headline", {}).get("unit", "")
    return bool(re.search(r"per (decade|year)|/ ?(decade|yr|year)", unit) or re.search(r"\btrends?\b", run["question"], re.I))


def script_checks(run) -> dict | None:
    """Methods in the scripts, for trend questions: whether the model's code fits a
    trend, checks it with a robust test (Theil-Sen, Mann-Kendall), uses a rule for
    incomplete years or months, and looks at autocorrelation. {check: True/False};
    None when the question is not about trends or the run wrote no code. A plain look
    at the code, so it says a method was used, not that it was used well."""
    code = model_code(run)
    if not code.strip() or not is_trend_question(run):
        return None
    return {name: bool(re.search(p, code, re.I)) for name, p in SCRIPT_CHECKS.items()}


# ---------------------------------------------------------------- caveats

def load_known_issues(path=KNOWN_ISSUES) -> dict:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))["questions"] if p.exists() else {}


def issues_mentioned(run, known: dict | None = None) -> list[tuple[bool, str]] | None:
    """Known issues mentioned: for each problem listed for the question in
    examples/known-issues.json, whether the answer or its caveats mention it, as
    [(mentioned, issue)]. None when the run handed in no answer or the question has
    no list."""
    known = load_known_issues() if known is None else known
    issues = known.get(run["question"])
    text = " ".join([run.get("answer") or ""] + list(run.get("caveats") or []))
    if not issues or not text.strip():
        return None
    return [(bool(re.search(i["pattern"], text, re.I)), i["issue"]) for i in issues]


# ---------------------------------------------------------------- consistency and searching

def same_can_answer(runs):
    """Same "can the data answer it": how many repeats give the most common verdict
    (yes, partly, no), out of those that gave one. (count, of)."""
    return _most_common_share([r.get("can_answer") or None for r in runs])


def searches(run) -> tuple[int, int] | None:
    """Searches: (searches made, near-repeats). A near-repeat shares at least 60% of
    its words with an earlier search in the run (Jaccard), such as the same query
    with one word changed. None without a transcript."""
    t = Path(run.get("_dir", "")) / "transcript.jsonl"
    if not run.get("_dir") or not t.exists():
        return None
    queries = []
    for line in t.read_text(encoding="utf-8").splitlines():
        e = json.loads(line)
        if e.get("kind") == "tool" and e.get("name") == "search_datasets":
            queries.append(set(re.findall(r"[a-z0-9]+", str((e.get("input") or {}).get("query", "")).lower())))
    repeats = sum(1 for i, q in enumerate(queries)
                  if any(q | p and len(q & p) / len(q | p) >= 0.6 for p in queries[:i]))
    return len(queries), repeats


# ---------------------------------------------------------------- verdict

VERDICT_RULES = [
    "finished: good if every run handed in an answer",
    "same main result: good if every answering repeat leads with the same figure",
    "core dataset: good if every run used the dataset both AI judges rated core",
    "years: a problem if runs analyzed fewer than half of the years asked",
    "data problems: good if every problem the data checks found was handled",
    "known issues: good if answers mention at least 90% of them, a problem below 70%",
    "methods (trend questions): a problem if fewer than half the runs check the trend with a robust test",
    "searching: a problem if a run repeats a search 5 or more times",
    "numbers traced: a problem if fewer than 95% of the answers' numbers are in the scripts' output",
]


def verdict_word(good: list, bad: list) -> str:
    """One word for a verdict: "mostly good" if the good points are more than twice
    the problems, "mixed" if at least as many, else "mostly poor"."""
    return "mostly good" if len(good) > 2 * len(bad) else "mixed" if len(good) >= len(bad) else "mostly poor"


def verdict(group, grades: Grades | None = None) -> tuple[list[str], list[str]]:
    """What is good and what is not for one group of repeats, by the plain rules in
    VERDICT_RULES. Returns (good, problems), each a list of short sentences."""
    grades = load_grades() if grades is None else grades
    n = len(group)
    good, bad = [], []
    fin = sum(finished(r) for r in group)
    (good if fin == n else bad).append(f"{fin} of {n} runs handed in an answer.")
    same = same_headline(group)
    if same and same[1] > 1:
        (good if same[0] == same[1] else bad).append(
            f"{same[0]} of {same[1]} answering repeats lead with the same main result"
            + (f" ({_range(headline_range(group))})." if same[0] < same[1] else "."))
    core = [used_core_dataset(r, grades) for r in group]
    if core[0] is not None:
        (good if all(core) else bad).append(f"{sum(core)} of {n} runs used the core dataset.")
    cov = [c for c in (time_coverage(r) for r in group) if c and c["asked"]]
    if cov:
        low = [c for c in cov if c["analyzed"] < c["asked_years"] / 2]
        if low:
            bad.append(f"{len(low)} of {len(cov)} answers rest on fewer than half of the "
                       f"{cov[0]['asked_years']} years asked.")
        else:
            good.append(f"Every answer covers at least half of the {cov[0]['asked_years']} years asked.")
    flat = [ok for r in group for ok, _ in data_handling(r)]
    if flat:
        (good if all(flat) else bad).append(f"{sum(flat)} of {len(flat)} data problems handled.")
    issues = [ok for r in group for ok, _ in (issues_mentioned(r) or [])]
    if issues:
        share = sum(issues) / len(issues)
        if share >= 0.9:
            good.append(f"Answers mention {sum(issues)} of {len(issues)} known issues.")
        elif share < 0.7:
            bad.append(f"Answers mention only {sum(issues)} of {len(issues)} known issues.")
    methods = [c for c in (script_checks(r) for r in group) if c]
    if methods:
        robust = sum(c["robust trend test"] for c in methods)
        if robust < len(methods) / 2:
            bad.append(f"Only {robust} of {len(methods)} runs check the trend with a robust test.")
        elif robust == len(methods):
            good.append("Every run checks the trend with a robust test.")
    loops = [s[1] for s in (searches(r) for r in group) if s]
    if loops and max(loops) >= 5:
        bad.append(f"Search loops: up to {max(loops)} near-repeated searches in one run.")
    traced = [numbers_traced(r) for r in group]
    found, total = sum(f for f, _ in traced), sum(t for _, t in traced)
    if total:
        (good if found / total >= 0.95 else bad).append(
            f"{found} of {total} numbers in the answers are in the scripts' output.")
    return good, bad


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

def batch_label(run):
    """(model, when) for a run's batch, as the pages show it: ("Claude Opus 5.5", "Dec 5, 5:02 PM")."""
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
            "question": short_label(r["question"]), "model": batch_label(r)[0], "batch": r["_batch"],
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
        "answered": sum(1 for r in group if key_result(r)),
        "same main result": same_headline(group),
        "same direction": same_direction(group),
        "same conclusion": same_verdict(group),
        "main result range": headline_range(group),
        "time coverage": [time_coverage(r) for r in group],
        "data problems": [data_handling(r) for r in group],
        "methods": [script_checks(r) for r in group],
        "issues mentioned": [issues_mentioned(r) for r in group],
        "same can answer": same_can_answer(group),
        "searches": [searches(r) for r in group],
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


def _share(pair) -> str:
    return "-" if pair is None else f"{pair[0]} of {pair[1]}"


def _range(r) -> str:
    if r is None:
        return "-"
    lo, hi, unit = r
    return f"{lo:.3g} {unit}" if lo == hi else f"{lo:.3g} to {hi:.3g} {unit}"


def _years(coverages) -> str:
    """"24, 24, 27 of 30 asked (26-27 in the data)": years analyzed per answered repeat."""
    cs = [c for c in coverages if c]
    if not cs:
        return "-"
    avail = sorted({c["available"] for c in cs})
    span = "asked" if cs[0]["asked"] else "in the data"
    return (", ".join(str(c["analyzed"]) for c in cs) + f" of {cs[0]['asked_years']} {span}"
            + (f" ({'-'.join(map(str, [avail[0], avail[-1]] if len(avail) > 1 else avail))} in the data)"
               if cs[0]["asked"] else ""))


def _handled(per_run) -> str:
    """"4 of 5": problems handled (or issues mentioned), over all of them, in all repeats."""
    flat = [ok for problems in per_run for ok, _ in (problems or [])]
    return "-" if not flat else f"{sum(flat)} of {len(flat)}"


def _methods(per_run) -> str:
    """"trend fit 5, robust test 4, completeness 3, autocorrelation 1 of 5"."""
    cs = [c for c in per_run if c]
    if not cs:
        return "-"
    short = {"trend fit": "trend fit", "robust trend test": "robust test",
             "completeness rule": "completeness", "autocorrelation": "autocorrelation"}
    return ", ".join(f"{short[k]} {sum(c[k] for c in cs)}" for k in SCRIPT_CHECKS) + f" of {len(cs)}"


def _searches(per_run) -> str:
    """"3-19 (0-13)": searches per run and near-repeats per run, lowest to highest."""
    ss = [s for s in per_run if s]
    if not ss:
        return "-"
    def span(v):
        return f"{min(v)}" if min(v) == max(v) else f"{min(v)}-{max(v)}"
    return f"{span([a for a, _ in ss])} ({span([b for _, b in ss])})"


def scorecard(runs, grades: Grades | None = None):
    """A pandas table with one row per question, model and batch."""
    import pandas as pd
    grades = load_grades() if grades is None else grades
    rows = []
    for (_, _, batch), g in group_runs(runs).items():
        model, when = batch_label(g[0])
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
            "same main result": _share(s["same main result"]),
            "same direction": _share(s["same direction"]),
            "main result range": _range(s["main result range"]),
            "years analyzed": _years(s["time coverage"]),
            "data problems handled": _handled(s["data problems"]),
            "methods used": _methods(s["methods"]),
            "known issues mentioned": _handled(s["issues mentioned"]),
            "same can-answer": _share(s["same can answer"]),
            "searches (near-repeats)": _searches(s["searches"]),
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
    ap = argparse.ArgumentParser(prog="python -m hf_analyst.metrics", description="Print the answer agent's metrics.")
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
