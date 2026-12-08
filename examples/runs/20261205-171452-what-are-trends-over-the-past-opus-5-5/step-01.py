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
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"])
d=d.dropna(subset=["Date"])
d['ym']=d.Date.dt.to_period('M')
ctrl=[c for c in d.columns if c.endswith('c') and c.startswith('plot')]
dist=[c for c in d.columns if c.endswith('d') and c.startswith('plot')]
d['ctrl']=d[ctrl].mean(axis=1, skipna=True)  # mean of available control plots
d['nctrl']=d[ctrl].notna().sum(axis=1)
d.loc[d.nctrl<3,'ctrl']=np.nan
print(d.groupby('Year').agg(n=('ctrl','count'),mean=('ctrl','mean'),nplots=('nctrl','mean')).round(2).to_string())
# daily range check
print(d[ctrl].describe().round(2))
