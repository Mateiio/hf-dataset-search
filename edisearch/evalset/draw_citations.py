"""Take the citation set's (dataset, paper) pairs in their fixed order, and list the papers to save by hand.

    python -m edisearch.evalset.draw_citations --blocks 1     the development part and 1 test block

The rules: data/testset_citations.md, Steps 1 and 2. This module does the mechanical part:

1. links: every (dataset DOI, citing DOI) pair DataCite records for EDI
   (edisearch.evalset.candidates.load_links, cached in data/evalset/links.jsonl);
2. order: sorted, shuffled with CITATIONS_SEED, taken in that order. Each dataset DOI is
   looked up in DataCite (cached in data/evalset/datasets/) only when its pair's turn comes;
   a pair is skipped if its dataset is not in the data baseline's snapshot, if it is one of
   the 10 pairs judged in September 2026 (data/evalset/verdicts.json), if its series is a
   target of the curated held-out set (package ids only, never printed), or once its series
   has CITATIONS_PER_SERIES pairs;
3. the first CITATIONS_DEV pairs are the development part, then blocks of CITATIONS_BLOCK;
4. each paper is read by script where it can be (edisearch.evalset.fulltext.text, cached).
   A paper saved by hand as data/evalset/manual/<doi-slug>.pdf is read first. A paper the
   user cannot obtain is listed, one DOI per line, in data/citations/unavailable.txt;
5. a block is complete when every paper in it is read, marked unavailable, or is not a paper.

Writes local/citations/draw.json (the pairs taken, with their state) and
local/citations/to-download.md (the papers still to save, block by block). Prints counts only.
Prefix-stable: --blocks 3 after --blocks 1 keeps the first pairs and adds the next ones.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter
from datetime import date

from hf_search.settings import (CITATIONS_BLOCK as BLOCK, CITATIONS_DEV as DEV,
                                CITATIONS_PER_SERIES as PER_SERIES, CITATIONS_SEED as SEED)
from edisearch import net
from edisearch.evalset import candidates, fulltext
from edisearch.index import store
from edisearch.measure import draw_expansion, testset
from edisearch.paths import DATA, EVALSET, ROOT

OUT = ROOT / "local" / "citations"
UNAVAILABLE = DATA / "citations" / "unavailable.txt"
VERDICTS = EVALSET / "verdicts.json"
NOT_PAPERS = ("not-a-paper", "non-doi")
DOI_CHECKS = EVALSET / "doi_checks.json"   # cache: citing DOI -> resolves at doi.org


def key(link: dict) -> str:
    return f"{link['dataset_doi']}|{link['citing_doi']}"


def judged_pairs() -> set[str]:
    return set(json.loads(VERDICTS.read_text(encoding="utf-8"))) if VERDICTS.exists() else set()


def unavailable() -> set[str]:
    if not UNAVAILABLE.exists():
        return set()
    return {l.strip().lower() for l in UNAVAILABLE.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")}


def order(links: list[dict], seed: int = SEED) -> list[dict]:
    rows = sorted(links, key=lambda r: (r["dataset_doi"], r["citing_doi"]))
    random.Random(seed).shuffle(rows)
    return rows


def lookup(doi: str) -> dict:
    """DataCite's record of a dataset DOI (cached). A DOI DataCite does not know, such as a
    link whose DOI has text glued to its end, is cached as having no package."""
    try:
        return candidates.dataset(doi)
    except RuntimeError as e:
        if "HTTP 404" not in str(e):
            raise
        d = {"doi": doi, "package_id": None, "error": "not found in DataCite"}
        candidates.DATASETS.mkdir(parents=True, exist_ok=True)
        (candidates.DATASETS / f"{fulltext.slug(doi)}.json").write_text(json.dumps(d), encoding="utf-8")
        return d


def _norm(text: str) -> str:
    """Lowercase words only: punctuation and stand-alone numbers dropped (a manuscript's
    margin line numbers fall inside its title)."""
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", text.lower()).split() if not w.isdigit())


def first_pages(path, n: int = 2) -> str:
    """The text of a PDF's first n pages ('' if it can't be read)."""
    try:
        from pypdf import PdfReader
        return " ".join((pg.extract_text() or "") for pg in PdfReader(str(path)).pages[:n])
    except Exception:  # noqa: BLE001 (a broken or non-PDF file)
        return ""


def match_saved(papers: dict[str, str], read=first_pages) -> list[tuple[str, str]]:
    """Rename papers saved under any name to the name the draw looks for, and remove copies.
    papers: {citing DOI: title} of every paper taken. A file in the manual folder that no
    paper is found under is matched by its first two pages: the one listed DOI printed
    there, else the one listed title. If that paper has no file yet, the file is renamed
    to its name; if it has one, the file is a second copy and is removed.
    Returns (old name, new name, or "" for a removed copy) per file."""
    manual = fulltext.MANUAL
    if not manual.exists():
        return []
    claimed = {f.name for doi in papers for f in [fulltext.manual_file(doi)] if f}
    renames = []
    for f in sorted(manual.glob("*.pdf")):
        if f.name in claimed:
            continue
        text = read(f)
        low, norm = text.lower(), _norm(text)
        hits = [d for d in papers if d.lower() in low]
        if len(hits) != 1:
            hits = [d for d in papers if papers[d] and len(_norm(papers[d])) > 20
                    and _norm(papers[d]) in norm]
        if len(hits) != 1:
            continue
        if fulltext.manual_file(hits[0]) is None:
            new = manual / f"{fulltext.slug(hits[0])}.pdf"
            f.rename(new)
            renames.append((f.name, new.name))
        else:
            f.unlink()
            renames.append((f.name, ""))
    return renames


def take(links: list[dict], n: int, series_of, snapshot: set[str], excluded_pairs: set[str],
         excluded_series: set[str], per_series: int = PER_SERIES) -> tuple[list[dict], Counter]:
    """The first n pairs of the order that pass the rules, and why the others were skipped.
    series_of(dataset_doi) gives the dataset's series, or None if DataCite names no package."""
    taken, per, skipped = [], Counter(), Counter()
    for link in order(links):
        if key(link) in excluded_pairs:
            skipped["judged in September 2026"] += 1
            continue
        s = series_of(link["dataset_doi"])
        if s is None:
            skipped["no EDI package for the DOI"] += 1
        elif s not in snapshot:
            skipped["dataset not in the snapshot"] += 1
        elif s in excluded_series:
            skipped["curated held-out dataset"] += 1
        elif per[s] >= per_series:
            skipped[f"series already has {per_series} pairs"] += 1
        else:
            per[s] += 1
            taken.append({**link, "series": s})
            if len(taken) == n:
                break
    return taken, skipped


