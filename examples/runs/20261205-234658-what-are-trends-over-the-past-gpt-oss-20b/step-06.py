# Step 6 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-06.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, os
path = os.path.join(DATA, 'hf004', 'hf004-01-final.csv')
cols = ['year', 'ts.srfm']
df = pd.read_csv(path, usecols=cols)
# compute counts per year
counts = df.groupby('year')['ts.srfm'].count()
print('Year counts for ts.srfm:')
print(counts.head(10))
print(counts.tail(10))
print('Missing years:', counts[counts==0].index.tolist())
