"""Offline checks of hf_analyst/metrics.py, the one place every metric is computed."""
import re
from pathlib import Path

from hf_analyst import metrics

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


def test_numbers_the_question_gives_are_not_counted():
    # Openings answers repeat "0.1 ha" and "10 years" from the question (batch 20261210).
    q = "Where are there recent (<10 years) openings of at least 0.1 ha?"
    r = run(question=q, numbers_found=["7", "10"], numbers_not_found=["0.1", "2016"])
    assert metrics.numbers_traced(r) == (1, 2)
    from hf_analyst import report
    found, missing = report.trace_numbers("Openings of 0.1 ha since 2016: 7 of them.", ["7"], q)
    assert (found, missing) == (["7"], ["2016"])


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


KEY = {"years_asked": {"Q?": {"last_years": 10}},
       "runs": {"r1": {"headline": {"value": 0.4, "unit": "C/dec", "what": "station", "dataset": "hf001", "years": [2017, 2025]},
                       "direction": "up", "verdict": "warmed",
                       "estimates": {"plots": {"value": 0.9, "years": [2017, 2025], "excluded": [2019, 2020]}}},
                "r2": {"headline": {"value": 0.9, "unit": "C/dec", "what": "plots", "dataset": "hf005", "years": [2017, 2025]},
                       "direction": "up", "verdict": "warmed", "estimates": {"plots": {"value": 0.93, "years": [2017, 2025]}}},
                "r3": {"headline": {"value": 0.41, "unit": "C/dec", "what": "station", "dataset": "hf001", "years": [2010, 2012]},
                       "direction": "none", "verdict": "no trend", "estimates": {}}}}


def _r(name, **kw):
    return run(_dir=Path(name), run_dir=f"20261205-000000-{name}", **kw)


def test_repeats_agree_on_main_result():
    rs = [_r("r1"), _r("r2"), _r("r3"), _r("no-answer")]
    assert metrics.same_headline(rs, KEY) == (2, 3)          # r1 and r3 lead with the station
    assert metrics.same_direction(rs, KEY) == (2, 3)
    assert metrics.same_verdict(rs, KEY) == (2, 3)
    assert metrics.headline_range(rs, KEY) == (0.4, 0.9, "C/dec")
    assert metrics.estimate_ranges(rs, KEY) == {"plots": (0.9, 0.93, 2)}
    assert metrics.same_headline([_r("no-answer")], KEY) is None


def test_same_main_result_ignores_wording_and_unit_spelling():
    # Batch 20261210-094736: the model words its measure differently each run, and
    # spells the unit "% N", "%N" or "% N (dry mass)"; hf005+hf001 leads with hf005.
    def run(dataset, unit, what, value=0.095):
        return {"key_results": {"headline": {"value": value, "unit": unit, "what": what,
                                             "dataset": dataset, "years": [1988, 2011]},
                                "direction": "no clear change"}}
    nitrogen = [run("hf008", "% N per decade", "foliar N, control plots, OLS"),
                run("hf008", "%N per decade", "canopy nitrogen trend in controls"),
                run("hf008", "% N (dry mass) per decade", "foliar N of control stands"),
                run("hf069", "% N (dry mass) per decade", "foliar N, 2006 to 2018", -0.367)]
    assert metrics.same_headline(nitrogen) == (3, 4)
    assert metrics.headline_range(nitrogen) == (-0.367, 0.095, "% N per decade")
    soil = [run("hf005+hf001", "°C per decade", "a"), run("hf005", "°C per decade", "b"),
            run("hf001", "°C per decade", "c")]
    assert metrics.same_headline(soil) == (2, 3)


def test_years_asked_and_analyzed():
    assert metrics.years_asked(_r("r1"), KEY) == (2017, 2026)                    # past 10 years, run in 2026
    assert metrics.years_asked(_r("r1", question="Other?"), KEY) is None
    assert metrics.years_analyzed(_r("r2"), KEY) == list(range(2017, 2026))
    assert metrics.years_analyzed(_r("no-answer"), KEY) == []


