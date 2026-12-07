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
    def test_benchmark_queries_count_by_wording_wherever_they_came_from(self):
        from hf_search.benchmark import PARAPHRASE
        para = PARAPHRASE[0][0]
        rows = [{"query": para, "source": "findings section 4",
                 "ranks": {"edi_portal": None, "bm25": 3}},
                {"query": "a lake", "source": "findings section 4",
                 "ranks": {"edi_portal": 2, "bm25": 9}}]
        self.assertEqual(portal.by_source(rows, ["edi_portal", "bm25"]),
                         [("hand-written paraphrase", 1, [0, 1]),
                          ("findings section 4", 1, [1, 0])])
