"""The citation set's sentences: extract, mask, rank, choose, judge, search (data/testset_citations.md).

    python -m edisearch.evalset.citation_set sentences --part dev   candidates: extract, mask, rank
    python -m edisearch.evalset.citation_set judge --part dev       selections R and J; judges A and B (costs money)
    python -m edisearch.evalset.citation_set search --part dev      every engine and EDI's search
    python -m edisearch.evalset.citation_set report --part dev      what was found, for R and for J

Reads local/citations/draw.json (edisearch.evalset.draw_citations). Only the development
part may be searched before the test run of the frozen system (Step 7 of the rules); the
`search` step refuses any other part.

- sentences: for each pair whose paper is read, every candidate sentence edisearch.evalset.extract
  finds (body sentences, and sentences of the data-availability statement that are not bare
  citation entries), masked (mask()), with its word overlap and the number of content words it
  shares with the dataset, ranked by how it points to the dataset (tier(); Step 2, item 3a).
  Candidates with fewer than CITATIONS_MIN_WORDS content words are dropped.
  Writes data/citations/sentences-<part>.jsonl (committed: the papers are not).
- judge: selection R is the first candidate; selection J asks judge B about the first
  CITATIONS_JUDGE_CANDIDATES candidates and takes the first "yes", else the first "partly",
  else the first candidate. Then judges A and B answer for each selected sentence. The prompts
  are the exact ones of Step 4, read from the rules file (prompts()); model JUDGE, no extended
  thinking. Every reply goes to data/citations/judgments.jsonl with the prompt's checksum, the
  model name the API returns, the date and the tokens; a prompt already answered is not sent
  again. Writes local/citations/choices-<part>.json.
- search: the selected sentences of both selections, each searched once by every engine
  (ENGINES) and by EDI's search (PORTAL_PARAMS, results not in the snapshot removed), to depth
  DEPTH. Writes local/citations/search-<part>.json.
- report: the two selections side by side, then every sentence. local/citations/report-<part>.md.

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
from collections import Counter
from datetime import date
from pathlib import Path

from hf_search.settings import (CITATIONS_JUDGE_CANDIDATES as JUDGE_CANDIDATES,
                                CITATIONS_MIN_SHARED as MIN_SHARED, CITATIONS_MIN_WORDS as MIN_WORDS,
                                DEPTH, FOUND_TOP, TESTSET_ABSTRACT_CHARS as ABSTRACT_CHARS)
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
PRICE_PER_MTOK = {"input": 4.00, "output": 20.00}   # Claude Opus 5.5, pricing page read 2027-01-01
ENGINES = ["lexical", "bm25", "semantic", "hybrid", "hybrid-bm25"]
SELECTIONS = {"R": "ranking", "J": "ranking and judge B"}
LABELS = {"lexical": "tf-idf", "edi": "EDI's search"}
REASONS = ("describes", "used", "availability", "other")
MATCHES = ("yes", "partly", "no", "unclear")
OVERLAP_GROUPS = ((0.0, 0.20), (0.20, 0.40), (0.40, 0.60), (0.60, 1.01))
STRONG = ("doi", "package_id", "title", "marker")

# ------------------------------------------------------------------ masking

_DOI = re.compile(r"(?:https?://)?(?:dx\.)?(?:doi\.org/)?\b10\.\d{4,9}/\s?[^\s,;)\]]+", re.I)
_HASH = re.compile(r"\b[0-9a-f]{32}\b", re.I)      # an EDI package's checksum id, as in pasta/<hash>
_URL = re.compile(r"(?:https?://|www\.)[^\s,;)\]]+", re.I)
_PKG = re.compile(r"\b(?:knb-lter-[a-z]+|edi)\.\d+(?:\.\d+)?\b", re.I)
_NUM_MARK = re.compile(r"[\[(]\s*\d{1,3}(?:\s*[-–,]\s*\d{1,3})*\s*[\])]")
# a superscript marker glued to the word before it ("duration26;", "lakes)14."); as in
# extract, a lone number below 4 is kept, since it is more often a unit (m2, km3)
_SUP_MARK = re.compile(r"(?<=[a-z)])(?:\d{1,3}\s*[,–\-]\s*)+\d{1,3}(?=[\s.,;:]|$)|(?<=[a-z)])(?:[4-9]|\d{2,3})(?=[\s.,;:]|$)")
_YEAR = r"(?:19|20)\d{2}[a-z]?"
_PAREN_CITE = re.compile(r"\((?=[^()]*[A-Z])(?=[^()]*\b" + _YEAR + r"\b)[^()]*\)")
_NARRATIVE = re.compile(r"\b[A-Z][\w'’\-]+(?:\s+et\s+al\.?|\s+(?:and|&)\s+[A-Z][\w'’\-]+)?\s*\(\s*"
                        + _YEAR + r"(?:\s*[,;]\s*" + _YEAR + r")*\s*\)")


# An EDI DOI whose 32-character checksum a PDF line break split with spaces
# ("10.6073/ pasta/4e1b5546 c7441c0a843d81 94dc14a2be"): consumed up to its
# 32 hex digits, so no fragment of it is left in the sentence.
_PASTA = re.compile(r"(?:https?://)?(?:dx\.)?(?:doi\.\s?org/)?10\.\s?6073/\s?pasta/\s?", re.I)


def _drop_pasta(s: str) -> str:
    out, i = [], 0
    for m in _PASTA.finditer(s):
        if m.start() < i:
            continue
        j, hexes = m.end(), 0
        while j < len(s) and hexes < 32 and (s[j] in "0123456789abcdefABCDEF" or s[j] == " "):
            hexes += s[j] != " "
            j += 1
        if hexes == 32:
            out.append(s[i:m.start()] + " ")
            i = j
    return "".join(out) + s[i:]


def mask(sentence: str, title: str = "") -> str:
    """The sentence without the dataset's identifiers and the citation markers (Step 2, item 4)."""
    s = _drop_pasta(sentence)
    if title.strip():
        s = re.sub(re.escape(title.strip().rstrip(".")), " ", s, flags=re.I)
    for rx in (_DOI, _HASH, _URL, _PKG, _NARRATIVE, _PAREN_CITE, _NUM_MARK, _SUP_MARK):
        s = rx.sub(" ", s)
    s = re.sub(r"\(\s*[,;]?\s*\)|\[\s*[,;]?\s*\]", " ", s)    # brackets left empty
    s = re.sub(r"\s+([,.;:)\]])", r"\1", s)
    s = re.sub(r"([(\[])\s+", r"\1", s)
    s = re.sub(r"[,;:]+(?=[.,;:])", "", s)                    # punctuation left doubled
    return " ".join(s.split()).strip(" ,;:")


