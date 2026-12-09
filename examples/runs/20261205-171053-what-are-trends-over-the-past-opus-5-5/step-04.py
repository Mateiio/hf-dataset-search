# Step 4 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
import statsmodels.api as sm
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str),format='%Y')+pd.to_timedelta(d.doy-1,unit='D')
d=d.drop_duplicates('dt')
cc=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
d['ctl']=d[cc].mean(axis=1)
d['ym']=d.dt.dt.to_period('M')
def trends(m,label):
    # m: DataFrame index Period M, columns mean
    m=m.copy(); m['mon']=m.index.month; m['yr']=m.index.year
    clim=m.groupby('mon')['v'].mean(); m['anom']=m.v-m.mon.map(clim)
    a=m.groupby('yr')['anom'].agg(['mean','count']); a=a[a['count']>=10]
    x=a.index.values;y=a['mean'].values
    r=stats.linregress(x,y); ts=stats.theilslopes(y,x); tau=stats.kendalltau(x,y)
    print(f"{label} annual anomalies {x.min()}-{x.max()} n={len(x)}: OLS {r.slope*10:.2f} +/- {r.stderr*10:.2f} C/dec p={r.pvalue:.2g}; Sen {ts[0]*10:.2f} C/dec (95% CI {ts[2]*10:.2f} to {ts[3]*10:.2f}); MK tau={tau.statistic:.2f} p={tau.pvalue:.2g}; clim annual mean {clim.mean():.2f} C")
    out={}
    for name,mons in {'DJF':[12,1,2],'MAM':[3,4,5],'JJA':[6,7,8],'SON':[9,10,11]}.items():
        mm=m[m.mon.isin(mons)].copy(); mm['sy']=np.where(mm.mon==12,mm.yr+1,mm.yr)
        g=mm.groupby('sy')['anom'].agg(['mean','count']); g=g[g['count']==3]
        r2=stats.linregress(g.index,g['mean'])
        print(f"   {label} {name}: {r2.slope*10:.2f} +/- {r2.stderr*10:.2f} C/dec p={r2.pvalue:.2g} n={len(g)} ({g.index.min()}-{g.index.max()})")
    return a,clim
mo=d.groupby('ym')['ctl'].agg(['mean','count']); mo=mo[mo['count']>=20].rename(columns={'mean':'v'})
a5,c5=trends(mo,'hf005 control 5cm')
# early vs late decade means of raw annual means (complete years)
ann=d.groupby(d.dt.dt.year)['ctl'].agg(['mean','count'])
ann=ann[ann['count']>=330]
print('hf005 complete-year annual means:',ann['mean'].round(2).to_dict())
print('mean 1992-2001:',round(ann.loc[1992:2001,'mean'].mean(),2),'n',ann.loc[1992:2001].shape[0],'; mean 2014-2023:',round(ann.loc[2014:2023,'mean'].mean(),2),'n',ann.loc[2014:2023].shape[0])
# piecewise check: trend 1992-2010 and 2011-2023
for lo,hi in [(1992,2010),(2011,2023),(2001,2023)]:
    s=a5.loc[lo:hi]; r=stats.linregress(s.index,s['mean']); print(f"hf005 sub-period {lo}-{hi}: {r.slope*10:.2f} +/- {r.stderr*10:.2f} C/dec p={r.pvalue:.2g} n={len(s)}")
# hf001
f=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv")
print(f[f['f.s10t'].notna()][['date','s10t','f.s10t']])
f['ym']=pd.PeriodIndex(f.date,freq='M')
f=f[(f.ym<=pd.Period('2025-12','M'))]
f1=f[f['f.s10t'].isna() | (f['f.s10t'].astype(str).isin(['2','3','4']))].set_index('ym')[['s10t']].rename(columns={'s10t':'v'}).dropna()
a1,c1=trends(f1,'hf001 Fisher 10cm')
# air temp hf300 1992-2023 and 2002-2025
air=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv") if (DATA/"hf300"/"hf300-01-annual-m.csv").exists() else None
print('air loaded',air is not None)
# plot
fig,ax=plt.subplots(figsize=(10,5))
ax.plot(a5.index,a5['mean'],'o-',label='Prospect Hill control plots, 5 cm (hf005)')
ax.plot(a1.index,a1['mean'],'s-',label='Fisher Met Station, 10 cm (hf001)')
for a,col in [(a5,'C0'),(a1,'C1')]:
    r=stats.linregress(a.index,a['mean']); ax.plot(a.index,r.intercept+r.slope*a.index,'--',color=col)
ax.axhline(0,color='grey',lw=0.5)
ax.set_xlabel('Year'); ax.set_ylabel('Annual soil temperature anomaly (°C)\n(vs. each record\'s monthly climatology)')
ax.set_title('Harvard Forest soil temperature anomalies, 1992-2025')
ax.legend(); fig.text(0.01,0.01,'Data: HF005 (control plots, mean of 6), HF001 (s10t). Dashed: OLS fits. Years with >=10 valid months.',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/'soil_temp_trends.png',dpi=120)
