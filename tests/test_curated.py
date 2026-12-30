"""The curated set (data/testset_curated.jsonl) is the one list of the 26 questions."""

import json
import unittest

from hf_search import curated
from edisearch.paths import DATA, ROOT


def _jsonl(name):
    return [json.loads(l) for l in (DATA / name).read_text(encoding="utf-8").splitlines() if l.strip()]


class CuratedFileTests(unittest.TestCase):
    def setUp(self):
        self.qs = curated.load()

    def test_numbered_1_to_26_in_group_order(self):
        self.assertEqual([q["number"] for q in self.qs], list(range(1, 27)))
        groups = [q["group"] for q in self.qs]
        self.assertEqual(groups, sorted(groups, key=curated.GROUPS.index))
        self.assertEqual({g: groups.count(g) for g in curated.GROUPS},
                         {"hf-metadata-terms": 10, "hf-paraphrased": 7,
                          "edi-comparison": 4, "citing-papers": 5})

    def test_every_question_is_complete_and_unique(self):
        fields = {"number", "group", "question", "targets", "matching_metadata",
                  "source", "provenance", "written_by"}
        for q in self.qs:
            self.assertEqual(set(q), fields, q["number"])
            self.assertTrue(q["targets"] and q["matching_metadata"], q["number"])
        self.assertEqual(len({q["question"] for q in self.qs}), len(self.qs))

    def test_every_citation_sentence_is_in_the_curated_set(self):
        # New sentences arrive through edisearch.evalset.build (queries.jsonl, qrels.jsonl,
        # local files, not committed); they are searched only once added to the curated
        # file, with the judged target. A fresh clone has neither file: nothing to check.
        if not ((DATA / "queries.jsonl").exists() and (DATA / "qrels.jsonl").exists()):
            self.skipTest("no data/queries.jsonl and data/qrels.jsonl (written by edisearch.evalset.build)")
        targets = {}
        for r in _jsonl("qrels.jsonl"):
            if r.get("relevance", 1) > 0:
                targets.setdefault(r["query_id"], set()).add(r["series_id"])
        cited = {q["provenance"]["query_id"]: q for q in self.qs if q["source"] == "citing paper"}
        for q in _jsonl("queries.jsonl"):
            if q.get("origin") != "citation":
                continue
            self.assertIn(q["query_id"], cited, f"{q['query_id']} is not in data/testset_curated.jsonl")
            mine = cited[q["query_id"]]
            self.assertEqual(mine["question"], q["text"])
            self.assertEqual(set(mine["targets"]), targets[q["query_id"]])
            self.assertEqual(mine["provenance"]["citing_doi"].lower(), q["provenance"]["citing_doi"].lower())

    def test_hand_recorded_portal_queries_are_curated_questions(self):
        # data/edi_vs_ours.json keeps only the portal ranks recorded by hand (portal --check).
        by_text = {q["question"]: q for q in self.qs}
        for saved in json.loads((DATA / "edi_vs_ours.json").read_text(encoding="utf-8")):
            self.assertIn(saved["query"], by_text)
            target = saved["target"].rsplit(".", 1)[0] if saved["target"].count(".") >= 2 else saved["target"]
            self.assertIn(target, by_text[saved["query"]]["targets"])

    def test_shortened_versions_point_to_their_sentence(self):
        by_number = {q["number"]: q for q in self.qs}
        for q in self.qs:
            if q["source"] == "shortened":
                full = by_number[q["provenance"]["shortened_from"]]
                self.assertEqual(full["source"], "citing paper")
                self.assertEqual(full["targets"], q["targets"])

    def test_harvard_forest_benchmark_reads_the_curated_set(self):
        from hf_search import benchmark
        self.assertEqual(benchmark.NATURAL, curated.harvard_forest("hf-metadata-terms"))
        self.assertEqual(benchmark.PARAPHRASE, curated.harvard_forest("hf-paraphrased"))
        self.assertEqual(curated.hf_id("knb-lter-hfr.4"), "hf004")

    def test_run_reads_the_citation_sentences_from_the_curated_set(self):
        from edisearch.measure import run
        qs = run.citation_queries(packages={})
        cited = [q for q in self.qs if q["source"] == "citing paper"]
        self.assertEqual([q["text"] for q in qs], [q["question"] for q in cited])
        self.assertEqual([q["query_id"] for q in qs], [q["provenance"]["query_id"] for q in cited])
        self.assertEqual([q["targets"] for q in qs], [q["targets"] for q in cited])

    def test_portal_questions_are_the_curated_set(self):
        from edisearch.measure import portal
        people = [q for q in portal.queries() if not q["source"].startswith("ai ")]
        self.assertEqual([q["query"] for q in people], [q["question"] for q in self.qs])
        self.assertEqual([q["targets"] for q in people], [sorted(q["targets"]) for q in self.qs])


class AppendixTests(unittest.TestCase):
    def test_appendix_b_of_the_paper_is_rendered_from_the_curated_file(self):
        # Read-only: the paper is compared, never written. Line endings are left to git.
        from edisearch.measure import curated as appendix
        paper = (ROOT / "reports" / "paper_hs_search.md").read_text(encoding="utf-8")
        start = paper.index(appendix.HEADING + "\n\n") + len(appendix.HEADING) + 2
        end = paper.find("\n## ", start)
        printed = paper[start:] if end < 0 else paper[start:end + 1]
        self.assertEqual(appendix.appendix().rstrip("\n"), printed.rstrip("\n"))


if __name__ == "__main__":
    unittest.main()
