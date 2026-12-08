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
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"])
print(d[d.Date.duplicated(keep=False)].head(6)[['Date','Year','doy','plot2c','avg.cont']])
print('dup dates',d.Date.duplicated().sum())
print(d[d.Year==2015].groupby('Month').size().to_string())
print(d[(d.Year==2002)&(d.Month==7)].head(6)[['Date','doy','plot2c','plot4c','avg.cont']])
d2=d.drop_duplicates('Date')
m=d2.groupby(d2.Date.dt.to_period('M'))['avg.cont'].mean()
fig,ax=plt.subplots(figsize=(12,4)); ax.plot(m.index.to_timestamp(),m.values); plt.savefig(OUT/'raw.png')
print(m['2000-01':'2009-12'].round(1).values.reshape(-1,12))
