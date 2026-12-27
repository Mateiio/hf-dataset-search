# Step 3 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np

path = DATA / 'hf001' / 'hf001-06-daily-m.csv'
df = pd.read_csv(path)
print('Number of rows:', len(df))

print('Rows with s10t not null:', df[df['s10t'].notna()].shape[0])
print('Example row:')
print(df[df['s10t'].notna()].iloc[0])