def test_key_results_in_run_json_come_first():
    own = {"headline": {"value": 1, "unit": "u", "what": "w", "dataset": "hf001", "years": [2001, 2002]}}
    assert metrics.key_result(_r("r1", key_results=own), KEY) == own


def _table_run(tmp_path, monkeypatch, csv, scripts, name="hf999-01-t.csv"):
    from hf_analyst import datachecks, fetch
    cache = tmp_path / "cache"
    (cache / "hf999").mkdir(parents=True)
    (cache / "hf999" / name).write_text(csv, encoding="utf-8")
    monkeypatch.setattr(datachecks, "CACHE", cache)
    datachecks.profile.cache_clear()
    monkeypatch.setattr(fetch, "tables_named_in", lambda texts: [("hf999", name)] if any(name in t for t in texts) else [])
    folder = tmp_path / "run"
    folder.mkdir()
    for i, code in enumerate(scripts, 1):
        (folder / f"step-{i:02d}.py").write_text(f"{metrics.MODEL_CODE_MARK}\n{code}\n", encoding="utf-8")
    return run(_dir=folder)


def test_datachecks_find_bad_dates_and_uneven_groups(tmp_path, monkeypatch):
    from hf_analyst import datachecks
    csv = ("Date,Year,treat,v\n2001-02-01,2001,C,1\n2002-01-01,2001,C,2\n"
           "2002-03-01,2002,C,3\n2002-03-02,2002,H,4\n2003-01-01,2003,C,5\n")
    _table_run(tmp_path, monkeypatch, csv, [])
    p = datachecks.profile("hf999", "hf999-01-t.csv")
    assert p.years == [2001, 2002, 2003]
    assert p.date_year_mismatch == 0.2 and p.mismatch_example == "Year 2001, Date 2002-01-01"
    assert p.groups["treat"] == {"C": (2001, 2003, 3), "H": (2002, 2002, 1)}
    assert p.uneven_groups() == {"treat": ["H"]}
    text = " ".join(datachecks.describe(p))
    assert "20% of rows" in text and "2 groups" in text and "H (1 of 3 years)" in text


def test_data_handling_judges_the_last_script(tmp_path, monkeypatch):
    csv = "Date,Year,doy,treat,v\n2002-01-01,2001,32,C,1\n2001-02-02,2001,33,H,2\n"
    t = "DATA/'hf999'/'hf999-01-t.csv'"
    bad = _table_run(tmp_path, monkeypatch, csv, [f"d=pd.read_csv({t}); d.groupby(d.Date.dt.year)"])
    assert [ok for ok, _ in metrics.data_handling(bad)] == [False, False]   # bad dates; treat never used
    good = _table_run(tmp_path / "b", monkeypatch, csv, [
        f"d=pd.read_csv({t}, parse_dates=['Date'])",
        f"d=pd.read_csv({t}); d=d[d.treat=='C']; d['D']=pd.to_datetime(d.Year.astype(str))+pd.to_timedelta(d.doy,'D')"])
    assert [ok for ok, _ in metrics.data_handling(good)] == [True, True]


def test_time_coverage_counts_years_in_the_asked_span(tmp_path, monkeypatch):
    csv = "year,v\n" + "".join(f"{y},1\n" for y in range(2015, 2025))
    r = _table_run(tmp_path, monkeypatch, csv, ["pd.read_csv(DATA/'hf999'/'hf999-01-t.csv')"])
    r["run_dir"] = "20261205-000000-x"
    key = {"years_asked": {"Q?": {"last_years": 10}},
           "runs": {"run": {"headline": {"value": 1, "unit": "u", "what": "w", "dataset": "hf999", "years": [2018, 2024]}}}}
    c = metrics.time_coverage(r, key)
    assert (c["asked"], c["asked_years"], c["available"], c["analyzed"]) == ((2017, 2026), 10, 8, 7)
    assert c["available_not_analyzed"] == [2017]


