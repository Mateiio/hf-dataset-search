# EDI Search: Findings

*How the hybrid search engine over the Environmental Data Initiative works, how it compares with the two searches already in use (the Harvard Forest data archive's and EDI's own portal), and what has been measured so far.*

## Summary

- **Against Harvard Forest's site search, the new engine is better.** It ranks results, reads column names and matches meaning; the site search does none of these (section 3).
- **Against EDI's portal, it depends on the wording** (106 questions, section 4):
  - *In the dataset's own words,* EDI's portal and the semantic, hybrid and hybrid-bm25 engines here all find the target almost every time (37–38 of 40).
  - *In different words,* the hybrid engines here were probably better than EDI's portal: 11 of 40 targets in the top 5, against EDI's 6 (p = 0.05 for hybrid-bm25, 0.07 for hybrid). The semantic engine found 12, but its lead was not clear (p = 0.15).
  - *On 40 fresh datasets* (questions written after the settings were fixed), EDI found 10 of 40 reworded targets and hybrid-bm25 15: no clear difference (p = 0.20). With the question rewritten by Claude Haiku and appended, hybrid-bm25 found 22, better than EDI (p < 0.001).
  - *On 26 questions written by people,* no engine was clearly better or worse than EDI's portal.
- **Rewriting the question helps most.** Having Claude Haiku rewrite a question into dataset vocabulary, appended to the question, took hybrid-bm25 from 15 to 22 of 40 reworded questions on a held-out set (p = 0.016), with no loss on own-words questions. On the 26 people's questions it made no clear difference; Sonnet did better there (15 of 26, against EDI's 12), but that was not the pre-chosen test (section 4).
- **The hybrids were fixed** (8 December 2026; checked on 40 new datasets: 13 → 15 found, target ranked higher in 21 questions and lower in 2). On different wording, word matches outvoted the right dataset; giving the word half weight 0.5 instead of 1.0 took the hybrid engine from 5 to 11 of 40, at the cost of one of the 10 Harvard Forest own-words questions for the hybrid and two for hybrid-bm25 (section 4).
- **Caveat:** 80 of the 106 questions were written by an AI, and they are reported separately from people's.

## 1. What it searches

- **10,772** data packages: every current one in EDI's research tier (baseline 2026-12-27, [data/baselines/2026-12-27.json](../data/baselines/2026-12-27.json))
- **37** publishing scopes, from `edi` to `knb-lter-hfr`
- **282,928** distinct column definitions indexed at column level (406,680 columns in 21,843 tables)
- **0.6 s** for a typical hybrid query once warm, and about 16 s to load

The corpus is EDI's whole **contributed tier**: the research datasets, leaving out about 36,000 bulk-loaded EcoTrends and Landsat products. Each package's EML metadata file comes from EDI's own API (PASTA+), read with a free EDI account. The same parser as the Harvard Forest engine turns it into one record holding:

- title, abstract, keywords, creators, coverage and methods
- every data table, with each column's name, definition and unit

The 460 Harvard Forest packages are one scope among the 37.

**Build times.** One site (460 packages) downloads in about 6 minutes at two requests per second. All 37 scopes take about 2.5 hours. Embedding the corpus takes about 6 minutes, roughly 29 packages a second. You don't need an account to build an approximate copy: DataONE's anonymous mirror holds EML for 98.5% of these packages, and 97.2% are at the current revision (measured 13 September 2026).

Everything runs on one machine and works offline once built:

- the embedding model is local (`bge-m3` through Ollama)
- the indexes are held in memory
- Python's standard library serves the web page

Nothing is sent anywhere.

## 2. How a query becomes a ranked list

Five engines share one search box. Two of them match *words*, one matches *meaning*, and the two hybrids merge a word engine with the meaning engine. [How search works](how-search-works.md) goes field by field; this is the short version.

