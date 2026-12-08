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
matplotlib.use("Agg"); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
bins=pd.cut(d.year,[1987,1990,1999,2011],labels=['1988-90','1991-99','2002-11'])
d['per']=bins
t=d.pivot_table(index=['species','treat'],columns='per',values='av_n',aggfunc='mean',observed=False).round(2)
print(t)
print(d[(d.species=='PIRE')].pivot_table(index='year',columns='treat',values='av_n').round(2))
fig,ax=plt.subplots(1,3,figsize=(14,4.5),sharey=True)
cols={'C':'k','L':'tab:blue','NS':'tab:green','H':'tab:red'}
lab={'C':'Control','L':'Low N (5 g N/m2/yr)','NS':'Low N + S','H':'High N (15 g N/m2/yr)'}
for a,(sp,site,name) in zip(ax,[('QUVE','H','Black/red oak (hardwood stand)'),('ACRU','H','Red maple (hardwood stand)'),('PIRE','P','Red pine (pine stand)')]):
    for k in ['C','L','NS','H']:
        g=d[(d.species==sp)&(d.treat==site+k)].sort_values('year')
        a.errorbar(g.year,g.av_n,yerr=g.sd_n,marker='o',ms=4,capsize=2,color=cols[k],label=lab[k])
    a.set_title(name); a.set_xlabel('Year'); a.grid(alpha=.3)
ax[0].set_ylabel('Foliar nitrogen (% of dry mass)')
ax[0].legend(fontsize=8)
fig.suptitle('Canopy foliar N, Chronic Nitrogen Amendment Experiment, Prospect Hill, 1988-2011')
fig.text(0.01,0.01,'Data: Harvard Forest hf008-01 (plot means +/- SD, NIR spectroscopy)',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,0.95]); plt.savefig(OUT/"foliarN_trends.png",dpi=120)
