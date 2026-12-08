"""Checks on the data tables a run read: what years they hold, and problems an
analysis must handle. Every check reads the table from the data cache
(data/answer-cache), so it says what is in the data, not what the dataset's
description claims.

    from hf_analyst import datachecks
    p = datachecks.profile("hf005", "hf005-04-soil-temp.csv")
    p.years                 # years present in the table
    p.date_year_mismatch    # share of rows whose date column says another year
    p.groups                # {"treat": {"control": (1988, 2011), ...}}

    python -m hf_analyst.datachecks hf005 hf005-04-soil-temp.csv
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from functools import lru_cache

from hf_analyst.config import CACHE

YEAR_NAMES = {"year", "yr"}
DATE_NAMES = {"date", "datetime", "exact.date", "timestamp", "date.time"}
# Columns that split a table into groups an analysis usually must not pool:
# experimental treatments and similar. Species and sites are left out on purpose:
# they are often pooled on purpose.
GROUP_NAMES = {"treat", "treatment", "trt", "trtmt", "treatment.code", "condition"}
# Wide tables that keep treatments in separate columns, such as hf005's
# plot1h (heated), plot3d (disturbance), plot2c (control).
WIDE_GROUP = re.compile(r"^(plot|p)\d+([a-z])$", re.I)


@dataclass
class Profile:
    dataset: str
    file: str
    rows: int = 0
    years: list[int] = field(default_factory=list)
    year_column: str | None = None
    date_column: str | None = None
    date_year_mismatch: float | None = None    # share of rows with both, whose years differ
    mismatch_example: str | None = None
    groups: dict = field(default_factory=dict)  # column -> {value: (first year, last year, years present)}
    wide_groups: dict = field(default_factory=dict)  # suffix letter -> [columns]
    error: str | None = None

    @property
    def span(self):
        return (self.years[0], self.years[-1]) if self.years else None

    def gaps(self) -> list[int]:
        """Years missing between the first and last year."""
        if not self.years:
            return []
        have = set(self.years)
        return [y for y in range(self.years[0], self.years[-1] + 1) if y not in have]

    def uneven_groups(self) -> dict:
        """{column: [values present in fewer years than the table]}: groups missing in some years."""
        out = {}
        n = len(self.years)
        for col, vals in self.groups.items():
            short = [v for v, (_, _, k) in vals.items() if k < n]
            if short:
                out[col] = short
        return out


def _find(columns, names):
    for c in columns:
        if c.strip().lower() in names:
            return c
    return None


@lru_cache(maxsize=None)
def profile(dataset: str, file: str) -> Profile:
    """Read one cached table and describe its years, dates and groups."""
    import pandas as pd
    p = Profile(dataset, file)
    path = CACHE / dataset / file
    if not path.exists():
        p.error = "not in the data cache"
        return p
    try:
        cols = list(pd.read_csv(path, nrows=0).columns)
        ycol, dcol = _find(cols, YEAR_NAMES), _find(cols, DATE_NAMES)
        gcols = [c for c in cols if c.strip().lower() in GROUP_NAMES]
        use = [c for c in (ycol, dcol, *gcols) if c]
        df = pd.read_csv(path, usecols=use or None, low_memory=False) if use else pd.read_csv(path, nrows=0)
        p.rows = len(df) if use else sum(1 for _ in open(path, encoding="utf-8", errors="replace")) - 1
    except Exception as e:                      # a table pandas cannot read: say so, do not stop
        p.error = f"{type(e).__name__}: {e}"[:200]
        return p
    p.year_column, p.date_column = ycol, dcol
    for c in cols:
        m = WIDE_GROUP.match(c.strip())
        if m:
            p.wide_groups.setdefault(m.group(2).lower(), []).append(c)
    if len(p.wide_groups) < 2:
        p.wide_groups = {}
    year = None
    if ycol:
        year = pd.to_numeric(df[ycol], errors="coerce")
    if dcol and ycol is None:
        # A "date" column of plain years (hf001's and hf300's annual tables) is a year column.
        as_num = pd.to_numeric(df[dcol], errors="coerce")
        if as_num.notna().all() and as_num.between(1700, 2100).all() and (as_num % 1 == 0).all():
            ycol, dcol, year = dcol, None, as_num
            p.year_column, p.date_column = ycol, None
    if dcol:
        dates = pd.to_datetime(df[dcol], errors="coerce", format="mixed")
        if year is None:
            year = dates.dt.year
        else:
            both = year.notna() & dates.notna()
            if both.any():
                bad = both & (dates.dt.year != year)
                p.date_year_mismatch = float(bad.sum() / both.sum())
                if bad.any():
                    i = bad.idxmax()
                    p.mismatch_example = f"{ycol} {int(year[i])}, {dcol} {df[dcol][i]}"
    if year is not None:
        y = year.dropna().astype(int)
        p.years = sorted(set(y[(y > 1700) & (y < 2100)].tolist()))
        for g in gcols:
            vals = {}
            for v, ys in y.groupby(df[g].loc[y.index]):
                ys = sorted(set(ys))
                vals[str(v)] = (ys[0], ys[-1], len(ys))
            p.groups[g] = vals
    return p


def describe(p: Profile) -> list[str]:
    """Plain sentences about one table."""
    if p.error:
        return [f"{p.file}: could not be read ({p.error})."]
    out = []
    if p.span:
        gaps = p.gaps()
        out.append(f"{p.file}: {p.rows:,} rows, years {p.span[0]}-{p.span[1]}"
                   + (f", {len(gaps)} missing year(s) in between" if gaps else "") + ".")
    else:
        out.append(f"{p.file}: {p.rows:,} rows, no year or date column found.")
    if p.date_year_mismatch:
        out.append(f"{p.file}: in {p.date_year_mismatch:.0%} of rows the {p.date_column} column gives another "
                   f"year than the {p.year_column} column (e.g. {p.mismatch_example}).")
    for col, vals in p.groups.items():
        if len(vals) > 1:
            out.append(f"{p.file}: column {col} splits the rows into {len(vals)} groups "
                       f"({', '.join(list(vals)[:6])}{'...' if len(vals) > 6 else ''}).")
    for col, short in p.uneven_groups().items():
        if len(p.groups[col]) > 1:
            out.append(f"{p.file}: {col} groups present in only some years: "
                       + ", ".join(f"{v} ({p.groups[col][v][2]} of {len(p.years)} years)" for v in short[:6]) + ".")
    if p.wide_groups:
        out.append(f"{p.file}: treatments are in separate columns, by the letter after the plot number "
                   f"({', '.join(f'{k}: {len(v)} columns' for k, v in p.wide_groups.items())}).")
    return out


if __name__ == "__main__":
    print("\n".join(describe(profile(sys.argv[1], sys.argv[2]))))
