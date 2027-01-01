"""edisearch.evalset.build stops with a clear message when its candidate files are missing."""

import pytest

from edisearch.evalset import build, candidates


def test_missing_candidate_files_name_the_command_that_writes_them(tmp_path, monkeypatch):
    monkeypatch.setattr(candidates, "OUT", tmp_path / "data" / "evalset" / "candidates.jsonl")
    monkeypatch.setattr(candidates, "REPORT", tmp_path / "data" / "evalset" / "worksheet.md")
    monkeypatch.setattr(build, "DATA", tmp_path / "data")
    monkeypatch.setattr(build, "VERDICTS", tmp_path / "data" / "evalset" / "verdicts.json")
    with pytest.raises(SystemExit) as stop:
        build.build()
    msg = str(stop.value)
    assert "data/evalset/candidates.jsonl" in msg and "data/evalset/worksheet.md" in msg
    assert "python -m edisearch.evalset.candidates" in msg
    assert not (tmp_path / "data" / "queries.jsonl").exists()
