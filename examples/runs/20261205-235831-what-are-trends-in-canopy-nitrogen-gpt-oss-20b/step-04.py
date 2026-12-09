# Step 4 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
path = DATA / 'hf008' / 'hf008-01-foliage.csv'

df = pd.read_csv(path)
print(df['n'].describe())
# Show total_n per year
wmean = df.groupby('year').apply(lambda g: np.average(g['av_n'], weights=g['n'])).reset_index(name='wav_n')
wmean['total_n'] = df.groupby('year')['n'].sum().values
print(wmean[['year','total_n']])
