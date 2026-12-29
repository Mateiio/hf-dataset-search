"""Semantic search: one bge-m3 vector per dataset, cosine similarity.

Build once (~40 s for 458 datasets), then every query is one embedding call plus
a matrix multiply -- effectively instant. The vectors ship with the repo, so
only the query needs a model at runtime.

This is what lexical search cannot do: on queries that share no vocabulary with
their target, TF-IDF scores 0.00 and this scores 0.43.

    python -m hf_search.semantic --build
    python -m hf_search.semantic "light below the canopy"
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass

import numpy as np

from hf_search import corpus, ollama
from hf_search.lexical import Hit
from hf_search.paths import (EMBEDDING_IDS, EMBEDDINGS, EMBED_MODEL, OLLAMA_HOST,
                             ensure_data_dir)
from hf_search.settings import QUERY_CHARS
from hf_search.trace import NULL


# Query vectors already computed in this process. bge-m3 gives the same vector for
# the same text every time (checked), so a measurement that sends one question to
# several engines asks Ollama once, not once per engine.
_QUERY_VECTORS: dict[str, np.ndarray] = {}


def _embed_once(text: str) -> np.ndarray:
    if text not in _QUERY_VECTORS:
        if len(_QUERY_VECTORS) >= 20000:
            _QUERY_VECTORS.clear()
        _QUERY_VECTORS[text] = np.asarray(ollama.embed([text])[0], dtype="float32")
    return _QUERY_VECTORS[text].copy()


@dataclass
class _Store:
    ids: list
    V: np.ndarray


class SemanticIndex:
    """Dataset-level vectors only.

    Column texts are short, so their cosine against a short query runs
    systematically high: promoting a dataset by its best-matching column would
    let an unrelated dataset's stray column outrank the right one. Column
    matching is left to the TF-IDF column index in `lexical.py`.
    """

    def __init__(self, ids, vectors, records=None):
        self.ids = list(ids)
        self.V = vectors                              # L2-normalised
        self.records = records if records is not None else corpus.load()
        self.by_id = {r.id: r for r in self.records}

    @classmethod
    def load(cls, records=None) -> "SemanticIndex":
        if not EMBEDDINGS.exists():
            raise SystemExit(
                f"No embeddings at {EMBEDDINGS}.\n"
                f"Fetch the baseline: python -m edisearch.baseline fetch\n"
                f"Or embed the records again (needs Ollama): python -m hf_search.semantic --build")
        V = np.load(EMBEDDINGS)
        ids = json.loads(EMBEDDING_IDS.read_text(encoding="utf-8"))
        return cls(ids, V, records)

    def embed_query(self, text: str, trace=NULL) -> np.ndarray:
        # Ollama returns HTTP 500 on some inputs (empty strings, occasional odd
        # encodings). A zero vector scores zero against everything, which is the
        # honest outcome for a query that could not be embedded -- better than
        # killing a benchmark run of 1,360 queries.
        with trace.stage("embed", f"Embed query with {EMBED_MODEL} via Ollama") as st:
            text = (text or "").strip()[:QUERY_CHARS]
            st.fact("endpoint", f"POST {OLLAMA_HOST}/api/embed")
            st.fact("model", EMBED_MODEL)
            st.fact("input characters", len(text))
            if not text:
                st.fact("result", "empty query -> zero vector")
                return np.zeros(self.V.shape[1], dtype="float32")
            t0 = time.perf_counter()
            try:
                q = _embed_once(text)
            except ollama.OllamaUnavailable:
                raise
            except Exception as e:                        # noqa: BLE001
                st.fact("result", f"embedding failed ({str(e)[:80]}) -> zero vector")
                st.note("A zero vector scores 0 against every dataset, so the "
                        "semantic side contributes nothing to this search.")
                return np.zeros(self.V.shape[1], dtype="float32")
            st.fact("round trip to Ollama", f"{(time.perf_counter() - t0) * 1000:.0f} ms")
            norm = float(np.linalg.norm(q))
            st.fact("dimensions", int(q.shape[0]))
            st.fact("L2 norm before unit-scaling", round(norm, 4))
            st.fact("first 6 components",
                    "  ".join(f"{x:+.3f}" for x in q[:6]) + "  ...")
            st.note("The query is now a point on the same 1024-d unit sphere as "
                    f"the {len(self.ids)} dataset vectors. Cosine similarity is then a plain "
                    "dot product.")
            return q / (norm or 1.0)

    def _sims(self, q: np.ndarray, trace=NULL) -> np.ndarray:
        """`V @ q` with a trace of what the ranking looks like."""
        with trace.stage("cosine", "Cosine against dataset vectors") as st:
            sims = self.V @ q                         # cosine: both unit-norm
            if trace.on:
                order = np.argsort(-sims)
                st.fact("matrix", f"{self.V.shape[0]} x {self.V.shape[1]} float32")
                st.fact("operation", "one matrix-vector product, no index")
                st.fact("best / median / worst cosine",
                        f"{sims[order[0]]:.4f} / {np.median(sims):.4f} / "
                        f"{sims[order[-1]]:.4f}")
                gap = float(sims[order[0]] - sims[order[1]]) if len(order) > 1 else 0.0
                st.fact("gap between #1 and #2", f"{gap:.4f}")
                st.table("Top cosines", ["rank", "dataset", "title", "cosine"],
                         [[r + 1, self.ids[i],
                           (self.by_id[self.ids[i]].title[:60]
                            if self.ids[i] in self.by_id else ""),
                           round(float(sims[i]), 4)]
                          for r, i in enumerate(order[:8])],
                         "Dense scores cluster tightly; a small gap at the top "
                         "means the model saw several datasets as similarly "
                         "plausible.")
            return sims

    def search(self, query: str, k: int = 20, trace=NULL) -> list[Hit]:
        q = self.embed_query(query, trace=trace)
        sims = self._sims(q, trace=trace)
        out = []
        for i in np.argsort(-sims)[:k]:
            d = self.ids[i]
            out.append(Hit(d, float(sims[i]),
                           self.by_id[d].title if d in self.by_id else "",
                           "semantic similarity"))
        return out


def build(batch: int = 8, verbose: bool = True) -> SemanticIndex:
    """Embed every dataset. Needs Ollama; run once."""
    if not ollama.available():
        raise ollama.OllamaUnavailable()
    if not ollama.has_model():
        raise ollama.OllamaUnavailable(f"Model {EMBED_MODEL} is not pulled.")

    recs = corpus.load(verbose=verbose)
    ids, vecs = [], []
    t0 = time.perf_counter()
    for i in range(0, len(recs), batch):
        chunk = recs[i:i + batch]
        try:
            embs = ollama.embed([corpus.semantic_doc(r) for r in chunk])
        except Exception as e:                        # noqa: BLE001
            print(f"  batch at {i} failed ({str(e)[:60]}); one at a time")
            embs = []
            for r in chunk:
                try:
                    embs.append(ollama.embed([corpus.semantic_doc(r)])[0])
                except Exception:                     # noqa: BLE001
                    embs.append(None)
        for r, e in zip(chunk, embs):
            if e is None:
                print(f"  {r.id}: no embedding, skipped")
                continue
            ids.append(r.id)
            vecs.append(e)
        if verbose and (i // batch) % 10 == 0 and i:
            rate = i / max(time.perf_counter() - t0, 1e-9)
            print(f"  {i}/{len(recs)}  ({rate:.1f}/s, "
                  f"~{(len(recs) - i) / max(rate, 1e-9):.0f}s left)")

    V = np.asarray(vecs, dtype="float32")
    V /= (np.linalg.norm(V, axis=1, keepdims=True) + 1e-12)
    ensure_data_dir()
    np.save(EMBEDDINGS, V)
    EMBEDDING_IDS.write_text(json.dumps(ids), encoding="utf-8")
    if verbose:
        print(f"\nembedded {len(ids)} datasets into {V.shape[1]}-d vectors in "
              f"{time.perf_counter() - t0:.0f}s -> {EMBEDDINGS.name} "
              f"({EMBEDDINGS.stat().st_size / 1e6:.1f} MB)")
    return SemanticIndex(ids, V, recs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("-k", type=int, default=10)
    a = ap.parse_args()

    if a.build:
        build()
        sys.exit(0)
    if not a.question:
        print(__doc__)
        sys.exit(1)
    idx = SemanticIndex.load()
    for h in idx.search(" ".join(a.question), k=a.k):
        print(f"  {h.score:.3f}  {h.dataset:8s} {h.title[:66]}")
