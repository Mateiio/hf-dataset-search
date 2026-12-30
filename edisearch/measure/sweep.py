"""The hybrids' word weight w and fusion constant K, swept on the questions they were chosen on.

    python -m edisearch.measure.sweep                 the full grid, as a markdown table
    python -m edisearch.measure.sweep --json PATH     also write the ranks and the table
    python -m edisearch.measure.sweep --refresh       search again, ignoring the cache

Paper section 2.5 (Table 2 in section 3.2): w in SWEEP_WEIGHTS {1.0, 0.75, 0.5,
0.35, 0.25} and K in SWEEP_CONSTANTS {10, 20, 40, 60} (hf_search/settings.toml), for
hybrid (tf-idf) and hybrid-bm25 over the EDI corpus, on the search tuning set
(data/testset_ai.jsonl: 40 questions in metadata terms, 40 paraphrased) and the
curated set (data/testset_curated.jsonl, 26): 106 questions. The held-out sets
are never read here: they exist to check the chosen values.

For each engine, w and K, and each group of questions: targets found in the top
FOUND_TOP, and the mean reciprocal rank (1/rank of the target to depth DEPTH, 0
when not found). Needs Ollama with the embedding model. Ranks are cached in
runs/tier3/sweep-ranks.json (not committed): a full run takes a few minutes, and
only the cells missing from the cache are searched.

Notebook use: ranks(), table().
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from hf_search import curated
from hf_search.hybrid import HybridIndex
from hf_search.lexical import LexicalIndex
from hf_search.settings import DEPTH, FOUND_TOP, LEX_WEIGHT, RRF_K, SWEEP_CONSTANTS, SWEEP_WEIGHTS
from edisearch.index import store
from edisearch.index.lexical import BM25Index
from edisearch.measure import testset
from edisearch.measure.portal import rank_in, series
from edisearch.paths import ROOT

WEIGHTS = SWEEP_WEIGHTS      # the grid lives in hf_search/settings.toml
CONSTANTS = SWEEP_CONSTANTS
MODES = ("hybrid", "hybrid-bm25")
GROUPS = ("search tuning set, metadata terms", "search tuning set, paraphrased", "curated set")
CACHE = ROOT / "runs" / "tier3" / "sweep-ranks.json"


def questions() -> list[tuple[str, str, list[str]]]:
    """(group, question, target series) for the 106 questions; never the held-out sets."""
    first = testset.load_questions("first")
    return ([(GROUPS[0], q["own_words"], [q["dataset"]]) for q in first]
            + [(GROUPS[1], q["different_words"], [q["dataset"]]) for q in first]
            + [(GROUPS[2], q["question"], q["targets"]) for q in curated.load()])


class _Remembered:
    """A lexical engine that answers each (question, k) once: its results do not
    depend on w or K, so the grid searches it once per question."""

    def __init__(self, engine):
        self.engine, self.seen = engine, {}

    def search(self, query, k=20, trace=None):
        if (query, k) not in self.seen:
            self.seen[(query, k)] = self.engine.search(query, k=k)
        return self.seen[(query, k)]


def _key(mode, w, k, text) -> str:
    return f"{mode}|{w}|{k}|{text}"


def ranks(records=None, refresh: bool = False) -> dict:
    """{(mode, w, K, question): rank or None}, cached in runs/tier3/sweep-ranks.json."""
    qs = questions()
    grid = [(m, w, k, t) for m in MODES for k in CONSTANTS for w in WEIGHTS for _, t, _ in qs]
    have = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() and not refresh else {}
    cells = [(m, k, w) for m in MODES for k in CONSTANTS for w in WEIGHTS
             if not all(_key(m, w, k, t) in have for _, t, _ in qs)]
    if cells:   # search only the (engine, K, w) cells the cache lacks
        records = records if records is not None else store.load_records()
        sem = store.load_semantic(records)
        lexical = {"hybrid": _Remembered(LexicalIndex(records)), "hybrid-bm25": _Remembered(BM25Index(records))}
        for mode, k, w in cells:
            eng = HybridIndex(semantic=sem, lexical=lexical[mode], records=records, lex_weight=w, rrf_k=k)
            for _, text, targets in qs:
                have[_key(mode, w, k, text)] = rank_in([series(h.dataset) for h in eng.search(text, k=DEPTH)],
                                                       targets)
            print(f"{mode} K={k} w={w}: done", file=sys.stderr, flush=True)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(have, indent=0, ensure_ascii=False), encoding="utf-8")
    return {g: have[_key(*g)] for g in grid}


def table(rk: dict) -> list[dict]:
    qs = questions()
    rows = []
    for mode in MODES:
        for k in CONSTANTS:
            for w in WEIGHTS:
                row = {"engine": mode, "w": w, "K": k,
                       "chosen": w == LEX_WEIGHT and k == RRF_K}
                for g in GROUPS:
                    r = [rk[(mode, w, k, t)] for grp, t, _ in qs if grp == g]
                    row[g] = {"n": len(r), "found": sum(1 for x in r if x and x <= FOUND_TOP),
                              "mrr": round(sum(1 / x for x in r if x) / len(r), 3)}
                rows.append(row)
    return rows


def markdown(rows: list[dict]) -> str:
    n = {g: rows[0][g]["n"] for g in GROUPS}
    head = ("| Engine | K | w | " + " | ".join(f"{g} ({n[g]}): found | MRR" for g in GROUPS) + " |")
    lines = [head, "|---|---:|---:|" + "---:|---:|" * len(GROUPS)]
    for r in rows:
        mark = " (chosen)" if r["chosen"] else ""
        lines.append(f"| {r['engine']} | {r['K']} | {r['w']}{mark} | "
                     + " | ".join(f"{r[g]['found']} | {r[g]['mrr']:.3f}" for g in GROUPS) + " |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", type=Path, help="write the ranks and the table to this file")
    ap.add_argument("--refresh", action="store_true", help="search again, ignoring the cache")
    a = ap.parse_args(argv)
    rk = ranks(refresh=a.refresh)
    rows = table(rk)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Targets found in the top {FOUND_TOP}, and mean reciprocal rank (depth {DEPTH}).\n")
    print(markdown(rows))
    if a.json:
        a.json.write_text(json.dumps({"table": rows, "ranks": [
            {"engine": m, "w": w, "K": k, "question": t, "rank": r} for (m, w, k, t), r in rk.items()]},
            indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
