"""The hybrids' word weight: 1.0 (plain rank fusion) against 0.5 (store.LEX_WEIGHT).

    python -m edisearch.measure.weight            both hybrids, both weights, every set

For each question with a known target (the AI-written first and held-out sets, and
the people's questions of edisearch.measure.portal), the target's rank to depth 100
with each hybrid at each weight. The weight was chosen on the first set; the
held-out set, written afterwards, is the honest check. Needs Ollama for the query
vectors. Ranks are cached in runs/tier3/weight-ranks.json (not committed).

Notebook use: ranks(), table().
"""

from __future__ import annotations

import argparse
import json
import sys

from hf_search.settings import FOUND_TOP, LEX_WEIGHT, LEX_WEIGHT_HF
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--refresh", action="store_true", help="search again, ignoring the cache")
    a = ap.parse_args(argv)
    print("| Set | Kind | n | Engine | Found at 1.0 | Found at 0.5 | Higher | Lower | p |")
    print("|---|---|---:|---|---:|---:|---:|---:|---:|")
    for r in table(ranks(refresh=a.refresh)):
        print(f"| {r['set']} | {r['kind']} | {r['n']} | {r['engine']} | {r['found at 1.0']} | "
              f"{r['found at 0.5']} | {r['higher at 0.5']} | {r['lower at 0.5']} | {r['p']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
