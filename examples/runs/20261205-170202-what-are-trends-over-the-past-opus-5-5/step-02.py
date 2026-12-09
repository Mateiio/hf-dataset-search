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
s=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
print(s.Date.isna().sum())
s["D"]=pd.to_datetime(s.Date,errors="coerce")
for y in [2001,2007,2013,2020]:
    d=s[s.Year==y]
    print(y,len(d),"unique dates",d.Date.nunique(),"months",d.Month.value_counts().sort_index().to_dict())
    print(d.head(3)[["Date","Year","doy","Month","plot2c","avg.cont"]].to_string())
dup=s[s.duplicated("Date",keep=False)].sort_values("Date")
print(dup.head(10)[["Date","Year","doy","Month","plot2c","plot4c","avg.cont"]].to_string())
print(s[s.Year==2020][["Date","doy","Month","plot2c"]].iloc[::20].to_string())
