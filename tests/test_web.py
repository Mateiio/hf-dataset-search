"""Offline tests for the answer agent's page (hf_analyst/web.py). No API key,
network or Ollama needed.

    python -m unittest discover -s tests -v

The scripted fake model from test_hf_analyst.py answers through the real agent, so
the page's steps, run list and run details come from real run folders. The
server is started on a free port and called the way the page calls it.
"""

from __future__ import annotations

import functools
import http.client
import json
import threading
import time
import unittest
from unittest import mock

from hf_analyst import agent, config, web
from hf_analyst.tools import Search

try:                                  # python -m unittest discover -s tests
    from test_hf_analyst import (ANNUAL, OLLAMA_TURNS, TURNS, CacheCase, FakeClient,
                             FakeOllama)
except ImportError:                   # python -m unittest tests.test_web
    from tests.test_hf_analyst import (ANNUAL, OLLAMA_TURNS, TURNS, CacheCase, FakeClient,
                                   FakeOllama)

QUESTION = "How has soil temperature changed at Harvard Forest?"
TOKEN = "test-token"
_SEARCH = None


def keyword_search() -> Search:
    """One keyword-only search engine for all tests, even where Ollama runs."""
    global _SEARCH
    if _SEARCH is None:
        with mock.patch("hf_analyst.tools.ollama.available", return_value=False):
            _SEARCH = Search()
    return _SEARCH


def without(keys, events):
    return [{k: v for k, v in e.items() if k not in keys} for e in events]


class GatedClient(FakeClient):
    """The scripted model, but each turn after the first waits for `gate`."""

    def __init__(self, turns, gate: threading.Event):
        super().__init__(turns)
        self.gate = gate

    def _runner(self, **kw):
        runner, gate = super()._runner(**kw), self.gate

        class Gated:
            generate_tool_call_response = runner.generate_tool_call_response

            def __iter__(self):
                for i, message in enumerate(runner):
                    if i:
                        gate.wait(20)
                    yield message
        return Gated()


