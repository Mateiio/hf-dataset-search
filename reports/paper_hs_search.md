# Semantic Hybrid Search and Agentic AI-Driven On-Demand Analysis of Ecological Data

Matei Iordanescu, Acton-Boxborough Regional High School

Draft, December 2026. Code and data: https://github.com/Mateiio/hf-dataset-search

## Abstract

Researchers looking for ecological data must guess the words a dataset's authors used. We built five search engines over all 10,772 research datasets of the Environmental Data Initiative (EDI), including two hybrid search engines that combine lexical search (word matching) with semantic search (meaning matching; bge-m3 embeddings, fused by reciprocal rank), and compared them with EDI's own search on 186 questions, each with one known target dataset. EDI's search and our semantic and hybrid search engines find almost every target of questions in metadata terms (EDI 37–39 of 40; ours 37–38 of 40). Of the 40 targets of held-out paraphrased questions (written without the target's own terms, after our settings were fixed), EDI's search found 10, the semantic engine 13 and hybrid-bm25 15. In all six comparisons of the semantic engine or a hybrid search engine with EDI's search on paraphrased questions, the search engine ranked the target higher than EDI's search on more questions than lower, but no single comparison was statistically significant (sign test, p = 0.05–0.46). Rewriting each question with a language model (Claude Haiku 5.5) into the vocabulary of dataset metadata, and appending the rewrite to the question, raised the targets found by hybrid-bm25 on the held-out paraphrased questions to 22 of 40, against EDI's 10: higher than EDI on 29 questions and lower on 8 (p < 0.001), with no significant loss on questions in metadata terms. No search engine was significantly better than EDI's search on 26 questions curated by the author with AI assistance (EDI 12 of 26); rewriting with a larger model (Claude Sonnet 5.5, 15 of 26) is an exploratory result that remains to be confirmed. Two further test sets, whose rules and primary tests were fixed before any of their questions was searched, are described: generated questions for 1,420 further datasets, and sentences from papers that cite EDI datasets, whose first 55 sentences are reported as a development result. The search is also the first step of an analysis agent: a language model that searches the Harvard Forest Data Archive, downloads tables, writes and runs its own analysis scripts, and reports an answer. On three questions a Harvard Forest scientist reported researchers actually ask, the analysis agent with Claude Opus 5.5 finished 15 of 15 runs at $0.16–0.33 each; the canopy nitrogen question gave the same result in all five repeats (4 of 5 in five further repeats with a trend tool), the soil temperature question the same direction but not always from the same dataset (4 of 5 repeats led with the same one; 3 of 5 with the trend tool), and the spatial question (recent canopy openings) no consistent answer; 99% of the answers' numbers were traceable to script output. A free local model (gpt-oss:20b) finished 7 of 18 runs. Most remaining errors come from choosing the wrong dataset and from data problems the analysis agent does not detect, which points to where expert review is still needed.

## 1. Introduction

Long-term ecological research sites publish thousands of datasets, but relevant data are often hard to find (Gregory et al., 2020; Löffler et al., 2021b), which limits their reuse and impact. The Environmental Data Initiative (EDI) holds the data of the US Long Term Ecological Research (LTER) network and many other projects (Gries et al., 2023): about 10,800 current research datasets from 37 research sites and projects (hereafter, sites). Each dataset combines its data files with structured metadata in the Ecological Metadata Language (EML): a title, abstract, keywords, methods, and a definition of every column of every table. One LTER site, Harvard Forest in Petersham, Massachusetts, publishes its datasets both in its own repository, the Harvard Forest Data Archive, and in EDI, where it has 460 datasets.

In data repositories of this scale, identifying relevant datasets is the first barrier to their reuse. Search methods fall into three broad groups. Lexical search matches the words of a question to the words of a dataset's metadata. Semantic search compares meaning by representing questions and metadata as embeddings (vectors) produced by an embedding model. Hybrid search combines the two. The public searches of the Harvard Forest Data Archive and of EDI's portal are both lexical. The search of the Harvard Forest Data Archive returns datasets whose text contains the typed string, unranked and in alphabetical order. The search of EDI's portal (hereafter, EDI's search) uses Apache Solr, an open-source search engine. As used there, it is lexical: it scores each dataset by how closely its words match those in the question and lists the highest-scoring datasets first. Because lexical search does not compare meaning, its results depend on the searcher using the same terms as the dataset's authors. For example, a search for "how much leaf material falls each autumn" does not return, among the top 100 results of EDI's search, the dataset "Litterfall at Harvard Forest HEM and LPH Towers since 2002", which records "leaves and fine twigs that abscise each year"; the semantic engine of this study ranks it first (question 15 in Appendix B).

Semantic search is designed to address this limitation, and hybrid search has been proposed for dataset search (Terrenzi et al., 2026). However, neither is available in the public searches of EDI or the Harvard Forest Data Archive, two important sources of data for ecological research. This study brings hybrid search to EDI's 10,772 research datasets and measures it against EDI's search. Because these methods depend less on specialist terms, they could also make ecological data easier to find for researchers in other fields, educators and the general public.

Finding relevant datasets is only the first step in answering an ecological question. Many questions, such as how a variable has changed over time or where a condition occurs, cannot be answered by search alone, whether lexical, semantic or hybrid, because the answer is not stated in any dataset description. It must be derived through a custom analysis, often across several datasets. Language-model agents that write and run their own analysis code have been tested on such tasks, but they often fail. On tasks taken from published studies, the best result was 42% of tasks solved (Chen et al., 2025), and on questions that also require finding the right files, the best system reached 55% accuracy (Lai et al., 2026). For scientific archives, a multi-agent system that finds and analyzes datasets has been built for PANGAEA, a repository of Earth science data (Pantiukhin et al., 2026). This study develops a capability for such analysis: a language-model agent that takes a question in plain language, finds relevant datasets in the Harvard Forest Data Archive, writes and runs the analysis, and reports the answer together with the data and code behind it. The analysis agent is not built around particular questions, so researchers can pose their own. The analysis agent is demonstrated on three example questions provided by a Harvard Forest scientist as representative of the requests researchers make: trends in soil temperature over the past 30 years, trends in canopy nitrogen over time, and the location of recent canopy openings of at least 0.1 ha.

This study addresses two research questions:

1. Does hybrid search find datasets that the existing lexical search misses, on ecological data at the scale of a national repository, and at what cost?
2. Can a language-model agent, using the search engine as a tool, find and analyze the data needed to answer an ecological question, and how can the quality of its analysis be measured?

Section 2 describes the search engines, the test questions, the comparison with EDI, the analysis agent, and two further test sets. Section 3 presents the results for each research question, and Section 4 discusses their implications and limitations.

## 2. Methods

### 2.1 Data snapshot

EML metadata were downloaded on 26–27 December 2026 for the current contributed datasets in EDI, that is, datasets submitted by sites: 10,772 of the 10,779 datasets listed, from 37 sites, including the 460 Harvard Forest datasets. The other 7 could not be read: their submitters have not granted public read access, so PASTA+ refuses every request about them, including their metadata and their access rules, even to an authenticated account, although EDI's search lists them. The EcoTrends and Landsat collections, which were generated and loaded in bulk rather than submitted by a site (Gries et al., 2023), were excluded. The metadata were retrieved through PASTA+ (formerly PASTA; Servilla et al., 2016), the software that runs EDI's repository, using its application programming interface (API), which lets programs request metadata directly. The code, test questions and agent runs of this study are available in a public GitHub repository (hereafter, the code repository; see Data and code availability). For reproducibility, the data snapshot analyzed here is recorded in a manifest in the code repository, which lists every dataset with its revision and checksum. Each dataset's metadata were parsed into its title, abstract, keywords, creators, coverage, methods, and every data table with each column's name, definition and unit: 406,680 columns in 21,843 tables, with 282,928 column definitions that are distinct within their dataset.

### 2.2 Search engines

Five search engines were implemented, all accessible through a single search interface: two lexical (tf-idf and bm25), one semantic, and two hybrid (hybrid-tf-idf and hybrid-bm25). Each search engine gives every dataset a score for the question and lists the datasets from the highest score to the lowest.

1. **tf-idf:** field-weighted TF-IDF (term frequency–inverse document frequency, which gives more weight to words that are frequent in a dataset but rare across datasets; Salton and Buckley, 1988) over each dataset, with single words and two-word phrases. Each word or phrase in a text receives one TF-IDF value, and the values of all words and phrases together form the text's TF-IDF vector. The score of a dataset is the cosine similarity between its vector *d* and the vector of the question, *q*, which measures how closely the two vectors point in the same direction:

    <p align="center" style="text-align: center"><i>score</i> = (<i>q</i> · <i>d</i>) / (‖<i>q</i>‖ ‖<i>d</i>‖)&emsp;&emsp;(1)</p>

    Fields are weighted by repeating their text (title 4 times, keywords 3, abstract 2; table descriptions, file names and column names once). This approach, introduced for BM25 (Robertson et al., 2004), has been adapted here for TF-IDF.

    Column definitions are kept in a second index, because a dataset can have hundreds of them and they would outweigh its title in the first. Each definition is indexed separately, so a question can find a dataset through a single column, even when the dataset's title and abstract do not contain the question's words. Datasets added through this second index are placed after those from the first, in max(2, ⌊<i>n</i>/4⌋) of the <i>n</i> positions in a result list that are reserved for them (e.g., 15 of the 60 positions hybrid-tf-idf uses). These positions go to the datasets with the best-matching single column definition that are not already in the list.

