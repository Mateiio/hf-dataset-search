# Step 4 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import stats
s=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=["Year","doy"])
s["D"]=pd.to_datetime(s.Year.astype(int).astype(str)+"-01-01")+pd.to_timedelta(s.doy-1,unit="D")
s=s.drop_duplicates("D")
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
s["ctrl"]=s[ctrl].mean(axis=1); s.loc[s[ctrl].notna().sum(axis=1)<4,"ctrl"]=np.nan
m=s.groupby([s.D.dt.year.rename("y"),s.D.dt.month.rename("m")]).ctrl.count().unstack()
print(m.loc[1999:2012])
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=["date"])
x=pd.merge(s[["D","ctrl"]],f[["date","s10t"]],left_on="D",right_on="date").dropna()
x["diff"]=x.ctrl-x.s10t
mm=x.groupby([x.D.dt.year.rename("y"),x.D.dt.month.rename("m")])["diff"].mean()
# July-only difference by year, to check step changes
print("control minus Fisher, monthly mean difference, by year (Jan, Apr, Jul, Oct):")
print(mm.unstack()[[1,4,7,10]].round(2))
r=stats.linregress(x.D.dt.year+x.D.dt.dayofyear/365, x["diff"])
print(f"trend in daily (control - Fisher) difference 2001-2023: {r.slope*10:.3f} C/decade p={r.pvalue:.3g}")
