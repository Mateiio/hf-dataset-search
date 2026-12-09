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
print("n samples per row summary:", d.n.describe().round(1).to_dict())
rows=[]
for (t,s),g in d.groupby(['treat','species']):
    g=g.sort_values('year')
    r=stats.linregress(g.year,g.av_n)
    tau=stats.kendalltau(g.year,g.av_n)
    rows.append([t,s,g.year.min(),g.year.max(),len(g),round(r.slope*10,3),round(r.stderr*10,3),round(r.pvalue,4),round(tau.statistic,2),round(tau.pvalue,4)])
res=pd.DataFrame(rows,columns=['treat','sp','y0','y1','nyrs','slope_per_decade','se','p','tau','tau_p'])
print(res.to_string())
# Control plots post-1990 (exclude initial years) for robustness
print("\nControl trends 1990 onward:")
for (t,s),g in d[d.treat.isin(['HC','PC'])&(d.year>=1990)].groupby(['treat','species']):
    r=stats.linregress(g.year,g.av_n); print(t,s,len(g),round(r.slope*10,3),round(r.stderr*10,3),round(r.pvalue,3))
# Mean %N by treatment and period
d['period']=pd.cut(d.year,[1987,1988,1998,2011],labels=['1988','1989-1998','1999-2011'])
print(d.pivot_table(index=['species','treat'],columns='period',values='av_n',aggfunc='mean',observed=False).round(2).to_string())
# Treatment minus control difference over time (oak, pine)
for s,tc in [('QUVE','HC'),('PIRE','PC'),('ACRU','HC')]:
    p=d[d.species==s].pivot_table(index='year',columns='treat',values='av_n')
    for t in p.columns:
        if t==tc: continue
        diff=(p[t]-p[tc]).dropna()
        r=stats.linregress(diff.index,diff.values)
        print(f"{s} {t}-{tc}: mean diff {diff.mean():.2f} %N, years {len(diff)}, slope {r.slope*10:.3f}/decade p={r.pvalue:.3f}")
