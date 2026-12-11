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
res=[]
for (t,s),g in d.groupby(['treat','species']):
    g=g.sort_values('year')
    if len(g)<8: continue
    x=g.year.values; y=g.av_n.values
    X=sm.add_constant(x); m=sm.OLS(y,X).fit(cov_type='HAC',cov_kwds={'maxlags':2})
    ts=stats.theilslopes(y,x); tau,p=stats.kendalltau(x,y)
    ci=m.conf_int()[1]
    res.append((t,s,len(g),x.min(),x.max(),round(y.mean(),2),round(m.params[1]*10,3),round(ci[0]*10,3),round(ci[1]*10,3),round(m.pvalues[1],3),round(ts[0]*10,3),round(tau,2),round(p,3)))
r=pd.DataFrame(res,columns=['treat','sp','nyrs','y0','y1','meanN','OLS_dec','lo','hi','p_OLS','TS_dec','tau','p_MK'])
print(r.to_string())
# Control-only, also 1988 vs later; and excluding 1988 (pretreatment/first year)
print("\nControls excluding 1988:")
for (t,s),g in d[d.treat.isin(['HC','PC'])&(d.year>1988)].groupby(['treat','species']):
    tau,p=stats.kendalltau(g.year,g.av_n); ts=stats.theilslopes(g.av_n,g.year)
    print(t,s,len(g),'TS %/dec',round(ts[0]*10,3),'tau',round(tau,2),'p',round(p,3))
# treatment effect: treated minus control, mean over years
print("\nMean %N by treat/species, and difference from control (matched years):")
for s,ctrl in [('ACRU','HC'),('BELE','HC'),('QUVE','HC'),('PIRE','PC')]:
    sub=d[d.species==s].pivot_table(index='year',columns='treat',values='av_n')
    for t in sub.columns:
        if t==ctrl: continue
        diff=(sub[t]-sub[ctrl]).dropna()
        print(s,t,'n yrs',len(diff),'mean diff %N',round(diff.mean(),3),'1988 diff',round(diff.get(1988,np.nan),3))
# figure
fig,axs=plt.subplots(1,4,figsize=(16,4),sharex=True)
cols={'HC':'k','PC':'k','HL':'tab:blue','PL':'tab:blue','HH':'tab:red','PH':'tab:red','HNS':'tab:green','PNS':'tab:green'}
lab={'C':'control','L':'low N','H':'high N','NS':'low N + S'}
for ax,s in zip(axs,['QUVE','ACRU','BELE','PIRE']):
    for t,g in d[d.species==s].groupby('treat'):
        g=g.sort_values('year'); ax.plot(g.year,g.av_n,'o-',color=cols[t],ms=3,lw=2 if t in('HC','PC') else 1,label=lab[t[1:]])
    ax.set_title({'QUVE':'Black/red oak (hardwood)','ACRU':'Red maple (hardwood)','BELE':'Black birch (hardwood)','PIRE':'Red pine (pine stand)'}[s])
    ax.set_xlabel('Year'); 
axs[0].set_ylabel('Foliar N (% dry mass)'); axs[0].legend(fontsize=8)
fig.suptitle('August foliar nitrogen, Chronic N Amendment plots, Prospect Hill, 1988-2011')
fig.text(0.01,0.01,'Data: Harvard Forest hf008-01 (NIRS %N, plot means)',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,0.95]); plt.savefig(OUT/'foliar_n.png',dpi=120)
