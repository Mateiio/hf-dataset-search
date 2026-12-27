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
def trend(s):
    s=s.dropna(); x=s.index.values.astype(float); y=s.values
    X=sm.add_constant(x); m=sm.OLS(y,X).fit(cov_type='HAC',cov_kwds={'maxlags':2})
    ts=stats.theilslopes(y,x); tau,p=stats.kendalltau(x,y)
    return len(y),int(x.min()),int(x.max()),m.params[1]*10,m.conf_int()[1]*10,m.pvalues[1],ts[0]*10,p
print("plot species n first last OLS/dec CI95 p_ols TheilSen/dec MK_p")
res={}
for (t,sp),g in d.groupby(['treat','species']):
    s=g.set_index('year')['av_n'].sort_index()
    r=trend(s); res[(t,sp)]=r
    print(t,sp,r[0],r[1],r[2],round(r[3],3),np.round(r[4],3),round(r[5],3),round(r[6],3),round(r[7],3))
# controls: mean across all years
c=d[d.treat.isin(['HC','PC'])]
print("\nControl mean %N by species:",c.groupby('species').av_n.agg(['mean','count']).round(2).to_dict())
# control 1988-1999 vs 2000-2011
c=c.assign(per=np.where(c.year<=1999,'1988-1999','2002-2011'))
print(c.groupby(['species','per']).av_n.agg(['mean','count']).round(2))
# treatment effect: difference treated - control per year, species
print("\nMean %N by treatment and species, all years:")
print(d.pivot_table(index='species',columns='treat',values='av_n',aggfunc='mean').round(2))
# hardwood control canopy mean (equal weight species) where all 3 present? use oak+maple
hc=d[d.treat=='HC'].pivot(index='year',columns='species',values='av_n')
hm=hc[['ACRU','QUVE']].dropna().mean(axis=1)
r=trend(hm); print("\nHC ACRU+QUVE mean: n,first,last,OLS/dec,CI,p,TS/dec,MKp",r[0],r[1],r[2],round(r[3],3),np.round(r[4],3),round(r[5],3),round(r[6],3),round(r[7],3))
# figure
fig,axes=plt.subplots(1,2,figsize=(12,4.5),sharey=False)
cols={'C':'k','L':'tab:blue','NS':'tab:green','H':'tab:red'}
names={'C':'Control','L':'Low N','NS':'Low N+S','H':'High N'}
for ax,stand,sps in [(axes[0],'H',['QUVE','ACRU','BELE']),(axes[1],'P',['PIRE'])]:
    mk={'QUVE':'o','ACRU':'s','BELE':'^','PIRE':'o'}
    for tr in ['C','L','NS','H']:
        for sp in sps:
            g=d[(d.treat==stand+tr)&(d.species==sp)].sort_values('year')
            ax.plot(g.year,g.av_n,marker=mk[sp],color=cols[tr],lw=2 if tr=='C' else 1,alpha=1 if tr=='C' else .6,
                    label=f"{names[tr]} {sp}")
    ax.set_xlabel('Year'); ax.set_ylabel('Foliar N (% dry mass)')
    ax.set_title('Hardwood stand' if stand=='H' else 'Red pine stand')
    ax.legend(fontsize=6,ncol=2)
fig.suptitle('Foliar nitrogen, Chronic N Amendment plots, Harvard Forest (August samples)')
fig.text(0.01,0.01,'Data: hf008-01-foliage (NIRS %N). Fertilization began 1988.',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,0.95]); plt.savefig(OUT/'foliar_n.png',dpi=120)
