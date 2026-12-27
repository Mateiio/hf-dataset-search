# Step 4 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import pathlib

file = pathlib.Path(DATA) / 'hf005' / 'hf005-04-soil-temp.csv'
df = pd.read_csv(file)
annual = df.groupby('Year')['avg.cont'].mean().reset_index()
annual = annual[(annual['Year'] >= 1996) & (annual['Year'] <= 2023)]
print(annual)
