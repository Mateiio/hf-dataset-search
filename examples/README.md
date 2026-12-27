# The answer agent on three test questions, 3 December 2026

Three test questions suggested by sme_1 (a Harvard Forest scientist) on 1 October 2026, given to the agent word for word:

1. What are trends over the past 30 years in soil temperatures at the Harvard Forest?
2. What are trends in canopy nitrogen over time at the Harvard Forest?
3. Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?

## How they were run

- On one laptop, 6:50 to 6:55 PM ET, one question at a time, with `py -3 -m answer "<question>"` and default settings.
- Code: this repository as of the answer page commit (`python -m answer.web`).
- Model claude-opus-5-5, effort high, at most 25 model turns. Search: hybrid (meaning and keywords).
- Each question was asked once and none was re-run. An earlier attempt at question 1 at 1:38 PM ET was stopped within seconds, before it made a run folder, and produced no answer.

| # | Folder | How it ended | Time | Est. cost | Can the data answer it? | Datasets | Chart | Numbers found in script output |
|---|---|---|---|---|---|---|---|---|
| 1 | [sme_1-q1-soil-temperature](sme_1-q1-soil-temperature/answer.md) | answered | 93 s | $0.38 | Partly | hf001, hf005, hf300 | soil_temp_trends.png | 44 of 44 |
| 2 | [sme_1-q2-canopy-nitrogen](sme_1-q2-canopy-nitrogen/answer.md) | answered | 36 s | $0.18 | Partly | hf008 | foliar_n.png | 31 of 31 |
| 3 | [sme_1-q3-canopy-openings](sme_1-q3-canopy-openings/answer.md) | the model stopped without calling final_answer | 140 s | $0.61 | not recorded | tables loaded from hf253, hf453, hf162, hf267 | megaplot_gaps.png | 67 of 73 |

Total estimated cost: $1.17 (the tool's own estimate from the list prices in answer/config.py).

Each folder holds question.txt, answer.md (the answer as the tool reports it), run.json (the same as data), step-NN.py with step-NN.out.txt (each script the model wrote and what it printed), the chart, and transcript.jsonl (every model turn and tool call).

## Notes on question 3

These are facts about how the run went, not a judgment of the answer.

1. The model wrote its answer as plain text and ended without calling final_answer, the tool's last step. answer.md still has the full answer, but run.json lists no datasets, caveats or chart, "Can the data answer it?" shows Unknown, and answer.md does not display the map. The map is [megaplot_gaps.png](sme_1-q3-canopy-openings/megaplot_gaps.png), made by step-06.py. The answer's own limits are in its "Limits" list.
2. The map numbers the gaps from left to right, as step-06.out.txt does, but the answer text numbers them by size. Map Gap 1 is text Gap 3 (0.15 ha), map Gap 2 is text Gap 1 (0.35 ha), and map Gap 3 is text Gap 2 (0.21 ha). The sizes and places agree.
3. The numbers check did not find 6 of 73 numbers. 0.18 and 0.12 ha are printed in step-05.out.txt as 1800 and 1200 m2 (the check does not convert units). The years 2014, 2016 and 2018 are not in any script's output; all three appear in the dataset descriptions the model read (see transcript.jsonl).
4. step-02.py stopped with a UnicodeDecodeError: hf453-01-tree-census-2021-2024.csv has a byte that is not valid UTF-8 (0x96, a Windows dash). The model read the file with encoding='latin-1' in step-03.py and went on.
5. step-04.py also saved an intermediate table, trees.pkl, for its own later steps. It is left out here; re-running the scripts recreates it.

## Changes made when copying the runs here

1. Each folder was renamed from its timestamped name (kept in `run.json` as `run_dir`) to `sme_1-qN-...`.
2. Local Windows paths in two error tracebacks in question 3 (`step-02.out.txt`, `transcript.jsonl`) were shortened to `<repo>` and `<python>`.
3. Nothing else was edited. The scripts still find the data, because each folder sits two levels below the repository root, as in `runs/`:

```bash
python -m answer --rerun examples/sme_1-q1-soil-temperature
```

The tables are downloaded again from the Harvard Forest archive on the first rerun.

## Repeat runs, 5 December 2026

[runs/](runs/) holds a batch of 15 runs, each question 5 times, made with `python -m answer --batch examples/sme_1-questions.txt --repeat 5` on the same laptop, starting at 5:02 PM ET (batch `batch-20261205-170202`, code version 034e573, claude-opus-5-5). Ollama was not running, so search was keywords only, unlike the December 3 runs above. Every run is kept; none was re-run or left out. Tables that the agent's scripts saved for themselves (`.csv` inside a run folder) are left out to keep the repository small; the scripts recreate them. The batch's summary CSV is next to the folders.

`python -m answer.results examples` turns every run here into one results page with a scorecard (`reports/results.html`). [notebooks/00-start-here.ipynb](../notebooks/00-start-here.ipynb) shows the same. [ai-judge-grades.json](ai-judge-grades.json) holds the two AI judges' grades of datasets for each question, which the "used the core dataset" measurement uses.

The same folder also holds a second batch, `batch-20261205-234658`: each question 3 times with the free local model `ollama:gpt-oss:20b`, starting at 11:46 PM ET, with hybrid search because Ollama was running. Of its 9 runs, 2 handed in an answer; the others hit the 25-turn step limit (4), stopped without handing in (2) or ended on an Ollama error (1). Each run's `run.json` says how it ended.

## More runs, 7 to 10 December 2026

[runs/](runs/) also holds three later batches. Every run of each batch is kept, except the 4 runs of batch `batch-20261207-002739` that ended on an Ollama outage; they were asked again in `batch-20261207-225130`.

| Batch | Model | Runs | Code version | Search |
|---|---|---:|---|---|
| `batch-20261207-002739` | `ollama:gpt-oss:20b` | 5 | 2cf101b | hybrid |
| `batch-20261207-225130` | `ollama:gpt-oss:20b` | 4 | de122d5 | hybrid |
| `batch-20261210-094736` | `claude-opus-5-5` | 15 | 1937721 | hybrid |

The 10 December batch is the first with the `trend_over_years` tool and the trend unit check in `final_answer`. It was made with `python -m hf_analyst --batch examples/test-questions.json --repeat 5`. [notebooks/05-hf-analyst-e2e.ipynb](../notebooks/05-hf-analyst-e2e.ipynb) rebuilds every measure from these folders.

## Adding a test question

Add it to [test-questions.json](test-questions.json) with a short label and where it came from, run `python -m answer --batch examples/test-questions.json --repeat 5`, and copy the new run folders from `runs/` into [runs/](runs/) here. Notebook 0 and `python -m answer.results examples` pick it up. Its "used the core dataset" column shows "not graded" until the question has dataset grades in [ai-judge-grades.json](ai-judge-grades.json).
