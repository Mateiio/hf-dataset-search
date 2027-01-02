# The citation set: questions from papers that cite EDI datasets, and how it is analysed

This file is committed before any link is downloaded for this set, any sentence is judged or any sentence is searched. After that its rules change only by a dated amendment made before any sentence of the test part is searched.

## Why this set

Every paraphrased question of the other sets was written by a language model. Here a question is a sentence a researcher wrote in a paper that cites an EDI dataset, and the cited dataset is its known target. The sentences are not filtered by a person's verdict: every sentence is kept and measured, and search success is reported as a function of how closely, and why, the sentence refers to its dataset.

## Step 1. The pool of citation links (code)

1. Links: every (dataset DOI, citing DOI) pair that DataCite's event data records for EDI's DOIs (prefix 10.6073), in both directions, downloaded once (`python -m edisearch.evalset.draw_citations`). The download date and the number of links are recorded; the links file is kept locally and its checksum is logged.
2. Only datasets in the data baseline 2026-12-27 (the snapshot the engines search) are kept, identified by their series.
3. Excluded: the 10 (dataset, paper) pairs judged by a person in September 2026 (3 of their sentences are in the curated set), and every pair whose dataset series is a target of the curated held-out set (its file is read for package ids only).
4. Order: the links, sorted by (dataset DOI, citing DOI), are shuffled with seed `CITATIONS_SEED`, and taken in that order, skipping a pair once its dataset series has `CITATIONS_PER_SERIES` (5) pairs, so that a few much-cited datasets do not dominate.
5. The first `CITATIONS_DEV` (100) pairs taken are the development part, used only to develop the extraction, the masking and the judges' prompts. The pairs after them are the test part, taken in blocks of `CITATIONS_BLOCK` (100) in the same order (Step 2, item 2). No sentence of the test part is searched before the test run (Step 7).

## Step 2. The sentence of each pair (code)

