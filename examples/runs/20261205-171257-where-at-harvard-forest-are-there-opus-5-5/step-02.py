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
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv")
print(m.groupby('year').status.value_counts().unstack())
print(m.groupby('year').CP.value_counts().unstack())
print(s19['df.status'].value_counts())
print(m.Notes.dropna().sample(25,random_state=1).tolist())
print(m.FAD.dropna().str.split(';').explode().value_counts().head(25))
print('tags m',m.StemTag.nunique(),'overlap s19',len(set(m.StemTag)&set(s19['stem.tag'])),'overlap s14',len(set(m.StemTag)&set(s14['stem.tag'])))
# dbh in 2019 of tags in m
x=s19.set_index('stem.tag')
mm=m[m.year==2021].merge(s19[['stem.tag','dbh','gx','gy','df.status']],left_on='StemTag',right_on='stem.tag',how='left')
print(mm.dbh.describe()); print(mm['df.status'].value_counts(dropna=False)); print(mm.gx.isna().sum())
print(mm.groupby('CP').dbh.median())
