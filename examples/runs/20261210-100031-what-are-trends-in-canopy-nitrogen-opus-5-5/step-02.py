# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
def fit(g):
    g=g.dropna().sort_values('year'); x=g.year.values; y=g.av_n.values
    X=sm.add_constant(x); m=sm.OLS(y,X).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    ci=m.conf_int()[1]
    ts=stats.theilslopes(y,x); tau,p=stats.kendalltau(x,y)
    return dict(n=len(x),y0=x.min(),y1=x.max(),ols_dec=m.params[1]*10,lo=ci[0]*10,hi=ci[1]*10,p_ols=m.pvalues[1],ts_dec=ts[0]*10,mk_p=p,mean=y.mean())
rows=[]
for (t,s),g in d.groupby(['treat','species']):
    r=fit(g[['year','av_n']]); r.update(treat=t,species=s); rows.append(r)
R=pd.DataFrame(rows).set_index(['treat','species'])
pd.set_option('display.width',200)
print("Trends in foliar %N, all years (units: %N per decade)")
print(R.round(3).to_string())
# Control plots excluding 1988 and with 1989 onward
rows=[]
for (t,s),g in d[(d.year>=1989)&d.treat.isin(['HC','PC'])].groupby(['treat','species']):
    r=fit(g[['year','av_n']]); r.update(treat=t,species=s); rows.append(r)
print("\nControls 1989 onward"); print(pd.DataFrame(rows).set_index(['treat','species']).round(3).to_string())
# control hardwood canopy mean (species with data each year: ACRU,QUVE)
hc=d[(d.treat=='HC')&d.species.isin(['ACRU','QUVE'])].pivot(index='year',columns='species',values='av_n').dropna()
hcm=hc.mean(axis=1).reset_index(); hcm.columns=['year','av_n']
r=fit(hcm); print("\nHC ACRU+QUVE mean:",{k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items()})
# treatment effect: mean diff vs control by period
d['stand']=d.treat.str[0]; d['level']=d.treat.str[1:]
for per,(a,b) in {'1988':(1988,1988),'1989-1999':(1989,1999),'2002-2011':(2002,2011)}.items():
    s=d[(d.year>=a)&(d.year<=b)].groupby(['species','level']).av_n.mean().unstack()
    print("\nmean %N",per); print(s.round(2))
# figure
fig,axs=plt.subplots(1,4,figsize=(16,4.5),sharex=True)
cols={'C':'k','L':'tab:blue','NS':'tab:green','H':'tab:red'}
names={'ACRU':'Red maple','BELE':'Black birch','QUVE':'Black/red oak','PIRE':'Red pine'}
for ax,sp in zip(axs,['QUVE','ACRU','BELE','PIRE']):
    for lv,c in cols.items():
        g=d[(d.species==sp)&(d.level==lv)].sort_values('year')
        lab={'C':'Control','L':'Low N','NS':'Low N+S','H':'High N'}[lv]
        ax.plot(g.year,g.av_n,'o-',color=c,ms=4,lw=1.5 if lv=='C' else 0.9,label=lab)
    ax.set_title(names[sp]+(' (pine stand)' if sp=='PIRE' else ' (hardwood stand)'))
    ax.set_xlabel('Year'); ax.grid(alpha=.3)
axs[0].set_ylabel('Foliar N (% dry mass)'); axs[0].legend(fontsize=8)
fig.suptitle('Canopy foliar nitrogen, Chronic N Amendment plots, Harvard Forest 1988-2011')
fig.text(0.01,0.01,'Data: Harvard Forest hf008 (hf008-01-foliage.csv); August foliage, NIR %N, plot means',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,0.95]); plt.savefig(OUT/'foliarN_trends.png',dpi=130)
