"""The six tools Claude can call during a run.

    search_datasets   find datasets with the hf_search engine
    describe_dataset  title, years, place, methods, tables and their columns
    load_table        download one table and show its first rows and columns
    run_python        run an analysis script (see sandbox.py)
    trend_over_years  write and run the standard trend script (see trend.py)
    final_answer      the answer, the datasets it rests on, figures, caveats

Each tool logs what it was asked and what it returned (or why it refused)
to the run's transcript.jsonl, so a run can be read back step by step.
"""

from __future__ import annotations

import base64
import re
from pathlib import Path
from typing import Literal

import pandas as pd
from anthropic import beta_tool
from anthropic.lib.tools import ToolError

from hf_analyst import fetch, names, sandbox, trend
from hf_search import corpus, ollama
from hf_search.lexical import LexicalIndex

MAX_DESCRIBE_COLUMNS = 150     # above this, describe_dataset lists tables only
MAX_SUMMARY_COLUMNS = 80       # load_table details this many columns
MAX_OUTPUT_CHARS = 8000        # printed output shown to the model per script
MAX_IMAGES = 2                 # new figures shown to the model per script
MAX_IMAGE_BYTES = 3_000_000


class Search:
    """Hybrid search when Ollama is running with bge-m3, keywords otherwise."""

    def __init__(self, records=None):
        self.records = records if records is not None else corpus.load()
        self.lex = LexicalIndex(self.records)
        self.hybrid = None
        self.engine = "keywords only (meaning search needs Ollama running with bge-m3)"
        if ollama.available() and ollama.has_model():
            from hf_search.hybrid import HybridIndex
            try:
                self.hybrid = HybridIndex(records=self.records, lexical=self.lex)
                self.engine = "hybrid: meaning and keywords"
            except (SystemExit, Exception):           # noqa: BLE001
                self.hybrid = None

    def search(self, query: str, k: int):
        if self.hybrid is not None:
            try:
                return self.hybrid.search(query, k=k)
            except ollama.OllamaUnavailable:
                self.hybrid = None
                self.engine = "keywords only (Ollama stopped responding)"
        return self.lex.search(query, k=k)


def _years(rec) -> str:
    b, e = rec.temporal.get("begin", ""), rec.temporal.get("end", "")
    return f"{b} to {e}" if b and e and b != e else (b or e or "years not stated")


def clip(text: str, n: int) -> str:
    """Text on one line, cut at a word boundary to at most n characters."""
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 3].rsplit(" ", 1)[0] + "..."


def _column_line(a) -> str:
    unit = f" [{a.unit}]" if a.unit else ""
    d = a.definition if a.definition and a.definition.lower() != a.name.lower() else ""
    return f"  - {a.name}{unit}" + (f": {clip(d, 160)}" if d else "")


def describe(rec, table: str | None = None) -> str:
    place = "; ".join(clip(g.get("description", ""), 120)
                      for g in rec.geographic if g.get("description"))
    methods = " ".join(m.get("text", "") for m in rec.methods)
    lines = [f"{rec.id}: {rec.title}",
             f"Years: {_years(rec)}" + (f". Place: {place}" if place else ""),
             f"People: {', '.join(rec.people[:6]) or 'not stated'}",
             f"Page: {fetch.page_url(rec.id)}",
             f"Abstract: {clip(rec.abstract, 1500)}"]
    if methods.strip():
        lines.append(f"Methods: {clip(methods, 2000)}")
    n_cols = sum(len(t.attributes) for t in rec.tables)
    tables = rec.tables
    if table:
        tables = [t for t in rec.tables if t.filename == table.strip()]
        if not tables:
            raise ToolError(f"{rec.id} has no table {table!r}. Its tables are: "
                            + ", ".join(t.filename for t in rec.tables))
    lines.append(f"\nTables ({len(rec.tables)}, {n_cols} columns in all):")
    brief = not table and n_cols > MAX_DESCRIBE_COLUMNS
    for i, t in enumerate(tables, 1):
        lines.append(f"{i}. {t.filename}: {t.description or 'no description'} "
                     f"({len(t.attributes)} columns)")
        if brief:
            names = ", ".join(a.name for a in t.attributes[:12])
            more = ", ..." if len(t.attributes) > 12 else ""
            lines.append(f"  columns: {names}{more}")
        else:
            lines += [_column_line(a) for a in t.attributes[:500]]
            if len(t.attributes) > 500:
                lines.append(f"  ... and {len(t.attributes) - 500} more columns")
    if brief:
        lines.append(f"\nThis dataset has {n_cols} columns, so they are not all "
                     "listed. Call describe_dataset again with table=<file name> to "
                     "see every column of one table.")
    return "\n".join(lines)


