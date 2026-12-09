"""Grade Harvard Forest datasets for each test question with two AI judges.

These grades are what the "used the core dataset" metric compares against
(hf_analyst/metrics.py). This file makes them from scratch, so anyone can redo them:

    python -m hf_analyst.judge --dry-run              show what would be graded, and the cost
    python -m hf_analyst.judge                        grade every question in examples/test-questions.json
    python -m hf_analyst.judge --question "..."       grade one question only (added to the file)

Steps, each in its own function below:

1. candidates(): a pool of datasets per question, built WITHOUT the agent's own
   search, so the judges are not just checking the agent against itself. Three
   signals ranked separately and merged: BM25 over title, keywords, abstract and
   methods; BM25 over single column definitions; bge-m3 document vectors
   (data/embeddings.npy). The top 100 are kept, plus every dataset any saved run
   of the question found, read or loaded.
2. card(): each dataset as a short card from its metadata (data/records.json).
   Cards are shuffled by a fixed hash, so the judge sees neither the pool rank
   nor which datasets the agent used.
3. grade(): each judge model reads the cards in batches and grades each one,
   0 to 3, with the rubric in RUBRIC. Judge A reads the full card, judge B a
   shorter one. A dataset is "core" when both judges give it 3.

The output keeps every grade and the judge's one-line reason, the models, the
rubric version and the date, in examples/ai-judge-grades.json.

Needs an Anthropic API key (ANTHROPIC_API_KEY). Search by meaning for the pool
uses Ollama with bge-m3 when it is running; without it, the query vector is the
mean of the top 5 word-match datasets, and the output says which was used.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np

from hf_search.paths import OLLAMA_HOST

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ROOT / "data" / "records.json"
EMBEDDINGS = ROOT / "data" / "embeddings.npy"
EMBEDDING_IDS = ROOT / "data" / "embedding_ids.json"
OUT = ROOT / "examples" / "ai-judge-grades.json"

JUDGES = {"A": {"model": "claude-opus-5-5", "short": False},
          "B": {"model": "claude-sonnet-5-5", "short": True}}
POOL_SIZE = 100
BATCH = 20
REFERENCE_YEAR = 2026            # "past 30 years" and "<10 years" count back from here
RUBRIC_VERSION = 1
RUBRIC = """You are grading datasets from the Harvard Forest data archive for one research question.
For each dataset card, give a grade:
3 = core: this dataset directly holds the measurements needed to answer the question, over a fitting time span and place.
2 = useful: it holds relevant measurements, but only part of what is needed (shorter span, one plot, an indirect measure).
1 = marginal: related topic or place, but it would not help answer the question much.
0 = not relevant.
Judge only from the card. Do not guess what the person asking expects.
Reply with JSON only: {"<dataset id>": {"grade": <0-3>, "reason": "<one short line>"}, ...} with every id in the batch."""

STOP = set("""a an and are as at be by for from has have in is it its of on or over past
the there these this to was were what when where which with at least recent years year
time trends trend harvard forest hf""".split())


# ---------------------------------------------------------------- 1. candidates

def _toks(text):
    return [t for t in re.findall(r"[a-z][a-z0-9]+", text.lower()) if t not in STOP]


def _stem(t):
    for s in ("ings", "ing", "ies", "es", "s"):
        if len(t) > len(s) + 3 and t.endswith(s):
            return t[: -len(s)] + ("y" if s == "ies" else "")
    return t


def bm25(docs, query, k1=1.2, b=0.75):
    """Okapi BM25 score of every document for the query."""
    dt = [Counter(_stem(t) for t in _toks(d)) for d in docs]
    n = len(dt)
    avg = sum(sum(c.values()) for c in dt) / n
    df = Counter(t for c in dt for t in c)
    q = [_stem(t) for t in _toks(query)]
    out = np.zeros(n)
    for i, c in enumerate(dt):
        length = sum(c.values())
        for t in q:
            if t in c:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                out[i] += idf * c[t] * (k1 + 1) / (c[t] + k1 * (1 - b + b * length / avg))
    return out


def _text_doc(r):
    m = " ".join(x.get("text", "") for x in r.get("methods", []))
    return " ".join([r["title"]] * 3 + [" ".join(r["keywords"])] * 2 + [r["abstract"], m[:20000]])


def _column_docs(r):
    return [f"{a.get('name', '')} {a.get('unit', '')} {(a.get('definition') or '').strip()} {t.get('description', '')}"
            for t in r.get("tables", []) for a in t.get("attributes", [])]


def years(r):
    tp = r.get("temporal") or {}
    try:
        return int(str(tp.get("begin"))[:4]), int(str(tp.get("end"))[:4])
    except (TypeError, ValueError):
        return None


def time_fit(question, r, now=REFERENCE_YEAR):
    """1.0 when the dataset's years fit the question's time words; down to 0.5 when they clearly don't."""
    y = years(r)
    if not y:
        return 0.8
    b, e = y
    m = re.search(r"past (\d+) years", question)
    if m:
        need = int(m.group(1))
        return 0.5 + 0.5 * min(1.0, max(0, min(e, now) - max(b, now - need)) / need)
    m = re.search(r"<\s*(\d+) years", question)
    if m:
        return 1.0 if e >= now - int(m.group(1)) else 0.5
    if "over time" in question:
        return 0.5 + 0.5 * min(1.0, (e - b) / 10)
    return 1.0


