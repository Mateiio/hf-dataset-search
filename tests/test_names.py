"""Protected names never reach the parsed records. Uses a made-up name."""

import unittest
from unittest import mock

from hf_search import eml, names

FAKE = {names.fingerprint("Jane Q Testperson"): "sme_9",
        names.fingerprint("Testperson"): "sme_9"}

EML = """<?xml version="1.0"?>
<eml:eml xmlns:eml="https://eml.ecoinformatics.org/eml-2.2.0">
  <dataset>
    <title>Tree growth</title>
    <creator><individualName><givenName>Jane Q</givenName><surName>Testperson</surName></individualName></creator>
    <creator><individualName><givenName>Ann</givenName><surName>Other</surName></individualName></creator>
    <abstract><para>Method from Testperson et al. 2004; see also Testperson's notes.</para></abstract>
  </dataset>
</eml:eml>
"""


class NamesTests(unittest.TestCase):
    def test_parser_replaces_protected_names_in_every_field(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(names.PROTECTED, FAKE):
            p = Path(d) / "x.xml"
            p.write_text(EML, encoding="utf-8")
            rec = eml.parse(p)
        self.assertEqual(rec.people, ["sme_9", "Ann Other"])
        self.assertIn("sme_9 et al. 2004", rec.abstract)
        self.assertIn("sme_9's notes", rec.abstract)
        self.assertNotIn("Testperson", str(rec.dict()))

    def test_nested_values_and_other_text_are_left_alone(self):
        with mock.patch.dict(names.PROTECTED, FAKE):
            out = names.pseudonymize_any({"a": ["Jane Q Testperson", 3], "b": "Testing person"})
        self.assertEqual(out, {"a": ["sme_9", 3], "b": "Testing person"})

    def test_same_list_as_the_agent_copy(self):
        import subprocess
        agent = subprocess.run(["git", "show", "agent-metrics:answer/names.py"],
                               capture_output=True, text=True)
        if agent.returncode:
            self.skipTest("agent-metrics branch not available")
        ns = {}
        exec(compile(agent.stdout, "answer/names.py", "exec"), ns)
        self.assertEqual(ns["PROTECTED"], names.PROTECTED)


if __name__ == "__main__":
    unittest.main()
