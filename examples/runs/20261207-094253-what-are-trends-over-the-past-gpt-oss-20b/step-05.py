# Step 5 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
path = DATA / 'hf001' / 'hf001-06-daily-m.csv'
df = pd.read_csv(path, parse_dates=['date'])
print('min date', df['date'].min(), 'max date', df['date'].max())
print('last 5 rows date', df['date'].tail())