- **lexical (field-weighted TF-IDF).** Each package is one document.
  - Field weights: the title counts four times, keywords three, the abstract twice, then table descriptions, filenames and column names.
  - A second index holds one tiny document per *column definition*. A match there lifts the parent package into reserved slots.
  - It indexes single words and two-word phrases, and hyphenated words both ways.
  - *Finds: exact vocabulary, and datasets whose only mention of what you want is in a column.*
- **bm25 (the textbook baseline).** Plain Okapi BM25 over the same text: single words, none of the extras. It is here so the numbers can be compared with published work. *Finds: what any standard search engine finds.*
- **semantic (bge-m3 vectors).** Each package becomes one 1,024-number vector, built from its title, keywords, abstract and every distinct column definition. Your query becomes a vector too, and packages are ranked by the angle between the two. *Finds: datasets described in different words than yours. Weak at: exact names and which site.*
- **hybrid and hybrid-bm25 (reciprocal rank fusion).** Semantic ranks all 10,639 packages, and the word engine returns its top 60. Each package scores `1/(20+rank_sem) + 0.5/(20+rank_lex)`, where a term is dropped if the package is missing from that list. The top 10 are shown. The word half counts half (section 4 shows why); the original Harvard Forest engine uses 1.0, and the reproduction in section 5 keeps it. Fusing by rank means a cosine and a TF-IDF value never have to be compared. *Finds: what both engines like, ahead of what only one loves.*

The page also has two views the incumbents lack:

- **Trace** shows every stage of a query with real timings: which of your words the index knew, the top cosines, and the fusion table.
- **Evaluation** shows how each engine ranks the dataset behind real sentences taken from papers.

## 3. Against Harvard Forest's site search

This comparison is clear-cut. The Harvard Forest archive's "search all" page returns datasets whose ID, title, abstract, methods, keywords, location, investigator or contact *contains the typed string*. That has two consequences:

- your text must appear literally
- results are **not ranked**; they come back alphabetically by title

Probed live on 19 September 2026:

| Typed | HF results | Finds `hf206`? | New engine |
|---|---|---|---|
| microclimate | 18 | yes, 12th alphabetically | ranked, with the tower microclimate sets first |
| `par1_ave` (a column name) | 0 | no | yes: column names are indexed |
| walk-up tower | 2 | no: the text says "walkup" | yes: hyphens are folded |
| walkup tower | 2 | yes | yes |
| light below the canopy | 0 | no | semantic ranks it 11th of 458 |
| how much sunlight reaches the forest floor | none | no | not in the top 25 either, on the 458 |

The new engine is better in four ways:

- it **ranks** results
- it reads **column-level metadata**
- it handles **spelling variants**
- it can match **meaning**

It is worse in one: it does not index **methods** or **people**, which the site search does.

## 4. Against EDI's portal search

This comparison is not clear-cut. EDI's portal runs Apache Solr with relevance ranking. It covers:

- title, abstract and keywords
- methods, people and organisations
- place names and coordinates
- taxa, dates and funding

It is purely lexical, but it is a tuned ranking engine rather than a substring match. Like the Harvard Forest search, it indexes nothing at the column level.

### First probe: eight queries

Eight queries were run through EDI's search API and through each engine here on the same day (5 December 2026, over the 10,639 packages of the download before baseline 2026-12-27; not rerun since). Each number is the rank of the intended dataset; "–" means it was not in the top 100. Raw results are in `data/edi_vs_ours.json`.

