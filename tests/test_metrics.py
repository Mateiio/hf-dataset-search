"""Offline checks of answer/metrics.py, the one place every metric is computed."""
from pathlib import Path

from answer import metrics

ROOT = Path(__file__).resolve().parent.parent


def run(**kw):
    base = {"question": "Q?", "stop": "answered", "tables": [], "datasets": [],
            "numbers_found": [], "numbers_not_found": [], "scripts": []}
    return base | kw


def test_finished_and_how_it_ended():
    assert metrics.finished(run())
    assert not metrics.finished(run(stop="step limit reached (25 model turns)"))
    assert metrics.how_it_ended(run(stop="step limit reached (25 model turns)")) == "hit the step limit"


def test_datasets_analyzed_prefers_downloaded_tables():
    assert metrics.datasets_analyzed(run(tables=[{"dataset": "hf453"}], datasets=["hf253"])) == {"hf453"}
    assert metrics.datasets_analyzed(run(datasets=["hf008"])) == {"hf008"}


def test_used_core_dataset():
    grades = metrics.Grades({"Q?": {"hf008": (3, 3), "hf069": (3, 2)}})
    assert metrics.used_core_dataset(run(datasets=["hf008"]), grades) is True
    assert metrics.used_core_dataset(run(datasets=["hf069"]), grades) is False   # only one judge said core
    assert metrics.used_core_dataset(run(question="New?", datasets=["hf008"]), grades) is None


def test_numbers_traced_and_scripts_failed():
    r = run(numbers_found=["1", "2"], numbers_not_found=["3"], scripts=[{"ok": True}, {"ok": False}])
    assert metrics.numbers_traced(r) == (2, 3)
    assert metrics.scripts_failed(r) == 1


def test_data_agreement():
    a, b, ab = run(datasets=["a"]), run(datasets=["b"]), run(datasets=["a", "b"])
    assert metrics.data_agreement([a, a]) == 1.0
    assert metrics.data_agreement([a, b]) == 0.0
    assert metrics.data_agreement([a, ab]) == 0.5
    assert metrics.data_agreement([a]) is None


def test_tables_from_saved_runs():
    runs = metrics.load_runs(ROOT / "examples")
    table = metrics.per_run(runs)
    assert len(table) == len(runs)
    card = metrics.scorecard(runs)
    assert {"finished", "used core dataset", "same data each run", "numbers traced"} <= set(card.columns)
    assert "data_agreement" in metrics.describe()
    assert metrics.show_code("finished").startswith("def finished")


def test_run_metrics_leave_out_what_can_change_later():
    m = metrics.run_metrics(run(numbers_found=["1"], numbers_not_found=["2"], seconds=12.5, est_cost_usd=0.2))
    assert m == {"finished": True, "how_it_ended": "answered", "datasets_analyzed": [],
                 "numbers_traced": "1 of 2", "scripts_failed": 0, "seconds": 12.5, "cost_usd": 0.2}
    assert "used_core_dataset" not in m and "data_agreement" not in m


def test_search_found_core_reads_the_transcript():
    runs = [r for r in metrics.load_runs(ROOT / "examples") if r["run_dir"].startswith("20261205-170202")]
    assert metrics.search_hits(runs[0])            # this run searched
    assert metrics.search_found_core(runs[0]) is True
    assert metrics.search_found_core(run(question="New?")) is None
