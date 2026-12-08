# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
m=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv")
print(m.loc[m["f.s10t"].notna(),["date","s10t","f.s10t"]].to_string())
m["Y"]=m.date.str[:4].astype(int)
m=m[m.Y<=2025]
ok=m.dropna(subset=["s10t"])
ok=ok[~ok["f.s10t"].isin(["M"])]
g=ok.groupby("Y")["s10t"].agg(["mean","count"])
print(g.round(2).to_string())
