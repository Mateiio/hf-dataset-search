"""The data baseline: which archive copy every result is computed from.

    python -m edisearch.baseline fetch [DATE]     download the baseline's files into data/ and check them
    python -m edisearch.baseline fetch --eml      also the baseline's Harvard Forest EML (data/baseline-eml/)
    python -m edisearch.baseline check [DATE]     are the files in data/ the baseline's? (exit 1 if not)
    python -m edisearch.baseline make DATE        record the files in data/ as a new baseline

DATE defaults to the newest manifest in data/baselines/.

The downloaded and derived data are not in git. Git holds one manifest per
baseline, data/baselines/<date>.json:

- files: the checksum and size of each file the code reads (BASELINE_FILES),
  which are attached to the GitHub release `baseline-<date>`;
- harvard_forest: every dataset's EML file, with its checksum and download time.
  The archive's server keeps no old versions, so the release also carries these
  files (hf-eml.tar.gz);
- edi: every package id with its revision, the checksum of its EML and its download
  time, and the packages EDI refused. EDI keeps every revision, so the EML can be
  downloaded again by id (`edisearch.acquire.pasta.read_metadata`) and checked;
- made_with: the code commit, Python, and the embedding model and Ollama version.

To update the baseline: download (notebook 06 section 1, or `python -m
hf_search.harvest` and `python -m edisearch.acquire.harvest_all`), make the
records and vectors (`--replace-baseline`, `hf_search.semantic --build`,
`edisearch.index.semantic --build`, `edisearch.index.store --pack`), run
`make DATE`, upload local/release/<DATE>/ as the release, and commit the manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from edisearch.paths import DATA, RAW, ROOT

MANIFESTS = ROOT / "data" / "baselines"
RELEASE_DIR = ROOT / "local" / "release"
REPO = os.environ.get("HF_SEARCH_REPO", "Mateiio/hf-dataset-search")
HF_EML = DATA / "eml"
HF_SOURCE = "https://harvardforest1.fas.harvard.edu/data/eml/{id}.xml"
EDI_SOURCE = "https://pasta.lternet.edu/package/metadata/eml/{scope}/{identifier}/{revision}"
EML_ARCHIVE = "hf-eml.tar.gz"
BASELINE_EML = DATA / "baseline-eml"

# The files the code reads, all in data/: name -> what it is.
BASELINE_FILES = {
    "records.json": "Harvard Forest archive: every dataset's EML, parsed (hf_search.corpus)",
    "embeddings.npy": "Harvard Forest: bge-m3 vector of each dataset, float32",
    "embedding_ids.json": "Harvard Forest: the dataset id of each vector",
    "records.jsonl.gz": "EDI research tier: every current package's EML, parsed, gzipped (edisearch.index.store)",
    "edi_embeddings.f16.npy": "EDI: bge-m3 vector of each package, float16",
    "edi_embedding_ids.json": "EDI: the package id of each vector",
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _mtime(p: Path) -> str:
    return datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")


def manifest_path(date: str | None = None) -> Path:
    if date:
        p = MANIFESTS / f"{date}.json"
        if not p.exists():
            raise SystemExit(f"No baseline manifest {p}")
        return p
    found = sorted(MANIFESTS.glob("????-??-??.json"))
    if not found:
        raise SystemExit(f"No baseline manifest in {MANIFESTS}")
    return found[-1]


def load(date: str | None = None) -> dict:
    return json.loads(manifest_path(date).read_text(encoding="utf-8"))


def release_url(m: dict, name: str) -> str:
    return f"https://github.com/{m['repository']}/releases/download/{m['release']}/{name}"


# ---------------------------------------------------------------- check

def check(date: str | None = None, verbose: bool = True) -> list[dict]:
    """One row per baseline file: ok, missing, or different (not the baseline's copy)."""
    m = load(date)
    rows = []
    for name, want in m["files"].items():
        if name == EML_ARCHIVE:
            continue
        p = DATA / name
        state = "missing" if not p.exists() else ("ok" if sha256(p) == want["sha256"] else "different")
        rows.append({"file": f"data/{name}", "state": state, "sha256": want["sha256"][:12]})
    if verbose:
        print(f"baseline {m['baseline']} ({manifest_path(date).relative_to(ROOT).as_posix()})")
        for r in rows:
            print(f"  {r['state']:9s} {r['file']}")
    return rows


# ---------------------------------------------------------------- fetch

def _download(url: str, out: Path, sha: str) -> None:
    part = out.with_name(out.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "hf-dataset-search baseline fetch"})
    with urllib.request.urlopen(req, timeout=120) as r, part.open("wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    got = sha256(part)
    if got != sha:
        part.unlink()
        raise SystemExit(f"{url}: checksum {got[:12]}, the manifest says {sha[:12]}. Nothing replaced.")
    part.replace(out)


def fetch(date: str | None = None, force: bool = False, eml: bool = False) -> int:
    """Download every baseline file that is missing. A file that is there but different
    (your own rebuild, say) is left alone unless force=True."""
    m = load(date)
    DATA.mkdir(parents=True, exist_ok=True)
    kept = []
    for r in check(date, verbose=False):
        name = r["file"].removeprefix("data/")
        if r["state"] == "ok":
            print(f"  ok           {r['file']}")
            continue
        if r["state"] == "different" and not force:
            kept.append(r["file"])
            print(f"  different    {r['file']}  (kept: not the baseline's copy; --force replaces it)")
            continue
        url = release_url(m, name)
        print(f"  downloading  {r['file']}  from {url}")
        _download(url, DATA / name, m["files"][name]["sha256"])
    if eml:
        BASELINE_EML.mkdir(parents=True, exist_ok=True)
        tgz = BASELINE_EML / f"{m['baseline']}-{EML_ARCHIVE}"
        if not (tgz.exists() and sha256(tgz) == m["files"][EML_ARCHIVE]["sha256"]):
            print(f"  downloading  {tgz.relative_to(ROOT).as_posix()}")
            _download(release_url(m, EML_ARCHIVE), tgz, m["files"][EML_ARCHIVE]["sha256"])
        out = BASELINE_EML / m["baseline"]
        with tarfile.open(tgz) as t:
            t.extractall(out, filter="data")
        print(f"  Harvard Forest EML of the baseline in {out.relative_to(ROOT).as_posix()}/")
    if kept:
        print(f"\n{len(kept)} files are not the baseline's: results will not be the baseline's.")
        return 1
    print(f"\nbaseline {m['baseline']}: every file is here and checked.")
    return 0


# ---------------------------------------------------------------- make

def _git(*args) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT).stdout.strip()


