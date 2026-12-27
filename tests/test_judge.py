"""Offline checks of hf_analyst/judge.py (no API calls: a fake client answers)."""
import json
import re
from types import SimpleNamespace

from hf_analyst import judge, metrics


class FakeClient:
    """Grades every card 3 if its title mentions soil, else 0."""
    def __init__(self):
        self.calls = []
        self.messages = self

    def create(self, model, max_tokens, system, messages):
        self.calls.append(model)
        cards = [json.loads(l) for l in messages[0]["content"].split("Dataset cards:\n")[1].splitlines()]
        out = {c["id"]: {"grade": 3 if re.search("soil", c["title"], re.I) else 0, "reason": "test"} for c in cards}
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="Here you go: " + json.dumps(out))])


Q = "What are trends over the past 30 years in soil temperatures at the Harvard Forest?"


def test_pool_is_fixed_and_finds_the_soil_records():
    top, _ = judge.pool(Q)
    assert top == judge.pool(Q)[0] and len(top) == judge.POOL_SIZE
    assert {"hf001", "hf005"} <= set(top)


def test_pool_does_not_change_when_ollama_answers_late(monkeypatch):
    """A slow or missing Ollama on one call must not change the pool on the next."""
    calls = []

    def flaky(req, timeout):
        calls.append(timeout)
        if len(calls) == 1:
            raise TimeoutError("Ollama took too long")
        raise AssertionError("asked Ollama again for the same question")

    monkeypatch.setattr(judge, "_QUERY_VECS", {})
    monkeypatch.setattr(judge.urllib.request, "urlopen", flaky)
    first, how = judge.pool(Q)
    assert judge.pool(Q) == (first, how) and calls == [judge.OLLAMA_TIMEOUT]
    assert judge.OLLAMA_TIMEOUT >= 30


def test_blind_order_does_not_follow_the_pool():
    ids = ["hf001", "hf002", "hf003", "hf004", "hf005"]
    assert judge.blind_order(Q, ids) == judge.blind_order(Q, list(reversed(ids)))


def test_both_judges_grade_every_card(tmp_path):
    client = FakeClient()
    entry = judge.judge_question(Q, client)
    assert set(client.calls) == {j["model"] for j in judge.JUDGES.values()}
    assert all(None not in g for g in entry["grades"].values())
    judge.write([entry], tmp_path / "grades.json")
    grades = metrics.load_grades(tmp_path / "grades.json")
    assert "hf005" in metrics.core_datasets(Q, grades)
