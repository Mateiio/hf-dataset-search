# The training, validation and test sets: how they are made and how the test set is analysed

Three sets of search questions for EDI, 500 datasets each, every dataset asked for twice: once in metadata terms and once paraphrased, as in `testset_ai.jsonl` and `testset_heldout.jsonl`. This file is committed before any question of the new sets is written, and before any search of them. It fixes the rules of the draw, the writing and the checks, and the primary tests of the test set and their analysis.

| Set | Datasets | Questions | Role |
|---|---:|---:|---|
| Training | 80 (the search tuning and held-out sets) + 420 new | 1,000 | developing and tuning the search |
| Validation | 500 new | 1,000 | choosing among tuned options |
| Test | 500 new | 1,000 | run once, after the system is frozen |

The 26 curated questions remain a development set. The curated held-out set (`testset_curated_heldout.md`) remains a separate test of questions written by a person, and none of its datasets is drawn here.

All settings named below are in [hf_search/settings.toml](../hf_search/settings.toml).

## Step 1. Draw the 1,420 new datasets (code)

`python -m edisearch.measure.draw_expansion`, on data baseline 2026-12-27 (10,772 packages), with seed `EXPANSION_SEED` (20261231):

1. Pool: packages that are not Harvard Forest (scope knb-lter-hfr), whose abstract has at least 200 characters (`TESTSET_MIN_ABSTRACT`), one package per dataset series.
2. Excluded: every series that any of the 186 earlier questions targets, and the 40 datasets of the curated held-out set. The held-out file is read for its package ids only, and only their count is printed.
3. The pool, sorted by package id, is shuffled with the seed; the first packages are taken, at most 75 per site (`EXPANSION_PER_SCOPE`), until 1,420 are chosen. If fewer qualify, the draw stops and writes nothing.
4. Split, stratified by site, with seed `EXPANSION_SPLIT_SEED` (20261232): 420 to training, 500 to validation and 500 to test, each site's datasets spread over the three sets in proportion.

The draw writes `local/expansion/draw.json` (not in git, because it is regenerable): the baseline, the manifest's checksum, the seeds and the three lists. The same baseline and seeds give the same lists.

## Step 2. Write two questions per dataset (language model)

1. A fresh agent (Claude Opus 5.5) receives only the `--show` output of each set and the writing rules of `testset_ai.md`, Step 2, word for word. It sees no search results, no reports and no other question sets.
2. It writes in batches of 50 datasets, with the same instruction for every batch. The cost of the first batch is reported to the user before the rest is written.
3. For each dataset: a question in metadata terms (field `own_words`) and a paraphrased question (field `different_words`). Files: `testset_train.jsonl` (the 420 new datasets), `testset_validation.jsonl` and `testset_test.jsonl`, one line per dataset with `dataset`, `own_words`, `different_words` and `written_by`.
4. Added on 1 January 2027, after validation batch 7's reply labelled one dataset (knb-lter-mcm.9029) with its running number in the batch (knb-lter-mcm.318), and before any further batch was written. A reply is accepted only if every dataset of the batch is answered once under its id, and every question in metadata terms shares at least half of its content words with the dataset it is labelled with (`EXPANSION_OWN_MIN`, 0.50), so that questions attached to the wrong dataset are caught; the questions in metadata terms of the 720 datasets written before this check share at least 0.67 with their own. A rejected reply is sent again once with the same prompt; a second rejection stops the writing and is reported to the user. The prompt is not changed, so every batch has the same instruction. A rejected rewording reply is sent again once in the same way.

## Step 3. Check the wording (code, then the user)

1. Word overlap, as in the earlier sets (`testset --check`): no paraphrased question above 0.50 (`TESTSET_DIFFERENT_MAX`), and a mean of no more than 0.33 (`TESTSET_DIFFERENT_MEAN_MAX`) in each set. One rewording pass is allowed, only for the questions over the limit; it is described in Step 3a.
2. A random sample of 50 questions per set (`EXPANSION_SKIM_N`, seed `EXPANSION_SKIM_SEED`) goes to the user to read, with a short report on the generated questions, before the questions are committed.
3. The three question files are then committed, and the checksum of `testset_test.jsonl` is recorded in the step log. The test file is not changed after that.

