"""Offline tests for the answer agent. No API key, network or Ollama needed.

    python -m unittest discover -s tests -v

The model is replaced by a scripted fake that calls the real tools in the order
Claude would, on a small synthetic table, so the whole pipeline runs: search,
describe, load, scripts, final answer, answer.md, run.json and --rerun. A
second fake stands in for Ollama, so the free-model loop runs the same way.
"""

from __future__ import annotations

import csv
import io
import json
import shutil
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from anthropic.types.beta import BetaMessage

from hf_analyst import __main__ as cli
from hf_analyst import agent, compare, fetch, local, report, sandbox, tools
from hf_analyst.__main__ import rerun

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
        for target in ("hf_analyst.fetch.CACHE", "hf_analyst.sandbox.CACHE", "hf_analyst.datachecks.CACHE"):
            p = mock.patch(target, self.cache)
            p.start()
            self.addCleanup(p.stop)
        from hf_analyst import datachecks
        datachecks.profile.cache_clear()
        self.addCleanup(datachecks.profile.cache_clear)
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

    def test_windows_1252_tables_are_saved_as_utf8(self):
        # hf453's tree census has a 0x96 dash, which a plain pd.read_csv refuses.
        body = "stem,note\r\n1,dead \u2013 beetles\r\n".encode("cp1252")
        with mock.patch("urllib.request.urlopen", return_value=self._fake_response(body)), \
                mock.patch.object(fetch, "THROTTLE_S", 0):
            path = fetch.fetch("hf001", "hf001-03-annual-e.csv")
        self.assertEqual(path.read_bytes().decode("utf-8"), body.decode("cp1252"))
        # A table cached before this check is fixed the next time it is used.
        old = self.cache / "hf001" / "hf001-04-monthly-m.csv"
        old.write_bytes(body)
        self.assertEqual(fetch.fetch("hf001", "hf001-04-monthly-m.csv"), old)
        self.assertEqual(old.read_bytes().decode("utf-8"), body.decode("cp1252"))
        self.assertFalse(fetch.to_utf8(old))                 # already UTF-8: left alone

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

    def test_tables_named_in_scripts_are_found(self):
        # A script can read a table an earlier run cached; --rerun must fetch it too.
        script = (f"pd.read_csv(DATA / 'hf001' / '{ANNUAL}')\n"
                  "open('hf001-06-daily-m.csv.')  # trailing dot is punctuation\n"
                  "x = 'hf001-99-not-a-table.csv'\n")
        self.assertEqual(fetch.tables_named_in([script]),
                         [("hf001", ANNUAL), ("hf001", "hf001-06-daily-m.csv")])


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

    def test_figure_saved_in_a_subfolder_is_found(self):
        # gpt-oss:20b on the laptop wrote plt.savefig("OUT/x.png"), a string,
        # which made a folder named OUT inside the run folder.
        run_dir = self.tmp / "run"
        run_dir.mkdir()
        code = ("from pathlib import Path\nimport matplotlib.pyplot as plt\n"
                "Path('OUT').mkdir(exist_ok=True)\nplt.plot([1, 2])\n"
                "plt.savefig('OUT/trend.png')\n")
        res = sandbox.run(code, run_dir, 1, "m", "q")
        self.assertTrue(res.ok, res.stderr)
        self.assertEqual(res.new_files, ["OUT/trend.png"])

        run = mock.MagicMock(dir=run_dir)
        self.assertEqual(tools.check_final(run, "An answer.", ["hf001"], ["trend.png"]), [])
        self.assertEqual(agent.final_record(run, {"answer": "a", "figures": ["trend.png"]})
                         ["figures"], ["OUT/trend.png"])
        missing = tools.check_final(run, "An answer.", ["hf001"], ["fig9.png"])
        self.assertIn("PNG files there: OUT/trend.png", missing[0])
        (self.tmp / "outside.png").write_bytes(b"x")
        self.assertTrue(tools.check_final(run, "An answer.", ["hf001"], ["../outside.png"]))

    def test_workspace_id_is_sent_as_a_header(self):
        # A key not scoped to a workspace is refused without this header (Dec 10).
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-test",
                                            "ANTHROPIC_WORKSPACE_ID": "wrkspc_test"}):
            self.assertEqual(agent.new_client().default_headers["anthropic-workspace-id"],
                             "wrkspc_test")
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-test",
                                            "ANTHROPIC_WORKSPACE_ID": ""}):
            self.assertNotIn("anthropic-workspace-id", agent.new_client().default_headers)

    def test_a_trend_needs_a_time_in_its_unit(self):
        # A Claude run gave canopy nitrogen's trend as "%", with no time (run 20261205).
        def check(unit, direction="up"):
            return tools.check_main({"main_value": 0.1, "main_unit": unit, "direction": direction})
        for unit in ["°C per decade", "% nitrogen per year", "mm yr-1", "g/m2/yr",
                     "kg ha⁻¹ yr⁻¹", "% per 10 years"]:
            self.assertEqual(check(unit), [], unit)
        for unit in ["%", "°C", "annual mean °C", ""]:
            self.assertIn("has no time in it", check(unit, "no clear change")[0], unit)
        self.assertEqual(check("openings of 0.1 ha or more", "found"), [])
        self.assertEqual(tools.check_main({"main_unit": "%", "direction": "up"}), [])

    def test_script_cannot_look_outside_its_run_and_data(self):
        # gpt-oss:20b listed the runs folder with os.listdir('..') (run 235510, step 12).
        run_dir = self.tmp / "runs" / "this-run"
        run_dir.mkdir(parents=True)
        other = self.tmp / "runs" / "other-run"
        other.mkdir()
        (other / "answer.md").write_text("another run", encoding="utf-8")
        tries = {
            "list the runs folder": "import os\nprint(os.listdir('..'))",
            "list with pathlib": "print(list(OUT.parent.iterdir()))",
            "read another run": "print(open('../other-run/answer.md').read())",
            "read after chdir": "import os\nos.chdir('..')\nprint(open('other-run/answer.md').read())",
            "write outside": "open('../leak.txt', 'w').write('x')",
            "rename into another run": "open('x.txt', 'w').write('x')\nimport os\nos.rename('x.txt', '../other-run/x.txt')",
        }
        for i, (what, code) in enumerate(tries.items(), 1):
            res = sandbox.run(code, run_dir, i, "m", "q")
            self.assertFalse(res.ok, what)
            self.assertIn("PermissionError", res.stderr, what)
            self.assertNotIn("other-run", res.stdout, what)
        self.assertFalse((self.tmp / "runs" / "leak.txt").exists())
        self.assertEqual(sorted(p.name for p in other.iterdir()), ["answer.md"])

    def test_script_can_use_its_run_data_and_temp(self):
        run_dir = self.tmp / "run"
        run_dir.mkdir()
        code = ("import os, tempfile, glob\n"
                "print(sorted(os.listdir(DATA / 'hf001')))\n"
                "os.makedirs('work', exist_ok=True)\n"
                "open('work/a.csv', 'w').write('1')\n"
                "print(glob.glob('work/*.csv'))\n"
                "with tempfile.NamedTemporaryFile('w', delete=False) as f: f.write('x')\n"
                "print(open(f.name).read())\n")
        res = sandbox.run(code, run_dir, 1, "m", "q")
        self.assertTrue(res.ok, res.stderr)
        self.assertIn(ANNUAL, res.stdout)
        self.assertIn("a.csv", res.stdout)

    def test_rerun_copy_reaches_the_same_data(self):
        # Scripts from before Dec 5 find DATA by a fixed relative path only.
        from hf_analyst.__main__ import _moved_script
        old = ("OUT = Path(__file__).resolve().parent\n"
               "DATA = (OUT / '../../data/answer-cache').resolve()\n"
               f"{sandbox.MODEL_CODE_MARK}\nx = (OUT / 'keep/this').resolve()\n")
        run_dir, work = self.tmp / "examples" / "q1", self.tmp / "runs" / "_rerun" / "q1"
        moved = _moved_script(old, run_dir, work)
        self.assertIn("DATA = (OUT / '../../../data/answer-cache').resolve()", moved)
        self.assertTrue(moved.endswith("x = (OUT / 'keep/this').resolve()\n"))   # model code as it was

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


