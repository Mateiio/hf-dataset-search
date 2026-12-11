# Step 10 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-10.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
from pathlib import Path
file = DATA / 'hf018' / 'hf018-03-soil-temp.csv'
df = pd.read_csv(file, parse_dates=['datetime'])
annual = df.groupby('year')['ctrl.av'].agg(['mean','count']).reset_index()
annual = annual[annual['count']>0]
print(annual.head())
print(annual.tail())
