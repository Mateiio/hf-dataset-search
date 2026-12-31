"""hf_search/settings.toml holds every setting; hf_search/settings.py only loads it."""

import os
import tomllib
import unittest

from hf_search import settings


def _toml():
    with settings.PATH.open("rb") as f:
        return tomllib.load(f)


class SettingsFileTests(unittest.TestCase):
    def test_sections_are_search_test_sets_evaluation_models(self):
        self.assertEqual(list(_toml()), list(settings.SECTIONS))

    def test_every_setting_has_its_value_and_how_it_was_chosen(self):
        for section, entries in _toml().items():
            for name, entry in entries.items():
                self.assertEqual(set(entry) - set(settings.OPTIONAL), set(settings.fields(section)),
                                 f"{section}.{name}")
                if "appendix" in entry:
                    self.assertIs(entry["appendix"], False, f"{section}.{name}: appendix is only ever false")
                for field in settings.fields(section)[1:]:
                    self.assertIsInstance(entry[field], str, f"{section}.{name}.{field}")
                    self.assertTrue(entry[field].strip(), f"{section}.{name}.{field}")
                self.assertTrue(name.isupper(), name)

    def test_names_are_unique_across_sections(self):
        names = [n for entries in _toml().values() for n in entries]
        self.assertEqual(len(names), len(set(names)))

    def test_loader_constants_equal_the_file(self):
        def python(v):
            if isinstance(v, list):
                return tuple(python(x) for x in v)
            if isinstance(v, dict):
                return {k: python(x) for k, x in v.items()}
            return v
        for entries in _toml().values():
            for name, entry in entries.items():
                if name == "EMBED_MODEL" and os.environ.get("HF_SEARCH_EMBED_MODEL"):
                    continue
                self.assertEqual(getattr(settings, name), python(entry["value"]), name)
                self.assertIs(type(getattr(settings, name)), type(python(entry["value"])), name)

    def test_types_the_code_expects(self):
        self.assertEqual(settings.TFIDF_NGRAM_RANGE, (1, 2))
        self.assertIsInstance(settings.FIELD_WEIGHTS, dict)
        self.assertIsInstance(settings.PORTAL_PARAMS, dict)
        self.assertIsInstance(settings.TFIDF_SUBLINEAR_TF, bool)
        self.assertIsInstance(settings.LEX_WEIGHT, float)
        self.assertIsInstance(settings.RRF_K, int)

    def test_the_loader_holds_no_values(self):
        # Everything a setting is lives in settings.toml; the .py only reads it.
        src = settings.PATH.with_suffix(".py").read_text(encoding="utf-8")
        for entries in _toml().values():
            for name in entries:
                self.assertNotIn(f"{name} =", src.replace("EMBED_MODEL = os.environ", ""), name)

    def test_modules_read_their_values_from_the_settings(self):
        from hf_search import corpus, hybrid, paths
        from edisearch.index import store
        from edisearch.measure import portal, sweep, testset
        self.assertIs(corpus.FIELD_WEIGHTS, settings.FIELD_WEIGHTS)
        self.assertEqual(hybrid.HybridIndex(semantic=object(), lexical=object(), records=[]).rrf_k,
                         settings.RRF_K)
        self.assertEqual(paths.EMBED_MODEL, settings.EMBED_MODEL)
        self.assertEqual(store.LEX_WEIGHT, settings.LEX_WEIGHT)
        self.assertIs(portal.PORTAL_PARAMS, settings.PORTAL_PARAMS)
        self.assertEqual((testset.N, testset.SEED), (settings.TESTSET_N, settings.TESTSET_SEED))
        self.assertEqual((testset.ABSTRACT_CHARS, testset.DIFFERENT_MEAN_MAX),
                         (settings.TESTSET_ABSTRACT_CHARS, settings.TESTSET_DIFFERENT_MEAN_MAX))
        self.assertEqual((sweep.WEIGHTS, sweep.CONSTANTS), (settings.SWEEP_WEIGHTS, settings.SWEEP_CONSTANTS))
        self.assertIn(settings.LEX_WEIGHT, sweep.WEIGHTS)
        self.assertIn(settings.RRF_K, sweep.CONSTANTS)
        from edisearch.measure import rewrite
        self.assertEqual(rewrite.MODELS[1:], [settings.CLAUDE_HAIKU, settings.CLAUDE_SONNET])
        self.assertEqual(portal.SIGNIFICANCE, settings.SIGNIFICANCE)

    def test_the_models_section_names_the_models_the_code_uses(self):
        models = {e["value"] for e in _toml()["models"].values()}
        self.assertIn(_toml()["search"]["EMBED_MODEL"]["value"], models)
        from edisearch.measure import rewrite
        self.assertLessEqual(set(rewrite.MODELS[1:]), models)
        self.assertEqual(settings.BGE_M3, "bge-m3")


class AppendixCTests(unittest.TestCase):
    def test_appendix_c_of_the_paper_is_rendered_from_the_settings(self):
        # Read-only: the paper is compared, never written. Line endings are left to git.
        from edisearch.measure import appendix_settings
        from edisearch.paths import ROOT
        paper = (ROOT / "reports" / "paper_hs_search.md").read_text(encoding="utf-8")
        start = paper.index(appendix_settings.HEADING + "\n")
        end = paper.find("\n## ", start)
        printed = paper[start:] if end < 0 else paper[start:end + 1]
        self.assertEqual(appendix_settings.appendix().rstrip("\n"), printed.rstrip("\n"))

    def test_settings_marked_appendix_false_are_left_out(self):
        from edisearch.measure import appendix_settings
        text = appendix_settings.appendix()
        left_out = [(s, n) for s, es in settings.SETTINGS.items() for n, e in es.items()
                    if e.get("appendix") is False]
        self.assertIn(("evaluation", "SPLITS"), left_out)
        self.assertIn(("evaluation", "SPLIT_SEED"), left_out)
        for section, name in left_out:
            self.assertNotIn(f"| {settings.SETTINGS[section][name]['label']} |", text, name)
        self.assertIn("| Bootstrap resamples | 10,000, seed 20261229 |", text)

    def test_every_file_named_is_a_relative_link(self):
        # A file name is printed only as a markdown link relative to reports/, never as
        # plain text or in backticks; the link's target exists.
        import re
        from edisearch.measure import appendix_settings
        from edisearch.paths import ROOT
        text = appendix_settings.appendix()
        links = re.findall(r"\[([^\]]+)\]\((\.\./[^)]+)\)", text)
        self.assertIn(("hf_search/settings.toml", "../hf_search/settings.toml"), links)
        for label, target in links:
            self.assertEqual(target, "../" + label)
            self.assertTrue((ROOT / "reports" / target).resolve().exists(), target)
        bare = re.sub(r"\[[^\]]+\]\(\.\./[^)]+\)", "", text)
        self.assertIsNone(re.search(r"[\w/.-]+\.(?:py|toml|jsonl?|md|ipynb|csv)\b", bare), "a file name outside a link")

    def test_every_search_setting_has_a_wording_for_how_it_was_set(self):
        from edisearch.measure import appendix_settings
        for name, entry in settings.SETTINGS["search"].items():
            self.assertTrue(appendix_settings.how_set(entry), name)
        for name in ("LEX_WEIGHT", "RRF_K"):   # w and k were chosen together
            self.assertEqual(appendix_settings.how_set(settings.SETTINGS["search"][name]),
                             "chosen on test questions (Section 2.5)", name)


if __name__ == "__main__":
    unittest.main()
