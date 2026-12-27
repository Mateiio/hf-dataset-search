# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d['D']=pd.to_datetime(d['Date'])
mm=d[d.D.dt.year!=d.Year]
print(mm.groupby('Year').size())
print(mm[['Date','Year','doy','Month']].head(10).to_string())
print(mm[['Date','Year','doy','Month']].sample(10,random_state=1).to_string())
# month mismatch
print("month mismatch:", (d.D.dt.month!=d.Month).sum())
print("doy mismatch:", (d.D.dt.dayofyear!=d.doy).sum())
print(d[d.D.isna()][['Date','Year','doy','Month']])
