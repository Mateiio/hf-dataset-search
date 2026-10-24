"""Where the EDI corpus lives.

Same pattern as `hf_search.paths`: resolved relative to the repo, overridable
with one environment variable so the raw EML cache can sit on another drive.
The Harvard Forest files under `data/` are untouched; EDI gets its own names.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATA = Path(os.environ.get("EDISEARCH_DATA", ROOT / "data"))
REPORTS = ROOT / "reports"

RAW = DATA / "raw"                       # raw EML by scope, not shipped
RECORDS = DATA / "records.jsonl"         # parsed EDI corpus, one JSON per line
EVALSET = DATA / "evalset"               # citation links, full text cache, candidates
FULLTEXT = EVALSET / "fulltext"          # one folder per citing DOI, not shipped

USER_AGENT = ("hf-dataset-search/edisearch (research metadata index; "
              "https://github.com/Mateiio/hf-dataset-search)")
