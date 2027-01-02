"""The citation set's sentences: extract, mask, measure, judge, search (data/testset_citations.md).

    python -m edisearch.evalset.citation_set sentences --part dev   extract and mask; word overlap
    python -m edisearch.evalset.citation_set judge --part dev       judges A and B (Claude; costs money)
    python -m edisearch.evalset.citation_set search --part dev      every engine and EDI's search
    python -m edisearch.evalset.citation_set report --part dev      what was found, by group

Reads local/citations/draw.json (edisearch.evalset.draw_citations). Only the development
part may be searched before the test run of the frozen system (Step 7 of the rules); the
`search` step refuses any other part.

- sentences: for each pair whose paper is read, the sentence edisearch.evalset.extract marks
  (best_query), masked (mask(): DOIs, URLs, EDI package ids, the dataset's title, citation
  markers), and its word overlap with the dataset's title, abstract and keywords
  (testset.overlap). Fewer than CITATIONS_MIN_WORDS content words: left out, counted.
  Writes local/citations/sentences-<part>.jsonl.
- judge: judges A and B with the exact prompts of Step 4, quoted in the rules file and read
  from it (prompts()), model JUDGE, no extended thinking. Every reply is appended to
  data/citations/judgments.jsonl with the prompt's checksum, the model name the API returns,
  the date and the tokens; a pair already judged is not sent again.
- search: ranks of the dataset's series for each engine (ENGINES) and for EDI's search
  (PORTAL_PARAMS, results not in the snapshot removed), to depth DEPTH.
  Writes local/citations/search-<part>.json.

Keys (Anthropic for the judges, EDI for its search) are read by edisearch.gateway.load_env
from .env, or from the file HF_SEARCH_ENV_FILE names; nothing prints a key.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

from hf_search.settings import (CITATIONS_MIN_WORDS as MIN_WORDS, DEPTH, FOUND_TOP,
                                TESTSET_ABSTRACT_CHARS as ABSTRACT_CHARS)
from edisearch import gateway
from edisearch.evalset import candidates, draw_citations, extract, fulltext
from edisearch.index import store
from edisearch.measure import portal, testset
from edisearch.paths import DATA, ROOT

OUT = ROOT / "local" / "citations"
JUDGMENTS = DATA / "citations" / "judgments.jsonl"
RULES = DATA / "testset_citations.md"
JUDGE = "claude-opus-5-5"             # Step 4 of the rules; its settings entry joins [models] later
JUDGE_MAX_TOKENS = 512
ENGINES = ["lexical", "bm25", "semantic", "hybrid", "hybrid-bm25"]
LABELS = {"lexical": "tf-idf", "edi": "EDI's search"}
REASONS = ("describes", "used", "availability", "other")
MATCHES = ("yes", "partly", "no", "unclear")
OVERLAP_GROUPS = ((0.0, 0.20), (0.20, 0.40), (0.40, 0.60), (0.60, 1.01))

# ------------------------------------------------------------------ masking

_DOI = re.compile(r"(?:https?://)?(?:dx\.)?(?:doi\.org/)?\b10\.\d{4,9}/\s?[^\s,;)\]]+", re.I)
_HASH = re.compile(r"\b[0-9a-f]{32}\b", re.I)      # an EDI package's checksum id, as in pasta/<hash>
_URL = re.compile(r"(?:https?://|www\.)[^\s,;)\]]+", re.I)
_PKG = re.compile(r"\b(?:knb-lter-[a-z]+|edi)\.\d+(?:\.\d+)?\b", re.I)
_NUM_MARK = re.compile(r"[\[(]\s*\d{1,3}(?:\s*[-–,]\s*\d{1,3})*\s*[\])]")
_YEAR = r"(?:19|20)\d{2}[a-z]?"
_PAREN_CITE = re.compile(r"\((?=[^()]*[A-Z])(?=[^()]*\b" + _YEAR + r"\b)[^()]*\)")
_NARRATIVE = re.compile(r"\b[A-Z][\w'’\-]+(?:\s+et\s+al\.?|\s+(?:and|&)\s+[A-Z][\w'’\-]+)?\s*\(\s*"
                        + _YEAR + r"(?:\s*[,;]\s*" + _YEAR + r")*\s*\)")


def mask(sentence: str, title: str = "") -> str:
    """The sentence without the dataset's identifiers and the citation markers (Step 2, item 4)."""
    s = sentence
    if title.strip():
        s = re.sub(re.escape(title.strip().rstrip(".")), " ", s, flags=re.I)
    for rx in (_DOI, _HASH, _URL, _PKG, _NARRATIVE, _PAREN_CITE, _NUM_MARK):
        s = rx.sub(" ", s)
    s = re.sub(r"\(\s*[,;]?\s*\)|\[\s*[,;]?\s*\]", " ", s)    # brackets left empty
    s = re.sub(r"\s+([,.;:)\]])", r"\1", s)
    s = re.sub(r"([(\[])\s+", r"\1", s)
    s = re.sub(r"[,;:]+(?=[.,;:])", "", s)                       # punctuation left doubled
    return " ".join(s.split()).strip(" ,;:")


