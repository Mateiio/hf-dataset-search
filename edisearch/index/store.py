"""The EDI corpus as the engines see it, and where its vectors live.

`data/records.jsonl` holds one JSON object per package with the reused
parser's fields plus identity. Read back through `eml.Record.from_dict`, the
rows are the same `Record` objects `hf_search`'s engines were written for, so
`LexicalIndex`, `SemanticIndex` and `HybridIndex` index them unchanged.

Two sets of files, neither in git:

- The baseline, which every search and measurement reads: the files of a
  dated baseline (data/baselines/<date>.json), fetched from its GitHub release
  with `python -m edisearch.baseline fetch`:

    data/records.jsonl.gz         the records, gzipped
    data/edi_embeddings.f16.npy   their vectors as float16 (the largest
                                  rounding error is 1.2e-4 on unit vectors,
                                  far below anything a ranking sees)
    data/edi_embedding_ids.json   the package id of each vector

- Working files, made from your own download and read only when asked for
  (working=True): data/records.jsonl (edisearch.acquire.harvest),
  data/edi_embeddings.npy and data/edi_embedding_ids.working.json
  (edisearch.index.semantic --build). `python -m edisearch.index.store --pack`
  turns them into baseline files; `python -m edisearch.baseline make` then
  records them as a new baseline.

A working file never replaces the baseline silently: a download in progress
used to be read instead of the baseline.

`get_engine` is the one place that knows how to build each engine over the
EDI corpus, mirroring `hf_search.hybrid.get_engine`. Two lexical engines:
`lexical` is the repo's field-weighted TF-IDF with its column-definition
second index, unchanged; `bm25` is the plain baseline the published
dataset-search work uses. `hybrid` fuses TF-IDF with dense; `hybrid-bm25`
fuses BM25 with dense.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys

import numpy as np

from hf_search import eml
from hf_search.hybrid import HybridIndex
from hf_search.lexical import LexicalIndex
from hf_search.semantic import SemanticIndex
from hf_search.settings import LEX_WEIGHT, RRF_K
from edisearch.paths import DATA, RECORDS

EMBEDDINGS = DATA / "edi_embeddings.npy"
EMBEDDINGS_PACKED = DATA / "edi_embeddings.f16.npy"
EMBEDDING_IDS = DATA / "edi_embedding_ids.json"
RECORDS_PACKED = DATA / "records.jsonl.gz"
WORKING_IDS = DATA / "edi_embedding_ids.working.json"
FETCH = "python -m edisearch.baseline fetch"

_CACHE: list | None = None
_CACHE_WORKING = False


def load_records(scope: str | None = None, refresh: bool = False,
                 working: bool = False) -> list[eml.Record]:
    """Every package of the baseline as an `eml.Record`, optionally one scope.
    working=True reads data/records.jsonl, made from your own download, instead."""
    global _CACHE, _CACHE_WORKING
    if _CACHE is None or refresh or working != _CACHE_WORKING:
        if working:
            if not RECORDS.exists():
                raise SystemExit(f"No working corpus at {RECORDS}. Make it from a download: "
                                 "python -m edisearch.acquire.harvest_all")
            text = RECORDS.read_text(encoding="utf-8")
        elif RECORDS_PACKED.exists():
            with gzip.open(RECORDS_PACKED, "rt", encoding="utf-8") as f:
                text = f.read()
        else:
            raise SystemExit(f"No EDI corpus at {RECORDS_PACKED}. Fetch the baseline: {FETCH}")
        rows = [json.loads(l) for l in text.splitlines() if l.strip()]
        _CACHE, _CACHE_WORKING = [eml.Record.from_dict(r) for r in rows], working
        _CACHE_SCOPES.clear()
        _CACHE_SCOPES.update((r["package_id"], r["scope"]) for r in rows)
    if scope:
        return [r for r in _CACHE if _CACHE_SCOPES.get(r.id) == scope]
    return _CACHE


_CACHE_SCOPES: dict[str, str] = {}


def load_vectors(working: bool = False) -> tuple[np.ndarray, list[str]]:
    """(vectors, package ids) of the baseline, or of the working files."""
    V_path, ids_path = (EMBEDDINGS, WORKING_IDS) if working else (EMBEDDINGS_PACKED, EMBEDDING_IDS)
    if not (V_path.exists() and ids_path.exists()):
        raise SystemExit(f"No EDI vectors at {V_path}. " + (
            "Make them: python -m edisearch.index.semantic --build" if working
            else f"Fetch the baseline: {FETCH}"))
    return np.load(V_path).astype("float32"), json.loads(ids_path.read_text(encoding="utf-8"))


def load_semantic(records: list[eml.Record], working: bool = False) -> SemanticIndex:
    V, ids = load_vectors(working)
    want = {r.id for r in records}
    keep = [i for i, d in enumerate(ids) if d in want]
    if len(keep) != len(ids):
        V, ids = V[keep], [ids[i] for i in keep]
    return SemanticIndex(ids, V, records)


def get_engine(mode: str = "hybrid", records: list[eml.Record] | None = None,
               verbose: bool = False, lex_weight: float | None = None, rrf_k: int = RRF_K):
    """lex_weight: the hybrids' word-matching weight; None means LEX_WEIGHT.
    rrf_k: the hybrids' fusion constant. Both from hf_search/settings.toml."""
    from edisearch.index.lexical import BM25Index
    records = records if records is not None else load_records()
    if mode == "lexical":
        return LexicalIndex(records, verbose=verbose)
    if mode == "bm25":
        return BM25Index(records)
    if mode == "semantic":
        return load_semantic(records)
    if mode == "hybrid":
        return HybridIndex(semantic=load_semantic(records),
                           lexical=LexicalIndex(records, verbose=verbose),
                           records=records,
                           lex_weight=LEX_WEIGHT if lex_weight is None else lex_weight,
                           rrf_k=rrf_k)
    if mode == "hybrid-bm25":
        return HybridIndex(semantic=load_semantic(records),
                           lexical=BM25Index(records), records=records,
                           lex_weight=LEX_WEIGHT if lex_weight is None else lex_weight,
                           rrf_k=rrf_k)
    raise ValueError(f"unknown mode {mode!r}; use lexical, bm25, semantic, "
                     "hybrid or hybrid-bm25")


