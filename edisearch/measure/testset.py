"""A larger EDI test set: each dataset asked for twice, in its own words and in different words.

    python -m edisearch.measure.testset --show     the sampled datasets, to write questions for
    python -m edisearch.measure.testset --check    how many of each question's words its dataset uses
    ... --set heldout                              the same for the held-out set

Two sets, made the same way:
- first: 40 datasets, seed 20261206, `data/testset_ai.jsonl`. The hybrid
  searches' word weight (edisearch.index.store.LEX_WEIGHT) was tuned on it.
- heldout: 40 other datasets, seed 20261209, none of the first set's series,
  `data/testset_heldout.jsonl`. Written after the tuning, to check it.

The 17 hand-written Harvard Forest queries have only 7 in different words, too
few to tell searches apart. This set adds N datasets from the rest of EDI, chosen
at random with a fixed seed so that anyone gets the same ones:

- not Harvard Forest (already tested), at most PER_SCOPE per site, so the topics
  are spread out;
- an abstract of at least MIN_ABSTRACT characters, so there is something to ask about.

For each dataset `data/testset_ai.jsonl` holds two questions. How they were
written, checked and revised: `data/testset_ai.md`.


- own words: what someone who knows the dataset would type, using its terms;
- different words: what a researcher who has never seen it would ask, avoiding
  the words of its title and its rarer terms.

These questions are written by an AI (Claude), not by people, and are reported as
their own kinds of question, never mixed with the hand-written ones. `--check`
measures word overlap: the share of a question's content words found in the
dataset's title, abstract and keywords. Different-words questions should score low;
any above DIFFERENT_MAX is flagged for rewording.

One target per question. A dataset often has near-twins (the same survey another
year, another lake); a search that returns a twin first scores a miss here.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys

from edisearch.index import store
from edisearch.paths import DATA

N = 40
SEED = 20261206
PER_SCOPE = 4
MIN_ABSTRACT = 200
# The 7 hand-written Harvard Forest paraphrases overlap their targets 0.00-0.60,
# mean 0.33 (10 natural queries: mean 0.75). Different-words questions here should
# be at least as different: none above 0.50.
DIFFERENT_MAX = 0.50
QUESTIONS = DATA / "testset_ai.jsonl"
SETS = {"first": (SEED, QUESTIONS),
        "heldout": (20261209, DATA / "testset_heldout.jsonl")}
WRITTEN_BY = "Claude Opus 5.5 (AI)"

_STOP = set("""a an and are as at be by can data dataset datasets do does for from has have how
in into is it its of on or over that the their there these this those to was were what when
where which who why with within without about across after all any between both during each
more than then they them through under used using via vs we what whose will would""".split())
_WORD = re.compile(r"[a-z][a-z0-9\-]+")


def series(pid: str) -> str:
    parts = pid.split(".")
    return ".".join(parts[:-1]) if len(parts) >= 3 and parts[-1].isdigit() else pid


def sample(which: str = "first") -> list:
    """The N datasets of a test set, the same every time."""
    seed = SETS[which][0]
    skip = {series(r.id) for r in sample("first")} if which != "first" else set()
    records = store.load_records()
    scope_of = store._CACHE_SCOPES
    pool = sorted((r for r in records
                   if scope_of.get(r.id) != "knb-lter-hfr" and len(r.abstract) >= MIN_ABSTRACT),
                  key=lambda r: r.id)
    random.Random(seed).shuffle(pool)
    chosen, per_scope, seen = [], {}, set(skip)
    for r in pool:
        s = scope_of.get(r.id)
        if per_scope.get(s, 0) >= PER_SCOPE or series(r.id) in seen:
            continue
        chosen.append(r)
        per_scope[s] = per_scope.get(s, 0) + 1
        seen.add(series(r.id))
        if len(chosen) == N:
            break
    return chosen


def _stem(w: str) -> str:
    for suffix in ("ies", "es", "s"):
        if w.endswith(suffix) and len(w) > len(suffix) + 3:
            return w[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return w


def content_words(text: str) -> set[str]:
    return {_stem(w) for w in _WORD.findall(text.lower()) if w not in _STOP}


def overlap(question: str, record) -> float:
    """Share of the question's content words found in the dataset's title, abstract, keywords."""
    q = content_words(question)
    if not q:
        return 0.0
    doc = content_words(" ".join([record.title, record.abstract, " ".join(record.keywords)]))
    return len(q & doc) / len(q)


def load_questions(which: str = "first") -> list[dict]:
    path = SETS[which][1]
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def show(which: str = "first") -> None:
    for i, r in enumerate(sample(which), 1):
        print(f"### {i}. {series(r.id)}  [{store._CACHE_SCOPES.get(r.id)}]")
        print(f"TITLE: {r.title}")
        print(f"KEYWORDS: {', '.join(r.keywords[:15])}")
        print(f"ABSTRACT: {' '.join(r.abstract.split())[:900]}")
        print()


def check(which: str = "first") -> int:
    by_series = {series(r.id): r for r in store.load_records()}
    wanted = [series(r.id) for r in sample(which)]
    qs = {q["dataset"]: q for q in load_questions(which)}
    missing = [s for s in wanted if s not in qs]
    flagged = 0
    totals = {"own_words": [], "different_words": []}
    print("| Dataset | Own words | Different words | Different-words question |")
    print("|---|---:|---:|---|")
    for s in wanted:
        if s not in qs:
            continue
        rec = by_series[s]
        o, d = overlap(qs[s]["own_words"], rec), overlap(qs[s]["different_words"], rec)
        totals["own_words"].append(o)
        totals["different_words"].append(d)
        flag = d > DIFFERENT_MAX
        flagged += flag
        print(f"| {s} | {o:.2f} | {d:.2f}{' **too close**' if flag else ''} | "
              f"{qs[s]['different_words']} |")
    for kind, xs in totals.items():
        if xs:
            print(f"\nMean overlap, {kind.replace('_', ' ')}: {sum(xs) / len(xs):.2f} (n={len(xs)})")
    if missing:
        print(f"\nNo questions yet for {len(missing)} sampled datasets: {', '.join(missing)}")
    extra = set(qs) - set(wanted)
    if extra:
        print(f"\nQuestions for datasets not in the sample: {', '.join(sorted(extra))}")
    print(f"\n{flagged} different-words questions above {DIFFERENT_MAX} overlap")
    return 1 if (missing or extra or flagged) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--set", default="first", choices=list(SETS))
    a = ap.parse_args(argv)
    if a.show:
        show(a.set)
        return 0
    return check(a.set)


if __name__ == "__main__":
    sys.exit(main())