# ------------------------------------------------------------------ sentences

def _by_series() -> dict:
    """Each dataset series of the snapshot: its record."""
    return {testset.series(r.id): r for r in store.load_records()}


def _draw(part: str) -> list[dict]:
    path = OUT / "draw.json"
    if not path.exists():
        raise SystemExit("local/citations/draw.json is missing: run python -m edisearch.evalset.draw_citations")
    return [p for p in json.loads(path.read_text(encoding="utf-8"))["pairs"] if p["part"] == part]


def _path(kind: str, part: str):
    return OUT / f"{kind}-{part.replace(' ', '')}.{'jsonl' if kind == 'sentences' else 'json'}"


def sentences(part: str) -> list[dict]:
    records = _by_series()
    rows, counts = [], Counter()
    for pair in _draw(part):
        if pair["state"] != "read":
            counts[f"paper {pair['state']}"] += 1
            continue
        doi = pair["citing_doi"]
        ds = candidates.dataset(pair["dataset_doi"])
        meta = fulltext.text(doi)
        hits = extract.find(fulltext.read_text(doi), ds, reflist_start=meta.get("reflist_start", -1))
        best = extract.best_query(hits)
        if not best:
            counts["no sentence naming the dataset"] += 1
            continue
        rec = records.get(pair["series"])
        masked = mask(best["sentence"], ds.get("title") or "")
        words = len(testset.content_words(masked))
        keep = words >= MIN_WORDS
        counts["kept" if keep else f"fewer than {MIN_WORDS} content words"] += 1
        rows.append({"key": draw_citations.key(pair), "series": pair["series"], "citing_doi": doi,
                     "kind": best["kind"], "sentence": best["sentence"], "masked": masked,
                     "content_words": words, "kept": keep,
                     "overlap": round(testset.overlap(masked, rec), 3) if rec else None})
    OUT.mkdir(parents=True, exist_ok=True)
    _path("sentences", part).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                        encoding="utf-8")
    print(f"{part}: " + ", ".join(f"{k} {v}" for k, v in counts.most_common()))
    return rows


def load_sentences(part: str) -> list[dict]:
    p = _path("sentences", part)
    if not p.exists():
        raise SystemExit(f"run the sentences step for {part} first")
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


# ------------------------------------------------------------------ judges

def prompts() -> dict[str, str]:
    """Judges A and B, word for word from the rules file (Step 4)."""
    text = RULES.read_text(encoding="utf-8")
    out = {}
    for name, start, end in (("A", "Judge A,", "Judge B,"), ("B", "Judge B,", "The dataset's description is")):
        block = text[text.index(start):text.index(end)]
        quoted = [l for l in block.splitlines() if l.startswith(">")]
        out[name] = "\n".join(l[2:] if l.startswith("> ") else l[1:] for l in quoted).strip()
    return out


