"""Draw the new datasets of the training, validation and test sets, and split them.

    python -m edisearch.measure.draw_expansion     writes local/expansion/draw.json; prints counts only

The plan (runs/plan-test-set.md, decided 31 December 2026): 500 datasets per set,
each asked for twice (in metadata terms and paraphrased). The training set is the
80 datasets of the search tuning and held-out sets plus EXPANSION_N_TRAIN new ones;
the validation and test sets are all new. The rules, fixed before the draw:

- pool: every package of the newest data baseline (data/records.jsonl.gz, checked
  against data/baselines/<date>.json), not Harvard Forest (scope knb-lter-hfr), with an
  abstract of at least TESTSET_MIN_ABSTRACT characters, one package per dataset series;
- excluded: every series that is a target of the 186 questions already used, and the
  40 datasets of the curated held-out set. Their file (local/heldout-curated/datasets.json)
  is read for its package ids only; only their count is printed;
- order: the pool sorted by package id, shuffled with random.Random(EXPANSION_SEED);
  the first ones are taken, at most EXPANSION_PER_SCOPE per site, until
  EXPANSION_N_TRAIN + EXPANSION_N_VALIDATION + EXPANSION_N_TEST are chosen. If fewer
  qualify, the draw stops and writes nothing;
- split: stratified by site. The chosen datasets are ordered by site, and within a site
  by random.Random(EXPANSION_SPLIT_SEED); each in turn goes to the set furthest behind
  its share. Every set gets exactly its size, and each site's datasets are spread over
  the three sets in proportion.

Same baseline and same seeds give the same datasets in the same sets. The draw is
regenerable, so its output stays out of git; the question files, written later, hold
the datasets and are committed.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter

from hf_search.settings import (EXPANSION_N_TEST, EXPANSION_N_TRAIN, EXPANSION_N_VALIDATION,
                                EXPANSION_PER_SCOPE as PER_SCOPE, EXPANSION_SEED as SEED,
                                EXPANSION_SPLIT_SEED as SPLIT_SEED, TESTSET_MIN_ABSTRACT as MIN_ABSTRACT)
from edisearch import baseline
from edisearch.index import store
from edisearch.measure import draw_curated_heldout, testset
from edisearch.paths import ROOT

OUT = ROOT / "local" / "expansion"
HELDOUT = draw_curated_heldout.OUT / "datasets.json"
SIZES = {"train": EXPANSION_N_TRAIN, "validation": EXPANSION_N_VALIDATION, "test": EXPANSION_N_TEST}
HF = "knb-lter-hfr"


def scope(pid: str) -> str:
    return pid.split(".")[0]


def heldout_series() -> set[str]:
    """Series of the curated held-out datasets; their ids are used here and never printed."""
    if not HELDOUT.exists():
        raise SystemExit(f"{HELDOUT.relative_to(ROOT).as_posix()} is missing: "
                         "run python -m edisearch.measure.draw_curated_heldout first")
    return {testset.series(p) for p in json.loads(HELDOUT.read_text(encoding="utf-8"))["datasets"]}


def choose(records: list, excluded: set[str], n: int, per_scope: int = PER_SCOPE,
           seed: int = SEED) -> tuple[list, int]:
    """(the first n qualifying records in seeded order, the size of the pool)."""
    pool = sorted((r for r in records if scope(r.id) != HF
                   and testset.series(r.id) not in excluded
                   and len(" ".join(r.abstract.split())) >= MIN_ABSTRACT), key=lambda r: r.id)
    random.Random(seed).shuffle(pool)
    chosen, per, seen = [], Counter(), set()
    for r in pool:
        s, ser = scope(r.id), testset.series(r.id)
        if per[s] >= per_scope or ser in seen:
            continue
        chosen.append(r)
        per[s] += 1
        seen.add(ser)
        if len(chosen) == n:
            break
    return chosen, len(pool)


def split(ids: list[str], sizes: dict[str, int] = SIZES, seed: int = SPLIT_SEED) -> dict[str, list[str]]:
    """Stratified by site: each id in turn (by site, then seeded order) joins the set furthest behind its share."""
    rng = random.Random(seed)
    keyed = {i: rng.random() for i in sorted(ids)}
    order = sorted(ids, key=lambda i: (scope(i), keyed[i]))
    total = sum(sizes.values())
    if len(order) != total:
        raise ValueError(f"{len(order)} datasets for sets of {total}")
    out = {k: [] for k in sizes}
    for done, pid in enumerate(order, 1):
        behind = {k: sizes[k] * done / total - len(out[k]) for k in sizes if len(out[k]) < sizes[k]}
        out[max(behind, key=lambda k: (behind[k], -list(sizes).index(k)))].append(pid)
    return out


def main() -> int:
    if not all(r["state"] == "ok" for r in baseline.check(verbose=False)):
        raise SystemExit("data/ is not the baseline's: run python -m edisearch.baseline check")
    m = baseline.load()
    used, held = draw_curated_heldout.used_series(), heldout_series()
    need = sum(SIZES.values())
    chosen, pool = choose(store.load_records(), used | held, need)
    if len(chosen) < need:
        raise SystemExit(f"only {len(chosen)} datasets qualify (pool {pool:,}, at most {PER_SCOPE} per site); "
                         f"{need} needed. Nothing written.")
    sets = split([r.id for r in chosen])
    OUT.mkdir(parents=True, exist_ok=True)
    info = {"baseline": m["baseline"], "manifest_sha256": baseline.sha256(baseline.manifest_path()),
            "seed": SEED, "split_seed": SPLIT_SEED, "per_scope": PER_SCOPE, "pool": pool,
            "series_excluded_used": len(used), "series_excluded_heldout": len(held), "sets": sets}
    (OUT / "draw.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    sites = Counter(scope(r.id) for r in chosen)
    print(f"baseline {m['baseline']}; pool {pool:,} after excluding {len(used)} used series and "
          f"{len(held)} curated held-out series; {len(chosen)} chosen from {len(sites)} sites "
          f"(largest site {max(sites.values())}).")
    for k, v in sets.items():
        print(f"  {k}: {len(v)} datasets from {len({scope(p) for p in v})} sites")
    print(f"Wrote {(OUT / 'draw.json').relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