# ---------------------------------------------------------------- trend tool

def synthetic_plots() -> str:
    """A table like hf005 and hf008 in one: two plots per treatment, 2000 to
    2009; the controls warm exactly 0.1 a year, the heated plots sit 5 higher
    and flat; plot c2 is missing in 2005; the Date column gives the wrong year
    in 2003 (as hf005's does from 2001 on)."""
    rows = ["Date,Year,Month,treat,plot,temp"]
    for y in range(2000, 2010):
        for treat, plot in [("control", "c1"), ("control", "c2"), ("heated", "h1"), ("heated", "h2")]:
            if (plot, y) == ("c2", 2005):
                continue
            v = 10 + 0.1 * (y - 2000) if treat == "control" else 15
            date_year = 2013 if y == 2003 else y
            rows.append(f"{date_year}-07-01,{y},7,{treat},{plot},{v + (0.2 if plot.endswith('2') else 0):.2f}")
    return "\n".join(rows) + "\n"


class TrendToolTests(CacheCase):
    def setUp(self):
        super().setUp()
        from types import SimpleNamespace
        from hf_search import corpus
        (self.cache / "hf005").mkdir()
        (self.cache / "hf005" / "hf005-04-soil-temp.csv").write_text(synthetic_plots(), encoding="utf-8")
        self.run = agent.Run.create("How has soil temperature changed?", runs_dir=self.runs, quiet=True)
        self.tools = {t.name: t for t in tools.make_tools(self.run, SimpleNamespace(records=corpus.load()))}

    def trend(self, **args):
        return self.tools["trend_over_years"].call(args)[0]["text"]

    def test_the_saved_script_finds_the_slope_and_counts_as_a_trend_method(self):
        text = self.trend(dataset_id="HF001", filename=ANNUAL, value_column="s10t",
                          date_column="date", unit="°C")
        self.assertIn("slope 0.05 °C per year = 0.5 °C per decade", text)
        self.assertIn("Direction: up", text)
        self.assertIn("Incomplete years left out: none", text)
        self.assertIn("trend-hf001-s10t.png", text)
        code = (self.run.dir / "step-01.py").read_text(encoding="utf-8")
        self.assertIn("Written by the trend_over_years tool", code)
        from hf_analyst import metrics
        import re
        for check, pattern in metrics.SCRIPT_CHECKS.items():
            self.assertTrue(re.search(pattern, code, re.I), check)
        self.assertEqual([d for d, _, _ in self.run.loaded], ["hf001"])
        entry = json.loads((self.run.dir / "transcript.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((entry["name"], entry["step"], entry["status"]), ("trend_over_years", 1, "ok"))

    def test_rows_groups_years_and_dropped_years(self):
        text = self.trend(dataset_id="hf005", filename="hf005-04-soil-temp.csv", value_column="temp",
                          year_column="Year", date_column="Date", month_column="Month",
                          keep={"treat": ["control"]}, group_column="plot", unit="°C")
        self.assertIn("Kept rows where treat is one of ['control']: 19 rows", text)
        self.assertIn("Date gives a different year in 10.5% of rows (2 of 19)", text)
        self.assertIn("Incomplete years left out: [2005]", text)
        self.assertIn("slope 0.1 °C per year = 1 °C per decade", text)
        self.assertNotIn("all 12 months", text)          # one month a year: no month rule

    def test_bad_choices_are_refused_before_anything_runs(self):
        from anthropic.lib.tools import ToolError
        for args, message in [
                ({"value_column": "nope", "year_column": "Year"}, "No column 'nope'"),
                ({"value_column": "temp"}, "Give year_column or date_column"),
                ({"value_column": "temp", "year_column": "Year", "months": [6]}, "months needs"),
                ({"value_column": "temp", "year_column": "Year", "keep": {"site": ["a"]}}, "No column 'site'")]:
            with self.assertRaises(ToolError) as e:
                self.trend(dataset_id="hf005", filename="hf005-04-soil-temp.csv", **args)
            self.assertIn(message, str(e.exception))
        self.assertEqual(self.run.scripts, [])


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
              caveats=["One station only."], main_value=0.5, main_unit="°C per decade",
              main_measure="soil temperature, linear trend of annual means",
              main_dataset="HF001", main_years=[2002, 2025], direction="up")],
]


