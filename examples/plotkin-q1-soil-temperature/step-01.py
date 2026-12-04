# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----

import pandas as pd, numpy as np
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d['Date']=pd.to_datetime(d['Date'])
d=d.dropna(subset=['Date'])
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
print(d[ctrl+['avg.cont']].describe().T[['count','min','max']])
d['n_ctrl']=d[ctrl].notna().sum(axis=1)
d['ym']=d.Date.dt.to_period('M')
cov=d.groupby('Year').agg(days=('Date','count'), ctrl_days=('avg.cont',lambda x: x.notna().sum()))
print(cov.T.to_string())
# missing value codes?
print((d[ctrl]<-50).sum().sum(), (d[ctrl]>40).sum().sum())
f=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv")
print(f[f['f.s10t'].notna()][['date','s10t','f.s10t']])