class StepsTests(CacheCase):
    def test_model_names(self):
        self.assertEqual(web.model_name("claude-opus-5-5"), "Claude Opus 5.5")
        self.assertEqual(web.model_name("claude-haiku-5-5"), "Claude Haiku 5.5")
        self.assertEqual(web.model_name("ollama:gpt-oss:20b"), "gpt-oss:20b")
        self.assertEqual(web.model_name("ollama:llama3.1:latest"), "llama3.1")

    def test_live_steps_match_the_saved_transcript(self):
        job = web.Job(QUESTION, config.MODEL, "high", 25)
        run = agent.ask(QUESTION, client=FakeClient(TURNS), runs_dir=self.runs,
                        quiet=True, search=keyword_search(), listener=job.listener)
        live, saved = job.events, web.read_steps(run.dir)
        self.assertEqual(without({"cost", "max_steps"}, live), without({"cost", "max_steps"}, saved))
        self.assertEqual([e["type"] for e in live],
                         ["start", "turn", "search", "turn", "describe", "turn", "load",
                          "turn", "script", "turn", "script", "turn", "final", "turn",
                          "final", "end"])
        ev = {e["type"]: e for e in reversed(live)}         # the first of each type
        self.assertEqual(ev["start"]["run_dir"], run.dir.name)
        self.assertEqual(live[1]["notes"], ["Find soil temperature data."])
        self.assertEqual(live[1]["calls"][0]["tool"], "search_datasets")
        self.assertIn("soil temperature Fisher station", live[1]["calls"][0]["label"])
        self.assertTrue(ev["search"]["hits"])
        self.assertIn("hf001", [h["id"] for h in ev["search"]["hits"]])
        self.assertTrue(ev["search"]["engine"].startswith("keywords only"))
        self.assertEqual((ev["describe"]["id"], ev["describe"]["years"][:4]), ("hf001", "2001"))
        self.assertEqual((ev["load"]["file"], ev["load"]["rows"], ev["load"]["columns"]),
                         (ANNUAL, 24, 5))
        refused, ran = [e for e in live if e["type"] == "script"]
        self.assertIn("refused", refused)
        self.assertEqual((ran["step"], ran["ok"], ran["figures"]), (1, True, ["fig1.png"]))
        rejected, recorded = [e for e in live if e["type"] == "final"]
        self.assertFalse(rejected["ok"])
        self.assertIn("missing.png", rejected["error"])
        self.assertTrue(recorded["ok"])
        self.assertEqual(live[-1]["stop"], "answered")
        self.assertGreater(live[-3]["cost"], 0)              # each turn carries the cost so far

    def test_local_model_steps(self):
        fake = FakeOllama(OLLAMA_TURNS)
        with mock.patch("hf_analyst.local.chat", side_effect=fake), \
                mock.patch("hf_analyst.local.capabilities", return_value=["completion", "tools"]):
            run = agent.ask(QUESTION, model="ollama:gpt-oss:20b", runs_dir=self.runs,
                            quiet=True, search=keyword_search())
        steps = web.read_steps(run.dir)
        types = [e["type"] for e in steps]
        self.assertIn("unknown_tool", types)                  # plot_data does not exist
        self.assertIn("reminder", types)
        describe = next(e for e in steps if e["type"] == "describe")
        self.assertEqual(describe["id"], "hf001")             # arguments sent as JSON text
        self.assertEqual(steps[0]["name"], "gpt-oss:20b")
        self.assertEqual(steps[-1]["stop"], "answered")

        # A copied or renamed run folder still points the page at its own files.
        moved = run.dir.with_name("renamed-run")
        run.dir.rename(moved)
        self.assertEqual(web.read_steps(moved)[0]["run_dir"], "renamed-run")

    def test_runs_list_and_details(self):
        run = agent.ask(QUESTION, client=FakeClient(TURNS), runs_dir=self.runs, quiet=True,
                        search=keyword_search())
        (self.runs / "notes").mkdir()                         # not a run: no question.txt
        items = web.list_runs(self.runs)
        self.assertEqual([i["id"] for i in items], [run.dir.name])
        item = items[0]
        self.assertEqual((item["finished"], item["stop"], item["can_answer"]),
                         (True, "answered", "yes"))
        self.assertEqual((item["figure"], item["numbers"], item["scripts"]), ("fig1.png", [4, 4], 1))

        d = web.run_details(run.dir)
        self.assertEqual(d["summary"]["stop"], "answered")
        script = d["scripts"][0]
        self.assertEqual(script["file"], "step-01.py")
        self.assertTrue(script["code"].startswith("import pandas as pd"))   # no header
        self.assertIn("slope_per_decade", script["output"])
        self.assertTrue(script["ok"])
        self.assertIn("Fisher", d["datasets"]["hf001"]["title"])

    def test_a_run_still_going_is_listed_without_a_report(self):
        d = self.runs / "20261203-120000-unfinished-question-opus-5-5"
        d.mkdir(parents=True)
        (d / "question.txt").write_text("Unfinished question?", encoding="utf-8")
        (d / "transcript.jsonl").write_text(json.dumps(
            {"t": 0.1, "kind": "start", "question": "Unfinished question?",
             "model": "claude-opus-5-5"}) + "\n", encoding="utf-8")
        item = web.list_runs(self.runs, running=d.name)[0]
        self.assertEqual((item["finished"], item["running"]), (False, True))
        self.assertEqual((item["question"], item["asked"]),
                         ("Unfinished question?", "2026-12-03 12:00"))
        details = web.run_details(d, running=True)
        self.assertIsNone(details["summary"])
        self.assertEqual([e["type"] for e in details["steps"]], ["start"])


