# Saved question rewrites

Each file holds, for one set of questions, every question rewritten by each model of `edisearch.measure.rewrite.MODELS`. One JSON object per line.

| # | File | Questions | Made |
|---|---|---|---|
| 1 | `first.jsonl` | the 80 questions of `data/testset_ai.jsonl` (own words and different words) | 2026-12-10 |
| 2 | `heldout.jsonl` | the 80 questions of `data/testset_heldout.jsonl` | 2026-12-10 |
| 3 | `people.jsonl` | the 26 questions written by people (`edisearch.measure.portal.queries()`) | 2026-12-10 |

**Fields:**

| # | Field | Meaning |
|---|---|---|
| 1 | `prompt` | version of the instruction (`rewrite.PROMPT_VERSION`; the text is `rewrite.SYSTEM`) |
| 2 | `model` | `claude-haiku-5-5` or `claude-sonnet-5-5` through the Claude API, or `none`, which keeps the question as it is |
| 3 | `question` | the question as written |
| 4 | `text` | the rewrite |
| 5 | `seconds`, `input_tokens`, `output_tokens` | what the request took |

**Why they are committed.** A model does not give the same rewrite twice, so these rewrites are inputs to the measurements, like the AI-written test questions. Every number about rewriting is computed from them: `python -m edisearch.measure.rewrite --set <first|heldout|people>`, or section 8 of `notebooks/06-hf-search-e2e.ipynb`. Neither calls a model while these files cover every question. Making new rewrites (`--call-models`, which needs `ANTHROPIC_API_KEY`) appends to these files.
