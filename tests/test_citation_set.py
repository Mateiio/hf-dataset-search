"""The citation set's masking, prompts and judgment parsing (edisearch.evalset.citation_set)."""

import unittest

from edisearch.evalset import citation_set as cs


class MaskTests(unittest.TestCase):
    def test_identifiers_and_markers_are_removed_and_the_rest_kept(self):
        s = ("Zooplankton were counted in Toolik Lake from 2003-2017 (Budy et al., 2019; Kling 2020) "
             "[12], see https://doi.org/10.6073/pasta/abc123 and knb-lter-arc.10272.5.")
        m = cs.mask(s)
        self.assertEqual(m, "Zooplankton were counted in Toolik Lake from 2003-2017, see and.")
        self.assertIn("2003-2017", cs.mask("rainfall (2003-2017) at the site"))
        self.assertEqual(cs.mask("as shown by Smith et al. (2019), soils warmed"), "as shown by, soils warmed")
        self.assertEqual(cs.mask("data (12-15) and 10.1234/x.y"), "data and")
        self.assertEqual(cs.mask("available: 10.6073/ pasta/1de25c7fd5bc23dc39171d66b29652ac; "
                                 "1030af44239528ce4e17f7f585d00462."), "available.")

    def test_the_title_is_removed_case_ignored(self):
        self.assertEqual(cs.mask("We used the Ice Duration Of Lakes data.", "ice duration of lakes"),
                         "We used the data.")


class PromptTests(unittest.TestCase):
    def test_the_prompts_are_the_quoted_blocks_of_step_4(self):
        p = cs.prompts()
        self.assertTrue(p["A"].startswith("Below is a sentence from a scientific paper. The paper cites"))
        self.assertTrue(p["A"].endswith("Sentence: {sentence}"))
        self.assertNotIn("search", p["A"].lower())
        self.assertNotIn("search", p["B"].lower())
        self.assertIn("{title}", p["B"])
        self.assertTrue(p["B"].endswith("Abstract (start): {abstract}"))

    def test_parse_judgment_accepts_only_the_allowed_values(self):
        self.assertEqual(cs.parse_judgment("A", '{"reason": "describes", "details": ["soil"]}')["reason"], "describes")
        self.assertEqual(cs.parse_judgment("B", '```json\n{"match": "partly"}\n```'), {"match": "partly"})
        with self.assertRaises(ValueError):
            cs.parse_judgment("A", '{"reason": "cites"}')
        with self.assertRaises(ValueError):
            cs.parse_judgment("B", "yes")


if __name__ == "__main__":
    unittest.main()


class ExtractTests(unittest.TestCase):
    DS = {"doi": "10.6073/pasta/abc", "title": "Daily soil temperatures in experimental plots",
          "creators": ["Shaver, Gaius"], "year": 2016, "scope": None, "identifier": None}

    def test_et_al_author_year_is_found_in_the_body(self):
        from edisearch.evalset import extract
        text = ("Introduction\nSoil warmed by two degrees in the fertilized plots over twenty years "
                "as recorded by Shaver et al. (2016) at the field station.\n")
        best = extract.best_query(extract.find(text, self.DS))
        self.assertIsNotNone(best)
        self.assertIn("Shaver et al. (2016)", best["sentence"])

    def test_a_data_statement_sentence_is_used_when_the_body_has_none(self):
        from edisearch.evalset import extract
        text = ("Results\nTemperatures rose steadily across all plots.\n"
                "Data Availability Statement\nSoil temperature data (Shaver, 2016) are available from "
                "the Environmental Data Initiative and were used for all analyses here.\n"
                "References\nShaver, G. 2016. Daily soil temperatures in experimental plots. "
                "doi:10.6073/pasta/abc\n")
        hits = extract.find(text, self.DS, reflist_start=text.index("References"))
        best = extract.best_query(hits)
        self.assertIsNotNone(best)
        self.assertTrue(best["in_data_statement"])
        self.assertIn("are available", best["sentence"])
