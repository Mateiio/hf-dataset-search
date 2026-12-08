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
s=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv",parse_dates=["Date"])
s=s.dropna(subset=["Date"])
ctrl=[c for c in s.columns if c.endswith("c") and c.startswith("plot")]
print(ctrl)
s["ctrl"]=s[ctrl].mean(axis=1,skipna=True)
s["nctrl"]=s[ctrl].notna().sum(axis=1)
print("days by n control plots:",s.nctrl.value_counts().sort_index().to_dict())
print("corr ctrl vs avg.cont", s[["ctrl","avg.cont"]].corr().iloc[0,1])
s["ym"]=s.Date.dt.to_period("M")
m=s.groupby("ym").agg(t=("ctrl","mean"),n=("ctrl","count"))
m=m[m.n>=20]
m["y"]=m.index.year; m["mo"]=m.index.month
cnt=m.groupby("y").size()
print("months with >=20 days per year:",cnt.to_dict())
# per-year days
print(s.groupby(s.Date.dt.year).ctrl.count().to_dict())
# per plot annual means to check sensor drift
pm=s.groupby(s.Date.dt.year)[ctrl].mean().round(2)
print(pm)
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=["date"])
print(f[["date","s10t","f.s10t"]].head(40).to_string())
print(f.groupby(f.date.dt.year).s10t.agg(["count","mean","min","max"]))
