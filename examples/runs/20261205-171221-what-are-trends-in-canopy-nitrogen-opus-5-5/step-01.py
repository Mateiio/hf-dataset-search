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
print(d.groupby(['species','treat']).year.agg(['count','min','max']))
print(sorted(d.year.unique()))
print(d.pivot_table(index='year',columns=['species','treat'],values='av_n').round(2).to_string())
