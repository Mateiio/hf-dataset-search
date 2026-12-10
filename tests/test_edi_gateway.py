"""The search track's model gateway, without network or keys."""

import io
import json
import os
import unittest
from types import SimpleNamespace
from unittest import mock

from edisearch import gateway


def _msg(text, stop="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=stop,
                           usage=SimpleNamespace(input_tokens=10, output_tokens=3))


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("ANTHROPIC_API_KEY", None)
        self.noenv = mock.patch.object(gateway, "load_env", return_value=[])
        self.noenv.start()

    def tearDown(self):
        self.noenv.stop()
        self.env.stop()

    def test_none_returns_the_text_unchanged(self):
        r = gateway.ask("none", "rewrite this", text="soil warming")
        self.assertTrue(r.ok)
        self.assertEqual(r.text, "soil warming")

    def test_claude_without_a_key_is_skipped_with_a_reason(self):
        r = gateway.ask("claude-haiku-5-5", "hi")
        self.assertFalse(r.ok)
        self.assertIn("ANTHROPIC_API_KEY", r.error)

    def test_unknown_names_are_refused(self):
        self.assertIn("unknown model", gateway.problem("gpt-9"))

    def test_claude_reply_text_and_tokens(self):
        os.environ["ANTHROPIC_API_KEY"] = "test"
        client = SimpleNamespace(messages=SimpleNamespace(create=mock.Mock(return_value=_msg(" a b "))))
        with mock.patch.object(gateway, "_claude", return_value=client):
            r = gateway.ask("claude-haiku-5-5", "hi", system="be brief")
        self.assertEqual((r.ok, r.text, r.input_tokens, r.output_tokens), (True, "a b", 10, 3))
        kw = client.messages.create.call_args.kwargs
        self.assertEqual((kw["model"], kw["system"]), ("claude-haiku-5-5", "be brief"))

    def test_workspace_id_is_sent_when_set(self):
        os.environ["ANTHROPIC_API_KEY"] = "test"
        os.environ["ANTHROPIC_WORKSPACE_ID"] = "wrkspc_test"
        try:
            with mock.patch.object(gateway, "_CLIENT", None), mock.patch("anthropic.Anthropic") as A:
                gateway._claude()
            self.assertEqual(A.call_args.kwargs["default_headers"], {"anthropic-workspace-id": "wrkspc_test"})
        finally:
            os.environ.pop("ANTHROPIC_WORKSPACE_ID", None)

    def test_ollama_reply(self):
        body = io.BytesIO(json.dumps({"message": {"content": "x y"}, "eval_count": 2}).encode())
        with mock.patch.object(gateway, "problem", return_value=None), \
                mock.patch("urllib.request.urlopen", return_value=mock.MagicMock(
                    __enter__=lambda s: body, __exit__=lambda *a: False)):
            r = gateway.ask("ollama:gpt-oss:20b", "hi")
        self.assertEqual((r.ok, r.text, r.output_tokens), (True, "x y", 2))

    def test_ask_many_keeps_the_order_and_runs_each_model(self):
        seen = []

        def fake(model, *a, **k):
            seen.append(model)
            return gateway.Reply(model, True, text=model)
        with mock.patch.object(gateway, "ask", side_effect=fake):
            out = gateway.ask_many(["b", "a", "none"], "p")
        self.assertEqual([r.model for r in out], ["b", "a", "none"])
        self.assertEqual(sorted(seen), ["a", "b", "none"])

    def test_load_env_never_overrides_and_returns_names_only(self):
        import tempfile
        from pathlib import Path
        self.noenv.stop()
        try:
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / ".env"
                p.write_text("# c\nFOO_TEST_X=secret\nANTHROPIC_API_KEY=\n", encoding="utf-8")
                os.environ.pop("FOO_TEST_X", None)
                self.assertEqual(gateway.load_env(p), ["FOO_TEST_X"])
                self.assertNotIn("ANTHROPIC_API_KEY", os.environ)   # empty values are not set
                os.environ["FOO_TEST_X"] = "mine"
                gateway.load_env(p)
                self.assertEqual(os.environ["FOO_TEST_X"], "mine")
        finally:
            os.environ.pop("FOO_TEST_X", None)
            self.noenv.start()


if __name__ == "__main__":
    unittest.main()
