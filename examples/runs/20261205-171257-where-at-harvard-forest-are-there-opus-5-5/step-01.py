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
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
s14=pd.read_csv(DATA/"hf253"/"hf253-04-trees-2014.csv")
print(m.status.value_counts()); print(m.groupby('year').status.value_counts().unstack())
print(m.CP.value_counts())
print(s19.df_status.value_counts() if 'df_status' in s19 else s19['df.status'].value_counts())
print(s14.columns.tolist()); print(s14['df.status'].value_counts())
print(m.Notes.dropna().sample(20,random_state=1).tolist())
# overlap tags
print('tags in m', m.StemTag.nunique(), 'in s19 alive with xy', s19[(s19.status=='A')&s19.gx.notna()]['stem.tag'].nunique(),
      'overlap', len(set(m.StemTag)&set(s19['stem.tag'])))
