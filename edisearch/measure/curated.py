"""Appendix B of the paper (its introduction and tables B1-B4), rendered from data/testset_curated.jsonl.

    python -m edisearch.measure.curated            print the tables

The questions are hf_search.curated's; this module adds what only the EDI corpus
knows: each target's DOI and title in the data baseline (data/records.jsonl.gz).
Titles are printed without a final period (the baseline title of knb-lter-pie.539
ends "Rowley, MA."; Appendix B prints "Rowley, MA").
tests/test_curated.py checks that the paper's Appendix B equals this text.
"""

from __future__ import annotations

import gzip
import json
import sys

from hf_search import curated
from edisearch.index import store

HEADING = "## Appendix B. The curated questions"
SPACING_ERRORS = (23, 25)   # questions whose text keeps the spacing errors of the text extraction


def intro(questions: list[dict]) -> str:
    """The paragraph before table B1."""
    multi = [q for q in questions if len(q["targets"]) > 1]
    words = {2: "two", 3: "three", 4: "four"}
    accepted = " ".join(f"Any of the {words.get(len(q['targets']), len(q['targets']))} datasets listed is "
                        f"accepted for question {q['number']}; its metadata strings are quoted in the "
                        "same order." for q in multi)
    return (f"The {len(questions)} questions of the curated set (Section 2.3), each with its target dataset. "
            "Datasets are identified by their EDI series; each link leads to the revision in the data "
            "snapshot. \"Matching metadata\" quotes the parts of the dataset's metadata that the question "
            f"refers to. {accepted} Questions are printed exactly as they were searched, including spacing "
            f"errors from the text extraction in questions {SPACING_ERRORS[0]} and {SPACING_ERRORS[1]}.")


HEADINGS = {
    "hf-metadata-terms": "**B1. Harvard Forest datasets, in metadata terms ({n} questions)**",
    "hf-paraphrased": ("**B2. Harvard Forest datasets, paraphrased ({n} questions).** "
                       "The last column gives the question in B1 that asks for the same data."),
    "edi-comparison": "**B3. Further questions in metadata terms ({n} questions)**",
    "citing-papers": ("**B4. Sentences from papers that cite an EDI dataset "
                      "({cited} sentences and {shortened} shortened versions)**"),
}
COLUMNS = {
    "hf-metadata-terms": ["No.", "Question", "Target dataset", "Matching metadata"],
    "hf-paraphrased": ["No.", "Question", "Target dataset", "Matching metadata", "Same data as"],
    "edi-comparison": ["No.", "Question", "Target dataset", "Matching metadata"],
    "citing-papers": ["No.", "Question", "Target dataset", "Matching metadata", "Source of the sentence"],
}


def baseline_series() -> dict[str, dict]:
    """series id -> {doi, title} of the package in the data baseline."""
    with gzip.open(store.RECORDS_PACKED, "rt", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    # Titles are printed without a final period (one title, knb-lter-pie.539, has one).
    return {r["series_id"]: {"doi": r["doi"], "title": r["title"].removesuffix(".")} for r in rows}


def _last_column(q: dict) -> list[str]:
    p = q["provenance"]
    if q["group"] == "hf-paraphrased":
        return [", ".join(map(str, p["same_data_as"])) or "none"]
    if q["group"] == "citing-papers":
        if q["source"] == "shortened":
            return [f"Shortened version of question {p['shortened_from']}"]
        return [f"[{p['cited_as']}](https://doi.org/{p['citing_doi']}), {p['location']}"]
    return []


def appendix(questions: list[dict] | None = None, packages: dict | None = None) -> str:
    """The introduction and tables B1-B4 as markdown, as printed in Appendix B (after its heading)."""
    questions = questions if questions is not None else curated.load()
    packages = packages if packages is not None else baseline_series()
    blocks = [intro(questions)]
    for group in curated.GROUPS:
        qs = [q for q in questions if q["group"] == group]
        heading = HEADINGS[group].format(
            n=len(qs), cited=sum(q["source"] == "citing paper" for q in qs),
            shortened=sum(q["source"] == "shortened" for q in qs))
        cols = COLUMNS[group]
        lines = [heading, "", "| " + " | ".join(cols) + " |",
                 "|---:|" + "---|" * (len(cols) - 1)]
        for q in qs:
            targets = "; ".join(f"[{t}](https://doi.org/{packages[t]['doi']}), {packages[t]['title']}"
                                for t in q["targets"])
            meta = "; ".join(f'"{m}"' for m in q["matching_metadata"])
            cells = [str(q["number"]), q["question"], targets, meta] + _last_column(q)
            lines.append("| " + " | ".join(cells) + " |")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(appendix(), end="")
