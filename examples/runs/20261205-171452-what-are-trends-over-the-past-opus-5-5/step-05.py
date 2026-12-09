# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
print("doy NA:",d.doy.isna().sum())
d2=d.dropna(subset=['doy']).copy()
d2['dt']=pd.to_datetime(d2.Year.astype(int).astype(str),format='%Y')+pd.to_timedelta(d2.doy-1,unit='D')
print("monotonic:",d2.dt.is_monotonic_increasing,"dups:",d2.dt.duplicated().sum())
print("month mismatch:",(d2.dt.dt.month!=d2.Month).sum())
print(d2.loc[d2.dt.dt.month!=d2.Month,['Date','Year','doy','Month','dt']].head(10))
print(d[d.doy.isna()][['Date','Year','Month']])
# counts per year
print(d2.groupby('Year').size().to_string())
