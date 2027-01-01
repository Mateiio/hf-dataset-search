"""Run every retrieval method over every query set; write results.jsonl.

    python -m edisearch.measure.run
    python -m edisearch.measure.run --methods lexical bm25 semantic hybrid

Reads the citation sentences of the curated set (data/testset_curated.jsonl,
source "citing paper", through hf_search.curated: the one list of them), scores
each with each method over the whole corpus, and writes one line per (query,
method) to `data/results.jsonl` (not committed):

    {"query_id", "method", "ranked_package_ids", "overlap", "rank", "origin"}

`overlap` is the pinned measure in `overlap.py`, computed between the query
and the corpus's packages of its target series (the maximum when there are
several). data/queries.jsonl and data/qrels.jsonl, written by
edisearch.evalset.build, are not read here: a judged sentence is searched once
it is added to the curated file. Nothing here writes to the query set: the evaluation reads the
ground truth, never the other way round.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict

from hf_search import curated
from hf_search.settings import DEPTH, FOUND_TOP
from edisearch.index import store
from edisearch.measure import metrics, overlap
from edisearch.paths import DATA

RESULTS = DATA / "results.jsonl"


def citation_queries(packages: dict | None = None) -> list[dict]:
    """The curated set's citation sentences: {query_id, text, origin, targets, provenance}.
    provenance holds the citing DOI and the DOI of the target's revision in the data
    baseline (dataset_doi), for the report and the search page's evaluation view."""
    if packages is None:
        from edisearch.measure.curated import baseline_series
        packages = baseline_series()
    out = []
    for q in curated.load():
        if q["source"] != "citing paper":
            continue
        p = q["provenance"]
        out.append({"query_id": p["query_id"], "text": q["question"], "origin": "citation",
                    "targets": q["targets"],
                    "provenance": {"citing_doi": p["citing_doi"],
                                   "dataset_doi": packages.get(q["targets"][0], {}).get("doi")}})
    return out


def load_ground_truth() -> tuple[list[dict], dict[str, set[str]]]:
    queries = citation_queries()
    return queries, {q["query_id"]: set(q["targets"]) for q in queries}


def run(methods=store.MODES, verbose: bool = True) -> list[dict]:
    queries, rel_series = load_ground_truth()
    if not queries:
        raise SystemExit("no citation sentences in data/testset_curated.jsonl")
    records = store.load_records()
    series_of = {r.id: r.id.rsplit(".", 1)[0] for r in records}
    by_series = defaultdict(list)
    for r in records:
        by_series[series_of[r.id]].append(r)
    if verbose:
        print(f"{len(queries)} queries, {len(records)} packages, methods: {', '.join(methods)}")

    # overlap against the corpus's packages of the target series
    def target_records(qid):
        return [r for s in sorted(rel_series[qid]) for r in by_series.get(s, [])]

    ov = {}
    for q in queries:
        targets = target_records(q["query_id"])
        ov[q["query_id"]] = max((overlap.overlap(q["text"], r) for r in targets), default=None)
        if not targets and verbose:
            print(f"  {q['query_id']}: relevant series not in corpus "
                  f"({', '.join(sorted(rel_series[q['query_id']]))})")

    rows = []
    for m in methods:
        t0 = time.perf_counter()
        eng = store.get_engine(m, records)
        for q in queries:
            ranked = [h.dataset for h in eng.search(q["text"], k=DEPTH)]
            rank = metrics.first_rank(ranked, rel_series[q["query_id"]], series_of)
            rows.append({"query_id": q["query_id"], "method": m, "origin": q.get("origin"),
                         "ranked_package_ids": ranked, "overlap": ov[q["query_id"]],
                         "rank": rank,
                         "ndcg10": metrics.ndcg_at(ranked, rel_series[q["query_id"]], series_of)})
        if verbose:
            hits = sum(1 for r in rows if r["method"] == m and r["rank"] and r["rank"] <= FOUND_TOP)
            print(f"  {m:12s} recall@5 {hits}/{len(queries)}  ({time.perf_counter() - t0:.0f}s)")
    RESULTS.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    if verbose:
        print(f"wrote {RESULTS} ({len(rows)} rows)")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--methods", nargs="*", default=list(store.MODES))
    a = ap.parse_args(argv)
    run(a.methods)
    return 0


if __name__ == "__main__":
    sys.exit(main())
