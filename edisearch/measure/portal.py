"""Head-to-head: EDI's own search vs every engine here, on every query with a known target.

    python -m edisearch.measure.portal --check     re-ask the 8 saved queries; do the EDI ranks still match?
    python -m edisearch.measure.portal             the full comparison -> data/portal_compare.json, reports/portal-comparison.md
    python -m edisearch.measure.portal --report    rewrite the report from the saved data/portal_compare.json

Queries written by people:
- the 8 queries of findings section 4 (data/edi_vs_ours.json)
- the 17 hand-written Harvard Forest queries (hf_search/benchmark.py, NATURAL and PARAPHRASE)
- every judged citation sentence (data/queries.jsonl + data/qrels.jsonl)
The set grows by itself as more citation sentences are judged.

Queries written by an AI, reported as their own kinds, never mixed with the above:
- 40 random EDI datasets, each asked for in its own words and in different words
  (data/testset_ai.jsonl; see edisearch.measure.testset)
- 40 other random EDI datasets, the same way, written after the hybrid weight was
  tuned on the first 40 (data/testset_heldout.jsonl): the held-out check

For each query the rank of the target dataset (any revision; first match of
several targets) is recorded for EDI's search and for each engine here, down
to depth 100. Per engine: hits in the top 10, recall@5, mean reciprocal rank,
and a paired count against EDI (wins, ties, losses) with a two-sided exact sign
test. Fewer than ~30 queries supports no claim either way; the report says so.

EDI's side calls PASTA's Solr search (the index behind the EDI portal) with
PORTAL_PARAMS, through the authenticated client in edisearch.acquire.pasta:
EDI refuses anonymous API calls since 2026-07-30, so an EDI access key is
needed (see that module for where the key file goes). The portal page may add its own settings, so --check first
re-asks the 8 queries whose portal ranks were recorded by hand and reports how
many still match.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date

from edisearch.acquire import pasta
from edisearch.index import store
from edisearch.paths import REPORTS, ROOT

DATA = ROOT / "data"
OUT_JSON = DATA / "portal_compare.json"
RESULTS = DATA / "results"               # committed: data/results/<baseline>/portal_compare.json
OUT_MD = REPORTS / "portal-comparison.md"
PORTAL_PARAMS = {"defType": "edismax", "fl": "packageid", "sort": "score,desc", "rows": 100}
DEPTH = 100
_PKG = re.compile(r"<packageid>([^<]+)</packageid>")
_NUM = re.compile(r"numFound=['\"](\d+)['\"]")


def series(pid: str) -> str:
    """knb-lter-hfr.206.39 -> knb-lter-hfr.206 (any revision counts)."""
    parts = pid.split(".")
    return ".".join(parts[:-1]) if len(parts) >= 3 and parts[-1].isdigit() else pid


def queries() -> list[dict]:
    """Every query with a known target, deduplicated by text. Targets are series ids."""
    from hf_search.benchmark import NATURAL, PARAPHRASE
    from edisearch.measure.reproduce import edi_targets
    out: dict[str, dict] = {}

    def add(text, targets, source):
        if text not in out and targets:
            out[text] = {"query": text, "targets": sorted(targets), "source": source}

    saved = json.loads((DATA / "edi_vs_ours.json").read_text(encoding="utf-8"))
    for q in saved:
        add(q["query"], {series(q["target"]) if q["target"].count(".") >= 2 else q["target"]},
            "findings section 4")
    to_edi = edi_targets(store.load_records(scope="knb-lter-hfr"))
    for family, qs in (("hand-written natural", NATURAL), ("hand-written paraphrase", PARAPHRASE)):
        for text, want in qs:
            add(text, {series(to_edi[w]) for w in want if w in to_edi}, family)
    qrels: dict[str, set] = {}
    for line in (DATA / "qrels.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("relevance", 1) > 0:
                qrels.setdefault(r["query_id"], set()).add(r.get("series_id") or series(r["package_id"]))
    for line in (DATA / "queries.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            q = json.loads(line)
            add(q["text"], qrels.get(q["query_id"], set()), "citation sentence")
    from edisearch.measure import testset
    for q in testset.load_questions():
        add(q["own_words"], {q["dataset"]}, "ai own words")
        add(q["different_words"], {q["dataset"]}, "ai different words")
    for q in testset.load_questions("heldout"):
        add(q["own_words"], {q["dataset"]}, "ai heldout own words")
        add(q["different_words"], {q["dataset"]}, "ai heldout different words")
    return list(out.values())


def portal_ranked(text: str) -> tuple[list[str], int]:
    """EDI's ranked package ids for a query (series ids), and its hit count."""
    # Through the authenticated client: since 2026-07-30 EDI refuses every
    # anonymous PASTA call (403, "Public Access ... is not authorized").
    xml = pasta.search({**PORTAL_PARAMS, "q": text})
    m = _NUM.search(xml)
    return [series(p) for p in _PKG.findall(xml)], int(m.group(1)) if m else 0


def rank_in(ranked: list[str], targets: list[str]) -> int | None:
    for i, pid in enumerate(ranked, 1):
        if pid in targets:
            return i
    return None


