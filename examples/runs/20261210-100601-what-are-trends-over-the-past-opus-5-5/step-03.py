# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d['dt']=pd.to_datetime(d['Date'],errors='coerce')
mis=d[d.dt.dt.year!=d.Year]
print("mismatch rows",len(mis)); print(mis[['Date','Year','doy','Month']].head(10)); print(mis.Year.value_counts().sort_index().head(40))
print(d.dt.dt.year.value_counts().sort_index())
