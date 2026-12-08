# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
ph=d[d.treat=='PH'].sort_values('year')
pk=ph.loc[ph.av_n.idxmax()]; print("Pine high-N peak:",pk.year,pk.av_n)
g=ph[ph.year>=1996]; r=stats.linregress(g.year,g.av_n); print("PH 1996-2010 slope per decade",round(r.slope*10,3),"se",round(r.stderr*10,3),"p",round(r.pvalue,4),"n",len(g))
g=ph[ph.year<=1996]; r=stats.linregress(g.year,g.av_n); print("PH 1988-1996 slope per decade",round(r.slope*10,3),"p",round(r.pvalue,4),"n",len(g))
print("PH 2010 value", ph[ph.year==2010].av_n.values)
fig,ax=plt.subplots(1,3,figsize=(15,4.8),sharey=False)
lab={'C':'Control','L':'Low N (5 g N/m2/yr)','H':'High N (15 g N/m2/yr)','NS':'Low N + S'}
col={'C':'k','L':'tab:blue','H':'tab:red','NS':'tab:green'}
for a,(s,pre,title) in zip(ax,[('QUVE','H','Black/red oak (hardwood stand)'),('PIRE','P','Red pine (pine stand)'),('ACRU','H','Red maple (hardwood stand)')]):
    for k in ['C','L','NS','H']:
        g=d[(d.species==s)&(d.treat==pre+k)].sort_values('year')
        a.errorbar(g.year,g.av_n,yerr=g.sd_n,marker='o',ms=4,capsize=2,color=col[k],label=lab[k])
    a.set_title(title); a.set_xlabel('Year'); a.set_ylabel('Foliar N (% dry mass)'); a.grid(alpha=.3)
ax[0].legend(fontsize=8)
fig.suptitle('Canopy foliar nitrogen, Chronic N Amendment Experiment, Harvard Forest 1988-2011 (August samples, mean ± SD)')
fig.text(0.01,0.01,'Data: Harvard Forest dataset hf008 (hf008-01-foliage.csv); N additions began 1988',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,0.95]); plt.savefig(OUT/"foliar_n_trends.png",dpi=120)
