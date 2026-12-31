"""The hybrids' word weight: 1.0 (plain rank fusion) against 0.5 (store.LEX_WEIGHT).

    python -m edisearch.measure.weight            both hybrids, both weights, every set
    python -m edisearch.measure.weight --halves   is the gain spread over the datasets? (tuning and held-out sets)

For each question with a known target (the search tuning set and the held-out set,
keys "first" and "heldout", and the curated set of edisearch.measure.portal, key
"people"), the target's rank to depth 100 with each hybrid at each weight. The
weight was chosen on the search tuning set and the curated set; the held-out set,
written afterwards, is the honest check. Needs Ollama for the query
vectors. Ranks are cached in runs/tier3/weight-ranks.json (not committed).

Notebook use: ranks(), table().
"""

from __future__ import annotations

import argparse
import json
import random
import sys

from hf_search.settings import (BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, FOUND_TOP, LEX_WEIGHT,
                                LEX_WEIGHT_HF, SPLIT_SEED, SPLITS)
from edisearch.index import store
from edisearch.measure import portal, testset
from edisearch.paths import ROOT

MODES = ("hybrid", "hybrid-bm25")
WEIGHTS = (LEX_WEIGHT_HF, LEX_WEIGHT)     # 1.0 and 0.5 (hf_search/settings.toml)
CACHE = ROOT / "runs" / "tier3" / "weight-ranks.json"


def questions() -> list[tuple[str, str, str, list[str]]]:
    """(set, kind, question, targets) for every question used here."""
    out = []
    for which in testset.SETS:
        for q in testset.load_questions(which):
            for kind in ("own_words", "different_words"):
                out.append((which, kind, q[kind], [q["dataset"]]))
    for q in portal.queries():
        if not q["source"].startswith("ai "):
            out.append(("people", "people", q["query"], q["targets"]))
    return out


def ranks(records=None, refresh: bool = False) -> dict:
    """{"mode|weight|question": rank or None}, cached in runs/tier3/weight-ranks.json."""
    qs = questions()
    want = {f"{m}|{w}|{t}" for m in MODES for w in WEIGHTS for _, _, t, _ in qs}
    if CACHE.exists() and not refresh:
        have = json.loads(CACHE.read_text(encoding="utf-8"))
        if want <= set(have):
            return have
    records = records if records is not None else store.load_records()
    out = {}
    for m in MODES:
        for w in WEIGHTS:
            eng = store.get_engine(m, records, lex_weight=w)
            for _, _, t, targets in qs:
                ranked = [portal.series(h.dataset) for h in eng.search(t, k=portal.DEPTH)]
                out[f"{m}|{w}|{t}"] = portal.rank_in(ranked, targets)
            print(f"{m} at weight {w}: done", flush=True)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(out, indent=0), encoding="utf-8")
    return out


def table(rk: dict) -> list[dict]:
    """Per set, kind and hybrid: found in the top 5 at each weight, and questions
    whose target ranked higher / lower at 0.5 than at 1.0."""
    deep = portal.DEPTH + 1
    qs = questions()
    rows = []
    for which, kind in dict.fromkeys((s, k) for s, k, _, _ in qs):
        group = [t for s, k, t, _ in qs if (s, k) == (which, kind)]
        for m in MODES:
            old = [rk[f"{m}|{LEX_WEIGHT_HF}|{t}"] or deep for t in group]
            new = [rk[f"{m}|{LEX_WEIGHT}|{t}"] or deep for t in group]
            up = sum(a < b for a, b in zip(new, old))
            dn = sum(a > b for a, b in zip(new, old))
            rows.append({"set": which, "kind": kind, "n": len(group), "engine": m,
                         "found at 1.0": sum(x <= FOUND_TOP for x in old),
                         "found at 0.5": sum(x <= FOUND_TOP for x in new),
                         "higher at 0.5": up, "lower at 0.5": dn,
                         "p": round(portal.sign_test(up, dn), 4)})
    return rows


