# Step 9 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-09.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np

path = DATA / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
annual = df.groupby('Year')['avg.cont'].mean().reset_index()
annual = annual.sort_values('Year')
print(annual.describe())
# Check the top and bottom 5 years
print('Top 5 years by mean:')
print(annual.sort_values('avg.cont', ascending=False).head(5))
print('Bottom 5 years by mean:')
print(annual.sort_values('avg.cont', ascending=True).head(5))
