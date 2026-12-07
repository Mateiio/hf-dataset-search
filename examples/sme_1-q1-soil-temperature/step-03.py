# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----

import pandas as pd, numpy as np
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv"); d['Date']=pd.to_datetime(d['Date']); d=d.dropna(subset=['Date'])
d['Y']=d.Date.dt.year;d['M']=d.Date.dt.month
g=d.groupby('Y')[['avg.cont','avg.dcon','avg.heat']].mean()
g['heat-cont']=g['avg.heat']-g['avg.cont']
print(g.round(2).to_string())
# summer (Jul) and winter (Jan) control means by year
print(d.pivot_table(index='Y',columns='M',values='avg.cont',aggfunc='mean').round(1).to_string())
