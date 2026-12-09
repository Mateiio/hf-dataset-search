"""Offline tests for the model gateway (hf_analyst/gateway.py): no API, no Ollama."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from hf_analyst import config, gateway
from hf_analyst.agent import SetupError


class FakeRun:
    def __init__(self, d: Path, stop: str):
        self.dir, self.stop = d, stop
        d.mkdir(parents=True)
        (d / "run.json").write_text(json.dumps({"stop": stop}), encoding="utf-8")


def fake_ask(outcomes: dict, root: Path, calls: list):
    def ask(question, model, client, **kw):
        calls.append(model)
        return FakeRun(root / f"{len(calls)}-{model.replace(':', '-')}", outcomes[model])
    return ask


class GatewayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_parse_named_and_written_routes(self):
        r = gateway.parse("claude")
        self.assertEqual(r.models[0], "claude-opus-5-5")
        self.assertFalse(r.cascade)
        self.assertTrue(gateway.parse("cheap-first").cascade)
        r = gateway.parse("cascade:ollama:gpt-oss:20b>claude-sonnet-5-5>claude-sonnet-5-5")
        self.assertEqual(r.models, ["ollama:gpt-oss:20b", "claude-sonnet-5-5"])
        self.assertTrue(r.cascade)
        with self.assertRaises(ValueError):
            gateway.parse(">")

    def test_prepare_skips_unusable_models(self):
        def claude(m):
            if m == "claude-opus-5-5":
                raise SetupError("no key")
            return object()
        r = gateway.parse("free-first")
        clients = gateway.prepare(r, claude_client=claude, local_problem=lambda m: "no ollama")
        self.assertEqual(set(clients), {"claude-sonnet-5-5"})
        self.assertEqual(set(r.skipped), {"ollama:gpt-oss:20b", "claude-opus-5-5"})
        with self.assertRaises(SystemExit):
            gateway.prepare(gateway.parse("claude"),
                            claude_client=lambda m: (_ for _ in ()).throw(SetupError("x")))

    def test_fallback_moves_on_only_after_api_error(self):
        r = gateway.parse("claude")
        clients = {m: None for m in r.models}
        calls = []
        outcomes = {"claude-opus-5-5": "API error: OverloadedError: busy",
                    "claude-sonnet-5-5": config.NO_FINAL_ANSWER,
                    "claude-haiku-5-5": config.ANSWERED}
        run, attempts = gateway.ask("q", r, clients, ask_fn=fake_ask(outcomes, self.tmp, calls))
        # sonnet gave no answer, and a fallback route does not escalate on that
        self.assertEqual(calls, ["claude-opus-5-5", "claude-sonnet-5-5"])
        self.assertEqual(run.stop, config.NO_FINAL_ANSWER)
        info = json.loads((run.dir / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(info["gateway"]["attempt"], 2)
        self.assertEqual([a["model"] for a in info["gateway"]["attempts"]], calls)

    def test_cascade_escalates_until_answered(self):
        r = gateway.parse("cheap-first")
        clients = {m: None for m in r.models}
        calls = []
        outcomes = {"claude-haiku-5-5": config.STEP_LIMIT.format(25),
                    "claude-sonnet-5-5": config.ANSWERED,
                    "claude-opus-5-5": config.ANSWERED}
        run, attempts = gateway.ask("q", r, clients, quiet=True,
                                    ask_fn=fake_ask(outcomes, self.tmp, calls))
        self.assertEqual(calls, ["claude-haiku-5-5", "claude-sonnet-5-5"])
        self.assertEqual(run.stop, config.ANSWERED)

    def test_user_stop_is_never_retried(self):
        r = gateway.parse("cheap-first")
        calls = []
        outcomes = {m: config.STOPPED for m in r.models}
        gateway.ask("q", r, {m: None for m in r.models},
                    ask_fn=fake_ask(outcomes, self.tmp, calls))
        self.assertEqual(len(calls), 1)

    def test_skipped_models_are_recorded(self):
        r = gateway.parse("free-first")
        r.skipped["ollama:gpt-oss:20b"] = "Ollama isn't running"
        clients = {"claude-sonnet-5-5": None, "claude-opus-5-5": None}
        calls = []
        run, attempts = gateway.ask("q", r, clients, ask_fn=fake_ask(
            {"claude-sonnet-5-5": config.ANSWERED}, self.tmp, calls))
        self.assertEqual(attempts[0]["outcome"], "skipped")
        self.assertEqual(calls, ["claude-sonnet-5-5"])

    def test_load_env_sets_missing_names_only(self):
        env = self.tmp / ".env"
        env.write_text("# comment\nGW_TEST_A='one'\nexport GW_TEST_B=two\nGW_TEST_C=x\n",
                       encoding="utf-8")
        os.environ["GW_TEST_C"] = "kept"
        try:
            names = gateway.load_env(env)
            self.assertEqual(names, ["GW_TEST_A", "GW_TEST_B"])
            self.assertEqual(os.environ["GW_TEST_A"], "one")
            self.assertEqual(os.environ["GW_TEST_C"], "kept")
        finally:
            for k in ("GW_TEST_A", "GW_TEST_B", "GW_TEST_C"):
                os.environ.pop(k, None)
        self.assertEqual(gateway.load_env(self.tmp / "missing.env"), [])

    def test_env_file_is_ignored_by_git(self):
        lines = (config.ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(".env", lines)


if __name__ == "__main__":
    unittest.main()
