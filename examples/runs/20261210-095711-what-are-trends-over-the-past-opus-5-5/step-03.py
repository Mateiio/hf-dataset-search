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
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
# monthly mean of each control plot, then annual
mon=d.groupby(['Year','Month']).agg(cont=('avg.cont','mean'),n=('avg.cont','count'),dcon=('avg.dcon','mean'))
mon_ok=mon[mon.n>=20]
ann=mon_ok.groupby('Year').agg(cont=('cont','mean'),dcon=('dcon','mean'),nm=('cont','count'))
ann5=ann[ann.nm==12]
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv")
f['date']=pd.to_datetime(f['date']);f['Year']=f.date.dt.year;f['Month']=f.date.dt.month
fm=f.groupby(['Year','Month']).agg(s10=('s10t','mean'),n=('s10t','count'))
fa=fm[fm.n>=20].groupby('Year').agg(s10=('s10','mean'),nm=('s10','count'))
fa=fa[fa.nm==12]
j=ann5.join(fa,how='outer',rsuffix='_f')
j['diff']=j.cont-j.s10
print(j.round(2).to_string())
# monthly differences control vs fisher over time
mj=mon_ok.join(fm[fm.n>=20],how='inner',rsuffix='_f')
mj['diff']=mj.cont-mj.s10
print(mj['diff'].groupby(level=0).mean().round(2).to_string())
# per-plot annual means to check if step is in all plots
pp=d.groupby('Year')[ctrl].mean().round(2)
print(pp.to_string())
