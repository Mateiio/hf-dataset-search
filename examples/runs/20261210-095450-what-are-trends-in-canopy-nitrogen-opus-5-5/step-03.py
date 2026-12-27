# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.formula.api as smf
from scipy import stats
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf069"/"hf069-04-canopy-chem.csv")
d=d[d.species.isin(['rm','ro','hem','beech','yb','wp','bo','bb','cherry','ash'])]
t=d.groupby(['year','plot','tag','species'],as_index=False).n_per.mean()
sy=t.groupby(['species','year']).n_per.mean().unstack(0)
print(sy[['ro','rm','bo','beech','hem','wp']].round(2))
# year effects with species FE
m=smf.ols('n_per~C(year)+C(species)',t).fit()
ye={1998:0.0}; ye.update({int(k.split('T.')[1][:-1]):v for k,v in m.params.items() if k.startswith('C(year)')})
print('species-adjusted year effects rel 1998:',{k:round(v,3) for k,v in ye.items()})
tt=t[t.year>=2006].copy(); tt['tree']=tt['plot']+'_'+tt['tag'].astype(str)+'_'+tt['species']
m=smf.mixedlm('n_per~year+C(species)',tt,groups=tt['tree']).fit()
print(f"mixed model random tree 2006-2018: slope={m.params['year']*10:.3f} %N/decade CI {m.conf_int().loc['year'].values*10} p={m.pvalues['year']:.4g}, trees={tt.tree.nunique()}")
# same trees sampled in both 2006-2008 and 2016-2018
a=tt[tt.year.between(2006,2008)].groupby('tree').n_per.mean(); b=tt[tt.year.between(2016,2018)].groupby('tree').n_per.mean()
both=a.index.intersection(b.index); diff=b[both]-a[both]
print(f"paired trees n={len(both)} mean change 2006-08 to 2016-18 = {diff.mean():.3f} %N, t-test p={stats.ttest_1samp(diff,0).pvalue:.3g}")
for sp in ['rm','ro']:
    s=t[t.species==sp]
    print(sp,'2006-2011 mean',round(s[(s.year>=2006)&(s.year<=2011)].n_per.mean(),3),'2013-2018 mean',round(s[s.year>=2013].n_per.mean(),3))
f=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
def trend(sub,label):
    m=smf.ols('av_n~year',sub).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    ts=stats.theilslopes(sub['av_n'],sub.year); mk=stats.kendalltau(sub.year,sub['av_n'])
    ci=m.conf_int().loc['year']
    print(f"{label}: n_years={len(sub)} {sub.year.min()}-{sub.year.max()} OLS={m.params['year']*10:.3f} %N/decade CI[{ci[0]*10:.3f},{ci[1]*10:.3f}] p={m.pvalues['year']:.4f}; TheilSen={ts[0]*10:.3f}; tau={mk.correlation:.2f} p={mk.pvalue:.4f}")
for tr,sp in [('HC','QUVE'),('HC','ACRU'),('HC','BELE'),('PC','PIRE')]:
    trend(f[(f.treat==tr)&(f.species==sp)].sort_values('year'),f"hf008 {tr} {sp}")
fig,ax=plt.subplots(1,2,figsize=(12,4.8))
for sp,lab,c in [('ro','red oak','tab:brown'),('bo','black oak','k'),('rm','red maple','tab:red'),('beech','beech','tab:gray'),('hem','hemlock','tab:green'),('wp','white pine','tab:blue')]:
    ax[0].plot(sy.index,sy[sp],'o-',label=lab,color=c)
ax[0].set_xlabel('Year'); ax[0].set_ylabel('Green canopy leaf N (% dry mass)'); ax[0].set_title('EMS tower plots: summer canopy leaf N (tree means)'); ax[0].legend(fontsize=8)
for tr,sp,lab in [('HC','QUVE','black/red oak'),('HC','ACRU','red maple'),('HC','BELE','black birch'),('PC','PIRE','red pine')]:
    s=f[(f.treat==tr)&(f.species==sp)].sort_values('year'); ax[1].plot(s.year,s.av_n,'o-',label=lab)
ax[1].set_xlabel('Year'); ax[1].set_ylabel('Foliar N (% dry mass)'); ax[1].set_title('Chronic N Amendment control plots (unfertilized)'); ax[1].legend(fontsize=8)
fig.text(0.01,0.01,'Data: hf069-04 canopy chemistry (EMS tower plots); hf008-01 foliar chemistry (plots HC, PC)',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,1]); plt.savefig(OUT/"canopy_N_trends.png",dpi=120)
