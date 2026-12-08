# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
h=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv")
for y0,y1 in [(1992,2023),(1996,2025),(2002,2025),(2002,2023)]:
    s=h[(h.year>=y0)&(h.year<=y1)].dropna(subset=['airt'])
    r=sm.OLS(s.airt.values,sm.add_constant(s.year.values.astype(float))).fit()
    print(f"hf300 air temp {y0}-{y1}: n={len(s)} slope={r.params[1]*10:.3f} C/decade (SE {r.bse[1]*10:.3f}, p={r.pvalues[1]:.4f})")
# hf005 control trend restricted to 2002-2023 for overlap comparison
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str)+'-01-01')+pd.to_timedelta(d.doy-1,unit='D')
d=d.drop_duplicates(['Year','doy'])
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
d['ctrl']=d[ctrl].mean(axis=1); d['y']=d.dt.dt.year; d['m']=d.dt.dt.month
g=d.groupby(['y','m']).ctrl.agg(['mean','count']).reset_index(); g=g[g['count']>=20]
g['anom']=g['mean']-g.m.map(g.groupby('m')['mean'].mean())
a=g.groupby('y').anom.agg(['mean','count']); a=a[a['count']>=10]
for y0,y1 in [(2002,2023),(1992,2005),(2006,2023)]:
    s=a.loc[y0:y1]; r=sm.OLS(s['mean'].values,sm.add_constant(s.index.values.astype(float))).fit()
    print(f"hf005 control {y0}-{y1}: n={len(s)} slope={r.params[1]*10:.3f} C/decade (SE {r.bse[1]*10:.3f}, p={r.pvalues[1]:.4f})")
print("mean anomaly 1992-2003:",round(a.loc[1992:2003,'mean'].mean(),2)," 2006-2023:",round(a.loc[2006:2023,'mean'].mean(),2))
# spread among control plots by year (sd of annual plot means), as sensor-consistency check
pm=d.groupby('y')[ctrl].mean(); print("SD among control plots per year:",pm.std(axis=1).round(2).loc[[1995,2000,2005,2010,2015,2020,2023]].to_dict())
