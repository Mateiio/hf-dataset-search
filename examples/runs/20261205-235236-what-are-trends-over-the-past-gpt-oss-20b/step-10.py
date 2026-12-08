# Step 10 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-10.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd

path = DATA / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
# Filter year 2012
sub = df[df['Year'] == 2012]
print(sub[['Date', 'avg.cont']].head(10))
print(sub[['Date', 'avg.cont']].tail(10))
# Compute mean of avg.cont for 2012 to confirm
print('Mean avg.cont for 2012:', sub['avg.cont'].mean())
