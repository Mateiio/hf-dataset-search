"""Does rewriting a question into dataset vocabulary help search?

    python -m edisearch.measure.rewrite --set first     the search tuning set: develop the prompt here
    python -m edisearch.measure.rewrite --set heldout   the held-out set: then measure here, once
    python -m edisearch.measure.rewrite --set people    the curated set (26 questions)

Each question is rewritten by every model in MODELS through edisearch.gateway,
at the same time; "none" keeps the question as it is, as the baseline. Each
version is searched with the engines in ENGINES in two ways: the rewrite alone,
and the question with the rewrite appended. Reported per kind of question:
targets found in the top 5, and per question whether the rank moved up or down
against the unrewritten question (sign test).

The rewrites are kept in data/rewrites/<set>.jsonl and committed, like the
AI-written test questions: a model does not give the same rewrite twice, so the
saved rewrites are the input every number here is computed from. With them in
place nothing is sent to a model (no key needed); a question without a saved
rewrite is sent only when `call_models=True`. The prompt was written while
looking only at the search tuning set; the held-out set is the test. Search ranks are
recomputed every time (they need Ollama for the query vectors) and cached in
runs/tier3/rewrite-ranks-<set>.json, which is not committed.

Notebook use: items(), rewrites(), search_ranks(), found_table(), vs_edi().
"""

from __future__ import annotations

import argparse
import json
import sys

from hf_search.settings import CLAUDE_HAIKU, CLAUDE_SONNET, FOUND_TOP
from edisearch import gateway
from edisearch.index import store
from edisearch.measure import portal, testset
from edisearch.paths import DATA, ROOT

MODELS = ["none", CLAUDE_HAIKU, CLAUDE_SONNET]   # hf_search/settings.toml, [models]
ENGINES = ["semantic", "hybrid", "hybrid-bm25"]
SETS = list(testset.SETS) + ["people"]
KINDS = ("different_words", "own_words", "people")
PROMPT_VERSION = "v1"
SYSTEM = (
    "You turn a researcher's question into a search query for an ecological data "
    "repository (EDI / LTER). Dataset records there have a technical title, keywords "
    "and an abstract written by the scientists who collected the data. Rewrite the "
    "question in the words such a record would most likely use: the measured "
    "variables, the method or instrument, the organism group, the habitat or "
    "ecosystem type, and the kind of study (survey, experiment, long-term "
    "monitoring). Keep every place, region and year the question gives. Do not "
    "invent a site name, a dataset name, or a detail the question does not imply. "
    "Answer with the query only: one line, at most 30 words, no quotes.")


def rewrites_path(which: str):
    return DATA / "rewrites" / f"{which}.jsonl"


def ranks_path(which: str):
    return ROOT / "runs" / "tier3" / f"rewrite-ranks-{which}.json"


def items(which: str) -> list[tuple[str, list[str], str]]:
    """(question, target series ids, kind) for one set of questions."""
    if which == "people":
        return [(q["query"], q["targets"], "people") for q in portal.queries()
                if not q["source"].startswith("ai ")]
    return [(q[kind], [q["dataset"]], kind) for q in testset.load_questions(which)
            for kind in ("own_words", "different_words")]


def saved(which: str) -> list[dict]:
    """Every saved rewrite of one set, as written (model, question, text, tokens...)."""
    path = rewrites_path(which)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def rewrites(which: str, questions: list[str], call_models: bool = False) -> dict:
    """{(model, question): rewrite}, from data/rewrites/<set>.jsonl; missing ones
    are asked from the models only when call_models is True."""
    have = {(r["model"], r["question"]): r["text"] for r in saved(which)
            if r["prompt"] == PROMPT_VERSION and r["ok"]}
    missing = [q for q in questions if any((m, q) not in have for m in MODELS)]
    if missing and not call_models:
        raise SystemExit(f"{len(missing)} questions of the {which} set have no saved rewrite in "
                         f"{rewrites_path(which)}; run with call_models=True (needs the Claude key)")
    if not missing:
        return have
    path = rewrites_path(which)
    path.parent.mkdir(parents=True, exist_ok=True)
    spent = {"input_tokens": 0, "output_tokens": 0}
    with path.open("a", encoding="utf-8") as f:
        for i, q in enumerate(missing, 1):
            todo = [m for m in MODELS if (m, q) not in have]
            for r in gateway.ask_many(todo, q, system=SYSTEM, text=q, max_tokens=200):
                if not r.ok:
                    raise SystemExit(f"{r.model} failed on question {i}: {r.error}")
                text = " ".join(r.text.split()).strip('"')
                have[(r.model, q)] = text
                spent["input_tokens"] += r.input_tokens or 0
                spent["output_tokens"] += r.output_tokens or 0
                f.write(json.dumps({"prompt": PROMPT_VERSION, "model": r.model, "question": q,
                                    "text": text, "ok": True, "seconds": r.seconds,
                                    "input_tokens": r.input_tokens,
                                    "output_tokens": r.output_tokens}, ensure_ascii=False) + "\n")
            print(f"rewritten {i}/{len(missing)}", flush=True)
    print(f"tokens this run: {spent}")
    return have


def versions(model: str, text: str, rw: dict) -> dict[str, str]:
    """The queries searched for one question and model: the rewrite alone, and
    (for a real model) the question with the rewrite appended."""
    if model == "none":
        return {"alone": rw[(model, text)]}
    return {"alone": rw[(model, text)], "appended": f"{text} {rw[(model, text)]}"}