# ------------------------------------------------------------------ candidates

def _by_series() -> dict:
    """Each dataset series of the snapshot: its record."""
    return {testset.series(r.id): r for r in store.load_records()}


def _draw(part: str) -> list[dict]:
    path = OUT / "draw.json"
    if not path.exists():
        raise SystemExit("local/citations/draw.json is missing: run python -m edisearch.evalset.draw_citations")
    return [p for p in json.loads(path.read_text(encoding="utf-8"))["pairs"] if p["part"] == part]


def _path(kind: str, part: str):
    """The candidates are committed (data/citations/), since the papers they come from are not;
    the choices and searches are rebuilt from them and the saved judgments (local/citations/)."""
    name = part.replace(" ", "")
    if kind == "sentences":
        return DATA / "citations" / f"sentences-{name}.jsonl"
    return OUT / f"{kind}-{name}.json"


def tier(hit: dict, shared: int) -> int:
    """How a candidate points to the dataset, strongest first (Step 2, item 3a)."""
    body = not hit["in_reference_list"]
    if body and hit["kind"] in STRONG:
        return 0
    if body and hit["kind"] == "author_year" and shared >= MIN_SHARED:
        return 1
    if hit.get("in_data_statement"):
        return 2
    return 3


def rank(hits: list[dict], rec, title: str) -> list[dict]:
    """The candidate sentences of one pair, masked, measured and ranked."""
    doc = testset.content_words(" ".join([rec.title, rec.abstract, " ".join(rec.keywords)])) if rec else set()
    out, seen = [], set()
    for h in hits:
        if h["kind"] == "generic":
            continue
        if h["in_reference_list"] and not (h.get("in_data_statement") and not extract.looks_like_entry(h["sentence"])):
            continue
        masked = mask(h["sentence"], title)
        words = testset.content_words(masked)
        if len(words) < MIN_WORDS or masked in seen:
            continue
        seen.add(masked)
        shared = len(words & doc)
        out.append({"kind": h["kind"], "char_start": h["char_start"], "tier": tier(h, shared),
                    "in_data_statement": bool(h.get("in_data_statement")), "sentence": h["sentence"],
                    "masked": masked, "shared": shared,
                    "overlap": round(testset.overlap(masked, rec), 3) if rec else None})
    return sorted(out, key=lambda c: (c["tier"], c["char_start"]))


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
        hits = extract.find(fulltext.read_text(doi), ds, max_per_kind=5,
                            reflist_start=meta.get("reflist_start", -1))
        cands = rank(hits, records.get(pair["series"]), ds.get("title") or "")
        counts["with candidates" if cands else "no candidate sentence"] += 1
        if cands:
            rows.append({"key": draw_citations.key(pair), "series": pair["series"], "citing_doi": doi,
                         "candidates": cands})
    OUT.mkdir(parents=True, exist_ok=True)
    _path("sentences", part).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                        encoding="utf-8")
    n = Counter(len(r["candidates"]) for r in rows)
    print(f"{part}: " + ", ".join(f"{k} {v}" for k, v in counts.most_common())
          + f"; candidates per pair: " + ", ".join(f"{k}: {v}" for k, v in sorted(n.items())))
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