| Query | Target | EDI portal | lexical | bm25 | semantic | hybrid |
|---|---|---|---|---|---|---|
| weekly temperature profiles in a lake | `edi.552` | 3 | 1 | 1 | 4 | 1 |
| coral community structure photoquadrats fore reef | `knb-lter-mcr.4` | 9 | 40 | 50 | 10 | 16 |
| citizen collected secchi depth measurements upper midwest | `knb-lter-ntl.300` | 1 | 1 | 1 | 1 | 1 |
| understory light sensors at the walk-up tower | `knb-lter-hfr.206` | 2 | – | 48 | 2 | 6 |
| how much sunlight reaches the forest floor | `knb-lter-hfr.206` | – | – | – | – | – |
| carbon dioxide breathing in and out of the forest | `knb-lter-hfr.4` | – | – | 36 | 87 | – |
| *the coral sentence from a Sci Rep paper, shortened* | `knb-lter-mcr.4` | 2 | – | – | 6 | 19 |
| *the Plum Island sentence from a preprint, shortened* | `knb-lter-pie.539` | – | 7 | 89 | 74 | 13 |

The last two rows used shortened versions of the sentences, so their ranks differ from the full sentences scored in [evaluation.md](evaluation.md).

How the eight compare:

- **Top-10 counts:** EDI's search places the target in the top 10 five times. The best single engine here (semantic) also does it five times, and hybrid four.
- **Where EDI ranks higher:** the two coral queries and the walk-up tower query.
- **Where the new engines rank higher:** the Plum Island sentence and the temperature-profile query.
- **Where neither finds the target:** the two pure paraphrases.

Eight queries do not support a conclusion either way. They show that the incumbent is a strong baseline.

### The larger comparison: 106 questions

Measured with `python -m edisearch.measure.portal`. The tables show the run of 27 December 2026 on baseline 2026-12-27, which queried EDI's portal again. Each question has one known target, and each was asked of EDI's portal and of every engine here, over the same 10,772 packages.

**The questions.** They come in three groups, reported separately and never pooled:

