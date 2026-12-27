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
d=pd.read_csv(DATA/"hf069"/"hf069-04-canopy-chem.csv")
print(pd.crosstab(d.species,d.year))
print(d.groupby('year').agg(n=('n_per','size'),plots=('plot','nunique'),N=('n_per','mean')).round(3))
f=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
print(pd.crosstab([f.treat,f.species],f.year))
