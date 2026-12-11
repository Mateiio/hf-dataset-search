# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
import statsmodels.api as sm
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
print(d[d.treat.isin(['HC','PC'])].pivot_table(index='year',columns=['treat','species'],values='av_n'))
print(d[d.treat.isin(['HC','PC'])].pivot_table(index='year',columns=['treat','species'],values='n'))
rows=[]
for (t,s),g in d.groupby(['treat','species']):
    g=g.sort_values('year')
    x=g.year.values; y=g.av_n.values
    X=sm.add_constant(x); m=sm.OLS(y,X).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    ts=stats.theilslopes(y,x); tau,p=stats.kendalltau(x,y)
    rows.append(dict(treat=t,species=s,yrs=f"{x.min()}-{x.max()}",nyr=len(x),
       ols_dec=m.params[1]*10,lo=m.conf_int()[1][0]*10,hi=m.conf_int()[1][1]*10,p_ols=m.pvalues[1],
       ts_dec=ts[0]*10,tau=tau,p_mk=p,first3=y[:3].mean(),last3=y[-3:].mean()))
r=pd.DataFrame(rows); pd.set_option('display.width',250)
print(r.round(3).to_string())
# also 1988-1999 annual-only window for controls
for (t,s),g in d[d.treat.isin(['HC','PC'])&(d.year<=1999)].groupby(['treat','species']):
    tau,p=stats.kendalltau(g.year,g.av_n); ts=stats.theilslopes(g.av_n,g.year)
    print('1988-1999',t,s,'TS %/dec',round(ts[0]*10,3),'tau',round(tau,2),'p',round(p,3))
fig,axs=plt.subplots(1,4,figsize=(16,4.5),sharey=False)
cols={'C':'k','L':'tab:blue','NS':'tab:green','H':'tab:red'}
names={'C':'control','L':'low N','NS':'low N + S','H':'high N'}
for ax,(stand,sp,title) in zip(axs,[('P','PIRE','Red pine (pine stand)'),('H','QUVE','Oak (hardwood stand)'),('H','ACRU','Red maple (hardwood stand)'),('H','BELE','Black birch (hardwood stand)')]):
    for k in ['C','L','NS','H']:
        g=d[(d.treat==stand+k)&(d.species==sp)].sort_values('year')
        ax.plot(g.year,g.av_n,'o-',color=cols[k],lw=2 if k=='C' else 1,ms=4,label=names[k])
    ax.set_title(title); ax.set_xlabel('Year'); ax.set_ylabel('Foliar N (% dry mass)')
axs[0].legend()
fig.suptitle('Foliar (canopy) nitrogen, Chronic N Amendment plots, Prospect Hill, 1988-2011')
fig.text(0.01,0.01,'Data: Harvard Forest hf008-01 (NIRS, August sampling)',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,0.95]); plt.savefig(OUT/"foliar_N_trends.png",dpi=120)
