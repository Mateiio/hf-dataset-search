# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----

import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
d['trt']=d.treat.str[1:]
print(d[d.species=='PIRE'].pivot_table(index='year',columns='trt',values='av_n').round(2).to_string())
# treatment minus control, early vs late
for s in ['QUVE','ACRU','BELE','PIRE']:
    p=d[d.species==s].pivot_table(index='year',columns='trt',values='av_n')
    for t in ['L','H','NS']:
        if t in p:
            diff=(p[t]-p['C']).dropna()
            print(s,t,'diff 1988-90 mean',round(diff.loc[1988:1990].mean(),2),'| max diff',round(diff.max(),2),'in',diff.idxmax(),'| last diff',round(diff.iloc[-1],2),'in',diff.index[-1])
fig,ax=plt.subplots(2,2,figsize=(11,8),sharex=True)
names={'QUVE':'Black/red oak (hardwood stand)','ACRU':'Red maple (hardwood stand)','BELE':'Black birch (hardwood stand)','PIRE':'Red pine (pine stand)'}
lab={'C':'Control','L':'Low N (5 g N/m²/yr)','NS':'Low N + S','H':'High N (15 g N/m²/yr)'}
col={'C':'k','L':'tab:blue','NS':'tab:green','H':'tab:red'}
for a,s in zip(ax.flat,names):
    for t in ['C','L','NS','H']:
        g=d[(d.species==s)&(d.trt==t)].groupby('year').av_n.mean()
        a.plot(g.index,g.values,'o-',color=col[t],label=lab[t],ms=4)
    a.set_title(names[s]); a.set_ylabel('Foliar N (% dry mass)'); a.grid(alpha=.3)
ax[0,0].legend(fontsize=8)
for a in ax[1]: a.set_xlabel('Year')
fig.suptitle('Canopy foliar nitrogen, Chronic N Amendment plots, Harvard Forest 1988-2011')
fig.text(0.01,0.005,'Data: Harvard Forest dataset hf008 (table hf008-01-foliage), August samples, NIRS %N; N additions began 1988',fontsize=8)
plt.tight_layout(rect=[0,0.02,1,0.97]); plt.savefig(OUT/'foliar_n.png',dpi=120)