def _ranks(score):
    order = np.argsort(-score, kind="stable")
    r = np.empty(len(score), int)
    r[order] = np.arange(1, len(score) + 1)
    r[score <= 0] = len(score)
    return r


OLLAMA_TIMEOUT = 60             # seconds; bge-m3 on a CPU can take more than 5
_QUERY_VECS: dict = {}          # question -> unit vector, kept for the whole run


def _query_vec(question, E, seed_idx):
    """The question's meaning vector from Ollama's bge-m3; if Ollama cannot be
    reached, the mean of the top 5 word-match datasets. A question gets the same
    vector for the rest of the run, so one run never mixes the two."""
    if question in _QUERY_VECS:
        return _QUERY_VECS[question]
    try:
        req = urllib.request.Request(f"{OLLAMA_HOST}/api/embed",
                                     data=json.dumps({"model": "bge-m3", "input": question}).encode(),
                                     headers={"Content-Type": "application/json"})
        v = np.array(json.load(urllib.request.urlopen(req, timeout=OLLAMA_TIMEOUT))["embeddings"][0])
        found = v / np.linalg.norm(v), "bge-m3 query vector"
    except Exception:                                    # noqa: BLE001
        v = E[seed_idx].mean(0)
        found = v / np.linalg.norm(v), "mean of the top 5 word-match datasets (Ollama not running)"
    _QUERY_VECS[question] = found
    return found


def load_records():
    return json.loads(RECORDS.read_text(encoding="utf-8"))


def pool(question, recs=None, k=POOL_SIZE):
    """The top k datasets for the question by the three merged signals.
    Returns (list of dataset ids, how the meaning signal was made)."""
    recs = recs or load_records()
    ids = [r["id"] for r in recs]
    E = np.load(EMBEDDINGS).astype(float)
    eids = json.loads(EMBEDDING_IDS.read_text(encoding="utf-8"))
    E = E[[eids.index(i) for i in ids]]
    E /= np.linalg.norm(E, axis=1, keepdims=True)
    cols = [_column_docs(r) for r in recs]
    flat = [d for c in cols for d in c]
    owner = [i for i, c in enumerate(cols) for _ in c]
    r1 = _ranks(bm25([_text_doc(r) for r in recs], question))
    cs, s2 = bm25(flat, question), np.zeros(len(recs))
    for j, v in zip(owner, cs):
        s2[j] = max(s2[j], v)
    r2 = _ranks(s2)
    seed = np.argsort(1 / (60 + r1) + 1 / (60 + r2))[::-1][:5]
    qv, how = _query_vec(question, E, seed)
    r3 = _ranks(E @ qv)
    tf = np.array([time_fit(question, r) for r in recs])
    fused = (1 / (60 + r1) + 1 / (60 + r2) + 1 / (60 + r3)) * tf
    return [ids[i] for i in np.argsort(-fused, kind="stable")[:k]], how


def touched_by_runs(question, runs_folder):
    """Every dataset that a saved run of this question found in search, read or loaded."""
    out = set()
    for rj in Path(runs_folder).rglob("run.json"):
        run = json.loads(rj.read_text(encoding="utf-8"))
        if (run.get("question") or "").strip() != question:
            continue
        t = rj.parent / "transcript.jsonl"
        if not t.exists():
            continue
        for line in t.read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            if e.get("kind") != "tool":
                continue
            if e.get("name") == "search_datasets":
                out |= {x.lower() for x in re.findall(r"^\s*\d+\.\s*(hf\d{3})", e.get("result", ""), re.M | re.I)}
            elif e.get("name") in ("describe_dataset", "load_table"):
                out.add((e.get("input") or {}).get("dataset_id", "").lower())
    return {d for d in out if d}


# ---------------------------------------------------------------- 2. cards

