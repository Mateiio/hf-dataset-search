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
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d=d[d.Year>=1994]
d['doy']=d['doy'].round()
cont=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
dcon=['plot3d','plot5d','plot9d','plot10d','plot13d','plot17d']
def nw(y,x):
    X=sm.add_constant(x); r=sm.OLS(y,X).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    return r.params[1]*10, r.conf_int()[1]*10, r.pvalues[1]
def anom_annual(df,col):
    s=df[['Year','doy','Month',col]].dropna()
    clim=s.groupby('doy')[col].mean()
    s=s.assign(a=s[col]-s.doy.map(clim))
    # monthly anomaly mean, require >=20 days, then annual require 12 months
    m=s.groupby(['Year','Month']).agg(a=('a','mean'),n=('a','size'))
    m=m[m.n>=20].reset_index()
    y=m.groupby('Year').agg(a=('a','mean'),nm=('a','size'))
    return y[y.nm>=10]['a']
print("Per-plot 5-cm anomaly trends (deg C/decade), years with >=10 good months")
res={}
for c in cont+dcon:
    a=anom_annual(d,c); s,ci,p=nw(a.values,a.index.values)
    res[c]=s; print(f"{c}: {s:.2f} [{ci[0]:.2f},{ci[1]:.2f}] p={p:.3g} n={len(a)} {a.index.min()}-{a.index.max()}")
print("median control plot slope", np.median([res[c] for c in cont]))
print("median dist-control slope", np.median([res[c] for c in dcon]))
ac=anom_annual(d,'avg.cont'); s,ci,p=nw(ac.values,ac.index.values)
print(f"avg.cont anomaly trend: {s:.3f} [{ci[0]:.3f},{ci[1]:.3f}] p={p:.3g} n={len(ac)}")
print("avg.cont annual anomalies:", ac.round(2).to_dict())
# Fisher
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=['date'])
f['Year']=f.date.dt.year; f['Month']=f.date.dt.month; f['doy']=f.date.dt.dayofyear
f=f[(f.Year>=2002)&(f.Year<=2025)]
af=anom_annual(f,'s10t'); s,ci,p=nw(af.values,af.index.values)
print(f"Fisher s10t anomaly trend 2002-2025: {s:.3f} [{ci[0]:.3f},{ci[1]:.3f}] p={p:.3g} n={len(af)}")
af2=af[af.index<=2023]; s,ci,p=nw(af2.values,af2.index.values)
print(f"Fisher s10t 2002-2023: {s:.3f} [{ci[0]:.3f},{ci[1]:.3f}] p={p:.3g}")
ac2=ac[(ac.index>=2002)]; s,ci,p=nw(ac2.values,ac2.index.values)
print(f"hf005 control 2002-2023: {s:.3f} [{ci[0]:.3f},{ci[1]:.3f}] p={p:.3g} n={len(ac2)}")
j=pd.concat([ac,af],axis=1,keys=['c','f']).dropna(); print("corr control vs Fisher annual anomalies", round(j.corr().iloc[0,1],2), "n",len(j))
# air temp
a=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv") if (DATA/"hf300"/"hf300-01-annual-m.csv").exists() else None
print("hf300 available", a is not None)
# figure
fig,ax=plt.subplots(figsize=(9,5))
ax.plot(ac.index,ac.values,'o-',label='Prospect Hill warming expt, control plots, 5 cm (hf005)')
ax.plot(af.index,af.values,'s-',label='Fisher Met Station, open field, 10 cm (hf001)')
for ser,col in [(ac,'C0'),(af,'C1')]:
    b=np.polyfit(ser.index,ser.values,1); ax.plot(ser.index,np.polyval(b,ser.index),'--',color=col)
ax.axhline(0,color='grey',lw=0.5)
ax.set_xlabel('Year'); ax.set_ylabel('Annual soil temperature anomaly (°C)\n(vs. each record\'s daily climatology)')
ax.set_title('Harvard Forest soil temperature anomalies, 1994–2025')
ax.legend(fontsize=8)
fig.text(0.01,0.01,'Data: Harvard Forest hf005 (soil-temp table) and hf001 (daily). Dashed: OLS trends.',fontsize=7,color='grey')
plt.tight_layout(); plt.savefig(OUT/"soil_temp_anomalies.png",dpi=120)
