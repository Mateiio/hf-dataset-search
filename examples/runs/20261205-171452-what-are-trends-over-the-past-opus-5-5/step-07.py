# Step 7 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-07.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
A=pd.read_pickle(OUT.parent/ [p for p in OUT.parent.iterdir()][0].name/"A.pkl") if False else None
# recompute (self-contained)
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str),format='%Y')+pd.to_timedelta(d.doy-1,unit='D')
d=d.drop_duplicates('dt'); d['ym']=d.dt.dt.to_period('M')
ctrl=[c for c in d.columns if c.startswith('plot') and c.endswith('c')]
g=d.groupby('ym')[ctrl]; mm=g.mean().where(g.count()>=20)
an=(mm-mm.groupby(mm.index.month).transform('mean')); n=an.notna().sum(axis=1)
ca=an.mean(axis=1).where(n>=3); cabs=mm.mean(axis=1).where(n>=3)
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=["date"])
f.loc[f['f.s10t']=='M','s10t']=np.nan; f['ym']=f.date.dt.to_period('M')
gf=f.groupby('ym').s10t; fm=gf.mean().where(gf.count()>=20)
# overlap monthly absolute difference control - Fisher by year
ov=pd.concat({'c':cabs,'f':fm},axis=1).dropna(); ov['diff']=ov.c-ov.f
print(ov.groupby(ov.index.year)['diff'].agg(['mean','count']).round(2).to_string())
r=stats.linregress(ov.index.year+ (ov.index.month-0.5)/12, ov['diff'])
print("drift of control-Fisher monthly diff: %.3f C/decade p=%.4f n=%d"%(r.slope*10,r.pvalue,len(ov)))
def ann(x):
    df=pd.DataFrame({'v':x}); df['yr']=df.index.year
    a=df.groupby('yr').v.agg(['mean','count']); return a[a['count']==12]['mean']
cA=ann(cabs); fA=ann(fm).loc[2002:2025]
air=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv").set_index('year').airt
for lab,s in [("air 1992-2023",air.loc[1992:2023]),("air 1996-2025",air.loc[1996:2025]),("air 2002-2025",air.loc[2002:2025])]:
    rr=stats.linregress(s.index,s.values); print(f"{lab}: {rr.slope*10:.3f} +/- {rr.stderr*10:.3f} C/dec p={rr.pvalue:.4f}")
print("Fisher annual means:",fA.round(2).to_dict())
fig,ax=plt.subplots(figsize=(10,5.5))
ax.plot(cA.index,cA.values,'o-',color='tab:green',label='Prospect Hill soil-warming CONTROL plots, 5 cm (hf005, mean of 6 plots)')
ax.plot(fA.index,fA.values,'s-',color='tab:brown',label='Fisher Met Station open field, 10 cm (hf001)')
for s,c in [(cA,'tab:green'),(fA,'tab:brown')]:
    rr=stats.linregress(s.index,s.values); x=np.array([s.index.min(),s.index.max()])
    ax.plot(x,rr.intercept+rr.slope*x,'--',color=c,label=f'  linear fit {rr.slope*10:+.2f} C/decade (p={rr.pvalue:.3f})')
ax.plot(air.loc[1992:2025].index,air.loc[1992:2025].values,'^:',color='gray',label='Air temperature (hf300), for context')
ax.set_xlabel('Year'); ax.set_ylabel('Annual mean temperature (°C)')
ax.set_title('Harvard Forest annual mean soil temperature, 1992-2025\n(only years with all 12 months of data shown)')
ax.legend(fontsize=8,loc='upper left'); ax.grid(alpha=.3)
fig.text(0.01,0.01,'Data: Harvard Forest hf005 (soil-temp table, dates rebuilt from Year+doy), hf001 daily s10t, hf300 annual',fontsize=7)
plt.tight_layout(); plt.savefig(OUT/"soil_temp_trends.png",dpi=130)
