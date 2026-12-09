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
import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
lab={'C':'Control','L':'Low N','H':'High N','NS':'Low N+S'}
d['trt']=d.treat.str[1:].map(lab)
rows=[]
for (sp,t),g in d.groupby(['species','trt']):
    g=g.sort_values('year')
    r=stats.linregress(g.year,g.av_n)
    tau=stats.kendalltau(g.year,g.av_n)
    rows.append([sp,t,len(g),g.year.min(),g.year.max(),r.slope*10,r.stderr*10,r.pvalue,tau.pvalue,g.av_n.mean()])
res=pd.DataFrame(rows,columns=['sp','trt','nyrs','y0','y1','slope_per_decade','se','p','MK_p','mean'])
print(res.round(4).to_string())
# piecewise for fertilized: 1988-1999 vs 2000+
print("\nEarly (1988-1999) vs late (>=2002) trends:")
for (sp,t),g in d.groupby(['species','trt']):
    for lab2,gg in [('1988-1999',g[g.year<=1999]),('2002+',g[g.year>=2002])]:
        if len(gg)>=4:
            r=stats.linregress(gg.year,gg.av_n); print(sp,t,lab2,len(gg),round(r.slope*10,3),round(r.pvalue,4))
# treatment effect: diff vs control, mean over years
c=d[d.trt=='Control'][['year','species','av_n']].rename(columns={'av_n':'ctl'})
m=d.merge(c,on=['year','species'])
m['diff']=m.av_n-m.ctl
print(m[m.trt!='Control'].groupby(['species','trt'])['diff'].agg(['mean','count']).round(3))
# figure
fig,axs=plt.subplots(1,4,figsize=(16,4.2),sharex=True)
names={'ACRU':'Red maple','BELE':'Black birch','QUVE':'Black/red oak','PIRE':'Red pine'}
cols={'Control':'k','Low N':'tab:blue','Low N+S':'tab:green','High N':'tab:red'}
for ax,sp in zip(axs,['QUVE','ACRU','BELE','PIRE']):
    for t in ['Control','Low N','Low N+S','High N']:
        g=d[(d.species==sp)&(d.trt==t)].sort_values('year')
        ax.errorbar(g.year,g.av_n,yerr=g.sd_n,marker='o',ms=3,lw=1,capsize=0,color=cols[t],label=t,alpha=.85)
        if t=='Control' and len(g)>3:
            r=stats.linregress(g.year,g.av_n); xx=np.array([g.year.min(),g.year.max()])
            ax.plot(xx,r.intercept+r.slope*xx,'k--',lw=1.5)
    ax.set_title(names[sp]); ax.set_xlabel('Year'); ax.grid(alpha=.3)
axs[0].set_ylabel('Canopy foliar nitrogen (% dry mass)')
axs[0].legend(fontsize=8)
fig.suptitle('Foliar N in the Chronic Nitrogen Amendment plots, Harvard Forest, 1988-2011 (dashed = linear trend, control plot)')
fig.text(0.01,0.005,'Data: HF008 (hf008-01-foliage.csv), August foliage, NIRS; bars = SD among composite samples',fontsize=8)
plt.tight_layout(rect=[0,0.03,1,0.95]); plt.savefig(OUT/"foliar_n_trends.png",dpi=130)
