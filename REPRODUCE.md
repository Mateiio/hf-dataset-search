# Reproducing every result

Every result in this repository comes from a command below. They are ordered from cheapest to most expensive. Steps 1 to 3 need no API key and no Ollama.

## 0. Set up

```bash
git clone https://github.com/Mateiio/hf-dataset-search
cd hf-dataset-search
pip install -r requirements-lock.txt      # the exact versions the results were checked with
python -m edisearch.baseline fetch        # the data baseline (about 90 MB, with the agent's data tables), checked against data/baselines/
python -m pytest -q                       # every test runs offline
```

Baselines are published as GitHub releases at milestones. Until the newest one is, `fetch` prints the commands that rebuild its files from the archives as they are today (about 6 hours, most of it EDI's download and vectors; Ollama and the EDI access key needed), and `python -m edisearch.baseline check` then shows which files differ from the baseline.

`requirements-lock.txt` lists exact versions. `requirements.txt` lists looser minimum versions for everyday use. Every new run also records its Python and package versions in its `run.json`, under `environment`.

## 1. Metrics, scorecard and results pages, from the saved runs

The saved runs are in [examples/](examples/README.md). Each folder holds the question, the answer, every script the agent wrote with what it printed, the chart, and a log of every step.

| # | Result | Command |
|---|---|---|
| 1 | Scorecard (one row per question, model and batch) | `python -m hf_analyst.metrics examples` |
| 2 | One row per run | `python -m hf_analyst.metrics examples --runs` |
| 3 | Full results page | `python -m hf_analyst.results examples` writes `reports/results.html` |
| 4 | Short page for a researcher | `python -m hf_analyst.results examples --reader --out reports/for-reader.html` |
| 5 | Notebooks with their outputs | `jupyter nbconvert --to notebook --execute --inplace notebooks/00-start-here.ipynb` (and the same for the others) |

Every metric is one short function in [hf_analyst/metrics.py](hf_analyst/metrics.py). `python -c "from hf_analyst import metrics; print(metrics.describe())"` lists them, and `metrics.show_code("<name>")` prints the code behind one.

## 2. The agent's analyses, without the AI model

```bash
python -m hf_analyst --rerun examples/runs/<folder>
```

This downloads the data tables the run used from the Harvard Forest archive. It runs every script the agent wrote again, without calling any AI model, and says whether each one prints exactly what it printed before. It also checks each downloaded table against the checksum saved when the run was made ([examples/data-manifest.json](examples/data-manifest.json) for the saved runs, `sha256` in `run.json` for new ones). It warns if the archive has changed a table since then.

Checked on 2026-12-06 from a fresh copy: in the 15 Claude runs of December 5, 53 of 55 scripts printed exactly the same output. The 2 differences are file paths: one script prints its own folder, and one printed a "file not found" message for a table that had not been downloaded yet at the time. Neither is a result.

If the archive changes a table, the published version of the same dataset in the EDI repository (edirepository.org, scope `knb-lter-hfr`) keeps every old version.

## 3. The search engine's measurements

```bash
python -m hf_search.benchmark                 # recall@5 on the 17 hand-written queries (needs Ollama for meaning search)
python -m edisearch.measure.reproduce         # -> reports/reproduction.md
python -m edisearch.measure.run && python -m edisearch.measure.report   # -> reports/evaluation.md
python -m edisearch.measure.portal            # ours vs EDI's portal on 186 questions (needs the EDI key) -> data/portal_compare.json
python -m edisearch.measure.weight            # the hybrids' word weight, 1.0 against 0.5
python -m edisearch.measure.rewrite --set heldout   # question rewriting, from the saved rewrites in data/rewrites/
python -m edisearch.measure.paper             # the paper's figures and reports/paper_hs_search.pdf
```

All of these, and a check of every number the paper states, run in order in [notebooks/06-hf-search-e2e.ipynb](notebooks/06-hf-search-e2e.ipynb).

Search by meaning needs [Ollama](https://ollama.com) running with `bge-m3`. The dataset vectors ship in `data/`, so only the query is embedded. Rebuilding the corpora themselves is under "Rebuilding the data" in the [README](README.md).

## 4. The AI judges' dataset grades

The "used the core dataset" and "search found core" metrics compare each run with [examples/ai-judge-grades.json](examples/ai-judge-grades.json). To make those grades again:

```bash
python -m hf_analyst.judge --dry-run      # how many datasets would be graded; no API calls
python -m hf_analyst.judge                # needs ANTHROPIC_API_KEY; about $2 for the 3 questions at November 2026 list prices
```

[hf_analyst/judge.py](hf_analyst/judge.py) builds a pool of candidate datasets for each question without the agent's own search. It makes a card for each dataset from its metadata and shuffles the cards in a fixed order. Two models then grade every card with the rubric written in the file. The output keeps every grade, each judge's reason, the models, the rubric and the date.

The grades in the repository now were made on 2026-12-04 by the same two models with the same pool, cards and rubric, but in a chat session before this script existed. The file says so. AI models do not give the same grade every time, so grades made again will be close but not identical.

## 5. New answers from the agent

```bash
python -m hf_analyst --batch examples/test-questions.json --repeat 5                              # Claude; needs ANTHROPIC_API_KEY
python -m hf_analyst --batch examples/test-questions.json --repeat 3 --model ollama:gpt-oss:20b   # free, needs Ollama
```

New runs give different answers, because the AI model chooses its own searches and writes its own scripts each time. Measuring that spread is why every question is asked several times. Models also get retired, so the exact model in each `run.json` may stop being available. The saved runs are the record of what each model did. Steps 1 and 2 reproduce everything computed from them.

Each run records how it ran: model, effort, search engine (hybrid or keywords only), code version, Python and package versions, and checksums of the data tables.
