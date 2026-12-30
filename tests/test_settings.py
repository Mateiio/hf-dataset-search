"""hf_search/settings.toml holds every setting; hf_search/settings.py only loads it."""

import os
import tomllib
import unittest

from hf_search import settings


def _toml():
    with settings.PATH.open("rb") as f:
        return tomllib.load(f)


class SettingsFileTests(unittest.TestCase):
    def test_sections_are_search_test_sets_evaluation(self):
        self.assertEqual(list(_toml()), list(settings.SECTIONS))

    def test_every_setting_has_its_value_and_how_it_was_chosen(self):
        for section, entries in _toml().items():
            for name, entry in entries.items():
                self.assertEqual(set(entry), set(settings.FIELDS), f"{section}.{name}")
                for field in settings.FIELDS[1:]:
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


if __name__ == "__main__":
    unittest.main()