def engine_ranked(method: str, text: str, records) -> list[str]:
    eng = store.get_engine(method, records)
    return [series(h.dataset) for h in eng.search(text, k=DEPTH)]


def sign_test(wins: int, losses: int) -> float:
    """Two-sided exact sign test p-value (ties dropped)."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def summarize(rows: list[dict], methods: list[str]) -> dict:
    out = {}
    for name in ["edi_portal"] + methods:
        ranks = [r["ranks"][name] for r in rows]
        entry = {
            "top10": sum(1 for x in ranks if x and x <= 10),
            "recall@5": round(sum(1 for x in ranks if x and x <= 5) / len(ranks), 3),
            "mrr": round(sum(1 / x for x in ranks if x) / len(ranks), 3),
        }
        if name != "edi_portal":
            w = t = l = 0
            for r in rows:
                a, b = r["ranks"][name] or DEPTH + 1, r["ranks"]["edi_portal"] or DEPTH + 1
                w, t, l = w + (a < b), t + (a == b), l + (a > b)
            entry.update(wins=w, ties=t, losses=l, sign_test_p=round(sign_test(w, l), 4))
        out[name] = entry
    return out


def check() -> int:
    saved = json.loads((DATA / "edi_vs_ours.json").read_text(encoding="utf-8"))
    same = 0
    for q in saved:
        ranked, hits = portal_ranked(q["query"])
        now = rank_in(ranked, [series(q["target"]) if q["target"].count(".") >= 2 else q["target"]])
        ok = now == q.get("edi_rank")
        same += ok
        print(f"{'same' if ok else 'DIFFERENT'}: saved {q.get('edi_rank')}, now {now}  {q['query'][:60]}")
    print(f"\n{same} of {len(saved)} saved EDI ranks reproduced with PORTAL_PARAMS={PORTAL_PARAMS}")
    return 0 if same == len(saved) else 1


def run(methods: list[str]) -> dict:
    records = store.load_records()
    engines = {}
    for m in methods:                       # meaning search needs Ollama with bge-m3
        try:
            engines[m] = store.get_engine(m, records)
            engines[m].search("forest soil temperature", k=5)
        except Exception as e:              # noqa: BLE001
            print(f"skipping {m}: {e}", flush=True)
            engines.pop(m, None)
    methods[:] = list(engines)
    rows = []
    for q in queries():
        ranked, hits = portal_ranked(q["query"])
        ranks = {"edi_portal": rank_in(ranked, q["targets"])}
        for m, eng in engines.items():
            ranks[m] = rank_in([series(h.dataset) for h in eng.search(q["query"], k=DEPTH)],
                               q["targets"])
        rows.append({**q, "edi_hits": hits, "ranks": ranks})
        print(f"{ranks}  {q['query'][:60]}", flush=True)
    result = {"date": date.today().isoformat(), "packages": len(records),
              "portal_params": PORTAL_PARAMS, "depth": DEPTH, "n_queries": len(rows),
              "summary": {name: summarize(group, methods)
                          for name, group in author_groups(rows)},
              "rows": rows}
    OUT_JSON.write_text(json.dumps(result, indent=1), encoding="utf-8")
    _write_md(result, methods)
    return result


def recorded_path() -> Path:
    """The committed comparison for the current baseline: EDI's portal changes, so
    its answers are kept with the baseline they were measured on."""
    from edisearch import baseline
    return RESULTS / baseline.load()["baseline"] / "portal_compare.json"


def load(refresh: bool = False) -> dict:
    """Your own saved run (data/portal_compare.json), else the committed record of the
    current baseline, if it covers every current question and the current corpus;
    otherwise a new run (needs the EDI key and Ollama; about 10 minutes)."""
    if not refresh:
        want, n = {q["query"] for q in queries()}, len(store.load_records())
        for p in (OUT_JSON, recorded_path()):
            if p.exists():
                res = json.loads(p.read_text(encoding="utf-8"))
                if {r["query"] for r in res["rows"]} == want and res.get("packages") == n:
                    return res
    return run(list(store.MODES))


def verdict(higher: int, lower: int) -> str:
    """The words used in the paper for a paired comparison with EDI."""
    p = sign_test(higher, lower)
    if p > 0.10:
        return "no clear difference"
    side = "better" if higher > lower else "worse"
    return f"{side} than EDI" if p <= 0.05 else f"probably {side}"


def table(res: dict) -> list[dict]:
    """One row per group of questions and search: found in the top 5, and
    questions ranked higher / lower / the same as EDI ranked them."""
    methods = [m for m in res["rows"][0]["ranks"] if m != "edi_portal"]
    out = []
    for name, group in author_groups(res["rows"]):
        edi = [r["ranks"]["edi_portal"] or DEPTH + 1 for r in group]
        out.append({"group": name, "n": len(group), "search": "EDI portal",
                    "found": sum(x <= 5 for x in edi)})
        for m in methods:
            ours = [r["ranks"][m] or DEPTH + 1 for r in group]
            up = sum(a < b for a, b in zip(ours, edi))
            dn = sum(a > b for a, b in zip(ours, edi))
            out.append({"group": name, "n": len(group), "search": m,
                        "found": sum(x <= 5 for x in ours), "higher": up, "lower": dn,
                        "same": len(group) - up - dn, "p": round(sign_test(up, dn), 4),
                        "verdict": verdict(up, dn)})
    return out


SOURCE_LABELS = {
    "hand-written natural": "Harvard Forest, in the datasets' own words",
    "hand-written paraphrase": "Harvard Forest, in different words",
    "findings section 4": "Other EDI datasets (findings section 4: 4 keyword queries, 2 paper sentences)",
    "citation sentence": "Sentences from papers citing a dataset",
    "ai own words": "40 random EDI datasets, in their own words (AI-written)",
    "ai different words": "40 random EDI datasets, in different words (AI-written)",
    "ai heldout own words": "40 held-out EDI datasets, in their own words (AI-written)",
    "ai heldout different words": "40 held-out EDI datasets, in different words (AI-written)",
}


def by_source(rows: list[dict], names: list[str]) -> list[tuple[str, int, list[int]]]:
    """(kind of query, how many, targets in the top 5 per search), in SOURCE_LABELS order."""
    from hf_search.benchmark import NATURAL, PARAPHRASE
    # A query in the Harvard Forest benchmark counts by its wording, wherever it was
    # first added from: two of the findings-section-4 queries are benchmark paraphrases.
    family = {t: "hand-written natural" for t, _ in NATURAL}
    family |= {t: "hand-written paraphrase" for t, _ in PARAPHRASE}
    kind = {r["query"]: family.get(r["query"], r["source"]) for r in rows}
    order = list(SOURCE_LABELS) + sorted(set(kind.values()) - set(SOURCE_LABELS))
    out = []
    for source in order:
        group = [r for r in rows if kind[r["query"]] == source]
        if group:
            out.append((source, len(group),
                        [sum(1 for r in group if (r["ranks"].get(n) or DEPTH + 1) <= 5)
                         for n in names]))
    return out


def author_groups(rows: list[dict]) -> list[tuple[str, list[dict]]]:
    """The headline groups: questions written by people, and each AI-written kind.
    AI-written questions are never mixed with the others."""
    people = [r for r in rows if not r["source"].startswith("ai ")]
    out = [("Questions written by people", people)]
    for source in ("ai different words", "ai own words",
                   "ai heldout different words", "ai heldout own words"):
        group = [r for r in rows if r["source"] == source]
        if group:
            out.append((SOURCE_LABELS[source], group))
    return [(name, group) for name, group in out if group]


def _write_md(res: dict, methods: list[str]) -> None:
    rows = res["rows"]
    lines = [f"# EDI's search vs the engines here ({res['date']})", "",
             f"Written by `python -m edisearch.measure.portal`. {res['n_queries']} queries, "
             f"each with a known target, over {res['packages']:,} packages; ranks to depth "
             f"{res['depth']}. Raw ranks: `data/portal_compare.json`.", "",
             "Recall@5: share of queries with the target in the top 5. MRR: mean of "
             "1/rank (0 when not found). Wins, ties, losses: per query, against EDI's rank.", ""]
    for name, group in author_groups(rows):
        s = summarize(group, methods)
        lines += [f"## {name} ({len(group)})", "",
                  "| Search | Top 10 | Recall@5 | MRR | Wins vs EDI | Ties | Losses | Sign test p |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for m in ["edi_portal"] + methods:
            e = s[m]
            lines.append(f"| {m} | {e['top10']} | {e['recall@5']} | {e['mrr']} | "
                         f"{e.get('wins', '')} | {e.get('ties', '')} | {e.get('losses', '')} | "
                         f"{e.get('sign_test_p', '')} |")
        lines.append("")
    lines += ["A sign test p below 0.05 would suggest a real difference; with fewer "
              "than about 30 queries, no number supports a claim either way.",
              "", "## By kind of question", "",
              "Targets found in the top 5, out of the queries of each kind.", "",
              "| Kind of question | Queries | " + " | ".join(["edi_portal"] + methods) + " |",
              "|---|---:|" + "---:|" * (len(methods) + 1)]
    for source, n, counts in by_source(rows, ["edi_portal"] + methods):
        lines.append(f"| {SOURCE_LABELS.get(source, source)} | {n} | "
                     + " | ".join(str(c) for c in counts) + " |")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="re-ask the 8 saved queries only")
    ap.add_argument("--methods", default=",".join(store.MODES))
    ap.add_argument("--report", action="store_true",
                    help="rewrite the report from the saved data/portal_compare.json; no queries")
    a = ap.parse_args(argv)
    if a.report:
        res = json.loads(OUT_JSON.read_text(encoding="utf-8"))
        _write_md(res, [m for m in res["rows"][0]["ranks"] if m != "edi_portal"])
        return 0
    if a.check:
        return check()
    run([m for m in a.methods.split(",") if m])
    return 0


if __name__ == "__main__":
    sys.exit(main())
