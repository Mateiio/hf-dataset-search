"""The report on the new sets' questions (edisearch.measure.question_report)."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from edisearch.measure import question_report as qr, testset


class SkimTests(unittest.TestCase):
    def test_the_skim_sample_is_fixed_by_its_seed_and_keeps_the_set_order(self):
        with TemporaryDirectory() as d:
            f = Path(d) / "q.jsonl"
            f.write_text("".join(json.dumps({"dataset": f"edi.{i}"}) + "\n" for i in range(100, 0, -1)),
                         encoding="utf-8")
            with mock.patch.dict(testset.EXPANSION, {"test": f}):
                a, b = qr.skim("test", 10, 7), qr.skim("test", 10, 7)
                self.assertEqual(a, b)
                self.assertEqual(len(set(a)), 10)
                order = [f"edi.{i}" for i in range(100, 0, -1)]
                self.assertEqual(a, [s for s in order if s in set(a)])
                self.assertNotEqual(a, qr.skim("test", 10, 8))
                self.assertEqual(len(qr.skim("test", 500, 7)), 100)

    def test_the_sample_size_and_seed_are_the_settings(self):
        from hf_search import settings
        self.assertEqual((qr.SKIM_N, qr.SKIM_SEED), (settings.EXPANSION_SKIM_N, settings.EXPANSION_SKIM_SEED))


if __name__ == "__main__":
    unittest.main()