def part(i: int) -> str:
    """'dev' for the first DEV pairs taken (from 0), then 'block 1', 'block 2', ..."""
    return "dev" if i < DEV else f"block {(i - DEV) // BLOCK + 1}"


def resolves(doi: str) -> bool:
    """Whether doi.org knows the DOI (its handle API; cached). A link whose citing DOI
    does not resolve, such as a truncated one, can't be tied to any paper."""
    cache = json.loads(DOI_CHECKS.read_text(encoding="utf-8")) if DOI_CHECKS.exists() else {}
    if doi not in cache:
        code, _, _ = net.get(f"https://doi.org/api/handles/{doi}")
        if code not in (200, 404):
            return True                     # no answer: assume it resolves, ask again next run
        cache[doi] = code == 200
        DOI_CHECKS.write_text(json.dumps(cache, indent=1, sort_keys=True), encoding="utf-8")
    return cache[doi]


def state(meta: dict, doi: str, gone: set[str], title: str = "x", check=resolves) -> str:
    if meta.get("route"):
        return "read"
    if meta.get("outcome") in NOT_PAPERS:
        return "not a paper"
    if not title and not check(doi):
        return "DOI not found"
    if doi.lower() in gone:
        return "unavailable"
    return "to save"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--blocks", type=int, default=1, help="test blocks after the development part")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    links = candidates.load_links()
    links_sha = hashlib.sha256(candidates.LINKS.read_bytes()).hexdigest()
    snapshot = {testset.series(r.id) for r in store.load_records()}
    series_cache: dict[str, str | None] = {}

    def series_of(doi: str) -> str | None:
        if doi not in series_cache:
            pid = lookup(doi).get("package_id")
            series_cache[doi] = testset.series(pid) if pid else None
        return series_cache[doi]

    n = DEV + a.blocks * BLOCK
    taken, skipped = take(links, n, series_of, snapshot, judged_pairs(), draw_expansion.heldout_series())
    gone = unavailable()
    papers = {}
    for link in taken:
        meta = fulltext.text(link["citing_doi"])
        if meta.get("outcome") not in NOT_PAPERS:
            papers[link["citing_doi"]] = fulltext.openalex(link["citing_doi"]).get("title") or ""
    for old, new in match_saved(papers):
        print(f"matched a saved paper by its first pages: {old} -> {new}" if new
              else f"removed a second copy of a saved paper: {old}")
    rows = []
    for i, link in enumerate(taken):
        meta = fulltext.text(link["citing_doi"])
        oa = fulltext.openalex(link["citing_doi"]) if not meta.get("route") else {}
        rows.append({**link, "part": part(i),
                     "state": state(meta, link["citing_doi"], gone, oa.get("title") if oa else "x"),
                     "outcome": meta.get("outcome"),
                     "paper": {k: oa.get(k) for k in ("title", "journal", "year")}})
        print(f"\r{i + 1}/{len(taken)} papers tried", end="", flush=True)
    print()
    OUT.mkdir(parents=True, exist_ok=True)
    info = {"date": date.today().isoformat(), "links": len(links), "links_sha256": links_sha,
            "seed": SEED, "per_series": PER_SERIES, "dev": DEV, "block": BLOCK,
            "skipped": dict(skipped), "pairs": rows}
    (OUT / "draw.json").write_text(json.dumps(info, indent=1), encoding="utf-8")

    parts = list(dict.fromkeys(r["part"] for r in rows))
    lines = ["# Papers to save by hand, citation set", "",
             f"Save each PDF from a browser into {(EVALSET / 'manual').as_posix()}/ under any name: the next run matches it by the DOI or title on its first pages and renames it. "
             f"If a paper can't be obtained, add its DOI as one line to {UNAVAILABLE.as_posix()}. "
             "Then run the draw again; a block is complete when nothing in it is left to save.", ""]
    print(f"{len(links):,} links; {len(taken)} pairs taken; skipped: "
          + ", ".join(f"{k} {v}" for k, v in skipped.most_common()))
    for p in parts:
        mine = [r for r in rows if r["part"] == p]
        c = Counter(r["state"] for r in mine)
        todo = [r for r in mine if r["state"] == "to save"]
        print(f"  {p}: {len(mine)} pairs; " + ", ".join(f"{k} {v}" for k, v in c.most_common())
              + ("; complete" if not todo else ""))
        lines += [f"## {p.capitalize()}: {len(todo)} to save", ""]
        seen = set()
        for r in todo:
            doi = r["citing_doi"]
            if doi in seen:
                continue
            seen.add(doi)
            pp = r["paper"]
            lines += [f"{len(seen)}. https://doi.org/{doi}",
                      f"   - {pp.get('title') or '(title unknown)'}; {pp.get('journal') or '?'}, {pp.get('year') or '?'}",
                      f"   - save as: {fulltext.slug(doi)}.pdf"]
        lines.append("")
    (OUT / "to-download.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {(OUT / 'draw.json').relative_to(ROOT).as_posix()} and "
          f"{(OUT / 'to-download.md').relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
