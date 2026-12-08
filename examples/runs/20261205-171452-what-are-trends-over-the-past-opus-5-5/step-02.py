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
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"]).dropna(subset=["Date"])
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
d['ctrl']=d[ctrl].mean(axis=1); d.loc[d[ctrl].notna().sum(axis=1)<3,'ctrl']=np.nan
d['ym']=d.Date.dt.to_period('M')
m=d.groupby('ym').ctrl.agg(['mean','count']); m=m[m['count']>=20]['mean']
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=["date"])
f.loc[f['f.s10t']=='M','s10t']=np.nan
f['ym']=f.date.dt.to_period('M')
fm=f.groupby('ym').s10t.agg(['mean','count']); fm=fm[fm['count']>=20]['mean']
a=pd.read_csv(DATA/"hf300"/"hf300-03-monthly-m.csv") if (DATA/"hf300"/"hf300-03-monthly-m.csv").exists() else None
print("hf300 present", a is not None)
both=pd.concat({'ctrl':m,'fisher':fm},axis=1).dropna()
both['diff']=both.ctrl-both.fisher
both['yr']=both.index.year
print(both.groupby('yr')['diff'].agg(['mean','count']).round(2).to_string())
# by month to see seasonal pattern
both['mo']=both.index.month
print(both.pivot_table(index='yr',columns='mo',values='diff').round(1).to_string())
