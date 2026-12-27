# How `testset_heldout.jsonl` was made

A second test set of 80 search questions for EDI, made the same way as `testset_ai.jsonl` (see `testset_ai.md`): 40 datasets, each asked for once in its own words and once in different words. Written by an AI, so it is reported separately from the questions written by people and from the first set.

**Why a second set.** The hybrid searches' word weight (`edisearch.index.store.LEX_WEIGHT = 0.5`) was chosen by looking at the first set's results. Results on the same questions overstate the gain. This set was written after the weight was fixed, by a writer that saw no search results, so it measures the fix honestly.

| | |
|---|---|
| Made | 2026-12-09 |
| Datasets chosen by | `python -m edisearch.measure.testset --show --set heldout` (code, reproducible) |
| Questions written by | Claude Opus 5.5 (`claude-opus-5-5`), a separate Claude Code agent that read only the `--show` output and the rules, and saw no search results, reports or other question sets |
| Checked by | `python -m edisearch.measure.testset --check --set heldout` and `tests/test_portal.py` |
| Used by | `python -m edisearch.measure.portal` |

## Step 1. Choose the datasets (code)

The same rules as the first set (no Harvard Forest, abstract of at least 200 characters, at most 4 per site, one per series), with seed `20261209`, and leaving out every series of the first set.

Result: 40 datasets from 20 sites, none shared with the first set. Near-twins in the list: three Georgia coast water-level and salinity datasets (`knb-lter-gce.218`, `.183`, `.249`), four from one Massachusetts estuary (`knb-lter-pie.600`, `.565`, `.248`, `.272`), and pairs from Coweeta, Cedar Creek and Konza.

## Step 2. Write two questions per dataset (AI)

The rules are the ones stated in `testset_ai.md`, Step 2, given to the writer word for word.

## Step 3. Check the wording (code)

Same measure and limits as the first set: no "different words" question above 0.50, mean no higher than 0.33 (people's different-words questions: 0.33).

## Step 4. Revisions

The first draft's "different words" questions averaged 0.41, with 10 above 0.50. The writer reworded those 10 and 11 more between 0.40 and 0.50, in one pass:

| Dataset | First draft | Draft overlap | Final overlap |
|---|---|---:|---:|
| knb-lter-gce.218 | depth profiles of salt content and water warmth along a southeastern US tidal river in spring 2004 | 0.42 | 0.20 |
| knb-lter-arc.10134 | water chemistry of arctic lakes and streams affected by permafrost thaw slumps, 2008-2011 | 0.44 | 0.22 |
| knb-lter-arc.20001 | 2006 carbon dioxide and energy exchange between arctic tundra and the air, northern Alaska | 0.67 | 0.00 |
| edi.709 | monthly chemistry of water held in a northern Minnesota peat bog at several depths since 2013 | 0.64 | 0.25 |
| knb-lter-arc.10291 | high-frequency temperature readings at depth in a small arctic Alaska lake, summer 2009 | 0.44 | 0.10 |
| edi.1143 | underwater plant species points and cover in a northern California river delta for mapping weeds | 0.64 | 0.20 |
| edi.20 | lake water clarity, nutrients and algae sampling in a coastal Maine national park, 2006-2011 | 0.60 | 0.25 |
| knb-lter-fce.1058 | water oxygen, warmth and saltiness in a south Florida wetland river channel, 2005 to 2014 | 0.56 | 0.33 |
| knb-lter-pie.248 | high school class counts of shellfish in New England tidal channels in 2002 | 0.44 | 0.25 |
| knb-lter-pie.600 | 2018 continuous water quality logger readings in the middle of a New England estuary | 0.44 | 0.25 |
| knb-lter-ntl.222 | how lake productivity relates to number of plankton, fish and plant species across many lakes | 0.56 | 0.11 |
| knb-lter-sev.220 | carnivore droppings counted along roadside routes in New Mexico desert habitats, 2008-2009 | 0.60 | 0.50 |
| knb-lter-knz.28 | 1981 net catches of hopping insects under burning and grazing treatments in Kansas tallgrass | 0.44 | 0.12 |
| knb-lter-ble.32 | lab experiment soaking thawing frozen coastal soils in ocean water to see how dissolved carbon breaks down | 0.43 | 0.25 |
| knb-lter-sbc.3009 | hourly creek flow and water temperature in a southern California coastal city | 0.67 | 0.33 |
| knb-lter-kbs.41 | historical air photos of farmland in southwest Michigan from the 1930s to today | 0.43 | 0.22 |
| knb-lter-cap.556 | how government policy and public land sales shape city expansion in the American Southwest | 0.40 | 0.30 |
| knb-lter-pie.565 | 2020 weather records of rain, wind and sunlight from a coastal New England farm | 0.44 | 0.33 |
| knb-lter-bnz.835 | stream metabolism inputs for creeks draining wildfire-scarred boreal catchments | 0.50 | 0.11 |
| knb-lter-bnz.452 | repeat measurements of tree growth and death in permanent plots across Alaska boreal woods since 1994 | 0.64 | 0.45 |
| knb-lter-knz.98 | end-of-season grass and forb biomass after switching burn schedules in Kansas tallgrass prairie | 0.60 | 0.18 |

The final wording of each question is in `testset_heldout.jsonl`.

Final check (`--check --set heldout`): own words mean 0.99; different words mean 0.26, highest 0.50 (`knb-lter-sev.220`); none above 0.50.

Notes from the writer: `knb-lter-sgs.806` has no abstract ("No Abstract Available"), so both questions rest on its title; `edi.20` became "a New England coastal park" to pass the limit, which points to it less precisely.

## Limits

The same as the first set (one writer, the writer read the dataset first, one target per question, overlap measures words not meaning). Also: the writer is the same model as the first set's writer, so this set checks the fix against new datasets and new wording, not against a different way of asking.
