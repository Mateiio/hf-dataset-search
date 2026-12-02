"""Offline tests for the answer agent. No API key, network or Ollama needed.

    python -m unittest discover -s tests -v

The model is replaced by a scripted fake that calls the real tools in the order
Claude would, on a small synthetic table, so the whole pipeline runs: search,
describe, load, scripts, final answer, answer.md, run.json and --rerun.
"""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from anthropic.types.beta import BetaMessage

from answer import agent, fetch, report, sandbox, tools
from answer.__main__ import rerun

ANNUAL = "hf001-02-annual-m.csv"


def synthetic_annual() -> str:
    """hf001's annual table shape, with soil temperature rising exactly 0.05 a year."""
    rows = ["date,airt,f.airt,s10t,f.s10t"]
    for y in range(2002, 2026):
        rows.append(f"{y},{8 + 0.03 * (y - 2002):.2f},,{10 + 0.05 * (y - 2002):.2f},")
    return "\r\n".join(rows) + "\r\n"


class CacheCase(unittest.TestCase):
    """Points the data cache and the runs folder at a temporary directory."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cache = self.tmp / "cache"
        self.runs = self.tmp / "runs"
        for target in ("answer.fetch.CACHE", "answer.sandbox.CACHE"):
            p = mock.patch(target, self.cache)
            p.start()
            self.addCleanup(p.stop)
        (self.cache / "hf001").mkdir(parents=True)
        (self.cache / "hf001" / ANNUAL).write_text(synthetic_annual(), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class FetchTests(CacheCase):
    def test_table_url_matches_the_archive(self):
        # Addresses as Harvard Forest's own EML lists them (checked 2026-12-02).
        self.assertEqual(fetch.table_url("hf001", ANNUAL),
                         "https://harvardforest1.fas.harvard.edu/data/p00/hf001/" + ANNUAL)
        for ds, p in [("hf018", "p01"), ("hf206", "p20"), ("hf341", "p34"), ("hf452", "p45")]:
            self.assertIn(f"/data/{p}/{ds}/", fetch.table_url(ds, "x.csv"))

    def test_ids_are_normalized_and_checked(self):
        self.assertEqual(fetch.normalize_id(" HF1 "), "hf001")
        for bad in ["../etc/passwd", "hf", "hf1234", "nf001"]:
            with self.assertRaises(fetch.FetchError):
                fetch.normalize_id(bad)

    def test_only_listed_tables_can_be_fetched(self):
        with self.assertRaises(fetch.FetchError):
            fetch.find_table("hf001", "../../secrets.txt")
        rec, table = fetch.find_table("hf001", ANNUAL)
        self.assertEqual((rec.id, table.filename), ("hf001", ANNUAL))

    def test_cached_table_needs_no_network(self):
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("network")):
            self.assertEqual(fetch.fetch("hf001", ANNUAL), self.cache / "hf001" / ANNUAL)

    def _fake_response(self, body: bytes):
        r = mock.MagicMock()
        r.__enter__.return_value = io.BytesIO(body)
        r.__exit__.return_value = False
        return r

    def test_download_writes_the_cache(self):
        body = b"date,airt\r\n2002,8.4\r\n"
        with mock.patch("urllib.request.urlopen", return_value=self._fake_response(body)), \
                mock.patch.object(fetch, "THROTTLE_S", 0):
            path = fetch.fetch("hf001", "hf001-03-annual-e.csv")
        self.assertEqual(path.read_bytes(), body)
        self.assertFalse(list(path.parent.glob("*.part")))

    def test_web_page_and_oversize_are_refused(self):
        with mock.patch("urllib.request.urlopen",
                        return_value=self._fake_response(b"<!DOCTYPE html><html>")), \
                mock.patch.object(fetch, "THROTTLE_S", 0):
            with self.assertRaises(fetch.FetchError):
                fetch.fetch("hf001", "hf001-04-monthly-m.csv")
        with mock.patch("urllib.request.urlopen",
                        return_value=self._fake_response(b"x" * 3_000_000)), \
                mock.patch.object(fetch, "THROTTLE_S", 0):
            with self.assertRaises(fetch.FetchError):
                fetch.fetch("hf001", "hf001-05-monthly-e.csv", max_mb=1)
        self.assertFalse(list((self.cache / "hf001").glob("*.part")))

    def test_http_errors_try_both_hosts_then_fail(self):
        err = urllib.error.HTTPError("u", 404, "not found", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=err) as m, \
                mock.patch.object(fetch, "THROTTLE_S", 0):
            with self.assertRaises(fetch.FetchError):
                fetch.fetch("hf001", "hf001-06-daily-m.csv")
        self.assertEqual(m.call_count, 2)


class SandboxTests(CacheCase):
    def test_check_refuses_dangerous_code(self):
        for code in ["import subprocess", "from shutil import rmtree", "import os\nos.remove('x')",
                     "eval('1')", "from pathlib import Path\nPath('x').unlink()",
                     "import urllib.request", "import os\nos.system('dir')"]:
            self.assertTrue(sandbox.check(code), code)

    def test_check_allows_ordinary_analysis(self):
        code = ("import pandas as pd, numpy as np\nfrom scipy import stats\n"
                "df = pd.DataFrame({'a': [1, 2]})\ndf = df.rename(columns={'a': 'b'})\n"
                "df.eval('c = b * 2', inplace=True)\nprint('x'.replace('x', 'y'))\n"
                "items = [1, 2]; items.remove(1)\n")
        self.assertEqual(sandbox.check(code), [])

    def test_script_reads_data_writes_out_and_is_kept(self):
        run_dir = self.tmp / "run"
        run_dir.mkdir()
        code = ("import pandas as pd\nimport matplotlib.pyplot as plt\n"
                f"df = pd.read_csv(DATA / 'hf001' / '{ANNUAL}')\n"
                "print('rows', len(df))\n"
                "df.plot(x='date', y='s10t'); plt.savefig(OUT / 'fig1.png')\n")
        res = sandbox.run(code, run_dir, 1, "test-model", "a question")
        self.assertTrue(res.ok, res.stderr)
        self.assertIn("rows 24", res.stdout)
        self.assertEqual(res.new_files, ["fig1.png"])
        self.assertTrue((run_dir / "step-01.out.txt").exists())
        # The saved script runs on its own, from anywhere.
        again = sandbox.execute(run_dir / "step-01.py", save=False)
        self.assertEqual(again.stdout, res.stdout)

    def test_time_limit(self):
        run_dir = self.tmp / "run2"
        run_dir.mkdir()
        res = sandbox.run("import time\ntime.sleep(10)", run_dir, 1, "m", "q", timeout=1)
        self.assertIsNone(res.returncode)
        self.assertIn("time limit", res.stderr)


class ReportTests(unittest.TestCase):
    def test_numbers_are_traced_to_output(self):
        out = ["slope_per_decade 0.3127\np 0.0213\nfirst 2002 last 2025\nshare 0.12\nlow -0.41"]
        found, missing = report.trace_numbers(
            "It rose 0.31 °C per decade (p = 0.02, p < 0.05) from 2002 to 2025, about "
            "12% of the range, and fell by 0.4 in 2010.", out)
        self.assertEqual(missing, ["2010"])
        self.assertEqual(found, ["0.31", "0.02", "2002", "2025", "12", "0.4"])

    def test_dataset_ids_and_units_are_not_numbers(self):
        found, missing = report.trace_numbers("hf001 at 10cm", [""])
        self.assertEqual((found, missing), ([], []))


class DescribeTests(unittest.TestCase):
    def test_wide_dataset_lists_tables_first(self):
        rec = fetch.records()["hf280"]                        # 1,182 columns
        brief = tools.describe(rec)
        self.assertIn("Call describe_dataset again with table=", brief)
        one = tools.describe(rec, rec.tables[0].filename)
        self.assertIn(rec.tables[0].attributes[0].name, one)

    def test_summary_flags_missing_value_codes(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            p = tmp / ANNUAL
            p.write_text("date,s10t\n2002,10.1\n2003,-9999\n", encoding="utf-8")
            rec, table = fetch.find_table("hf001", ANNUAL)
            text = tools.summarize(p, rec, table)
            self.assertIn("Possible missing-value codes", text)
            self.assertIn("2 rows", text)
        finally:
            shutil.rmtree(tmp)


# ---------------------------------------------------------------- whole run

ANALYSIS = """\
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt
df = pd.read_csv(DATA / "hf001" / "hf001-02-annual-m.csv")
fit = stats.linregress(df["date"], df["s10t"])
print("years", df["date"].min(), "to", df["date"].max(), "n", len(df))
print("slope_per_decade", round(fit.slope * 10, 3), "p", f"{fit.pvalue:.2g}")
ax = df.plot(x="date", y="s10t", marker="o", legend=False)
ax.set_xlabel("Year"); ax.set_ylabel("Soil temperature at 10 cm (deg C)")
plt.savefig(OUT / "fig1.png", dpi=80)
"""


def tool_use(i, name, **inp):
    return {"type": "tool_use", "id": f"toolu_{i:02d}", "name": name, "input": inp}


TURNS = [
    [{"type": "thinking", "thinking": "Find soil temperature data.", "signature": "s"},
     tool_use(1, "search_datasets", query="soil temperature Fisher station")],
    [tool_use(2, "describe_dataset", dataset_id="hf001")],
    [tool_use(3, "load_table", dataset_id="hf001", filename=ANNUAL)],
    [tool_use(4, "run_python", code="import subprocess")],            # refused
    [tool_use(5, "run_python", code=ANALYSIS)],
    [tool_use(6, "final_answer", answer="Too early.", can_answer="yes",
              datasets=["hf001"], figures=["missing.png"])],            # rejected
    [{"type": "text", "text": "Done."},
     tool_use(7, "final_answer",
              answer=("Annual mean soil temperature at the Fisher station rose 0.5 °C "
                      "per decade from 2002 to 2025 (linear trend on 24 annual means)."),
              can_answer="yes", datasets=["HF001"], figures=["fig1.png"],
              caveats=["One station only."])],
]


class FakeRunner:
    """Yields scripted model turns and runs their tool calls, like the SDK runner."""

    def __init__(self, turns, tools):
        self.turns, self.tools = turns, {t.name: t for t in tools}
        self.results = []

    def __iter__(self):
        for content in self.turns:
            has_tool = any(b["type"] == "tool_use" for b in content)
            yield BetaMessage.model_validate({
                "id": "msg", "type": "message", "role": "assistant",
                "model": "claude-opus-5-5", "content": content,
                "stop_reason": "tool_use" if has_tool else "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1000, "output_tokens": 100,
                          "cache_creation_input_tokens": 200,
                          "cache_read_input_tokens": 3000}})
            for b in content:
                if b["type"] == "tool_use":
                    try:
                        self.results.append((b["name"], self.tools[b["name"]].call(b["input"])))
                    except Exception as e:                  # noqa: BLE001
                        self.results.append((b["name"], e))


class FakeClient:
    def __init__(self, turns):
        self.turns, self.kwargs, self.runner = turns, None, None
        self.beta = mock.MagicMock()
        self.beta.messages.tool_runner.side_effect = self._runner

    def _runner(self, **kw):
        self.kwargs = kw
        self.runner = FakeRunner(self.turns, kw["tools"])
        return self.runner


class WholeRunTests(CacheCase):
    def test_scripted_run_end_to_end(self):
        client = FakeClient(TURNS)
        run = agent.ask("How has soil temperature changed at Harvard Forest?",
                        client=client, runs_dir=self.runs, quiet=True)

        kw = client.kwargs
        self.assertEqual(kw["model"], "claude-opus-5-5")
        self.assertEqual(kw["fallbacks"], "default")
        self.assertEqual(kw["thinking"]["type"], "adaptive")
        self.assertEqual([t.name for t in kw["tools"]], ["search_datasets", "describe_dataset",
                                                          "load_table", "run_python",
                                                          "final_answer"])
        results = dict((n, r) for n, r in client.runner.results if n != "run_python")
        self.assertIn("hf001", results["describe_dataset"])
        refused = [r for n, r in client.runner.results if n == "run_python"][0]
        self.assertIn("not run", str(refused))
        rejected = [r for n, r in client.runner.results if n == "final_answer"][0]
        self.assertIn("missing.png", str(rejected))

        self.assertEqual(run.stop, "answered")
        self.assertEqual(run.final["datasets"], ["hf001"])
        self.assertEqual(len(run.scripts), 1)
        self.assertEqual(run.usage["requests"], 7)
        s = json.loads((run.dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(s["numbers_not_found"], [])
        self.assertEqual(s["numbers_found"], ["0.5", "2002", "2025", "24"])
        self.assertAlmostEqual(s["est_cost_usd"], 0.0532, places=4)
        md = (run.dir / "answer.md").read_text(encoding="utf-8")
        for expected in ["![Figure 1](fig1.png)", "[step-01.py](step-01.py)",
                         "found in the scripts' printed output: 4 of 4", "One station only."]:
            self.assertIn(expected, md)
        kinds = [json.loads(line)["kind"]
                 for line in (run.dir / "transcript.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual((kinds[0], kinds[-1]), ("start", "end"))

        # Re-running the saved scripts reproduces their output without the model.
        with mock.patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(rerun(run.dir), 0)

    def test_final_answer_alongside_a_script(self):
        # The model runs its last script and answers in the same turn; the
        # runner runs both, and the answer is kept.
        turns = TURNS[:3] + [
            [tool_use(5, "run_python", code=ANALYSIS),
             tool_use(6, "final_answer", answer="It rose 0.5 per decade.",
                      can_answer="yes", datasets=["hf001"], figures=["fig1.png"])],
            [{"type": "text", "text": "Done."}],
        ]
        run = agent.ask("q", client=FakeClient(turns), runs_dir=self.runs, quiet=True)
        self.assertEqual(run.stop, "answered")
        self.assertEqual(run.final["answer"], "It rose 0.5 per decade.")
        self.assertEqual(run.final["figures"], ["fig1.png"])

    def test_run_without_final_answer_keeps_the_text(self):
        turns = [[{"type": "text", "text": "I could not find soil data."}]]
        run = agent.ask("q", client=FakeClient(turns), runs_dir=self.runs, quiet=True)
        self.assertEqual(run.stop, "the model stopped without calling final_answer")
        self.assertEqual(run.final["answer"], "I could not find soil data.")
        self.assertTrue((run.dir / "answer.md").exists())


if __name__ == "__main__":
    unittest.main()
