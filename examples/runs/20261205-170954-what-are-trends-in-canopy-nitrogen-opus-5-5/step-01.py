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
print(d.groupby(['species'])['year'].agg(['min','max','nunique']))
for (t,s),g in d.groupby(['treat','species']):
    g=g.sort_values('year')
    if g.year.nunique()>=4:
        r=stats.linregress(g.year,g.av_n)
        print(f"{t:4s} {s}: years {g.year.min()}-{g.year.max()} n={len(g)} first={g.av_n.iloc[0]:.2f} last={g.av_n.iloc[-1]:.2f} mean={g.av_n.mean():.2f} slope={r.slope*10:.3f} %N/decade se={r.stderr*10:.3f} p={r.pvalue:.3g}")
