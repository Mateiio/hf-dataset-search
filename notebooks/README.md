# Notebooks

This project builds an **answer agent** for the Harvard Forest data archive. You ask a research question in plain words. The agent finds the Harvard Forest datasets that can answer it, downloads them, writes and runs a short Python analysis, and replies with a short answer, a chart, the data it used and the code it ran.

It is measured on a growing set of test questions, listed in [examples/test-questions.json](../examples/test-questions.json). The first three came from sme_1 (a Harvard Forest scientist), as questions researchers have actually asked.

## Where to start

Start with notebook 0. The others explain how the parts work, and each opens with a short summary, so you can stop there.

| # | Notebook | Read it if you want to know |
|---|---|---|
| 0 | [Start here: results](00-start-here.ipynb) | What the agent answered on the test questions, and how it did over repeated runs |
| 1 | [Searching the Harvard Forest archive](01-harvard-forest-search.ipynb) | How it finds the right dataset |
| 2 | [All of EDI, and a test built from citations](02-edi-search-and-evaluation.ipynb) | How search was extended to the wider EDI repository (background) |
| 3 | [How the answer agent works](03-answer-agent.ipynb) | What the AI model is allowed to do, and how each answer can be checked |
| 4 | [Reading one run, step by step](04-reading-a-run.ipynb) | How to check any single answer: its data, every step, its scripts and checks |
| 5 | [Analysis agent, end to end](05-hf-analyst-e2e.ipynb) | Rebuilds every agent result from scratch (setup, data, tools, saved runs, re-run check, quality measures, review pages, status), each claim next to the cell that computes it |
| 6 | [Search, end to end](06-hf-search-e2e.ipynb) | Rebuilds every search result from scratch (setup, data, engines, Harvard Forest benchmark, EDI portal comparison, word weight, question rewriting), with each claim in the paper next to the cell that computes it |

GitHub shows notebooks 0 to 4 with their results, so you can read them without running anything. Notebooks 5 and 6 are saved without results: run them to see the current state. To run them yourself: `pip install -e ".[notebooks]"` (see each notebook's Setup section), then open them in Jupyter, VS Code or VSCodium. They work offline from the saved runs in [examples/](../examples/README.md).

## Words used

| # | Word | Meaning |
|---|---|---|
| 1 | Agent | An AI model that works in steps and uses a fixed set of actions (search, download, run a script), instead of only writing text |
| 2 | Batch | A set of runs made together with the same version of the code |
| 3 | Core dataset | A dataset that two AI judges, grading datasets without seeing the agent's choices, both rated as central to the question. A stand-in until a person marks the datasets they would accept |
| 4 | EDI | Environmental Data Initiative, the repository that Harvard Forest and 36 other research sites publish their data into |
| 5 | EML | The standard file that describes a dataset: its title, years, place, tables, columns and units |
| 6 | Hybrid search | Keyword search and meaning search together, with their two result lists merged |
| 7 | Keyword search | Search that matches the words you typed |
| 8 | Meaning search | Search that compares what the words mean, using an AI model (bge-m3), so different wording can still match |
| 9 | Numbers traced | Numbers in an answer that also appear in what the agent's scripts printed. This shows they were computed, not that the analysis is right |
| 10 | Run | One question asked once. Each run leaves a folder with the answer, chart, scripts and a log of every step |
