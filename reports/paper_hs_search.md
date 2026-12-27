# Semantic Hybrid Search and Agentic AI-Driven Ad Hoc Analysis of Ecological Data: A Comparison with EDI's Portal and a Test on Harvard Forest Questions

Matei Iordanescu, Acton-Boxborough Regional High School

Draft, December 2026. Code and data: https://github.com/Mateiio/hf-dataset-search

## Abstract

Researchers looking for ecological data must guess the words a dataset's authors used. We built a search engine over all 10,772 research data packages of the Environmental Data Initiative (EDI) that combines word matching with meaning matching (bge-m3 sentence embeddings, fused by reciprocal rank), and compared it with EDI's own portal search on 186 questions, each with one known target dataset. On questions that reuse a dataset's own words, every competent search finds almost every target (EDI 37–39 of 40; ours 38 of 40). On questions worded differently from the dataset, EDI's portal found 6 of 40 targets in its top 5 and our best hybrid 11 of 40 (sign test, p = 0.05), and on 40 fresh datasets whose questions were written after our settings were fixed the gap narrowed to 10 against 15 and was no longer clear (p = 0.20). Having a language model (Claude Haiku) rewrite the question into dataset vocabulary and appending it to the question raised our search to 22 of 40 on the fresh set, against EDI's 10: better than EDI on 29 questions and worse on 8 (p < 0.001), with no clear loss on own-words questions. On 26 questions written by people, no search was clearly better than EDI's (12 of 26); rewriting with a larger model (Claude Sonnet, 15 of 26) is a lead that remains to be confirmed. We then used the search as the first step of an analysis agent: a language model that searches the archive, downloads tables, writes and runs its own analysis scripts, and reports an answer. On three questions a Harvard Forest scientist reported researchers actually ask, the agent with Claude Opus 5.5 finished 15 of 15 runs at $0.16–0.33 each; the canopy nitrogen question gave the same result in all five repeats (4 of 5 in the second batch), the soil temperature question the same direction but not always from the same record (4 of 5 runs led with the same one; 3 of 5 in a second batch with a trend tool added), and the spatial question (recent canopy openings) no consistent answer; 99% of the answers' numbers were traceable to script output. A free local model (gpt-oss:20b) finished 7 of 18 runs. Most remaining errors come from choosing the wrong dataset and from data problems the agent does not detect, which points to where expert review is still needed.

## 1. Introduction

Long-term ecological research sites publish thousands of datasets. The Environmental Data Initiative (EDI) holds the data of the US Long Term Ecological Research (LTER) network and many other projects: about 10,800 current research packages from 37 publishing groups. Each package has structured metadata (Ecological Metadata Language, EML): a title, abstract, keywords, methods, and a description of every column of every table.

Finding a dataset is the first barrier to reusing it. Both searches a Harvard Forest researcher has today match words. The Harvard Forest archive's site search returns datasets whose text contains the typed string, unranked and in alphabetical order; EDI's portal runs a tuned Apache Solr keyword search with relevance ranking. Both work well when the searcher knows the dataset's vocabulary and fail when they do not: a researcher who asks for "how much sunlight reaches the forest floor" does not find the dataset titled with "understory light" and "walkup tower".

Meaning-based (dense) retrieval, where questions and documents are compared as vectors from a language model, is designed for exactly that gap, and combining it with word matching (hybrid retrieval) is established practice, including for dataset search (Terrenzi et al., 2025). Our first question is therefore an empirical one: **on ecological data at the scale of a national repository, does hybrid search find datasets that the incumbent keyword search misses, and at what cost?**

Finding the dataset is also only the first step. A Harvard Forest scientist, asked what researchers actually request, gave three questions: trends in soil temperature over 30 years, trends in canopy nitrogen, and the location of recent canopy openings of at least 0.1 ha. Each is a small study, not a lookup: find the right data, understand how it was measured, compute the trend or map the gaps. Our second question is: **can a language-model agent, given the search engine as a tool, carry such a question from text to a checked answer, and how would we know if it did?**