def prompt_for(name: str, masked: str, rec, tpl: dict) -> str:
    fill = {"sentence": masked, **(description(rec) if name == "B" else {})}
    text = tpl[name]
    for k, v in fill.items():
        text = text.replace("{" + k + "}", v)
    return text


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


def judgments() -> dict[str, dict]:
    """{prompt checksum: the saved answered judgment}."""
    if not JUDGMENTS.exists():
        return {}
    out = {}
    for l in JUDGMENTS.read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            if r.get("answer") is not None and r.get("model_requested") == JUDGE:
                out[r["prompt_sha256"]] = r
    return out


def choose(answers: list[str | None]) -> int:
    """Selection J: the first "yes", else the first "partly", else the first candidate."""
    for wanted in ("yes", "partly"):
        if wanted in answers:
            return answers.index(wanted)
    return 0


class Judge:
    """Asks JUDGE once per distinct prompt; every reply is saved."""

    def __init__(self, part: str):
        self.part, self.saved, self.tpl = part, judgments(), prompts()
        self.tokens, self.sent, self.ready = Counter(), 0, False

    def answer(self, name: str, key: str, masked: str, rec) -> dict | None:
        text = prompt_for(name, masked, rec, self.tpl)
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if sha in self.saved:
            return self.saved[sha]["answer"]
        if not self.ready:                 # the key is needed only when a prompt is sent
            _env()
            why = gateway.problem(JUDGE)
            if why:
                raise SystemExit(f"{JUDGE} can't be used here: {why}")
            self.ready = True
        answer, reply, r = None, "", None
        for _ in range(2):                 # a bad reply is retried once (Step 4, item 3)
            r = gateway._claude().messages.create(model=JUDGE, max_tokens=JUDGE_MAX_TOKENS,
                                                  messages=[{"role": "user", "content": text}])
            reply = "".join(b.text for b in r.content if b.type == "text")
            self.tokens["input"] += r.usage.input_tokens
            self.tokens["output"] += r.usage.output_tokens
            self.sent += 1
            try:
                answer = parse_judgment(name, reply)
                break
            except (ValueError, json.JSONDecodeError):
                continue
        entry = {"key": key, "part": self.part, "judge": name, "sentence": masked,
                 "model_requested": JUDGE, "model": r.model, "date": date.today().isoformat(),
                 "prompt_sha256": sha, "input_tokens": r.usage.input_tokens,
                 "output_tokens": r.usage.output_tokens, "reply": reply, "answer": answer}
        JUDGMENTS.parent.mkdir(parents=True, exist_ok=True)
        with JUDGMENTS.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if answer is not None:
            self.saved[sha] = entry
        return answer

    def usd(self) -> float:
        return (self.tokens["input"] * PRICE_PER_MTOK["input"]
                + self.tokens["output"] * PRICE_PER_MTOK["output"]) / 1e6