2. **bm25:** plain Okapi BM25 (Robertson and Zaragoza, 2009), a standard lexical ranking function, as a textbook baseline. The score of a dataset is the sum, over the words of the question, of the word's rarity across datasets multiplied by its frequency in the dataset:

    <p align="center" style="text-align: center"><i>score</i> = Σ<sub><i>t</i></sub> ln(1 + (<i>N</i> − <i>n<sub>t</sub></i> + 0.5) / (<i>n<sub>t</sub></i> + 0.5)) · <i>f<sub>t</sub></i> (<i>k</i><sub>1</sub> + 1) / (<i>f<sub>t</sub></i> + <i>k</i><sub>1</sub> (1 − <i>b</i> + <i>b</i> <i>L</i> / <i>L</i><sub>avg</sub>))&emsp;&emsp;(2)</p>

    where the sum is over the distinct words *t* of the question, *N* is the number of datasets, *n<sub>t</sub>* the number of datasets that contain the word, *f<sub>t</sub>* the number of times it appears in the dataset, *L* the length of the dataset's text in words, and *L*<sub>avg</sub> the average length. The parameters are set to the common values *k*<sub>1</sub> = 1.2 and *b* = 0.75. Each further repetition of a word adds less to the score, and the score is adjusted for text length, so that long texts are not favored only because they contain more words. bm25 uses the same text as tf-idf, with single words only and no column-definition index.

