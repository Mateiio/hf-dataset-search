# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
import statsmodels.api as sm
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"])
d=d.dropna(subset=["Date"])
cc=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
dc=[c for c in d.columns if c.endswith('d') and c.startswith('plot')]
print(cc,dc)
d['ctl']=d[cc].mean(axis=1); d['dcon']=d[dc].mean(axis=1)
d['ym']=d.Date.dt.to_period('M')
# days per year coverage
cov=d.groupby(d.Date.dt.year)['ctl'].count(); print(cov.to_string())
def annual(series_name):
    m=d.groupby('ym')[series_name].agg(['mean','count'])
    m=m[m['count']>=20]
    m['mon']=m.index.month; m['yr']=m.index.year
    clim=m.groupby('mon')['mean'].mean()
    m['anom']=m['mean']-m['mon'].map(clim)
    a=m.groupby('yr')['anom'].agg(['mean','count'])
    return m,a,clim
for s in ['ctl','dcon']:
    m,a,clim=annual(s)
    print(s,'climatology:',clim.round(2).to_dict(), 'annual mean clim', round(clim.mean(),2))
    a2=a[a['count']>=10]
    print(s,'years with >=10 months:',len(a2), list(a2.index))
    x=a2.index.values; y=a2['mean'].values
    r=stats.linregress(x,y); tau=stats.kendalltau(x,y); ts=stats.theilslopes(y,x)
    print(f"{s}: OLS slope {r.slope*10:.3f} C/decade, SE {r.stderr*10:.3f}, p={r.pvalue:.4f}; Sen {ts[0]*10:.3f} C/dec (95% {ts[2]*10:.3f}-{ts[3]*10:.3f}); Kendall tau {tau.statistic:.2f} p={tau.pvalue:.4f}")
    # monthly anomaly regression with HAC
    t=m.index.year+ (m.index.month-0.5)/12
    X=sm.add_constant(t.values); f=sm.OLS(m['anom'].values,X).fit(cov_type='HAC',cov_kwds={'maxlags':12})
    print(f"{s}: monthly-anomaly OLS slope {f.params[1]*10:.3f} C/dec, HAC SE {f.bse[1]*10:.3f}, p={f.pvalue[1] if False else f.pvalues[1]:.4f}, n months {len(m)}")
    # seasonal
    for name,mons in {'DJF':[12,1,2],'MAM':[3,4,5],'JJA':[6,7,8],'SON':[9,10,11]}.items():
        mm=m[m.mon.isin(mons)].copy(); mm['sy']=np.where(mm.mon==12,mm.yr+1,mm.yr)
        g=mm.groupby('sy')['anom'].agg(['mean','count']); g=g[g['count']==3]
        r=stats.linregress(g.index,g['mean'])
        print(f"  {s} {name}: slope {r.slope*10:.3f} C/dec SE {r.stderr*10:.3f} p={r.pvalue:.4f} n={len(g)} ({g.index.min()}-{g.index.max()})")
    if s=='ctl': print(a.round(2).to_string())