def _ollama() -> dict:
    """Ollama's version and the embedding model's digest, if Ollama is running."""
    from hf_search.paths import EMBED_MODEL, OLLAMA_HOST
    out = {"embedding_model": EMBED_MODEL}
    try:
        with urllib.request.urlopen(f"{OLLAMA_HOST}/api/version", timeout=5) as r:
            out["ollama"] = json.load(r)["version"]
        with urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=5) as r:
            for mdl in json.load(r)["models"]:
                if mdl["name"].split(":")[0] == EMBED_MODEL.split(":")[0]:
                    out["embedding_model_digest"] = mdl["digest"]
    except OSError:
        out["ollama"] = "not running when the manifest was made"
    return out


def _harvard_forest() -> dict:
    files = sorted(HF_EML.glob("hf*.xml"))
    return {"source": HF_SOURCE, "datasets": [
        {"id": p.stem, "sha256": sha256(p), "bytes": p.stat().st_size, "downloaded": _mtime(p)}
        for p in files]}


def _edi() -> dict:
    """Every listed package of every scope downloaded into data/raw/, and what EDI refused."""
    scopes, packages, refused = [], [], []
    for d in sorted(p for p in RAW.iterdir() if (p / "_current.json").exists()):
        cur = json.loads((d / "_current.json").read_text())
        status = json.loads((d / "_status.json").read_text()) if (d / "_status.json").exists() else {}
        n = 0
        for pid in cur["package_ids"]:
            p = d / f"{pid}.xml"
            if p.exists() and p.stat().st_size:
                packages.append({"package_id": pid, "scope": d.name, "sha256": sha256(p),
                                 "bytes": p.stat().st_size, "downloaded": _mtime(p)})
                n += 1
            else:
                refused.append({"package_id": pid, "reason": str(status.get(pid, "not downloaded"))})
        scopes.append({"scope": d.name, "listed": len(cur["package_ids"]), "downloaded": n,
                       "listed_at": cur.get("listed_at")})
    return {"source": EDI_SOURCE, "scopes": scopes, "refused": refused, "packages": packages}