def search_ranks(which: str, its: list, rw: dict, records=None, refresh: bool = False) -> dict:
    """{(model, how, engine, question): rank of the target or None}, to depth 100.
    Cached in runs/tier3/rewrite-ranks-<set>.json; refresh=True searches again."""
    path = ranks_path(which)
    if path.exists() and not refresh:
        flat = json.loads(path.read_text(encoding="utf-8"))
        ranks = {tuple(k.split("|", 3)): v for k, v in flat.items()}
        if all((m, how, e, t) in ranks for t, _, _ in its for m in MODELS
               for how in versions(m, t, rw) for e in ENGINES):
            return ranks
    records = records if records is not None else store.load_records()
    engines = {e: store.get_engine(e, records) for e in ENGINES}
    ranks = {}
    for text, target, _ in its:
        for m in MODELS:
            for how, query in versions(m, text, rw).items():
                for e, eng in engines.items():
                    ranked = [portal.series(h.dataset) for h in eng.search(query, k=portal.DEPTH)]
                    ranks[(m, how, e, text)] = portal.rank_in(ranked, target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"|".join(map(str, k)): v for k, v in ranks.items()}, indent=0),
                    encoding="utf-8")
    return ranks


def _deep(r):
    return r or portal.DEPTH + 1


def found_table(which: str, its: list, ranks: dict) -> list[dict]:
    """One row per kind of question, model, way of searching and engine: found in
    the top 5, and questions ranked higher / lower than without rewriting."""
    rows = []
    for kind in KINDS:
        group = [t for t, _, k in its if k == kind]
        if not group:
            continue
        for m in MODELS:
            for how in (["alone"] if m == "none" else ["alone", "appended"]):
                for e in ENGINES:
                    row = {"set": which, "kind": kind, "n": len(group), "rewrite": m,
                           "search with": "question" if m == "none" else how, "engine": e,
                           "found": sum(1 for t in group if _deep(ranks[(m, how, e, t)]) <= FOUND_TOP)}
                    if m != "none":
                        new = [_deep(ranks[(m, how, e, t)]) for t in group]
                        old = [_deep(ranks[("none", "alone", e, t)]) for t in group]
                        up = sum(a < b for a, b in zip(new, old))
                        dn = sum(a > b for a, b in zip(new, old))
                        row.update(higher=up, lower=dn, p=round(portal.sign_test(up, dn), 4))
                    rows.append(row)
    return rows


def vs_edi(which: str, its: list, ranks: dict, portal_rows: list[dict],
           engine: str = "hybrid-bm25", how: str = "appended") -> list[dict]:
    """Each rewriting model against EDI's portal, on the same questions: found,
    and questions ranked higher / lower than EDI ranked them."""
    edi = {r["query"]: r["ranks"]["edi_portal"] for r in portal_rows}
    rows = []
    for kind in KINDS:
        group = [t for t, _, k in its if k == kind and t in edi]
        if not group:
            continue
        for m in MODELS:
            h = "alone" if m == "none" else how
            ours = [_deep(ranks[(m, h, engine, t)]) for t in group]
            theirs = [_deep(edi[t]) for t in group]
            up = sum(a < b for a, b in zip(ours, theirs))
            dn = sum(a > b for a, b in zip(ours, theirs))
            rows.append({"set": which, "kind": kind, "n": len(group), "rewrite": m,
                         "search with": "question" if m == "none" else h, "engine": engine,
                         "found": sum(1 for x in ours if x <= FOUND_TOP),
                         "EDI found": sum(1 for x in theirs if x <= FOUND_TOP),
                         "higher than EDI": up, "lower than EDI": dn,
                         "p": round(portal.sign_test(up, dn), 4)})
    return rows


def tokens(which: str) -> dict:
    """Input and output tokens spent on the saved rewrites of one set, per model."""
    out = {}
    for r in saved(which):
        if r["model"] != "none":
            t = out.setdefault(r["model"], {"input_tokens": 0, "output_tokens": 0})
            t["input_tokens"] += r["input_tokens"] or 0
            t["output_tokens"] += r["output_tokens"] or 0
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", default="first", choices=SETS)
    ap.add_argument("--call-models", action="store_true",
                    help="ask the models for any question without a saved rewrite")
    ap.add_argument("--refresh", action="store_true", help="search again, ignoring cached ranks")
    a = ap.parse_args(argv)
    its = items(a.set)
    rw = rewrites(a.set, [t for t, _, _ in its], call_models=a.call_models)
    ranks = search_ranks(a.set, its, rw, refresh=a.refresh)
    rows = found_table(a.set, its, ranks)
    for kind in KINDS:
        group = [r for r in rows if r["kind"] == kind]
        if not group:
            continue
        label = testset.SET_LABELS[a.set] + ("" if kind == "people" else f", {testset.KIND_LABELS[kind]}")
        print(f"\n## {label[0].upper() + label[1:]} ({group[0]['n']})")
        print("| Rewrite | Search with | Engine | Found in top 5 | Higher | Lower | p |")
        print("|---|---|---|---:|---:|---:|---:|")
        for r in group:
            print(f"| {r['rewrite']} | {r['search with']} | {r['engine']} | {r['found']} | "
                  f"{r.get('higher', '')} | {r.get('lower', '')} | {r.get('p', '')} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