MODES = ("lexical", "bm25", "semantic", "hybrid", "hybrid-bm25")

# LEX_WEIGHT (hf_search/settings.toml): weight of the word-matching half in EDI's
# hybrids (plain RRF is 1.0). On
# questions worded differently from their dataset, the word half's top 60 are
# mostly wrong datasets, and at 1.0 their second score pushes a target that only
# semantic found out of the top 5. 1.0 -> 0.5 on the 106 questions of
# edisearch.measure.sweep (top 5 found, curated set / search tuning set in metadata
# terms / paraphrased), on
# data baseline 2026-12-27 (python -m edisearch.measure.sweep, K 20):
#   hybrid       9/38/5  -> 9/38/11
#   hybrid-bm25  12/38/9 -> 10/38/11
# (On the 9 December corpus, when w was chosen, hybrid-bm25 was 11/38/10 -> 10/38/11.)
# Chosen on those same questions; see the paper (reports/paper_hs_search.md, section 3.2) for the caveat. The full
# grid of w and the fusion constant: python -m edisearch.measure.sweep.


def pack() -> None:
    """Turn the working files into the baseline files (records gzipped, vectors as float16).
    The records and the vectors must cover the same packages."""
    ids = json.loads(WORKING_IDS.read_text(encoding="utf-8"))
    with RECORDS.open(encoding="utf-8") as f:
        pids = [json.loads(l)["package_id"] for l in f if l.strip()]
    if set(ids) != set(pids):
        raise SystemExit(f"Working vectors cover {len(ids)} packages, the working records "
                         f"{len(pids)}: run python -m edisearch.index.semantic --build first")
    # No file name or time in the gzip header: the same records always give the same bytes.
    with RECORDS.open("rb") as f, RECORDS_PACKED.open("wb") as out,             gzip.GzipFile(filename="", fileobj=out, mode="wb", compresslevel=9, mtime=0) as g:
        g.writelines(f)
    V = np.load(EMBEDDINGS)
    np.save(EMBEDDINGS_PACKED, V.astype("float16"))
    EMBEDDING_IDS.write_text(json.dumps(ids), encoding="utf-8")
    print(f"{RECORDS_PACKED.name}: {RECORDS_PACKED.stat().st_size / 2**20:.1f} MB; "
          f"{EMBEDDINGS_PACKED.name}: {EMBEDDINGS_PACKED.stat().st_size / 2**20:.1f} MB "
          f"({V.shape[0]:,} x {V.shape[1]})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="turn the working corpus and vectors into baseline files")
    ap.add_argument("--pack", action="store_true")
    if ap.parse_args().pack:
        pack()
    else:
        ap.print_help()
        sys.exit(1)