def card(r, short=False):
    """What a judge sees about one dataset, from its metadata only."""
    y = years(r)
    cols = [f"{a.get('name')}: {(a.get('definition') or '')[:60]}"
            for t in r.get("tables", []) for a in t.get("attributes", [])]
    return {"id": r["id"], "title": r["title"], "years": f"{y[0]}-{y[1]}" if y else "?",
            "keywords": ", ".join(r["keywords"])[:300],
            "place": "; ".join(g.get("description", "") for g in r.get("geographic", []))[:200],
            "abstract": r["abstract"][:300 if short else 700],
            "tables": [f"{t.get('filename')} - {t.get('description', '')}" for t in r.get("tables", [])][:6 if short else 12],
            "columns": cols[:10 if short else 30]}


def blind_order(question, ids):
    """A fixed shuffle: the same question and datasets always give the same order."""
    return sorted(ids, key=lambda i: hashlib.md5((question + i).encode()).hexdigest())


# ---------------------------------------------------------------- 3. grading

def grade(client, model, question, cards):
    """Grade the cards with one model, BATCH at a time. Returns {id: {grade, reason}}."""
    out = {}
    for s in range(0, len(cards), BATCH):
        batch = cards[s:s + BATCH]
        msg = client.messages.create(
            model=model, max_tokens=4000, system=RUBRIC,
            messages=[{"role": "user", "content":
                       f"Question: {question}\n\nDataset cards:\n" +
                       "\n".join(json.dumps(c, ensure_ascii=False) for c in batch)}])
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        got = json.loads(text[text.index("{"): text.rindex("}") + 1])
        for c in batch:
            g = got.get(c["id"]) or {}
            out[c["id"]] = {"grade": int(g["grade"]) if "grade" in g else None, "reason": g.get("reason", "")}
    return out


def judge_question(question, client, runs_folder=ROOT / "examples", recs=None):
    """Pool, cards and both judges for one question, as one entry of the output file."""
    recs = recs or load_records()
    by_id = {r["id"]: r for r in recs}
    top, how = pool(question, recs)
    ids = blind_order(question, (set(top) | touched_by_runs(question, runs_folder)) & set(by_id))
    grades, reasons = {i: [None, None] for i in ids}, {}
    for slot, (name, j) in enumerate(JUDGES.items()):
        got = grade(client, j["model"], question, [card(by_id[i], j["short"]) for i in ids])
        for i, g in got.items():
            grades[i][slot] = g["grade"]
            reasons.setdefault(i, {})[name] = g["reason"]
    return {"question": question, "pool": {"size": POOL_SIZE, "meaning_signal": how},
            "graded": len(ids), "grades": grades, "reasons": reasons}


def write(entries, path=OUT):
    data = {
        "about": "Blind grades of Harvard Forest datasets for each test question, made by python -m hf_analyst.judge. "
                 "3 core, 2 useful, 1 marginal, 0 not relevant; grades are [judge A, judge B]. A stand-in until "
                 "a person marks the datasets they would accept.",
        "made_by": {"script": "hf_analyst/judge.py", "date": time.strftime("%Y-%m-%d"),
                    "judges": {k: v["model"] for k, v in JUDGES.items()},
                    "rubric_version": RUBRIC_VERSION, "rubric": RUBRIC, "reference_year": REFERENCE_YEAR},
        "questions": entries,
    }
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def main(argv=None):
    from hf_analyst import metrics
    ap = argparse.ArgumentParser(prog="python -m hf_analyst.judge", description="Grade datasets for each test question.")
    ap.add_argument("--question", help="grade only this question, keeping the others already in the file")
    ap.add_argument("--runs", default=str(ROOT / "examples"), help="folder of saved runs (default: examples)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--dry-run", action="store_true", help="show how many datasets would be graded; no API calls")
    a = ap.parse_args(argv)
    questions = [a.question] if a.question else [q["question"] for q in metrics.test_questions()]
    recs = load_records()
    if a.dry_run:
        for q in questions:
            top, how = pool(q, recs)
            extra = touched_by_runs(q, a.runs) - set(top)
            print(f"{len(top) + len(extra):4d} datasets to grade ({len(extra)} only from runs; meaning: {how})  {q}")
        print(f"\nEach dataset is graded by {len(JUDGES)} judges: " + ", ".join(j['model'] for j in JUDGES.values()))
        return 0
    from hf_analyst.agent import claude_client
    client = claude_client(JUDGES["A"]["model"])
    old = {}
    if a.question and Path(a.out).exists():
        old = {e["question"]: e for e in json.loads(Path(a.out).read_text(encoding="utf-8"))["questions"]}
    for q in questions:
        print("grading:", q, flush=True)
        old[q] = judge_question(q, client, a.runs, recs)
    order = [q["question"] for q in metrics.test_questions()]
    write(sorted(old.values(), key=lambda e: order.index(e["question"]) if e["question"] in order else 999), a.out)
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
