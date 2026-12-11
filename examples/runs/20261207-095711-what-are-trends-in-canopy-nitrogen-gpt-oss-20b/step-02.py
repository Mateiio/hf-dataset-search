# Step 2 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
# read table
path = DATA / "hf297" / "hf297-01-pine-site-data.csv"
df = pd.read_csv(path)
print('Columns:', list(df.columns))
# find columns with nitrogen
print('N columns', [c for c in df.columns if 'nitrogen' in c.lower() or 'n' in c.lower()])
print(df.head())
