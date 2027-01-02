"""Where the unreadable datasets sit in EDI's ranking (edisearch.measure.unreadable)."""

import unittest

from edisearch.measure import unreadable


class AgainstTargetTests(unittest.TestCase):
    def test_above_the_target_only_when_ranked_before_a_ranked_target(self):
        r = unreadable.against_targets(["a", "x", "b", "t"], 4, {"x"})
        self.assertEqual((r["ranks"], r["in_top5"], r["above_target"]), ([2], True, True))
        self.assertFalse(unreadable.against_targets(["t", "a", "x"], 1, {"x"})["above_target"])
        self.assertFalse(unreadable.against_targets(["a", "x"], None, {"x"})["above_target"])

    def test_the_refused_ids_come_from_the_manifest(self):
        self.assertEqual(len(unreadable.refused()), 7)


if __name__ == "__main__":
    unittest.main()
