# Backlog

Open work, not yet scheduled. Most important first.

## Reproducibility

- **`--rerun` writes into `examples/`.** Scripts run with the run folder as their working and output folder, so a rerun overwrites the saved figures and leaves scratch files and an empty `DATA` folder. Fix: run each script in a temporary copy of the run folder and compare outputs there.
- **EDI rankings move by one place.** EDI vectors load from the float16 file `data/edi_embeddings.f16.npy`, because the float32 file is not shipped. Near-tied documents can swap, so a few target ranks outside the top 10 differ by one from the saved results. Fix: make the scoring and the saved results use the same file (float16), or rebuild the float32 file reproducibly (re-embed 10,639 packages with the 4,096-token setting).
- **Two runs differ only in a full fresh-cache pass** (Claude runs 171257 and 171452). Rerunning them on their own gives identical output. Cause unknown.
- **Python 3.13.** The lock file was made with 3.13; on 3.12 a few gpt-oss scripts differ in about the 16th significant digit.

## Search

- **Evaluate embedding models not from BAAI** as extra engines, next to `bge-m3`. Licences checked:
  1. `granite-embedding:278m` (IBM, Apache 2.0, 0.56 GB, 768 dimensions, in Ollama).
  2. `nomic-embed-text` (Nomic AI, Apache 2.0, 0.27 GB, in Ollama).
  3. `Nemotron-3.5-Embed-1B` (NVIDIA, OpenMDW-1.1, about 3.1 GB, 2,048 dimensions, not in Ollama; would run in `.venv`).

  Not suitable: models derived from BAAI weights (`snowflake-arctic-embed2`), non-commercial or custom licences (NV-Embed, `llama-embed-nemotron-8b`, `embeddinggemma`). Each new model needs all 11,097 datasets re-embedded and per-model vector files and query prefixes.

## Answer agent

- **Measure analysis quality**, not only finishing and dataset choice: graded dataset recall and precision, datasets seen but not used, time coverage, spread of the headline result across repeats, data sanity checks (such as hf005's corrupt `Date` column), method checks on the scripts, caveat coverage.
- **Analysis patterns** (for example a trend-over-years tool with coverage rules and robust trend tests), after the quality measures exist, so the two approaches can be compared.
- **Model gateway gaps:** no automatic choice of route by question, the cascade only checks that an answer exists (not its quality), no command to list the models a route can reach, no Gemini.
- **Tiers 4 and 5 of REPRODUCE.md** need `ANTHROPIC_API_KEY` (about $2 for the judges, about $3.50 for new answers), or `gpt-oss:20b` in Ollama for the free route.
