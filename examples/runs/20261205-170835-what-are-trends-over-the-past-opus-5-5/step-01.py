# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"])
d=d.dropna(subset=["Date"])
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
dc=[c for c in d.columns if c.endswith('d') and c.startswith('plot')]
d['ctrl']=d[ctrl].mean(axis=1)  # mean of available control plots
d['ym']=d.Date.dt.to_period('M')
print("days per year with ctrl:",d.groupby(d.Date.dt.year)['ctrl'].count().to_dict())
print("check dup dates:",d.Date.duplicated().sum())
# compare avg.cont vs our ctrl
print("avg.cont - ctrl mean diff",(d['avg.cont']-d['ctrl']).abs().mean())
# n plots per day over time
d['nctrl']=d[ctrl].notna().sum(axis=1)
print(d.groupby(d.Date.dt.year)['nctrl'].mean().round(1).to_dict())
# per-year mean by plot
print(d.groupby(d.Date.dt.year)[ctrl+['ctrl']].mean().round(2))
f=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv")
print(f[['date','s10t','f.s10t']][f['f.s10t'].notna()])