def description(rec) -> dict:
    return {"title": rec.title, "keywords": ", ".join(rec.keywords[:15]),
            "abstract": " ".join(rec.abstract.split())[:ABSTRACT_CHARS]}


def parse_judgment(judge: str, reply: str) -> dict:
    """The judge's JSON object with allowed values; ValueError otherwise."""
    m = re.search(r"\{.*\}", reply, re.S)
    if not m:
        raise ValueError("no JSON object")
    obj = json.loads(m.group(0))
    if judge == "A":
        if obj.get("reason") not in REASONS or not isinstance(obj.get("details", []), list):
            raise ValueError(f"bad reply {obj}")
        return {"reason": obj["reason"], "details": [str(d) for d in obj.get("details", [])]}
    if obj.get("match") not in MATCHES:
        raise ValueError(f"bad reply {obj}")
    return {"match": obj["match"]}


def judgments() -> dict[tuple[str, str], dict]:
    """{(pair key, judge): the saved judgment} (the last answered one)."""
    if not JUDGMENTS.exists():
        return {}
    out = {}
    for l in JUDGMENTS.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            if r.get("answer") is not None and r.get("model_requested") == JUDGE:
                out[(r["key"], r["judge"])] = r
    return out


def _ask(text: str):
    r = gateway._claude().messages.create(model=JUDGE, max_tokens=JUDGE_MAX_TOKENS,
                                          messages=[{"role": "user", "content": text}])
    return "".join(b.text for b in r.content if b.type == "text"), r


def judge(part: str) -> None:
    _env()
    why = gateway.problem(JUDGE)
    if why:
        raise SystemExit(f"{JUDGE} can't be used here: {why}")
    records, done, tpl = _by_series(), judgments(), prompts()
    JUDGMENTS.parent.mkdir(parents=True, exist_ok=True)
    tokens, sent = Counter(), 0
    for s in load_sentences(part):
        if not s["kept"]:
            continue
        for name in ("A", "B"):
            if (s["key"], name) in done:
                continue
            fill = {"sentence": s["masked"], **(description(records[s["series"]]) if name == "B" else {})}
            text = tpl[name]
            for k, v in fill.items():
                text = text.replace("{" + k + "}", v)
            answer, reply, r = None, "", None
            for _ in range(2):                 # a bad reply is retried once (Step 4, item 3)
                reply, r = _ask(text)
                tokens["input"] += r.usage.input_tokens
                tokens["output"] += r.usage.output_tokens
                sent += 1
                try:
                    answer = parse_judgment(name, reply)
                    break
                except (ValueError, json.JSONDecodeError):
                    continue
            entry = {"key": s["key"], "part": part, "judge": name, "model_requested": JUDGE,
                     "model": r.model, "date": date.today().isoformat(),
                     "prompt_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                     "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
                     "reply": reply, "answer": answer}
            with JUDGMENTS.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    usd = (tokens["input"] * 4.0 + tokens["output"] * 20.0) / 1e6   # Claude Opus 5.5 prices, read 2027-01-01
    print(f"{part}: {sent} requests, {tokens['input']:,} input and {tokens['output']:,} output tokens, ${usd:.2f}")


def _env() -> None:
    env = os.environ.get("HF_SEARCH_ENV_FILE")
    gateway.load_env(Path(env) if env else None)


# ------------------------------------------------------------------ search

