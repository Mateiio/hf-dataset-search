# EDI Search: Findings

*How the hybrid search engine over the Environmental Data Initiative works, how it compares with the two searches already in use (the Harvard Forest data archive's and EDI's own portal), and what has been measured so far.*

## 1. What it searches

- **10,639** data packages: every current one in EDI's research tier
- **37** publishing scopes, from `edi` to `knb-lter-hfr`
- **277,055** distinct column definitions indexed at column level (394,343 columns in 21,212 tables)
- **0.6 s** for a typical hybrid query once warm, and about 16 s to load

The corpus is EDI's whole **contributed tier**: the research datasets, leaving out about 36,000 bulk-loaded EcoTrends and Landsat products. Each package's EML metadata file comes from EDI's own API (PASTA+), read with a free EDI account. The same parser as the Harvard Forest engine turns it into one record holding:

- title, abstract, keywords, creators, coverage and methods
- every data table, with each column's name, definition and unit

The 459 Harvard Forest packages are one scope among the 37.

**Build times.** One site (459 packages) downloads in about 6 minutes at two requests per second. All 37 scopes take about 2.5 hours. Embedding the corpus takes about 6 minutes, roughly 29 packages a second. You don't need an account to build an approximate copy: DataONE's anonymous mirror holds EML for 98.5% of these packages, and 97.2% are at the current revision (measured 13 September 2026).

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
- **hybrid and hybrid-bm25 (reciprocal rank fusion).** Semantic ranks all 10,639 packages, and the word engine returns its top 60. Each package scores `1/(20+rank_sem) + 1/(20+rank_lex)`, where a term is dropped if the package is missing from that list. The top 10 are shown. Fusing by rank means a cosine and a TF-IDF value never have to be compared. *Finds: what both engines like, ahead of what only one loves.*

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

Eight queries were run through EDI's search API and through each engine here on the same day, over the same 10,639 packages. Each number is the rank of the intended dataset; "–" means it was not in the top 100. Raw results are in `data/edi_vs_ours.json`.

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

On the 459 Harvard Forest packages, the engines give the same ranks on the EDI harvest as on the original archive files. Recall@5 on 10 natural and 7 paraphrased queries:

| Engine | Natural | Paraphrased |
|---|---|---|
| lexical | 0.90 | 0.00 |
| semantic | 0.90 | 0.43 |
| hybrid | 1.00 | 0.29 |
| bm25 (added as the baseline) | 1.00 | 0.00 |

Details are in [reproduction.md](reproduction.md).

### Scale hurts, and hurts the semantic engine most

| recall@5, the 10 natural queries | lexical | bm25 | semantic | hybrid | hybrid-bm25 |
|---|---|---|---|---|---|
| against 459 Harvard Forest packages | 0.90 | 1.00 | 0.90 | 1.00 | 1.00 |
| against all 10,639 EDI packages | 0.60 | 0.80 | 0.30 | 0.60 | 0.70 |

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

The three usable sentences were scored against all 10,639 packages. No engine puts the cited dataset in the top 5; ranks run from 6 to 93. Fewer than 30 such queries supports no claim about which engine is better, so none is made. The full table is in [evaluation.md](evaluation.md).

## 6. Limits

- **Not indexed:** methods, people and place names, which both incumbents index.
- **Filters:** scope (site) is the only one.
- **Long-running studies:** each package of a study published as many packages shows up as its own result.
- **Place:** the meaning engine is weak at telling sites apart, so queries that do not name a site suffer most at full scale.
- **Evaluation size:** the citation test is at n = 3, which is a demonstration and not a measurement.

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
