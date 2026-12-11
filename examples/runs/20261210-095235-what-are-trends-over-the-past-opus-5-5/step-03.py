# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
dcon=['plot3d','plot5d','plot9d','plot10d','plot13d','plot17d']
def annual(cols, minday=20):
    long=d.melt(id_vars=['Year','Month'],value_vars=cols,var_name='plot',value_name='t').dropna()
    mm=long.groupby(['plot','Year','Month']).t.agg(['mean','count']).reset_index()
    mm=mm[mm['count']>=minday]
    ya=mm.groupby(['plot','Year'])['mean'].agg(['mean','count']).reset_index()
    ya=ya[ya['count']==12]
    # plot anomalies relative to plot's mean over all complete years
    ya['anom']=ya['mean']-ya.groupby('plot')['mean'].transform('mean')
    grand=ya.groupby('plot')['mean'].mean().mean()
    yr=ya.groupby('Year').agg(anom=('anom','mean'),raw=('mean','mean'),nplots=('plot','count'))
    yr['t']=yr['anom']+grand
    return yr
def trend(y, label):
    x=y.index.values.astype(float); v=y.values
    X=sm.add_constant(x); r=sm.OLS(v,X).fit(cov_type='HAC',cov_kwds={'maxlags':2})
    ci=r.conf_int()[1]
    ts=stats.theilslopes(v,x); tau,p=stats.kendalltau(x,v)
    print(f"{label}: n={len(v)} yrs {int(x.min())}-{int(x.max())}; OLS {r.params[1]*10:.3f} C/decade (95% CI {ci[0]*10:.3f} to {ci[1]*10:.3f}, p={r.pvalues[1]:.3f}); Theil-Sen {ts[0]*10:.3f} C/decade; MK tau={tau:.2f} p={p:.3f}; mean {v.mean():.2f} C")
c=annual(ctrl); dd=annual(dcon)
print(c.round(2).to_string())
print('years with <4 control plots:', c[c.nplots<4].index.tolist())
cc=c[c.nplots>=4]
trend(cc['t'],'Control plots 5cm, all complete yrs')
trend(cc.loc[1994:2023,'t'],'Control plots 5cm, 1994-2023')
trend(cc.loc[1996:2023,'t'],'Control 1996-2023')
ddd=dd[dd.nplots>=4]
trend(ddd['t'],'Disturbance-control plots, all yrs')
trend(ddd.loc[1994:2023,'t'],'Disturbance-control 1994-2023')
both=pd.concat([cc['t'],ddd['t']],axis=1).mean(axis=1)
# seasonal, control plots
for name,mons in [('summer JJA',[6,7,8]),('winter DJF',[12,1,2]),('spring MAM',[3,4,5]),('fall SON',[9,10,11])]:
    long=d.melt(id_vars=['Year','Month'],value_vars=ctrl,var_name='plot',value_name='t').dropna()
    long=long[long.Month.isin(mons)].copy()
    long['sy']=np.where(long.Month==12,long.Year+1,long.Year)
    mm=long.groupby(['plot','sy','Month']).t.agg(['mean','count']).reset_index(); mm=mm[mm['count']>=20]
    sa=mm.groupby(['plot','sy'])['mean'].agg(['mean','count']).reset_index(); sa=sa[sa['count']==3]
    sa['anom']=sa['mean']-sa.groupby('plot')['mean'].transform('mean')
    s=sa.groupby('sy').agg(a=('anom','mean'),n=('plot','count')); s=s[s.n>=4]
    s=s.loc[1994:2023]
    trend(s['a'],f'Control {name} anomaly 1994-2023')
c.to_csv(OUT/'hf005_control_annual.csv'); dd.to_csv(OUT/'hf005_dcon_annual.csv')
