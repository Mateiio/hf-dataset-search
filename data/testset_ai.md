# How `testset_ai.jsonl` was made

A test set of 80 search questions for EDI: 40 datasets, each asked for once in its own words and once in different words. Written by an AI, so it is reported separately from the questions written by people (see `edisearch/measure/portal.py`).

| | |
|---|---|
| Made | 2026-12-06 |
| Datasets chosen by | `python -m edisearch.measure.testset --show` (code, reproducible) |
| Questions written by | Claude Opus 5.5 (`claude-opus-5-5`), in a Claude Code session, following the rules below |
| Checked by | `python -m edisearch.measure.testset --check` and `tests/test_portal.py` |
| Used by | `python -m edisearch.measure.portal` (comparison with EDI's own search) |

## What can and cannot be reproduced

- **The 40 datasets: exactly.** `--show` prints the same 40 every time, with the title, keywords and first 900 characters of the abstract that the questions were written from.
- **The questions: not word for word.** A model does not give the same wording twice. They are kept in git as fixed input. To make a comparable set, give a writer (a person or a model) the `--show` output and the rules below, then run `--check`.

## Step 1. Choose the datasets (code)

In `edisearch/measure/testset.py`:

1. Start from all 10,639 EDI datasets in `data/records.jsonl.gz`.
2. Leave out Harvard Forest (`knb-lter-hfr`, already tested by the 17 hand-written questions) and datasets whose abstract is shorter than 200 characters.
3. Sort by id, shuffle with seed `20261206`, and take datasets in that order, at most 4 per site and one per dataset series, until there are 40.

Result: 40 datasets from 18 sites. Two are near-twins: `knb-lter-gce.781` and `knb-lter-gce.651` are the same river logger in 2020 and 2016.

## Step 2. Write two questions per dataset (AI)

The writer saw only the `--show` output. The rules it followed are summarized in the `testset.py` docstring; they are stated in full below, written down after the questions were made, for anyone making a comparable set:

> For each dataset, write two search questions.
>
> **Own words:** what someone who knows the dataset would type into a search box: a short query using the dataset's own terms (its title words, site names, method names).
>
> **Different words:** what a researcher who has never seen the dataset would ask when looking for data like it. Plain language; avoid the words of the title and the dataset's rarer terms (site names, instrument names, acronyms, Latin names); describe places by region ("a southeastern US estuary") rather than by name. Keep anything a researcher would plausibly know and need, such as the year, when it is what tells the dataset apart from its twins.
>
> Both questions must be answerable by this dataset, and should point to it rather than to any dataset on the same topic.

## Step 3. Check the wording (code)

`--check` measures **word overlap**: the share of a question's content words (common words dropped, simple plurals merged, numbers ignored) that appear in the dataset's title, abstract and keywords. 1.0 means every word is in the dataset's text; 0 means none are.

**Calibration against people's questions.** The same measure on the 17 hand-written Harvard Forest questions:

| People's questions | Overlap, mean | Range |
|---|---:|---|
| 10 in the datasets' own words | 0.75 | 0.40–1.00 |
| 7 in different words | 0.33 | 0.00–0.60 |

**Rule:** no "different words" question above 0.50, and the mean should be no higher than the people's 0.33.

## Step 4. Revisions

The first draft's "different words" questions averaged 0.43. Before the calibration was done, the limit was 0.35, and these 15 questions were reworded, mostly by replacing place names with regions. After the calibration the limit became 0.50; six of these drafts (0.50 or lower) would have passed it, but were already reworded. Scores below are from the current `--check` code.

| Dataset | First draft | Draft overlap | Final overlap |
|---|---|---:|---:|
| knb-lter-gce.40 | vertical casts of saltiness and algae pigment along a Georgia tidal river in 2001 | 0.56 | 0.11 |
| knb-lter-gce.781 | half-hourly saltiness and water level logger near a Georgia river island, 2020 | 0.78 | 0.00 |
| edi.1624 | student survey of stream bugs and fishes in Ozark creeks, 2024 | 0.71 | 0.00 |
| knb-lter-gce.651 | sensor record of brackish water level and saltiness on a Georgia river during 2016 | 0.50 | 0.12 |
| knb-lter-sbc.3002 | hourly creek flow in a Santa Barbara suburb | 0.83 | 0.43 |
| knb-lter-ntl.118 | floating sensor station measuring oxygen and sunlight in a small Wisconsin bog lake | 0.50 | 0.11 |
| knb-lter-hbr.108 | map layer of the trail and forest road network at a New Hampshire research forest | 0.78 | 0.25 |
| knb-lter-hbr.407 | do fertilized hardwood stands produce more mushrooms | 0.40 | 0.14 |
| knb-lter-fce.1083 | nutrient content of south Florida marsh sedge leaves and roots each dry season | 0.50 | 0.11 |
| knb-lter-pie.241 | high school class records of which plants grow in a brackish tidal meadow, 2002 | 0.67 | 0.17 |
| knb-lter-pie.130 | ammonium and sulfide in the soil water of a Massachusetts high marsh | 0.57 | 0.11 |
| knb-lter-sev.355 | monthly trapping and tagging of desert rodents in central New Mexico | 0.62 | 0.00 |
| knb-lter-mcm.9030 | flow and warmth of a glacier meltwater channel in an Antarctic dry valley | 0.50 | 0.17 |
| knb-lter-sbc.1204 | towed ocean profiler sections off southern California, spring 2002 | 0.50 | 0.10 |
| knb-lter-bnz.144 | do moose and hares eating shrubs change underground root growth in Alaska | 0.56 | 0.30 |

The final wording of each question is in `testset_ai.jsonl`.

Final check (`--check`): own words mean 0.98; different words mean 0.25, highest 0.44; none above 0.50.

## Limits

- **One writer.** All 80 questions come from one model in one session; a different writer would phrase them differently. Results on this set say how searches handle *this* writer's rewording.
- **The writer read the dataset first.** Real researchers ask without knowing the dataset; these questions may describe it more precisely than a real question would.
- **One target per question.** A search that returns a near-twin (another year, another site of the same survey) first counts as a miss.
- **Overlap measures words, not meaning.** A low score shows the words differ; it does not show the question is realistic. Reading the questions is still the check for that.

## Changing the set

Edit `testset_ai.jsonl`, run `--check` (it fails on missing, extra or too-close questions), add a row to the revisions table above, and rerun the comparison.