class FakeRunner:
    """Yields scripted model turns and runs their tool calls, like the SDK runner:
    it ends after a turn with no tool call, and a new runner goes on with the
    turns that are left."""

    def __init__(self, turns, tools, results):
        self.turns, self.tools, self.results = turns, {t.name: t for t in tools}, results
        self._response = None

    def generate_tool_call_response(self):
        if self._response is None:
            content = []
            for b in self._last:
                if b["type"] == "tool_use":
                    try:
                        r = self.tools[b["name"]].call(b["input"])
                    except Exception as e:                  # noqa: BLE001
                        r = e
                    self.results.append((b["name"], r))
                    content.append({"type": "tool_result", "tool_use_id": b["id"],
                                    "content": str(r)})
            self._response = {"role": "user", "content": content} if content else None
        return self._response

    def __iter__(self):
        for content in self.turns:
            has_tool = any(b["type"] == "tool_use" for b in content)
            self._last, self._response = content, None
            yield BetaMessage.model_validate({
                "id": "msg", "type": "message", "role": "assistant",
                "model": "claude-opus-5-5", "content": content,
                "stop_reason": "tool_use" if has_tool else "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1000, "output_tokens": 100,
                          "cache_creation_input_tokens": 200,
                          "cache_read_input_tokens": 3000}})
            if not has_tool:
                return
            self.generate_tool_call_response()


