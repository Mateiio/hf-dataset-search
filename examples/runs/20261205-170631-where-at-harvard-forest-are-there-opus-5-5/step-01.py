# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv")
print(m.groupby(['year','status']).size().unstack())
print(m.groupby(['year','CP']).size().unstack())
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
print(s14.columns.tolist()); print(s14.df.status.value_counts() if 'df.status' in s14 else s14.status.value_counts())
print(s19['df.status'].value_counts())
print(s14[['gx','gy','dbh']].describe())
print("hf453 tags in s19:", m.StemTag.isin(s19['stem.tag']).mean(), "in s14:", m.StemTag.isin(s14['stem.tag']).mean())
print(m.FAD.str.split(';').explode().value_counts().head(25))
