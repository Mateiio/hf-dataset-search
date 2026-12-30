"""The word-matching half's weight in the hybrid fusion."""

import unittest

import numpy as np

from hf_search.hybrid import HybridIndex
from hf_search.lexical import Hit


class _Sem:
    # semantic: target first, the word matches a, b, c only 31st-33rd of 40
    ids = ["target"] + [f"x{i}" for i in range(29)] + ["a", "b", "c"] + [f"y{i}" for i in range(7)]

    def embed_query(self, query, trace=None):
        return None

    def _sims(self, q, trace=None):
        return np.linspace(0.9, 0.1, len(self.ids))


class _Lex:
    def search(self, query, k=60, trace=None):    # words: target absent
        return [Hit(d, 1.0, "", "") for d in ("a", "b", "c")]


def _order(w):
    h = HybridIndex(semantic=_Sem(), lexical=_Lex(), records=[], lex_weight=w)
    return [x.dataset for x in h.search("q", k=4)]


class HybridWeightTests(unittest.TestCase):
    def test_full_weight_lets_word_matches_pass_a_semantic_first(self):
        self.assertEqual(_order(1.0)[0], "a")

    def test_half_weight_keeps_the_semantic_first_on_top(self):
        self.assertEqual(_order(0.5)[0], "target")

    def test_edi_engines_use_the_store_weight(self):
        from edisearch.index import store
        self.assertEqual(store.LEX_WEIGHT, 0.5)
        import inspect
        self.assertEqual(inspect.signature(HybridIndex).parameters["lex_weight"].default, 1.0)


if __name__ == "__main__":
    unittest.main()
