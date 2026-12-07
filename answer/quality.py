"""One page per question: how good are the agent's analyses?

    python -m answer.quality examples                  pages in runs/quality-pages/
    python -m answer.quality examples runs --out <folder>

Each page is Markdown, with links to every run's answer.md and scripts. Every
number on it comes from answer/metrics.py; the pages are generated, so they are
not committed (rebuild them with the command above).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

from answer import datachecks, metrics
from answer.config import RUNS

GRADE_WORD = {3: "core", 2: "useful", 1: "marginal", 0: "not relevant"}


def _link(target: Path, page_dir: Path, text: str) -> str:
    rel = Path(os.path.relpath(os.path.abspath(target), os.path.abspath(page_dir))).as_posix()
    return f"[{text}]({rel.replace(' ', '%20')})"


def _slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


def _run_name(r) -> str:
    model = "Claude" if "opus" in (r.get("model") or "") else ("gpt-oss" if "gpt-oss" in (r.get("model") or "") else r.get("model"))
    return f"{model} {r['_dir'].name[:15]}" + (f" #{r['repeat']}" if r.get("repeat") else "")


def page(question: str, runs: list[dict], out_dir: Path, grades) -> str:
    label = metrics.short_label(question)
    groups = {k: g for k, g in metrics.group_runs(runs).items()}
    card = metrics.scorecard(runs, grades)
    L = [f"# {label}: how good are the agent's analyses?", "",
         f"**Question:** {question}", "",
         f"{len(runs)} runs. Made by `python -m answer.quality` on {time.strftime('%Y-%m-%d')}; "
         "every number comes from answer/metrics.py. The measures say what the runs did and "
         "whether they agree; whether an answer is right is for people who know the data.", ""]

    # verdict first
    L += ["## Verdict", "", "What is good and what is not, for each model and batch, by the rules listed "
          "at the end of this page.", ""]
    for (_, _, _), g in groups.items():
        model, when = metrics._label(g[0])
        good, bad = metrics.verdict(g, grades)
        L += [f"**{model}, {when}** ({len(g)} run{'s' if len(g) > 1 else ''}): "
              + ("mostly good." if len(good) > 2 * len(bad) else "mixed." if len(good) >= len(bad) else "mostly poor."), ""]
        L += [f"{i}. Good: {s}" for i, s in enumerate(good, 1)]
        L += [f"{i}. Problem: {s}" for i, s in enumerate(bad, len(good) + 1)] + [""]

    # 1. scorecard
    L += ["## 1. Summary", "", "One row per model and batch of repeats. Results:", ""]
    for cols in (["model", "when", "runs", "finished", "same main result", "same direction", "main result range",
                  "relevant read", "years analyzed", "data problems handled", "known issues mentioned"],
                 ["model", "when", "runs", "methods used", "same can-answer", "searches (near-repeats)",
                  "numbers traced", "median seconds", "median cost $"]):
        L += ["| # | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
        for i, row in enumerate(card.to_dict("records"), 1):
            L.append(f"| {i} | " + " | ".join(str(row[c]) for c in cols) + " |")
        L += ["", "How the runs worked:", ""] if cols[3] == "finished" else [""]

    # 2. main result of each run
    L += ["## 2. Main result of each run", "",
          "The figure each answer gives as its answer (read from the answer for saved runs, "
          "reported by the agent in final_answer for new ones).", "",
          "| # | Run | Main result | Data, years | Direction | Conclusion |", "|---|---|---|---|---|---|"]
    for i, r in enumerate(sorted(runs, key=lambda r: (r["_batch"], r.get("repeat") or 0)), 1):
        k = metrics.key_result(r)
        run_link = _link(r["_dir"] / "answer.md", out_dir, _run_name(r))
        if not k:
            L.append(f"| {i} | {run_link} | no answer ({metrics.how_it_ended(r)}) | | | |")
            continue
        h = k["headline"]
        yrs = f"{h['years'][0]} to {h['years'][1]}" if h.get("years") else ""
        L.append(f"| {i} | {run_link} | {h['value']:g} {h['unit']}: {h['what']} | {h['dataset']}, {yrs} | "
                 f"{k.get('direction') or ''} | {k.get('verdict') or ''} |")
    L.append("")
    est = {}
    for (_, _, _), g in groups.items():
        for name, (lo, hi, n) in metrics.estimate_ranges(g).items():
            est.setdefault(name, []).append((metrics._label(g[0]), lo, hi, n))
    if est:
        L += ["The same quantity across repeats:", "",
              "| # | Quantity | Model, batch | Lowest | Highest | Runs |", "|---|---|---|---|---|---|"]
        i = 0
        for name, rows in est.items():
            for (model, when), lo, hi, n in rows:
                i += 1
                L.append(f"| {i} | {name} | {model}, {when} | {lo:g} | {hi:g} | {n} |")
        L.append("")

    # 3. datasets
    g = grades[question]
    relevant = metrics.relevant_datasets(question, grades)
    L += ["## 3. Datasets", "",
          f"Relevant datasets: the two AI judges' grades (0 to 3) add up to 4 or more: {len(relevant)} datasets. "
          "Read: a script's code names the dataset. Seen: a search showed it to the agent.", ""]
    if relevant:
        L += ["| # | Dataset | Grades | Read by | Seen, not read by |", "|---|---|---|---|---|"]
        read = Counter(d for r in runs for d in metrics.datasets_read(r))
        seen = Counter(d for r in runs for d in metrics.relevant_seen_not_read(r, grades))
        for i, d in enumerate(sorted(relevant, key=lambda d: (-sum(g[d]), d)), 1):
            a, b = g[d]
            L.append(f"| {i} | {d} | {GRADE_WORD[a]} + {GRADE_WORD[b]} | {read[d]} of {len(runs)} runs | "
                     f"{seen[d]} of {len(runs)} runs |")
        L.append("")
    other = Counter(d for r in runs for d in metrics.datasets_read(r) if d not in relevant)
    if other:
        L += ["Datasets read that are not relevant by these grades: "
              + ", ".join(f"{d} ({n} run{'s' if n > 1 else ''})" for d, n in other.most_common()) + ".", ""]

    # 4. years
    L += ["## 4. Years", ""]
    asked = next((metrics.years_asked(r) for r in runs if metrics.years_asked(r)), None)
    L += [f"Years asked: {asked[0]} to {asked[1]} ({asked[1] - asked[0] + 1} years)." if asked
          else "The question sets no time span, so coverage is against all years in the data.", ""]
    L += ["| # | Run | Main result's years | Years asked | In the data, inside that span | Analyzed | In the data but not analyzed |",
          "|---|---|---|---|---|---|---|"]
    i = 0
    for r in sorted(runs, key=lambda r: (r["_batch"], r.get("repeat") or 0)):
        c = metrics.time_coverage(r)
        if not c:
            continue
        i += 1
        h = metrics.key_result(r)["headline"]
        missing = c["available_not_analyzed"]
        L.append(f"| {i} | {_run_name(r)} | {h['years'][0]} to {h['years'][1]} | {c['asked_years']} | "
                 f"{c['available']} | {c['analyzed']} | {_years_text(missing)} |")
    L.append("")
    tables = sorted({t for r in runs for t in metrics.tables_read(r)})
    if tables:
        L += ["Years in each table the runs read (from the data; a dataset's description can claim more):", "",
              "| # | Table | Years | Missing years in between |", "|---|---|---|---|"]
        for i, (d, f) in enumerate(tables, 1):
            p = datachecks.profile(d, f)
            span = f"{p.span[0]} to {p.span[1]}" if p.span else (p.error or "no year column")
            L.append(f"| {i} | {d}/{f} | {span} | {_years_text(p.gaps())} |")
        L.append("")

    # 5. data problems
    L += ["## 5. Data problems and how the runs handled them", ""]
    warn = []
    for d, f in tables:
        warn += datachecks.describe(datachecks.profile(d, f))[1:]
    if warn:
        L += ["Found in the tables:", ""] + [f"{i}. {w}" for i, w in enumerate(warn, 1)] + [""]
        L += ["| # | Run | Handled? | What the scripts did |", "|---|---|---|---|"]
        i = 0
        for r in sorted(runs, key=lambda r: (r["_batch"], r.get("repeat") or 0)):
            for ok, text in metrics.data_handling(r):
                i += 1
                L.append(f"| {i} | {_link(r['_dir'], out_dir, _run_name(r))} | {'yes' if ok else '**no**'} | {text} |")
        L.append("")
    else:
        L += ["No problems found by these checks in the tables the runs read.", ""]

    ordered = sorted(runs, key=lambda r: (r["_batch"], r.get("repeat") or 0))

    # 6. methods
    checks = [(r, metrics.script_checks(r)) for r in ordered]
    checks = [(r, c) for r, c in checks if c]
    if checks:
        names = list(metrics.SCRIPT_CHECKS)
        L += ["## 6. Methods in the scripts", "",
              "Whether the model's code uses each method (a plain look at the code: used, not necessarily used well).", "",
              "| # | Run | " + " | ".join(names) + " |", "|---" * (len(names) + 2) + "|"]
        for i, (r, c) in enumerate(checks, 1):
            L.append(f"| {i} | {_run_name(r)} | " + " | ".join("yes" if c[n] else "no" for n in names) + " |")
        L.append("")

    # 7. known issues
    known = metrics.load_known_issues().get(question) or []
    if known:
        L += ["## 7. Known issues mentioned in the answers", "",
              "Problems a good answer should mention (examples/known-issues.json, written by Claude, not yet "
              "checked by a person), and which answers or caveats mention each.", ""]
        L += [f"{i}. {k['issue']}" for i, k in enumerate(known, 1)] + [""]
        L += ["| # | Run | " + " | ".join(f"issue {j}" for j in range(1, len(known) + 1)) + " |",
              "|---" * (len(known) + 2) + "|"]
        i = 0
        for r in ordered:
            m = metrics.issues_mentioned(r)
            if m:
                i += 1
                L.append(f"| {i} | {_run_name(r)} | " + " | ".join("yes" if ok else "**no**" for ok, _ in m) + " |")
        L.append("")

    # 8. consistency and searching
    L += ["## 8. Can-answer verdicts and searching", "",
          "| # | Run | Can the data answer it? | Searches | Near-repeated searches |", "|---|---|---|---|---|"]
    for i, r in enumerate(ordered, 1):
        s = metrics.searches(r) or ("-", "-")
        L.append(f"| {i} | {_run_name(r)} | {r.get('can_answer') or '-'} | {s[0]} | {s[1]} |")
    L.append("")

    # 9. what the measures mean
    L += ["## 9. What each measure means", ""]
    for i, f in enumerate([metrics.finished, metrics.same_headline, metrics.same_direction,
                           metrics.headline_range, metrics.relevant_read, metrics.time_coverage,
                           metrics.data_handling, metrics.script_checks, metrics.issues_mentioned,
                           metrics.same_can_answer, metrics.searches, metrics.numbers_traced], 1):
        first = " ".join((f.__doc__ or "").split("\n\n")[0].split())
        L.append(f"{i}. **{f.__name__}**: {first}")
    L += ["", "Rules for the verdict at the top:", ""] + [f"{i}. {r}" for i, r in enumerate(metrics.VERDICT_RULES, 1)]
    L.append("")
    return "\n".join(L)


NUMBER_WORDS = {0: ["no ", "none", "zero"], 1: ["one"], 2: ["two"], 3: ["three"], 4: ["four"], 5: ["five"]}


def _source_sentence(answer: str, value, unit: str = "") -> str:
    """The sentence of the answer that states the main result's value (or, for a
    rate per decade, the same rate per year)."""
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", answer.replace("\n", " "))
    keys = [f"{value:g}"] + (NUMBER_WORDS.get(value, []) if float(value).is_integer() else [])
    for s in sentences:
        if any(re.search(rf"(?<![\d.]){re.escape(k)}(?![\d])", s, re.I) for k in keys):
            return s.strip()
    if "per decade" in unit:
        per_year = f"{value / 10:g}"
        for s in sentences:
            if re.search(rf"(?<![\d.]){re.escape(per_year)}", s):
                return s.strip() + f" [the answer gives {per_year} per year; extracted as per decade]"
    return "(no sentence states this value; first sentence: " + (sentences[0].strip() if sentences else "") + ")"


def review_page(runs: list[dict], out_dir: Path) -> str:
    """A page for a person to check the two hand-written files: each main result in
    examples/key-results.json next to the sentence it came from, and each known
    issue in examples/known-issues.json with the words that count as a mention."""
    L = ["# Check the hand-written inputs", "",
         "Two files were written by Claude, not by a script, and need a person's check:", "",
         "1. **Main results** (examples/key-results.json): for each saved run, the figure its answer gives "
         "as its answer. Check that the extracted figure matches the quoted sentence.",
         "2. **Known issues** (examples/known-issues.json): problems a good answer should mention. Check "
         "that each issue is right, and that the quoted words really mention it.", "",
         "Tick a box by changing `[ ]` to `[x]`. About 15 minutes for both.", ""]
    key = metrics.load_key_results()["runs"]
    known = metrics.load_known_issues()
    by_q = {}
    for r in runs:
        by_q.setdefault(r["question"], []).append(r)
    for q, rs in sorted(by_q.items(), key=lambda kv: kv[1][0]["_q"]):
        L += [f"## {metrics.short_label(q)}", "", f"**Question:** {q}", "", "### Main results", ""]
        i = 0
        for r in sorted(rs, key=lambda r: (r["_batch"], r.get("repeat") or 0)):
            k = key.get(r["_dir"].name)
            if not k:
                continue
            i += 1
            h = k["headline"]
            L += [f"{i}. **{_run_name(r)}** ({_link(r['_dir'] / 'answer.md', out_dir, 'answer')})",
                  f"    1. Extracted: **{h['value']:g} {h['unit']}**: {h['what']}; data {h['dataset']}, "
                  f"{h['years'][0]} to {h['years'][1]}; direction: {k.get('direction')}; "
                  f"conclusion: {k.get('verdict')}.",
                  f"    2. The answer says: \"{_source_sentence(r.get('answer') or '', h['value'], h['unit'])}\"",
                  "    3. [ ] right  [ ] wrong, because: ", ""]
        issues = known.get(q) or []
        if issues:
            L += ["### Known issues", ""]
            for j, issue in enumerate(issues, 1):
                L += [f"{j}. **{issue['issue']}**  [ ] right issue  [ ] not an issue", ""]
                n = 0
                for r in sorted(rs, key=lambda r: (r["_batch"], r.get("repeat") or 0)):
                    text = " ".join([r.get("answer") or ""] + list(r.get("caveats") or []))
                    if not text.strip():
                        continue
                    n += 1
                    m = re.search(issue["pattern"], text, re.I)
                    said = (f"mentioned: \"...{text[max(0, m.start() - 60):m.end() + 60].strip()}...\"  "
                            "[ ] really mentions it  [ ] does not") if m else "not mentioned"
                    L.append(f"    {n}. {_run_name(r)}: {said}")
                L.append("")
    return "\n".join(L)


def _years_text(years) -> str:
    """[2001, 2002, 2003, 2007] -> "2001-2003, 2007"."""
    if not years:
        return "none"
    parts, start = [], years[0]
    for a, b in zip(years, years[1:] + [None]):
        if b != a + 1:
            parts.append(str(start) if start == a else f"{start}-{a}")
            start = b
    return ", ".join(parts)


def build(folders, out_dir: Path) -> list[Path]:
    runs = metrics.load_runs(*folders)
    grades = metrics.load_grades()
    out_dir.mkdir(parents=True, exist_ok=True)
    by_q = {}
    for r in runs:
        by_q.setdefault(r["question"], []).append(r)
    written = []
    for q, rs in sorted(by_q.items(), key=lambda kv: kv[1][0]["_q"]):
        p = out_dir / f"{_slug(metrics.short_label(q))}.md"
        p.write_text(page(q, rs, out_dir, grades), encoding="utf-8")
        written.append(p)
    p = out_dir / "check-hand-written-inputs.md"
    p.write_text(review_page(runs, out_dir), encoding="utf-8")
    written.append(p)
    return written


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m answer.quality", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="+", help="folders holding run folders, such as examples")
    ap.add_argument("--out", type=Path, default=RUNS / "quality-pages")
    a = ap.parse_args(argv)
    for p in build(a.folders, a.out):
        print(f"Wrote {p}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
