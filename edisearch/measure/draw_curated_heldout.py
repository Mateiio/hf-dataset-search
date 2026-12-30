"""Draw the 40 datasets of the curated held-out set, at random, from the data baseline.

    python -m edisearch.measure.draw_curated_heldout     writes local/heldout-curated/datasets.md and datasets.json

The questions for these datasets are written by the author and kept out of git, and out
of all search tuning, until a single run (data/testset_curated_heldout.md).

Rules, fixed before the first run (27 December 2026):

- pool: every package of the newest data baseline (data/records.jsonl.gz, checked
  against data/baselines/<date>.json), one per dataset series;
- excluded: every series that is a target of any of the 186 questions already used
  (the curated 26 and the 160 AI-written ones), so none of these datasets has been seen;
- excluded: packages whose abstract is shorter than 200 characters, too little
  metadata to write a question from;
- 20 Harvard Forest packages (scope knb-lter-hfr) and 20 from the other scopes,
  at most 2 per scope;
- order: the pool sorted by package id, shuffled with random.Random(SEED); the first
  ones that satisfy the rules are taken.

Same baseline and same seed give the same 40 datasets.
"""

from __future__ import annotations

import json
import random
import sys

from hf_search.settings import (CURATED_HELDOUT_MIN_ABSTRACT as MIN_ABSTRACT, CURATED_HELDOUT_N_HF as N_HF,
                                CURATED_HELDOUT_N_OTHER as N_OTHER, CURATED_HELDOUT_PER_SCOPE as PER_SCOPE,
                                CURATED_HELDOUT_SEED as SEED)
from edisearch import baseline
from edisearch.index import store
from edisearch.measure import portal, testset
from edisearch.paths import ROOT

OUT = ROOT / "local" / "heldout-curated"


def used_series() -> set[str]:
    used = {testset.series(t) for q in portal.queries() for t in q["targets"]}
    for which in testset.SETS:
        used |= {testset.series(q["dataset"]) for q in testset.load_questions(which)}
    return used


def edi_link(pid: str) -> str:
    scope, ident, rev = pid.split(".")
    return f"https://portal.edirepository.org/nis/mapbrowse?scope={scope}&identifier={ident}&revision={rev}"


def hf_link(pid: str) -> str:
    return ("https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html"
            f"?id=HF{int(pid.split('.')[1]):03d}")


def select() -> tuple[list, dict]:
    if not all(r["state"] == "ok" for r in baseline.check(verbose=False)):
        raise SystemExit("data/ is not the baseline's: run python -m edisearch.baseline check")
    m = baseline.load()
    used = used_series()
    records = sorted(store.load_records(), key=lambda r: r.id)
    pool = [r for r in records if testset.series(r.id) not in used
            and len(" ".join(r.abstract.split())) >= MIN_ABSTRACT]
    random.Random(SEED).shuffle(pool)
    hf, other, per_scope = [], [], {}
    for r in pool:
        scope = r.id.split(".")[0]
        if scope == "knb-lter-hfr":
            if len(hf) < N_HF:
                hf.append(r)
        elif len(other) < N_OTHER and per_scope.get(scope, 0) < PER_SCOPE:
            other.append(r)
            per_scope[scope] = per_scope.get(scope, 0) + 1
        if len(hf) == N_HF and len(other) == N_OTHER:
            break
    info = {"baseline": m["baseline"], "manifest_sha256": baseline.sha256(baseline.manifest_path()),
            "seed": SEED, "packages": len(records), "series_excluded": len(used), "pool": len(pool)}
    return hf + other, info


def sheet(chosen: list, info: dict) -> str:
    out = ["# Curated held-out set: the 40 datasets", "",
           f"Drawn by `python -m edisearch.measure.draw_curated_heldout` (seed {info['seed']}) from data baseline "
           f"{info['baseline']} ({info['packages']:,} packages; {info['series_excluded']} dataset series "
           f"excluded because the 186 earlier questions target them; {info['pool']:,} packages in the pool). "
           "Numbers 1–20 are Harvard Forest, 21–40 other EDI sites.", "",
           "For each dataset write two questions: one in the dataset's metadata terms, and one paraphrased "
           "(plain language, no title words, site names, acronyms or Latin names; word overlap with the "
           "title, abstract and keywords at most 0.50).", ""]
    for i, r in enumerate(chosen, 1):
        hf = r.id.startswith("knb-lter-hfr.")
        t = r.temporal or {}
        links = f"[EDI]({edi_link(r.id)})" + (f" · [Harvard Forest archive]({hf_link(r.id)})" if hf else "")
        out += [f"## {i}. {r.title}", "",
                f"- **Package:** `{r.id}` (series `{testset.series(r.id)}`) · {links}",
                f"- **Years:** {t.get('begin', '?')}–{t.get('end', '?')}",
                f"- **Keywords:** {', '.join(r.keywords) or '(none)'}"]
        places = "; ".join(g.get("description", "") for g in r.geographic if g.get("description"))
        if places:
            out.append(f"- **Place:** {places[:400]}")
        out += ["", "**Abstract.** " + " ".join(r.abstract.split()), ""]
        if r.tables:
            out.append("**Tables:**")
            for tb in r.tables[:6]:
                cols = ", ".join(a.name for a in tb.attributes[:15])
                more = f" (+{len(tb.attributes) - 15} more)" if len(tb.attributes) > 15 else ""
                out.append(f"- `{tb.filename}`: {tb.description or '(no description)'}. Columns: {cols}{more}")
            if len(r.tables) > 6:
                out.append(f"- (+{len(r.tables) - 6} more tables)")
            out.append("")
        out += ["**Question in metadata terms:** ", "", "**Paraphrased question:** ", "", "---", ""]
    return "\n".join(out)


def main() -> int:
    chosen, info = select()
    if len(chosen) != N_HF + N_OTHER:
        raise SystemExit(f"only {len(chosen)} datasets satisfy the rules")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "datasets.md").write_text(sheet(chosen, info), encoding="utf-8")
    (OUT / "datasets.json").write_text(json.dumps(
        {**info, "datasets": [r.id for r in chosen]}, indent=2) + "\n", encoding="utf-8")
    scopes = {}
    for r in chosen:
        scopes[r.id.split(".")[0]] = scopes.get(r.id.split(".")[0], 0) + 1
    print(f"40 datasets from {len(scopes)} scopes ({scopes.get('knb-lter-hfr', 0)} Harvard Forest); "
          f"pool {info['pool']:,}, {info['series_excluded']} series excluded. Wrote datasets.md and datasets.json in local/heldout-curated/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
