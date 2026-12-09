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
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"]).dropna(subset=["Date"])
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=["date"])
print(f[['date','s10t','f.s10t','airt']].iloc[::400].to_string())
print(f.groupby(f.date.dt.year).s10t.agg(['count','mean','min','max']).round(1))
fig,ax=plt.subplots(2,1,figsize=(14,7))
ax[0].plot(d.Date,d['avg.cont'],lw=.5,label='hf005 control mean');ax[0].plot(f.date,f.s10t,lw=.5,label='hf001 s10t');ax[0].legend()
for c in [c for c in d.columns if c.endswith('c') and c.startswith('plot')]:
    ax[1].plot(d.Date,d[c].rolling(365,min_periods=200).mean(),lw=.8,label=c)
ax[1].legend()
plt.savefig(OUT/"check.png")
