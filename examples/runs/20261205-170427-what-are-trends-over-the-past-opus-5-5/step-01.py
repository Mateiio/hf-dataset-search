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
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"])
d=d.dropna(subset=["Date"])
ctrl=[c for c in d.columns if c.endswith("c") and c.startswith("plot")]
dcon=[c for c in d.columns if c.endswith("d") and c.startswith("plot")]
heat=[c for c in d.columns if c.endswith("h") and c.startswith("plot")]
d["Y"]=d.Date.dt.year; d["M"]=d.Date.dt.month
# coverage per year
cov=d.groupby("Y").agg(n=("Date","size"),cont=("avg.cont",lambda x:x.notna().sum()),dcon=("avg.dcon",lambda x:x.notna().sum()))
cov["ctrlplots_mean_n"]=d.groupby("Y")[ctrl].apply(lambda g:g.notna().sum().mean()).round(0)
print(cov.to_string())
# check avg.cont matches mean of control plots
print("diff avg.cont vs mean plots:", (d["avg.cont"]-d[ctrl].mean(axis=1)).abs().describe())
# heat minus control by year
d["dT"]=d["avg.heat"]-d["avg.cont"]
print(d.groupby("Y")["dT"].mean().round(2).to_string())