## Step 3a. The rewording pass (language model)

Added on 1 January 2027, after the first batch (training set, batch 1) was written and checked, and before any other batch was written or any question was searched. The writing rules of Step 2 do not state the overlap measure or its limit, and the first batch's paraphrased questions had a mean overlap of 0.66, with 43 of 50 above 0.50. The earlier sets were made the same way: a first draft, then a rewording of the questions over the limit (`testset_ai.md`, Step 4).

1. After each batch is written, every paraphrased question with an overlap above 0.33 (`TESTSET_DIFFERENT_MEAN_MAX`) is sent once more to the same writer (Claude Opus 5.5, no tools), all of a batch's in one request, with the same instruction for every batch: the instruction quoted below, the writing rules of Step 2 word for word, and for each dataset its `--show` text, the question, its overlap and the question's words that appear in the dataset's title, abstract or keywords.
2. The reworded question replaces the first one only if its overlap is lower. Questions in metadata terms are not reworded.
3. Each question is reworded at most once. Every draft, its rewording, both overlaps and which one was kept are recorded in `testset_rewording.jsonl`, committed with the question files; the tokens and cost of each request are in `testset_writing_log.jsonl`.
4. If a set still breaks a limit of item 1 after the pass, nothing more is sent: the result is reported to the user, who decides.

The instruction, word for word:

> Each dataset below comes with a "different words" question that reuses too many of the dataset's own words. Its overlap is the share of the question's content words (common words dropped, simple plurals merged, numbers ignored) that also appear in the dataset's title, abstract or keywords; the words it shares with them are listed. Reword each question so that its overlap is at most 0.33: at most one content word in three may appear in the dataset's text. Use plain words a researcher would use, not rare synonyms chosen only to avoid a match. The reworded question must still follow the rules for "different words" questions below, be answerable by this dataset, and point to it rather than to any dataset on the same topic.

## Step 4. Develop on training and validation, then freeze

Tuning and any new component use the training set; choices among tuned options use the validation set. Before the test run, the commit of the settings and code of every engine is recorded, together with the frozen system named in P2.

## Step 5. The test run, once

1. Every engine and EDI's search are run once on all 1,000 test questions. EDI's search is queried with `PORTAL_PARAMS`; results whose series is not in the snapshot are removed before ranks are read, because EDI's live index has changed since 27 December 2026 and the engines search the snapshot.
2. A question's target is found by a search if it is in the search's top 5 (`FOUND_TOP`); ranks are read to depth 100 (`DEPTH`).

## Primary tests

On the 500 paraphrased questions of the test set, each engine's rank of the target is compared with the rank given by EDI's search. A question counts as higher if the engine ranks the target above EDI's search, lower if below. Ties, including a target missing from both lists, are dropped. Each test is a two-sided exact sign test of higher against lower.

1. P1: the semantic engine against EDI's search.
2. P2: the frozen system (as of this file: hybrid-bm25 with the Claude Haiku 5.5 rewrite appended) against EDI's search.

With the Holm correction at an overall significance level of 0.05 (`SIGNIFICANCE`), the smaller of the two p values must be below 0.025, and then the other below 0.05.

Because up to 75 datasets come from one site, the questions are not fully independent. For each primary test, a 95% interval of (higher − lower) is also computed with a bootstrap that resamples whole sites (10,000 resamples, `BOOTSTRAP_RESAMPLES`, seed `BOOTSTRAP_SEED`), and the report states whether it excludes zero.

## Everything else is exploratory

The other engines; the questions in metadata terms (reported as found counts, to check that nothing is lost); found counts with bootstrap intervals; the results by site. No setting, instruction or question changes after the test results are seen. A change makes a new version of the system, which needs a new test set.
