"""The curated set: the 26 questions written by the author, the single list of them.

    data/testset_curated.jsonl     one question per line

Fields of each line:

| Field | Meaning |
|---|---|
| number | its number in Appendix B of the paper (1-26) |
| group | hf-metadata-terms, hf-paraphrased, edi-comparison or citing-papers (tables B1-B4) |
| question | the text exactly as searched, spacing errors of the text extraction included |
| targets | the EDI series accepted as the answer (any one counts) |
| matching_metadata | the parts of the target's metadata the question refers to, in target order |
| source | hand-written, earlier EDI comparison, citing paper, or shortened |
| provenance | where it came from: same_data_as (paraphrases), recorded_in, shortened_from, or the citing paper (query_id, citing_doi, cited_as, location) |
| written_by | who wrote the question |

Every measurement reads the questions from here: edisearch.measure.portal (EDI
and every engine), the Harvard Forest benchmark (hf_search.benchmark, groups
hf-metadata-terms and hf-paraphrased) and the measurements built on them.

Adding a sentence from a citing paper: it arrives through edisearch.evalset.build
(data/queries.jsonl and data/qrels.jsonl, local files, not committed), but is
searched only after it is added to data/testset_curated.jsonl, with its judged
target and its query_id in provenance. tests/test_curated.py fails until it is,
where those local files exist. edisearch.measure.run reads the citation
sentences from here too.
"""

from __future__ import annotations

import json

from hf_search.paths import DATA

PATH = DATA / "testset_curated.jsonl"
GROUPS = ("hf-metadata-terms", "hf-paraphrased", "edi-comparison", "citing-papers")


def load() -> list[dict]:
    """The curated questions, in Appendix B order."""
    return [json.loads(line) for line in PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def hf_id(series_id: str) -> str:
    """knb-lter-hfr.4 -> hf004, the id of the same dataset in the Harvard Forest archive."""
    scope, ident = series_id.rsplit(".", 1)
    if scope != "knb-lter-hfr":
        raise ValueError(f"{series_id} is not a Harvard Forest dataset")
    return f"hf{int(ident):03d}"


def harvard_forest(group: str) -> list[tuple[str, set[str]]]:
    """(question, Harvard Forest archive ids) of one Harvard Forest group, in order."""
    if not group.startswith("hf-"):
        raise ValueError(f"{group} is not a Harvard Forest group")
    return [(q["question"], {hf_id(t) for t in q["targets"]}) for q in load() if q["group"] == group]
