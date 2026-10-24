# Ecological dataset search: EDI and Harvard Forest

This is a hybrid search engine over all 10,639 research data packages in the [Environmental Data Initiative](https://edirepository.org) (EDI). It matches both the words you type and their meaning, then merges the two rankings. EDI is the repository that Harvard Forest and 36 other long-term ecological research sites publish into.

- It runs on your own machine.
- It ships with the corpus and its vectors.
- It comes with a benchmark built from sentences in papers that cite the data.

![the EDI search bar: keyword vs meaning on one query, a scope filter, and the evaluation view](reports/edi-demo.gif)

The clip runs one paraphrase, *"how much sunlight reaches the forest floor"*, through two modes:

- plain keyword matching, which returns a salamander survey
- meaning matching, which returns light-environment datasets

It then shows a hybrid query, the same query filtered to one site, and the evaluation view.

## Quick start

Needs Python 3.10+ and [Ollama](https://ollama.com), which turns your query into a vector. Everything else is in the clone.

```bash
pip install -r requirements.txt
ollama pull bge-m3                     # 1.1 GB, one time

python -m edisearch.serve.server       # all of EDI     -> http://localhost:8001
python -m hf_search.server             # Harvard Forest -> http://localhost:8000
```

From the command line:

```bash
python -m edisearch.search "weekly temperature profiles in a lake"
python -m edisearch.search "coral photoquadrats" --method bm25 --scope knb-lter-mcr
python -m edisearch.search "understory light" --trace
```

The word-only modes (`lexical`, `bm25`) work offline. `semantic` and the hybrid modes need Ollama, but only to embed your query. Every search has its own shareable link: `?q=…&mode=…&scope=…`.

## Results at a glance

- **Against Harvard Forest's site search:** this engine ranks results, reads column names and definitions, handles spelling variants and matches meaning. The site search does none of these. ([findings §3](reports/findings.md#3-against-harvard-forests-site-search))
- **Against EDI's portal search:** no advantage shown yet. On eight test queries, the portal and the best engine here each put the target in the top 10 five times. ([findings §4](reports/findings.md#4-against-edis-portal-search))
- **Scale:** the 17 original queries reproduce exactly on the EDI copy of Harvard Forest. Across all 10,639 packages, recall@5 on the natural queries falls from 1.00 to 0.60 for hybrid, and from 0.90 to 0.30 for semantic. ([reproduction](reports/reproduction.md))
- **Citation test:** 6,871 paper-to-dataset links are available. So far 3 sentences have been judged and scored, which is a demonstration only. ([evaluation](reports/evaluation.md))

## Reports

| Report | What it covers |
|---|---|
| [findings.md](reports/findings.md) | The main report: what the EDI engine searches, how it compares with both existing searches, what has been measured, related work |
| [how-search-works.md](reports/how-search-works.md) | The fields in a dataset description, which ones each search reads, and how rank fusion merges two result lists |
| [reproduction.md](reports/reproduction.md) | The 17 original queries over the archive corpus, the EDI copy of it, and the full EDI corpus |
| [evaluation.md](reports/evaluation.md) | Citation-based queries scored by every engine, reported only as far as the current n allows |

`reproduction.md` and `evaluation.md` are written by the code. Rerun the commands under [Rebuilding the data](#rebuilding-the-data) to refresh them.

## Code layout

```
hf_search/          the Harvard Forest engine; edisearch imports it
  eml.py            EML 2.x -> records
  corpus.py         records -> the text each engine indexes
  lexical.py        field-weighted TF-IDF, plus a column-definition index
  semantic.py       bge-m3 vectors through Ollama
  hybrid.py         reciprocal rank fusion
  trace.py          a per-stage trace of each search
  server.py         stdlib web server for web/index.html
  harvest.py, benchmark.py, ollama.py, paths.py
edisearch/          the EDI engine
  acquire/          pasta.py (PASTA+ client, read only), harvest.py (one scope), harvest_all.py
  index/            store.py (corpus and packed vectors), lexical.py (BM25), semantic.py
  evalset/          citations.py, fulltext.py, extract.py, candidates.py, build.py
  measure/          overlap.py, metrics.py, run.py, report.py, reproduce.py
  serve/            server.py: five engines, trace, scope filter, evaluation view
  search.py         command-line search
web/                index.html (Harvard Forest), edi.html (EDI)
data/               shipped corpus, vectors and evaluation files
reports/            findings and generated reports
```

## Rebuilding the data

The shipped `data/` is enough to search. To rebuild it you need:

- a free EDI profile: sign in at the [EDI portal](https://portal.edirepository.org) with ORCID or Google
- that profile's access key, saved in a file outside the repo and named by `EDI_ACCESS_KEY_FILE`

Harvesting makes two requests per second and only reads.

```bash
python -m edisearch.acquire.harvest knb-lter-hfr      # one scope, ~6 min
python -m edisearch.acquire.harvest_all               # every research scope, ~2.5 h
python -m edisearch.index.semantic --build            # embed what is new, ~6 min for all
python -m edisearch.index.store --pack                # regenerate the shipped .gz / .f16
python -m edisearch.measure.reproduce                 # -> reports/reproduction.md
python -m edisearch.measure.run && python -m edisearch.measure.report   # -> reports/evaluation.md
```

The citation test set is built in three steps:

1. `python -m edisearch.evalset.candidates` finds candidate sentences and writes a worksheet to `data/evalset/`.
2. A person marks each candidate. The marks are kept in `data/evalset/verdicts.json`.
3. `python -m edisearch.evalset.build` turns the usable ones into `data/queries.jsonl` and `data/qrels.jsonl`.

## The Harvard Forest engine

The same three engines run over the 458 datasets in the [Harvard Forest data archive](https://harvardforest.fas.harvard.edu/harvard-forest-data-archive), read from the archive's own EML files. The vectors ship prebuilt in `data/embeddings.npy`.

![the search bar, switching from semantic to keyword matching on the same query](reports/demo.gif)

Take one query, *"how much leaf material falls each autumn"*. Nobody in the archive writes it that way; they write *litterfall*:

```
hybrid   ->  hf151  Litterfall at Harvard Forest HEM and LPH Towers
lexical  ->  hf342  Gene Expression and Tree Growth
             hf178  Stream Suspended Sediment and Particulate Organic Matter
```

```bash
python -m hf_search.hybrid "understory light sensors"
python -m hf_search.hybrid --mode semantic "sunlight under the trees"
python -m hf_search.hybrid --trace "walk-up tower understory PAR sensors"
python -m hf_search.benchmark            # the 17-query recall table
python -m hf_search.harvest              # refetch the 458 EML files
python -m hf_search.semantic --build     # re-embed, ~40 s
```

## Data and licence

**Harvard Forest metadata** is CC0. `data/records.json` is the parsed EML, and `data/embeddings.npy` is derived from it.

**EDI metadata** is public under each package's own licence, almost all CC0 or CC-BY. `data/records.jsonl.gz` is the parsed EML for 10,639 packages, and `data/edi_embeddings.f16.npy` is derived from it.

Raw XML is not committed.

The evaluation set (`data/queries.jsonl`) quotes short sentences from published papers under fair use. Each carries its DOI and character offsets, so it can be reconstructed rather than redistributed.

The code is MIT licensed; see [LICENSE](LICENSE). If you use the underlying data, cite the individual datasets, not this tool.
