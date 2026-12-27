# Step 7 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-07.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import stats
def trend(y,label):
    x=y.index.values.astype(float); v=y.values
    r=sm.OLS(v,sm.add_constant(x)).fit(cov_type='HAC',cov_kwds={'maxlags':2}); ci=r.conf_int()[1]
    ts=stats.theilslopes(v,x); tau,p=stats.kendalltau(x,v)
    print(f"{label}: n={len(v)} {int(x.min())}-{int(x.max())}; OLS {r.params[1]*10:.3f} C/dec (CI {ci[0]*10:.3f} to {ci[1]*10:.3f}, p={r.pvalues[1]:.4f}); TS {ts[0]*10:.3f}; MK p={p:.3f}")
    return r
c=pd.read_csv(OUT/'hf005_control_annual.csv',index_col=0); c=c[c.nplots>=4]['t']
a=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv").set_index('year')['airt']
trend(a.loc[1992:2023],'hf300 air temp, all yrs 1992-2023')
trend(a.loc[c.index],'hf300 air temp, same yrs as hf005 control')
trend(a.loc[1996:2025],'hf300 air temp 1996-2025')
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv"); f['y']=pd.to_datetime(f['date']).dt.year
fa=f[(f.y>=2002)&(f.y<=2025)].groupby('y').s10t.mean()
print('hf005 control mean 1992-1998 vs 2013-2023:', round(c.loc[1992:1998].mean(),2), round(c.loc[2013:2023].mean(),2))
fig,ax=plt.subplots(figsize=(9,5))
for s,lab,col in [(c,'Prospect Hill soil-warming control plots, 5 cm, forest (hf005, 6 plots)','tab:brown'),(fa,'Fisher Met Station, 10 cm, open field (hf001)','tab:blue')]:
    x=s.index.values.astype(float); b=np.polyfit(x,s.values,1)
    ax.plot(x,s.values,'o-',color=col,label=f'{lab}: {b[0]*10:.2f} °C/decade',ms=5,lw=0.8)
    ax.plot(x,np.polyval(b,x),'--',color=col)
ax.set_xlabel('Year'); ax.set_ylabel('Annual mean soil temperature (°C)')
ax.set_title('Harvard Forest soil temperature, 1992-2025 (complete years only)')
ax.legend(fontsize=8,loc='upper left'); ax.grid(alpha=.3)
fig.text(0.01,0.01,'Data: Harvard Forest hf005 (hf005-04-soil-temp.csv, control plots) and hf001 (daily s10t). Lines: OLS fits.',fontsize=7,color='gray')
plt.tight_layout(); plt.savefig(OUT/'soil_temp_trends.png',dpi=130)
