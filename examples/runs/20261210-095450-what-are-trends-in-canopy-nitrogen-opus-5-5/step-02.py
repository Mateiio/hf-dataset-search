# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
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
# average replicate analyses per tree first
t=d.groupby(['year','plot','tag','species'],as_index=False).n_per.mean()
sy=t.groupby(['species','year']).n_per.agg(['mean','size']).reset_index()
def trend(sub,label):
    m=smf.ols('mean~year',sub).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    ts=stats.theilslopes(sub['mean'],sub.year); mk=stats.kendalltau(sub.year,sub['mean'])
    ci=m.conf_int().loc['year']
    print(f"{label}: n_years={len(sub)} {sub.year.min()}-{sub.year.max()} OLS slope={m.params['year']*10:.3f} %N/decade 95%CI[{ci[0]*10:.3f},{ci[1]*10:.3f}] p={m.pvalues['year']:.4f}; TheilSen={ts[0]*10:.3f}/decade; Kendall tau={mk.correlation:.2f} p={mk.pvalue:.4f}; mean first={sub['mean'].iloc[0]:.2f} last={sub['mean'].iloc[-1]:.2f}")
for sp in ['rm','ro','hem','beech','yb','wp','bo','bb']:
    trend(sy[sy.species==sp].sort_values('year'),sp)
# tree-level species fixed effects, full and 2006-2018
for lo in [1998,2006]:
    tt=t[t.year>=lo]
    m=smf.ols('n_per~year+C(species)',tt).fit(cov_type='cluster',cov_kwds={'groups':tt.year})
    print(f"species FE tree-level {lo}-2018: slope={m.params['year']*10:.3f} %N/decade CI {m.conf_int().loc['year'].values*10} p={m.pvalues['year']:.4g} ntrees-obs={len(tt)}")
# repeated trees
tt=t[t.year>=2006]; tt=tt.assign(tree=tt.plot+'_'+tt.tag.astype(str)+'_'+tt.species)
m=smf.mixedlm('n_per~year+C(species)',tt,groups=tt.tree).fit()
print(f"mixed model random tree 2006-2018: slope={m.params['year']*10:.3f} %N/decade p={m.pvalues['year']:.4g}")
# period means rm/ro
for sp in ['rm','ro']:
    s=t[t.species==sp]
    print(sp,'2006-2011 mean',round(s[(s.year>=2006)&(s.year<=2011)].n_per.mean(),3),'2013-2018 mean',round(s[s.year>=2013].n_per.mean(),3))
# hf008 controls
f=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
for tr,sp in [('HC','QUVE'),('HC','ACRU'),('HC','BELE'),('PC','PIRE')]:
    s=f[(f.treat==tr)&(f.species==sp)].sort_values('year').rename(columns={'av_n':'mean'})
    trend(s,f"hf008 {tr} {sp}")
# figure
fig,ax=plt.subplots(1,2,figsize=(12,4.8))
for sp,lab,c in [('ro','red oak','tab:brown'),('rm','red maple','tab:red'),('hem','hemlock','tab:green'),('beech','beech','tab:gray'),('yb','yellow birch','gold')]:
    s=sy[sy.species==sp]; ax[0].plot(s.year,s['mean'],'o-',label=lab,color=c)
ax[0].set_xlabel('Year'); ax[0].set_ylabel('Green canopy leaf N (% dry mass)'); ax[0].set_title('EMS tower plots: canopy foliar N by species'); ax[0].legend(fontsize=8)
for tr,sp,lab in [('HC','QUVE','black/red oak'),('HC','ACRU','red maple'),('HC','BELE','black birch'),('PC','PIRE','red pine')]:
    s=f[(f.treat==tr)&(f.species==sp)].sort_values('year'); ax[1].plot(s.year,s.av_n,'o-',label=lab)
ax[1].set_xlabel('Year'); ax[1].set_ylabel('Foliar N (% dry mass)'); ax[1].set_title('Chronic N experiment control plots'); ax[1].legend(fontsize=8)
fig.text(0.01,0.01,'Data: hf069-04 (EMS tower biometric plots, tree means) and hf008-01 (control plots HC, PC)',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,1]); plt.savefig(OUT/"canopy_N_trends.png",dpi=120)
