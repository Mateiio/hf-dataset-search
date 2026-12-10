"""Does rewriting a question into dataset vocabulary help search?

    python -m edisearch.measure.rewrite --set first     develop the prompt here
    python -m edisearch.measure.rewrite --set heldout   then measure here, once
    python -m edisearch.measure.rewrite --set people    the 26 questions written by people

Each AI-written question (own words and different words) is rewritten by every
model in MODELS through edisearch.gateway, at the same time; "none" keeps the
question as it is, as the baseline. Each version is searched with the engines in
ENGINES in two ways: the rewrite alone, and the question with the rewrite
appended. Reported per kind of question: targets found in the top 5, and per
question whether the rank moved up or down against the unrewritten question
(sign test).

Rewrites are cached in runs/tier3/rewrites-<set>.jsonl, keyed by model, prompt
version and question, so a rerun spends nothing. The prompt was written while
looking only at the first set; the held-out set is the test.
"""

from __future__ import annotations

import argparse
import json
import sys

from edisearch import gateway
from edisearch.index import store
from edisearch.measure import portal, testset
from edisearch.paths import ROOT

MODELS = ["none", "claude-haiku-5-5", "claude-sonnet-5-5"]
ENGINES = ["semantic", "hybrid", "hybrid-bm25"]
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


def cache_path(which: str):
    return ROOT / "runs" / "tier3" / f"rewrites-{which}.jsonl"


def rewrites(which: str, questions: list[str]) -> dict:
    """{(model, question): rewrite}, from the cache or the models."""
    path = cache_path(which)
    have = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["prompt"] == PROMPT_VERSION and r["ok"]:
                have[(r["model"], r["question"])] = r["text"]
    path.parent.mkdir(parents=True, exist_ok=True)
    spent = {"input_tokens": 0, "output_tokens": 0}
    with path.open("a", encoding="utf-8") as f:
        for i, q in enumerate(questions, 1):
            todo = [m for m in MODELS if (m, q) not in have]
            if not todo:
                continue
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
            print(f"rewritten {i}/{len(questions)}", flush=True)
    print(f"tokens this run: {spent}")
    return have


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", default="first", choices=list(testset.SETS) + ["people"])
    a = ap.parse_args(argv)
    if a.set == "people":
        items = [(q["query"], q["targets"], "people") for q in portal.queries()
                 if not q["source"].startswith("ai ")]
    else:
        items = [(q[kind], [q["dataset"]], kind) for q in testset.load_questions(a.set)
                 for kind in ("own_words", "different_words")]
    rw = rewrites(a.set, [t for t, _, _ in items])
    records = store.load_records()
    engines = {e: store.get_engine(e, records) for e in ENGINES}
    ranks = {}          # (model, how, engine, question) -> rank or None
    for text, target, kind in items:
        for m in MODELS:
            versions = {"alone": rw[(m, text)]} if m == "none" else \
                {"alone": rw[(m, text)], "appended": f"{text} {rw[(m, text)]}"}
            for how, query in versions.items():
                for e, eng in engines.items():
                    ranked = [portal.series(h.dataset) for h in eng.search(query, k=portal.DEPTH)]
                    ranks[(m, how, e, text)] = portal.rank_in(ranked, target)
    out = ROOT / "runs" / "tier3" / f"rewrite-ranks-{a.set}.json"
    out.write_text(json.dumps({"|".join(map(str, k)): v for k, v in ranks.items()}, indent=0),
                   encoding="utf-8")
    deep = portal.DEPTH + 1
    for kind in ("different_words", "own_words", "people"):
        group = [t for t, _, k in items if k == kind]
        if not group:
            continue
        print(f"\n## {a.set} set, {kind.replace('_', ' ')} ({len(group)})")
        print("| Rewrite | Search with | Engine | Found in top 5 | Higher | Lower | p |")
        print("|---|---|---|---:|---:|---:|---:|")
        for m in MODELS:
            for how in (["alone"] if m == "none" else ["alone", "appended"]):
                for e in ENGINES:
                    found = sum(1 for t in group if (ranks[(m, how, e, t)] or deep) <= 5)
                    if m == "none":
                        print(f"| none | question | {e} | {found} | | | |")
                        continue
                    up = sum(1 for t in group
                             if (ranks[(m, how, e, t)] or deep) < (ranks[("none", "alone", e, t)] or deep))
                    dn = sum(1 for t in group
                             if (ranks[(m, how, e, t)] or deep) > (ranks[("none", "alone", e, t)] or deep))
                    print(f"| {m} | {how} | {e} | {found} | {up} | {dn} | "
                          f"{portal.sign_test(up, dn):.3f} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
