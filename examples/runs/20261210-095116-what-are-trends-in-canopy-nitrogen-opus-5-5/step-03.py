# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
for t in ['PH','PC','HH','HC']:
    for s in d[d.treat==t].species.unique():
        g=d[(d.treat==t)&(d.species==s)]
        a=g[g.year.between(1994,1999)].av_n.mean(); b=g[g.year>=2008].av_n.mean()
        print(t,s,'mean 1994-99 %N',round(a,2),'mean 2008+ %N',round(b,2), 'n late',(g.year>=2008).sum())
