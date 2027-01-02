"""The datasets EDI lists but whose metadata cannot be read, and whether EDI's search ranks them above a target.

    python -m edisearch.measure.unreadable      asks PASTA+ about each, then sends the 186 questions to EDI's search

The baseline manifest (data/baselines/2026-12-27.json, "refused") lists the packages whose EML
PASTA+ refused during the download. For each, this asks PASTA+ without credentials for four
service methods (its revisions, metadata, resource metadata and access rules) and prints the
status, then searches EDI (PORTAL_PARAMS, needs the EDI key) for every question of
edisearch.measure.portal and reports where the refused datasets are ranked against the target.
EDI's live index changes, so the result holds for the date it is run; the run of 2 January 2027
is recorded in docs/unreadable-datasets.md. Nothing is written.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from edisearch.paths import DATA

MANIFEST = DATA / "baselines" / "2026-12-27.json"
PASTA = "https://pasta.lternet.edu/package"
METHODS = {"revisions": "eml/{scope}/{ident}", "metadata": "metadata/eml/{scope}/{ident}/{rev}",
           "resource metadata": "rmd/eml/{scope}/{ident}/{rev}", "access rules": "acl/eml/{scope}/{ident}/{rev}"}


def refused() -> list[str]:
    """The package ids the download was refused, from the baseline manifest."""
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return [r["package_id"] for r in m["edi"]["refused"]]


def public_status(pid: str) -> dict[str, int]:
    scope, ident, rev = pid.rsplit(".", 2)
    out = {}
    for name, path in METHODS.items():
        url = f"{PASTA}/{path.format(scope=scope, ident=ident, rev=rev)}"
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                out[name] = r.status
        except urllib.error.HTTPError as e:
            out[name] = e.code
    return out


def against_targets(ranked_series: list[str], target_rank: int | None, unreadable: set[str]) -> dict:
    """Where the unreadable datasets sit in one EDI ranking, relative to the target."""
    at = [i + 1 for i, s in enumerate(ranked_series) if s in unreadable]
    return {"ranks": at, "in_top5": any(r <= 5 for r in at),
            "above_target": target_rank is not None and any(r < target_rank for r in at)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ids = refused()
    for pid in ids:
        print(pid, public_status(pid))
    from edisearch import gateway
    from edisearch.measure import portal
    env = os.environ.get("HF_SEARCH_ENV_FILE")
    gateway.load_env(Path(env) if env else None)
    series = {portal.series(p) for p in ids}
    rows = []
    for q in portal.queries():
        ranked, _ = portal.portal_ranked(q["query"])
        r = against_targets([portal.series(x) for x in ranked], portal.rank_in(ranked, q["targets"]), series)
        if r["ranks"]:
            rows.append((q["query"], r, portal.rank_in(ranked, q["targets"])))
    print(f"{len(rows)} questions rank an unreadable dataset in EDI's top 100; "
          f"in the top 5: {sum(r['in_top5'] for _, r, _ in rows)}; above the target: {sum(r['above_target'] for _, r, _ in rows)}")
    for q, r, t in rows:
        print(f"  ranks {r['ranks']}, target {t}: {q[:70]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
