# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv"); d['Date']=pd.to_datetime(d['Date']); d=d.dropna(subset=['Date'])
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
d['Y']=d.Date.dt.year; d['M']=d.Date.dt.month
def annual_anom(df,col,mindays=15,minmonths=11):
    m=df.groupby(['Y','M'])[col].agg(['mean','count']).reset_index()
    m=m[m['count']>=mindays]
    clim=m.groupby('M')['mean'].mean()
    m['anom']=m['mean']-m['M'].map(clim)
    a=m.groupby('Y').agg(anom=('anom','mean'),n=('anom','count'))
    return a[a.n>=minmonths], clim, m
def trend(a,label):
    x=a.index.values.astype(float); y=a['anom'].values
    X=sm.add_constant(x); r=sm.OLS(y,X).fit()
    ci=r.conf_int()[1]
    sen=stats.theilslopes(y,x); tau=stats.kendalltau(x,y)
    print(f"{label}: years {int(x.min())}-{int(x.max())} n={len(x)}; OLS slope {r.params[1]*10:.3f} C/decade (95% CI {ci[0]*10:.3f} to {ci[1]*10:.3f}), p={r.pvalues[1]:.4f}; Sen {sen[0]*10:.3f} C/decade; Kendall tau={tau.correlation:.3f} p={tau.pvalue:.4f}")
    return r
# control mean
a,clim,m=annual_anom(d,'avg.cont')
print("years dropped (incomplete):", sorted(set(d.Y.unique())-set(a.index)))
print("control monthly climatology (C):", clim.round(2).to_dict())
r1=trend(a,'Prospect Hill control plots avg, 5 cm')
full=a.loc[1992:2023]
trend(full,'  restricted 1992-2023')
trend(a.loc[1994:2023],'  last 30 yrs 1994-2023')
# per plot
for p in ctrl+['avg.dcon']:
    ap,_,_=annual_anom(d,p); trend(ap,f'  {p}')
# seasonal trends control
m['season']=m.M.map({12:'DJF',1:'DJF',2:'DJF',3:'MAM',4:'MAM',5:'MAM',6:'JJA',7:'JJA',8:'JJA',9:'SON',10:'SON',11:'SON'})
m['SY']=np.where(m.M==12,m.Y+1,m.Y)
for s in ['DJF','MAM','JJA','SON']:
    ss=m[m.season==s].groupby('SY').agg(anom=('anom','mean'),n=('anom','count'))
    ss=ss[ss.n==3]; trend(ss,f'  season {s}')
# Fisher
f=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv")
f['Y']=f.date.str[:4].astype(int); f['M']=f.date.str[5:7].astype(int)
f=f[(f.Y<=2025)]
f.loc[f['f.s10t'].isin(['M','10']),'s10t']=np.nan
clf=f.groupby('M')['s10t'].mean(); f['anom']=f.s10t-f.M.map(clf)
fa=f.groupby('Y').agg(anom=('anom','mean'),n=('anom','count'),mean=('s10t','mean')); fa=fa[fa.n==12]
print("Fisher annual means:", fa['mean'].round(2).to_dict())
r2=trend(fa,'Fisher met station 10 cm')
# air temperature context
h=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv") if (DATA/"hf300"/"hf300-01-annual-m.csv").exists() else None
print("hf300 available:",h is not None)
# overlap comparison
ov=a.join(fa,lsuffix='_ph',rsuffix='_fi',how='inner')
print("overlap years",len(ov),"corr of annual anomalies:",round(ov.anom_ph.corr(ov.anom_fi),3))
print("Control annual anomalies:",a['anom'].round(2).to_dict())
# mean of control plots: absolute annual mean in first & last 5 complete yrs
abs_=d.groupby('Y')['avg.cont'].mean()
print("mean annual anomaly 1992-1996:",round(a.loc[1992:1996,'anom'].mean(),2)," 2019-2023:",round(a.loc[2019:2023,'anom'].mean(),2))
fig,ax=plt.subplots(figsize=(9,5))
ax.plot(a.index,a.anom,'o-',color='tab:brown',label='Prospect Hill control plots, 5 cm (hf005)')
ax.plot(a.index,r1.predict(sm.add_constant(a.index.values.astype(float))),'--',color='tab:brown')
ax.plot(fa.index,fa.anom,'s-',color='tab:blue',label='Fisher Met Station, 10 cm (hf001)')
ax.plot(fa.index,r2.predict(sm.add_constant(fa.index.values.astype(float))),'--',color='tab:blue')
ax.axhline(0,color='grey',lw=0.5)
ax.set_xlabel('Year'); ax.set_ylabel('Annual soil temperature anomaly (°C)\n(mean of monthly anomalies vs. each record\'s monthly climatology)')
ax.set_title('Harvard Forest soil temperature anomalies, 1992-2025, with linear trends')
ax.legend(); fig.text(0.01,0.01,'Data: HF005 (control plots 2,4,7,11,14,18) and HF001 (s10t); years with <11 complete months omitted',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/'soil_temp_trends.png',dpi=120)
