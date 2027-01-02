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


class SelectionTests(unittest.TestCase):
    """Step 2, item 3a: the ranking (selection R) and judge B's choice (selection J)."""

    def hit(self, kind, start, sentence, ref=False, da=False):
        return {"kind": kind, "char_start": start, "in_reference_list": ref,
                "in_data_statement": da, "sentence": sentence}

    def test_tiers_follow_how_a_sentence_points(self):
        self.assertEqual(cs.tier(self.hit("doi", 0, ""), 0), 0)
        self.assertEqual(cs.tier(self.hit("marker", 0, ""), 0), 0)
        self.assertEqual(cs.tier(self.hit("author_year", 0, ""), cs.MIN_SHARED), 1)
        self.assertEqual(cs.tier(self.hit("author_year", 0, "", da=True), 0), 2)
        self.assertEqual(cs.tier(self.hit("author_year", 0, ""), cs.MIN_SHARED - 1), 3)

    def test_rank_puts_strong_sentences_first_and_drops_short_and_entries(self):
        hits = [self.hit("author_year", 10, "Rainfall was measured following Smith et al. (2019) at the sites."),
                self.hit("marker", 50, "We used stream chemistry records from the long term site [4]."),
                self.hit("doi", 90, "Smith J. 2019. Stream data. EDI. https://doi.org/10.6073/pasta/x", ref=True),
                self.hit("author_year", 5, "See Smith (2019).")]
        out = cs.rank(hits, None, "")
        self.assertEqual([c["kind"] for c in out], ["marker", "author_year"])
        self.assertEqual(out[0]["tier"], 0)

    def test_j_takes_the_first_yes_then_the_first_partly_then_the_first(self):
        self.assertEqual(cs.choose(["no", "partly", "yes", "yes"]), 2)
        self.assertEqual(cs.choose(["no", None, "partly"]), 2)
        self.assertEqual(cs.choose(["no", "unclear"]), 0)
        self.assertEqual(cs.choose([]), 0)


class ExtractionFixTests(unittest.TestCase):
    """Fixes from the development part's papers with no candidate sentence (rules, Step 2, item 3b)."""

    DS = {"doi": "10.6073/pasta/69b3391e13955392587413ecbfc7c298", "title": "Ice Duration - Madison Lakes Area",
          "creators": ["Magnuson, John J"], "year": "2023"}

    def test_a_split_edi_doi_leaves_no_fragment(self):
        s = "Discharge at https://doi.org/10.6073/ pasta/4e1b5546 c7441c0a843d81 94dc14a2be was measured daily."
        self.assertEqual(cs.mask(s), "Discharge at was measured daily.")

    def test_superscript_markers_are_found_only_without_bracketed_markers(self):
        from edisearch.evalset import extract
        body = ("Ice cover shortened over the century5,6. EDI datasets analyzed included ice duration26; "
                "nutrients and carbon41; and the area was 3 km2 in size.\n")
        refs = ("References\n26. Magnuson, J. J. Ice Duration. Environmental Data Initiative "
                "https://doi.org/10.6073/PASTA/69B3391E13955392587413ECBFC7C298 (2023).\n")
        text = body + refs
        hits = extract.find(text, self.DS, reflist_start=text.index("References"))
        self.assertIn("ice duration26", " ".join(h["sentence"] for h in hits if h["kind"] == "marker"))
        bracketed = "Earlier work [3] differs. " + text
        hits = extract.find(bracketed, self.DS, reflist_start=bracketed.index("References"))
        self.assertFalse([h for h in hits if h["kind"] == "marker"])

    def test_a_dataset_tag_before_an_entry_keeps_its_author(self):
        from edisearch.evalset import extract
        text = ("Refs\n[dataset] Tang, J., 2017. Canopy fluorescence. "
                "https://doi.org/10.6073/pasta/99c883ee28987ac32a98d621c7ec3bb6.\n")
        lab = extract.entry_label(text, 5, text.index("10.6073"))
        self.assertEqual((lab["style"], lab["surname"], lab["year"]), ("author", "Tang", "2017"))

    def test_line_numbers_are_blanked_without_moving_offsets(self):
        from edisearch.evalset import extract
        text = "".join(f"Line of prose number {i} here {100 + i} \n" for i in range(40))
        out = extract.blank_line_numbers(text)
        self.assertEqual(len(out), len(text))
        self.assertNotIn("139", out)
        self.assertIn("number 39 here", out)

        self.assertEqual(extract.blank_line_numbers("Plain.\n" * 40), "Plain.\n" * 40)

    def test_superscript_markers_are_masked_but_units_kept(self):
        self.assertEqual(cs.mask("EDI datasets included ice duration26; major ions42,43; plots of 3 m2."),
                         "EDI datasets included ice duration; major ions; plots of 3 m2.")
