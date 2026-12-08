# Step 11 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-11.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
path = DATA / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
sub = df[df['Year'] == 2012]
print('Number of rows for 2012:', len(sub))
print('Number of non-NaN avg.cont:', sub['avg.cont'].count())
print('Min, max avg.cont:', sub['avg.cont'].min(), sub['avg.cont'].max())
print('Mean:', sub['avg.cont'].mean())
# Show a few values around 2012-01-01 to 2012-01-31
print(sub[(sub['Date'] >= '2012-01-01') & (sub['Date'] <= '2012-01-31')][['Date', 'avg.cont']].head(10))
print(sub[(sub['Date'] >= '2012-06-01') & (sub['Date'] <= '2012-06-30')][['Date', 'avg.cont']].head(10))
print(sub[(sub['Date'] >= '2012-12-01') & (sub['Date'] <= '2012-12-31')][['Date', 'avg.cont']].head(10))
