# Step 2 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np

# Read the daily table
path = DATA / 'hf001' / 'hf001-06-daily-m.csv'
print('Reading file:', path)

try:
    df = pd.read_csv(path)
    print('Columns count:', len(df.columns))
    print('Columns sample:', df.columns.tolist()[:10])
    print('First 5 rows:')
    print(df.head())
except Exception as e:
    print('Error reading:', e)
