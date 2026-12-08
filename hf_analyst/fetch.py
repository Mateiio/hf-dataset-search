"""Download Harvard Forest data tables, once, into a local cache.

The archive serves every table at a predictable address, which its own EML
files list: hf001's daily table is

    https://harvardforest.fas.harvard.edu/data/p00/hf001/hf001-06-daily-m.csv

where `p00` is the dataset number divided by ten (hf018 -> p01, hf206 -> p20).
`harvardforest.fas...` redirects to `harvardforest1.fas...`, so that host is
asked first. All Harvard Forest data is CC0.

Only tables named in `data/records.json` can be fetched, so a model cannot
point this at an arbitrary URL or path. Polite like `hf_search.harvest`:
cached, one request at a time, at most two per second.
"""

from __future__ import annotations

import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from hf_analyst.config import CACHE, MAX_DOWNLOAD_MB
from hf_search import corpus

HOSTS = ("https://harvardforest1.fas.harvard.edu",
         "https://harvardforest.fas.harvard.edu")
UA = ("hf-dataset-search/1.0 (answer agent; one table per request; "
      "contact via harvardforest.fas.harvard.edu)")
THROTTLE_S = 0.5
_ID = re.compile(r"hf0*(\d{1,3})")
_last_request = 0.0


class FetchError(RuntimeError):
    pass


def normalize_id(dataset_id: str) -> str:
    """'HF1', 'hf001' and ' hf001 ' all become 'hf001'."""
    m = _ID.fullmatch((dataset_id or "").strip().lower())
    if not m:
        raise FetchError(f"{dataset_id!r} is not a Harvard Forest dataset id "
                         "(they look like hf001)")
    return f"hf{int(m.group(1)):03d}"


def records() -> dict:
    return {r.id: r for r in corpus.load()}


_TABLE_NAME = re.compile(r"hf\d{3}-[A-Za-z0-9_.\-]+")


def tables_named_in(texts) -> list[tuple[str, str]]:
    """(dataset, file) for every archive table whose file name appears in the
    texts. Scripts can read any table already in the cache, including ones an
    earlier run downloaded, so this is how a run's full data needs are found."""
    known = {t.filename: r.id for r in corpus.load() for t in r.tables}
    found = set()
    for text in texts:
        for name in _TABLE_NAME.findall(text):
            name = name.rstrip(".-_")
            if name in known:
                found.add((known[name], name))
    return sorted(found)


def find_table(dataset_id: str, filename: str):
    """The record and table metadata for a table the archive lists."""
    ds = normalize_id(dataset_id)
    rec = records().get(ds)
    if rec is None:
        raise FetchError(f"No dataset {ds} in the archive index.")
    for t in rec.tables:
        if t.filename == filename.strip():
            return rec, t
    names = ", ".join(t.filename for t in rec.tables)
    raise FetchError(f"{ds} has no table {filename!r}. Its tables are: {names}")


def table_url(dataset_id: str, filename: str, host: str = HOSTS[0]) -> str:
    ds = normalize_id(dataset_id)
    return f"{host}/data/p{int(ds[2:]) // 10:02d}/{ds}/{filename}"


def page_url(dataset_id: str) -> str:
    """The dataset's page on the Harvard Forest website."""
    return ("https://harvardforest.fas.harvard.edu/exist/apps/datasets/"
            f"showData.html?id={normalize_id(dataset_id).upper()}")


def local_path(dataset_id: str, filename: str) -> Path:
    return CACHE / normalize_id(dataset_id) / filename


def _throttle() -> None:
    global _last_request
    wait = THROTTLE_S - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    _last_request = time.monotonic()


def to_utf8(path: Path) -> bool:
    """Re-save a table that is not UTF-8 as UTF-8, so that a plain
    pd.read_csv() in a model's script can read it. Some Harvard Forest tables
    are Windows-1252 (hf453 has a 0x96 dash). The text stays the same; only
    the bytes that encode it change. Returns True if the file was re-saved.
    Only .csv and .txt tables are touched."""
    if Path(path.name.removesuffix(".part")).suffix.lower() not in (".csv", ".txt"):
        return False
    raw = path.read_bytes()
    try:
        raw.decode("utf-8")
        return False
    except UnicodeDecodeError:
        pass
    try:
        text = raw.decode("cp1252")
    except UnicodeDecodeError:           # 5 bytes cp1252 leaves undefined
        text = raw.decode("latin-1")
    path.write_bytes(text.encode("utf-8"))
    return True


def sha256(path: Path) -> str:
    """The table's SHA-256 checksum, so a later run can tell if the archive changed it."""
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def fetch(dataset_id: str, filename: str, max_mb: float = MAX_DOWNLOAD_MB) -> Path:
    """Path to the cached table, downloading it first if needed."""
    rec, table = find_table(dataset_id, filename)
    dest = local_path(rec.id, table.filename)
    if dest.exists() and dest.stat().st_size > 0:
        to_utf8(dest)                    # also fixes tables cached before this check
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    problems = []
    for host in HOSTS:
        url = table_url(rec.id, table.filename, host)
        _throttle()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(part, "wb") as f:
                total = 0
                first = True
                while chunk := r.read(1 << 20):
                    if first and chunk.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
                        raise FetchError(f"{url} returned a web page, not a data table")
                    first = False
                    total += len(chunk)
                    if total > max_mb * 1e6:
                        raise FetchError(
                            f"{table.filename} is larger than {max_mb:.0f} MB. Use a "
                            "smaller table from the same dataset (daily or annual "
                            "instead of 15-minute), or raise ANSWER_MAX_MB.")
                    f.write(chunk)
            if total == 0:
                raise FetchError(f"{url} returned an empty file")
            to_utf8(part)
            part.replace(dest)
            return dest
        except urllib.error.HTTPError as e:
            problems.append(f"HTTP {e.code} from {url}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            problems.append(f"{url}: {getattr(e, 'reason', e)}")
        finally:
            if part.exists():
                part.unlink()
    raise FetchError(f"Could not download {table.filename}: " + "; ".join(problems))
