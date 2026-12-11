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
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d=d.dropna(subset=['doy'])
d['date']=pd.to_datetime(d.Year.astype(int).astype(str))+pd.to_timedelta(d.doy-1,unit='D')
print("dup dates",d.date.duplicated().sum(), "month mismatch", (d.date.dt.month!=d.Month).sum())
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']; dc=['plot3d','plot5d','plot9d','plot10d','plot13d','plot17d']
# hf001
m=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=['date'])
print(m['f.s10t'].value_counts(dropna=False).head())
m=m[['date','s10t']].set_index('date')
x=d.set_index('date')
x['cont']=x[ctrl].mean(axis=1); x['dcon']=x[dc].mean(axis=1)
j=x[['cont','dcon']].join(m,how='inner').dropna()
j['diff']=j['cont']-j['s10t']
ann=j.groupby(j.index.year).agg(n=('diff','size'),diff=('diff','mean'),cont=('cont','mean'),s10t=('s10t','mean'))
print(ann.round(2))
# per-plot annual means, complete years
def annual(col):
    g=x[col].dropna(); a=g.groupby(g.index.year).agg(['mean','size']); 
    mo=g.groupby([g.index.year,g.index.month]).size().groupby(level=0).size()
    a['months']=mo; return a[(a['size']>=292)&(a.months==12)]['mean']
def fit(a,label):
    yrs=a.index.values.astype(float); X=sm.add_constant(yrs)
    r=sm.OLS(a.values,X).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    ts=stats.theilslopes(a.values,yrs); tau,p=stats.kendalltau(yrs,a.values)
    print(f"{label}: n={len(a)} {int(yrs.min())}-{int(yrs.max())} OLS {r.params[1]*10:.2f} C/dec (95% {r.conf_int()[1][0]*10:.2f} to {r.conf_int()[1][1]*10:.2f}), p={r.pvalues[1]:.3g}; TS {ts[0]*10:.2f}; MK p={p:.3g}")
for c in ctrl+dc: fit(annual(c),c)
fit(annual('cont'),'control mean (recomputed)'); fit(annual('dcon'),'disturbance control mean')
fit(annual('cont').loc[2006:],'control mean 2006-2023')
fit(annual('cont').loc[:2002],'control mean 1992-2002')
a=annual('cont'); print(a.round(2))
