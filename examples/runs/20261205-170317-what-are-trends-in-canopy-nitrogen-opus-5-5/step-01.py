# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
print(d.pivot_table(index='year',columns=['treat'],values='av_n',aggfunc='count').fillna(0).astype(int))
print(d[d.n<2])
rows=[]
for (t,s),g in d.groupby(['treat','species']):
    g=g.sort_values('year')
    if len(g)>=4:
        r=stats.linregress(g.year,g.av_n)
        rows.append((t,s,len(g),g.year.min(),g.year.max(),round(g.av_n.iloc[0],2),round(g.av_n.iloc[-1],2),round(r.slope*10,3),round(r.stderr*10,3),round(r.pvalue,4)))
print(pd.DataFrame(rows,columns=['treat','sp','nyrs','y0','y1','first','last','slope_per_decade','se','p']).to_string())