class FakeClient:
    def __init__(self, turns):
        self.turns, self.kwargs, self.runner = iter(turns), None, None
        self.calls, self.results = [], []
        self.beta = mock.MagicMock()
        self.beta.messages.tool_runner.side_effect = self._runner

    def _runner(self, **kw):
        self.kwargs = kw
        self.calls.append(kw)
        self.runner = FakeRunner(self.turns, kw["tools"], self.results)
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
                                                          "trend_over_years", "final_answer"])
        results = dict((n, r) for n, r in client.results if n != "run_python")
        self.assertIn("hf001", results["describe_dataset"])
        refused = [r for n, r in client.results if n == "run_python"][0]
        self.assertIn("not run", str(refused))
        rejected = [r for n, r in client.results if n == "final_answer"][0]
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
                         "found in the scripts' printed output: 4 of 4", "One station only.",
                         "**Main result:** 0.5 °C per decade (soil temperature, linear trend of "
                         "annual means; hf001, 2002 to 2025)",
                         f"| {ANNUAL} | 2002 to 2025 |"]:          # years from the table itself
            self.assertIn(expected, md)
        self.assertEqual(s["key_results"]["headline"]["years"], [2002, 2025])
        self.assertEqual(s["key_results"]["direction"], "up")
        kinds = [json.loads(line)["kind"]
                 for line in (run.dir / "transcript.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual((kinds[0], kinds[-1]), ("start", "end"))

        # Re-running the saved scripts reproduces their output without the model,
        # in a fresh copy: the saved run folder is not changed.
        before = {p.name: p.read_bytes() for p in run.dir.iterdir()}
        with mock.patch("sys.stdout", new=io.StringIO()), \
                mock.patch("hf_analyst.config.RUNS", self.runs):
            self.assertEqual(rerun(run.dir), 0)
        self.assertEqual({p.name: p.read_bytes() for p in run.dir.iterdir()}, before)
        self.assertTrue((self.runs / "_rerun" / run.dir.name / "fig1.png").exists())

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
        self.assertEqual(run.reminders, 1)
        self.assertTrue((run.dir / "answer.md").exists())

    def test_claude_is_reminded_to_call_final_answer(self):
        # Claude writes its answer as plain text; it is reminded once, with the
        # whole conversation so far, and then calls final_answer.
        turns = TURNS[:5] + [
            [{"type": "text", "text": "Soil temperature rose 0.5 per decade."}],
            TURNS[6],
        ]
        client = FakeClient(turns)
        run = agent.ask("q", client=client, runs_dir=self.runs, quiet=True)
        self.assertEqual((run.stop, run.reminders, len(client.calls)), ("answered", 1, 2))
        self.assertEqual(run.final["datasets"], ["hf001"])
        sent = client.calls[1]["messages"]
        self.assertEqual(sent[0], {"role": "user", "content": "q"})
        self.assertEqual(sent[-1], {"role": "user", "content": local.REMINDER})
        self.assertEqual(sent[-2]["role"], "assistant")
        self.assertEqual(len(sent), 1 + 2 * 5 + 2)    # question, 5 turns with results, text, reminder
        self.assertEqual(client.calls[1]["max_iterations"], run.max_steps - 6)
        kinds = [json.loads(line)["kind"]
                 for line in (run.dir / "transcript.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertIn("reminder", kinds)


# ---------------------------------------------------------------- free local model

def ollama_reply(content="", calls=(), thinking=None):
    """One /api/chat response, as Ollama returns it."""
    msg = {"role": "assistant", "content": content}
    if thinking:
        msg["thinking"] = thinking
    if calls:
        msg["tool_calls"] = [{"function": {"name": n, "arguments": a}} for n, a in calls]
    return {"model": "gpt-oss:20b", "message": msg, "done": True,
            "prompt_eval_count": 800, "eval_count": 60}


ANSWER = ("Annual mean soil temperature at the Fisher station rose 0.5 °C per decade "
          "from 2002 to 2025 (linear trend on 24 annual means).")

OLLAMA_TURNS = [
    ollama_reply(thinking="Find soil temperature data.",
                 calls=[("search_datasets", {"query": "soil temperature Fisher station"})]),
    ollama_reply(calls=[("describe_dataset", json.dumps({"dataset_id": "hf001"}))]),  # JSON text
    ollama_reply(calls=[("plot_data", {"x": 1})]),                                     # no such tool
    ollama_reply(calls=[("load_table", {"dataset_id": "hf001", "filename": ANNUAL})]),
    ollama_reply(calls=[("run_python", {"code": ANALYSIS})]),
    ollama_reply(content="Soil temperature rose 0.5 °C per decade."),                 # reminded
    ollama_reply(calls=[("final_answer", {"answer": ANSWER, "can_answer": "yes",
                                          "datasets": ["hf001"], "figures": ["fig1.png"]})]),
]


class FakeOllama:
    """Stands in for local.chat: returns scripted replies, keeps what was sent."""

    def __init__(self, replies):
        self.replies, self.sent = iter(replies), []

    def __call__(self, model, messages, tools, think=None):
        self.sent.append({"model": model, "messages": [dict(m) for m in messages],
                          "tools": tools, "think": think})
        return next(self.replies)


class LocalModelTests(CacheCase):
    def ask(self, replies, **kw):
        fake = FakeOllama(replies)
        with mock.patch("hf_analyst.local.chat", side_effect=fake), \
                mock.patch("hf_analyst.local.capabilities", return_value=["completion", "tools"]), \
                mock.patch("anthropic.Anthropic", side_effect=AssertionError("no Claude here")):
            run = agent.ask("How has soil temperature changed at Harvard Forest?",
                            model="ollama:gpt-oss:20b", runs_dir=self.runs, quiet=True, **kw)
        return run, fake.sent

    def test_scripted_local_run_end_to_end(self):
        run, sent = self.ask(OLLAMA_TURNS)
        self.assertEqual(run.stop, "answered")
        self.assertEqual(run.final["datasets"], ["hf001"])
        self.assertEqual((run.reminders, run.usage["requests"], len(run.scripts)), (1, 7, 1))
        self.assertEqual(run.cost(), 0.0)
        self.assertTrue(run.dir.name.endswith("-gpt-oss-20b"))

        first = sent[0]
        self.assertEqual((first["model"], first["think"]), ("gpt-oss:20b", "high"))
        self.assertEqual([t["function"]["name"] for t in first["tools"]],
                         ["search_datasets", "describe_dataset", "load_table",
                          "run_python", "trend_over_years", "final_answer"])
        self.assertNotIn("anyOf", json.dumps(first["tools"]))
        system = first["messages"][0]["content"]
        self.assertIn("You won't see the image", system)
        self.assertNotIn("You will see the image", system)

        results = [m["content"] for m in sent[-1]["messages"] if m["role"] == "tool"]
        self.assertIn("hf001", results[1])                       # JSON-text arguments worked
        self.assertIn("no tool named 'plot_data'", results[2])
        self.assertIn("can't see them here", results[4])         # the figure is named, not shown
        self.assertIn(local.REMINDER, [m["content"] for m in sent[-1]["messages"]])

        s = json.loads((run.dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual((s["model"], s["reminders"], s["est_cost_usd"]),
                         ("ollama:gpt-oss:20b", 1, 0.0))
        self.assertEqual(s["numbers_found"], ["0.5", "2002", "2025", "24"])
        md = (run.dir / "answer.md").read_text(encoding="utf-8")
        for expected in ["Cost: none (a free model on this computer)",
                         "Reminders to call final_answer: 1", "![Figure 1](fig1.png)"]:
            self.assertIn(expected, md)

    def test_reminded_once_then_the_text_is_kept(self):
        # The second reply runs on into chat-template tokens, as a small model's
        # did on the laptop; the answer keeps only the text before them.
        run, sent = self.ask([
            ollama_reply(content="Looking."),
            ollama_reply(content="I could not find soil data.\n<|im_start|>\n"
                                 "<|im_start|>user\nFinal answer please.")])
        self.assertEqual(run.stop, "the model stopped without calling final_answer")
        self.assertEqual(run.final["answer"], "I could not find soil data.")
        self.assertEqual((run.reminders, len(sent)), (1, 2))
        self.assertEqual(local.clean("<|im_end|>"), "")

    def test_ollama_error_ends_the_run_with_a_report(self):
        err = urllib.error.HTTPError("http://localhost:11434/api/chat", 400, "Bad Request", {},
                                     io.BytesIO(b'{"error":"gemma2 does not support tools"}'))
        with mock.patch("hf_analyst.local.chat", side_effect=err), \
                mock.patch("hf_analyst.local.capabilities", return_value=None):
            run = agent.ask("q", model="ollama:gemma2", runs_dir=self.runs, quiet=True)
        self.assertTrue(run.stop.startswith("Ollama error: HTTP 400"))
        self.assertIn("does not support tools", run.stop)
        self.assertTrue((run.dir / "answer.md").exists())

    def test_optional_arguments_are_plain_for_ollama(self):
        schema = {"type": "object", "title": "T", "properties": {
            "title": {"type": "string", "title": "Title"},
            "table": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None,
                      "title": "Table", "description": "d"},
            "figures": {"anyOf": [{"type": "array", "items": {"type": "string"}},
                                  {"type": "null"}], "default": None}}}
        self.assertEqual(local._plain(schema), {"type": "object", "properties": {
            "title": {"type": "string"},
            "table": {"type": "string", "description": "d"},
            "figures": {"type": "array", "items": {"type": "string"}}}})

    def test_problem_says_what_to_do(self):
        with mock.patch("hf_analyst.local._get", side_effect=OSError("refused")):
            self.assertIn("Ollama isn't running", local.problem("ollama:gpt-oss:20b"))
        with mock.patch("hf_analyst.local._get", return_value={"models": [{"name": "qwen3:14b"}]}):
            self.assertIn("ollama pull gpt-oss:20b", local.problem("ollama:gpt-oss:20b"))
        have = {"models": [{"name": "gpt-oss:20b"}, {"name": "gemma2:latest"}]}
        with mock.patch("hf_analyst.local._get", return_value=have), \
                mock.patch("hf_analyst.local.capabilities", return_value=["completion"]):
            self.assertIn("can't call tools", local.problem("ollama:gemma2"))
        with mock.patch("hf_analyst.local._get", return_value=have), \
                mock.patch("hf_analyst.local.capabilities", return_value=["completion", "tools"]):
            self.assertIsNone(local.problem("ollama:gpt-oss:20b"))

    def test_the_same_question_for_claude_and_a_local_model(self):
        qfile = self.tmp / "questions.txt"
        qfile.write_text("# one question\nHow has soil temperature changed at Harvard "
                         "Forest?\n", encoding="utf-8")
        argv = ["--batch", str(qfile), "--runs-dir", str(self.runs), "--quiet",
                "--model", "claude-opus-5-5, ollama:gpt-oss:20b"]
        with mock.patch.object(cli, "_client_or_exit", return_value=FakeClient(TURNS)), \
                mock.patch("hf_analyst.local.problem", return_value=None), \
                mock.patch("hf_analyst.local.capabilities", return_value=None), \
                mock.patch("hf_analyst.local.chat", side_effect=FakeOllama(OLLAMA_TURNS)), \
                mock.patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(cli.main(argv), 0)
        table = next(self.runs.glob("batch-*.csv"))
        with open(table, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r["model"], r["stop"], r["reminders"]) for r in rows],
                         [("claude-opus-5-5", "answered", "0"),
                          ("ollama:gpt-oss:20b", "answered", "1")])
        self.assertEqual(rows[1]["est_cost_usd"], "0.0")
        self.assertTrue(rows[0]["run_dir"].endswith("-opus-5-5"))

    def test_repeats_share_a_batch_id(self):
        argv = ["--repeat", "2", "--runs-dir", str(self.runs), "--quiet",
                "How has soil temperature changed at Harvard Forest?"]
        with mock.patch.object(cli, "_client_or_exit", return_value=FakeClient(TURNS + TURNS)), \
                mock.patch("hf_analyst.config.code_version", return_value="abc1234"), \
                mock.patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(cli.main(argv), 0)
        table = next(self.runs.glob("batch-*.csv"))
        with open(table, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r["repeat"], r["stop"], r["code_version"]) for r in rows],
                         [("1", "answered", "abc1234"), ("2", "answered", "abc1234")])
        self.assertEqual({r["batch_id"] for r in rows}, {table.stem})
        saved = json.loads((self.runs / rows[1]["run_dir"] / "run.json").read_text(encoding="utf-8"))
        self.assertEqual((saved["batch_id"], saved["repeat"]), (table.stem, 2))
        # each run carries its own metrics, and the batch writes its scorecard
        self.assertEqual(saved["metrics"]["finished"], True)
        self.assertIn("## Metrics", (self.runs / rows[1]["run_dir"] / "answer.md").read_text(encoding="utf-8"))
        self.assertTrue((self.runs / f"scorecard-{table.stem}.csv").exists())

    def test_a_model_that_cannot_run_stops_before_any_question(self):
        with mock.patch("hf_analyst.local.problem", return_value="Ollama isn't running."), \
                mock.patch("hf_analyst.agent.ask", side_effect=AssertionError("asked")):
            with self.assertRaises(SystemExit) as stop:
                cli.main(["--model", "ollama:gpt-oss:20b", "q"])
        self.assertEqual(str(stop.exception), "Ollama isn't running.")


if __name__ == "__main__":
    unittest.main()


class CompareTests(unittest.TestCase):
    """--rerun allows four narrow differences in printed output (hf_analyst/compare.py)."""
    NAMES = ["20261205-170631-x", None]

    def check(self, saved, new, same, allowed=()):
        c = compare.compare(saved, new, self.NAMES)
        self.assertEqual((c.same, c.allowed), (same, list(allowed)), (saved, new))

    def test_exact_and_each_allowance(self):
        self.check("slope 0.41", "slope 0.41", True)
        self.check(r"saved C:\crtusers\matei\prj\repos\hf-dataset-search\runs\20261205-170631-x\fig.png",
                   r"saved C:\crtUsers\george\repos\hf-dataset-search\runs\_rerun\20261205-170631-x\fig.png",
                   True, ["folder paths"])
        self.check(r"'C:\a\hf-dataset-search\data\answer-cache\hf008'",
                   r"'D:\b\hf-dataset-search-agent\data\answer-cache\hf008'", True, ["folder paths"])
        self.check("Date:  Sat, 05 Dec 2026   F: 0.07\nTime:  23:59:05   LL: 11.4",
                   "Date:  Sun, 06 Dec 2026   F: 0.07\nTime:  23:44:03   LL: 11.4", True, ["run date"])
        self.check("<Axes object at 0x000002287DFB1550> Harvest", "<Axes object at 0x7F00AB> Harvest",
                   True, ["memory addresses"])
        self.check("p 0.000669088397613383", "p 0.0006690883976133821", True, ["last digits"])

    def test_real_differences_still_count(self):
        self.check("slope 0.41", "slope 0.42", False)
        self.check("p 0.00066908839761", "p 0.00066908839771", False)      # 11th digit
        self.check(r"C:\x\runs\20261205-170631-x\fig1.png", r"C:\x\runs\20261205-170631-x\fig2.png", False)
        self.check(r"C:\x\runs\other-run", r"C:\y\runs\other-run", False)  # not this run's folder
        self.check("Date of survey: Sat, 05 Dec 2026", "Date of survey: Sun, 06 Dec 2026", False)
        self.check("1988 2011 24", "1988 2011 25", False)

    def test_saved_failure_for_missing_table(self):
        err = r"FileNotFoundError: [Errno 2] No such file: 'C:\r\data\answer-cache\hf253\t.csv'"
        self.assertTrue(compare.failed_for_missing_table(err))
        self.assertFalse(compare.failed_for_missing_table("ZeroDivisionError"))


class NamesTests(unittest.TestCase):
    """Protected names are replaced by a code name (hf_analyst/names.py), found by fingerprint only."""

    def setUp(self):
        from hf_analyst import names
        fake = {names.fingerprint(f): "sme_9" for f in ["Jane Quill Doe", "Quill Doe", "J Quill Doe", "Doe"]}
        p = mock.patch.dict(names.PROTECTED, fake, clear=True)
        p.start()
        self.addCleanup(p.stop)
        self.names = names

    def test_every_form_is_replaced_once(self):
        f = self.names.pseudonymize
        self.assertEqual(f('"people": ["Ann Lee", "Jane Quill Doe"]'), '"people": ["Ann Lee", "sme_9"]')
        self.assertEqual(f("see Quill-Doe et al. and Lee, A., Quill Doe, J., 2016"),
                         "see sme_9 et al. and Lee, A., sme_9, J., 2016")
        self.assertEqual(f("J. Quill Doe led it; Doe's plots"), "sme_9 led it; sme_9's plots")
        self.assertEqual(f("Quill Lee and Doelittle stay"), "Quill Lee and Doelittle stay")

    def test_no_real_name_is_written_in_the_code(self):
        source = (Path(__file__).resolve().parent.parent / "hf_analyst" / "names.py").read_text(encoding="utf-8")
        people = {p.split()[-1] for r in fetch.records().values() for p in r.people if len(p.split()) > 1}
        self.assertGreater(len(people), 100)
        import re
        self.assertEqual([p for p in people if re.search(rf"\b{re.escape(p)}\b", source)], [])  # fingerprints only
