"""Compare what a re-run script printed with what it printed when the run was made.

Some differences say nothing about the analysis, so `compare()` allows these
four, each only in the narrow form described, and reports which it needed:

- "folder paths": the absolute path of the run folder, of the data cache
  (data/answer-cache) or of the repository, which differ by machine and because
  re-runs happen in runs/_rerun/<run>. Each is replaced by <OUT>, <DATA> or
  <REPO>. Any other path, and anything after these prefixes (file names,
  subfolders), must still match.
- "run date": the Date: and Time: lines of a statsmodels results table, which
  show when the script ran. Dates in the data are not touched.
- "memory addresses": "<... object at 0x7f3a...>", which change every run.
- "last digits": decimal numbers are compared to 12 significant digits, as
  different numpy/scipy builds round the last bits differently.

Everything else must match exactly.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

ALLOWANCES = ("folder paths", "run date", "memory addresses", "last digits")

_SEP = r"[\\/]+"
_PATH_START = r"(?:[A-Za-z]:|(?<![\w.])/)" + _SEP      # C:\ or C:\\ or a leading /
_PATH_CHAR = r"[^\s'\"<>|,;()\[\]]"


def _paths(text: str, run_names) -> str:
    names = "|".join(re.escape(n) for n in run_names)
    out = re.compile(_PATH_START + _PATH_CHAR + r"*?" + f"(?:{names})" + r"(?=[\\/'\"\s,)\]]|$)",
                     re.I | re.M)
    data = re.compile(_PATH_START + _PATH_CHAR + r"*?" + r"data" + _SEP + r"answer-cache"
                      + r"(?=[\\/'\"\s,)\]]|$)", re.I | re.M)
    repo = re.compile(_PATH_START + _PATH_CHAR + r"*?" + r"hf-dataset-search(?:-agent)?"
                      + r"(?=[\\/'\"\s,)\]]|$)", re.I | re.M)
    text = out.sub("<OUT>", text)
    text = data.sub("<DATA>", text)
    return repo.sub("<REPO>", text)


def _run_date(text: str) -> str:
    text = re.sub(r"^(Date:\s+)[A-Z][a-z]{2}, \d{2} [A-Z][a-z]{2} \d{4}", r"\1<date>", text, flags=re.M)
    return re.sub(r"^(Time:\s+)\d{2}:\d{2}:\d{2}", r"\1<time>", text, flags=re.M)


def _addresses(text: str) -> str:
    return re.sub(r" at 0x[0-9A-Fa-f]+>", " at 0x...>", text)


_DECIMAL = re.compile(r"(?<![\w.])-?\d+\.\d+(?:[eE][-+]?\d+)?(?![\w.])|(?<![\w.])-?\d+[eE][-+]?\d+(?![\w.])")


def _digits(text: str) -> str:
    return _DECIMAL.sub(lambda m: format(float(m.group()), ".12g"), text)


_NORMALIZE = {"folder paths": _paths, "run date": _run_date,
              "memory addresses": _addresses, "last digits": _digits}


def _apply(text: str, kinds, run_names) -> str:
    for k in ALLOWANCES:
        if k in kinds:
            f = _NORMALIZE[k]
            text = f(text, run_names) if k == "folder paths" else f(text)
    return text.strip()


@dataclass
class Comparison:
    same: bool
    exact: bool
    allowed: list[str] = field(default_factory=list)   # allowances the match needed

    def describe(self) -> str:
        if self.exact:
            return "same output"
        if self.same:
            return "same output, apart from " + " and ".join(self.allowed)
        return "DIFFERENT output"


def compare(saved: str, new: str, run_names) -> Comparison:
    """Is `new` the same output as `saved`, allowing only the four differences above?
    run_names: the run folder's names, now and when it was made (run.json run_dir)."""
    run_names = [n for n in run_names if n]
    if saved.strip() == new.strip():
        return Comparison(True, True)
    if _apply(saved, ALLOWANCES, run_names) != _apply(new, ALLOWANCES, run_names):
        return Comparison(False, False)
    needed = [k for k in ALLOWANCES
              if _apply(saved, set(ALLOWANCES) - {k}, run_names) != _apply(new, set(ALLOWANCES) - {k}, run_names)]
    return Comparison(True, False, needed)


def failed_for_missing_table(saved_errors: str) -> bool:
    """The saved script stopped because a data table was not downloaded yet."""
    return bool(re.search(r"(FileNotFoundError|No such file or directory).*answer-cache", saved_errors, re.S))
