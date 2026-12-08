# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d=d.dropna(subset=['doy'])
d['dt']=pd.to_datetime(d.Year.astype(int).astype(str),format='%Y')+pd.to_timedelta(d.doy-1,unit='D')
print('dup after doy rebuild',d.dt.duplicated().sum())
d=d.drop_duplicates('dt')
print(d.groupby('Year').size().to_string())
cc=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
m=d.groupby(d.dt.dt.to_period('M'))[cc+['avg.cont']].mean()
print(m['avg.cont'].round(1).to_string())