def judge(part: str) -> None:
    records, j, choices = _by_series(), Judge(part), {}
    for s in load_sentences(part):
        rec, cands = records[s["series"]], s["candidates"]
        b = [(j.answer("B", s["key"], c["masked"], rec) or {}).get("match")
             for c in cands[:JUDGE_CANDIDATES]]
        pick = {"R": 0, "J": choose(b), "judge_B_on_candidates": b}
        for sel in SELECTIONS:
            c = cands[pick[sel]]
            pick[f"{sel}_A"] = j.answer("A", s["key"], c["masked"], rec)
            pick[f"{sel}_B"] = j.answer("B", s["key"], c["masked"], rec)
        choices[s["key"]] = pick
    _path("choices", part).write_text(json.dumps(choices, indent=1), encoding="utf-8")
    print(f"{part}: {j.sent} requests, {j.tokens['input']:,} input and {j.tokens['output']:,} "
          f"output tokens, ${j.usd():.2f}")


def _env() -> None:
    env = os.environ.get("HF_SEARCH_ENV_FILE")
    gateway.load_env(Path(env) if env else None)


# ------------------------------------------------------------------ search

def _choices(part: str) -> dict:
    p = _path("choices", part)
    if not p.exists():
        raise SystemExit(f"run the judge step for {part} first")
    return json.loads(p.read_text(encoding="utf-8"))


def search(part: str) -> dict:
    if part != "dev":
        raise SystemExit("only the development part is searched before the test run (rules, Step 7)")
    _env()
    records = store.load_records()
    snapshot = {testset.series(r.id) for r in records}
    engines = {m: store.get_engine(m, records) for m in ENGINES}
    choices = _choices(part)
    p = _path("search", part)
    done = json.loads(p.read_text(encoding="utf-8")).get("by_sentence", {}) if p.exists() else {}
    by_sentence = {}
    for s in load_sentences(part):
        for sel in SELECTIONS:
            c = s["candidates"][choices[s["key"]][sel]]
            k = f"{s['series']}|{c['masked']}"
            if k in by_sentence:
                continue
            if k in done:
                by_sentence[k] = done[k]
                continue
            ranked, _ = portal.portal_ranked(c["masked"])
            ranks = {"edi": portal.rank_in([x for x in ranked if x in snapshot][:DEPTH], [s["series"]])}
            for m, eng in engines.items():
                ranks[m] = portal.rank_in([portal.series(h.dataset) for h in eng.search(c["masked"], k=DEPTH)],
                                          [s["series"]])
            by_sentence[k] = ranks
            print(f"\r{len(by_sentence)} searched", end="", flush=True)
    print()
    out = {"date": date.today().isoformat(), "part": part, "depth": DEPTH, "by_sentence": by_sentence}
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


# ------------------------------------------------------------------ report

def _found(rank) -> bool:
    return rank is not None and rank <= FOUND_TOP


def _group(o: float) -> str:
    for lo, hi in OVERLAP_GROUPS:
        if lo <= o < hi:
            return f"{lo:.2f}-{min(hi, 1.0):.2f}"
    return "?"


