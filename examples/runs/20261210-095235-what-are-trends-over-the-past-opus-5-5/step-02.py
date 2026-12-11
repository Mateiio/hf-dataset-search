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
d['Date']=pd.to_datetime(d['Date'])
m=d['Date'].dt.year!=d['Year']
print(d.loc[m,['Date','Year','doy','Month']].head(10)); print(d.loc[m,'Year'].value_counts().sort_index())
print((d['Date'].dt.month!=d['Month']).sum(),'month mismatch')
print(d[d.Date.isna()])
print(d.Date.duplicated().sum(),'dup dates')
