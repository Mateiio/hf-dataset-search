"""The search tuning set and the held-out set: each dataset asked for twice, in metadata terms and paraphrased.

    python -m edisearch.measure.testset --show     the set's datasets, as the question writer saw them
    python -m edisearch.measure.testset --check    how many of each question's words its dataset uses
    ... --set heldout                              the same for the held-out set
    ... --set train|validation|test [--batch K]    the new datasets of the training, validation
                                                   and test sets (data/testset_expansion.md),
                                                   all of them or batch K of EXPANSION_BATCH

Two sets, made the same way (the keys "first" and "heldout" name them in code and files):
- the search tuning set ("first"): 40 datasets, seed 20261206, `data/testset_ai.jsonl`.
  The hybrid searches' word weight (edisearch.index.store.LEX_WEIGHT) was tuned on it.
- the held-out set ("heldout"): 40 other datasets, seed 20261209, none of the search
  tuning set's series, `data/testset_heldout.jsonl`. Written after the tuning, to check it.

Both are fixed lists from then on (`datasets()`): drawing again from a newer corpus
can pick other datasets, so `sample(corpus=drawn_corpus())` draws from the corpus of
commit DRAWN_FROM, which gives the same lists.

The 17 Harvard Forest questions of the curated set have only 7 paraphrased, too
few to tell searches apart. This set adds N datasets from the rest of EDI, chosen
at random with a fixed seed so that anyone gets the same ones:

- not Harvard Forest (already tested), at most PER_SCOPE per site, so the topics
  are spread out;
- an abstract of at least MIN_ABSTRACT characters, so there is something to ask about.

For each dataset `data/testset_ai.jsonl` holds two questions. How they were
written, checked and revised: `data/testset_ai.md`.


- in metadata terms (field own_words): what someone who knows the dataset would
  type, using its terms;
- paraphrased (field different_words): what a researcher who has never seen it
  would ask, avoiding the words of its title and its rarer terms.

These questions are written by an AI (Claude), and are reported as their own
kinds of question, never mixed with the curated set. `--check` measures word
overlap: the share of a question's content words found in the dataset's title,
abstract and keywords. Paraphrased questions should score low;
any above DIFFERENT_MAX is flagged for rewording, and so is the set if their mean is
above DIFFERENT_MEAN_MAX. `--show` prints the first ABSTRACT_CHARS characters of
each abstract, as the question writer saw them.

The new sets (keys "train", "validation", "test"): the datasets the expansion drew
(edisearch.measure.draw_expansion, local/expansion/draw.json), in the draw's order,
which groups them by site. The training set's 80 earlier datasets keep their files
above; "train" here is its 420 new ones. Their questions are written in batches of
EXPANSION_BATCH (edisearch.measure.write_questions) into data/testset_train.jsonl,
data/testset_validation.jsonl and data/testset_test.jsonl; `--check` checks the
questions written so far and names the datasets still without questions. Once the
question files are complete they hold the lists, and the draw is no longer needed.

One target per question. A dataset often has near-twins (the same survey another
year, another lake); a search that returns a twin first scores a miss here.
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import re
import subprocess
import sys

from hf_search import eml
from hf_search.settings import (EXPANSION_BATCH as BATCH, TESTSET_ABSTRACT_CHARS as ABSTRACT_CHARS,
                                TESTSET_DIFFERENT_MAX as DIFFERENT_MAX,
                                TESTSET_DIFFERENT_MEAN_MAX as DIFFERENT_MEAN_MAX,
                                TESTSET_DRAWN_FROM as DRAWN_FROM,
                                TESTSET_HELDOUT_SEED, TESTSET_MIN_ABSTRACT as MIN_ABSTRACT,
                                TESTSET_N as N, TESTSET_PER_SCOPE as PER_SCOPE, TESTSET_SEED as SEED)
from edisearch.index import store
from edisearch.paths import DATA, ROOT

# N, SEED, PER_SCOPE, MIN_ABSTRACT, ABSTRACT_CHARS, DIFFERENT_MAX, DIFFERENT_MEAN_MAX:
# hf_search/settings.toml. The 7 paraphrased Harvard Forest questions of the curated set
# overlap their targets 0.00-0.60, mean 0.33 (10 in metadata terms: mean 0.75).
# Paraphrased questions here should be at least as different: none above 0.50
# (DIFFERENT_MAX), and a mean no higher than 0.33 (DIFFERENT_MEAN_MAX).
QUESTIONS = DATA / "testset_ai.jsonl"
SETS = {"first": (SEED, QUESTIONS),
        "heldout": (TESTSET_HELDOUT_SEED, DATA / "testset_heldout.jsonl")}
# The new sets: their datasets come from the draw until their question files are complete.
EXPANSION = {"train": DATA / "testset_train.jsonl",
             "validation": DATA / "testset_validation.jsonl",
             "test": DATA / "testset_test.jsonl"}
DRAW = ROOT / "local" / "expansion" / "draw.json"   # written by edisearch.measure.draw_expansion
WRITTEN_BY = "Claude Opus 5.5 (AI)"
# The paper's names for what a reader sees. The keys stay as they are in the data
# files and caches ("people" is the curated set in edisearch.measure.weight and rewrite).
SET_LABELS = {"first": "search tuning set", "heldout": "held-out set", "people": "curated set",
              "train": "training set (new datasets)", "validation": "validation set", "test": "test set"}
KIND_LABELS = {"own_words": "metadata terms", "different_words": "paraphrased", "people": "curated set"}
# The sets are fixed lists: the datasets in the files above. Both were drawn from the
# corpus committed in this git commit. The archive changes, so a draw from a newer
# corpus can pick other datasets; drawn_corpus() reads the original one back from git
# (commit DRAWN_FROM).

_STOP = set("""a an and are as at be by can data dataset datasets do does for from has have how
in into is it its of on or over that the their there these this those to was were what when
where which who why with within without about across after all any between both during each
more than then they them through under used using via vs we what whose will would""".split())
_WORD = re.compile(r"[a-z][a-z0-9\-]+")


def series(pid: str) -> str:
    parts = pid.split(".")
    return ".".join(parts[:-1]) if len(parts) >= 3 and parts[-1].isdigit() else pid


def datasets(which: str = "first") -> list[str]:
    """The fixed list: the dataset series of a test set, in file order. For a new set,
    the draw's list while it is on disk, else the question file's."""
    if which in EXPANSION and DRAW.exists():
        return [series(p) for p in json.loads(DRAW.read_text(encoding="utf-8"))["sets"][which]]
    if which in EXPANSION and not EXPANSION[which].exists():
        raise SystemExit("local/expansion/draw.json is missing: "
                         "run python -m edisearch.measure.draw_expansion first")
    return [q["dataset"] for q in load_questions(which)]


def batches(which: str) -> int:
    """How many batches of BATCH datasets a set has."""
    return -(-len(datasets(which)) // BATCH)


def in_batch(which: str, batch: int | None = None) -> list[str]:
    """The datasets of batch `batch` (from 1), or all of them; with their numbers in the set."""
    wanted = datasets(which)
    if batch is None:
        return wanted
    if not 1 <= batch <= batches(which):
        raise SystemExit(f"the {SET_LABELS[which]} has batches 1 to {batches(which)}")
    return wanted[(batch - 1) * BATCH: batch * BATCH]


def drawn_corpus() -> tuple[list, dict]:
    """(records, scope of each package id) of the corpus the sets were drawn from, from git."""
    blob = subprocess.run(["git", "show", f"{DRAWN_FROM}:data/records.jsonl.gz"],
                          capture_output=True, cwd=ROOT, check=True).stdout
    rows = [json.loads(l) for l in gzip.decompress(blob).decode("utf-8").splitlines() if l.strip()]
    return [eml.Record.from_dict(r) for r in rows], {r["package_id"]: r["scope"] for r in rows}


def sample(which: str = "first", corpus: tuple | None = None) -> list:
    """Draw the N datasets of a test set. On the corpus they were drawn from
    (corpus=drawn_corpus()) this gives the fixed list; the default is the current corpus."""
    seed = SETS[which][0]
    skip = {series(r.id) for r in sample("first", corpus)} if which != "first" else set()
    records, scope_of = corpus or (store.load_records(), store._CACHE_SCOPES)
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


def _doc_words(record) -> set[str]:
    return content_words(" ".join([record.title, record.abstract, " ".join(record.keywords)]))


def shared_words(question: str, record) -> list[str]:
    """The question's content words (as written, once each) found in the dataset's title, abstract, keywords."""
    doc, out = _doc_words(record), []
    for w in _WORD.findall(question.lower()):
        if w not in _STOP and _stem(w) in doc and w not in out:
            out.append(w)
    return out


def overlap(question: str, record) -> float:
    """Share of the question's content words found in the dataset's title, abstract, keywords."""
    q = content_words(question)
    if not q:
        return 0.0
    return len(q & _doc_words(record)) / len(q)


def questions_path(which: str):
    return EXPANSION[which] if which in EXPANSION else SETS[which][1]


def load_questions(which: str = "first") -> list[dict]:
    path = questions_path(which)
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def by_series() -> dict:
    """Each dataset series of the current corpus: its record."""
    return {series(r.id): r for r in store.load_records()}


def dataset_text(number: int, s: str, record=None) -> list[str]:
    """One dataset as the question writer sees it: title, keywords, the abstract's start."""
    if record is None:
        return [f"### {number}. {s}  NOT IN THE CURRENT CORPUS"]
    return [f"### {number}. {s}  [{store._CACHE_SCOPES.get(record.id)}]",
            f"TITLE: {record.title}",
            f"KEYWORDS: {', '.join(record.keywords[:15])}",
            f"ABSTRACT: {' '.join(record.abstract.split())[:ABSTRACT_CHARS]}"]