def selected(part: str, sel: str) -> list[dict]:
    """The sentences of one selection, with their judgments and ranks."""
    choices = _choices(part)
    ranks = json.loads(_path("search", part).read_text(encoding="utf-8"))["by_sentence"]
    rows = []
    for s in load_sentences(part):
        ch = choices[s["key"]]
        c = s["candidates"][ch[sel]]
        a, b = ch.get(f"{sel}_A") or {}, ch.get(f"{sel}_B") or {}
        rows.append({**c, "key": s["key"], "series": s["series"], "position": ch[sel] + 1,
                     "reason": a.get("reason", "unanswered"), "match": b.get("match", "unanswered"),
                     "ranks": ranks[f"{s['series']}|{c['masked']}"]})
    return rows


def report(part: str) -> str:
    names = ["edi"] + ENGINES
    head = "| Group | Sentences | " + " | ".join(LABELS.get(n, n) for n in names) + " |"
    sep = "|---|---:|" + "---:|" * len(names)

    def line(label, group):
        return f"| {label} | {len(group)} | " + " | ".join(
            str(sum(_found(x["ranks"][n]) for x in group)) for n in names) + " |"

    L = [f"# Citation set, {part} part: results for selections R and J", "",
         f"Found = the dataset's series in the top {FOUND_TOP}. Development part only; not a test. "
         "R: the first candidate sentence of the ranking. J: the first of the top "
         f"{JUDGE_CANDIDATES} candidates judge B says refers to the dataset.", ""]
    per = {sel: selected(part, sel) for sel in SELECTIONS}
    L += ["## The two selections", "", head, sep]
    for sel, rows in per.items():
        primary = [x for x in rows if x["reason"] == "describes" and x["match"] == "yes"]
        L += [line(f"{sel}: all", rows), line(f"{sel}: primary (describes, refers to this dataset)", primary)]
    differ = sum(a["masked"] != b["masked"] for a, b in zip(per["R"], per["J"]))
    L += ["", f"J chose a different sentence from R for {differ} of {len(per['R'])} pairs.", ""]
    for sel, rows in per.items():
        L += [f"## Selection {sel} ({SELECTIONS[sel]})", "", head, sep]
        primary = [x for x in rows if x["reason"] == "describes" and x["match"] == "yes"]
        L.append(line("All sentences", rows))
        L.append(line("Primary (describes, and refers to this dataset)", primary))
        for reason in REASONS:
            L.append(line(f"Reason: {reason}", [x for x in rows if x["reason"] == reason]))
        for m in MATCHES:
            L.append(line(f"Refers to this dataset: {m}", [x for x in rows if x["match"] == m]))
        for lo, _ in OVERLAP_GROUPS:
            g = _group(lo)
            L.append(line(f"Word overlap {g}",
                          [x for x in rows if x["overlap"] is not None and _group(x["overlap"]) == g]))
        L += ["", "Against EDI's search, primary sentences (higher / lower / tied):", ""]
        for n in ENGINES:
            hi = lo = 0
            for x in primary:
                e, o = x["ranks"]["edi"] or DEPTH + 1, x["ranks"][n] or DEPTH + 1
                hi += o < e
                lo += o > e
            L.append(f"- {LABELS.get(n, n)}: {hi} / {lo} / {len(primary) - hi - lo}")
        L.append("")
    L += ["## Every pair", ""]
    for r, j in zip(per["R"], per["J"]):
        for sel, x in (("R", r), ("J", j)):
            if sel == "J" and x["masked"] == r["masked"]:
                L.append("  - J: the same sentence")
                continue
            rk = ", ".join(f"{LABELS.get(n, n)} {x['ranks'][n] or '-'}" for n in names)
            L += [f"- {x['series']}" if sel == "R" else "",
                  f"  - {sel} (candidate {x['position']}, {x['kind']}, {x['reason']}, refers: {x['match']}, "
                  f"overlap {x['overlap']}): {x['masked']}",
                  f"    - ranks: {rk}"]
    text = "\n".join(l for l in L if l is not None) + "\n"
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