This paper reports both parts. Section 2 describes the search engines, the test questions, the comparison with EDI, and the agent. Section 3 gives results. Section 4 discusses what they mean and what they do not show.

## 2. Methods

### 2.1 Corpus

We downloaded the EML metadata of every current package in EDI's contributed (research) tier through EDI's API (PASTA+): 10,772 packages from 37 scopes, including the 460 Harvard Forest packages, downloaded on 26 and 27 December 2026; the package list with each version and checksum is in the repository (data/baselines/2026-12-27.json). The bulk-loaded EcoTrends and Landsat products (about 36,000 packages) were excluded. One parser turns each package into a record with its title, abstract, keywords, creators, coverage, methods, and every data table with each column's name, definition and unit: 406,680 columns in 21,843 tables, 282,928 distinct column definitions.

### 2.2 Search engines

Five engines share one search box.

- **lexical:** field-weighted TF-IDF over each package (title weight 4, keywords 3, abstract 2, then table descriptions, file names and column names), with single words and two-word phrases. A second index holds one small document per column definition; a match there promotes the parent package.
- **bm25:** plain Okapi BM25 over the same text, as a textbook baseline.
- **semantic:** each package is embedded as one 1,024-dimensional vector with bge-m3 (run locally through Ollama) from its title, keywords, abstract and distinct column definitions. A question is embedded the same way and packages are ranked by cosine similarity.
- **hybrid** and **hybrid-bm25:** reciprocal rank fusion of the semantic ranking with the top 60 of a word engine (lexical or bm25). A package scores

  score = 1 / (20 + rank_semantic) + w / (20 + rank_words),

  with the word term omitted if the package is not in the word engine's top 60. The word weight w is 0.5 (Section 2.5).

Everything runs on one laptop, offline once built; a typical hybrid query takes 0.6 s.

### 2.3 Test questions

Each question has exactly one target dataset (any revision of it counts). Questions are reported in separate groups and never pooled, because who wrote them matters.

