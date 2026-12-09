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
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str),format='%Y')+pd.to_timedelta(d.doy-1,unit='D')
d=d.drop_duplicates('dt')
d['ym']=d.dt.dt.to_period('M')
def series(cols):
    g=d.groupby('ym')[cols]
    mm=g.mean().where(g.count()>=20)
    clim=mm.groupby(mm.index.month).transform('mean')
    an=(mm-clim)
    n=an.notna().sum(axis=1)
    out=an.mean(axis=1).where(n>=3)
    absm=mm.mean(axis=1).where(n>=3)
    return out,absm
ctrl=[c for c in d.columns if c.startswith('plot') and c.endswith('c')]
dist=[c for c in d.columns if c.startswith('plot') and c.endswith('d')]
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=["date"])
f.loc[f['f.s10t']=='M','s10t']=np.nan
f['ym']=f.date.dt.to_period('M')
g=f.groupby('ym').s10t; fm=g.mean().where(g.count()>=20)
fan=fm-fm.groupby(fm.index.month).transform('mean')
def annual(an,absm=None,minm=12):
    df=pd.DataFrame({'an':an}); df['yr']=df.index.year
    a=df.groupby('yr').an.agg(['mean','count']); a=a[a['count']>=minm]['mean']
    return a
def trend(a,label):
    x=a.index.values.astype(float); y=a.values
    r=stats.linregress(x,y); ts=stats.theilslopes(y,x); tau=stats.kendalltau(x,y)
    print(f"{label}: {int(x.min())}-{int(x.max())}, n={len(x)} yrs, OLS slope={r.slope*10:.3f} +/- {r.stderr*10:.3f} C/decade (SE), p={r.pvalue:.4f}; Sen={ts[0]*10:.3f} C/dec [{ts[2]*10:.3f},{ts[3]*10:.3f}]; MK tau={tau.correlation:.2f} p={tau.pvalue:.4f}")
    return r
ca,cabs=series(ctrl); da,_=series(dist)
A={}
A['ctrl']=annual(ca); A['dist']=annual(da); A['fisher']=annual(fan)
print("control years missing (<12 months):",sorted(set(range(1992,2024))-set(A['ctrl'].index)))
print("fisher years:",A['fisher'].index.min(),A['fisher'].index.max(),"missing:",sorted(set(range(2002,2026))-set(A['fisher'].index)))
r1=trend(A['ctrl'],"hf005 control plots 5cm")
trend(A['ctrl'].loc[1996:],"hf005 control 1996-2023")
trend(A['dist'],"hf005 disturbance-control 5cm")
trend(A['fisher'].loc[2002:2025],"hf001 Fisher 10cm")
trend(A['ctrl'].loc[2002:],"hf005 control 2002-2023")
trend(A['fisher'].loc[2002:2023],"hf001 Fisher 2002-2023")
# 10-month threshold sensitivity
trend(annual(ca,minm=10),"hf005 control (>=10 months)")
# correlation of annual anomalies in overlap
ov=pd.concat([A['ctrl'],A['fisher']],axis=1,keys=['c','f']).dropna()
print("overlap r=%.2f n=%d"%(ov.corr().iloc[0,1],len(ov)))
# climatological mean annual temp
print("control mean annual abs temp (complete yrs) per yr:")
ab=pd.DataFrame({'v':cabs}); ab['yr']=ab.index.year
aa=ab.groupby('yr').v.agg(['mean','count']); aa=aa[aa['count']==12]['mean']
print(aa.round(2).to_string())
print("first5 mean %.2f last5 mean %.2f"%(aa.iloc[:5].mean(),aa.iloc[-5:].mean()))
# seasonal trends control
df=pd.DataFrame({'an':ca}); df['m']=df.index.month; df['yr']=df.index.year
df['syr']=np.where(df.m==12,df.yr+1,df.yr)
seas={'DJF':[12,1,2],'MAM':[3,4,5],'JJA':[6,7,8],'SON':[9,10,11]}
for s,ms in seas.items():
    sub=df[df.m.isin(ms)].groupby('syr').an.agg(['mean','count']); sub=sub[sub['count']==3]['mean']
    sub=sub.loc[1992:2023]
    trend(sub,f"control {s}")
fa=pd.DataFrame({'an':fan}); fa['m']=fa.index.month; fa['yr']=fa.index.year; fa['syr']=np.where(fa.m==12,fa.yr+1,fa.yr)
for s,ms in seas.items():
    sub=fa[fa.m.isin(ms)].groupby('syr').an.agg(['mean','count']); sub=sub[sub['count']==3]['mean'].loc[2002:2025]
    trend(sub,f"Fisher {s}")
pd.to_pickle(A,OUT/"A.pkl")
