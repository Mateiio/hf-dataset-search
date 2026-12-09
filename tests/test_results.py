"""Offline checks of the results page and scorecard (python -m hf_analyst.results)."""
from pathlib import Path

from hf_analyst import results

ROOT = Path(__file__).resolve().parent.parent


def test_dec3_examples_load_and_score():
    runs = results.load_runs(ROOT / "examples")
    dec3 = [r for r in runs if r["_batch"] == "dec3-v1"]
    assert sorted(r["_q"] for r in dec3) == [0, 1, 2]
    rows = [row for row in results.scorecard(dec3) if row["when"].startswith("Dec 3")]
    assert len(rows) == 3
    q3 = next(row for row in rows if row["question"] == "Recent canopy openings")
    assert q3["finished"] == "0 of 1"          # that run never called final_answer
    assert q3["used core dataset"] == "1 of 1"  # but it loaded hf453's tables


def test_loaded_prefers_tables_over_cited():
    r = {"tables": [{"dataset": "hf453", "file": "x.csv"}], "datasets": []}
    assert results.loaded(r) == {"hf453"}
    assert results.loaded({"datasets": ["hf008"]}) == {"hf008"}


def test_page_is_written(tmp_path):
    out = tmp_path / "page.html"
    results.main([str(ROOT / "examples"), "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert text.startswith("<!DOCTYPE html>")
    assert "Scorecard" in text and "data:image/png;base64," in text


def test_a_new_question_without_grades(tmp_path):
    run = tmp_path / "20270101-120000-new-question"
    run.mkdir()
    (run / "run.json").write_text('{"question": "How much snow fell at Harvard Forest in 2020?", '
                                  '"run_dir": "20270101-120000-new-question", "model": "claude-opus-5-5", '
                                  '"batch_id": "batch-20270101-120000", "repeat": 1, "stop": "answered", '
                                  '"datasets": ["hf001"], "tables": [], "numbers_found": ["12"], '
                                  '"numbers_not_found": [], "seconds": 30, "est_cost_usd": 0.1}', encoding="utf-8")
    runs = results.load_runs(tmp_path)
    assert runs[0]["_q"] == len(results.test_questions())   # after the listed questions
    row = results.scorecard(runs)[0]
    assert row["used core dataset"] == "not graded"
    assert row["question"].startswith("How much snow fell")
    out = tmp_path / "page.html"
    results.build(runs, out)
    assert "No AI judge grades for this question yet." in out.read_text(encoding="utf-8")


def test_reader_page(tmp_path):
    runs = results.load_runs(ROOT / "examples")
    out = tmp_path / "reader.html"
    results.main([str(ROOT / "examples"), "--reader", "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert "What I would like to ask you" in text and "Scorecard" not in text
    assert results.steady_sentence([{"datasets": ["hf008"]}, {"datasets": ["hf008"]}]) == \
        "All 2 answers used the same data: HF008."