class ServerCase(CacheCase):
    def setUp(self):
        super().setUp()
        self.gate = threading.Event()
        self.gate.set()
        self.app = web.App(self.runs, token=TOKEN)
        self.app.ask = functools.partial(agent.ask, quiet=True)
        self.app.claude_client = lambda model: GatedClient(TURNS, self.gate)
        self.app.make_search = keyword_search
        self.srv = web.make_server(self.app, port=0, tries=1)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(self.gate.set)
        self.host = f"127.0.0.1:{self.app.port}"

    def tearDown(self):
        # Let every question finish before its folder is deleted.
        self.gate.set()
        for job in list(self.app.jobs.values()):
            with job.cond:
                job.cond.wait_for(lambda job=job: job.done, timeout=30)
        super().tearDown()

    def call(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.app.port, timeout=60)
        h = {"Host": self.host}
        data = None
        if method == "POST":
            h.update({"Content-Type": "application/json", "X-Answer-Token": TOKEN,
                      "Origin": f"http://{self.host}"})
            data = body if isinstance(body, bytes) else json.dumps(body or {}).encode()
        h.update(headers or {})
        conn.request(method, path, body=data, headers=h)
        r = conn.getresponse()
        out = (r.status, dict(r.getheaders()), r.read())
        conn.close()
        return out

    def json(self, method, path, body=None, headers=None):
        code, _, data = self.call(method, path, body, headers)
        return code, json.loads(data) if data else None

    def events(self, job, last=None):
        code, headers, data = self.call("GET", f"/api/jobs/{job}/events",
                                        headers={"Last-Event-ID": str(last)} if last is not None else None)
        if code != 200:
            return code, []
        self.assertTrue(headers["Content-Type"].startswith("text/event-stream"))
        out = []
        for block in data.decode("utf-8").split("\n\n"):
            ev = {}
            for line in block.splitlines():
                if line.startswith("id: "):
                    ev["sse_id"] = int(line[4:])
                elif line.startswith("data: "):
                    ev.update(json.loads(line[6:]))
            if ev:
                out.append(ev)
        return code, out

    def wait_for(self, check, seconds=20):
        end = time.time() + seconds
        while time.time() < end:
            if check():
                return
            time.sleep(0.05)
        self.fail("timed out")


