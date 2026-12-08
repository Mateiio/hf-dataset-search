# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
print(d[d.species=='PIRE'].pivot(index='year',columns='treat',values='av_n'))
print(d[d.species=='QUVE'].pivot(index='year',columns='treat',values='av_n'))
# treatment minus control difference, early (1988-1990) vs late (2002+)
for sp in ['QUVE','PIRE','ACRU','BELE']:
    p=d[d.species==sp].pivot(index='year',columns='treat',values='av_n')
    for per,(a,b) in {'1988-1990':(1988,1990),'1995-1999':(1995,1999),'2002-2011':(2002,2011)}.items():
        s=p.loc[a:b].mean().round(2)
        print(sp,per,dict(s))
names={'QUVE':'Black/red oak','ACRU':'Red maple','BELE':'Black birch','PIRE':'Red pine'}
cols={'C':'k','L':'tab:blue','NS':'tab:green','H':'tab:red'}
fig,ax=plt.subplots(2,2,figsize=(11,8),sharex=True)
for a,sp in zip(ax.flat,['QUVE','ACRU','BELE','PIRE']):
    g=d[d.species==sp]
    for t,gg in g.groupby('treat'):
        k=t[1:]; gg=gg.sort_values('year')
        a.errorbar(gg.year,gg.av_n,yerr=gg.sd_n,marker='o',ms=4,capsize=2,color=cols[k],label={'C':'Control','L':'Low N (5 g N/m²/yr)','NS':'Low N + S','H':'High N (15 g N/m²/yr)'}[k])
    a.set_title(names[sp]+(' (pine stand)' if sp=='PIRE' else ' (hardwood stand)'))
    a.set_ylabel('Foliar N (% dry mass)')
ax[1,0].set_xlabel('Year'); ax[1,1].set_xlabel('Year')
ax[0,0].legend(fontsize=8)
fig.suptitle('Canopy foliar N, Chronic N Amendment plots, Harvard Forest 1988-2011')
fig.text(0.01,0.005,'Data: HF008-01 (August foliage, NIRS %N; mean ± SD of composite samples)',fontsize=8)
plt.tight_layout(rect=[0,0.02,1,0.97]); plt.savefig(OUT/'foliar_n.png',dpi=120)
