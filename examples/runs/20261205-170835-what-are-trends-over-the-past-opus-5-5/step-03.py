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
print("missing doy rows:",d[d.doy.isna()][['Date','Year','Month']])
d=d.dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str)+'-01-01')+pd.to_timedelta(d.doy-1,unit='D')
print("dup (Year,doy):",d.duplicated(['Year','doy']).sum())
print("Month mismatch:",(d.dt.dt.month!=d.Month).sum())
print(d[d.dt.dt.month!=d.Month][['Date','Year','doy','Month','dt']].head(10))
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
d['ctrl']=d[ctrl].mean(axis=1)
tab=d.dropna(subset=['ctrl']).groupby([d.dt.dt.year,d.dt.dt.month])['ctrl'].count().unstack()
print(tab.fillna(0).astype(int))
print(d.groupby(d.dt.dt.year)['ctrl'].mean().round(2).to_dict())
