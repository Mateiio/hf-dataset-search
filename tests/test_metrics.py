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


def _run_with_scripts(tmp_path, scripts, hits=(), **kw):
    """A run folder with step-NN.py scripts and, if given, one search in transcript.jsonl."""
    import json
    for i, code in enumerate(scripts, 1):
        (tmp_path / f"step-{i:02d}.py").write_text(
            "DATA = 'hf999 in the header is not model code'\n"
            f"{metrics.MODEL_CODE_MARK}\n{code}\n", encoding="utf-8")
    if hits:
        result = "\n".join(f"{n}. {d} some title" for n, d in enumerate(hits, 1))
        (tmp_path / "transcript.jsonl").write_text(
            json.dumps({"kind": "tool", "name": "search_datasets", "result": result}) + "\n",
            encoding="utf-8")
    return run(_dir=tmp_path, **kw)


def test_datasets_read_come_from_model_code(tmp_path):
    r = _run_with_scripts(tmp_path, [
        "df = pd.read_csv(DATA / 'hf005' / 'hf005-04-annual.csv')",
        "x = pd.read_csv(DATA / 'HF300' / 'hf300-01.csv')  # hf3001 is not an id"],
        tables=[{"dataset": "hf267"}])
    assert metrics.datasets_read(r) == {"hf005", "hf300"}      # hf267 downloaded but never read
    assert metrics.datasets_read(run()) == set()               # no run folder


def test_relevant_read_precision_and_misses(tmp_path):
    grades = metrics.Grades({"Q?": {"hf005": (3, 3), "hf018": (2, 3), "hf006": (2, 2),
                                    "hf300": (2, 1), "hf001": (1, 1)}})
    assert metrics.relevant_datasets("Q?", grades) == {"hf005", "hf018", "hf006"}
    r = _run_with_scripts(tmp_path, ["DATA / 'hf005'", "DATA / 'hf300'"],
                          hits=["hf005", "hf018", "hf300", "hf001"])
    assert metrics.relevant_read(r, grades) == (1, 3)
    assert metrics.read_precision(r, grades) == 0.5            # hf300 sums to 3: not relevant
    assert metrics.relevant_seen_not_read(r, grades) == ["hf018"]
    assert metrics.relevant_not_seen(r, grades) == ["hf006"]
    ungraded = run(question="New?", _dir=tmp_path)
    assert metrics.relevant_read(ungraded, grades) is None
    assert metrics.read_precision(ungraded, grades) is None
    assert metrics.relevant_not_seen(run(), grades) is None    # no transcript


def test_scorecard_shows_dataset_measures(tmp_path):
    grades = metrics.Grades({"Q?": {"hf005": (3, 3), "hf018": (2, 3)}})
    r = _run_with_scripts(tmp_path, ["DATA / 'hf005'"], hits=["hf005", "hf018"],
                          _q=0, _batch="batch-20261205-170202", model="claude-opus-5-5")
    row = metrics.scorecard([r], grades).iloc[0]
    assert row["relevant read"] == "1 of 2"
    assert row["share read relevant"] == 1.0
    assert row["relevant seen, not read"] == "hf018"