3. **semantic:** each dataset is embedded as one 1,024-dimensional vector with bge-m3 (Chen et al., 2024; 567 million parameters; run locally through Ollama [Ollama, 2026], a program for running language models on one's own computer) from its title, keywords, abstract and distinct column definitions. A question is embedded the same way, and the score of a dataset is the cosine similarity between its embedding and that of the question (Equation 1).

4. **hybrid-tf-idf:** combines the semantic ranking with the top 60 of tf-idf. The score of a dataset is computed by reciprocal rank fusion (Cormack et al., 2009), which combines rankings by each dataset's rank rather than its score:

    <p align="center" style="text-align: center"><i>score</i> = 1 / (<i>k</i> + <i>r</i><sub>semantic</sub>) + <i>w</i> / (<i>k</i> + <i>r</i><sub>lexical</sub>)&emsp;&emsp;(3)</p>

    where *r*<sub>semantic</sub> and *r*<sub>lexical</sub> are the ranks of the dataset in the semantic and lexical rankings (counted from 0, so the first dataset has rank 0), *k* is the fusion constant, set to 20, and *w* is the lexical weight, set to 0.5 (Section 2.5). The second term is omitted if the dataset is not in the top 60 of the lexical engine.

    Equation (3) is the formula of Cormack et al. (2009) with one addition, the lexical weight *w*, which scales the influence of the lexical ranking. The fusion constant *k* sets how much the top ranks count against agreement between the two rankings further down: the smaller *k*, the more a first place counts. For example, with *w* = 0.5 and *k* = 20, a dataset ranked first by the semantic engine but missing from the lexical ranking scores 1/20 = 0.050, a dataset ranked 10th by both search engines 0.052, and one ranked 20th by both 0.038; with *k* = 60, the dataset ranked 20th by both would score more than the first one (0.019 against 0.017). Cormack et al. used *k* = 60 and reported that the choice was not critical, whereas Bruch et al. (2023) found the method to be sensitive to its parameters; here both *k* and *w* were chosen on test questions (Section 2.5).

5. **hybrid-bm25:** the same as hybrid-tf-idf, with the top 60 of bm25 in place of tf-idf (Equation 3).

The field weights, the two-word phrases, the positions reserved for column definitions, the lexical top 60, and the embedding model were set by hand and not tuned; only *w* and *k* were chosen on test questions (Section 2.5). All settings, with their values and how each was set, are listed in Appendix C.

All five search engines run on a single Windows laptop and require no internet connection once the indexes have been built.

### 2.3 Test questions

Test collections for dataset retrieval have been built for the open data sites of the US and Japanese governments (Kato et al., 2021), for biodiversity research (Löffler et al., 2021a), and for the social sciences, from datasets and the publications that reuse them (Kim et al., 2026). To evaluate the performance of the search engines on EDI's datasets, 186 test questions were created. Each question is one that a researcher might type into a search engine, and is paired with one dataset, its target (any revision of that dataset is accepted; for one question, any of three datasets is accepted). For example, the target of both "crustacean zooplankton species richness in North American lakes" and "how many kinds of tiny swimming animals a lake holds depending on its size" is the dataset "Crustacean Zooplankton Species Richness in 66 North American Lakes" ([knb-lter-ntl.223](https://doi.org/10.6073/pasta/b4a10f2b96c3799838a9193ac2cf5956)): the first question uses terms from the dataset's metadata (its title, keywords and abstract), and the second paraphrases them in plain language. We call the first kind of question *in metadata terms* and the second *paraphrased*: a paraphrased question asks for the same data without the words of the target's metadata. The search engine receives only the question, and the higher it ranks the target, the better its performance on that question. The test questions form three sets (Table 1): a curated set (26 questions) and a search tuning set (80), which were both used to choose the lexical weight *w* and the fusion constant *k* of the hybrid search engines (Section 2.5), and a held-out set (80), on which no setting was chosen, to test that choice on questions that played no part in it. The rewriting instruction (Section 2.6) was developed on the search tuning set only. All results in Sections 3.1–3.3 use these 186 questions; two further test sets are described in Section 2.8.

The curated set (26 questions) was compiled by the author with AI assistance from dataset metadata: 18 of its questions target Harvard Forest datasets and 8 target other EDI datasets, including sentences from papers that cite a dataset. The search tuning set and the held-out set (80 questions on 40 datasets each) were generated by a language model, working under the author's direction, from the metadata of 80 randomly selected datasets, a way of building test collections that has been studied for retrieval evaluation (Rahmani et al., 2024). Questions in metadata terms test whether a search engine finds a dataset when the searcher uses its authors' terms; paraphrased questions test whether it finds it when the searcher does not. All search engines are evaluated on both. Results are reported separately for each group, because the origin and wording of a question may affect how difficult it is.

| Group | Questions | Written by | How |
|---|---:|---|---|
| Curated set | 26 | Author, with AI assistance | 17 questions on Harvard Forest datasets (10 in metadata terms, 7 paraphrased), 4 further questions in metadata terms, 3 sentences from papers citing an EDI dataset, and shortened versions of 2 of these sentences (all listed in Appendix B) |
| Search tuning set, metadata terms | 40 | Language model | 40 EDI datasets drawn at random by code (fixed seed; not Harvard Forest; at most 4 per site; 18 sites). Each question uses terms from the dataset's metadata |
| Search tuning set, paraphrased | 40 | Language model | The same 40 datasets, asked the way a researcher who has never seen the dataset might: plain language, no title words, site names, acronyms or Latin names, places as regions |
| Held-out set, metadata terms | 40 | Language model | 40 other datasets (new seed, none of the search tuning set's datasets; 20 sites), written after *w* and *k* were fixed |
| Held-out set, paraphrased | 40 | Language model | The same 40 datasets, paraphrased as in the search tuning set |

*Table 1. The sets of test questions of Sections 3.1–3.3: how many questions, who wrote them, and how.*

The 160 further questions were generated by Claude Opus 5.5 from each dataset's title, keywords and the first 900 characters of its abstract. The held-out questions were generated in a separate session, in which the model was given only these descriptions and the writing rules. It was not shown any search results, so the questions could not be adapted to favor a particular search engine. Paraphrasing was checked by *word overlap*: the share of a question's content words (all words except common ones such as "the", "of" or "how", with plurals reduced to the singular) that also appear in the target's title, abstract and keywords, from 0 (none of them) to 1 (all of them). Of the two example questions above, the one in metadata terms has a word overlap of 1.00, and the paraphrased one 0.22: only 2 of its 9 content words, "lake" and "size", appear in the dataset's metadata. The 7 paraphrased Harvard Forest questions in the curated set average 0.33 (range 0.00–0.60); the generated paraphrased questions were required to stay at or below 0.50 and to average no more than 0.33. They average 0.25 (search tuning set) and 0.26 (held-out set); questions in metadata terms average 0.98 and 0.99.

### 2.4 Comparison with EDI

Each question was sent to EDI's search (the Solr index behind EDI's portal, through an authenticated API account, with relevance sorting) and to each of the five search engines, and the rank of the target was recorded to depth 100. EDI's search was queried on 27 December 2026, right after the download was completed, so that EDI's search covered the 10,772 datasets the search engines searched, and in addition the 7 that it lists but whose metadata cannot be read (Section 2.1). Two results are reported: *found*, the number of questions with the target in the top 5, and a paired comparison: per question, whether the search engine ranked the target higher than EDI, lower, or the same. A two-sided exact sign test on higher versus lower (questions with the same rank dropped) gives the probability of a split at least that uneven by chance. Differences were tested at a significance level of 0.05. The held-out set gives the main estimate, because no setting was chosen on its questions; the search tuning set and the curated set are reported alongside it.

### 2.5 Choosing the lexical weight and the fusion constant

The lexical weight *w* and the fusion constant *k* of Equation (3) were chosen on the search tuning set and the curated set (106 questions). Values of *w* in {1.0, 0.75, 0.5, 0.35, 0.25} were combined with values of *k* in {10, 20, 40, 60}, and for each combination the targets found by both hybrid search engines were counted separately for the paraphrased questions, the questions in metadata terms and the curated set (Table 3, Section 3.2). The setting to be used was fixed in advance as the round value that improves both hybrid search engines on paraphrased questions without losing questions in metadata terms; the values this rule selected are reported in Section 3.2. Because *w* and *k* were chosen on these questions, the held-out set was written after they were fixed, and *w* = 1.0 and *w* = 0.5 (both with *k* = 20) were compared on it with the sign test of Section 2.4 and a 95% bootstrap interval of the gain in targets found (10,000 resamples of the datasets).

### 2.6 Rewriting the question

Paraphrased questions belong to the test (Section 2.3); rewriting belongs to the search system and works in the opposite direction: instead of moving a question away from the words of dataset metadata, a language model moves it toward them, at search time and without seeing any dataset. In information retrieval this is called query rewriting; the model's output is called the *rewrite*. A language model was used to rewrite each question into the vocabulary of dataset metadata: measured variables, method or instrument, organism group, habitat, and kind of study, keeping every place and year and inventing no site or dataset name (the same instruction for every question and model). Claude Haiku 5.5 and Claude Sonnet 5.5 were called through Anthropic's Messages API (Anthropic's official Python client; default temperature, at most 200 output tokens). Each search engine received either the rewrite alone or the question followed by the rewrite (appended). The instruction and the two modes (rewrite alone, appended) were tried on the search tuning set. Before the held-out questions were searched, one primary test was fixed: hybrid-bm25 with the Haiku rewrite appended against hybrid-bm25 without rewriting, on the held-out paraphrased questions; every other combination is reported as exploratory. The held-out questions were then searched once, as were the 26 curated questions. Because repeated calls can return different text, each rewrite was saved, and all results are computed from the saved rewrites.

### 2.7 The analysis agent

The analysis agent (code in `hf_analyst`) follows the tool-use design of language-model agents: a language model works in a loop, and in each model turn it calls one of a fixed set of tools, whose result is returned to it. Figure 1 shows its four parts: the loop, the language model, the tools, and the data the tools reach.

**The loop.** A run starts from the question and the system prompt, and ends when the model calls final_answer with an answer that passes its checks, or after 25 model turns. A model that stops calling tools before final_answer is reminded once to finish with it, and the run ends if it stops again. The model chooses which tool to call and in what order, so the choice of datasets and the analysis are left to it.

**The language model.** Two language models were used, with the same system prompt and tools: Claude Opus 5.5, through the Anthropic API, with adaptive reasoning at high effort; and gpt-oss:20b, a free, openly available model from OpenAI, run locally on CPU through Ollama. The system prompt, quoted in the code repository, describes the Harvard Forest Data Archive and a way of working: search with two or three phrasings, read the descriptions of the most promising datasets, load the coarsest table that can answer the question, analyze it, check units, missing values and gaps, and report only numbers that a script of the run has printed.

**The tools.** The six tools, numbered as in Figure 1, are:

1. **search_datasets**: the Harvard Forest version of hybrid-tf-idf over the 458 datasets in the Harvard Forest Data Archive when the runs were made (459 in the data snapshot; EDI lists 460 datasets), identified by codes such as hf005. It is the fusion of Section 2.2 with the lexical weight kept at 1.0 (only the search engines over EDI use 0.5).
2. **describe_dataset**: a dataset's title, years, place, abstract, methods and every column with units and definitions.
3. **load_table**: downloads one table and shows its first rows and a summary of each column.
4. **run_python**: runs a script the model writes (pandas, numpy, scipy, statsmodels, matplotlib) in the sandbox described below, for at most 300 s.
5. **trend_over_years** (hereafter, the trend tool): takes a table, a value column, a year or date column, the rows to keep, a group column, months, years and a completeness share, and writes a plain script, run like any run_python script. The script averages groups first, leaves out incomplete years by a printed rule, and fits ordinary least squares with a Newey-West confidence interval (which allows for correlation between successive years), the Theil-Sen slope (a median slope, less affected by outliers) and the Mann-Kendall test (a rank-based test for trend).
6. **final_answer**: takes the answer, whether the data can answer the question (yes, partly, no), the datasets used, figures, caveats and the main result in fixed fields, and refuses invalid dataset ids or figures.

**The data.** search_datasets and describe_dataset read the metadata of the Harvard Forest datasets in the data snapshot (Section 2.1). load_table downloads data tables from the web server of the Harvard Forest Data Archive into a local cache, so that each table is downloaded once. Scripts run in a sandbox with no network, which reads only downloaded tables and writes only in the run folder. Every model turn, script and output is saved in the run folder, from which code computes the quality measures described below and shows them, with their evidence, on a review page.

![Figure 1](figures/fig1-agent-flow.png)

*Figure 1. Design of the analysis agent. Left: the loop, in which the language model receives the question and, in each model turn, calls one tool and reads its result, for at most 25 model turns. Middle: the six tools, numbered as in Section 2.7. Right: the data each tool reaches. Bottom: every model turn, script and output is saved in the run folder, from which code computes the quality measures shown on the review page.*

As examples, three questions provided by a Harvard Forest scientist were run, word for word:

1. What are trends over the past 30 years in soil temperatures at the Harvard Forest?
2. What are trends in canopy nitrogen over time at the Harvard Forest?
3. Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?

**Runs.** Claude Opus 5.5 was run three ways per question: one run (3 December 2026); five repeats without the trend tool and with search_datasets restricted to its lexical ranking (5 December; hereafter the *first repeats*); and five repeats with the trend tool (10 December; the *trend-tool repeats*), $3.43 in all. gpt-oss:20b was run six times per question without the trend tool (5 and 7 December). In all, 51 runs: 33 with Claude Opus 5.5 and 18 with gpt-oss:20b.

**Reference datasets.** Two language-model judges (Claude Opus 5.5 with full dataset descriptions, Claude Sonnet 5.5 with short ones) graded a fixed pool of 100 candidate datasets per question from 0 to 3. A dataset is *relevant* if its two grades add up to 4 or more (14 datasets for question 1, 4 for question 2, 7 for question 3) and *core* if both judges graded it 3 (hf005, the soil warming experiment, for question 1; hf008, the Chronic Nitrogen Amendment Experiment, for question 2; hf453, the annual tree health and mortality survey of the Harvard Forest ForestGEO plot, for question 3). The main result of each run and three known issues per question (with a text pattern that detects a mention) were extracted from the answers and the data, and are shown with their evidence on a review page; no person has reviewed them yet.

**Measures**, computed by code from the saved runs, per model and batch: finished (the run called final_answer); same main result across repeats (the first dataset named and the result's unit, compared as spelled, not the model's own wording) and same direction; relevant datasets read (a script names the dataset); core dataset used; years asked, available and analysed; data problems handled (wrong dates, pooled treatments, uneven groups), from data checks and code patterns; analysis methods in the scripts (trend fit, robust test such as Theil-Sen or Mann-Kendall, a completeness rule (years with too few measurements are left out), autocorrelation), from code patterns; known issues mentioned; numbers traced (every number in the answer appears in some script's printed output); near-repeated searches; and median time and cost. Each saved script was also re-run in a copy of its run folder and its output compared with the saved one.

### 2.8 Two further test sets

Two further test sets give the comparison of Section 2.4 more targets than the 40 paraphrased questions of the held-out set. For each, the rules of construction and the primary tests were fixed in the code repository before any of its questions was searched.

The first set consists of generated questions, written as in Section 2.3. A total of 1,420 EDI datasets were drawn at random (fixed seed) from a pool of 9,560: datasets outside Harvard Forest with an abstract of at least 200 characters, each dataset once, excluding every dataset targeted by the 186 questions and 40 datasets reserved for a separate curated test, with at most 75 datasets from one site. They were split by site into a training set (the 420 new datasets together with the 80 of the search tuning and held-out sets), a validation set (500) and a test set (500). Claude Opus 5.5 wrote two questions for each new dataset, one in metadata terms and one paraphrased, under the writing rules of Section 2.3 and in batches of 50 datasets. A reply was accepted only if every question in metadata terms shared at least half of its content words with the dataset it was labelled with. A paraphrased question whose word overlap with its target's metadata exceeded 0.33 (1,386 of the 1,420 first drafts, mean 0.65) was sent once more to the same model with the words it shared with the metadata, and this *second draft* was kept if its word overlap was lower. The paraphrased questions of each set average a word overlap of 0.15, and none exceeds 0.50. Writing and rewording took 59 requests and cost $21.76. Settings are tuned on the training set and chosen on the validation set; the test set is searched once, after the search system has been frozen. Its primary tests compare the semantic engine, and hybrid-bm25 with the Haiku rewrite appended (the combination of the primary test of Section 3.3), with EDI's search by the sign test of Section 2.4, with a 95% bootstrap interval that resamples whole sites, because up to 75 datasets come from one site.

The second set uses sentences that other researchers wrote. DataCite, which registers EDI's dataset DOIs, records links between a dataset and the publications that cite it; 3,603 such links were downloaded on 1 January 2027. The links were shuffled with a fixed seed and taken in that order, at most 5 per dataset, so that a few much-cited datasets do not dominate. The first 100 pairs form a development part, used only to develop the extraction and the judges' prompts; the test part consists of further blocks of 100 pairs, each complete only when every paper in it has been read or found unobtainable, so that which papers are read does not depend on where they are published. Each citing paper's full text was read, where possible, from open sources (Europe PMC and open PDFs found through OpenAlex) and otherwise saved by hand by the author. In each paper, code finds the candidate sentences that name the dataset, by DOI, dataset identifier, title, or creator and year, or that carry the in-text marker of the reference-list entry for the dataset, together with the sentences of a data-availability statement that name it. Before a sentence is used, its identifiers and citation markers are removed (masking), because a search would otherwise match the DOI or title directly.

Because a paper can name a dataset in several sentences, two selections of one sentence per pair are kept apart. Selection R takes the first candidate of a fixed ranking by how the sentence points to the dataset: a body sentence naming it by identifier or carrying its reference marker first, then a body sentence with its creator and year that shares at least two content words with its metadata, then a data-availability sentence, then any other creator-and-year match. Selection J asks a language-model judge whether each of the first five candidates refers to the dataset and takes the first that does. Two judges, both Claude Opus 5.5 without extended reasoning and with at most 512 output tokens, answer from the masked sentence. Judge A classifies why the sentence cites the dataset (it describes the data, says the data were used, states where they are available, or other) from the sentence alone; judge B states whether the sentence refers to this dataset (yes, partly, no, or unclear), given the dataset's title, keywords and the start of its abstract. Their prompts are quoted word for word in the code repository, and every reply is saved with the checksum of its prompt and the model version the API reported, so that every result can be recomputed without calling the model again. A sentence is *primary* if judge A says it describes the data and judge B says it refers to the dataset: the case in which a search can fairly be expected to find the dataset from the sentence. As for the other sets, a target is found if any revision of it is in the top 5.

## 3. Results

### 3.1 Comparison with EDI's search

All results in this section use the search engines as described in Section 2.2, with the chosen settings: lexical weight *w* = 0.5 and fusion constant *k* = 20 in both hybrid search engines, the lexical top 60 in the fusion, and bge-m3 embeddings (all settings in Appendix C). The questions are searched as written, without rewriting (rewriting is reported in Section 3.3). EDI's search is queried with relevance sorting (Section 2.4).

Of the 40 targets of the held-out paraphrased questions, EDI's search found 10, the semantic engine 13, and both hybrid search engines 15 (Table 2; Figure 2). Each of the three search engines ranked the target higher than EDI's search on more questions than lower: semantic on 20 against 10, hybrid-tf-idf on 17 against 12, and hybrid-bm25 on 19 against 11. None of these differences was significant (p = 0.10, 0.46 and 0.20). The search tuning set shows the same direction: EDI's search found 6, the semantic engine 12 and both hybrid search engines 11, and the three search engines ranked the target higher on 20–22 questions and lower on 10–11 (p = 0.05–0.15). In all six comparisons of the semantic engine or a hybrid search engine with EDI's search on paraphrased questions, the search engine ranked the target higher more often than lower. Pooling the two sets, which was not planned in advance, the semantic engine, which has no setting chosen on test questions, ranked the target higher on 40 questions and lower on 21 (p = 0.020). The lexical engines did not show this direction: tf-idf was significantly worse than EDI's search on both sets, and bm25 was not significantly different.

Of the 40 targets of questions in metadata terms, EDI's search found 39 (held-out set) and 37 (search tuning set), and the semantic and hybrid search engines 37–38; none of them differed significantly from EDI's search. tf-idf was significantly worse on both sets.

Of the 26 targets of the curated set, EDI's search found 12 and the five search engines 7–10; no search engine differed significantly from EDI's search (p ≥ 0.66).

The 7 datasets that EDI's search lists but the search engines could not read (Section 2.1) do not affect these comparisons: for none of the 186 questions does EDI's search rank one of them above a target in its top 100 (queried on 2 January 2027).

| Search engine | Held-out, paraphrased | Held-out, metadata terms | Search tuning, paraphrased | Search tuning, metadata terms | Curated set |
|---|---:|---:|---:|---:|---:|
| EDI's search | 10 | 39 | 6 | 37 | 12 |
| tf-idf | 3 (6 / 20, **0.009**) | 35 (3 / 13, **0.02**) | 2 (5 / 19, **0.007**) | 33 (2 / 10, **0.04**) | 8 (8 / 10, 0.81) |
| bm25 | 4 (8 / 15, 0.21) | 36 (3 / 7, 0.34) | 2 (9 / 16, 0.23) | 36 (3 / 10, 0.09) | 10 (7 / 8, 1.00) |
| semantic | 13 (20 / 10, 0.10) | 37 (3 / 6, 0.51) | 12 (20 / 11, 0.15) | 38 (3 / 1, 0.63) | 7 (9 / 11, 0.82) |
| hybrid-tf-idf | 15 (17 / 12, 0.46) | 38 (3 / 8, 0.23) | 11 (21 / 10, 0.07) | 38 (3 / 4, 1.00) | 9 (10 / 9, 1.00) |
| hybrid-bm25 | 15 (19 / 11, 0.20) | 38 (3 / 7, 0.34) | 11 (22 / 10, 0.0501) | 38 (3 / 2, 1.00) | 10 (12 / 9, 0.66) |

*Table 2. Targets found (target in the top 5), of 40 questions per held-out and search tuning group and 26 in the curated set. In brackets: the number of questions on which the search engine ranked the target higher / lower than EDI's search, and the sign-test p. Bold: significant (p < 0.05); all four significant differences are tf-idf ranking the target lower than EDI's search.*

Once the indexes were loaded, a typical hybrid search took approximately 0.6 s on the laptop.

![Figure 2](figures/fig2-found-in-top5.png)

*Figure 2. Share of targets found, for EDI's search and two of the five search engines, by question group. Questions in metadata terms are easy for all three; paraphrased questions separate them.*

### 3.2 The lexical weight

The hybrid-tf-idf engine with equal weights (*w* = 1.0) found only 5 of the 40 paraphrased targets of the search tuning set, fewer than the semantic engine alone (12). In all 7 questions whose target the semantic engine found and hybrid-tf-idf did not, the target was missing from the lexical engine's top 60, so datasets that matched a few words received both terms of Equation (3) and passed it. Lowering *w* raised the number of paraphrased targets found and did not hurt questions in metadata terms (38 of 40 in every case but two, where it was 37; Table 3). With *k* = 10 or 20, hybrid-tf-idf found 11 of the 40 paraphrased targets at *w* = 0.5 instead of 5 or 6 at *w* = 1.0, and lower weights found no more; larger values of *k* needed a lower weight to reach a similar level (11 at *w* = 0.35 with *k* = 40, 12 at *w* = 0.25 with *k* = 60). The rule of Section 2.5 selected *w* = 0.5 with *k* = 20 (bold in Table 3). The chosen setting is not the best in every column of Table 3: hybrid-bm25 found up to 13 paraphrased targets (*k* = 40 with *w* = 0.35, and *k* = 60 with *w* = 0.25), and on the curated set the change from *w* = 1.0 to 0.5 cost it two targets (12 to 10).

| Search engine | *w* | *k* = 10 | *k* = 20 | *k* = 40 | *k* = 60 |
|---|---:|---:|---:|---:|---:|
| hybrid-tf-idf | 1.0 | 6 / 10 | 5 / 9 | 5 / 8 | 5 / 8 |
| hybrid-tf-idf | 0.75 | 10 / 9 | 8 / 9 | 6 / 9 | 6 / 10 |
| hybrid-tf-idf | **0.5** | 11 / 9 | **11 / 9** | 9 / 9 | 6 / 8 |
| hybrid-tf-idf | 0.35 | 11 / 9 | 11 / 9 | 11 / 9 | 9 / 9 |
| hybrid-tf-idf | 0.25 | 11 / 9 | 11 / 8 | 11 / 9 | 12 / 9 |
| hybrid-bm25 | 1.0 | 8 / 12 | 9 / 12 | 10 / 11 | 10 / 10 |
| hybrid-bm25 | 0.75 | 11 / 11 | 11 / 12 | 12 / 11 | 11 / 11 |
| hybrid-bm25 | **0.5** | 10 / 10 | **11 / 10** | 11 / 10 | 12 / 10 |
| hybrid-bm25 | 0.35 | 12 / 10 | 12 / 10 | 13 / 10 | 12 / 10 |
| hybrid-bm25 | 0.25 | 11 / 9 | 12 / 9 | 12 / 9 | 13 / 10 |

*Table 3. Targets found for each lexical weight w and fusion constant k: paraphrased questions of the search tuning set (of 40) / curated set (of 26). Questions in metadata terms: 38 of 40 in every cell except hybrid-tf-idf at w = 1.0 with k = 40 and 60 (37). Bold: the chosen setting.*

Table 4 compares the two weights on the held-out set, whose questions were written after *w* and *k* were fixed, and Figure 3 shows the paraphrased targets found on both sets.

| Search engine | Paraphrased: found, w 1.0 → 0.5 | Target ranked higher / lower with w = 0.5 | p | Metadata terms: found, w 1.0 → 0.5 |
|---|---:|---:|---:|---:|
| hybrid-tf-idf | 13 → 15 | 21 / 2 | < 0.001 | 38 → 38 |
| hybrid-bm25 | 13 → 15 | 15 / 3 | 0.008 | 38 → 38 |

*Table 4. The two hybrid engines at w = 1.0 and w = 0.5 on the held-out set (40 datasets): targets found, and the number of paraphrased questions whose target was ranked higher / lower with w = 0.5, with the sign-test p.*

The lower weight moves the target up far more often than down, and does not hurt questions in metadata terms. The gain in targets found (+2 of 40) is smaller than on the search tuning set (+6 for hybrid-tf-idf), as expected when a setting is chosen on the questions it is evaluated on. With 40 datasets, this count is uncertain: the 95% bootstrap interval of the gain (Section 2.5) is −2 to +6 for hybrid-tf-idf and 0 to +5 for hybrid-bm25 on the held-out set, against +2 to +11 for hybrid-tf-idf on the search tuning set. The evidence that the lower weight helps on held-out questions is therefore the direction of the rank changes, not the number of targets found. On the curated set the change cost hybrid-tf-idf one Harvard Forest question in metadata terms and gained it another question in metadata terms (Table B3); hybrid-bm25 lost two Harvard Forest questions in metadata terms.

![Figure 3](figures/fig3-fusion-weight.png)

*Figure 3. Targets of paraphrased questions found (of 40) by the two hybrid search engines at lexical weight w = 1.0 and 0.5. Left: the search tuning set. Right: the held-out set (40 other datasets; questions written after w was fixed).*

### 3.3 Rewriting the question

All results in this section use hybrid-bm25 with the settings of Section 3.1, searched with the question followed by its rewrite by Claude Haiku 5.5 or Claude Sonnet 5.5 (appended; Section 2.6).

The primary test compared hybrid-bm25 with and without the Haiku rewrite appended, on the held-out paraphrased questions (Section 2.6). Appending the rewrite raised the targets found from 15 to 22 of 40; the target moved up on 22 questions and down on 8 (p = 0.016; Table 5 and Figure 4). The same search found 38 of the 40 targets of held-out questions in metadata terms both with and without rewriting (4 higher, 3 lower, p = 1.00).

| Questions | No rewriting | Haiku, appended | Higher / lower | p | Sonnet, appended | Higher / lower | p |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Held-out set, paraphrased (40; primary test)** | 15 | **22** | 22 / 8 | **0.016** | 26 | 21 / 5 | 0.002 |
| Held-out set, metadata terms (40) | 38 | 38 | 4 / 3 | 1.00 | 36 | 2 / 9 | 0.07 |
| Search tuning set, paraphrased (40) | 11 | 21 | 26 / 4 | < 0.001 | 24 | 28 / 7 | < 0.001 |
| Curated set (26) | 10 | 9 | 13 / 9 | 0.52 | 15 | 15 / 4 | 0.019 |

*Table 5. Targets found by hybrid-bm25 without rewriting and with a Haiku or Sonnet rewrite appended to the question. Higher / lower: questions whose target was ranked higher / lower with the rewrite than without it; p: sign test. Bold: the primary test.*

![Figure 4](figures/fig4-rewrite.png)

*Figure 4. Targets found by hybrid-bm25, without rewriting and with a Haiku or Sonnet rewrite appended to the question.*

Compared with EDI's search on the same held-out paraphrased questions (EDI found 10), hybrid-bm25 with the Haiku rewrite appended ranked the target higher on 29 questions and lower on 8 (p < 0.001); with Sonnet, on 29 and 6 (p < 0.001). Haiku appended was not significantly different from EDI's search on held-out questions in metadata terms (EDI 39 found; Haiku 38, 3 higher / 6 lower, p = 0.51), and Sonnet appended was significantly worse (36 found; 2 / 10, p = 0.04). Neither differed significantly from EDI's search on the curated set (EDI 12; Haiku 9, 13 higher / 9 lower, p = 0.52; Sonnet 15, 14 / 7, p = 0.19).

The other combinations are exploratory. Searching with the rewrite alone was riskier: it dropped the question's exact words, and with Sonnet the questions in metadata terms fell from 38 to 29–30 found. The primary combination made no significant difference on the curated set; Sonnet appended found 15 of 26 against 10 without rewriting and EDI's 12, but this was one of 12 rewriting combinations examined and is exploratory, to be confirmed. All rewrites of 186 questions by both models used about 87,000 input and 27,000 output tokens, a cost of cents.

### 3.4 The analysis agent on the three example questions

Table 6 and Figure 5 summarize the runs. Claude Opus 5.5 figures are from the first repeats unless marked as trend-tool repeats (Section 2.7); gpt-oss:20b figures are from its six runs per question.

![Figure 5](figures/fig5-agent.png)

*Figure 5. The analysis agent on the three questions: how many runs finished, used the core dataset, and agreed on the main result (Claude Opus 5.5, 5 runs each), and how many gpt-oss:20b runs finished (6 each).*

| | 1. Soil temperature, 30 years | 2. Canopy nitrogen | 3. Canopy openings ≥ 0.1 ha, < 10 years |
|---|---|---|---|
| **Opus: finished** | 5 of 5 | 5 of 5 | 5 of 5 |
| **Opus: core dataset used** | 5 of 5 (hf005) | 5 of 5 (hf008) | 2 of 5 (hf453) |
| **Opus: main result** | Warming in all 5. 4 of 5 lead with the Fisher station, 10 cm, 0.41 °C per decade (hf001, 2002–2025); 1 with the warming-experiment control plots, 5 cm, 0.93 °C per decade (hf005, 1992–2023) | Identical in all 5: control oak foliage +0.095 %N per decade (p = 0.06, 1988–2011), no clear trend; a rise where nitrogen was added | From 0 to 3 openings; 3 of 5 agree. The 2 runs that used the ForestGEO plot data (hf253 and hf453) found 2 and 3 openings in 2019–2024; 3 of 5 rest on fewer than half of the 10 years asked |
| **Opus: data problems handled** | 5 of 5 (rebuilt hf005 dates) | 5 of 5 | – |
| **Opus: known issues mentioned** | 14 of 15 | 15 of 15 | 9 of 15 |
| **Opus: numbers traced** | 148 of 148 | 159 of 160 | 115 of 123 |
| **Opus: methods** | trend fit 5, robust test 5, completeness rule 5, autocorrelation 1 | robust test 3, completeness 2, autocorrelation 0 | – |
| **Opus, trend-tool repeats** | Trend tool used in 4 of 5; autocorrelation checked in 5 of 5 (first repeats: 1 of 5); split: 3 lead with hf005 (0.86–0.92 °C per decade), 2 with hf001 (0.41); same main result 3 of 5 | Trend tool used in 0 of 5 (runs fit one trend per species); autocorrelation checked in 5 of 5 (first repeats: 0 of 5); same main result 4 of 5 | Same main result 1 of 5 |
| **Opus: median time, cost** | 83 s, $0.33 | 36 s, $0.20 | 40 s, $0.16 |
| **gpt-oss:20b** | Finished 2 of 6; results 0.08 to 0.96 °C per decade; no robust test; 2.5 to 20 min per run on CPU | Finished 4 of 6; 0.084 %N per decade where stated, control and fertilized plots pooled; data problems handled in 1 of 7 | Finished 1 of 6; never used the core dataset; up to 13 near-repeated searches in a run |
| **Summary** | Right kind of data and same direction in all 5 runs; the leading dataset varied | Same dataset and same result in all 5 first repeats (4 of 5 trend-tool repeats) | No consistent answer; the Harvard Forest Data Archive has no recent canopy-gap map, so the question is partly unanswerable |

*Table 6. The analysis agent on the three example questions, for the measures of Section 2.7: Claude Opus 5.5 (first repeats unless marked as trend-tool repeats) and gpt-oss:20b (six runs per question).*

Other measured properties:
- **Reproducibility.** Over all saved runs, 188 of 199 saved scripts printed the same output when re-run (allowing only paths, dates, memory addresses and digits beyond the 12th significant one). Of the other 11, 2 had also stopped with an error in their original run, because a table had not been downloaded.
- **A data problem not in the metadata.** In hf005, the Date column gives the wrong year in about 27% of rows from 2001 on, while the Year and day-of-year columns are correct. The single Opus run read the Date column, dropped 2001–2012 as "sensor problems", and still traced every number to a script; all 10 Opus repeats rebuilt the dates from Year and day of year. A trend script written without any model, and the trend tool on the same tables, both give 0.93 °C per decade for the control plots (1992–2023) and 0.41 (trend tool: 0.413) for the Fisher station (2002–2025), matching the analysis agent; the trend tool also flags the Date column as wrong in 26.6% of hf005 rows and finds no clear change in hf008 control foliar nitrogen.
- **Datasets seen but never opened.** hf018 (soil) in every soil run; hf069, hf297 and hf062 in the nitrogen runs. Opus read 2–3 of the 14 relevant soil datasets.

### 3.5 The further test sets

The test set has not been searched; it will be searched once the search system is frozen (Section 2.8). Its questions differ in form from those of the search tuning and held-out sets. The paraphrased questions of the training, validation and test sets average 19.9 words (median 20), against 12.9 in the search tuning and held-out sets and 6.7 in the seven paraphrased Harvard Forest questions of the curated set; 69% name a year, against 39% and none. The first drafts were already 18.2 words long, so the difference comes from the first drafts and not from the second drafts, although the model and its rules were the same. Longer questions give a search engine more words to match, and results on the search tuning and held-out sets may therefore not carry over to the generated set of Section 2.8.

The development part of the citation set gives a first view of sentences from citing papers. Of its 100 pairs, 10 link a dataset to an item that is not a paper, 74 papers were read and 16 are still to be obtained. Of the 74 papers read, 55 yielded at least one candidate sentence; most of the others name the dataset only in the reference list, in a table, or in a data-availability statement that describes nothing once the identifiers are masked. The two selections differ for 9 of the 55 pairs. Judge B found that 30 of the 55 sentences of selection J refer to their dataset, against 24 of selection R, and every search engine, and EDI's search, found more targets with the sentences of selection J (Table 7).

| Sentences | EDI's search | tf-idf | bm25 | semantic | hybrid-tf-idf | hybrid-bm25 |
|---|---:|---:|---:|---:|---:|---:|
| Selection R, all (55) | 12 | 10 | 13 | 14 | 15 | 15 |
| Selection R, primary (9) | 6 | 5 | 5 | 7 | 7 | 7 |
| Selection J, all (55) | 16 | 14 | 18 | 17 | 17 | 18 |
| Selection J, primary (12) | 7 | 6 | 7 | 8 | 8 | 9 |

*Table 7. Targets found (target in the top 5) from the sentences of the development part of the citation set, for the two selections of one sentence per pair (Section 2.8). Primary: judge A says the sentence describes the data and judge B that it refers to this dataset. Development result, not a test.*

Only 12 of the 55 sentences of selection J are primary, and no comparison with EDI's search can be significant with so few; on these, the semantic engine and hybrid-tf-idf found 8 targets, hybrid-bm25 9 and EDI's search 7. Sentences from citing papers often share few words with their dataset's metadata: 23 of the 55 of selection J have a word overlap below 0.20, and none of the search engines found more than 1 of their targets (EDI's search 2). Many citing sentences say that a dataset was used or where it is available without describing it (judge A: 26 of 55), which no search can be expected to turn into the dataset.

## 4. Discussion

### 4.1 Comparison with EDI's search

The semantic and hybrid engines ranked the target higher than EDI's search more often than lower in all six comparisons on paraphrased questions, but no single comparison was significant. EDI's lexical search is hard to beat when a question is in metadata terms: none of the five search engines was significantly better, and tf-idf was significantly worse. Of the 40 targets of the held-out paraphrased questions, the semantic engine found 13 and hybrid-bm25 15, against EDI's 10; with a Haiku rewrite appended to the question, hybrid-bm25 found 22 (and 21 against EDI's 6 on the search tuning set). A split of two questions higher for every one lower, such as the semantic engine's 20 against 10 on the held-out set, gives p = 0.10 with 40 datasets; the same split over 100 datasets, with about 75 questions whose rank differs from EDI's, would give p = 0.005. The curated set, with 26 questions, is too small to separate any search engine from EDI's search, and it mixes questions in metadata terms with paraphrased questions. The practical conclusion is a hybrid, not a replacement: keep the lexical engine's precision on questions in metadata terms and add semantic search for everything else.

### 4.2 Weighting the lexical ranking

With equal weights (*w* = 1.0), adding the lexical ranking to the semantic one lowered the number of paraphrased targets found below that of the semantic engine alone: hybrid-tf-idf found 5 of the 40 targets of the search tuning set, the semantic engine 12. Equal weights assume that both rankings are equally reliable, which does not hold for paraphrased questions: the lexical engine's top 60 rarely contains the target, and datasets that match a few of the question's words outrank a target that the semantic engine ranks first. Halving the lexical weight removed most of this loss. On the held-out set the target moved up in 21 of the 23 questions whose rank changed for hybrid-tf-idf, but the number of targets found rose by 2, against 6 on the search tuning set. The held-out results are therefore treated as the main estimate.

### 4.3 Rewriting the question

A rewrite by a cheap model (Haiku) into the vocabulary of dataset metadata, appended to the question rather than replacing it, found more than half of the targets (22 of 40) on the held-out set, which played no part in developing the rewriting instruction. Appending matters: the original words still carry exact names and places, and a rewrite alone can lose them. The curated questions did not improve with the cheaper model, which suggests that paraphrased questions generated by a language model are easier for a rewriting model to undo than curated questions; more questions from researchers are needed. Some remaining failures are near-duplicates (the same survey another year), which one-target scoring counts as misses. Scale also matters: the 10 Harvard Forest questions in metadata terms find their target for 9–10 of 10 among the 460 Harvard Forest datasets, but 3–8 of 10 among all of EDI, mostly because they do not name the site.

### 4.4 The analysis agent

The analysis agent is useful on two of three questions, and its errors are the instructive part. On canopy nitrogen, Opus picked the right data and gave the same result in all five first repeats and in 4 of 5 trend-tool repeats; on soil temperature, every run found warming from the right kinds of data, but runs differed in which dataset they led with. Nearly every number was traceable to a script. Its two weaknesses are the ones a domain expert would catch first: choosing among candidate datasets (4 of 5 first repeats and 2 of 5 trend-tool repeats on soil temperature led with a 23-year station dataset for a 30-year question; 3 of 5 openings runs used a dataset that cannot locate openings), and data problems that are not in the metadata (the hf005 date error). Neither is detected by checks that only verify the arithmetic: a run can trace every number to a script and still answer from the wrong rows. The measures of dataset choice, agreement across repeats and data problems are aimed at these weaknesses, and expert judgment remains the reference. Choosing the right data is not the only difficulty: in a benchmark of similar tasks, accuracy reached only 62% even when the correct files were supplied (Lai et al., 2026).

### 4.5 Limitations

All 186 search questions were based on existing datasets and written with AI assistance, except for sentences taken from papers, and 160 of them were generated by a single language model from each dataset's metadata; a researcher who has never seen the dataset would phrase questions differently. The search engines were also not tested with searchers from outside ecology, so its benefit to them remains to be measured. The rewrites come from Claude models too, so the generated questions and their rewrites come from the same model family, which may flatter rewriting. The questions of the generated set of Section 2.8 are longer than those of the search tuning and held-out sets (Section 3.5), and the judgments of the citation set come from a language model; their agreement with a second model and with a person is to be measured on the test part. Each question has one target. The analysis agent was tested on three questions, which shows behaviour but supports no general claim; its dataset grades, main results and known issues come from language-model judges and have not yet been reviewed by a person; methods and data problems are detected by code patterns, which can miss or over-count. The five search engines do not index methods, people or place names, which EDI's search does. All code, questions, rankings and agent runs are in the code repository and can be rerun.

### 4.6 Future work

The results point to further work on both the search engines and the analysis agent. The consistent direction on paraphrased questions needs a larger test to establish whether it is significant, and the two test sets of Section 2.8 are built for this purpose: the test set of 500 datasets, searched once after the search system is frozen, and the test part of the citation set. Because the citation set's sentences were written by researchers for other readers, it will also show whether gains measured on generated questions hold for the way researchers actually describe data, and, together with questions written by researchers, whether the exploratory gain from rewriting with Claude Sonnet 5.5 on the curated set holds and whether rewriting should be offered in the search interface. The development part shows that the choice of sentence matters as much as the search engine, so the two selections are reported separately until the test part is judged. For the analysis agent, relevance judgments from a Harvard Forest scientist on the three example questions would replace the language-model judges as the reference for dataset choice. The trend tool made the analysis uniform, with autocorrelation checked in every run, but did not resolve which soil temperature dataset the analysis agent names first, so methods for choosing among candidate datasets are needed. Finally, the analysis agent should be tested on a wider range of questions and topics, including questions that the data of the Harvard Forest Data Archive cannot answer, to establish how well it generalizes beyond the three examples.

## Acknowledgements

The author thanks a Harvard Forest scientist for the three test questions and for guidance on the Harvard Forest data.

**Author contributions and use of AI.** The author designed the study, developed the search engines and the analysis agent, and made the research, data and modelling decisions. Claude Code, Anthropic's coding assistant running Claude Opus 5.5, was used under the author's direction to write and revise parts of the code and tests, run analyses, produce figures, and help draft and edit the text. Every number in the paper is produced by the code and data in the code repository. The author reviewed the code, results and text, and takes full responsibility for the content. The test questions were written with AI assistance or generated by a language model, as described in Section 2.3.

## Data and code availability

The code, test questions and agent runs of this study are available in the code repository, https://github.com/Mateiio/hf-dataset-search. The repository also contains the manifest of the data snapshot (downloaded 26–27 December 2026), which lists the 10,772 EDI datasets with their revisions and checksums. The datasets themselves are published by EDI at https://portal.edirepository.org.

## References

- Kato, M. P., Ohshima, H., Liu, Y.-H., Chen, H.-L. (2021). A Test Collection for Ad-hoc Dataset Retrieval. SIGIR 2021, 2450–2456. doi:10.1145/3404835.3463261.
- Löffler, F., Schuldt, A., König-Ries, B., Bruelheide, H., Klan, F. (2021a). A Test Collection for Dataset Retrieval in Biodiversity Research. Research Ideas and Outcomes, 7, e67887. doi:10.3897/rio.7.e67887.
- Löffler, F., Wesp, V., König-Ries, B., Klan, F. (2021b). Dataset search in biodiversity research: do metadata in data repositories reflect scholarly information needs? PLOS ONE, 16(3), e0246099. doi:10.1371/journal.pone.0246099.
- Gregory, K., Groth, P., Scharnhorst, A., Wyatt, S. (2020). Lost or found? Discovering data needed for research. Harvard Data Science Review, 2(2). doi:10.1162/99608f92.e38165eb.
- Kim, J. E., Lafia, S., Hemphill, L. (2026). Building a Test Collection for Social Science Dataset Retrieval. CHIIR 2026. doi:10.1145/3786304.3787949.
- Rahmani, H. A., Craswell, N., Yilmaz, E., Mitra, B., Campos, D. (2024). Synthetic Test Collections for Retrieval Evaluation. SIGIR 2024, 2647–2651. doi:10.1145/3626772.3657942.
- Terrenzi, R., Konrad, P. M., Adam, T. L., Ayvaz, S. (2026). A Reference Architecture for Agentic Hybrid Retrieval in Dataset Search. ICSA-C 2026, 542–548. doi:10.1109/icsa-c68850.2026.00098.
- Pantiukhin, D., Kuznetsov, I., Shapkin, B., Jost, A. A., Jung, T., Koldunov, N. (2026). A Hierarchical Multi-Agent System for Autonomous Discovery in Geoscientific Data Archives. arXiv (preprint). doi:10.48550/arXiv.2602.21351.
- Lai, E., Vitagliano, G., Zhang, Z., Chabra, O., Sudhir, S., Zeng, A., Zabreyko, A. A., Li, C., Kossmann, F., Ding, J., Chen, J., Markakis, M., Russo, M., Wang, W., Wu, Z., Cafarella, M. J., Cao, L., Madden, S., Kraska, T. (2026). KramaBench: A Benchmark for AI Systems on Data-to-Insight Pipelines over Data Lakes. ICLR 2026. arXiv:2506.06541.
- Chen, Z., Chen, S., Ning, Y., Zhang, Q., Wang, B., Yu, B., Li, Y., Liao, Z., Wei, C., Lu, Z., Dey, V., Xue, M., Baker, F. N., Burns, B., Adu-Ampratwum, D., Huang, X., Ning, X., Gao, S., Su, Y., Sun, H. (2025). ScienceAgentBench: Toward Rigorous Assessment of Language Agents for Data-Driven Scientific Discovery. ICLR 2025. arXiv:2410.05080.
- Ollama (2026). Ollama (version 0.40.21) [Computer software]. https://github.com/ollama/ollama.
- Robertson, S., Zaragoza, H. (2009). The probabilistic relevance framework: BM25 and beyond. Foundations and Trends in Information Retrieval, 3(4), 333–389. doi:10.1561/1500000019.
- Robertson, S., Zaragoza, H., Taylor, M. (2004). Simple BM25 extension to multiple weighted fields. CIKM 2004, 42–49. doi:10.1145/1031171.1031181.
- Salton, G., Buckley, C. (1988). Term-weighting approaches in automatic text retrieval. Information Processing & Management, 24(5), 513–523. doi:10.1016/0306-4573(88)90021-0.
- Cormack, G. V., Clarke, C. L. A., Büttcher, S. (2009). Reciprocal rank fusion outperforms Condorcet and individual rank learning methods. SIGIR 2009, 758–759. doi:10.1145/1571941.1572114.
- Bruch, S., Gai, S., Ingber, A. (2023). An analysis of fusion functions for hybrid retrieval. ACM Transactions on Information Systems, 42(1), 20. doi:10.1145/3596512.
- Gries, C., Hanson, P. C., O'Brien, M., Servilla, M., Vanderbilt, K., Waide, R. (2023). The Environmental Data Initiative: Connecting the past to the future through data reuse. Ecology and Evolution, 13, e9592. doi:10.1002/ece3.9592.
- Servilla, M., Brunt, J., Costa, D., McGann, J., Waide, R. (2016). The contribution and reuse of LTER data in the Provenance Aware Synthesis Tracking Architecture (PASTA) data repository. Ecological Informatics, 36, 247–258. doi:10.1016/j.ecoinf.2016.07.003.
- Chen, J., Xiao, S., Zhang, P., Luo, K., Lian, D., Liu, Z. (2024). M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation. Findings of the Association for Computational Linguistics: ACL 2024, 2318–2335. doi:10.18653/v1/2024.findings-acl.137.
- Holbrook, S. J., Adam, T. C., Edmunds, P. J., Schmitt, R. J., Carpenter, R. C., Brooks, A. J., Lenihan, H. S., Briggs, C. J. (2018). Recruitment drives spatial variation in recovery rates of resilient coral reefs. Scientific Reports, 8, 7338. doi:10.1038/s41598-018-25414-8.
- Kirchner, J. W., Allen, S. T. (2020). Seasonal partitioning of precipitation between streamflow and evapotranspiration, inferred from end-member splitting analysis. Hydrology and Earth System Sciences, 24, 17–39. doi:10.5194/hess-24-17-2020.
- Moore, A. C. (2023). A call to expand global change research in LTER coastal wetlands. EcoEvoRxiv (preprint). doi:10.32942/X2Z31Q.

## Appendix A. Abbreviations

Table A1 lists the abbreviations used in the paper.

**Table A1. Abbreviations**

| Abbreviation | Meaning |
|---|---|
| API | Application programming interface |
| BM25 | Best Matching 25, a lexical ranking formula |
| EDI | Environmental Data Initiative |
| EML | Ecological Metadata Language |
| LTER | Long Term Ecological Research |
| PASTA+ | The software and API behind EDI's repository |
| TF-IDF | Term frequency–inverse document frequency |

## Appendix B. The curated questions

The 26 questions of the curated set (Section 2.3), each with its target dataset, by group in Tables B1–B4. Datasets are identified by their dataset identifier, without the revision number; each link leads to the revision in the data snapshot. "Matching metadata" quotes the parts of the dataset's metadata that the question refers to. Any of the three datasets listed is accepted for question 4; its metadata strings are quoted in the same order. Questions are printed exactly as they were searched, including spacing errors from the text extraction in questions 23 and 25.

**Table B1. Harvard Forest datasets, in metadata terms (10 questions)**

| No. | Question | Target dataset | Matching metadata |
|---:|---|---|---|
| 1 | 30-minute below-canopy understory PAR at the EMS tower | [knb-lter-hfr.206](https://doi.org/10.6073/pasta/43f37233c7c9ee1513d674ea2a0510c7), Microclimate at Harvard Forest HEM, LPH and EMS Towers since 2005 | "forest understory PAR at 1 m height"; "EMS Towers" |
| 2 | microclimate at the hemlock and upper-slope towers | [knb-lter-hfr.206](https://doi.org/10.6073/pasta/43f37233c7c9ee1513d674ea2a0510c7), Microclimate at Harvard Forest HEM, LPH and EMS Towers since 2005 | "Hemlock microclimate"; "Microclimate at Harvard Forest HEM, LPH and EMS Towers" |
| 3 | microclimate at the hardwood walk-up tower | [knb-lter-hfr.282](https://doi.org/10.6073/pasta/28a6484059ff4619a24d064483bfd23d), Microclimate at Harvard Forest HDW Tower since 2014 | "HDW (Hardwood) microclimate and walkup tower" |
| 4 | measured direct and diffuse solar radiation | [knb-lter-hfr.249](https://doi.org/10.6073/pasta/763bb2443c8e15ba88e6a895cf44b381), Radiometric and Meteorological Data from Harvard Forest Barn Tower 2011-2017; [knb-lter-hfr.4](https://doi.org/10.6073/pasta/56c6fe02a07e8a8aaff44a43a9d9a6a5), Canopy-Atmosphere Exchange of Carbon, Water and Energy at Harvard Forest EMS Tower since 1991; [knb-lter-hfr.102](https://doi.org/10.6073/pasta/f3adbe87e7e506c720d0d9ee91d2b6c4), Radiation Measurements at Harvard Forest EMS Tower 1991-2007 | "total (=sum of direct and diffuse components)"; "diffuse component of PAR at 29 meters"; "solar radiation" |
| 5 | eddy covariance net ecosystem exchange carbon flux tower | [knb-lter-hfr.4](https://doi.org/10.6073/pasta/56c6fe02a07e8a8aaff44a43a9d9a6a5), Canopy-Atmosphere Exchange of Carbon, Water and Energy at Harvard Forest EMS Tower since 1991 | "eddy covariance"; "net ecosystem exchange" |
| 6 | leaf area index measured at HEM and LPH towers | [knb-lter-hfr.150](https://doi.org/10.6073/pasta/ed73b2b6a0bf3475001f2d6bf35f80a6), Leaf Area Index at Harvard Forest HEM and LPH Towers since 1998 | "Leaf Area Index at Harvard Forest HEM and LPH Towers" |
| 7 | biomass inventory biometric plots EMS tower coarse woody debris | [knb-lter-hfr.69](https://doi.org/10.6073/pasta/83d7c9df96f1a151b5375662d81784ad), Biomass Inventories at Harvard Forest EMS Tower since 1993 | "biometric plots in the footprint of the EMS tower"; "coarse woody debris" |
| 8 | harmonized Landsat Sentinel vegetation indices NDVI EVI2 | [knb-lter-hfr.365](https://doi.org/10.6073/pasta/9d868526ee6ea8618d5096f5a64d6089), Spectral Vegetation Indices from Harmonized Landsat and Sentinel-2 Data for Harvard Forest 2015-2020 | "Harmonized Landsat and Sentinel-2 Data"; "(EVI2, NDVI, NIRV)" |
| 9 | spectral vegetation indices at 30 m resolution for plots | [knb-lter-hfr.365](https://doi.org/10.6073/pasta/9d868526ee6ea8618d5096f5a64d6089), Spectral Vegetation Indices from Harmonized Landsat and Sentinel-2 Data for Harvard Forest 2015-2020 | "Spectral Vegetation Indices"; "vegetation index for this plot" |
| 10 | plot coordinates latitude longitude for long-term research sites | [knb-lter-hfr.375](https://doi.org/10.6073/pasta/836870e77aeffcf7e4959db5490bc138), Long-Term Field Research Sites at Harvard Forest since 1937 | "Long-Term Field Research Sites"; "latitude in decimal degrees" |

**Table B2. Harvard Forest datasets, paraphrased (7 questions).** The last column gives the question in Table B1 that asks for the same data.

| No. | Question | Target dataset | Matching metadata | Same data as |
|---:|---|---|---|---|
| 11 | light below the canopy | [knb-lter-hfr.206](https://doi.org/10.6073/pasta/43f37233c7c9ee1513d674ea2a0510c7), Microclimate at Harvard Forest HEM, LPH and EMS Towers since 2005 | "forest understory PAR at 1 m height" | 1 |
| 12 | how much sunlight reaches the forest floor | [knb-lter-hfr.206](https://doi.org/10.6073/pasta/43f37233c7c9ee1513d674ea2a0510c7), Microclimate at Harvard Forest HEM, LPH and EMS Towers since 2005 | "photosynthetically active radiation (PAR)"; "forest understory PAR at 1 m height" | 1 |
| 13 | cloudy versus clear sky sunlight split | [knb-lter-hfr.249](https://doi.org/10.6073/pasta/763bb2443c8e15ba88e6a895cf44b381), Radiometric and Meteorological Data from Harvard Forest Barn Tower 2011-2017 | "total (=sum of direct and diffuse components)" | 4 |
| 14 | carbon dioxide breathing in and out of the forest | [knb-lter-hfr.4](https://doi.org/10.6073/pasta/56c6fe02a07e8a8aaff44a43a9d9a6a5), Canopy-Atmosphere Exchange of Carbon, Water and Energy at Harvard Forest EMS Tower since 1991 | "Canopy-Atmosphere Exchange of Carbon"; "net ecosystem exchange" | 5 |
| 15 | how much leaf material falls each autumn | [knb-lter-hfr.151](https://doi.org/10.6073/pasta/f4e89abef140b70b3e073512ac81007d), Litterfall at Harvard Forest HEM and LPH Towers since 2002 | "Litterfall"; "leaves and fine twigs that abscise each year" | none |
| 16 | satellite greenness of the forest over time | [knb-lter-hfr.365](https://doi.org/10.6073/pasta/9d868526ee6ea8618d5096f5a64d6089), Spectral Vegetation Indices from Harmonized Landsat and Sentinel-2 Data for Harvard Forest 2015-2020 | "Spectral Vegetation Indices"; "Landsat and Sentinel-2" | 8, 9 |
| 17 | where exactly are the research plots located | [knb-lter-hfr.375](https://doi.org/10.6073/pasta/836870e77aeffcf7e4959db5490bc138), Long-Term Field Research Sites at Harvard Forest since 1937 | "locations of most long-term research studies" | 10 |

**Table B3. Further questions in metadata terms (4 questions)**

| No. | Question | Target dataset | Matching metadata |
|---:|---|---|---|
| 18 | understory light sensors at the walk-up tower | [knb-lter-hfr.206](https://doi.org/10.6073/pasta/43f37233c7c9ee1513d674ea2a0510c7), Microclimate at Harvard Forest HEM, LPH and EMS Towers since 2005 | "understory PAR sensors"; "walkup tower" |
| 19 | weekly temperature profiles in a lake | [edi.552](https://doi.org/10.6073/pasta/7b67399344129afc63cd57e99e778160), Weekly and high frequency temperature profile data and Secchi depth, Mohonk Lake, NY, USA, 1985 to 2017 | "Weekly and high frequency temperature profile data"; "Lake profiles" |
| 20 | citizen collected secchi depth measurements upper midwest | [knb-lter-ntl.300](https://doi.org/10.6073/pasta/f37505aaaa55ddb812cc4b3dc6da87f2), Upper Midwest Great Lakes Region Citizen Secchi Data 1938 - 2012 | "Upper Midwest Great Lakes Region Citizen Secchi Data"; "secchi depth" |
| 21 | coral community structure photoquadrats fore reef | [knb-lter-mcr.4](https://doi.org/10.6073/pasta/65f9aad0f4332a144238593e28be395d), MCR LTER: Coral Reef: Long-term Population and Community Dynamics: Corals, ongoing since 2005 | "Photoquadrats"; "coral community structure of the fringing, and outer reef habitats" |

**Table B4. Sentences from papers that cite an EDI dataset (3 sentences and 2 shortened versions)**

| No. | Question | Target dataset | Matching metadata | Source of the sentence |
|---:|---|---|---|---|
| 22 | As a proof-of-concept demonstration, here we apply endmember splitting analysis to Campbell and Green’s (2019) measurements of δ18O and δ2H at Hubbard Brook Experimental Forest, Watershed 3. | [knb-lter-hbr.223](https://doi.org/10.6073/pasta/f5740876b68ec42b695c39d8ad790cee), Water isotope samples from Watershed 3 at Hubbard Brook Experimental Forest, 2006-2010 | "Water isotope samples from Watershed 3 at Hubbard Brook Experimental Forest" | [Kirchner and Allen (2020)](https://doi.org/10.5194/hess-24-17-2020), p. 20, Section 2.1 |
| 23 | Coral community structure on the fore reef is quantified using photoquadrats (0.25 m 2 ) taken at 40 fixed locations located along a 50 m long transect placed along the 10 m isobath at each of six sites; photoquadrat positions were randomly selected in 2005, but thereafter the same locations have been recorded [49],[50] . | [knb-lter-mcr.4](https://doi.org/10.6073/pasta/65f9aad0f4332a144238593e28be395d), MCR LTER: Coral Reef: Long-term Population and Community Dynamics: Corals, ongoing since 2005 | "Photoquadrats"; "coral community structure"; "There are 40 quadrats per transect" | [Holbrook et al. (2018)](https://doi.org/10.1038/s41598-018-25414-8), p. 8, Methods |
| 24 | Coral community structure on the fore reef is quantified using photoquadrats taken at 40 fixed locations along a 50 m transect at the 10 m isobath at six sites | [knb-lter-mcr.4](https://doi.org/10.6073/pasta/65f9aad0f4332a144238593e28be395d), MCR LTER: Coral Reef: Long-term Population and Community Dynamics: Corals, ongoing since 2005 | "Photoquadrats"; "coral community structure"; "There are 40 quadrats per transect" | Shortened version of question 23 |
| 25 | Three studies (Byrnes 2019, 2021, 2022) were conducted at the Plum Island Ecosystems LTER, where permanent plots are arrang ed along the landscape at varying distances from the creekbank to simulate different stages of sea-level rise. | [knb-lter-pie.539](https://doi.org/10.6073/pasta/ab7c87401f08db2e682b428e524fec03), PIE LTER predation and herbivory rates associated with marsh sites used in space for time sea level rise study, Rowley, MA | "marsh sites used in space for time sea level rise study" | [Moore (2023)](https://doi.org/10.32942/X2Z31Q), Section 3.3 |
| 26 | Three studies were conducted at the Plum Island Ecosystems LTER, where permanent plots are arranged along the landscape at varying distances from the creekbank to simulate different stages of sea-level rise | [knb-lter-pie.539](https://doi.org/10.6073/pasta/ab7c87401f08db2e682b428e524fec03), PIE LTER predation and herbivory rates associated with marsh sites used in space for time sea level rise study, Rowley, MA | "marsh sites used in space for time sea level rise study" | Shortened version of question 25 |

## Appendix C. Settings

Every setting of the search engines and of the evaluation, and the embedding and language models of the search side, as kept in the code repository ([hf_search/settings.toml](../hf_search/settings.toml), from which this appendix is generated), in Tables C1–C3.

**Table C1. Search settings**

| Setting | Value | What it controls | How it was set |
|---|---|---|---|
| Field weights | title 4, keywords 3, abstract 2, table 1 | times each field (title, keywords, abstract, table descriptions) is repeated in a dataset's text for tf-idf and bm25 | set by hand, not tuned |
| Word pattern | `[A-Za-z][A-Za-z0-9_]{1,}` | what counts as a word for tf-idf and bm25: a letter, then letters, digits or _ | set by hand, not tuned |
| Word pairs (n-grams) | 1–2 words | tf-idf indexes single words and two-word phrases | set by hand, not tuned |
| Sublinear word counts | yes | tf-idf counts a word that occurs n times in a dataset as 1 + log(n) | set by hand, not tuned |
| Fewest datasets a word must be in | 1 | tf-idf keeps every word, however rare | set by hand, not tuned |
| Most datasets a word may be in | 0.6 | tf-idf dataset index: words in more than 60% of datasets dropped | set by hand, not tuned |
| Most column definitions a word may be in | 0.5 | tf-idf column-definition index: words in more than 50% of definitions dropped | set by hand, not tuned |
| Positions for column-definition matches | max(2, ⌊n/4⌋) | positions in a lexical result list of length n reserved for datasets found by their column definitions, or fewer when fewer are found | set by hand, not tuned |
| Column definitions considered | 400 | best-matching column definitions looked at per question | set by hand, not tuned |
| bm25 k1 | 1.2 | bm25 term-frequency saturation | standard default |
| bm25 b | 0.75 | bm25 length normalisation | standard default |
| Embedding model | bge-m3 | the embedding model that turns datasets and questions into vectors, for the semantic engine and the hybrid search engines | set by hand, not tuned |
| Characters embedded per dataset | 20,000 | characters of a dataset's text embedded; the rest is cut | set by hand, not tuned |
| Characters embedded per question | 6,000 | characters of a question embedded; the rest is cut | set by hand, not tuned |
| Fusion constant k | 20 | k in Equation (3): the constant added to each rank in the fusion | chosen on test questions (Section 2.5) |
| Lexical results fused | 60 | results of the lexical engine fused by the hybrid search engines | set by hand, not tuned |
| Lexical weight w, EDI's hybrid search engines | 0.5 | w in Equation (3), for the hybrid search engines over EDI | chosen on test questions (Section 2.5) |
| Lexical weight w, Harvard Forest version of hybrid-tf-idf | 1.0 | w in the Harvard Forest version of hybrid-tf-idf: plain rank fusion | set by hand, not tuned |
| Values of w tried | 1.0, 0.75, 0.5, 0.35, 0.25 | values of w combined with each value of k on the 106 questions w and k were chosen on, Section 2.5 and Table 3 | set by hand |
| Values of k tried | 10, 20, 40, 60 | values of k, the fusion constant, combined with each value of w on the same questions, Section 2.5 and Table 3 | set by hand |

**Table C2. Evaluation settings**

| Setting | Value | What it controls |
|---|---|---|
| Depth of the ranks | 100 | ranks recorded to this depth, for EDI's search and every engine |
| Found | top 5 | a target counts as found when ranked in the top 5 |
| Significance level | 0.05 | a difference from EDI's search is significant when the two-sided exact sign test gives p below this |
| Query sent to EDI's search | `defType=edismax`, `fl=packageid`, `sort=score,desc`, `rows=100` | EDI's search (Solr): its extended query parser, edismax, sorted by relevance score, 100 results, dataset ids only |
| Bootstrap resamples | 10,000, seed 20261229 | bootstrap resampling of the datasets, for the 95% interval of the gain in targets found |

**Table C3. Models**

| Model | Used for | Size | How it is run |
|---|---|---|---|
| bge-m3 | embedding model: turns datasets and questions into vectors, for the semantic engine and the hybrid search engines (Section 2.2) | 566,703,104 parameters (about 567 million), 24 layers, 1,024-dimensional vectors, inputs up to 8,192 tokens, 16-bit (F16) weights | run locally through Ollama |
| Claude Haiku 5.5 (`claude-haiku-5-5`) | language model: rewrites the question (Section 2.6) | parameter count not published | through the Anthropic API |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | language model: rewrites the question (Section 2.6) | parameter count not published | through the Anthropic API |
