"""The citation set's order and rules (edisearch.evalset.draw_citations), without the network."""

import unittest

from edisearch.evalset import draw_citations as dc


def links(n_datasets=6, per=4):
    return [{"dataset_doi": f"10.6073/d{d}", "citing_doi": f"10.1/p{d}-{p}"}
            for d in range(n_datasets) for p in range(per)]


class TakeTests(unittest.TestCase):
    def take(self, n=100, per_series=2, **kw):
        args = dict(series_of=lambda doi: None if doi.endswith("d5") else "s" + doi[-1],
                    snapshot={"s0", "s1", "s2", "s3"}, excluded_pairs={"10.6073/d0|10.1/p0-0"},
                    excluded_series={"s3"})
        args.update(kw)
        return dc.take(links(), n, per_series=per_series, **args)

    def test_the_rules_skip_what_they_say_and_cap_each_series(self):
        taken, skipped = self.take()
        series = [t["series"] for t in taken]
        self.assertEqual(sorted(set(series)), ["s0", "s1", "s2"])
        self.assertTrue(all(series.count(s) == 2 for s in set(series)))
        self.assertNotIn("10.1/p0-0", [t["citing_doi"] for t in taken])
        self.assertEqual(skipped["judged in September 2026"], 1)
        self.assertEqual(skipped["no EDI package for the DOI"], 4)
        self.assertEqual(skipped["dataset not in the snapshot"], 4)
        self.assertEqual(skipped["curated held-out dataset"], 4)

    def test_the_order_is_fixed_and_prefix_stable(self):
        a, _ = self.take(n=6)
        b, _ = self.take(n=3)
        self.assertEqual(a[:3], b)
        self.assertEqual(dc.order(links()), dc.order(list(reversed(links()))))

    def test_parts_and_states(self):
        self.assertEqual(dc.part(0), "dev")
        self.assertEqual(dc.part(dc.DEV), "block 1")
        self.assertEqual(dc.part(dc.DEV + dc.BLOCK), "block 2")
        self.assertEqual(dc.state({"route": "pdf"}, "x", set()), "read")
        self.assertEqual(dc.state({"route": None, "outcome": "walled"}, "10.1/X", {"10.1/x"}), "unavailable")
        self.assertEqual(dc.state({"route": None, "outcome": "closed"}, "10.1/x", set()), "to save")
        self.assertEqual(dc.state({"route": None, "outcome": "non-doi"}, "x", set()), "not a paper")


if __name__ == "__main__":
    unittest.main()