def _fmt(x) -> str:
    if isinstance(x, float):
        return f"{x:.4g}"
    return str(x)


def summarize(path, rec, table) -> str:
    """First rows and a per-column summary of a downloaded table."""
    if path.suffix.lower() == ".txt":          # delimiter varies: let pandas sniff it
        df = pd.read_csv(path, sep=None, engine="python", encoding_errors="replace")
    else:
        df = pd.read_csv(path, low_memory=False, encoding_errors="replace")
    units = {a.name: a.unit for a in table.attributes}
    size_mb = path.stat().st_size / 1e6
    out = [f"Loaded {table.filename} from {rec.id} ({size_mb:.1f} MB, "
           f"{len(df):,} rows, {len(df.columns)} columns).",
           f'Read it in a script with: pd.read_csv(DATA / "{rec.id}" / "{table.filename}")',
           "", "First rows:",
           df.head(5).to_string(max_cols=24, max_colwidth=24), "",
           "Columns (name [unit]: kind, values present, range):"]
    suspicious = []
    for col in list(df.columns)[:MAX_SUMMARY_COLUMNS]:
        s = df[col]
        unit = f" [{units[col]}]" if units.get(col) else ""
        n = int(s.notna().sum())
        if pd.api.types.is_numeric_dtype(s) and n:
            lo, hi, mean = s.min(), s.max(), s.mean()
            out.append(f"- {col}{unit}: number, {n:,} present, "
                       f"{_fmt(lo)} to {_fmt(hi)}, mean {_fmt(mean)}")
            if lo <= -999 or hi >= 9999:
                suspicious.append(col)
        elif n:
            vals = s.dropna().astype(str)
            uniq = vals.unique()
            if len(uniq) <= 8:
                kind = "text, values: " + ", ".join(sorted(uniq)[:8])
            elif vals.str.match(r"^\d{4}-\d{2}(-\d{2})?").mean() > 0.9:
                kind = f"dates, {vals.min()} to {vals.max()}"
            else:
                kind = f"text, {len(uniq):,} distinct, e.g. {', '.join(uniq[:3])}"
            out.append(f"- {col}{unit}: {kind}, {n:,} present")
        else:
            out.append(f"- {col}{unit}: empty")
    if len(df.columns) > MAX_SUMMARY_COLUMNS:
        rest = list(df.columns)[MAX_SUMMARY_COLUMNS:]
        out.append(f"... {len(rest)} more columns: {', '.join(map(str, rest[:60]))}"
                   + (", ..." if len(rest) > 60 else ""))
    if suspicious:
        out.append(f"\nPossible missing-value codes (values <= -999 or >= 9999) in: "
                   f"{', '.join(map(str, suspicious[:20]))}. Check before averaging.")
    return "\n".join(out)


