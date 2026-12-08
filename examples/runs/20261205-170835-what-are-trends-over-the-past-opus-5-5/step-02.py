# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"]).dropna(subset=["Date"])
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
d['ctrl']=d[ctrl].mean(axis=1)
dup=d[d.Date.duplicated(keep=False)].sort_values('Date')
print(dup[['Date','Year','doy','Month','ctrl','avg.heat']].head(12))
print(dup.Date.dt.year.value_counts().sort_index().to_dict())
tab=d.dropna(subset=['ctrl']).groupby([d.Date.dt.year,d.Date.dt.month])['ctrl'].count().unstack()
print(tab.fillna(0).astype(int))
