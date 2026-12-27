"""Offline tests for the data baseline (edisearch/baseline.py): the release is a local folder."""

import json

import pytest

from edisearch import baseline


@pytest.fixture
def release(tmp_path, monkeypatch):
    """A one-file baseline: its manifest, its release folder, and an empty data folder."""
    rel, data, manifests = tmp_path / "release", tmp_path / "data", tmp_path / "baselines"
    for d in (rel, data, manifests):
        d.mkdir()
    (rel / "records.json").write_text('[{"id": "hf001"}]', encoding="utf-8")
    m = {"baseline": "2099-01-01", "repository": "x/y", "release": "baseline-2099-01-01",
         "files": {"records.json": {"sha256": baseline.sha256(rel / "records.json"), "bytes": 17}}}
    (manifests / "2099-01-01.json").write_text(json.dumps(m), encoding="utf-8")
    monkeypatch.setattr(baseline, "MANIFESTS", manifests)
    monkeypatch.setattr(baseline, "DATA", data)
    monkeypatch.setattr(baseline, "release_url", lambda m, name: (rel / name).as_uri())
    return rel, data


def test_fetch_downloads_what_is_missing_and_checks_it(release):
    rel, data = release
    assert [r["state"] for r in baseline.check(verbose=False)] == ["missing"]
    assert baseline.fetch() == 0
    assert (data / "records.json").read_bytes() == (rel / "records.json").read_bytes()
    assert [r["state"] for r in baseline.check(verbose=False)] == ["ok"]


def test_fetch_keeps_a_different_local_file_unless_forced(release):
    rel, data = release
    (data / "records.json").write_text("my own rebuild", encoding="utf-8")
    assert baseline.fetch() == 1
    assert (data / "records.json").read_text(encoding="utf-8") == "my own rebuild"
    assert baseline.fetch(force=True) == 0
    assert [r["state"] for r in baseline.check(verbose=False)] == ["ok"]


def test_a_download_with_the_wrong_checksum_replaces_nothing(release):
    rel, data = release
    (rel / "records.json").write_text("corrupted", encoding="utf-8")
    with pytest.raises(SystemExit, match="checksum"):
        baseline.fetch()
    assert not (data / "records.json").exists()
    assert not list(data.glob("*.part"))


def test_fetch_unpacks_the_data_tables_and_checks_each(release, monkeypatch):
    rel, data = release
    src = rel / "tables-src" / "hf001"
    src.mkdir(parents=True)
    (src / "hf001-06-daily-m.csv").write_text("date,airt\n2001-01-01,-3.2\n", encoding="utf-8")
    baseline._deterministic_tgz(rel / baseline.TABLES_ARCHIVE, rel / "tables-src")
    m = baseline.load()
    m["files"][baseline.TABLES_ARCHIVE] = {"sha256": baseline.sha256(rel / baseline.TABLES_ARCHIVE), "bytes": 1}
    m["harvard_forest_tables"] = {"tables": [{"dataset": "hf001", "file": "hf001-06-daily-m.csv",
                                              "sha256": baseline.sha256(src / "hf001-06-daily-m.csv")}]}
    baseline.manifest_path().write_text(json.dumps(m), encoding="utf-8")
    monkeypatch.setattr(baseline, "BASELINE_TABLES", data / "baseline-tables")
    assert [r["state"] for r in baseline.check(verbose=False)] == ["missing", "missing"]
    assert baseline.fetch() == 0
    assert (baseline.tables_dir() / "hf001" / "hf001-06-daily-m.csv").exists()
    assert [r["state"] for r in baseline.check(verbose=False)] == ["ok", "ok"]
    first = (rel / baseline.TABLES_ARCHIVE).read_bytes()
    baseline._deterministic_tgz(rel / "again.tar.gz", rel / "tables-src")
    assert (rel / "again.tar.gz").read_bytes() == first          # the archive is reproducible


def test_the_committed_manifest_is_complete():
    m = baseline.load()
    extra = {baseline.EML_ARCHIVE} | ({baseline.TABLES_ARCHIVE} if "harvard_forest_tables" in m else set())
    assert set(m["files"]) == set(baseline.BASELINE_FILES) | extra
    assert all(len(f["sha256"]) == 64 for f in m["files"].values())
    pids = [p["package_id"] for p in m["edi"]["packages"]]
    assert len(pids) == len(set(pids)) and all(len(p["sha256"]) == 64 for p in m["edi"]["packages"])
    assert len(m["harvard_forest"]["datasets"]) == len({d["id"] for d in m["harvard_forest"]["datasets"]})
    tables = m.get("harvard_forest_tables", {}).get("tables", [])
    assert len(tables) == len({(t["dataset"], t["file"]) for t in tables})
    assert all(len(t["sha256"]) == 64 and t["downloaded"] for t in tables)


def test_an_unpublished_release_names_the_rebuild_commands(release, monkeypatch, capsys):
    import urllib.error

    def not_published(url, out, sha):
        raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
    monkeypatch.setattr(baseline, "_download", not_published)
    assert baseline.fetch() == 2
    out = capsys.readouterr().out
    assert "no published release yet" in out and "python -m edisearch.acquire.harvest_all" in out