1. The citing paper's full text is read by a script where it can be (Europe PMC, open PDFs found through OpenAlex and derived publisher URLs). Every other paper is listed for the user, who saves it from a browser (`data/evalset/manual/<doi-slug>.pdf`, not in git); a paper the user cannot obtain either is marked unavailable. The route by which a paper was read is not part of the analysis.
2. A block of 100 pairs joins the set only when every paper in it has been read or marked unavailable, so which papers are read does not depend on where they are published. The test part is the blocks completed when the user stops; it is fixed before any sentence of it is judged. Items that are not papers (theses without a DOI, data downloads) are counted and left out. So are links whose citing DOI does not resolve at doi.org (added on 2 January 2027, after a truncated DOI in DataCite's link data, before any sentence was judged or searched), since no paper can be tied to them.
3. The sentence is the one `edisearch.evalset.extract.best_query` marks: a body sentence naming the dataset by DOI, package id, title or author and year, or the body sentence carrying the in-text marker of a reference-list entry for the dataset. One sentence per pair. If the paper has no such body sentence, the sentence of its data-availability statement that names the dataset is used, unless it is a bare citation entry (added on 2 January 2027 from the development part, before any sentence was judged or searched; judge A classifies such sentences).
3a. Choosing among a paper's candidate sentences (added on 2 January 2027, after the first development results showed 12 of 46 sentences judged not to refer to their dataset, before any sentence of the test part was judged or searched). Every candidate sentence is masked (item 4) and ranked by how it points to the dataset: first a body sentence naming it by DOI, package id or title, or carrying a resolved reference marker; then a body sentence matching the dataset's creator and year that shares at least `CITATIONS_MIN_SHARED` (2) content words with the dataset's title, abstract and keywords; then a sentence of the data-availability statement; last any other creator-and-year match. Within a rank, the earlier sentence comes first. Two selections are made and kept apart, each with its own sentences, judgments, searches and results:
   - R (ranking): the first candidate of the ranking.
   - J (ranking and judge B): judge B (Step 4, the same prompt) answers for the first `CITATIONS_JUDGE_CANDIDATES` (5) candidates of the ranking; the selection is the first of them it answers "yes" for, else the first it answers "partly" for, else the first candidate.
   Which of the two defines the primary sentences of the test part is decided on the development part, and recorded here, before any sentence of the test part is judged.
3b. Reading the paper's text (added on 2 January 2027, from the 19 papers of the development part that gave no candidate sentence, before any sentence of the test part was judged or searched). A text whose lines end in a running line number (at least 30% of its lines and 30 lines, 80% of the numbers increasing) has those numbers replaced by spaces, and in such a text a data-availability section also ends at the next heading-like line. A reference entry may begin with a tag such as "[dataset]". In a paper with no bracketed numeric marker in its body, a reference number of 4 or more is also found as a superscript glued to the word before it ("ice duration26;"). The other papers without a candidate were left as they are: the dataset is named only in the reference list, a table or a supplementary list (9 papers), or only in a data-availability statement that says nothing about the data once its identifiers are masked ("Data are available from the Environmental Data Initiative").
4. Masking: before anything else is done with the sentence, the dataset's identifiers are removed from it, because a search would otherwise match them directly: DOIs and URLs, EDI package ids, the dataset's title where it appears (case ignored), and citation markers (numbered, such as [49] or (12-15), superscript numbers glued to a word, such as duration26 (item 3b), and author-year, such as (Smith et al., 2019)); an EDI DOI whose checksum a line break split with spaces is removed whole. Whitespace and punctuation left behind are tidied. The masked sentence is what is judged, measured and searched.
5. A masked sentence with fewer than 4 content words (`CITATIONS_MIN_WORDS`; content words as in `testset --check`) is counted and left out, because nothing is left to search.

## Step 3. The measures of each sentence

None of these measures is the score of an engine being compared, and none is used to drop a sentence: each one groups sentences for the analysis.

1. Word overlap: the share of the masked sentence's content words found in the dataset's title, abstract and keywords, as in `testset --check`.
2. Citation reason (judge A, below): why the sentence refers to the dataset, judged from the masked sentence alone.
3. Attribution (judge B, below): whether the sentence refers to this dataset, judged from the masked sentence and the dataset's description.
4. Section: where the sentence sits in the paper (a data-availability or acknowledgments section, methods, results or discussion, or other), from the section headings the extraction reads.
5. Twins: whether the dataset has a near-twin in the snapshot (another series with the same title apart from years or numbers). A search that returns a twin first counts as a miss, as in the other sets; sentences whose dataset has twins are also reported separately.

Not used, because it would be circular: the similarity of a sentence to its dataset by the embedding model the semantic engine uses (bge-m3), or by any engine's score.

## Step 4. The judges (language model)

Both judges are the same model, called with the exact prompts below and nothing else. They see no search results, no engine names and no other sentence, and neither prompt mentions search.

1. Model: Claude Opus 5.5 (`claude-opus-5-5` in the Anthropic API), without extended thinking, at most 512 output tokens. The model name the API returns is recorded with every reply.
2. Every request and reply is saved: the pair, the prompt's checksum, the model name returned, the date, the tokens and the reply. The replies are committed (`data/citations/judgments.jsonl`), like the saved rewrites, so every number in the analysis can be recomputed from them without calling a model. The candidate sentences of each part are committed as well (`data/citations/sentences-<part>.jsonl`; added on 2 January 2027), since the papers they come from are not in git, so the selections, searches and results can be rebuilt without the papers.
3. A reply must be one JSON object with the fields below and their allowed values; any other reply is retried once and then recorded as unanswered.
4. Reproducibility is measured, not assumed: the judges are run a second time on a seeded sample of 100 pairs of the test part, and on the same 100 with a second model (Claude Sonnet 5.5, `claude-sonnet-5-5`); agreement (Cohen's kappa) with the first run and between the models is reported. The user judges a seeded sample of 50 pairs with the same two questions, without seeing the judges' answers, and that agreement is reported too.
5. The cost of the judges is reported before the test part is judged, from the development part.

Judge A, citation reason, from the sentence alone. The prompt, word for word:

> Below is a sentence from a scientific paper. The paper cites a dataset, and this sentence is where it does so; the dataset's name, identifier and citation marker may have been removed from it. Answer from the sentence alone.
>
> 1. reason: why the sentence refers to the dataset. One of:
>    - describes: it says what the data are (what was measured, or where, when or on which organisms)
>    - used: it says that the data were used, or what the paper did with them, without saying what they are
>    - availability: it is a data-availability statement or an acknowledgment
>    - other: anything else, such as a comparison or a reference for a method
> 2. details: what the sentence says about the data, as a list of short phrases (measured variables, places, time periods, organisms); an empty list if it says nothing about them.
>
> Answer with one JSON object with the keys "reason" and "details", and nothing else.
>
> Sentence: {sentence}

Judge B, attribution, with the dataset's description. The prompt, word for word:

> Below is a sentence from a scientific paper, and the description of a dataset the paper cites. The dataset's name, identifier and citation marker may have been removed from the sentence.
>
> match: does the sentence refer to this dataset? One of:
> - yes: it is about this dataset or data from it
> - partly: it refers to several datasets or sources, this one among them
> - no: it is about something else, such as another reference or the paper's own data
> - unclear: it does not say enough to tell
>
> Answer with one JSON object with the key "match", and nothing else.
>
> Sentence: {sentence}
>
> Dataset title: {title}
> Keywords: {keywords}
> Abstract (start): {abstract}

The dataset's description is the `--show` text of the other sets (title, the first 15 keywords, the first `TESTSET_ABSTRACT_CHARS` characters of the abstract).

## Step 5. What is searched, and how success is counted

1. The masked sentence is searched as it is, once, by every engine and by EDI's search, in the test run of the frozen system (Step 7).
2. EDI's search is queried with `PORTAL_PARAMS`; results whose series is not in the snapshot are removed before ranks are read, as in the test set.
3. Success is counted on the dataset series: a sentence's target is found if its series is in a search's top 5 (`FOUND_TOP`); ranks are read to depth 100 (`DEPTH`).

## Step 6. Primary tests

The primary sentences are those of the test part that judge A marks "describes" and judge B marks "yes". On them, each engine's rank of the target is compared with the rank given by EDI's search; a sentence counts as higher if the engine ranks the target above EDI's search, lower if below; ties, including a target missing from both lists, are dropped. Each test is a two-sided exact sign test of higher against lower.

1. C1: the semantic engine against EDI's search.
2. C2: the frozen system (the one named for P2 in `testset_expansion.md`) against EDI's search.

With the Holm correction at 0.05 (`SIGNIFICANCE`), the smaller p value must be below 0.025, and then the other below 0.05. Because a dataset can be cited by up to 5 papers, a 95% interval of (higher − lower) is also computed with a bootstrap that resamples whole dataset series (`BOOTSTRAP_RESAMPLES`, `BOOTSTRAP_SEED`), and the report states whether it excludes zero. If fewer than 100 primary sentences remain, the tests are still run and reported, with that count stated first.

## Step 7. When

The citation set is searched once, in the same test run as the test set of `testset_expansion.md`, with the same frozen system. Nothing about the engines changes after either result is seen.

## Exploratory analysis

All on the test part, reported with counts and bootstrap intervals, none of it tested for significance:

1. Found in the top 5, for every engine and for EDI's search, by word-overlap group (at most 0.20, above 0.20 to 0.40, above 0.40 to 0.60, above 0.60), by citation reason, by attribution and by section.
2. One model of success: found (yes or no) against engine × word-overlap group + citation reason, with standard errors clustered by dataset series.
3. Sentences marked "used", "availability" or "other" are reported as their own group, as the case in which no search should be expected to find the dataset.
4. The counts from links to primary sentences (pairs taken, papers read, datasets named, sentences kept after masking, primary sentences), and the agreement of the judges (Step 4, item 4).

## Settings

`CITATIONS_SEED`, `CITATIONS_PER_SERIES` (5), `CITATIONS_DEV` (100), `CITATIONS_BLOCK` (100) and `CITATIONS_MIN_WORDS` (4) are in `hf_search/settings.toml`; the others named here were already there. The judges' models are named in Step 4; their entries join the settings' models section with the analysis agent's models.