def test_one_quality_page_per_question(tmp_path):
    from hf_analyst import quality
    pages = quality.build([ROOT / "examples"], tmp_path)
    assert [p.name for p in pages] == ["soil-temperature-trends.md", "canopy-nitrogen-trends.md",
                                       "recent-canopy-openings.md", "main-results-and-known-issues.md"]
    review = pages[3].read_text(encoding="utf-8")
    items = re.split(r"\n(?=\d+\. \*\*[SNO]-R\d+)", review)
    hand_read = [i for i in items if "read from the answer (key-results.json)" in i]
    assert len(hand_read) == 21                                   # the 21 main results in key-results.json
    assert not [i for i in hand_read if "no sentence states" in i]  # each one is found in its answer
    runs = metrics.load_runs(ROOT / "examples")
    assert review.count("The answer says:") == sum(1 for r in runs if (metrics.key_result(r) or {}).get("headline"))
    assert "[ ]" not in review
    assert review.startswith("# Review: main results and known issues")
    assert review.count("Printed by [step-") >= 19                # traced to the line a script printed
    assert "S-K1: hf005's Date column" in review and "in 27% of rows the Date column" in review
    assert "hf413 Terrestrial LiDAR" in review                    # archive search shown as evidence
    soil = pages[0].read_text(encoding="utf-8")
    for section in ["## 1. Summary", "## 2. Main result of each run", "## 3. Datasets", "## 4. Years",
                    "## 5. Data problems", "## 6. Methods in the scripts",
                    "## 7. Known issues", "## 8. Can-answer", "## 9. What each measure means", "## Verdict"]:
        assert section in soil
    assert "Date column gives another year than the Year column" in soil
    assert "/answer.md)" in soil                                  # each run links to its answer
    assert "| **no** | hf008-01-foliage.csv has 8 treat groups" in pages[1].read_text(encoding="utf-8")


def test_script_checks_for_trend_questions(tmp_path):
    r = _run_with_scripts(tmp_path, ["from scipy import stats\nr = stats.linregress(x, y)\n"
                                     "ts = stats.theilslopes(y, x)\ng = g[g['count'] >= 20]"],
                          question="What are trends in soil temperature?")
    assert metrics.script_checks(r) == {"trend fit": True, "robust trend test": True,
                                        "completeness rule": True, "autocorrelation": False}
    (tmp_path / "b").mkdir()
    assert metrics.script_checks(_run_with_scripts(tmp_path / "b", ["print(1)"], question="Where are gaps?")) is None


def test_issues_mentioned():
    known = {"Q?": [{"issue": "record ends 2011", "pattern": "2011"},
                    {"issue": "treatments", "pattern": "control|fertili[sz]"}]}
    r = run(answer="Foliar N rose to 2011.", caveats=["Fertilized plots differ."])
    assert metrics.issues_mentioned(r, known) == [(True, "record ends 2011"), (True, "treatments")]
    assert metrics.issues_mentioned(run(answer="Rose."), known) == [(False, "record ends 2011"), (False, "treatments")]
    assert metrics.issues_mentioned(run(answer=""), known) is None


def test_same_can_answer_and_near_repeated_searches(tmp_path):
    import json
    assert metrics.same_can_answer([run(can_answer="yes"), run(can_answer="partly"), run(can_answer="yes"),
                                    run(can_answer="")]) == (2, 3)
    lines = [{"kind": "tool", "name": "search_datasets", "input": {"query": q}} for q in
             ["canopy gap openings", "canopy gap openings recent", "soil temperature", "canopy openings gap"]]
    (tmp_path / "transcript.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    assert metrics.searches(run(_dir=tmp_path)) == (4, 2)


def test_verdict_names_good_and_bad():
    grades = metrics.Grades({"Q?": {"hf008": (3, 3)}})
    ok = run(datasets=["hf008"], numbers_found=["1"])
    no = run(stop="step limit reached (25 model turns)", datasets=["hf001"])
    good, bad = metrics.verdict([ok, no], grades)
    assert "1 of 2 runs handed in an answer." in bad
    assert "1 of 2 runs used the core dataset." in bad
    assert "1 of 1 numbers in the answers are in the scripts' output." in good
