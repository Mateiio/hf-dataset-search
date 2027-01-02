"""A short report on the AI-written questions of the new sets, and the skim sample for the user.

    python -m edisearch.measure.question_report     writes local/expansion/question-report.md; prints its path

For each of the training (new datasets), validation and test sets (data/testset_expansion.md,
Step 3): how far the questions' words are from their datasets' (word overlap, as in
`testset --check`), their length, what the rewording pass changed
(data/testset_rewording.jsonl), the words the paraphrased questions use most, and the
pairs of paraphrased questions in a set that share the most words (questions that could
be confused with each other). Then the skim sample: EXPANSION_SKIM_N datasets per set,
drawn with EXPANSION_SKIM_SEED, each with its title, both questions and, if reworded,
the draft. Everything is computed from committed files, so the report is regenerable and
stays out of git.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from itertools import combinations
from statistics import mean

from hf_search.settings import EXPANSION_SKIM_N as SKIM_N, EXPANSION_SKIM_SEED as SKIM_SEED
from edisearch.measure import testset, write_questions
from edisearch.paths import ROOT

OUT = ROOT / "local" / "expansion" / "question-report.md"
TOP_WORDS = 15
TOP_PAIRS = 5


def rewordings(which: str) -> dict[str, dict]:
    if not write_questions.REWORDING.exists():
        return {}
    rows = [json.loads(l) for l in write_questions.REWORDING.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["dataset"]: r for r in rows if r["set"] == which}


def skim(which: str, n: int = SKIM_N, seed: int = SKIM_SEED) -> list[str]:
    """The datasets of the skim sample, in the set's order."""
    wanted = [q["dataset"] for q in testset.load_questions(which)]
    chosen = set(random.Random(seed).sample(sorted(wanted), min(n, len(wanted))))
    return [s for s in wanted if s in chosen]


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def section(which: str, records: dict) -> list[str]:
    qs = testset.load_questions(which)
    if not qs:
        return [f"## {testset.SET_LABELS[which].capitalize()}", "", "No questions yet.", ""]
    rw = rewordings(which)
    own = [testset.overlap(q["own_words"], records[q["dataset"]]) for q in qs]
    diff = [testset.overlap(q["different_words"], records[q["dataset"]]) for q in qs]
    kept = [r for r in rw.values() if r["kept"] == "reworded"]
    words = Counter(w for q in qs for w in testset.content_words(q["different_words"]))
    bags = {q["dataset"]: testset.content_words(q["different_words"]) for q in qs}
    pairs = sorted(((jaccard(bags[a], bags[b]), a, b) for a, b in combinations(bags, 2)), reverse=True)
    text = {q["dataset"]: q["different_words"] for q in qs}
    out = [f"## {testset.SET_LABELS[which].capitalize()}", "",
           f"{len(qs)} datasets, two questions each.", "",
           "| | Metadata terms | Paraphrased |", "|---|---:|---:|",
           f"| Word overlap with the dataset, mean | {mean(own):.2f} | {mean(diff):.2f} |",
           f"| Word overlap, highest | {max(own):.2f} | {max(diff):.2f} |",
           f"| Words per question, mean | {mean(len(q['own_words'].split()) for q in qs):.1f} | "
           f"{mean(len(q['different_words'].split()) for q in qs):.1f} |", "",
           f"Rewording pass: {len(rw)} paraphrased questions sent, {len(kept)} rewordings kept."
           + (f" Their overlap went from a mean of {mean(r['draft_overlap'] for r in kept):.2f} "
              f"to {mean(r['reworded_overlap'] for r in kept):.2f}." if kept else ""), "",
           f"Words the paraphrased questions use most (in how many questions): "
           + ", ".join(f"{w} ({c})" for w, c in words.most_common(TOP_WORDS)) + ".", "",
           "Paraphrased questions most alike (share of their content words in common):", ""]
    for j, a, b in pairs[:TOP_PAIRS]:
        note = " (they differ only in their numbers, such as the year)" if j == 1.0 and text[a] != text[b] else ""
        out += [f"- {j:.2f}{note}: {a}, \"{text[a]}\"; {b}, \"{text[b]}\""]
    return out + [""]


def skim_section(which: str, records: dict) -> list[str]:
    qs = {q["dataset"]: q for q in testset.load_questions(which)}
    rw = rewordings(which)
    out = [f"## Skim sample: {testset.SET_LABELS[which]}", ""]
    for i, s in enumerate(skim(which), 1):
        q, rec = qs[s], records[s]
        out += [f"{i}. {s}: {rec.title}",
                f"   - Metadata terms: {q['own_words']}",
                f"   - Paraphrased: {q['different_words']}"]
        if s in rw and rw[s]["kept"] == "reworded":
            out += [f"   - Draft before rewording: {rw[s]['draft']}"]
    return out + [""]


def report() -> str:
    records = testset.by_series()
    lines = ["# The AI-written questions of the new sets", "",
             "Word overlap: the share of a question's content words found in its dataset's title, "
             "abstract and keywords (limits for the paraphrased questions: none above 0.50, "
             "a mean of at most 0.33 per set).", ""]
    for which in testset.EXPANSION:
        lines += section(which, records)
    for which in testset.EXPANSION:
        if testset.load_questions(which):
            lines += skim_section(which, records)
    return "\n".join(lines)


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(report(), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