def _trim(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    head, tail = text[: MAX_OUTPUT_CHARS - 2000], text[-2000:]
    return f"{head}\n... [{len(text) - MAX_OUTPUT_CHARS:,} characters cut] ...\n{tail}"


def figure_path(run_dir: Path, name: str) -> str | None:
    """Where a figure the answer names is, relative to the run folder, or None.

    A bare file name also finds a figure in a subfolder of the run folder, if
    only one file has that name. Paths outside the run folder are refused."""
    root = Path(run_dir).resolve()
    p = (root / name).resolve()
    if p.is_relative_to(root) and p.is_file():
        return p.relative_to(root).as_posix()
    hits = [h for h in root.rglob(Path(name).name) if h.is_file()]
    return hits[0].relative_to(root).as_posix() if len(hits) == 1 else None


def check_final(run, answer: str, datasets: list[str], figures: list[str]) -> list[str]:
    """Problems with a final answer, or an empty list."""
    problems = []
    if not answer.strip():
        problems.append("the answer is empty")
    known = fetch.records()
    for d in datasets:
        try:
            if fetch.normalize_id(d) not in known:
                problems.append(f"{d} is not a dataset in the archive")
        except fetch.FetchError as e:
            problems.append(str(e))
    for f in figures:
        if figure_path(run.dir, f) is None:
            pngs = sorted(p.relative_to(run.dir).as_posix() for p in run.dir.rglob("*.png"))
            problems.append(f"figure {f} is not in OUT ("
                            + ("PNG files there: " + ", ".join(pngs) if pngs
                               else "no PNG files there yet")
                            + '; save figures with plt.savefig(OUT / "<name>.png"))')
    return problems


TRENDS = ("up", "down", "no clear change")
PER_TIME = re.compile(r"\bper\s+(\d+\s+)?(year|yr|decade|century|day|month|season)s?\b"
                      r"|/\s*(\d+\s*)?(year|yr|y|decade|century|day|month)s?\b"
                      r"|\b(yr|y|a)\s*(-1|⁻¹)|\ba (year|decade)\b", re.I)


def check_main(inp: dict) -> list[str]:
    """Problems with the main result's fields, or an empty list: a trend
    (direction up, down or no clear change) needs a unit with a time in it."""
    if inp.get("main_value") is None or inp.get("direction") not in TRENDS:
        return []
    unit = (inp.get("main_unit") or "").strip()
    if PER_TIME.search(unit):
        return []
    return [f"main_unit {unit!r} has no time in it, but direction {inp['direction']!r} "
            "says the main result is a trend; give the rate with its time, for example "
            "\"°C per decade\" or \"% nitrogen per year\""]


def final_record(run, inp: dict) -> dict:
    """A final_answer call's input, cleaned, as kept in run.final. Figures are
    given by their path in the run folder."""
    return {"answer": (inp.get("answer") or "").strip(),
            "can_answer": inp.get("can_answer", ""),
            "datasets": [fetch.normalize_id(d) for d in inp.get("datasets") or []],
            "figures": [figure_path(run.dir, f) or f for f in inp.get("figures") or []],
            "caveats": list(inp.get("caveats") or []),
            "key_results": key_results(inp)}


def key_results(inp: dict) -> dict | None:
    """The main result the model reported in final_answer, in the shape hf_analyst/metrics.py
    reads (as in examples/key-results.json); None if it gave no main_value."""
    if inp.get("main_value") is None:
        return None
    years = list(inp.get("main_years") or [])[:2]
    return {"headline": {"value": inp["main_value"], "unit": inp.get("main_unit") or "",
                         "what": inp.get("main_measure") or "",
                         "dataset": (inp.get("main_dataset") or "").lower(),
                         "years": years if len(years) == 2 else None},
            "direction": inp.get("direction"), "verdict": None, "estimates": {}}


def make_tools(run, search: Search) -> list:
    """The tools, bound to one run."""
    records = {r.id: r for r in search.records}

    def lookup(dataset_id: str):
        try:
            ds = fetch.normalize_id(dataset_id)
        except fetch.FetchError as e:
            raise ToolError(str(e)) from e
        if ds not in records:
            raise ToolError(f"No dataset {ds}. Use search_datasets to find ids.")
        return records[ds]

    def refused(name: str, inp: dict, e: ToolError) -> ToolError:
        """Log a refused tool call; returns the error to raise."""
        run.log("tool", name=name, input=inp, error=str(e))
        return e

    def not_if_stopped(name: str, inp: dict) -> None:
        if run.stop_requested:
            raise refused(name, inp, ToolError("The person running this tool "
                                               "stopped the run."))

    @beta_tool
    def search_datasets(query: str, max_results: int = 8) -> str:
        """Search the Harvard Forest data archive by meaning and keywords.

        Returns dataset ids, titles, the years each covers, its tables and why
        it matched. Search titles, abstracts, keywords and column definitions,
        not the data values themselves.

        Args:
            query: What to look for in plain words, for example "soil temperature" or "foliar nitrogen".
            max_results: How many datasets to return, 1 to 20.
        """
        k = max(1, min(int(max_results), 20))
        hits = search.search(query, k)
        run.echo(f"search: {query}")
        lines = [f"Search engine: {search.engine}. Top {len(hits)} for {query!r}:"]
        for i, h in enumerate(hits, 1):
            rec = records.get(h.dataset)
            if rec is None:
                continue
            n_cols = sum(len(t.attributes) for t in rec.tables)
            why = f" Matched: {clip(h.why, 140)}." if h.why else ""
            lines.append(f"{i}. {rec.id}: {rec.title} ({_years(rec)}; "
                         f"{len(rec.tables)} tables, {n_cols} columns).{why}")
        result = names.pseudonymize("\n".join(lines))
        run.log("tool", name="search_datasets", input={"query": query, "max_results": k},
                result=result)
        return result

    @beta_tool
    def describe_dataset(dataset_id: str, table: str | None = None) -> str:
        """Describe one dataset: title, years, place, people, abstract, methods, and
        its tables with every column's name, unit and definition.

        Very wide datasets list only their tables; then call again with `table` to
        see one table's columns.

        Args:
            dataset_id: The dataset id, for example "hf001".
            table: Optional. One table's file name, to list only that table's columns.
        """
        inp = {"dataset_id": dataset_id, "table": table}
        try:
            rec = lookup(dataset_id)
            inp["dataset_id"] = rec.id
            run.echo(f"describe: {rec.id}" + (f" / {table}" if table else ""))
            result = names.pseudonymize(describe(rec, table))
        except ToolError as e:
            raise refused("describe_dataset", inp, e) from None
        run.log("tool", name="describe_dataset", input=inp, result=result)
        return result

    @beta_tool
    def load_table(dataset_id: str, filename: str) -> str:
        """Download one data table (cached after the first time) and show its
        first rows and a summary of each column. Scripts can then read it from
        DATA / "<dataset id>" / "<file name>".

        Args:
            dataset_id: The dataset id, for example "hf001".
            filename: The table's file name exactly as describe_dataset lists it.
        """
        inp = {"dataset_id": dataset_id, "filename": filename}
        not_if_stopped("load_table", inp)
        try:
            rec = lookup(dataset_id)
        except ToolError as e:
            raise refused("load_table", inp, e) from None
        inp["dataset_id"] = rec.id
        try:
            _, table = fetch.find_table(rec.id, filename)
            path = fetch.fetch(rec.id, filename)
        except fetch.FetchError as e:
            raise refused("load_table", inp, ToolError(str(e))) from e
        run.echo(f"load: {rec.id} / {table.filename} "
                 f"({path.stat().st_size / 1e6:.1f} MB)")
        try:
            result = summarize(path, rec, table)
        except Exception as e:                     # noqa: BLE001
            result = (f"Downloaded {table.filename} to DATA / {rec.id!r} / "
                      f"{table.filename!r}, but could not summarize it with "
                      f"pandas ({type(e).__name__}: {clip(str(e), 300)}). Open it in "
                      "a script and look at the raw lines first.")
        if (rec.id, table.filename) not in [(d, f) for d, f, _ in run.loaded]:
            run.loaded.append((rec.id, table.filename, path.stat().st_size))
        run.log("tool", name="load_table",
                input={"dataset_id": rec.id, "filename": table.filename}, result=result)
        return result

    @beta_tool
    def run_python(code: str) -> list:
        """Run a self-contained Python analysis script and return what it prints.

        DATA (downloaded tables) and OUT (this run's folder, for figures) are
        already defined as paths: save a figure with plt.savefig(OUT / "fig1.png").
        pandas, numpy, scipy, statsmodels and matplotlib are installed; there is
        no network access. Nothing carries over between calls. Figures (PNG
        files) the script saves are listed in the result.

        Args:
            code: The Python code. Print every number you will report, with a label.
        """
        return execute("run_python", {"code": code}, code)

    @beta_tool
    def trend_over_years(dataset_id: str, filename: str, value_column: str,
                         year_column: str | None = None, date_column: str | None = None,
                         month_column: str | None = None, unit: str | None = None,
                         keep: dict[str, list[str]] | None = None,
                         group_column: str | None = None, months: list[int] | None = None,
                         first_year: int | None = None, last_year: int | None = None,
                         min_fraction: float = 0.8) -> list:
        """Fit a trend over the years to one column of one table, the standard way.

        Writes and runs a saved script (like run_python) that: keeps the rows you
        choose; takes the year from year_column (or the date) and prints how often
        a date column disagrees with it; averages each year (with group_column,
        each group first, then the groups); leaves out incomplete years by a
        printed rule; fits a linear trend with a 95% interval that allows for
        autocorrelation (Newey-West), a Theil-Sen slope and a Mann-Kendall test;
        prints slopes per year and per decade, the direction, and saves a figure.
        Prefer a daily or monthly table to an annual one: only then can it tell
        which years are incomplete. Use run_python for anything this does not cover.

        Args:
            dataset_id: The dataset id, for example "hf001".
            filename: The table's file name exactly as describe_dataset lists it.
            value_column: The column to follow over the years, for example "s10t".
            year_column: The column that holds the year. Prefer it to a date column when the table has both.
            date_column: The column that holds the date, used for the year when there is no year column, and for months.
            month_column: The column that holds the month (1 to 12), if there is one; else months come from the date.
            unit: The value's unit, for example "°C" or "% N", for the printed slopes and the figure.
            keep: Rows to keep, by column and values, for example {"treatment": ["control"]}. Keep fertilized, warmed or other treated plots apart from the controls.
            group_column: Plots, stations or species to average separately before averaging them together, for example "plot".
            months: Months to keep, for example [6, 7, 8] for summer. Needs a date or month column.
            first_year: First year to use.
            last_year: Last year to use.
            min_fraction: A year counts as complete if it has at least this share of the median rows per year (and all months, and this share of the groups). Default 0.8.
        """
        inp = {"dataset_id": dataset_id, "filename": filename, "value_column": value_column,
               "year_column": year_column, "date_column": date_column,
               "month_column": month_column, "unit": unit, "keep": keep,
               "group_column": group_column, "months": months, "first_year": first_year,
               "last_year": last_year, "min_fraction": min_fraction}
        inp = {k: v for k, v in inp.items() if v is not None}
        not_if_stopped("trend_over_years", inp)
        try:
            rec = lookup(dataset_id)
            inp["dataset_id"] = rec.id
            try:
                _, table = fetch.find_table(rec.id, filename)
                path = fetch.fetch(rec.id, filename)
            except fetch.FetchError as e:
                raise ToolError(str(e)) from e
            inp["filename"] = table.filename
            columns = list(pd.read_csv(path, nrows=0).columns)
            named = [value_column, year_column, date_column, month_column, group_column,
                     *(keep or {})]
            unknown = [c for c in named if c is not None and c not in columns]
            if unknown:
                raise ToolError(f"No column {', '.join(map(repr, unknown))} in {table.filename}. "
                                f"Its columns: {', '.join(columns)}")
            if not (year_column or date_column):
                raise ToolError("Give year_column or date_column, so the years are known.")
            if months and not (date_column or month_column):
                raise ToolError("months needs date_column or month_column.")
            if months and any(not 1 <= m <= 12 for m in months):
                raise ToolError("months are numbers from 1 to 12.")
            if not 0 < min_fraction <= 1:
                raise ToolError("min_fraction is a share between 0 and 1, for example 0.8.")
        except ToolError as e:
            raise refused("trend_over_years", inp, e) from None
        if (rec.id, table.filename) not in [(d, f) for d, f, _ in run.loaded]:
            run.loaded.append((rec.id, table.filename, path.stat().st_size))
        code = trend.script(rec.id, table.filename, value_column, year_column=year_column,
                            date_column=date_column, month_column=month_column, unit=unit,
                            keep=keep, group_column=group_column, months=months,
                            first_year=first_year, last_year=last_year,
                            min_fraction=min_fraction)
        return execute("trend_over_years", inp, code)

    def execute(name: str, inp: dict, code: str) -> list:
        """Check, run and save one script; what the model sees of it."""
        not_if_stopped(name, inp)
        logged = inp if "code" in inp else {**inp, "code": code}
        problems = sandbox.check(code)
        if problems:
            run.log("tool", name=name, input=logged, refused=problems)
            raise ToolError("This script was not run because it " + "; ".join(problems)
                            + ". Scripts may only read tables under DATA and write "
                            "files to OUT.")
        step = len(run.scripts) + 1
        if run.confirm and not run.approve(code, step):
            run.log("tool", name=name, input=logged, declined=True)
            raise ToolError("The person running this tool declined to run this "
                            "script. Explain what you want to compute, or try "
                            "another approach.")
        res = sandbox.run(code, run.dir, step, run.model, run.question)
        run.scripts.append(res)
        if res.ok:
            run.outputs.append(res.stdout)
        status = ("ok" if res.ok else "stopped at the time limit"
                  if res.returncode is None else f"error (exit code {res.returncode})")
        run.echo(f"run: {res.script.name} {status} in {res.seconds:.1f} s"
                 + (f", made {', '.join(res.new_files)}" if res.new_files else ""))
        text = [f"{res.script.name}: {status}, {res.seconds:.1f} s."]
        if res.new_files:
            text.append("New files in OUT: " + ", ".join(res.new_files))
        text.append("--- printed output ---\n" + (_trim(res.stdout) or "(nothing printed)"))
        if res.stderr.strip():
            text.append("--- errors and warnings ---\n" + _trim(res.stderr)[-4000:])
        blocks: list = [{"type": "text", "text": "\n".join(text)}]
        for png in [n for n in res.new_files if n.lower().endswith(".png")][:MAX_IMAGES]:
            data = (run.dir / png).read_bytes()
            if len(data) <= MAX_IMAGE_BYTES:
                blocks.append({"type": "text", "text": f"{png}:"})
                blocks.append({"type": "image", "source": {
                    "type": "base64", "media_type": "image/png",
                    "data": base64.standard_b64encode(data).decode("ascii")}})
        run.log("tool", name=name, input=logged, step=step,
                status=status, seconds=round(res.seconds, 2), new_files=res.new_files,
                result=blocks[0]["text"])
        return blocks

    @beta_tool
    def final_answer(answer: str, can_answer: Literal["yes", "partly", "no"],
                     datasets: list[str], figures: list[str] | None = None,
                     caveats: list[str] | None = None,
                     main_value: float | None = None, main_unit: str | None = None,
                     main_measure: str | None = None, main_dataset: str | None = None,
                     main_years: list[int] | None = None,
                     direction: Literal["up", "down", "no clear change", "found", "none found"] | None = None
                     ) -> str:
        """Finish the run with the answer. Call this once, at the end.

        Args:
            answer: Two to five plain sentences that answer the question, with units on every number, the years covered and how each result was obtained. Every number must appear in a script's printed output.
            can_answer: "yes" if the data answer the question, "partly" if only part of it, "no" if not.
            datasets: Ids of the datasets the answer rests on, for example ["hf001"].
            figures: File names of the figures in OUT that show the answer, best first.
            caveats: Short statements of the answer's limits: gaps, short records, one site only, and so on.
            main_value: The single number that answers the question best, as printed by a script, for example 0.41 or 3.
            main_unit: Its unit, for example "°C per decade" or "openings of 0.1 ha or more". For a trend, give the time: "per year" or "per decade".
            main_measure: What it measures, in a few words, for example "soil temperature at 10 cm, linear trend of annual means".
            main_dataset: Id of the dataset it comes from, for example "hf001"; join several with "+".
            main_years: First and last year of the data behind it, for example [2002, 2025].
            direction: Direction of the main result: "up", "down" or "no clear change" for a trend; "found" or "none found" for a search.
        """
        inp = {"answer": answer, "can_answer": can_answer, "datasets": datasets,
               "figures": figures, "caveats": caveats,
               "main_value": main_value, "main_unit": main_unit, "main_measure": main_measure,
               "main_dataset": main_dataset, "main_years": main_years, "direction": direction}
        problems = check_final(run, answer, datasets, figures or []) + check_main(inp)
        if problems:
            raise refused("final_answer", inp, ToolError(
                "Not recorded: " + "; ".join(problems) + ". Fix and call "
                "final_answer again."))
        run.final = final_record(run, inp)
        run.log("tool", name="final_answer", input=inp, result="recorded")
        return "Recorded. The run is over; no reply is needed."

    return [search_datasets, describe_dataset, load_table, run_python, trend_over_years,
            final_answer]
