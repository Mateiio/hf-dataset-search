"""The question writer of the new sets (edisearch.measure.write_questions) and the
batches of edisearch.measure.testset. Nothing here sends anything to a model."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from edisearch.measure import testset, write_questions as wq


def _draw(tmp: Path, sets: dict) -> Path:
    p = tmp / "draw.json"
    p.write_text(json.dumps({"sets": sets}), encoding="utf-8")
    return p


class RulesTests(unittest.TestCase):
    def test_the_rules_are_the_quoted_block_of_testset_ai_word_for_word(self):
        text = wq.rules()
        self.assertTrue(text.startswith("For each dataset, write two search questions."))
        self.assertTrue(text.endswith("rather than to any dataset on the same topic."))
        self.assertIn("**Own words:**", text)
        self.assertIn("**Different words:**", text)
        self.assertNotIn("\n>", text)
        source = wq.RULES_SOURCE.read_text(encoding="utf-8")
        for line in text.splitlines():
            if line:
                self.assertIn("> " + line, source)

    def test_cost_uses_the_listed_prices(self):
        self.assertAlmostEqual(wq.cost(1_000_000, 0), wq.PRICE_PER_MTOK["input"])
        self.assertAlmostEqual(wq.cost(0, 1_000_000), wq.PRICE_PER_MTOK["output"])


class RewordTests(unittest.TestCase):
    def test_the_instruction_is_the_quoted_block_of_step_3a_word_for_word(self):
        text = wq.reword_instruction()
        self.assertTrue(text.startswith('Each dataset below comes with a "different words" question'))
        self.assertIn("at most 0.33", text)
        self.assertNotIn("For each dataset, write two search questions.", text)
        source = wq.REWORD_SOURCE.read_text(encoding="utf-8")
        self.assertIn("> " + text, source)

    def test_the_threshold_is_the_mean_limit(self):
        from hf_search import settings
        self.assertEqual(wq.REWORD_ABOVE, settings.TESTSET_DIFFERENT_MEAN_MAX)

    def test_parse_reword_needs_every_dataset_once(self):
        reply = '{"dataset": "edi.1", "different_words": "x"}\n{"dataset": "edi.2", "different_words": "y"}'
        self.assertEqual(wq.parse_reword(reply, ["edi.2", "edi.1"]), {"edi.1": "x", "edi.2": "y"})
        with self.assertRaises(ValueError):
            wq.parse_reword(reply, ["edi.1"])
        with self.assertRaises(ValueError):
            wq.parse_reword('{"dataset": "edi.1", "different_words": ""}', ["edi.1"])

    def test_shared_words_are_the_overlapping_words_as_written(self):
        rec = mock.Mock(title="Stream nitrate", abstract="Nitrate in streams.", keywords=["water"])
        self.assertEqual(testset.shared_words("the streams and their nitrate, fish", rec), ["streams", "nitrate"])
        self.assertAlmostEqual(testset.overlap("the streams and their nitrate, fish", rec), 2 / 3)


class ParseTests(unittest.TestCase):
    ROWS = [{"dataset": "edi.1", "own_words": "a", "different_words": "b"},
            {"dataset": "edi.2", "own_words": "c", "different_words": "d"}]

    def reply(self, rows):
        return "\n".join(json.dumps(r) for r in rows)

    def test_accepts_one_line_per_dataset_in_any_order_and_returns_the_batch_order(self):
        got = wq.parse("```json\n" + self.reply(self.ROWS[::-1]) + "\n```", ["edi.1", "edi.2"])
        self.assertEqual([q["dataset"] for q in got], ["edi.1", "edi.2"])
        self.assertEqual(got[0]["written_by"], testset.WRITTEN_BY)

    def test_rejects_a_missing_an_extra_a_repeated_or_an_empty_answer(self):
        with self.assertRaises(ValueError):
            wq.parse(self.reply(self.ROWS[:1]), ["edi.1", "edi.2"])
        with self.assertRaises(ValueError):
            wq.parse(self.reply(self.ROWS), ["edi.1"])
        with self.assertRaises(ValueError):
            wq.parse(self.reply(self.ROWS + self.ROWS[:1]), ["edi.1", "edi.2"])
        with self.assertRaises(ValueError):
            wq.parse(self.reply([{**self.ROWS[0], "different_words": " "}, self.ROWS[1]]),
                     ["edi.1", "edi.2"])


class OwnWordsCheckTests(unittest.TestCase):
    def test_a_question_labelled_with_the_wrong_dataset_is_rejected(self):
        a = mock.Mock(title="Stream nitrate Kings Creek", abstract="", keywords=[])
        b = mock.Mock(title="Alpine lake zooplankton", abstract="", keywords=[])
        rows = [{"dataset": "edi.1", "own_words": "Kings Creek stream nitrate", "different_words": "x"},
                {"dataset": "edi.2", "own_words": "alpine lake zooplankton", "different_words": "y"}]
        reply = "\n".join(json.dumps(r) for r in rows)
        self.assertEqual(len(wq.parse(reply, ["edi.1", "edi.2"], {"edi.1": a, "edi.2": b})), 2)
        with self.assertRaises(ValueError):
            wq.parse(reply, ["edi.1", "edi.2"], {"edi.1": b, "edi.2": a})   # swapped labels

    def test_the_threshold_is_the_setting_and_a_rejection_is_sent_again_once(self):
        from hf_search import settings
        self.assertEqual(wq.OWN_MIN, settings.EXPANSION_OWN_MIN)
        self.assertEqual(wq.ATTEMPTS, 2)


class BatchTests(unittest.TestCase):
    def test_batches_follow_the_draw_and_merge_keeps_its_order(self):
        with TemporaryDirectory() as d:
            tmp = Path(d)
            ids = [f"edi.{i}.1" for i in range(1, 8)]
            files = {"train": tmp / "train.jsonl", "validation": tmp / "v.jsonl", "test": tmp / "t.jsonl"}
            with mock.patch.object(testset, "DRAW", _draw(tmp, {"train": ids, "validation": [], "test": []})), \
                    mock.patch.object(testset, "BATCH", 3), mock.patch.dict(testset.EXPANSION, files):
                self.assertEqual(testset.batches("train"), 3)
                self.assertEqual(testset.in_batch("train", 3), ["edi.7"])
                self.assertEqual(testset.in_batch("train", 1), ["edi.1", "edi.2", "edi.3"])
                with self.assertRaises(SystemExit):
                    testset.in_batch("train", 4)
                q = lambda s: {"dataset": s, "own_words": "a", "different_words": "b"}
                wq.merge("train", [q("edi.5"), q("edi.4")])
                self.assertEqual(wq.merge("train", [q("edi.1")]), 3)
                self.assertEqual(testset.datasets("train")[:1], ["edi.1"])
                self.assertEqual([r["dataset"] for r in testset.load_questions("train")],
                                 ["edi.1", "edi.4", "edi.5"])

    def test_without_the_draw_the_question_file_holds_the_list(self):
        with TemporaryDirectory() as d:
            tmp = Path(d)
            f = tmp / "train.jsonl"
            f.write_text(json.dumps({"dataset": "edi.9"}) + "\n", encoding="utf-8")
            with mock.patch.object(testset, "DRAW", tmp / "none.json"), \
                    mock.patch.dict(testset.EXPANSION, {"train": f, "test": tmp / "absent.jsonl"}):
                self.assertEqual(testset.datasets("train"), ["edi.9"])
                with self.assertRaises(SystemExit):
                    testset.datasets("test")

    def test_the_batch_size_is_the_setting(self):
        from hf_search import settings
        self.assertEqual(testset.BATCH, settings.EXPANSION_BATCH)
        self.assertEqual(settings.EXPANSION_BATCH, 50)


if __name__ == "__main__":
    unittest.main()
