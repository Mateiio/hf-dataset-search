# Ecological dataset search: EDI and Harvard Forest

This is a hybrid search engine over all 10,772 research data packages in the [Environmental Data Initiative](https://edirepository.org) (EDI). It matches both the words you type and their meaning, then merges the two rankings. EDI is the repository that Harvard Forest and 36 other long-term ecological research sites publish into.

- It runs on your own machine.
- Its data is a dated baseline, recorded file by file in a manifest in git. Once a baseline is published (at milestones), one command downloads the corpus, its vectors and the data tables the analysis agent reads (about 90 MB) and checks them against the manifest; until then the data is rebuilt from the archives.
- It comes with a benchmark built from sentences in papers that cite the data.

![the EDI search bar: keyword vs meaning on one query, a scope filter, and the evaluation view](reports/edi-demo.gif)

The clip runs one paraphrase, *"how much sunlight reaches the forest floor"*, through two modes:

- plain keyword matching, which returns a salamander survey
- meaning matching, which returns light-environment datasets

It then shows a hybrid query, the same query filtered to one site, and the evaluation view.

## Answering questions from the data

The newest part, `hf_analyst/`, is an agent that takes a research question such as *"What are trends over the past 30 years in soil temperatures at the Harvard Forest?"*, finds Harvard Forest datasets with the search engine below, downloads the tables, writes and runs Python to analyze them, and answers with a chart, the datasets it used, its caveats and every script. Every number in an answer has to come from a script's printed output.

![the answer page: a past run replayed, then its answer and chart](reports/answer-agent-demo.gif)

How to run it is under [The answer agent](#the-answer-agent) below.

**Start here:** the [notebooks](notebooks/README.md). To reproduce any result, see [REPRODUCE.md](REPRODUCE.md). Notebook 0 shows what the answer agent answered on its test questions and how well it did; the others explain each part. Saved runs are in [examples/](examples/README.md).

## Quick start

Needs Python 3.12+ and [Ollama](https://ollama.com), which turns your query into a vector. The data is one download. The three packages (`hf_search`, `hf_analyst`, `edisearch`) install together from `pyproject.toml`, in editable mode, so they keep using `data/`, `runs/` and `examples/` in the clone.

```bash
python -m venv .venv                   # then activate it, or call .venv/bin/python (Windows: .venv\Scripts\python)
pip install -e ".[notebooks]"          # add -c requirements-lock.txt for the exact versions the saved runs were checked with
python -m edisearch.baseline fetch     # the data baseline, about 90 MB, one time (if not published yet, it prints the rebuild commands)
ollama pull bge-m3                     # 1.1 GB, one time

python -m edisearch.serve.server       # all of EDI     -> http://localhost:8001
python -m hf_search.server             # Harvard Forest -> http://localhost:8000
```

From the command line:

```bash
python -m edisearch.search "weekly temperature profiles in a lake"
python -m edisearch.search "coral photoquadrats" --method bm25 --scope knb-lter-mcr
python -m edisearch.search "understory light" --trace
```

The word-only modes (`lexical`, `bm25`) work offline. The paper calls the `lexical` mode tf-idf, because bm25 is a lexical method too, and the `hybrid` mode hybrid-tf-idf. `semantic` and the hybrid modes need Ollama, but only to embed your query. Every search has its own shareable link: `?q=…&mode=…&scope=…`.

## Results at a glance

- **Against Harvard Forest's site search:** this engine ranks results, reads column names and definitions, handles spelling variants and matches meaning. The site search does none of these. ([paper](reports/paper_hs_search.md), section 1)
- **Against EDI's search:** on 40 held-out paraphrased questions, EDI's search put the target in its top 5 for 10, the semantic engine for 13 and hybrid-bm25 for 15. The semantic and hybrid engines ranked the target higher than EDI's search more often than lower in all six paraphrased comparisons, but none significantly. With a Claude Haiku 5.5 rewrite appended to the question, hybrid-bm25 found 22 (higher than EDI's search on 29 questions, lower on 8, p < 0.001). See [the paper](reports/paper_hs_search.md), sections 3.1 and 3.3.
- **Scale:** the 17 original queries reproduce exactly on the EDI copy of Harvard Forest. Across all 10,639 packages, recall@5 on the natural queries falls from 1.00 to 0.60 for hybrid, and from 0.90 to 0.30 for semantic. ([reproduction](reports/reproduction.md))
- **Citation test:** 6,871 paper-to-dataset links are available. So far 3 sentences have been judged and scored, which is a demonstration only. ([evaluation](reports/evaluation.md))

## Reports

| Report | What it covers |
|---|---|
| [paper_hs_search.md](reports/paper_hs_search.md) | The paper: the search engines, the comparison with EDI's portal search on 186 test questions, the fusion weight, rewriting the question, and the analysis agent |
| [reproduction.md](reports/reproduction.md) | The 17 original queries over the archive corpus, the EDI copy of it, and the full EDI corpus |
| [evaluation.md](reports/evaluation.md) | Citation-based queries scored by every engine, reported only as far as the current n allows |

`reproduction.md` and `evaluation.md` are generated, not committed: run the commands under [Rebuilding the data](#rebuilding-the-data) to create them (see REPRODUCE.md, tier 3). The search page's evaluation view needs `data/results.jsonl`, which the same commands write.

## Code layout

```
hf_search/          the Harvard Forest engine; edisearch imports it
  eml.py            EML 2.x -> records
  corpus.py         records -> the text each engine indexes
  lexical.py        field-weighted TF-IDF, plus a column-definition index
  semantic.py       bge-m3 vectors through Ollama
  hybrid.py         reciprocal rank fusion
  trace.py          a per-stage trace of each search
  server.py         stdlib web server for web/index.html
  settings.toml     every tuned or chosen setting: value, what it controls, how it was chosen
  settings.py       loads settings.toml; python -m hf_search.settings prints it
  curated.py        loads the 26 curated questions (data/testset_curated.jsonl)
  harvest.py, benchmark.py, ollama.py, paths.py
edisearch/          the EDI engine
  acquire/          pasta.py (PASTA+ client, read only), harvest.py (one scope), harvest_all.py
  index/            store.py (corpus and packed vectors), lexical.py (BM25), semantic.py
  evalset/          citations.py, fulltext.py, extract.py, candidates.py, build.py
  measure/          overlap.py, metrics.py, run.py, report.py, reproduce.py
    curated.py      Appendix B of the paper, rendered from the curated set
    sweep.py        the hybrids' word weight and fusion constant, swept
  serve/            server.py: five engines, trace, scope filter, evaluation view
  search.py         command-line search
hf_analyst/         the analysis agent: a question in, an answer from the data out
  agent.py          the loop: Claude and six tools, until a final answer
  tools.py          search, describe, load a table, run a script, fit a trend, final answer
  trend.py          the standard trend-over-years script
  fetch.py          downloads Harvard Forest tables into a local cache
  sandbox.py        runs and keeps each analysis script
  report.py         answer.md and run.json for each run, and the number check
  local.py          the same loop for a free model through Ollama
  web.py            the answer agent's page: python -m hf_analyst.web
web/                index.html (Harvard Forest), edi.html (EDI), answer.html (answer agent)
data/               shipped corpus, vectors and evaluation files
  testset_curated.jsonl   the 26 curated questions, the one list of them
reports/            the paper and generated reports
tests/              offline tests: python -m unittest discover -s tests
```

## Rebuilding the data

The shipped `data/` is enough to search. To rebuild it you need:

- a free EDI profile: sign in at the [EDI portal](https://portal.edirepository.org) with ORCID or Google
- that profile's access key, saved in a file outside the repo and named by `EDI_ACCESS_KEY_FILE`

Harvesting makes two requests per second and only reads.

```bash
python -m edisearch.acquire.harvest knb-lter-hfr      # one scope, ~6 min
python -m edisearch.acquire.harvest_all               # every research scope, ~2.5 h
python -m edisearch.index.semantic --build            # embed what is new, ~6 min for all
python -m edisearch.index.store --pack                # regenerate the shipped .gz / .f16
python -m edisearch.measure.reproduce                 # -> reports/reproduction.md
python -m edisearch.measure.run && python -m edisearch.measure.report   # -> reports/evaluation.md
```

The citation test set is built in four steps:

1. `python -m edisearch.evalset.candidates` finds candidate sentences and writes a worksheet to `data/evalset/`.
2. A person marks each candidate. The marks are kept in `data/evalset/verdicts.json`.
3. `python -m edisearch.evalset.build` turns the usable ones into `data/queries.jsonl` and `data/qrels.jsonl` (local files, not committed).
4. A newly judged sentence is searched only after it is added to the curated set, `data/testset_curated.jsonl`, with its judged target; `tests/test_curated.py` fails until it is.

## The Harvard Forest engine

The same three engines run over the 459 datasets in the [Harvard Forest data archive](https://harvardforest.fas.harvard.edu/harvard-forest-data-archive), read from the archive's own EML files. The vectors come prebuilt with the baseline, in `data/embeddings.npy`.

![the search bar, switching from semantic to keyword matching on the same query](reports/demo.gif)

Take one query, *"how much leaf material falls each autumn"*. Nobody in the archive writes it that way; they write *litterfall*:

```
hybrid   ->  hf151  Litterfall at Harvard Forest HEM and LPH Towers
lexical  ->  hf342  Gene Expression and Tree Growth
             hf178  Stream Suspended Sediment and Particulate Organic Matter
```

```bash
python -m hf_search.hybrid "understory light sensors"
python -m hf_search.hybrid --mode semantic "sunlight under the trees"
python -m hf_search.hybrid --trace "walk-up tower understory PAR sensors"
python -m hf_search.benchmark            # the 17-query recall table
python -m hf_search.harvest              # refetch the 458 EML files
python -m hf_search.semantic --build     # re-embed, ~40 s
```

## The answer agent

The search engines return datasets. The answer agent returns an answer: given a research question about Harvard Forest, it finds the datasets that can answer it, downloads the tables it needs, analyzes them, and reports what the data show, with a chart and the datasets it used.

```bash
pip install -e .                        # see Quick start
export ANTHROPIC_API_KEY=...            # for Claude. Windows: set ANTHROPIC_API_KEY=...

python -m hf_analyst "How has soil temperature at Harvard Forest changed since 2002?"
python -m hf_analyst --confirm "..."        # read and approve each script before it runs
python -m hf_analyst --batch questions.txt  # one question per line -> runs/batch-*.csv
python -m hf_analyst --batch questions.txt --repeat 5   # each question 5 times, for stability
python -m hf_analyst --rerun runs/<folder>  # re-run a saved run's scripts, no model, no cost
python -m hf_analyst.web                    # the same agent on a page in your browser
```

**The page.** `python -m hf_analyst.web` opens http://127.0.0.1:8765 in your browser. Type a question, pick Claude or a free model, and watch each step as it happens: the searches, the tables it downloads, each script and how long it took, and the chart as soon as it is drawn. When the run ends, the page shows the answer, the chart, the datasets and tables used, the caveats, the number check and every script with its output. Every run in `runs/` is listed on the left, including runs from the command line, and opens instantly with no model and no cost. Its steps can be replayed. **Stop** ends a run after the current step. The server listens on this computer only, accepts questions only from the page it serves (each launch makes a new token), and runs one question at a time. `--port` picks another port and `--no-browser` skips opening the page.

Claude (`claude-opus-5-5` by default; `--model` changes it) works through six tools:

1. **search_datasets** runs the hybrid engine above over the 458 Harvard Forest datasets. Without Ollama it falls back to keyword search.
2. **describe_dataset** shows a dataset's years, place, methods, and every table's columns with units and definitions.
3. **load_table** downloads one table from the archive into `data/answer-cache/` (not committed) and shows its first rows and a summary of each column.
4. **run_python** runs an analysis script that Claude writes, with pandas, numpy, scipy, statsmodels and matplotlib. Figures it saves are shown back to Claude.
5. **trend_over_years** writes and runs the standard trend script for one column of one table (`hf_analyst/trend.py`): rows to keep, the year from a year column rather than a broken date, groups averaged separately, a printed rule that leaves out incomplete years, a linear trend with an interval that allows for autocorrelation, Theil-Sen and Mann-Kendall, and a figure. The script is saved like any other step.
6. **final_answer** ends the run with the answer, whether the data can answer the question (yes, partly, no), the datasets used, figures and caveats. If the model stops without calling it, it is reminded once (Claude and local models alike), and `run.json` counts the reminders.

Each question gets its own folder under `runs/`:

| File | What it holds |
|---|---|
| `answer.md` | The answer, the chart, the datasets and tables used, caveats, each script, and the number check |
| `step-NN.py`, `step-NN.out.txt` | Every script, exactly as run, and what it printed. Each re-runs on its own |
| `fig*.png` | The figures |
| `transcript.jsonl` | Every model turn (with a summary of its reasoning) and every tool call and result |
| `run.json` | The same facts as data: tokens, estimated cost, time, numbers found, the code version (git commit), and for batch runs the batch id and repeat number |

**Repeat runs.** A model gives a somewhat different answer each time. `--repeat N` asks each question N times, round by round, and every run records the same `batch_id`, its `repeat` number and the `code_version`, so you can check which datasets and numbers come back every time. Tables that are not UTF-8 (some Harvard Forest files are Windows-1252) are re-saved as UTF-8 when downloaded, so a plain `pd.read_csv` reads them.

**The number check.** The system prompt requires every number in the answer to come from a script's printed output. `report.py` then checks it: it lists each number in the answer and whether it appears, after rounding, in the output of a script that ran. Numbers it cannot find are listed in `answer.md` to check by hand.

**Running model-written code.** Scripts run on your machine, in a separate Python process inside the run folder, with a time limit (300 s). A check refuses scripts that import network or process modules or delete files. That check catches accidents; it is not a security sandbox. Use `--confirm` to approve each script.

**Settings.** Adaptive thinking at effort `high`, prompt caching, and server-side refusal fallbacks are on for every request. `ANSWER_MODEL`, `ANSWER_EFFORT`, `ANSWER_MAX_STEPS`, `ANSWER_SCRIPT_TIMEOUT` and `ANSWER_MAX_MB` override the defaults in `hf_analyst/config.py`.

**A free model instead of Claude.** Any Ollama model that can call tools runs the same agent on your own computer, with no API key and no cost. `gpt-oss:20b` (about 14 GB) fits a 16 GB GPU.

```bash
ollama pull gpt-oss:20b
python -m hf_analyst --model ollama:gpt-oss:20b "..."
python -m hf_analyst --model claude-opus-5-5,ollama:gpt-oss:20b "..."    # the same question to both
python -m hf_analyst --batch questions.txt --model claude-opus-5-5,ollama:gpt-oss:20b
```

The tools, run folder and report are the same. The differences are in `hf_analyst/local.py`: the model doesn't see its figures (the prompt asks it to print the numbers a figure shows instead), and there is no prompt caching. `--effort` sets gpt-oss's reasoning level, and `ANSWER_OLLAMA_CTX` its context window (default 32,768 tokens). Batch tables have a `model` column, so two models' answers to the same questions sit side by side.

## Data and licence

**The data baseline.** The parsed metadata and the vectors are not in git. Each baseline has a manifest in git, `data/baselines/<date>.json`, listing every dataset's EML file with its version and checksum and every file the code reads; the files themselves are attached to the GitHub release `baseline-<date>`, published at milestones. `python -m edisearch.baseline fetch` downloads and checks them, or, before the release is published, prints the commands that rebuild them from the archives as they are today; `check` tells whether the files in `data/` are the baseline's; `make` records a new download as a new baseline. Results that cannot be recomputed later, such as EDI's portal answers, are kept in git with the baseline they were measured on, in `data/results/<date>/`.

**Harvard Forest metadata** is CC0. `data/records.json` is the parsed EML, and `data/embeddings.npy` is derived from it.

**EDI metadata** is public under each package's own licence, almost all CC0 or CC-BY. `data/records.jsonl.gz` is the parsed EML for 10,772 packages, and `data/edi_embeddings.f16.npy` is derived from it.

Raw XML is not committed.

The curated set (`data/testset_curated.jsonl`) quotes short sentences from published papers under fair use. Each carries the paper's DOI and where in it the sentence is (page or section); `edisearch.evalset.build` also records character offsets locally, so the sentences can be reconstructed rather than redistributed.

The code is MIT licensed; see [LICENSE](LICENSE). If you use the underlying data, cite the individual datasets, not this tool.
