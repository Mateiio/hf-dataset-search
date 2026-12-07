# Step 4 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv"); d['Date']=pd.to_datetime(d['Date']); d=d.dropna(subset=['Date'])
d['Y']=d.Date.dt.year;d['M']=d.Date.dt.month
mm=d.groupby(['Y','M'])['avg.cont'].agg(['mean','count']).reset_index(); mm=mm[mm['count']>=15]
good=lambda y:(1992<=y<=2000)|(2013<=y<=2023)
mm=mm[mm.Y.apply(good)]
early=mm[mm.Y<=2000].groupby('M')['mean'].mean(); late=mm[mm.Y>=2013].groupby('M')['mean'].mean()
diff=late-early
print("Prospect Hill control 5 cm: month-matched mean, 1992-2000:",round(early.mean(),2),"C; 2013-2023:",round(late.mean(),2),"C; difference:",round(diff.mean(),2),"C")
print("monthly differences:",diff.round(2).to_dict())
# Welch test on annual means using month-anomaly
clim=mm.groupby('M')['mean'].mean(); mm['anom']=mm['mean']-mm.M.map(clim)
ann=mm.groupby('Y').agg(anom=('anom','mean'),n=('anom','count')); ann=ann[ann.n>=11]
e=ann.loc[:2000,'anom']; l=ann.loc[2013:,'anom']
t=stats.ttest_ind(l,e,equal_var=False)
print("annual anomalies n early",len(e),"n late",len(l),"diff",round(l.mean()-e.mean(),2),"Welch p",round(t.pvalue,4))
print("diff per decade-equivalent over ~18.5 yrs between period midpoints:", round((l.mean()-e.mean())/((2018-1996)/10),2), "C/decade (midpoints 1996, 2018)")
# Fisher
f=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv")
f['Y']=f.date.str[:4].astype(int); f['M']=f.date.str[5:7].astype(int); f=f[f.Y<=2025]
f.loc[f['f.s10t'].isin(['M','10']),'s10t']=np.nan
fa=f.groupby('Y').agg(s=('s10t','mean'),n=('s10t','count'),air=('airt','mean')); fa=fa[fa.n==12]
x=fa.index.values.astype(float)
r=sm.OLS(fa.s.values,sm.add_constant(x)).fit(); ci=r.conf_int()[1]
print(f"Fisher 10cm 2002-2025 n={len(x)} slope {r.params[1]*10:.3f} C/dec CI {ci[0]*10:.3f}..{ci[1]*10:.3f} p={r.pvalues[1]:.5f}")
print("Fisher first 5 yr mean (2002-06):",round(fa.loc[2002:2006,'s'].mean(),2),"last 5 (2021-25):",round(fa.loc[2021:2025,'s'].mean(),2))
r_=sm.OLS(fa.s.values[:-2],sm.add_constant(x[:-2])).fit(); print(f"Fisher 2002-2023 slope {r_.params[1]*10:.3f} C/dec p={r_.pvalues[1]:.4f}")
# validate hf005 late segment vs Fisher monthly
fm=f.set_index(['Y','M'])['s10t']; hm=mm.set_index(['Y','M'])['mean']
j=pd.concat([fm,hm],axis=1,keys=['fi','ph']).dropna()
jl=j[j.index.get_level_values(0)>=2013]; jb=j[(j.index.get_level_values(0)<2013)]
print("monthly corr Fisher vs PH control 2013-2023:",round(jl.fi.corr(jl.ph),3),"mean diff (PH-Fisher)",round((jl.ph-jl.fi).mean(),2),"n",len(jl))
# air temperature
h=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv").set_index('year')
for a,b in [(1994,2023),(2002,2025),(1996,2025)]:
    s=h.loc[a:b,'airt']; rr=sm.OLS(s.values,sm.add_constant(s.index.values.astype(float))).fit()
    print(f"Air temp hf300 {a}-{b}: slope {rr.params[1]*10:.3f} C/dec p={rr.pvalues[1]:.4f}")
print("air temp mean 1992-2000:",round(h.loc[1992:2000,'airt'].mean(),2),"2013-2023:",round(h.loc[2013:2023,'airt'].mean(),2))
# figure
fig,ax=plt.subplots(figsize=(10,5.5))
allm=d.groupby(['Y','M'])['avg.cont'].agg(['mean','count']).reset_index(); allm=allm[allm['count']>=15]
alla=allm.groupby('Y').agg(m=('mean','mean'),n=('mean','count')); alla=alla[alla.n>=11]
gi=[y for y in alla.index if good(y)]; bi=[y for y in alla.index if not good(y)]
ax.plot(fa.index,fa.s,'s-',color='tab:blue',label='Fisher Met Station, 10 cm, open field (hf001)')
ax.plot(fa.index,r.predict(sm.add_constant(x)),'--',color='tab:blue',label=f'Fisher trend {r.params[1]*10:.2f} °C/decade (p={r.pvalues[1]:.4f})')
ax.plot(gi,alla.loc[gi,'m'],'o',color='tab:brown',label='Prospect Hill control plots, 5 cm, forest (hf005)')
ax.plot(bi,alla.loc[bi,'m'],'x',color='grey',label='hf005 control, 2001-2012: implausible values, excluded')
ax.hlines(e.mean()+clim.mean(),1992,2000,color='tab:brown',lw=2); ax.hlines(l.mean()+clim.mean(),2013,2023,color='tab:brown',lw=2)
ax.set_xlabel('Year'); ax.set_ylabel('Annual mean soil temperature (°C)')
ax.set_title('Harvard Forest soil temperature, 1992-2025')
ax.legend(fontsize=8,loc='upper left'); fig.text(0.01,0.01,'Data: HF001 (s10t, monthly) and HF005 (avg of control plots 2,4,7,11,14,18). Brown bars: period means 1992-2000 and 2013-2023.',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/'soil_temp_trends.png',dpi=120)
