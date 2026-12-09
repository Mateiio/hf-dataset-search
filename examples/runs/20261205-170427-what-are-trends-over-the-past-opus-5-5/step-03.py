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
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
print(d.Date.iloc[[0,3480,3497,7795,8160,11000,11814]].tolist())
print(d[["Date","Year","doy","Month"]].iloc[3490:3505].to_string())
print(d[["Date","Year","doy","Month"]].iloc[7790:7800].to_string())
print("doy NA rows:",d[d.doy.isna()][["Date","Year","Month"]])
# reconstruct
d2=d.dropna(subset=["doy"]).copy()
d2["D"]=pd.to_datetime(d2.Year.astype(int).astype(str)+"-"+d2.doy.astype(int).astype(str),format="%Y-%j")
print("dups after reconstruct:",d2.D.duplicated().sum(), " month mismatch:",(d2.D.dt.month!=d2.Month).sum())
print(d2.groupby("Year").size().to_string())
