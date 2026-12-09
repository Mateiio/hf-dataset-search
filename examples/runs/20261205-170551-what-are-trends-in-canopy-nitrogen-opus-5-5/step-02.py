# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import stats
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
print("n samples per row summary (control):"); print(d[d.treat.isin(['HC','PC'])].groupby('species').n.describe())
res=[]
for (t,s),g in d.groupby(['treat','species']):
    g=g.dropna(subset=['av_n'])
    r=stats.linregress(g.year,g.av_n); tau=stats.kendalltau(g.year,g.av_n)
    res.append([t,s,len(g),g.year.min(),g.year.max(),r.slope*10,r.stderr*10,r.pvalue,tau.pvalue,g.av_n.mean()])
R=pd.DataFrame(res,columns=['treat','sp','nyr','y0','y1','slope_per_decade','se','p','kendall_p','mean'])
print(R.round(4).to_string())
# control trends from 1988 and also excluding 1988
for t,s in [('HC','ACRU'),('HC','BELE'),('HC','QUVE'),('PC','PIRE')]:
    g=d[(d.treat==t)&(d.species==s)&(d.year>1988)]
    r=stats.linregress(g.year,g.av_n); print(t,s,'excl1988 slope/decade',round(r.slope*10,3),'p',round(r.pvalue,3))
# treatment effect: fertilized minus control by year, trend
ctrl=d[d.treat.isin(['HC','PC'])][['year','species','av_n']].rename(columns={'av_n':'c'})
m=d.merge(ctrl,on=['year','species']); m=m[~m.treat.isin(['HC','PC'])]; m['diff']=m.av_n-m.c
print("\nMean fertilized minus control %N, by period")
m['period']=pd.cut(m.year,[1987,1988,1995,2011],labels=['1988','1989-1995','1996-2011'])
print(m.pivot_table(index=['treat','species'],columns='period',values='diff',aggfunc='mean',observed=False).round(3))
# early vs late trend of difference
for (t,s),g in m.groupby(['treat','species']):
    r=stats.linregress(g.year,g['diff']); print(t,s,'diff slope/decade',round(r.slope*10,3),'p',round(r.pvalue,3),'n',len(g))
# figure
fig,ax=plt.subplots(2,2,figsize=(11,8),sharex=True)
names={'ACRU':'Red maple','BELE':'Black birch','QUVE':'Black/red oak','PIRE':'Red pine'}
lab={'C':'Control','L':'Low N (5 g N/m²/yr)','H':'High N (15 g N/m²/yr)','NS':'Low N + S'}
cols={'C':'k','L':'tab:blue','H':'tab:red','NS':'tab:green'}
for a,s in zip(ax.flat,['QUVE','ACRU','BELE','PIRE']):
    for t,g in d[d.species==s].groupby('treat'):
        k=t[1:]; g=g.sort_values('year')
        a.errorbar(g.year,g.av_n,yerr=g.sd_n,marker='o',ms=4,lw=2 if k=='C' else 1,color=cols[k],label=lab[k],capsize=2)
        if k=='C':
            r=stats.linregress(g.year,g.av_n); a.plot(g.year,r.intercept+r.slope*g.year,'k--',lw=1)
    a.set_title(f"{names[s]} ({'pine stand' if s=='PIRE' else 'hardwood stand'})"); a.set_ylabel('Foliar N (% dry mass)')
ax[0,0].legend(fontsize=8); ax[1,0].set_xlabel('Year'); ax[1,1].set_xlabel('Year')
fig.suptitle('Canopy foliar nitrogen, Chronic N Amendment Experiment, Harvard Forest 1988-2011\n(dashed = linear trend in control plot; bars = SD among composite samples)')
fig.text(0.01,0.005,'Data: Harvard Forest dataset hf008 (table hf008-01-foliage)',fontsize=8)
plt.tight_layout(rect=[0,0.02,1,0.95]); plt.savefig(OUT/"foliar_n_trends.png",dpi=120)
