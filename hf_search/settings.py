"""Every tuned or chosen setting of the search, the test sets and the evaluation, in one place.

    python -m hf_search.settings          print the three tables (markdown)

Code reads its values from here; nothing else defines them. Each setting records:

- value:       what the code uses
- controls:    the component it changes (module, function)
- range:       the values investigated, or "not investigated"
- chosen_on:   the questions it was chosen on, or "not recorded"
- evidence:    the script, commit or log entry that shows how it was chosen

"Not recorded" means no script, log or commit message was found that shows how the
value was chosen (searched: git history, runs/repro-log.md, local/history-2026-12/).
Most search settings date from the first commit (65f2107, the Harvard Forest engine),
where only a code comment gives the reason.

Why here, in hf_search: edisearch imports hf_search (its engines are hf_search's
classes), so a module both packages read must sit in hf_search. This module imports
nothing from either package, so it can never be part of an import cycle.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Search: the engines (hf_search.corpus, hf_search.lexical, hf_search.semantic,
# hf_search.hybrid, edisearch.index.lexical, edisearch.index.store)
# ---------------------------------------------------------------------------

# Field weights of the lexical text: each field is repeated this many times.
FIELD_WEIGHTS = {"title": 4, "keywords": 3, "abstract": 2, "table": 1}

# Tokens: a letter, then letters, digits or underscores ("par_ac_down" stays one token).
TOKEN_RE = r"[A-Za-z][A-Za-z0-9_]{1,}"

# TF-IDF vectorizers (dataset text and column definitions).
TFIDF_NGRAM_RANGE = (1, 2)
TFIDF_SUBLINEAR_TF = True
TFIDF_MIN_DF = 1
TFIDF_MAX_DF = 0.6            # dataset index
TFIDF_COLUMN_MAX_DF = 0.5     # column-definition index

# Places reserved in a lexical result list of length k for datasets found through a
# single column definition: min(max(COLUMN_PLACES_MIN, k // COLUMN_PLACES_DIVISOR), found).
COLUMN_PLACES_MIN = 2
COLUMN_PLACES_DIVISOR = 4
COLUMN_CANDIDATES = 400       # best column definitions looked at per query

# BM25 (edisearch.index.lexical.BM25Index).
BM25_K1 = 1.2
BM25_B = 0.75

# Embeddings. The model name can be overridden with HF_SEARCH_EMBED_MODEL.
EMBED_MODEL = os.environ.get("HF_SEARCH_EMBED_MODEL", "bge-m3")
SEMANTIC_DOC_CHARS = 20000    # characters of a dataset's text that are embedded
QUERY_CHARS = 6000            # characters of a question that are embedded

# Rank fusion (hf_search.hybrid.HybridIndex):
#   score = 1 / (RRF_K + rank_semantic) + w / (RRF_K + rank_lexical)
RRF_K = 20
HYBRID_LEXICAL_DEPTH = 60     # the lexical top n that takes part in the fusion
LEX_WEIGHT = 0.5              # w in EDI's hybrids (edisearch.index.store)
LEX_WEIGHT_HF = 1.0           # w in the Harvard Forest engine: plain rank fusion

# ---------------------------------------------------------------------------
# Test sets: how their datasets were drawn (edisearch.measure.testset,
# edisearch.measure.draw_curated_heldout)
# ---------------------------------------------------------------------------

TESTSET_N = 40                    # datasets per AI-written set
TESTSET_SEED = 20261206           # search tuning set (data/testset_ai.jsonl)
TESTSET_HELDOUT_SEED = 20261209   # held-out set (data/testset_heldout.jsonl)
TESTSET_PER_SCOPE = 4             # at most this many datasets per site
TESTSET_MIN_ABSTRACT = 200        # characters of abstract, at least
TESTSET_DIFFERENT_MAX = 0.50      # word overlap above which a different-words question is reworded
TESTSET_DRAWN_FROM = "efd304f"    # commit whose corpus both sets were drawn from

CURATED_HELDOUT_SEED = 20261227
CURATED_HELDOUT_N_HF = 20
CURATED_HELDOUT_N_OTHER = 20
CURATED_HELDOUT_PER_SCOPE = 2
CURATED_HELDOUT_MIN_ABSTRACT = 200

# ---------------------------------------------------------------------------
# Evaluation (edisearch.measure.portal and the measurements built on it)
# ---------------------------------------------------------------------------

DEPTH = 100                   # ranks are recorded down to this depth; deeper counts as not found
FOUND_TOP = 5                 # a target is "found" when it is in the top FOUND_TOP
PORTAL_PARAMS = {"defType": "edismax", "fl": "packageid", "sort": "score,desc", "rows": 100}


@dataclass(frozen=True)
class Setting:
    name: str
    value: object
    controls: str
    range: str
    chosen_on: str
    evidence: str


NOT_RECORDED = "not recorded"
FIRST_COMMIT = "65f2107 (first commit), code comment only"
HF17 = "the 17 hand-written Harvard Forest questions (now curated questions 1-17)"

SEARCH = (
    Setting("FIELD_WEIGHTS", FIELD_WEIGHTS,
            "lexical text of a dataset: title, keywords, abstract, table text repeated "
            "(hf_search.corpus.lexical_doc; used by tf-idf and bm25)",
            "unweighted vs these weights; no other weights recorded", NOT_RECORDED,
            f"{FIRST_COMMIT}: unweighted, hf206 ranked 7th for 'microclimate hemlock tower'. "
            "Also 65f2107 (README, corpus.lexical_doc): column definitions left out of this text, "
            "since adding them dropped recall@5 from 0.90 to 0.80 on the 10 natural Harvard Forest "
            "questions (now curated questions 1-10)"),
    Setting("TOKEN_RE", TOKEN_RE, "tokens of tf-idf and bm25 (hf_search.lexical, edisearch.index.lexical)",
            "not investigated", NOT_RECORDED, f"{FIRST_COMMIT}: keeps 'par_ac_down' as one token"),
    Setting("TFIDF_NGRAM_RANGE", TFIDF_NGRAM_RANGE, "tf-idf: words and word pairs (hf_search.lexical.LexicalIndex)",
            NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("TFIDF_SUBLINEAR_TF", TFIDF_SUBLINEAR_TF, "tf-idf: 1 + log(tf) (hf_search.lexical.LexicalIndex)",
            NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("TFIDF_MIN_DF", TFIDF_MIN_DF, "tf-idf: rarest words kept (hf_search.lexical.LexicalIndex)",
            NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("TFIDF_MAX_DF", TFIDF_MAX_DF, "tf-idf dataset index: words in more than 60% of datasets dropped "
            "(hf_search.lexical.LexicalIndex)", NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("TFIDF_COLUMN_MAX_DF", TFIDF_COLUMN_MAX_DF, "tf-idf column-definition index: words in more than "
            "50% of definitions dropped (hf_search.lexical.LexicalIndex)", NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("COLUMN_PLACES_MIN, COLUMN_PLACES_DIVISOR", (COLUMN_PLACES_MIN, COLUMN_PLACES_DIVISOR),
            "places reserved for column-definition matches: min(max(2, k // 4), found) "
            "(hf_search.lexical.LexicalIndex.search)",
            "reserved places vs filling spare places only; no other sizes recorded", NOT_RECORDED,
            f"{FIRST_COMMIT}: spare places never occur, since a generic query scores hundreds of datasets"),
    Setting("COLUMN_CANDIDATES", COLUMN_CANDIDATES, "column definitions looked at per query "
            "(hf_search.lexical.LexicalIndex._attr_best)", NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("BM25_K1, BM25_B", (BM25_K1, BM25_B), "bm25 (edisearch.index.lexical.BM25Index)",
            "not investigated: the standard textbook defaults, on purpose", "none (standard defaults)",
            "f856d77: 'a baseline should be the textbook thing'"),
    Setting("EMBED_MODEL", EMBED_MODEL, "semantic engine and the hybrids (hf_search.ollama, hf_search.semantic, "
            "edisearch.index.semantic)", "not investigated; other models listed as future work",
            NOT_RECORDED, FIRST_COMMIT),
    Setting("SEMANTIC_DOC_CHARS", SEMANTIC_DOC_CHARS, "text embedded per dataset (hf_search.corpus.semantic_doc)",
            NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("QUERY_CHARS", QUERY_CHARS, "text embedded per question (hf_search.semantic.SemanticIndex.embed_query)",
            NOT_RECORDED, NOT_RECORDED, f"{FIRST_COMMIT}: Ollama returns HTTP 500 on some long inputs"),
    Setting("RRF_K", RRF_K, "fusion constant of the hybrids (hf_search.hybrid.HybridIndex)",
            "20 and 60 (paper section 2.5)",
            "20 since 65f2107 (code comment only); kept after a sweep on the search tuning set "
            "(80 questions) and the curated set (26): 106 questions",
            "python -m edisearch.measure.sweep (written for this record: the 2026-12-08 sweep was "
            "not saved; runs/repro-log.md, 'Hybrid fix', step 4, names it only)"),
    Setting("HYBRID_LEXICAL_DEPTH", HYBRID_LEXICAL_DEPTH, "lexical top n fused by the hybrids "
            "(hf_search.hybrid.HybridIndex.search)", NOT_RECORDED, NOT_RECORDED, FIRST_COMMIT),
    Setting("LEX_WEIGHT", LEX_WEIGHT, "w, the weight of the lexical half in EDI's hybrids "
            "(edisearch.index.store.get_engine, edisearch.serve.server)",
            "1.0, 0.75, 0.5, 0.35, 0.25", "search tuning set (80 questions) and curated set (26): 106 questions",
            "python -m edisearch.measure.sweep (full grid); adb9ea5 and runs/repro-log.md 'Hybrid fix' "
            "(2026-12-08: 1.0 vs 0.5); python -m edisearch.measure.weight (1.0 vs 0.5, also on the "
            "held-out set, written after w was fixed)"),
    Setting("LEX_WEIGHT_HF", LEX_WEIGHT_HF, "w in the Harvard Forest engine and in reproduce's like-for-like run "
            "(hf_search.hybrid.HybridIndex default, edisearch.measure.reproduce)",
            "not investigated: plain rank fusion, as in the original engine", "none", FIRST_COMMIT),
)

TEST_SETS = (
    Setting("TESTSET_N", TESTSET_N, "datasets per AI-written set (edisearch.measure.testset.sample)",
            "not investigated", "not tuned (set directly)", "runs/repro-log.md, AI-written EDI test set (2026-12-07)"),
    Setting("TESTSET_SEED", TESTSET_SEED, "draw of the search tuning set", "none (a seed)", "not tuned (a seed)",
            "runs/repro-log.md, AI-written EDI test set (2026-12-07)"),
    Setting("TESTSET_HELDOUT_SEED", TESTSET_HELDOUT_SEED, "draw of the held-out set", "none (a seed)", "not tuned (a seed)",
            "runs/repro-log.md (2026-12-09)"),
    Setting("TESTSET_PER_SCOPE", TESTSET_PER_SCOPE, "at most this many datasets per site", "not investigated",
            "not tuned (set directly)", "runs/repro-log.md, AI-written EDI test set (2026-12-07)"),
    Setting("TESTSET_MIN_ABSTRACT", TESTSET_MIN_ABSTRACT, "abstract length a dataset needs", "not investigated",
            "not tuned (set directly)", "runs/repro-log.md, AI-written EDI test set (2026-12-07)"),
    Setting("TESTSET_DIFFERENT_MAX", TESTSET_DIFFERENT_MAX, "different-words questions above this overlap "
            "are reworded (edisearch.measure.testset.check)", "calibrated, not swept",
            "the 7 paraphrased Harvard Forest questions: overlap 0.00-0.60, mean 0.33",
            "023b804; runs/repro-log.md (2026-12-07)"),
    Setting("TESTSET_DRAWN_FROM", TESTSET_DRAWN_FROM, "commit whose corpus both AI-written sets were drawn from",
            "-", "-", "edisearch.measure.testset.drawn_corpus"),
    Setting("CURATED_HELDOUT_SEED", CURATED_HELDOUT_SEED, "draw of the curated held-out datasets "
            "(edisearch.measure.draw_curated_heldout)", "none (a seed)", "not tuned (a seed)",
            "91dc671: rules fixed before the first run"),
    Setting("CURATED_HELDOUT_N_HF, CURATED_HELDOUT_N_OTHER", (CURATED_HELDOUT_N_HF, CURATED_HELDOUT_N_OTHER),
            "Harvard Forest and other datasets drawn", "not investigated", "not tuned (set directly)", "91dc671"),
    Setting("CURATED_HELDOUT_PER_SCOPE", CURATED_HELDOUT_PER_SCOPE, "at most this many per scope",
            "not investigated", "not tuned (set directly)", "91dc671"),
    Setting("CURATED_HELDOUT_MIN_ABSTRACT", CURATED_HELDOUT_MIN_ABSTRACT, "abstract length a dataset needs",
            "not investigated", "not tuned (set directly)", "91dc671"),
)

EVALUATION = (
    Setting("DEPTH", DEPTH, "ranks recorded to this depth, for EDI's portal and every engine "
            "(edisearch.measure.portal, run, weight, rewrite, sweep)", "not investigated", "not tuned (set directly)",
            "17c4954"),
    Setting("FOUND_TOP", FOUND_TOP, "a target is found when ranked in the top 5 (every 'found' count)",
            "not investigated", "not tuned (set directly)", "65f2107 (recall@5 from the start)"),
    Setting("PORTAL_PARAMS", PORTAL_PARAMS, "the query sent to EDI's search (edisearch.measure.portal)",
            "not investigated", "not tuned (set directly)",
            "17c4954; python -m edisearch.measure.portal --check reproduces the 8 hand-recorded portal ranks"),
)

GROUPS = {"Search": SEARCH, "Test sets": TEST_SETS, "Evaluation": EVALUATION}


def table(settings) -> str:
    lines = ["| # | Setting | Value | Controls | Range investigated | Chosen on | Evidence |",
             "|---:|---|---|---|---|---|---|"]
    for i, s in enumerate(settings, 1):
        lines.append(f"| {i} | {s.name} | {s.value!r} | {s.controls} | {s.range} | {s.chosen_on} | {s.evidence} |")
    return "\n".join(lines)


if __name__ == "__main__":
    for name, group in GROUPS.items():
        print(f"## {name}\n\n{table(group)}\n")
