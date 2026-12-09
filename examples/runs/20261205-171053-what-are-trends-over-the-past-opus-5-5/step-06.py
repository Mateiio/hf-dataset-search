# Step 6 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-06.py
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
cc=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
d['ctl']=d[cc].mean(axis=1); d['ym']=d.dt.dt.to_period('M')
m=d.groupby('ym')['ctl'].agg(['mean','count']); m=m[m['count']>=20]
m['mon']=m.index.month; m['yr']=m.index.year
m['anom']=m['mean']-m.mon.map(m.groupby('mon')['mean'].mean())
a=m.groupby('yr')['anom'].agg(['mean','count']); a=a[a['count']>=10]
b=a.drop([y for y in range(2011,2017) if y in a.index])
r=stats.linregress(b.index,b['mean']); print(f"hf005 excl 2011-2016: {r.slope*10:.2f} +/- {r.stderr*10:.2f} C/dec p={r.pvalue:.2g} n={len(b)}")
# excluding plot18c too
d['ctl5']=d[cc[:-1]].mean(axis=1)
s=d.groupby(d.dt.dt.year)['ctl5'].agg(['mean','count']); s=s[(s['count']>=330)]; s2=s.drop([y for y in range(2011,2017) if y in s.index])
r=stats.linregress(s2.index,s2['mean']); print(f"hf005 5 controls (no plot18c), complete yrs excl 2011-2016: {r.slope*10:.2f} +/- {r.stderr*10:.2f} C/dec p={r.pvalue:.2g} n={len(s2)}")
print('5-ctl mean 1992-2001',round(s.loc[1992:2001,'mean'].mean(),2),'2017-2023',round(s.loc[2017:2023,'mean'].mean(),2))
