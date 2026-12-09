# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv")
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
print(s14['df.status'].value_counts()); print(s19['df.status'].value_counts())
print(s14[['gx','gy','dbh']].describe())
print("hf453 tags in s19:", m.StemTag.isin(s19['stem.tag']).mean(), "in s14:", m.StemTag.isin(s14['stem.tag']).mean())
print(m.FAD.str.split(';').explode().value_counts().head(25))
print(m.Notes.dropna().sample(20,random_state=1).tolist())
# dead status in 2021 among trees alive in 2019
d=m.pivot(index='StemTag',columns='year',values='status')
print(d.head())
print(pd.crosstab(d[2021],d[2024]))
