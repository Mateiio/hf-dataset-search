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
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str),format='%Y')+pd.to_timedelta(d.doy-1,unit='D')
d=d.drop_duplicates('dt')
cc=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']; dc=['plot3d','plot5d','plot9d','plot10d','plot13d','plot17d']
ann=d.groupby(d.dt.dt.year)[cc+dc].mean().round(1)
print(ann.to_string())
# overlap comparison hf005 vs hf001 annual means
f=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv"); f['yr']=f.date.str[:4].astype(int)
g=f.groupby('yr')['s10t'].agg(['mean','count'])
print(g[g['count']==12]['mean'].round(2).to_dict())
# per-plot trends on annual anomalies (complete years)
cnt=d.groupby(d.dt.dt.year)[cc].count()
for c in cc+dc:
    s=d.groupby(d.dt.dt.year)[c].agg(['mean','count']); s=s[s['count']>=330]
    r=stats.linregress(s.index,s['mean']); print(f"{c}: {r.slope*10:.2f} C/dec p={r.pvalue:.2g} n={len(s)}")
air=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv")
for lo,hi in [(1992,2023),(2002,2025)]:
    s=air[(air.year>=lo)&(air.year<=hi)]; r=stats.linregress(s.year,s.airt)
    print(f"air temp hf300 {lo}-{hi}: {r.slope*10:.2f} +/- {r.stderr*10:.2f} C/dec p={r.pvalue:.2g} n={len(s)}")
