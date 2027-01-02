"""What the AI-written questions look like, as a guide for the person who reads them.

    python -m edisearch.measure.question_analysis     writes local/expansion/question-analysis.md

A companion to edisearch.measure.question_report (numbers and the skim sample). This one
compares the paraphrased questions of the new sets (data/testset_expansion.md) with the 7
paraphrased questions the author wrote for Harvard Forest datasets (data/testset_curated.jsonl)
and with the two earlier AI sets, and points to the questions most worth reading:

- length and specificity: words per question, and the share that carry a year, a number or
  a capitalised name after the first word;
- openings: how questions begin ("how", "what", a noun phrase), and the most used openings;
- the paraphrase dialect: words that paraphrased questions use often and dataset metadata
  rarely (share of questions using the word against the share of the 10,772 datasets whose
  title, keywords and abstract use it), the words a searcher may or may not share;
- meaning kept: for the training and validation sets only, the bge-m3 cosine between a
  dataset's two questions (metadata terms and paraphrased); the lowest pairs are where a
  paraphrase may have drifted to other data. No dataset is searched and no test question is
  embedded (data/testset_expansion.md, Step 3: the questions are read before they are used).

Needs Ollama with bge-m3 for the meaning section; without it, that section says so.
Regenerable; not tracked.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from statistics import mean, median

import numpy as np

from edisearch.measure import testset
from edisearch.paths import DATA, ROOT

OUT = ROOT / "local" / "expansion" / "question-analysis.md"
NEW = ["train", "validation", "test"]
EARLIER = ["first", "heldout"]
EMBEDDED = ["train", "validation"]       # never the test set (see the docstring)
TOP = 12
LOW_PAIRS = 12
DIALECT_MIN = 8                           # a word is listed only if this many paraphrases use it
_YEAR = re.compile(r"\b(?:1[89]|20)\d{2}\b")
_NUMBER = re.compile(r"\d")
_WORD = re.compile(r"[a-z][a-z'\-]+")


def human_paraphrases() -> list[str]:
    rows = [json.loads(l) for l in (DATA / "testset_curated.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r["question"] for r in rows if r["group"] == "hf-paraphrased"]


def paraphrases(which: str) -> list[str]:
    return [q["different_words"] for q in testset.load_questions(which)]


def label(which: str) -> str:
    return {"human": "author, Harvard Forest (7)"}.get(which, testset.SET_LABELS.get(which, which))


def _named(q: str) -> bool:
    """A capitalised word after the first: a place, a taxon, an agency."""
    words = q.split()[1:]
    return any(w[:1].isupper() and not w.isupper() for w in words)


def shape(texts: list[str]) -> dict:
    n = [len(t.split()) for t in texts]
    return {"n": len(texts), "words": mean(n), "median": median(n), "min": min(n), "max": max(n),
            "year": mean(bool(_YEAR.search(t)) for t in texts),
            "number": mean(bool(_NUMBER.search(t)) for t in texts),
            "named": mean(_named(t) for t in texts),
            "question_mark": mean(t.rstrip().endswith("?") for t in texts),
            "wh": mean(t.lower().split()[0] in {"how", "what", "which", "where", "when", "why", "who", "are", "is", "do", "does"}
                       for t in texts if t.split())}


def openings(texts: list[str], k: int = 2) -> Counter:
    return Counter(" ".join(t.lower().split()[:k]) for t in texts if t.split())


def dialect(texts: list[str], records) -> list[tuple[str, int, float, float]]:
    """Words paraphrases use often and metadata rarely: (word, questions, share in questions, share in datasets)."""
    q_use = Counter(w for t in texts for w in set(_WORD.findall(t.lower())) if w not in testset._STOP)
    docs = Counter()
    for r in records:
        docs.update(set(_WORD.findall(" ".join([r.title, r.abstract, " ".join(r.keywords)]).lower())))
    n_q, n_d = len(texts), len(records)
    rows = [(w, c, c / n_q, docs[w] / n_d) for w, c in q_use.items() if c >= DIALECT_MIN]
    return sorted(rows, key=lambda r: -(r[2] / (r[3] + 1 / n_d)))[:TOP]


def meaning(which: str) -> list[tuple[float, dict]] | str:
    """(cosine between the two questions, question) for each dataset of the set."""
    from hf_search import ollama
    qs = testset.load_questions(which)
    texts = [t for q in qs for t in (q["own_words"], q["different_words"])]
    try:
        vecs = []
        for i in range(0, len(texts), 64):
            vecs += ollama.embed(texts[i:i + 64])
    except Exception as e:                                   # noqa: BLE001
        return f"not computed: bge-m3 is not available ({type(e).__name__})"
    v = np.asarray(vecs, dtype=np.float32)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    cos = (v[0::2] * v[1::2]).sum(axis=1)
    return sorted(zip(map(float, cos), qs), key=lambda x: x[0])


def near_duplicates(which: str) -> list[tuple[float, str, str]]:
    """Paraphrased questions of one set that share most of their content words."""
    qs = [(q["different_words"], testset.content_words(q["different_words"])) for q in testset.load_questions(which)]
    out = []
    for i in range(len(qs)):
        for j in range(i + 1, len(qs)):
            a, b = qs[i][1], qs[j][1]
            if a and b:
                s = len(a & b) / len(a | b)
                if s >= 0.5:
                    out.append((s, qs[i][0], qs[j][0]))
    return sorted(out, reverse=True)


def _rewording_note() -> str:
    """How many paraphrases went through the rewording pass, and what it did to their length."""
    from edisearch.measure import write_questions
    if not write_questions.REWORDING.exists():
        return ""
    rw = [json.loads(l) for l in write_questions.REWORDING.read_text(encoding="utf-8").splitlines() if l.strip()]
    draft = mean(len(r["draft"].split()) for r in rw)
    final = mean(len((r["reworded"] if r["kept"] == "reworded" else r["draft"]).split()) for r in rw)
    return (f"{len(rw)} of the {sum(len(testset.load_questions(w)) for w in NEW)} paraphrases were reworded "
            f"(Step 3a), but their first drafts were already {draft:.1f} words long ({final:.1f} after "
            "rewording), so the length comes from the writing, not the rewording; why the writer wrote "
            "longer questions this time is not known.")


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def report() -> str:
    from edisearch.index import store
    records = store.load_records()
    by = testset.by_series()
    groups = {"human": human_paraphrases(), **{w: paraphrases(w) for w in EARLIER + NEW}}
    groups = {k: v for k, v in groups.items() if v}
    shapes = {k: shape(v) for k, v in groups.items()}
    new_all = [t for w in NEW for t in groups.get(w, [])]
    ai_shape, hu = shape(new_all), shapes["human"]

    L = ["# What the AI-written questions look like", "",
         "A guide for reading the paraphrased questions of the new sets: how they differ from questions a "
         "person wrote, where they repeat themselves, and which ones are most worth checking. Numbers are "
         "computed from the question files; nothing here searched a dataset. Companion to "
         "[question-report.md](question-report.md), which has the overlaps and the skim sample.", ""]

    # ------------------------------------------------------------ findings first
    opens = openings(new_all)
    top_o, top_n = opens.most_common(1)[0]
    dia = dialect(new_all, records)
    dia_words = {w for w, *_ in dia}
    dia_share = mean(bool(dia_words & set(_WORD.findall(t.lower()))) for t in new_all)
    earlier = shape([t for w in EARLIER for t in groups.get(w, [])])
    dups = [d for w in NEW if w in groups for d in near_duplicates(w)]
    only_numbers = sum(re.sub(r"\d+", "#", a) == re.sub(r"\d+", "#", b) for _, a, b in dups)
    L += ["## In short", "",
          f"1. The AI paraphrases are long and specific: {ai_shape['words']:.1f} words on average "
          f"(median {ai_shape['median']:.0f}), against {hu['words']:.1f} for the author's 7; "
          f"{pct(ai_shape['year'])} carry a year and {pct(ai_shape['named'])} a capitalised name "
          f"(the author's: {pct(hu['year'])} and {pct(hu['named'])}). They give a search engine more "
          "to match than the author's questions do.",
          f"2. They are longer than the earlier AI sets' paraphrases ({earlier['words']:.1f} words, "
          f"{pct(earlier['year'])} with a year), although the writer and its rules are the same. " + _rewording_note() +
          " Results on the earlier sets may therefore not carry over, and the new questions may be easier to search.",
          f"3. No template dominates: the most used opening, \"{top_o}\", begins {top_n} of {len(new_all)}; "
          f"{pct(ai_shape['question_mark'])} end with a question mark and {pct(ai_shape['wh'])} open with a "
          "question word, so most are noun phrases, as typed into a search box.",
          "4. There is a mild dialect of plain compounds standing in for the metadata's terms (" +
          ", ".join(f"\"{w}\"" for w, *_ in dia[:5]) + f"): each is in at most {pct(max(r[2] for r in dia))} "
          f"of the questions, and {pct(dia_share)} use at least one of the {len(dia)} listed below.",
          f"5. The paraphrases keep their meaning. The lowest-cosine pairs below turn out, on reading, to "
          "be faithful paraphrases: the cosine is low because the question in metadata terms is mostly "
          "names and acronyms.",
          f"6. {len(dups)} pairs of paraphrased questions share at least half of their words; {only_numbers} of "
          "them differ only in a year or number: yearly datasets of the same series, which a search can "
          "tell apart only by the year.", ""]

    # ------------------------------------------------------------ length and specificity
    L += ["## Length and specificity", "",
          "| Paraphrased questions | n | Words (mean / median, range) | With a year | With a number | With a name | Ends with ? | Opens with a question word |",
          "|---|---:|---|---:|---:|---:|---:|---:|"]
    for k, s in shapes.items():
        L.append(f"| {label(k)} | {s['n']} | {s['words']:.1f} / {s['median']:.0f} ({s['min']}-{s['max']}) | "
                 f"{pct(s['year'])} | {pct(s['number'])} | {pct(s['named'])} | {pct(s['question_mark'])} | {pct(s['wh'])} |")
    L += ["", "The author's questions: " + "; ".join(f"\"{q}\"" for q in groups["human"]) + ".", ""]

    # ------------------------------------------------------------ openings
    L += ["## How they open", "", "The most used first two words of the paraphrased questions, per set:", "",
          "| Opening | " + " | ".join(label(w) for w in NEW if w in groups) + " |",
          "|---|" + "---:|" * sum(w in groups for w in NEW)]
    per = {w: openings(groups[w]) for w in NEW if w in groups}
    total = Counter()
    for c in per.values():
        total.update(c)
    for o, _ in total.most_common(TOP):
        L.append(f"| {o} | " + " | ".join(str(per[w][o]) for w in per) + " |")
    L += ["", "A run of the same opening is a template, not a way people search; the reading can check "
          "whether the template makes the questions sound alike.", ""]

    # ------------------------------------------------------------ dialect
    L += ["## The paraphrase dialect", "",
          "Words that the new sets' paraphrased questions use far more often than dataset metadata does "
          f"(used by at least {DIALECT_MIN} questions): the plain words that replace the metadata's terms.", "",
          "| Word | Questions using it | Share of questions | Share of the 10,772 datasets | Example |", "|---|---:|---:|---:|---|"]
    for w, c, sq, sd in dia:
        ex = next(t for t in new_all if re.search(rf"\b{re.escape(w)}\b", t.lower()))
        L.append(f"| {w} | {c} | {pct(sq)} | {100 * sd:.1f}% | {ex} |")
    L.append("")

    # ------------------------------------------------------------ meaning kept
    L += ["## Does the paraphrase still ask for the same data?", "",
          "The bge-m3 cosine between a dataset's two questions, in metadata terms and paraphrased "
          "(training and validation only; the test questions are not embedded). A low cosine can mean "
          "a good paraphrase (other words, same data) or a drift (other data); the lowest pairs are the "
          "ones to read.", ""]
    lows = []
    for w in EMBEDDED:
        if w not in groups:
            continue
        m = meaning(w)
        if isinstance(m, str):
            L += [f"{label(w).capitalize()}: {m}.", ""]
            continue
        c = [x for x, _ in m]
        L.append(f"- {label(w).capitalize()}: median {median(c):.2f}, lowest {c[0]:.2f}, "
                 f"{sum(x < 0.5 for x in c)} of {len(c)} below 0.50.")
        lows += [(x, w, q) for x, q in m[:LOW_PAIRS // 2]]
    if lows:
        L += ["", "| Cosine | Set | Dataset title | Metadata terms | Paraphrased |", "|---:|---|---|---|---|"]
        for x, w, q in sorted(lows, key=lambda t: t[0]):
            t = by[q["dataset"]].title if q["dataset"] in by else q["dataset"]
            L.append(f"| {x:.2f} | {label(w)} | {t} | {q['own_words']} | {q['different_words']} |")
    L.append("")

    # ------------------------------------------------------------ near duplicates
    L += ["## Questions that could be confused", "",
          "Paraphrased questions of the same set that share at least half of their content words. Two such "
          "questions on different datasets are fair (the datasets are alike), but each counts one target, so "
          "a search that returns the other dataset first is scored as missing it.", ""]
    for w in NEW:
        d = near_duplicates(w) if w in groups else []
        L.append(f"- {label(w).capitalize()}: {len(d)} pairs" + (":" if d else "."))
        for s, a, b in d[:3]:
            L.append(f"  - {s:.2f}: \"{a}\" / \"{b}\"")
    L.append("")

    # ------------------------------------------------------------ reading guide
    L += ["## What to look for when reading the sample", "",
          "1. Would a researcher who has not seen the dataset ask for it this way? The length and the "
          "years and regions (first table) are the clearest difference from the author's own questions.",
          "2. Are the dialect words (table above) words that people in the field use, or only words that "
          "avoid the metadata's terms?",
          "3. Does the paraphrase ask for the same data as its twin in metadata terms? The pairs with the "
          "lowest cosine are the ones to check first.",
          "4. Do several questions sound alike because of a shared template (the openings table)?",
          "5. Anything that should change before the questions are committed is raised now: after the "
          "commit the test file is fixed (data/testset_expansion.md, Step 3).", ""]
    return "\n".join(L)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(report(), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT).as_posix()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