| Group | Questions | Written by | How |
|---|---:|---|---|
| People | 26 | People | 17 Harvard Forest benchmark queries (10 in the datasets' own words, 7 reworded), 6 probe queries, 3 sentences from papers citing an EDI dataset |
| First set, own words | 40 | AI | 40 EDI datasets drawn at random by code (fixed seed; not Harvard Forest; at most 4 per site; 18 sites). A query using the dataset's own terms |
| First set, different words | 40 | AI | The same 40 datasets, asked the way a researcher who has never seen the dataset might: plain language, no title words, site names, acronyms or Latin names, places as regions |
| Held-out set, own words | 40 | AI | 40 other datasets (new seed, none of the first set's series; 20 sites), written after the fusion weight was fixed |
| Held-out set, different words | 40 | AI | The same 40, reworded |

The AI-written questions were written by Claude Opus 5.5 from each dataset's title, keywords and the first 900 characters of its abstract. The held-out questions were written by a separate instance that saw only those descriptions and the rules, never any search results. Rewording was checked by **word overlap**, the share of a question's content words found in the target's title, abstract and keywords. People's 7 reworded Harvard Forest queries average 0.33 (range 0.00–0.60); we required AI reworded questions to stay at or below 0.50 and to average no more than 0.33. They average 0.25 (first set) and 0.26 (held-out set); own-words questions average 0.98 and 0.99.

### 2.4 Comparison with EDI

Each question was sent, on 27 December 2026, to EDI's search service (the Solr index behind the portal, through an authenticated API account, with relevance sorting) and to each of our engines, over the same 10,772 packages, and the rank of the target recorded to depth 100. We report **found**, the number of questions with the target in the top 5, and a paired comparison: per question, whether our engine ranked the target higher than EDI, lower, or the same. A two-sided exact sign test on higher versus lower (ties dropped) gives the probability of a split at least that uneven by chance. We call p < 0.05 a difference and 0.05–0.10 a probable difference.

### 2.5 The fusion weight

With equal weights (w = 1.0), the hybrid engine found only 5 of the 40 first-set reworded targets, fewer than the semantic engine alone (12). In 6 of the 7 questions where the semantic engine had the target in its top 5 and the hybrid did not, the target was missing from the word engine's top 60, so datasets that matched a few words scored twice and passed it. We tried w in {1.0, 0.75, 0.5, 0.35, 0.25} and fusion constants 20 and 60 on the first set, and chose w = 0.5 with constant 20. Because w was chosen on the first set, we wrote the held-out set afterwards to measure it fairly.

### 2.6 Rewriting the question

A language model rewrites each question into the vocabulary a dataset record would use: measured variables, method or instrument, organism group, habitat, and kind of study, keeping every place and year and inventing no site or dataset name (one fixed instruction, written once and never revised). We used Claude Haiku 5.5 and Claude Sonnet 5.5 through the API, and searched either with the rewrite alone or with the question followed by the rewrite (appended). The instruction and the two ways of searching were tried on the first set. Before running the held-out set, we fixed one primary test: Haiku, appended, hybrid-bm25; every other combination is reported as exploratory. We then ran the held-out set once, and the 26 people's questions.

### 2.7 The analysis agent

The agent (package `hf_analyst`) is a loop in which a language model calls tools until it hands in an answer, with at most 25 model turns. It has six tools. **search_datasets** is the Harvard Forest hybrid engine over the 458 Harvard Forest datasets: the fusion of Section 2.2 with the word weight kept at 1.0 (only the EDI engines use 0.5); **describe_dataset**, a dataset's title, years, place, abstract, methods and every column with units and definitions; **load_table**, which downloads one table and shows its first rows and a summary of each column; **run_python**, which runs a script the model writes (pandas, numpy, scipy, statsmodels, matplotlib) with no network, reading only downloaded tables and writing only in its own run folder, for at most 300 s; **trend_over_years**, which takes a table, a value column, a year or date column, the rows to keep, a group column, months, years and a completeness share, and writes a plain script, saved and re-run like any run_python step, that averages groups first, leaves out incomplete years by a printed rule, and fits ordinary least squares with a Newey-West interval, Theil-Sen and Mann-Kendall; and **final_answer**, which takes the answer, whether the data can answer the question (yes, partly, no), the datasets used, figures, caveats and the main result in fixed fields, and refuses invalid dataset ids or figures. Dataset choice and analysis are left to the model. Every script, its output and every model turn are saved.

We ran the three questions given by a Harvard Forest scientist (sme_1), word for word:

1. What are trends over the past 30 years in soil temperatures at the Harvard Forest?
2. What are trends in canopy nitrogen over time at the Harvard Forest?
3. Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?

**Models and runs.** Claude Opus 5.5 (effort high), through the Anthropic API: one run per question on 3 December 2026 and five repeats per question on 5 December (keyword search only that day, because the embedding service was not running), and five more per question on 10 December with the trend tool added (batch 20261210-094736, $3.43 in all). gpt-oss:20b, a free model run locally on CPU through Ollama with the same tools and prompt: six runs per question over three batches (5 and 7 December). In all, 51 runs: the 36 above (12 per question) plus 15 Claude Opus 5.5 runs on 10 December with the trend tool.

**Reference datasets.** Two AI judges (Claude Opus 5.5 with full dataset descriptions, Claude Sonnet 5.5 with short ones) graded a fixed pool of 100 candidate datasets per question from 0 to 3. A dataset is *relevant* if its two grades add up to 4 or more (14 datasets for question 1, 4 for question 2, 7 for question 3) and *core* if both judges graded it 3 (hf005, the soil warming experiment, for question 1; hf008, foliar chemistry, for question 2; hf453, the megaplot census, for question 3). The main result of each run and three known issues per question (with a text pattern that detects a mention) were extracted from the answers and the data, and are shown with their evidence on a review page; no person has reviewed them yet.

**Measures**, computed by code from the saved runs, per model and batch: finished (the run called final_answer); same main result across repeats (the first dataset named and the result's unit, compared as spelled, not the model's own wording) and same direction; relevant datasets read (a script names the dataset); core dataset used; years asked, available and analysed; data problems handled (wrong dates, pooled treatments, uneven groups), from data checks and code patterns; analysis methods in the scripts (trend fit, robust test such as Theil-Sen or Mann-Kendall, a completeness rule, autocorrelation), from code patterns; known issues mentioned; numbers traced (every number in the answer appears in some script's printed output); near-repeated searches; and median time and cost. Each saved script was also re-run in a copy of its run folder and its output compared with the saved one.

## 3. Results

### 3.1 Search against EDI's portal

Found = target in the top 5. Higher/lower = questions where our engine ranked the target above/below EDI.

**People's questions (26).** EDI found 12.

| Our engine | Found | Higher | Lower | Same | p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| lexical | 8 | 8 | 10 | 8 | 0.81 | no clear difference |
| bm25 | 10 | 7 | 8 | 11 | 1.00 | no clear difference |
| semantic | 7 | 9 | 11 | 6 | 0.82 | no clear difference |
| hybrid | 9 | 10 | 9 | 7 | 1.00 | no clear difference |
| hybrid-bm25 | 10 | 12 | 9 | 5 | 0.66 | no clear difference |

**First set, own words (40).** EDI found 37.

| Our engine | Found | Higher | Lower | Same | p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| lexical | 33 | 2 | 10 | 28 | 0.04 | worse than EDI |
| bm25 | 36 | 3 | 10 | 27 | 0.09 | probably worse |
| semantic | 38 | 3 | 1 | 36 | 0.63 | no clear difference |
| hybrid | 38 | 3 | 4 | 33 | 1.00 | no clear difference |
| hybrid-bm25 | 38 | 3 | 2 | 35 | 1.00 | no clear difference |

**First set, different words (40).** EDI found 6.

| Our engine | Found | Higher | Lower | Same | p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| lexical | 2 | 5 | 19 | 16 | 0.007 | worse than EDI |
| bm25 | 2 | 9 | 16 | 15 | 0.23 | no clear difference |
| semantic | 12 | 20 | 11 | 9 | 0.15 | no clear difference |
| hybrid | 11 | 21 | 10 | 9 | 0.07 | probably better |
| hybrid-bm25 | 11 | 22 | 10 | 8 | 0.050 | probably better |

**Held-out set, different words (40).** EDI found 10.

| Our engine | Found | Higher | Lower | Same | p | Verdict |
|---|---:|---:|---:|---:|---:|---|
| lexical | 3 | 6 | 20 | 14 | 0.009 | worse than EDI |
| bm25 | 4 | 8 | 15 | 17 | 0.21 | no clear difference |
| semantic | 13 | 20 | 10 | 10 | 0.10 | probably better |
| hybrid | 15 | 17 | 12 | 11 | 0.46 | no clear difference |
| hybrid-bm25 | 15 | 19 | 11 | 10 | 0.20 | no clear difference |

**Held-out set, own words (40).** EDI found 39; our engines 35–38. Only lexical was worse than EDI (3 higher, 13 lower, p = 0.02); the others showed no clear difference.

Even on the first set our advantage on reworded questions was only probable (p = 0.05). On the fresh datasets EDI did better (10 against 6 reworded targets) and the advantage became unclear (p = 0.20): the first-set result was partly a property of those 40 datasets.

### 3.2 The fusion weight on new questions

![Figure 1](figures/fig1-found-in-top5.png)

*Figure 1. Share of questions whose target dataset is in the top 5, for EDI's portal and two of our engines, by question group. Own-words questions are easy for every search; different-words questions separate them.*


On the held-out set, written after w was fixed, we compared w = 1.0 with w = 0.5:

| Engine | Reworded: found, w 1.0 → 0.5 | Target ranked higher / lower with w = 0.5 | p | Own words: found, w 1.0 → 0.5 |
|---|---:|---:|---:|---:|
| hybrid | 13 → 15 | 21 / 2 | < 0.001 | 38 → 38 |
| hybrid-bm25 | 13 → 15 | 15 / 3 | 0.008 | 38 → 38 |

The lower weight moves the target up far more often than down, and does not hurt own-words questions. The gain in the top 5 (+2 of 40) is smaller than on the set used to choose the weight (+6 for hybrid), as expected when a setting is tuned on its test. On the people's questions the change cost the hybrid one Harvard Forest own-words question and hybrid-bm25 two.

![Figure 2](figures/fig2-fusion-weight.png)

*Figure 2. Different-words targets in the top 5 (of 40) by the two hybrids at word weight 1.0 and 0.5. Left: the set the weight was chosen on. Right: 40 new datasets, questions written after the weight was fixed.*

### 3.3 Rewriting the question

Targets found in the top 5 by hybrid-bm25. Higher/lower compares each question's rank with and without rewriting.

| Questions | No rewriting | Haiku, appended | Higher / lower | p | Sonnet, appended | Higher / lower | p |
|---|---:|---:|---:|---:|---:|---:|---:|
| First set, different words (40; development) | 11 | 21 | 26 / 4 | < 0.001 | 24 | 28 / 7 | < 0.001 |
| **Held-out set, different words (40; test)** | 15 | **22** | 22 / 8 | **0.016** | 26 | 21 / 5 | 0.003 |
| Held-out set, own words (40) | 38 | 38 | 4 / 3 | 1.00 | 36 | 2 / 9 | 0.07 |
| People's questions (26) | 10 | 9 | 13 / 9 | 0.52 | 15 | 15 / 4 | 0.019 |

![Figure 3](figures/fig3-rewrite.png)

*Figure 3. Targets in the top 5 with hybrid-bm25, without rewriting and with a Haiku or Sonnet rewrite appended to the question.*

Against EDI's portal on the same held-out reworded questions (EDI found 10), our hybrid-bm25 with the Haiku rewrite appended ranked the target higher on 29 questions and lower on 8 (p < 0.001); with Sonnet, 29 and 6 (p < 0.001). On held-out own-words questions (EDI found 39) Haiku appended showed no clear difference from EDI (38 found; 3 higher / 6 lower, p = 0.51) and Sonnet appended was worse (36 found; 2 / 10, p = 0.04), and on the people's questions neither did (EDI 12; Haiku 9, 13 higher / 9 lower, p = 0.52; Sonnet 15, 14 / 7, p = 0.19).

The primary test held: on held-out reworded questions, appending a Haiku rewrite raised the targets found from 15 to 22 of 40 (p = 0.016) without losing any own-words question. Searching with the rewrite alone was riskier: it dropped the question's exact words, and with Sonnet own-words questions fell from 38 to 29–30 found. On the people's questions the primary setup made no clear difference; Sonnet appended found 15 of 26 against 10 without rewriting and EDI's 12, but this was one of 15 combinations examined and is a lead to confirm, not a result. All rewrites of 186 questions by both models used about 86,000 input and 27,000 output tokens, a cost of cents.

### 3.4 The analysis agent on the three questions

Claude Opus 5.5 figures are from the 5 December batch of five repeats unless marked 10 December (with the trend tool); gpt-oss:20b figures are from its six runs per question.

![Figure 4](figures/fig4-agent.png)

*Figure 4. The analysis agent on the three questions: how many runs finished, used the core dataset, and agreed on the main result (Claude Opus 5.5, 5 runs each), and how many gpt-oss:20b runs finished (6 each).*

| | 1. Soil temperature, 30 years | 2. Canopy nitrogen | 3. Canopy openings ≥ 0.1 ha, < 10 years |
|---|---|---|---|
| **Opus: finished** | 5 of 5 | 5 of 5 | 5 of 5 |
| **Opus: core dataset used** | 5 of 5 (hf005) | 5 of 5 (hf008) | 2 of 5 (hf453) |
| **Opus: main result** | Warming in all 5. 4 of 5 lead with the Fisher station, 10 cm, 0.41 °C per decade (hf001, 2002–2025); 1 with the warming-experiment control plots, 5 cm, 0.93 °C per decade (hf005, 1992–2023) | Identical in all 5: control oak foliage +0.095 %N per decade (p = 0.06, 1988–2011), no clear trend; a rise where nitrogen was added | From 0 to 3 openings; 3 of 5 agree. The 2 runs that used the megaplot census (hf253 + hf453) found 2 and 3 openings in 2019–2024; 3 of 5 rest on fewer than half of the 10 years asked |
| **Opus: data problems handled** | 5 of 5 (rebuilt hf005 dates) | 5 of 5 | – |
| **Opus: known issues mentioned** | 14 of 15 | 15 of 15 | 9 of 15 |
| **Opus: numbers traced** | 148 of 148 | 159 of 160 | 115 of 123 |
| **Opus: methods** | trend fit 5, robust test 5, completeness rule 5, autocorrelation 1 | robust test 3, completeness 2, autocorrelation 0 | – |
| **Opus, 10 December, with the trend tool** | Tool used in 4 of 5; autocorrelation checked in 5 of 5 (was 1 of 5); still split: 3 lead with hf005 (0.86–0.92 °C per decade), 2 with hf001 (0.41); same main result 3 of 5 | Tool used in 0 of 5 (runs fit one trend per species); autocorrelation checked in 5 of 5 (was 0 of 5); same main result 4 of 5 | Same main result 1 of 5 |
| **Opus: median time, cost** | 83 s, $0.33 | 36 s, $0.20 | 40 s, $0.16 |
| **gpt-oss:20b** | Finished 2 of 6; results 0.08 to 0.96 °C per decade; no robust test; 2.5 to 20 min per run on CPU | Finished 4 of 6; 0.084 %N per decade where stated, control and fertilized plots pooled; data problems handled in 1 of 7 | Finished 1 of 6; never used the core dataset; up to 13 near-repeated searches in a run |
| **Verdict** | Opus mostly good: right data and direction, but inconsistent about which record leads | Opus good | Opus mostly poor; the archive has no recent canopy-gap map, so the question is partly unanswerable |

Other measured properties:
- **Reproducibility.** Over all saved runs, 188 of 199 saved scripts printed the same output when re-run (allowing only paths, dates, memory addresses and digits beyond the 12th significant one). Of the other 11, 2 had already stopped with an error when their run was made, because a table had not been downloaded yet.
- **A data problem not in the metadata.** In hf005, the Date column gives the wrong year in about 27% of rows from 2001 on, while the Year and day-of-year columns are correct. The first-version run of 3 December read the Date column, dropped 2001–2012 as "sensor problems", and still traced every number to a script. All later Opus runs rebuilt the dates from Year and day of year. A trend script written afterwards without any model, and the trend tool on the same tables, both give 0.93 °C per decade for the control plots (1992–2023) and 0.41 (tool: 0.413) for the Fisher station (2002–2025), matching the agent; the tool also flags the Date column as wrong in 26.6% of hf005 rows and finds no clear change in hf008 control foliar nitrogen.
- **Datasets seen but never opened.** hf018 (soil) in every soil run; hf069, hf297 and hf062 in the nitrogen runs. Opus read 2–3 of the 14 relevant soil datasets.

## 4. Discussion

**Meaning-based search alone helps where keyword search fails, but less than a single test set suggests.** When a question shares the dataset's words, EDI's tuned keyword search is hard to beat, and our word-only engines are worse than it. On reworded questions our hybrid's lead on the first set (11 against 6) was only probable, and not clear on fresh datasets (15 against 10); with the question rewritten and appended it was large on both (21 against 6, and 22 against 10). On questions written by people, 26 is too few to separate any engine from EDI; the people's questions mix both kinds of wording. The practical conclusion is a hybrid, not a replacement: keep the word engine's precision on exact terms and add meaning for everything else.

**Plain rank fusion can undo the gain.** Equal weights assume both rankings are equally reliable; on reworded questions they are not: the word engine's top 60 rarely contains the target, and its partial matches outvote the semantic engine's correct answer. Halving the word weight fixed most of this. The held-out set shows the effect is real (the target moves up in 21 of 23 changed questions for the hybrid), and also that the first estimate was optimistic (+2 instead of +6 found in the top 5). We report the held-out numbers as the honest estimate.

**Rewriting the question closes much of the remaining gap.** A cheap model that translates the question into the vocabulary of dataset records, appended to the question rather than replacing it, found more than half, on questions written after the method was fixed. Appending matters: the original words still carry exact names and places, and a rewrite alone can lose them. The people's questions did not improve with the cheaper model, which suggests that AI-written reworded questions are easier for an AI rewriter to undo than real ones; more people's questions are needed. Some remaining failures are near-twins (the same survey another year), which one-target scoring counts as misses. Scale also matters: the 10 Harvard Forest own-words benchmark queries find their target for 9–10 of 10 among 459 Harvard Forest packages, but 3–8 of 10 among all of EDI, mostly because they do not name the site.

**The agent is useful on two of three questions, and its errors are the instructive part.** On canopy nitrogen, Opus picked the right data and gave the same result in every repeat on 5 December and in 4 of 5 on 10 December; on soil temperature, every run found warming from the right kinds of data, but runs differed in which record they led with. Nearly every number was traceable to a script. Its two weaknesses are the ones a domain expert would catch first: choosing among candidate datasets (4 of 5 soil runs on 5 December, and 2 of 5 on 10 December, led with a 23-year station record for a 30-year question; 3 of 5 openings runs used a dataset that cannot locate openings), and data problems that are not in the metadata (the hf005 date error). Neither is detected by checks that only verify the arithmetic: a run can trace every number to a script and still answer from the wrong rows. This is why we built measures of dataset choice, agreement across repeats and data sanity, and why expert judgment remains the reference.

**Limits.** 160 of the 186 search questions were written by one AI model, which read each dataset before writing; a different writer, or a researcher who has never seen the dataset, would phrase questions differently. The rewrites come from Claude models too, so the AI-written questions and their rewrites share a writer family, which may flatter rewriting. Each question has one target. The agent was tested on three questions, which shows behaviour but supports no general claim; its dataset grades, main results and known issues come from AI judges and have not yet been reviewed by a person; methods and data problems are detected by code patterns, which can miss or over-count. Our engines do not index methods, people or place names, which EDI's portal does. All code, questions, rankings and agent runs are in the repository and can be rerun.

**Next steps.** (1) Relevance judgments from a Harvard Forest scientist on the three questions: which datasets they would accept as answers, to replace the AI judges. (2) More questions written by people, especially from citing papers, so the people's group can separate engines. (3) Rewriting with a larger model on a new set of people's questions, to confirm the lead above, and rewriting as an option in the search page. (4) Ways for the agent to choose between candidate records: the trend tool made the analysis uniform (autocorrelation checked in every run) but did not settle which soil record leads.

## Acknowledgements

We thank sme_1, a Harvard Forest scientist, for the three test questions and for guidance on the Harvard Forest data.

**Author contributions and use of AI.** The author designed the study, developed the search engines and the analysis agent, and made the research, data and modelling decisions. Claude Code, Anthropic's coding assistant running Claude Opus 5.5, was used under the author's direction to write and revise parts of the code and tests, run analyses, produce figures, and help draft and edit the text. Every number in the paper is produced by the code and data in the repository. The author reviewed the code, results and text, and takes full responsibility for the content. The AI-written test questions are identified as such throughout.

## References

- Kolyada, N., Potthast, M., Stein, B. (2025). A Test Collection for Dataset Retrieval. ECIR 2025.
- Löffler, F., et al. (2021). A Test Collection for Dataset Retrieval in Biodiversity Research. Research Ideas and Outcomes.
- Löffler, F., et al. (2021). Dataset search in biodiversity research: do metadata in data repositories reflect scholarly information needs? PLOS ONE.
- Building a Test Collection for Social Science Dataset Retrieval (2026). CHIIR 2026. doi:10.1145/3786304.3787949.
- Rahmani, H. A., Craswell, N., Yilmaz, E., Mitra, B., Campos, D. (2024). Synthetic Test Collections for Retrieval Evaluation.
- Terrenzi, et al. (2025). Hybrid BM25 and dense retrieval with reciprocal rank fusion for dataset search.
- Cormack, G. V., Clarke, C. L. A., Büttcher, S. (2009). Reciprocal rank fusion outperforms Condorcet and individual rank learning methods. SIGIR 2009.
- Chen, J., et al. (2024). BGE M3-Embedding: Multi-Lingual, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation.
