"""Load the corpus and build the text each engine indexes.

`data/records.json` is the baseline's copy of the archive, fetched with
`python -m edisearch.baseline fetch` (see data/baselines/), so nothing here
needs the network or a model. `rebuild()` makes it from your own download
instead (data/eml/, filled by `python -m hf_search.harvest`).
"""

from __future__ import annotations

import re

from hf_search import eml
from hf_search.paths import EML_CACHE, RECORDS
from hf_search.settings import FIELD_WEIGHTS, SEMANTIC_DOC_CHARS

_CACHE: list | None = None
FETCH = "python -m edisearch.baseline fetch"


def load(refresh: bool = False, verbose: bool = False) -> list:
    """Every parsed dataset of the baseline (data/records.json). Cached in memory;
    refresh=True reads the file again. It never parses the download by itself:
    a missing file stops with the fetch command, so nobody silently gets a
    different archive than the baseline."""
    global _CACHE
    if _CACHE is not None and not refresh:
        return _CACHE
    if not RECORDS.exists():
        raise SystemExit(
            f"No Harvard Forest records at {RECORDS}.\n"
            f"Fetch the baseline: {FETCH}\n"
            f"Or make them from your own download: python -m hf_search.harvest --replace-baseline")
    _CACHE = eml.read_json(RECORDS)
    if verbose:
        print(f"loaded {len(_CACHE)} datasets")
    return _CACHE


def rebuild(verbose: bool = False) -> list:
    """Parse your own download (data/eml/) and write it over data/records.json.
    Asked for explicitly only: the result is no longer the baseline's copy."""
    global _CACHE
    if not any(EML_CACHE.glob("hf*.xml")):
        raise SystemExit(f"No downloaded EML in {EML_CACHE}. Run: python -m hf_search.harvest")
    _CACHE = eml.parse_dir(EML_CACHE, verbose=verbose)
    eml.write_json(_CACHE, RECORDS)
    return _CACHE


# A dataset's title is a far stronger relevance signal than one of its 344
# attribute names, but flat TF-IDF treats them alike -- which is why an
# unweighted index ranked hf206 ("Microclimate at ... Towers") seventh for
# "microclimate hemlock tower". Repeating high-value fields is the standard way
# to weight fields inside a single TF-IDF space. The weights: FIELD_WEIGHTS in hf_search/settings.toml.


def lexical_doc(rec) -> str:
    """Text for the TF-IDF index.

    Attribute DEFINITIONS are deliberately excluded, and this was tested both
    ways: folding them in dropped recall@5 from 0.90 to 0.80 and pushed hf206
    from rank 1 to rank 9. Its 344 definitions span soil moisture, wind, air and
    soil temperature, so adding them dilutes any one signal and TF-IDF's length
    normalisation then penalises the document for being long.

    Definitions are indexed separately at attribute granularity by
    `attribute_docs()`; a match there promotes the parent dataset.
    """
    w = FIELD_WEIGHTS
    parts = [(rec.title + " ") * w["title"],
             (" ".join(rec.keywords) + " ") * w["keywords"],
             (rec.abstract + " ") * w["abstract"]]
    for t in rec.tables:
        parts.append((t.description + " ") * w["table"])
        # Filenames carry signal found nowhere else: hf069 is titled "Biomass
        # Inventories" and never says LAI or litterfall, but its tables are
        # hf069-01-lai-plot.csv and hf069-05-litter.csv.
        parts.append(re.sub(r"[-_.]", " ", t.filename) + " ")
        parts.append(" ".join(a.name for a in t.attributes))
    return "\n".join(p for p in parts if p.strip())


def attribute_docs(rec) -> list[tuple[str, str]]:
    """One short document per DISTINCT attribute definition.

    Deduplicated: hf206's six understory PAR sensors share one sentence, and six
    copies would inflate its weight without adding information.
    """
    out, seen = [], set()
    for t in rec.tables:
        for a in t.attributes:
            d = (a.definition or "").strip()
            if not d or d.lower() in seen:
                continue
            seen.add(d.lower())
            unit = f" ({a.unit})" if a.unit else ""
            out.append((f"{t.filename}::{a.name}", f"{a.name}{unit}: {d}"))
    return out


def semantic_doc(rec, limit: int = SEMANTIC_DOC_CHARS) -> str:
    """Text that gets embedded.

    Includes column definitions, unlike `lexical_doc`. Tested: abstract-only
    scored 0.14 on paraphrase queries against 0.43 with definitions included --
    the columns carry real signal for a dense encoder even though they hurt
    TF-IDF. The two indexes want different text, which is why they build it
    separately instead of sharing one function.
    """
    parts = [rec.title, ", ".join(rec.keywords), rec.abstract]
    seen, defs = set(), []
    for t in rec.tables:
        for a in t.attributes:
            d = (a.definition or "").strip()
            if d and d.lower() not in seen:
                seen.add(d.lower())
                defs.append(d)
    parts.append(" ".join(defs))
    return "\n".join(p for p in parts if p)[:limit]


def stats(records=None) -> dict:
    recs = records or load()
    return {
        "datasets": len(recs),
        "tables": sum(len(r.tables) for r in recs),
        "attributes": sum(len(t.attributes) for r in recs for t in r.tables),
    }


if __name__ == "__main__":
    for k, v in stats().items():
        print(f"{k:14s} {v:>8,}")