def search(part: str) -> dict:
    if part != "dev":
        raise SystemExit("only the development part is searched before the test run (rules, Step 7)")
    _env()
    records = store.load_records()
    snapshot = {testset.series(r.id) for r in records}
    engines = {m: store.get_engine(m, records) for m in ENGINES}
    rows = []
    for s in load_sentences(part):
        if not s["kept"]:
            continue
        ranked, hits = portal.portal_ranked(s["masked"])
        ranks = {"edi": portal.rank_in([p for p in ranked if p in snapshot][:DEPTH], [s["series"]])}
        for m, eng in engines.items():
            ranks[m] = portal.rank_in([portal.series(h.dataset) for h in eng.search(s["masked"], k=DEPTH)],
                                      [s["series"]])
        rows.append({"key": s["key"], "ranks": ranks, "edi_hits": hits})
        print(f"\r{len(rows)} searched", end="", flush=True)
    print()
    out = {"date": date.today().isoformat(), "part": part, "depth": DEPTH, "rows": rows}
    _path("search", part).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


# ------------------------------------------------------------------ report

def _found(rank) -> bool:
    return rank is not None and rank <= FOUND_TOP


def _group(o: float) -> str:
    for lo, hi in OVERLAP_GROUPS:
        if lo <= o < hi:
            return f"{lo:.2f}-{min(hi, 1.0):.2f}"
    return "?"


def report(part: str) -> str:
    sents = {s["key"]: s for s in load_sentences(part) if s["kept"]}
    res = json.loads(_path("search", part).read_text(encoding="utf-8"))
    judged = judgments()
    names = ["edi"] + ENGINES
    rows = []
    for r in res["rows"]:
        s = sents[r["key"]]
        a, b = judged.get((r["key"], "A")), judged.get((r["key"], "B"))
        rows.append({**s, "ranks": r["ranks"], "reason": a["answer"]["reason"] if a else "not judged",
                     "match": b["answer"]["match"] if b else "not judged"})

    def line(label, group):
        cells = [f"{sum(_found(x['ranks'][n]) for x in group)}" for n in names]
        return f"| {label} | {len(group)} | " + " | ".join(cells) + " |"

    head = "| Group | Sentences | " + " | ".join(LABELS.get(n, n) for n in names) + " |"
    L = [f"# Citation set, {part} part: first results", "",
         f"Found = the dataset's series in the top {FOUND_TOP}. Development part only; not a test.", "",
         head, "|---|---:|" + "---:|" * len(names), line("All sentences", rows)]
    primary = [x for x in rows if x["reason"] == "describes" and x["match"] == "yes"]
    L.append(line("Primary (describes, and refers to this dataset)", primary))
    for reason in REASONS:
        L.append(line(f"Reason: {reason}", [x for x in rows if x["reason"] == reason]))
    for m in MATCHES:
        L.append(line(f"Refers to this dataset: {m}", [x for x in rows if x["match"] == m]))
    for lo, hi in OVERLAP_GROUPS:
        g = _group(lo)
        L.append(line(f"Word overlap {g}", [x for x in rows if x["overlap"] is not None and _group(x["overlap"]) == g]))
    L += ["", "Against EDI's search, primary sentences (higher / lower / tied):", ""]
    for n in ENGINES:
        hi = lo = 0
        for x in primary:
            e, o = x["ranks"]["edi"] or DEPTH + 1, x["ranks"][n] or DEPTH + 1
            hi += o < e
            lo += o > e
        L.append(f"- {LABELS.get(n, n)}: {hi} / {lo} / {len(primary) - hi - lo}")
    L += ["", "## Every sentence", ""]
    for x in rows:
        r = ", ".join(f"{LABELS.get(n, n)} {x['ranks'][n] or '-'}" for n in names)
        L += [f"- {x['series']} ({x['reason']}, {x['match']}, overlap {x['overlap']}): {x['masked']}",
              f"  - ranks: {r}"]
    text = "\n".join(L) + "\n"
    (OUT / f"report-{part}.md").write_text(text, encoding="utf-8")
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=["sentences", "judge", "search", "report"])
    ap.add_argument("--part", default="dev")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if a.step == "sentences":
        sentences(a.part)
    elif a.step == "judge":
        judge(a.part)
    elif a.step == "search":
        search(a.part)
    else:
        report(a.part)
        print(f"Wrote {(OUT / f'report-{a.part}.md').relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