def _write_manifest(m: dict, path: Path) -> None:
    """Readable and diffable: one dataset or package per line."""
    lines = ["{"]
    items = list(m.items())
    for i, (k, v) in enumerate(items):
        comma = "," if i < len(items) - 1 else ""
        if k in ("harvard_forest", "edi"):
            inner = []
            for j, (k2, v2) in enumerate(v.items()):
                c2 = "," if j < len(v) - 1 else ""
                if isinstance(v2, list):
                    body = ",\n".join("      " + json.dumps(x, ensure_ascii=False) for x in v2)
                    inner.append(f'    "{k2}": [\n{body}\n    ]{c2}' if v2 else f'    "{k2}": []{c2}')
                else:
                    inner.append(f'    "{k2}": {json.dumps(v2, ensure_ascii=False)}{c2}')
            lines.append(f'  "{k}": {{\n' + "\n".join(inner) + f"\n  }}{comma}")
        else:
            lines.append(f'  "{k}": ' + json.dumps(v, ensure_ascii=False, indent=2).replace("\n", "\n  ") + comma)
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def make(date: str, note: str = "") -> Path:
    """Record the files now in data/ as baseline DATE: write data/baselines/DATE.json and
    put the release files into local/release/DATE/."""
    missing = [n for n in BASELINE_FILES if not (DATA / n).exists()]
    if missing:
        raise SystemExit(f"Missing in data/: {', '.join(missing)}")
    out_dir = RELEASE_DIR / date
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, what in BASELINE_FILES.items():
        p = DATA / name
        shutil.copy2(p, out_dir / name)
        files[name] = {"sha256": sha256(p), "bytes": p.stat().st_size, "what": what}
    tgz = out_dir / EML_ARCHIVE
    with tarfile.open(tgz, "w:gz") as t:
        for p in sorted(HF_EML.glob("hf*.xml")):
            t.add(p, arcname=p.name)
    files[EML_ARCHIVE] = {"sha256": sha256(tgz), "bytes": tgz.stat().st_size,
                          "what": "Harvard Forest: the EML files the records were parsed from"}
    dirty = bool(_git("status", "--porcelain", "--untracked-files=no", "--", "*.py"))   # code only
    m = {"baseline": date, "note": note, "repository": REPO, "release": f"baseline-{date}",
         "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "made_with": {"code_commit": _git("rev-parse", "--short", "HEAD") + (" + uncommitted changes" if dirty else ""),
                       "python": platform.python_version(), **_ollama()},
         "files": files, "harvard_forest": _harvard_forest(), "edi": _edi()}
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    path = MANIFESTS / f"{date}.json"
    _write_manifest(m, path)
    json.loads(path.read_text(encoding="utf-8"))        # it must still be valid JSON
    hf, edi = m["harvard_forest"], m["edi"]
    print(f"wrote {path.relative_to(ROOT).as_posix()}: {len(hf['datasets'])} Harvard Forest EML files, "
          f"{len(edi['packages'])} EDI packages in {len(edi['scopes'])} scopes, {len(edi['refused'])} refused")
    print(f"release files in {out_dir.relative_to(ROOT).as_posix()}/ ({len(files)} files, "
          f"{sum(f['bytes'] for f in files.values()) / 1e6:.0f} MB). Upload them as release {m['release']}.")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="download the baseline's files into data/")
    f.add_argument("date", nargs="?")
    f.add_argument("--force", action="store_true", help="also replace files that differ from the baseline")
    f.add_argument("--eml", action="store_true", help="also the Harvard Forest EML, into data/baseline-eml/")
    c = sub.add_parser("check", help="are the files in data/ the baseline's?")
    c.add_argument("date", nargs="?")
    k = sub.add_parser("make", help="record the files in data/ as a new baseline")
    k.add_argument("date")
    k.add_argument("--note", default="")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return fetch(a.date, a.force, a.eml)
    if a.cmd == "check":
        return 0 if all(r["state"] == "ok" for r in check(a.date)) else 1
    make(a.date, a.note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
