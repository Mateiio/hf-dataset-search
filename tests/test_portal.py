"""Offline tests for the EDI-portal comparison (edisearch/measure/portal.py)."""

import unittest
from unittest import mock

from edisearch.measure import portal


class PortalTest(unittest.TestCase):
    def test_series_drops_revision_only(self):
        self.assertEqual(portal.series("knb-lter-hfr.206.39"), "knb-lter-hfr.206")
        self.assertEqual(portal.series("edi.552.1"), "edi.552")
        self.assertEqual(portal.series("edi.552"), "edi.552")

    def test_query_set_has_targets_and_no_repeats(self):
        qs = portal.queries()
        self.assertGreaterEqual(len(qs), 26)
        self.assertEqual(len({q["query"] for q in qs}), len(qs))
        self.assertTrue(all(q["targets"] for q in qs))

    def test_rank_and_sign_test(self):
        self.assertEqual(portal.rank_in(["a", "b", "c"], ["c", "b"]), 2)
        self.assertIsNone(portal.rank_in(["a"], ["z"]))
        self.assertEqual(portal.sign_test(0, 0), 1.0)
        self.assertAlmostEqual(portal.sign_test(10, 0), 2 / 1024)

    def test_portal_search_goes_through_authenticated_client(self):
        # Anonymous PASTA calls get 403 since 2026-07-30: the portal query must
        # use edisearch.acquire.pasta (key -> token cookie), not a bare GET.
        seen = {}
        xml = ("<resultset numFound='42'><document><packageid>knb-lter-hfr.206.39"
               "</packageid></document><document><packageid>edi.552.1</packageid>"
               "</document></resultset>")

        def fake_search(params):
            seen.update(params)
            return xml

        with mock.patch.object(portal.pasta, "search", fake_search):
            ranked, hits = portal.portal_ranked("soil temperature")
        self.assertEqual(ranked, ["knb-lter-hfr.206", "edi.552"])
        self.assertEqual(hits, 42)
        self.assertEqual(seen, {**portal.PORTAL_PARAMS, "q": "soil temperature"})

    def test_summary_counts_wins_against_edi(self):
        rows = [{"ranks": {"edi_portal": 3, "bm25": 1}},
                {"ranks": {"edi_portal": None, "bm25": None}},
                {"ranks": {"edi_portal": 2, "bm25": 9}}]
        s = portal.summarize(rows, ["bm25"])["bm25"]
        self.assertEqual((s["wins"], s["ties"], s["losses"]), (1, 1, 1))
        self.assertEqual(s["top10"], 2)


if __name__ == "__main__":
    unittest.main()


class BySourceTests(unittest.TestCase):
    def test_curated_questions_count_in_their_group_of_the_curated_file(self):
        # Saved comparisons may hold older labels in "source"; the curated file decides.
        from hf_search import curated
        qs = curated.load()
        para = next(q for q in qs if q["group"] == "hf-paraphrased")["question"]
        short = next(q for q in qs if q["source"] == "shortened")["question"]
        rows = [{"query": para, "source": "findings section 4",
                 "ranks": {"edi_portal": None, "bm25": 3}},
                {"query": short, "source": "findings section 4",
                 "ranks": {"edi_portal": 2, "bm25": 9}},
                {"query": "a lake", "source": "ai different words",
                 "ranks": {"edi_portal": 1, "bm25": 1}}]
        self.assertEqual(portal.by_source(rows, ["edi_portal", "bm25"]),
                         [("hf-paraphrased", 1, [0, 1]),
                          ("citing-papers", 1, [1, 0]),
                          ("ai different words", 1, [1, 1])])

    def test_curated_questions_carry_their_group_as_source(self):
        from hf_search import curated
        people = [q for q in portal.queries() if not q["source"].startswith("ai ")]
        self.assertEqual([q["source"] for q in people], [q["group"] for q in curated.load()])
        self.assertTrue(set(curated.GROUPS) <= set(portal.SOURCE_LABELS))


class AuthorGroupTests(unittest.TestCase):
    def test_ai_written_questions_are_never_mixed_with_peoples(self):
        rows = [{"source": "hf-metadata-terms"}, {"source": "citing-papers"},
                {"source": "ai own words"}, {"source": "ai different words"}]
        groups = dict(portal.author_groups(rows))
        self.assertEqual(len(groups["Questions written by people"]), 2)
        self.assertEqual([len(g) for g in groups.values()], [2, 1, 1])

    def test_heldout_questions_are_their_own_groups(self):
        rows = [{"source": "citing-papers"}, {"source": "ai different words"},
                {"source": "ai heldout different words"}, {"source": "ai heldout own words"}]
        groups = dict(portal.author_groups(rows))
        self.assertEqual([len(g) for g in groups.values()], [1, 1, 1, 1])
        self.assertIn(portal.SOURCE_LABELS["ai heldout different words"], groups)


class TestsetTests(unittest.TestCase):
    def test_overlap_counts_content_words_found_in_the_dataset(self):
        from types import SimpleNamespace
        from edisearch.measure import testset
        rec = SimpleNamespace(title="Stream chemistry", abstract="Weekly nitrate samples.",
                              keywords=["streams"])
        self.assertEqual(testset.overlap("stream nitrate", rec), 1.0)
        self.assertEqual(testset.overlap("the stream and its fish", rec), 0.5)
        self.assertEqual(testset.overlap("the of and", rec), 0.0)

    def test_every_dataset_of_the_first_set_has_both_questions(self):
        from edisearch.measure import testset
        wanted = testset.datasets()
        self.assertEqual(len(set(wanted)), testset.N)
        for q in testset.load_questions():
            self.assertTrue(q["own_words"] and q["different_words"])
            self.assertIn("AI", q["written_by"])

    def test_heldout_set_is_complete_and_shares_no_dataset_with_the_first(self):
        from edisearch.measure import testset
        held = testset.datasets("heldout")
        self.assertEqual(len(set(held)), testset.N)
        self.assertFalse(set(testset.datasets()) & set(held))
        for q in testset.load_questions("heldout"):
            self.assertTrue(q["own_words"] and q["different_words"])
            self.assertIn("AI", q["written_by"])

    def test_drawing_from_the_original_corpus_gives_the_fixed_lists(self):
        # The sets are fixed; the seeds reproduce them on the corpus they were drawn from.
        from edisearch.measure import testset
        corpus = testset.drawn_corpus()
        for which in testset.SETS:
            drawn = [testset.series(r.id) for r in testset.sample(which, corpus)]
            self.assertEqual(drawn, testset.datasets(which), which)
