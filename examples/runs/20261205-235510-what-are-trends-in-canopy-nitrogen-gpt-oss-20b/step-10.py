# Step 10 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-10.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import os, pathlib
path = pathlib.Path('DATA')
print('exists before:', path.exists())
try:
    path.mkdir(parents=True, exist_ok=True)
    print('created')
except Exception as e:
    print('error:', e)
print('exists after:', path.exists())