def halves(rk: dict, which: str = "first", kind: str = "different_words",
           splits: int = SPLITS, split_seed: int = SPLIT_SEED,
           resamples: int = BOOTSTRAP_RESAMPLES, boot_seed: int = BOOTSTRAP_SEED) -> list[dict]:
    """Is the gain from weight 1.0 to 0.5 spread over the datasets, or carried by a few?

    One question of `kind` per dataset of set `which`. Per hybrid:
    - file order: found in the top 5 at 1.0 -> 0.5 in the first and the last half
      of the datasets, in file order (one arbitrary split);
    - random splits: `splits` random equal halves (random.Random(split_seed)); the
      share in which both halves gained, and in which neither half lost;
    - bootstrap: the gain over all datasets, with a 95% percentile interval from
      `resamples` resamples of the datasets (random.Random(boot_seed)).
    """
    group = [t for s, k, t, _ in questions() if (s, k) == (which, kind)]
    n, half = len(group), len(group) // 2
    rows = []
    for m in MODES:
        # per dataset: was the target found at 1.0, at 0.5 (0 or 1 each)
        old = [int((rk[f"{m}|{LEX_WEIGHT_HF}|{t}"] or FOUND_TOP + 1) <= FOUND_TOP) for t in group]
        new = [int((rk[f"{m}|{LEX_WEIGHT}|{t}"] or FOUND_TOP + 1) <= FOUND_TOP) for t in group]
        d = [b - a for a, b in zip(old, new)]
        r = random.Random(split_seed)
        both = neither_lost = 0
        for _ in range(splits):
            idx = list(range(n))
            r.shuffle(idx)
            g1, g2 = sum(d[i] for i in idx[:half]), sum(d[i] for i in idx[half:])
            both += g1 > 0 and g2 > 0
            neither_lost += g1 >= 0 and g2 >= 0
        r = random.Random(boot_seed)
        gains = sorted(sum(d[r.randrange(n)] for _ in range(n)) for _ in range(resamples))
        rows.append({"engine": m, "n": n,
                     "found at 1.0": sum(old), "found at 0.5": sum(new),
                     "first half": (sum(old[:half]), sum(new[:half])),
                     "last half": (sum(old[half:]), sum(new[half:])),
                     "both halves gained": round(both / splits, 3),
                     "neither half lost": round(neither_lost / splits, 3),
                     "gain": sum(d),
                     "gain 95% interval": (gains[int(0.025 * resamples)],
                                           gains[int(0.975 * resamples) - 1])})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--refresh", action="store_true", help="search again, ignoring the cache")
    ap.add_argument("--halves", action="store_true",
                    help="paraphrased questions of both AI sets: is the gain spread over the datasets?")
    a = ap.parse_args(argv)
    if a.halves:
        print(f"Paraphrased questions; {SPLITS} random splits (seed {SPLIT_SEED}), "
              f"{BOOTSTRAP_RESAMPLES} bootstrap resamples (seed {BOOTSTRAP_SEED})")
        print("| Set | Engine | Found 1.0 -> 0.5 | First half (file order) | Last half | "
              "Both halves gained | Neither half lost | Gain (95% interval) |")
        print("|---|---|---|---|---|---:|---:|---|")
        rk = ranks(refresh=a.refresh)
        for which in testset.SETS:
            for r in halves(rk, which=which):
                f, l, lo_hi = r["first half"], r["last half"], r["gain 95% interval"]
                print(f"| {testset.SET_LABELS[which]} | {r['engine']} | {r['found at 1.0']} -> {r['found at 0.5']} | "
                      f"{f[0]} -> {f[1]} | {l[0]} -> {l[1]} | {r['both halves gained']:.1%} | "
                      f"{r['neither half lost']:.1%} | {r['gain']:+d} ({lo_hi[0]:+d} to {lo_hi[1]:+d}) |")
        return 0
    print("| Set | Kind | n | Engine | Found at 1.0 | Found at 0.5 | Higher | Lower | p |")
    print("|---|---|---:|---|---:|---:|---:|---:|---:|")
    for r in table(ranks(refresh=a.refresh)):
        print(f"| {testset.SET_LABELS[r['set']]} | {testset.KIND_LABELS[r['kind']]} | {r['n']} | {r['engine']} | {r['found at 1.0']} | "
              f"{r['found at 0.5']} | {r['higher at 0.5']} | {r['lower at 0.5']} | {r['p']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
