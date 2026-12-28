# The curated held-out set: how it is made

A third test set of search questions for EDI: 40 datasets, each asked for once in metadata terms and once paraphrased, like `testset_ai.jsonl` and `testset_heldout.jsonl`. Unlike those, the questions are written by the author, not by an AI. Unlike the 26 curated questions, they play no part in tuning: they are kept out of git and out of all work on the search until a single run.

**Why.** The 26 curated questions were used to tune the search settings (the fusion weight and constant, and the Harvard Forest engine's design), and they are too few to separate any engine from EDI's portal. So no result on questions written by a person has been tested cleanly. This set provides that test, including the lead that rewriting with Claude Sonnet helps on questions written by people.

| | |
|---|---|
| Datasets drawn | 2026-12-27, by `python -m edisearch.measure.draw_curated_heldout` (code, reproducible) |
| Questions written by | The author, from each dataset's metadata |
| Kept in | `local/heldout-curated/` (not in git) until the run |
| Run | Once, after the questions are frozen and the primary test is written down |

## Step 1. Draw the datasets (code)

From data baseline 2026-12-27 (10,772 packages), with seed `20261227`. These rules were fixed before the first run:

1. Remove every dataset series that any of the 186 earlier questions targets (95 series), so none of these datasets has been seen.
2. Remove packages whose abstract is shorter than 200 characters.
3. Shuffle the remaining 10,026 packages with the seed. Take the first 20 Harvard Forest packages and the first 20 others, at most 2 per site.

Result: 20 Harvard Forest datasets and 20 from 13 other sites. The command writes `local/heldout-curated/datasets.md`, a sheet with each dataset's ids, links, years, keywords, place, abstract and tables, and `datasets.json`, with the ids, the seed and the manifest's checksum. The same baseline and seed give the same 40 datasets; running the draw twice gave an identical `datasets.json`.

## Step 2. Write two questions per dataset (author)

In a copy of the sheet (`questions.md`), for each dataset:

- **in metadata terms:** using the dataset's own terms;
- **paraphrased:** the same need in plain language, with no title words, site names, acronyms or Latin names, and places given as regions.

Optionally, sentences from papers that cite one of these datasets can be added as a third kind.

## Step 3. Check the wording (code)

The same measure and limits as the AI-written sets: word overlap with the target's title, abstract and keywords at most 0.50 for each paraphrased question, and a mean of no more than 0.33.

## Step 4. Freeze, then run once

1. Record the checksum of `questions.md` and the date in the step log.
2. Write down the one primary test before the run, for example: Sonnet rewrite appended, hybrid-bm25, compared with EDI's portal. Everything else is secondary.
3. Convert the questions to `testset_curated_heldout.jsonl` (one line per dataset: `dataset`, `own_words`, `different_words`, `written_by`), run the comparison once, and report every result.
4. Make no change to the search, the rewriting instruction or the questions after seeing the results. A change makes a new version, which needs new held-out questions.