def show_text(which: str = "first", batch: int | None = None) -> str:
    """The datasets of a set, or of one batch, as the question writer sees them."""
    records = by_series()
    first = 1 if batch is None else (batch - 1) * BATCH + 1
    out = []
    for i, s in enumerate(in_batch(which, batch), first):
        out += dataset_text(i, s, records.get(s)) + [""]
    return "\n".join(out)


def show(which: str = "first", batch: int | None = None) -> None:
    print(show_text(which, batch))


def check(which: str = "first", batch: int | None = None) -> int:
    by_series = {series(r.id): r for r in store.load_records()}
    qs = {q["dataset"]: q for q in load_questions(which)}
    wanted = in_batch(which, batch)
    unwritten = [s for s in wanted if s not in qs]          # a new set is written in batches
    wanted = [s for s in wanted if s in qs]
    missing = [s for s in wanted if s not in by_series]     # gone from the archive since
    flagged = 0
    totals = {"own_words": [], "different_words": []}
    print("| Dataset | Metadata terms | Paraphrased | Paraphrased question |")
    print("|---|---:|---:|---|")
    for s in wanted:
        if s not in by_series:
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
            print(f"\nMean overlap, {KIND_LABELS[kind]}: {sum(xs) / len(xs):.2f} (n={len(xs)})")
    if missing:
        print(f"\n{len(missing)} datasets of the set are no longer in the corpus: {', '.join(missing)}")
    if unwritten:
        print(f"\n{len(unwritten)} datasets without questions yet")
    print(f"\n{flagged} paraphrased questions above {DIFFERENT_MAX} overlap")
    diff = totals["different_words"]
    too_close = bool(diff) and sum(diff) / len(diff) > DIFFERENT_MEAN_MAX
    print(f"mean overlap of the paraphrased questions {'above' if too_close else 'within'} "
          f"the limit of {DIFFERENT_MEAN_MAX}")
    return 1 if (missing or flagged or too_close or unwritten) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--set", default="first", choices=list(SETS) + list(EXPANSION))
    ap.add_argument("--batch", type=int, help="a new set only: batch K of EXPANSION_BATCH datasets")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")   # abstracts hold characters a Windows console code page lacks
    if a.batch is not None and a.set not in EXPANSION:
        ap.error("--batch is for the new sets (train, validation, test)")
    if a.show:
        show(a.set, a.batch)
        return 0
    return check(a.set, a.batch)


if __name__ == "__main__":
    sys.exit(main())
