# Step 7 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-07.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
log=pd.read_csv(DATA/"hf001"/"hf001-01-station-log.csv")
s=log[log['notes'].str.contains('soil',case=False,na=False)]
for _,r in s.iterrows(): print(r['date'], r['notes'][:250])
air=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv").set_index('year')['airt']
def nw(y):
    y=y.dropna(); X=sm.add_constant(y.index.values.astype(float))
    m=sm.OLS(y.values,X).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    lo,hi=m.conf_int()[1]; return m.params[1]*10,lo*10,hi*10,m.pvalues[1],len(y)
for a,b in [(1992,2023),(2002,2025),(1996,2025)]:
    print(f"air temp hf300 {a}-{b}: slope/decade=%.3f (%.3f to %.3f) p=%.2g n=%d"%nw(air.loc[a:b]))
# hf005 annual control means (complete years: 12 months each >=20 days)
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
mon=d.groupby(['Year','Month']).agg(c=('avg.cont','mean'),n=('avg.cont','count'))
mon=mon[mon.n>=20]; ann=mon.groupby('Year').agg(c=('c','mean'),k=('c','count')); ann=ann[ann.k==12]['c']
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv"); f['date']=pd.to_datetime(f['date'])
fa=f[(f.date.dt.year>=2002)&(f.date.dt.year<=2025)].groupby(f.date.dt.year)['s10t'].mean()
res=(ann-air.reindex(ann.index))
print("hf005 control minus air temp, by period:")
for a,b in [(1992,1998),(2002,2002),(2006,2010),(2011,2016),(2017,2023)]:
    r=res.loc[a:b]; print(f"  {a}-{b}: mean {r.mean():.2f} °C, n={r.count()}")
r2=(fa-air.reindex(fa.index)); print("hf001 s10t minus air temp: 2002-2010 %.2f, 2011-2016 %.2f, 2017-2025 %.2f"%(r2.loc[2002:2010].mean(),r2.loc[2011:2016].mean(),r2.loc[2017:2025].mean()))
print("hf005 control trend 2006-2023 /decade: %.3f (%.3f to %.3f) p=%.2g n=%d"%nw(ann.loc[2006:2023]))
print("hf005 control trend 2017-2023 /decade: %.3f (%.3f to %.3f) p=%.2g n=%d"%nw(ann.loc[2017:2023]))
print("hf001 s10t trend 2002-2025 /decade: %.3f (%.3f to %.3f) p=%.2g n=%d"%nw(fa))
fig,ax=plt.subplots(figsize=(9,5))
ax.plot(fa.index,fa.values,'o-',color='tab:red',label='Fisher Met Station, 10 cm, open field (hf001)')
ax.plot(ann.index,ann.values,'s-',color='tab:green',label='Soil warming control plots, 5 cm, forest (hf005, mean of 6)')
ax.plot(air.loc[1992:2025].index,air.loc[1992:2025].values,'^--',color='gray',label='Air temperature (hf300)')
for lab,ser,col in [('hf001',fa,'tab:red')]:
    x=ser.index.values; p=np.polyfit(x,ser.values,1); ax.plot(x,np.polyval(p,x),color=col,lw=1)
ax.set_xlabel('Year'); ax.set_ylabel('Annual mean temperature (°C)')
ax.set_title('Harvard Forest soil temperature, annual means 1992-2025')
ax.text(0.01,0.01,'Data: HF001 (s10t), HF005 (avg.cont, complete years only), HF300 (airt). hf001 fit: +0.41 °C/decade',transform=ax.transAxes,fontsize=7,color='gray')
ax.legend(fontsize=8,loc='upper left'); plt.tight_layout(); plt.savefig(OUT/'soil_temp_trends.png',dpi=120)
