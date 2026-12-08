# Step 1 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, os, json, numpy as np
from pathlib import Path
path = Path('DATA') / 'hf008' / 'hf008-01-foliage.csv'
print('loading file')
df = pd.read_csv(path)
print('unique years:', sorted(df['year'].unique()))
print('counts per year:')
print(df['year'].value_counts().sort_index())
