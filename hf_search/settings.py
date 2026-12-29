"""Loads the settings of hf_search/settings.toml; holds no values itself.

    python -m hf_search.settings          print the settings as three tables (markdown)

Every tuned or chosen setting (search, test sets, evaluation) is a table of
settings.toml, with its value and how it was chosen. This module exposes each
value as a module-level constant of the same name (from hf_search.settings
import RRF_K): TOML arrays become tuples, tables become dicts.

One exception to "the file decides": the environment variable
HF_SEARCH_EMBED_MODEL, when set, replaces EMBED_MODEL.

Why in hf_search: edisearch imports hf_search, so a module both read must sit
here. It imports nothing from either package, so it is never part of an import cycle.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

PATH = Path(__file__).with_name("settings.toml")
FIELDS = ("value", "controls", "range", "chosen_on", "evidence")
SECTIONS = {"search": "Search", "test_sets": "Test sets", "evaluation": "Evaluation"}

with PATH.open("rb") as _f:
    SETTINGS: dict[str, dict[str, dict]] = tomllib.load(_f)


def _python(value):
    if isinstance(value, list):
        return tuple(_python(v) for v in value)
    if isinstance(value, dict):
        return {k: _python(v) for k, v in value.items()}
    return value


for _section in SETTINGS.values():
    for _name, _entry in _section.items():
        globals()[_name] = _python(_entry["value"])

EMBED_MODEL = os.environ.get("HF_SEARCH_EMBED_MODEL", EMBED_MODEL)  # noqa: F821 (set from the TOML above)


def table(section: str) -> str:
    """One section of the settings as a markdown table, with the values the code uses."""
    lines = ["| # | Setting | Value | Controls | Range investigated | Chosen on | Evidence |",
             "|---:|---|---|---|---|---|---|"]
    for i, (name, e) in enumerate(SETTINGS[section].items(), 1):
        lines.append(f"| {i} | {name} | {globals()[name]!r} | {e['controls']} | {e['range']} | "
                     f"{e['chosen_on']} | {e['evidence']} |")
    return "\n".join(lines)


if __name__ == "__main__":
    for key, title in SECTIONS.items():
        print(f"## {title}\n\n{table(key)}\n")
