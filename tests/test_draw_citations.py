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
        closed = {"route": None, "outcome": "closed"}
        self.assertEqual(dc.state(closed, "10.1/cut", set(), "", check=lambda d: False), "DOI not found")
        self.assertEqual(dc.state(closed, "10.1/ok", set(), "", check=lambda d: True), "to save")
        self.assertEqual(dc.state(closed, "10.1/t", set(), "A title", check=lambda d: False), "to save")


class LookupTests(unittest.TestCase):
    def test_a_doi_datacite_does_not_know_is_cached_as_no_package(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(dc.candidates, "DATASETS", Path(d)), \
                    mock.patch.object(dc.candidates.citations, "dataset",
                                      side_effect=RuntimeError("datacite HTTP 404: x")):
                self.assertIsNone(dc.lookup("10.6073/bad2015")["package_id"])
                self.assertEqual(len(list(Path(d).iterdir())), 1)
                self.assertIsNone(dc.lookup("10.6073/bad2015")["package_id"])   # from the cache
            with mock.patch.object(dc.candidates, "DATASETS", Path(d)), \
                    mock.patch.object(dc.candidates.citations, "dataset",
                                      side_effect=RuntimeError("datacite HTTP 500: x")):
                with self.assertRaises(RuntimeError):
                    dc.lookup("10.6073/other")


class ManualFileTests(unittest.TestCase):
    def test_a_saved_paper_is_found_by_its_slug_or_by_the_doi_suffix(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from edisearch.evalset import fulltext
        with tempfile.TemporaryDirectory() as d, mock.patch.object(fulltext, "MANUAL", Path(d)):
            self.assertIsNone(fulltext.manual_file("10.1002/essoar.10511088.1"))
            (Path(d) / "essoar.10511088.1.pdf").write_bytes(b"%PDF-1.4")
            self.assertEqual(fulltext.manual_file("10.1002/essoar.10511088.1").name, "essoar.10511088.1.pdf")
            (Path(d) / "10.1002_eap.2676.pdf").write_bytes(b"%PDF-1.4")
            self.assertEqual(fulltext.manual_file("10.1002/eap.2676").name, "10.1002_eap.2676.pdf")
            self.assertIsNone(fulltext.manual_file("10.1002/other"))


class MatchSavedTests(unittest.TestCase):
    def test_a_paper_saved_under_any_name_is_matched_by_its_doi_or_title(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from edisearch.evalset import fulltext
        pages = {"10380569.pdf": "Long-term studies ... doi 10.1640/0002-8444-112.4.251 ...",
                 "tundra.pdf": "OPEN ACCESS Species community shifts in fertilized tundra affect decomposition",
                 "mystery.pdf": "nothing listed here",
                 "two.pdf": "cites 10.1/a and 10.1/b",
                 "am.pdf": "1 1 Effects of mangrove encroachment on tidal wetland plant in the 2 Western Gulf"}
        papers = {"10.1640/0002-8444-112.4.251": "Long-term Studies of Annual Variation",
                  "10.1139/as-2025-0083": "Species community shifts in fertilized tundra affect decomposition",
                  "10.1/a": "", "10.1/b": "",
                  "10.1016/j.ecss.2020.106767": "Effects of mangrove encroachment on tidal wetland plant in the Western Gulf"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(fulltext, "MANUAL", Path(d)):
            for name in pages:
                (Path(d) / name).write_bytes(b"%PDF-1.4")
            renames = dc.match_saved(papers, read=lambda f: pages[f.name])
            self.assertEqual(sorted(renames), [("10380569.pdf", "10.1640_0002-8444-112.4.251.pdf"),
                                               ("am.pdf", "10.1016_j.ecss.2020.106767.pdf"),
                                               ("tundra.pdf", "10.1139_as-2025-0083.pdf")])
            self.assertTrue((Path(d) / "mystery.pdf").exists())
            (Path(d) / "copy.pdf").write_bytes(b"%PDF-1.4")           # a second copy of a matched paper
            self.assertEqual(dc.match_saved(papers, read=lambda f: {**pages, "copy.pdf": "OPEN ACCESS Species "
                             "community shifts in fertilized tundra affect decomposition"}[f.name]),
                             [("copy.pdf", "")])
            self.assertFalse((Path(d) / "copy.pdf").exists())
            self.assertTrue((Path(d) / "two.pdf").exists())     # two listed DOIs: left alone


if __name__ == "__main__":
    unittest.main()
