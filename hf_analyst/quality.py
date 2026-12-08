"""One page per question: how good are the agent's analyses?

    python -m hf_analyst.quality examples                  pages in runs/quality-pages/
    python -m hf_analyst.quality examples runs --out <folder>

Each page is Markdown, with links to every run's answer.md and scripts. Every
number on it comes from hf_analyst/metrics.py; the pages are generated, so they are
not committed (rebuild them with the command above).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

from hf_analyst import datachecks, metrics, names, report
from hf_analyst.config import ROOT, RUNS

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
         f"{len(runs)} runs. Made by `python -m hf_analyst.quality` on {time.strftime('%Y-%m-%d')}; "
         "every number comes from hf_analyst/metrics.py. The measures say what the runs did and "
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
        L.append(f"| {i} | {run_link} | {h['value']:.3g} {h['unit']}: {h['what']} | {h['dataset']}, {yrs} | "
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
                L.append(f"| {i} | {name} | {model}, {when} | {lo:.3g} | {hi:.3g} | {n} |")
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
              "Problems a good answer should mention (examples/known-issues.json), and which answers or "
              "caveats mention each.", ""]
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


def _printed_line(run_dir: Path, value, unit: str = ""):
    """The last line the run's scripts printed that holds the main result's value
    (rounded as the value is written), or the same rate per year for a rate per
    decade: (output file, line, note) or None."""
    shown = f"{value:g}"
    decimals = len(shown.split(".")[1]) if "." in shown and "e" not in shown else 0
    wanted = [(abs(value), decimals, "")]
    if "per decade" in unit:
        wanted.append((abs(value) / 10, decimals + 1, " (printed per year)"))
    hit = None
    for out in sorted(run_dir.glob("step-*.out.txt")):
        for line in out.read_text(encoding="utf-8", errors="replace").splitlines():
            for _, v, _ in report._numbers(line, strict=False):
                if any(abs(abs(v) - w) <= 0.5 * 10 ** -d + 1e-12 for w, d, _ in wanted[:1]):
                    hit = (out, line, "")
                    break
                if any(abs(abs(v) - w) <= 0.5 * 10 ** -d + 1e-12 for w, d, _ in wanted[1:]):
                    hit = (out, line, wanted[1][2])
                    break
    return hit


def _records() -> dict:
    global _RECORDS
    if _RECORDS is None:
        p = ROOT / "data" / "records.json"
        _RECORDS = {r["id"]: r for r in json.loads(p.read_text(encoding="utf-8"))} if p.exists() else {}
    return _RECORDS


_RECORDS = None


def _text(v) -> str:
    return " ".join(_text(x) for x in v) if isinstance(v, list) else str(v or "")


def evidence_lines(evidence: list[dict]) -> list[str]:
    """Plain sentences showing a known issue is real, from the data checks, the
    dataset descriptions or an archive search."""
    out = []
    for e in evidence or []:
        if "table" in e:
            d, f = e["table"]
            out += [f"Data check: {s}" for s in datachecks.describe(datachecks.profile(d, f))
                    if re.search(e.get("show", ""), s, re.I)]
        elif "metadata" in e:
            r = _records().get(e["metadata"], {})
            text = (_text(r.get("abstract")) + " " + _text(r.get("methods")) + " " + json.dumps(r.get("tables") or [])).replace("\n", " ")
            found = []
            for s in re.split(r'(?<=[.!?])\s+|",\s*"', text):
                s = re.sub(r"""[{}\[\]"']*(definition|title|text|name)["']*:\s*["']*""", "", s).strip(" \"'{}[],")
                if re.search(e["words"], s, re.I) and s not in found:
                    found.append(s)
            out += [f"Description of {e['metadata']} ({r.get('title', '?')}): \"{names.pseudonymize(s[:300])}\"" for s in found[:2]] \
                or [f"Description of {e['metadata']}: no sentence matches \"{e['words']}\"."]
        elif "search" in e:
            hits = [(k, r["title"]) for k, r in _records().items()
                    if re.search(e["search"], r["title"] + " " + _text(r.get("keywords")), re.I)]
            out.append(f"Archive search for \"{e['search']}\" in titles and keywords: "
                       + (f"{len(hits)} dataset(s): " + "; ".join(f"{k} {t}" for k, t in hits) if hits else "none found") + ".")
    return out


def _bold_match(text: str, pattern: str) -> str:
    m = re.search(pattern, text, re.I)
    if not m:
        return ""
    a, b = max(0, m.start() - 70), m.end() + 70
    return f"\"...{text[a:m.start()]}**{m.group(0)}**{text[m.end():b]}...\"".replace("\n", " ")


CODES = {"Soil temperature trends": "S", "Canopy nitrogen trends": "N", "Recent canopy openings": "O"}


def review_page(runs: list[dict], out_dir: Path) -> str:
    """A page for people to review what the measures rest on: every main result
    next to the answer's sentence and the script output that printed it, and every
    known issue next to the evidence that it is real and the words that count as
    a mention. Items the program could not confirm are listed first."""
    known = metrics.load_known_issues()
    by_q = {}
    for r in runs:
        by_q.setdefault(r["question"], []).append(r)

    sections, counts = [], []
    for q, rs in sorted(by_q.items(), key=lambda kv: kv[1][0]["_q"]):
        label = metrics.short_label(q)
        letter = CODES.get(label, f"Q{rs[0]['_q']}")
        items = []
        for r in sorted(rs, key=lambda r: (r["_batch"], r.get("repeat") or 0)):
            k = metrics.key_result(r)
            if not k or not k.get("headline"):
                continue
            h = k["headline"]
            source = "reported by the agent" if r.get("key_results") else "read from the answer (key-results.json)"
            sentence = _source_sentence(r.get("answer") or "", h["value"], h["unit"])
            printed = _printed_line(r["_dir"], h["value"], h["unit"])
            flags = []
            if sentence.startswith("(no sentence"):
                flags.append("no sentence of the answer states this value")
            elif "[the answer gives" in sentence:
                flags.append("the answer gives it per year; check the conversion")
            if not printed:
                flags.append("no script printed this value")
            items.append((flags, r, h, k, source, sentence, printed))
        items.sort(key=lambda t: not t[0])
        need = sum(1 for t in items if t[0])

        L = [f"## {label}", "", f"**Question:** {q}", "",
             f"### Main results: {len(items)}, of which {need} need your eyes", ""]
        for i, (flags, r, h, k, source, sentence, printed) in enumerate(items, 1):
            head = "**Check:** " + "; ".join(flags) + "." if flags else "Traced: the answer states it and a script printed it."
            L += [f"{i}. **{letter}-R{i}, {_run_name(r)}** ({_link(r['_dir'] / 'answer.md', out_dir, 'answer.md')}). {head}",
                  f"    1. Main result ({source}): **{h['value']:.3g} {h['unit']}**, {h['what']}; "
                  f"data {h['dataset']}, {h['years'][0]} to {h['years'][1]}; direction: {k.get('direction')}.",
                  f"    2. The answer says: \"{names.pseudonymize(sentence)}\""]
            if printed:
                out, line, note = printed
                L.append(f"    3. Printed by {_link(out.with_name(out.name.replace('.out.txt', '.py')), out_dir, out.name.replace('.out.txt', '.py'))}"
                         f"{note}: `{names.pseudonymize(line.strip())[:200]}` ({_link(out, out_dir, out.name)})")
            L.append("")

        issues = known.get(q) or []
        L += [f"### Known issues: {len(issues)}", ""]
        answered = [r for r in sorted(rs, key=lambda r: (r["_batch"], r.get("repeat") or 0))
                    if (r.get("answer") or "").strip() or r.get("caveats")]
        for j, issue in enumerate(issues, 1):
            ev = evidence_lines(issue.get("evidence"))
            L += [f"{j}. **{letter}-K{j}: {issue['issue']}**", "",
                  "    1. Is it real? " + ("Evidence:" if ev else "No data can show this; it is a judgment.")]
            L += [f"        {n}. {s}" for n, s in enumerate(ev, 1)]
            hits = []
            for r in answered:
                text = " ".join([r.get("answer") or ""] + list(r.get("caveats") or []))
                hits.append((r, _bold_match(text, issue["pattern"])))
            said = sum(1 for _, m in hits if m)
            L.append(f"    2. Mentioned by {said} of {len(hits)} answers (words that count: `{issue['pattern']}`):")
            L += [f"        {n}. {_run_name(r)}: " + (names.pseudonymize(m) if m else "not mentioned")
                  for n, (r, m) in enumerate(hits, 1)]
            L.append("")
        sections.append(L)
        counts.append((label, letter, len(items), need, len(issues),
                       sum(1 for i in issues if i.get("evidence"))))

    total_r = sum(c[2] for c in counts)
    total_need = sum(c[3] for c in counts)
    total_k = sum(c[4] for c in counts)
    H = ["# Review: main results and known issues", "",
         "The quality pages rest on two things a person should confirm: the **main result** of each answer, "
         "and the **known issues** a good answer should mention. This page shows the evidence for each, "
         "so each item takes seconds to check.", "",
         "## How to review", "",
         f"1. **Main results ({total_r}).** Each shows the figure, the answer's sentence that states it, and the "
         "script output line that printed it. Check that the three agree. Items marked **Check** are ones the "
         f"program could not confirm ({total_need} of {total_r}); they come first in each question.",
         f"2. **Known issues ({total_k}).** Each shows evidence that the problem is real (data checks, the dataset's "
         "description, or an archive search), then each answer's words that count as a mention, in bold. "
         "Check that the issue is real and that the bold words really mention it.",
         "3. **Reply in chat** with the item codes that are wrong (for example S-R3, O-K1) and why. "
         "Items you don't name count as confirmed.", "",
         "| Question | Codes | Main results | Need your eyes | Known issues | With evidence from data |",
         "|---|---|---:|---:|---:|---:|"]
    H += [f"| {label} | {letter}-R, {letter}-K | {n} | {need} | {k} | {e} |" for label, letter, n, need, k, e in counts]
    H.append("")
    return "\n".join(H + [line for s in sections for line in s])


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
    p = out_dir / "main-results-and-known-issues.md"
    p.write_text(review_page(runs, out_dir), encoding="utf-8")
    written.append(p)
    return written


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m hf_analyst.quality", description=__doc__,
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
