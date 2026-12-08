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
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"])
d=d.dropna(subset=["Date"])
d["Y"]=d.Date.dt.year; d["M"]=d.Date.dt.month
print("dup dates:",d.Date.duplicated().sum())
dd=d[d.Date.duplicated(keep=False)].sort_values("Date")
print(dd[["Date","Year","doy","Month","avg.cont","avg.heat"]].head(12).to_string())
print(d[d.Y>=2013].groupby("M").size())
print(d[(d.Y>=2001)&(d.Y<=2012)].groupby("M").size())
print(d[d.Year!=d.Y][["Date","Year","doy"]].head())
