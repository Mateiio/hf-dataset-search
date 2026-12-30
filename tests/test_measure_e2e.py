"""Offline tests for what notebooks/06-hf-search-e2e.ipynb calls: the comparison
table and verdicts, the word-weight table, and the saved rewrites."""

import unittest

from edisearch.acquire import pasta
from edisearch.measure import portal, rewrite, weight


def _row(source, edi, **ours):
    return {"query": f"{source} {edi} {sorted(ours.items())}", "source": source,
            "ranks": {"edi_portal": edi, **ours}}


class ComparisonTableTest(unittest.TestCase):
    def test_verdict_words_follow_the_sign_test(self):
        self.assertEqual(portal.verdict(22, 9), "significantly better than EDI")   # p = 0.03
        self.assertEqual(portal.verdict(22, 10), "not significant")                # p = 0.0501
        self.assertEqual(portal.verdict(6, 19), "significantly worse than EDI")
        self.assertEqual(portal.verdict(19, 11), "not significant")                # p = 0.20

    def test_table_counts_found_and_pairs_per_group(self):
        rows = [_row("ai different words", 1, semantic=3),
                _row("ai different words", None, semantic=2),
                _row("ai different words", 4, semantic=9),
                _row("citing-papers", 2, semantic=2)]
        t = {(r["group"], r["search"]): r for r in portal.table({"rows": rows})}
        ai = t[(portal.SOURCE_LABELS["ai different words"], "semantic")]
        self.assertEqual((ai["found"], ai["higher"], ai["lower"], ai["same"]), (2, 1, 2, 0))
        self.assertEqual(t[(portal.SOURCE_LABELS["ai different words"], "EDI's search")]["found"], 2)
        people = t[(portal.CURATED, "semantic")]
        self.assertEqual((people["n"], people["same"]), (1, 1))


class WeightTableTest(unittest.TestCase):
    def test_table_compares_each_question_at_both_weights(self):
        qs = [("first", "different_words", "q1", ["a"]), ("first", "different_words", "q2", ["b"])]
        rk = {f"{m}|{w}|{q}": r for m in weight.MODES
              for (w, q, r) in [(1.0, "q1", 8), (0.5, "q1", 2), (1.0, "q2", None), (0.5, "q2", 50)]}
        orig = weight.questions
        weight.questions = lambda: qs
        try:
            rows = weight.table(rk)
        finally:
            weight.questions = orig
        r = rows[0]
        self.assertEqual((r["found at 1.0"], r["found at 0.5"], r["higher at 0.5"], r["lower at 0.5"]),
                         (0, 1, 2, 0))


class SavedRewritesTest(unittest.TestCase):
    def test_every_question_has_a_saved_rewrite_from_every_model(self):
        # The rewrites are committed inputs: the notebook and the CLI must not need a model.
        for which in rewrite.SETS:
            its = rewrite.items(which)
            rw = rewrite.rewrites(which, [t for t, _, _ in its])   # raises if any is missing
            self.assertEqual(len(rw), len(its) * len(rewrite.MODELS), which)
            self.assertTrue(all(rw[("none", t)] == t for t, _, _ in its))

    def test_found_table_counts_against_no_rewriting(self):
        its = [("q1", ["a"], "different_words"), ("q2", ["b"], "different_words")]
        rw = {(m, t): f"{m} {t}" for m in rewrite.MODELS for t in ("q1", "q2")}
        ranks = {}
        for e in rewrite.ENGINES:
            for t, base, new in (("q1", 9, 3), ("q2", 2, 7)):
                ranks[("none", "alone", e, t)] = base
                for m in rewrite.MODELS[1:]:
                    ranks[(m, "alone", e, t)] = new
                    ranks[(m, "appended", e, t)] = new
        rows = rewrite.found_table("first", its, ranks)
        none = next(r for r in rows if r["rewrite"] == "none" and r["engine"] == "hybrid-bm25")
        haiku = next(r for r in rows if r["rewrite"] == "claude-haiku-5-5"
                     and r["search with"] == "appended" and r["engine"] == "hybrid-bm25")
        self.assertEqual(none["found"], 1)
        self.assertEqual((haiku["found"], haiku["higher"], haiku["lower"]), (1, 1, 1))


class EdiKeyTest(unittest.TestCase):
    def test_has_key_answers_yes_or_no_only(self):
        self.assertIsInstance(pasta.has_key(), bool)


class HybridTieTest(unittest.TestCase):
    def test_equal_fused_scores_are_ordered_by_semantic_rank_then_id(self):
        # Equal fused scores must come out in the same order in every process.
        import numpy as np
        from hf_search.hybrid import HybridIndex
        from hf_search.lexical import Hit

        class Sem:
            ids = ["a", "b", "c", "d"]
            def embed_query(self, q, trace=None): return None
            def _sims(self, q, trace=None): return np.array([0.9, 0.8, 0.7, 0.6])

        class Lex:      # a and b swap ranks: 1/20 + 1/21 against 1/21 + 1/20, an exact tie
            def search(self, q, k=60, trace=None):
                return [Hit("b", 1, "", "w"), Hit("a", 1, "", "w")]

        idx = HybridIndex(semantic=Sem(), lexical=Lex(), records=[], lex_weight=1.0)
        hits = idx.search("q", k=4)
        self.assertEqual(hits[0].score, hits[1].score)
        self.assertEqual([h.dataset for h in hits], ["a", "b", "c", "d"])


if __name__ == "__main__":
    unittest.main()
