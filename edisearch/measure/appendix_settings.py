"""Appendix C of the paper (tables C1-C3), rendered from hf_search/settings.toml.

    python -m edisearch.measure.appendix_settings      print the appendix

C1 is every [search.*] setting, C2 every [evaluation.*] setting, C3 every
[models.*] entry, in the file's order, except entries with appendix = false. "Setting" is each entry's label; "What it
controls" is its controls text without the final parenthesis naming the code;
"How it was set" is derived from chosen_on (how_set). Two pairs share a row:
the places for column-definition matches (COLUMN_PLACES_MIN, COLUMN_PLACES_DIVISOR),
and the bootstrap resamples and their seed.
Values are the file's, never HF_SEARCH_EMBED_MODEL's.
tests/test_settings.py checks that the paper's Appendix C equals this text.
"""

from __future__ import annotations

import sys

from hf_search.settings import SETTINGS

HEADING = "## Appendix C. Settings"
# Every file the appendix names is a link relative to the paper's folder, reports/.
SETTINGS_LINK = "[hf_search/settings.toml](../hf_search/settings.toml)"
INTRO = ("Every setting of the search engines and of the evaluation, and the embedding and language "
         f"models of the search side, as kept in the code repository ({SETTINGS_LINK}, from which this "
         "appendix is generated), in Tables C1–C3.")
TITLES = {"search": "**Table C1. Search settings**", "evaluation": "**Table C2. Evaluation settings**",
          "models": "**Table C3. Models**"}

# name -> (the entry it shares a row with, whose label the row takes, value of the row)
PAIRS = {
    "COLUMN_PLACES_MIN": ("COLUMN_PLACES_DIVISOR", "COLUMN_PLACES_MIN",
                          lambda a, b: f"max({a}, ⌊n/{b}⌋)"),
    "BOOTSTRAP_SEED": ("BOOTSTRAP_RESAMPLES", "BOOTSTRAP_RESAMPLES", lambda seed, n: f"{n:,}, seed {seed}"),
}
SECOND = {other for other, _, _ in PAIRS.values()}


def in_appendix(entry: dict) -> bool:
    return entry.get("appendix", True)


def how_set(entry: dict) -> str:
    """How a search setting was set, in the paper's words, from its chosen_on."""
    c = entry["chosen_on"].lower()
    if "standard default" in c:
        return "standard default"
    if c.startswith("search tuning set"):
        return "chosen on test questions (Section 2.5)"
    if c.startswith("set by hand"):
        return "set by hand"
    if c in ("not recorded", "none") or c.startswith(("not investigated", "not tuned")):
        return "set by hand, not tuned"
    raise ValueError(f"no wording for chosen_on {entry['chosen_on']!r}")


def plain(controls: str) -> str:
    """The controls text without its final parenthesis when that names the code."""
    if not controls.endswith(")"):
        return controls
    depth = 0
    for i in range(len(controls) - 1, -1, -1):
        depth += {")": 1, "(": -1}.get(controls[i], 0)
        if depth == 0:
            inner = controls[i + 1:-1]
            if "hf_search" in inner or "edisearch" in inner:
                return controls[:i].rstrip()
            return controls
    return controls


def value(name: str, v) -> str:
    if name == "TOKEN_RE":
        return f"`{v}`"
    if name == "TFIDF_NGRAM_RANGE":
        return f"{v[0]}–{v[1]} words"
    if name == "FOUND_TOP":
        return f"top {v}"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, dict):
        if all(isinstance(x, int) for x in v.values()):
            return ", ".join(f"{k} {x}" for k, x in v.items())
        return ", ".join(f"`{k}={x}`" for k, x in v.items())
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    if isinstance(v, int) and "SEED" not in name:
        return f"{v:,}"
    return str(v)


def _rows(section: str) -> list[tuple[str, str, dict]]:
    """(label, value, entry) per row: an entry, or a pair sharing one row."""
    entries = SETTINGS[section]
    rows = []
    for name, e in entries.items():
        if name in SECOND or not in_appendix(e):
            continue
        if name in PAIRS:
            other, label_of, fmt = PAIRS[name]
            rows.append((entries[label_of]["label"], fmt(e["value"], entries[other]["value"]), e))
        else:
            rows.append((e["label"], value(name, e["value"]), e))
    return rows


def appendix() -> str:
    blocks = [HEADING, INTRO]
    lines = [TITLES["search"], "", "| Setting | Value | What it controls | How it was set |",
             "|---|---|---|---|"]
    lines += [f"| {lab} | {val} | {plain(e['controls'])} | {how_set(e)} |" for lab, val, e in _rows("search")]
    blocks.append("\n".join(lines))
    lines = [TITLES["evaluation"], "", "| Setting | Value | What it controls |", "|---|---|---|"]
    lines += [f"| {lab} | {val} | {plain(e['controls'])} |" for lab, val, e in _rows("evaluation")]
    blocks.append("\n".join(lines))
    lines = [TITLES["models"], "", "| Model | Used for | Size | How it is run |", "|---|---|---|---|"]
    lines += [f"| {e['label']}{'' if e['label'] == e['value'] else f' (`{e["value"]}`)'} | "
              f"{e['used_for']} | {e['size']} | {e['access']} |" for e in SETTINGS["models"].values()
              if in_appendix(e)]
    blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(appendix(), end="")
