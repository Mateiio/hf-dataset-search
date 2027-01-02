"""The guide to the AI-written questions (edisearch.measure.question_analysis)."""

import unittest
from unittest import mock

from edisearch.measure import question_analysis as qa


class ShapeTests(unittest.TestCase):
    def test_shape_counts_years_names_and_question_words(self):
        s = qa.shape(["how much rain fell in Vermont, 1990-2000", "snow depth grids"])
        self.assertEqual((s["n"], s["year"], s["named"], s["wh"]), (2, 0.5, 0.5, 0.5))
        self.assertEqual(s["words"], 5.0)

    def test_openings_use_the_first_two_words(self):
        self.assertEqual(qa.openings(["Counts of fish", "counts of birds", "how much"]).most_common(1)[0], ("counts of", 2))


class DuplicateTests(unittest.TestCase):
    def test_near_duplicates_find_questions_that_differ_only_in_the_year(self):
        qs = [{"different_words": "shell lengths of snails on the Georgia coast, autumn 2002"},
              {"different_words": "shell lengths of snails on the Georgia coast, autumn 2008"},
              {"different_words": "krill abundance off California"}]
        with mock.patch.object(qa.testset, "load_questions", return_value=qs):
            d = qa.near_duplicates("train")
        self.assertEqual(len(d), 1)
        self.assertGreaterEqual(d[0][0], 0.5)


class MeaningTests(unittest.TestCase):
    def test_meaning_reports_when_the_embedder_is_missing(self):
        qs = [{"own_words": "a", "different_words": "b"}]
        with mock.patch.object(qa.testset, "load_questions", return_value=qs), \
             mock.patch("hf_search.ollama.embed", side_effect=ConnectionError):
            self.assertIn("not computed", qa.meaning("train"))


if __name__ == "__main__":
    unittest.main()