class ServerTests(ServerCase):
    def test_page_has_the_token_and_a_strict_policy(self):
        code, headers, body = self.call("GET", "/")
        self.assertEqual(code, 200)
        self.assertIn(TOKEN.encode(), body)
        self.assertNotIn(web.TOKEN_SLOT, body)
        csp = headers["Content-Security-Policy"]
        self.assertIn("frame-ancestors 'none'", csp)
        nonce = csp.split("script-src 'nonce-", 1)[1].split("'", 1)[0]
        self.assertIn(f'<script nonce="{nonce}">'.encode(), body)
        self.assertNotIn("unsafe-inline", csp.split("script-src", 1)[1].split(";", 1)[0])
        self.assertEqual(headers["X-Frame-Options"], "DENY")

    def test_other_host_names_and_sites_are_refused(self):
        self.assertEqual(self.call("GET", "/api/runs", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.call("GET", "/", headers={"Host": f"evil.example:{self.app.port}"})[0], 403)
        self.assertEqual(self.call("GET", "/api/status", headers={"Host": f"localhost:{self.app.port}"})[0], 200)
        q = {"question": QUESTION}
        self.assertEqual(self.json("POST", "/api/ask", q, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.json("POST", "/api/ask", q, {"X-Answer-Token": "wrong"})[0], 403)
        self.assertEqual(self.json("POST", "/api/ask", q, {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.json("POST", "/api/ask", b"[1, 2]")[0], 400)
        # The server refuses by Content-Length alone, without reading the body. Sending
        # a real 64 KB body raced with that refusal on Windows (connection aborted).
        too_long = {"Content-Length": str(web.MAX_BODY_BYTES + 1)}
        self.assertEqual(self.json("POST", "/api/ask", b"{}", too_long)[0], 413)
        self.assertEqual(self.json("POST", "/api/ask", {"question": " "})[0], 400)
        self.assertEqual(self.json("POST", "/api/ask", {"question": "x" * 1001})[0], 400)
        self.assertEqual(self.json("POST", "/api/ask", {**q, "effort": "huge"})[0], 400)
        self.assertEqual(self.app.jobs, {})

    def test_model_problems_are_reported_before_a_run_starts(self):
        def no_key(model):
            raise agent.SetupError("No Anthropic API key found.")
        self.app.claude_client = no_key
        code, body = self.json("POST", "/api/ask", {"question": QUESTION})
        self.assertEqual((code, body["error"]), (400, "No Anthropic API key found."))
        with mock.patch("hf_analyst.local.problem", return_value="Ollama isn't running."):
            code, body = self.json("POST", "/api/ask", {"question": QUESTION,
                                                        "model": "ollama:gpt-oss:20b"})
        self.assertEqual((code, body["error"]), (400, "Ollama isn't running."))
        self.assertEqual(list(self.runs.glob("*")), [])

    def test_ask_watch_and_open_the_run(self):
        code, body = self.json("POST", "/api/ask", {"question": QUESTION, "max_steps": 12})
        self.assertEqual(code, 200)
        job = body["job"]
        code, evs = self.events(job)
        self.assertEqual(code, 200)
        self.assertEqual(evs[0]["type"], "hello")
        self.assertEqual(evs[0]["job"]["question"], QUESTION)
        self.assertEqual(evs[0]["job"]["max_steps"], 12)
        types = [e["type"] for e in evs]
        self.assertEqual((types[1], types[-2], types[-1]), ("start", "end", "done"))
        self.assertEqual([e["sse_id"] for e in evs[1:]], list(range(len(evs) - 1)))
        done = evs[-1]
        self.assertEqual(done["summary"]["stop"], "answered")
        run = done["run_dir"]

        # A page that reconnects gets only what it missed, and nothing once all was sent.
        code, again = self.events(job, last=evs[-3]["sse_id"])
        self.assertEqual([e["type"] for e in again], ["hello", "end", "done"])
        self.assertEqual(self.events(job, last=evs[-1]["sse_id"])[0], 204)

        code, body = self.json("GET", "/api/runs")
        self.assertEqual([r["id"] for r in body["runs"]], [run])
        code, d = self.json("GET", f"/api/runs/{run}")
        self.assertEqual((code, d["summary"]["stop"]), (200, "answered"))
        self.assertEqual(without({"cost", "max_steps"}, d["steps"]),
                         without({"cost", "max_steps", "sse_id"}, evs[1:-1]))

        code, headers, png = self.call("GET", f"/runs/{run}/fig1.png")
        self.assertEqual((code, headers["Content-Type"]), (200, "image/png"))
        self.assertTrue(png.startswith(b"\x89PNG"))
        self.assertEqual(self.call("GET", f"/runs/{run}/step-01.py")[0], 200)
        code, status = self.json("GET", "/api/status")
        self.assertIsNone(status["active"])

    def test_files_outside_a_run_folder_are_refused(self):
        _, body = self.json("POST", "/api/ask", {"question": QUESTION})
        run = self.events(body["job"])[1][-1]["run_dir"]
        (self.runs / "secret.txt").write_text("no", encoding="utf-8")
        for path in [f"/runs/{run}/../secret.txt", f"/runs/{run}/%2e%2e/secret.txt",
                     f"/runs/{run}/..%2fsecret.txt", "/runs/../secret.txt",
                     f"/runs/{run}//etc/passwd", f"/runs/{run}/run.exe",
                     "/runs/nope/answer.md", "/api/runs/..", "/api/runs/nope"]:
            self.assertEqual(self.call("GET", path)[0], 404, path)

    def test_one_question_at_a_time_and_stop(self):
        self.gate.clear()                     # the model waits after its first turn
        code, body = self.json("POST", "/api/ask", {"question": QUESTION})
        self.assertEqual(code, 200)
        job = body["job"]
        self.wait_for(lambda: any(e["type"] == "turn" for e in self.app.jobs[job].events))

        code, busy = self.json("POST", "/api/ask", {"question": "Another question?"})
        self.assertEqual((code, busy["job"]), (409, job))
        code, status = self.json("GET", "/api/status")
        self.assertEqual(status["active"]["id"], job)
        code, runs = self.json("GET", "/api/runs")
        self.assertTrue(runs["runs"][0]["running"])

        self.assertEqual(self.json("POST", f"/api/jobs/{job}/stop")[1]["stopping"], True)
        self.gate.set()
        evs = self.events(job)[1]
        self.assertEqual(evs[-2]["stop"], config.STOPPED)
        self.assertEqual(evs[-1]["summary"]["stop"], config.STOPPED)
        self.assertEqual(self.json("POST", "/api/jobs/0123abcd/stop")[0], 404)
        # The next question can start.
        code, body = self.json("POST", "/api/ask", {"question": QUESTION})
        self.assertEqual(code, 200)
        self.assertEqual(self.events(body["job"])[1][-1]["summary"]["stop"], "answered")

    def test_a_failing_run_ends_the_stream(self):
        def broken(*a, **kw):
            raise RuntimeError("disk full")
        self.app.ask = broken
        with mock.patch("hf_analyst.web.traceback.print_exc"):        # keep the test output clean
            _, body = self.json("POST", "/api/ask", {"question": QUESTION})
            evs = self.events(body["job"])[1]
        self.assertEqual([e["type"] for e in evs], ["hello", "error", "done"])
        self.assertIn("disk full", evs[1]["text"])
        self.assertIsNone(self.app.active())


if __name__ == "__main__":
    unittest.main()
