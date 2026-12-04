# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----
import pandas as pd, numpy as np
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv",encoding='latin-1')
print(pd.crosstab(m.year,m.status))
print(m.groupby('CP').size())
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
print(s19['df.status'].value_counts())
tags=set(m.StemTag)
print('hf453 tags',len(tags),'in s14',len(tags&set(s14['stem.tag'])),'in s19 with xy',len(tags&set(s19.dropna(subset=['gx'])['stem.tag'])), 'in either', len(tags&(set(s14['stem.tag'])|set(s19.dropna(subset=['gx'])['stem.tag']))))
d=s19.drop_duplicates('stem.tag').set_index('stem.tag')['dbh']
x=m[m.year==2021].copy(); x['dbh']=x.StemTag.map(d)
print(x.groupby('CP').dbh.describe())
print(m.FAD.str.split(';').explode().value_counts().head(25))
print(m.Notes.dropna().sample(15,random_state=1).tolist())
