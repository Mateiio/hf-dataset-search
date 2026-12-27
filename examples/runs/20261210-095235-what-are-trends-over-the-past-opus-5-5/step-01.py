# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d['Date']=pd.to_datetime(d['Date'])
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
dc=[c for c in d.columns if c.endswith('d') and c.startswith('plot')]
print(ctrl,dc)
g=d.groupby('Year')
cov=pd.DataFrame({'rows':g.size(),'months':g['Month'].nunique(),'avgcont_n':g['avg.cont'].count()})
for c in ctrl: cov[c]=g[c].count()
print(cov.to_string())
print((d['Date'].dt.year!=d['Year']).sum(),'year mismatch')
print(d[ctrl].describe().T)
