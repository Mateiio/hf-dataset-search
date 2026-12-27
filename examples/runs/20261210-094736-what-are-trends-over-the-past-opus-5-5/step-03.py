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
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d['Date']=pd.to_datetime(d['Date'])
mm=d[d.Date.dt.year!=d.Year]
print("mismatch rows",len(mm))
print(mm[['Date','Year','doy','Month']].drop_duplicates('Year').head(20))
print(pd.crosstab(mm.Year, mm.Date.dt.year).iloc[:40])
print("duplicate dates:", d.Date.duplicated().sum())
