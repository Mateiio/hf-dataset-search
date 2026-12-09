# Step 4 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str)+'-01-01')+pd.to_timedelta(d.doy-1,unit='D')
d=d.drop_duplicates(['Year','doy'])
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
d['ctrl']=d[ctrl].mean(axis=1)
d['y']=d.dt.dt.year; d['m']=d.dt.dt.month

def annual_anom(df,col,minday=20,minmon=10):
    g=df.groupby(['y','m'])[col].agg(['mean','count']).reset_index()
    g=g[g['count']>=minday]
    clim=g.groupby('m')['mean'].mean()
    g['anom']=g['mean']-g.m.map(clim)
    a=g.groupby('y').agg(anom=('anom','mean'),nm=('anom','count'))
    a=a[a.nm>=minmon]
    a['abs']=a.anom+clim.mean()
    return a,g,clim

def trend(a,col='anom',label=''):
    x=a.index.values.astype(float); y=a[col].values
    X=sm.add_constant(x); r=sm.OLS(y,X).fit()
    ts=stats.theilslopes(y,x); tau=stats.kendalltau(x,y)
    print(f"{label}: n={len(x)} years {int(x.min())}-{int(x.max())}; OLS slope={r.params[1]*10:.3f} C/decade (SE {r.bse[1]*10:.3f}, 95%CI {r.conf_int()[1][0]*10:.3f} to {r.conf_int()[1][1]*10:.3f}, p={r.pvalues[1]:.4f}); Theil-Sen={ts[0]*10:.3f} C/decade; Kendall p={tau.pvalue:.4f}")
    return r

print("== hf005 Prospect Hill CONTROL plots, 5 cm, mean of 6 plots ==")
a5,g5,clim5=annual_anom(d,'ctrl')
print("years kept:",list(a5.index)); print("climatology mean annual (C):",round(clim5.mean(),2))
r5=trend(a5,label='hf005 control annual')
trend(a5[a5.index>=1992],label='hf005 control 1992-2023')
# seasonal
for nm,ms in {'DJF(winter, by Jan year)':[12,1,2],'MAM':[3,4,5],'JJA':[6,7,8],'SON':[9,10,11]}.items():
    gg=g5[g5.m.isin(ms)].copy()
    if nm.startswith('DJF'): gg['y']=np.where(gg.m==12,gg.y+1,gg.y)
    s=gg.groupby('y').agg(anom=('anom','mean'),n=('anom','count')); s=s[s.n==3]
    trend(s,label='hf005 control '+nm)
# per-plot
print("-- per-plot annual trends --")
for c in ctrl:
    a,_,_=annual_anom(d,c); trend(a,label=c)
dcon=[c for c in d.columns if c.endswith('d') and c.startswith('plot')]
d['dcon']=d[dcon].mean(axis=1)
ad,_,_=annual_anom(d,'dcon'); trend(ad,label='hf005 disturbance-control mean')

print("== hf001 Fisher met station, 10 cm, open field ==")
f=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv")
f['y']=f.date.str[:4].astype(int); f['m']=f.date.str[5:7].astype(int)
f=f[f.y<=2025]
fm=f[f['f.s10t'].isna() | f['f.s10t'].isin(['2','3','4'])].dropna(subset=['s10t']).copy()
clim=fm.groupby('m').s10t.mean(); fm['anom']=fm.s10t-fm.m.map(clim)
af=fm.groupby('y').agg(anom=('anom','mean'),nm=('anom','count')); af=af[af.nm>=10]
print("years:",list(af.index)," clim annual mean",round(clim.mean(),2))
trend(af,label='hf001 s10t annual')
# air temperature for context
h=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv") if (DATA/"hf300"/"hf300-01-annual-m.csv").exists() else None
print("hf300 available:",h is not None)
# overlap correlation
j=a5.join(af,rsuffix='_f',how='inner'); print("overlap years",len(j),"r=",round(j.anom.corr(j.anom_f),2))
fig,ax=plt.subplots(figsize=(9,5))
ax.plot(a5.index,a5.anom,'o-',label='Prospect Hill control plots, 5 cm (hf005)')
ax.plot(a5.index,r5.predict(sm.add_constant(a5.index.values.astype(float))),'C0--')
ax.plot(af.index,af.anom,'s-',color='C1',label='Fisher met station, 10 cm, open field (hf001)')
rf=sm.OLS(af.anom.values,sm.add_constant(af.index.values.astype(float))).fit()
ax.plot(af.index,rf.predict(sm.add_constant(af.index.values.astype(float))),'--',color='C1')
ax.axhline(0,color='gray',lw=.5)
ax.set_xlabel('Year'); ax.set_ylabel('Annual soil temperature anomaly (°C)\n(mean of monthly anomalies)')
ax.set_title('Harvard Forest soil temperature anomalies, 1992-2025')
ax.legend(); fig.text(0.01,0.01,'Data: HF005 (control plots 2,4,7,11,14,18), HF001 (s10t). Dashed: OLS trends.',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/'soil_temp_trends.png',dpi=120)
print(a5.round(2).to_string()); print(af.round(2).to_string())