| Group | Questions | Written by |
|---|---:|---|
| Questions written by people | 26 | People: 17 Harvard Forest benchmark queries (10 in the datasets' own words, 7 in different words), the 6 other queries above, and 3 sentences from citing papers |
| Own words | 40 | An AI (Claude Opus 5.5). One per dataset, for 40 EDI datasets chosen at random with a fixed seed (not Harvard Forest, at most 4 per site, 18 sites), using the dataset's own terms |
| Different words | 40 | The same AI. The same 40 datasets, described the way a researcher who has never seen the dataset might ask |

The different-words questions were checked by **word overlap**: the share of a question's content words that appear in the target's title, abstract and keywords. People's 7 different-words questions average 0.33. The AI's average 0.25, and none is above 0.50. How the set was made, and its limits, are in [data/testset_ai.md](../data/testset_ai.md).

**How to read the tables.**
- *Found:* the target is in the top 5.
- *Better / worse / same:* per question, whether the engine ranked the target higher than EDI's portal did, lower, or the same (to depth 100).
- *Chance it's luck:* a two-sided sign test on better against worse. Below 5% is taken as a real difference, 5–10% as probable.

**Questions written by people (26).** EDI's portal found 12.

| Engine | Found | Better | Worse | Same | Chance it's luck | Verdict |
|---|---:|---:|---:|---:|---:|---|
| lexical | 8 | 8 | 10 | 8 | 81% | no clear difference |
| bm25 | 10 | 7 | 8 | 11 | 100% | no clear difference |
| semantic | 7 | 9 | 11 | 6 | 82% | no clear difference |
| hybrid | 9 | 10 | 9 | 7 | 100% | no clear difference |
| hybrid-bm25 | 10 | 12 | 9 | 5 | 66% | no clear difference |

**Own words (40, AI-written).** EDI's portal found 37.

| Engine | Found | Better | Worse | Same | Chance it's luck | Verdict |
|---|---:|---:|---:|---:|---:|---|
| lexical | 33 | 2 | 10 | 28 | 4% | worse than EDI |
| bm25 | 36 | 3 | 10 | 27 | 9% | probably worse than EDI |
| semantic | 38 | 3 | 1 | 36 | 63% | no clear difference |
| hybrid | 38 | 3 | 4 | 33 | 100% | no clear difference |
| hybrid-bm25 | 38 | 3 | 2 | 35 | 100% | no clear difference |

**Different words (40, AI-written).** EDI's portal found 6.

| Engine | Found | Better | Worse | Same | Chance it's luck | Verdict |
|---|---:|---:|---:|---:|---:|---|
| lexical | 2 | 5 | 19 | 16 | 0.7% | worse than EDI |
| bm25 | 2 | 9 | 16 | 15 | 23% | no clear difference |
| semantic | 12 | 20 | 11 | 9 | 15% | no clear difference |
| hybrid | 11 | 21 | 10 | 9 | 7% | probably better than EDI |
| hybrid-bm25 | 11 | 22 | 10 | 8 | 5% | probably better than EDI |

**What this shows:**
- **Same words:** when a question shares the dataset's words, EDI's portal and the engines that use meaning all do well. The word-only engines here rank the target lower than EDI's tuned Solr ranking.
- **Different words:** the hybrids were probably better than EDI's portal; the semantic engine found the most, 12 of 40, but its lead was not clear. Rewording alone moves one Alaska dataset from first place in every search (*"effects of mammalian browsing on fine root production floodplain..."*) to outside the top 100 in every search (*"does twig-eating by deer-family animals change below-ground..."*).
- **The hybrid fix.** With plain fusion (word weight 1.0), the hybrid engine found only 5 of the 40 different-words targets, against the semantic engine's 12. In 6 of the 7 questions where semantic had the target in its top 5 and hybrid did not, the target was absent from the word engine's top 60 (in the seventh it was 49th). Packages that matched a few words got a second score and passed it; one semantic first place fell to tenth, below nine word matches. Halving the word half's weight fixes most of this:

  | Found in top 5 | People (26) | Own words (40) | Different words (40) |
  |---|---:|---:|---:|
  | hybrid, weight 1.0 → 0.5 | 9 → 9 | 38 → 38 | 5 → 11 |
  | hybrid-bm25, weight 1.0 → 0.5 | 12 → 10 | 38 → 38 | 9 → 11 |

  Among people's questions, the hybrid lost one Harvard Forest own-words question and gained one other EDI query; hybrid-bm25 lost two Harvard Forest own-words questions. The weight was chosen on these same questions, from 1.0, 0.75, 0.5, 0.35 and 0.25, so the gain is optimistic. Whether the gain is spread over the datasets (`python -m edisearch.measure.weight --halves`, data of 27 December 2026): split into the first and last 20 datasets, the hybrid improved in both (1 → 5, 4 → 6) and hybrid-bm25 moved 3 → 6 and 6 → 5. Over 1,000 random 20/20 splits (seed 20261229), both halves gained in 98.8% of splits for the hybrid and in 37.9% for hybrid-bm25; the gain over the 40 datasets was +6 for the hybrid (95% bootstrap interval +2 to +11) and +2 for hybrid-bm25 (−2 to +6). The hybrid's gain is spread over the datasets; hybrid-bm25's is not distinguishable from none on this set.
- **Checked on new questions.** 40 more datasets (seed 20261209, none of the first 40), with questions written afterwards by a separate AI writer that saw no search results ([data/testset_heldout.md](../data/testset_heldout.md)). Different words, found in the top 5, word weight 1.0 → 0.5: hybrid 13 → 15 (target higher in 21 questions, lower in 2, p < 0.001), hybrid-bm25 13 → 15 (15 / 3, p = 0.008); own words 38 → 38. The fix is real but smaller than the +6 first measured. EDI's portal on these questions (27 December): different words 10 of 40 found, own words 39. Against it, hybrid-bm25 found 15 (target higher in 19 questions, lower in 11, p = 0.20) and semantic 13 (20 / 10, p = 0.10): no clear difference, where the first set showed one. With a Haiku rewrite appended (below), hybrid-bm25 found 22 against EDI's 10 (29 higher / 8 lower, p < 0.001).
- **Rewriting the question** (`python -m edisearch.measure.rewrite`). A model rewrites the question into the words a dataset record would use (variables, methods, organisms, habitat, kind of study; places and years kept). One instruction, written once. Developed on the first 40, primary test fixed in advance (Haiku, rewrite appended to the question, hybrid-bm25), then run once on the held-out 40 and on the people's 26. Found in the top 5 by hybrid-bm25:

  | Questions | No rewriting | Haiku, appended | Higher / lower (p) | Sonnet, appended | Higher / lower (p) |
  |---|---:|---:|---|---:|---|
  | First set, different words (development) | 11 | 21 | 26 / 4 (< 0.001) | 24 | 28 / 7 (< 0.001) |
  | Held-out, different words (test) | 15 | 22 | 22 / 8 (0.016) | 26 | 21 / 5 (0.003) |
  | Held-out, own words | 38 | 38 | 4 / 3 (1.00) | 36 | 2 / 9 (0.07) |
  | People's questions | 10 | 9 | 13 / 9 (0.52) | 15 | 15 / 4 (0.019) |

  Searching with the rewrite alone, without the question, loses exact names: with Sonnet, held-out own-words questions fell from 38 to 29–30 found. The Sonnet result on people's questions is one of 15 combinations looked at, so it is a lead to confirm. All rewrites used about 86,000 input and 27,000 output tokens.
- **The people's questions:** at n = 26 they separate no engine from EDI's portal.

**Limits of this comparison.**
- All 80 AI-written questions come from one writer, and that writer read each dataset first.
- Each question has one target; a near-twin ranked first (the same survey from another year) counts as a miss.
- The results are strong enough to choose what to improve. They are not a final verdict.

Raw ranks, with EDI's answers, are in [data/results/2026-12-27/portal_compare.json](../data/results/2026-12-27/portal_compare.json); EDI's portal changes, so its answers are kept with the baseline they were measured on. The generated report, [portal-comparison.md](portal-comparison.md), is not committed; the command above rebuilds it.

| Capability | Harvard Forest search | EDI portal | New engine |
|---|---|---|---|
| Ranks results by relevance | no | yes | yes |
| Matches meaning, not only words | no | no | yes |
| Reads column names, definitions, units | no | no | yes |
| Reads methods, people, place names | yes | yes | no |
| Filters by map area, dates, taxon, funding | partly | yes | scope only |
| Explains why a result ranked where it did | no | no | trace |
| Comes with a benchmark from real citations | no | no | started, n = 3 |
| Runs locally, no account, no server | – | – | yes |

## 5. What has been measured

### The EDI copy reproduces the original engine exactly

On the Harvard Forest packages, the engines give the same top-5 results on the EDI copy (460 packages) as on the archive's own files (459 datasets). Recall@5 on 10 natural and 7 paraphrased queries:

| Engine | Natural | Paraphrased |
|---|---|---|
| lexical | 0.90 | 0.00 |
| semantic | 0.90 | 0.43 |
| hybrid | 1.00 | 0.29 |
| bm25 (added as the baseline) | 1.00 | 0.00 |

Details are in [reproduction.md](reproduction.md).

### Scale hurts, and hurts the semantic engine most

| recall@5, the 10 natural queries (hybrids with word weight 1.0, as the original) | lexical | bm25 | semantic | hybrid | hybrid-bm25 |
|---|---|---|---|---|---|
| against the 460 Harvard Forest packages | 0.90 | 1.00 | 0.90 | 1.00 | 1.00 |
| against all 10,772 EDI packages | 0.60 | 0.80 | 0.30 | 0.60 | 0.80 |

These queries were written for a single site and mostly do not name it. At full scale, "microclimate at the hemlock and upper-slope towers" competes with tower microclimate data from a dozen LTER sites. The semantic engine is the fuzziest about place, so it loses most.

### The citation test: n = 3, a demonstration

DataCite records 6,871 links between a paper and an EDI dataset it cites. Each link is a possible test query: the sentence in the paper that describes the data, paired with the dataset itself. A sample of 300 links gave:

| Stage | Links | Share |
|---|---:|---:|
| Sampled | 300 | 100% |
| Full text readable by script | 76 | 25% |
| Dataset named unambiguously in the text | 56 | 19% |
| A candidate sentence in the body of the paper | 32 | 11% |
| Open in a browser but blocked for a script (recoverable by hand) | 105 | 35% |
| Judged by a person | 10 | |
| Judged usable as a query | 3 | |

The other 7 judged pairs were 5 that describe what the paper did with the data rather than what the data is, and 2 that were unusable.

The three usable sentences were scored against all 10,639 packages of the download before baseline 2026-12-27 (not rerun since). No engine puts the cited dataset in the top 5; ranks run from 6 to 93. Fewer than 30 such queries supports no claim about which engine is better, so none is made. The full table is in [evaluation.md](evaluation.md).

## 6. Limits

- **Not indexed:** methods, people and place names, which both incumbents index.
- **Filters:** scope (site) is the only one.
- **Long-running studies:** each package of a study published as many packages shows up as its own result.
- **Place:** the meaning engine is weak at telling sites apart, so queries that do not name a site suffer most at full scale.
- **Evaluation size:** the citation test is at n = 3, which is a demonstration and not a measurement. The 106-question comparison with EDI's portal is larger, but 80 of its questions were written by an AI (section 4).
- **Different wording:** without rewriting, the best engines find the target for 11–15 of 40 reworded questions; with a Haiku rewrite appended, 22. The rewrites, like the questions, come from Claude models.
- **Tuned on the test:** the hybrids' word weight (0.5) was chosen on the first 106 questions; on 40 new datasets it still helps, but less.

## 7. Where the contribution is

Hybrid retrieval is established practice and has been published for dataset search specifically. Lexical and dense retrieval merged by rank fusion is the architecture in Terrenzi et al. (2025). The engine is therefore not a contribution in itself, and section 4 shows that the incumbent is a competent baseline.

The aim is a **test collection for ecological dataset search built from real citation links**:

- queries are sentences from papers that describe the data they used
- each query is matched to the dataset the paper cited
- the word overlap between query and metadata is measured as a continuous number

With it, the question is not whether hybrid retrieval wins on average but *where* each method wins as query–metadata overlap falls. The same collection can score EDI's portal, the engines here, and any future system on equal terms. We have not found a dataset-search test collection built from citation links.

### Related work

- **Kolyada, Potthast and Stein, ECIR 2025.** *A Test Collection for Dataset Retrieval.* 1,054 topics from Reddit `r/datasets` requests, with judgments taken from the requester's approval of a recommendation. It makes the same move as this project from a different naturally occurring source.
- **Löffler et al., RIO Journal 2021.** *A Test Collection for Dataset Retrieval in Biodiversity Research.* 14 questions over 372 datasets, the nearest domain neighbour.
- **Löffler et al., PLOS ONE 2021.** *Dataset search in biodiversity research: do metadata in data repositories reflect scholarly information needs?*
- ***Building a Test Collection for Social Science Dataset Retrieval*, CHIIR 2026** ([doi:10.1145/3786304.3787949](https://doi.org/10.1145/3786304.3787949)). 262 queries over 10,749 datasets.
- **Rahmani, Craswell, Yilmaz, Mitra and Campos, 2024.** *Synthetic Test Collections for Retrieval Evaluation.* LLM-generated queries validated against human ones.
- **Terrenzi et al., 2025.** Hybrid BM25 and dense retrieval with reciprocal rank fusion for dataset search.

---

*Sources: [reproduction.md](reproduction.md) and [evaluation.md](evaluation.md); `data/edi_vs_ours.json` for the portal comparison; Harvard Forest search pages probed live on 19 September 2026; EDI's search API (`searchDataPackages`) queried the same day with the same eight queries.*
