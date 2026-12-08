# Step 4 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=["doy"])
d["D"]=pd.to_datetime(d.Year.astype(int).astype(str)+"-"+d.doy.astype(int).astype(str),format="%Y-%j")
d=d.drop_duplicates("D").set_index("D")
ctrl=[c for c in d.columns if c.startswith("plot") and c.endswith("c")]
dcon=[c for c in d.columns if c.startswith("plot") and c.endswith("d")]
d["unheated"]=d[ctrl+dcon].mean(axis=1)
def annual(s,mind=20):
    m=s.resample("MS").agg(["mean","count"])
    m.loc[m["count"]<mind,"mean"]=np.nan
    m["Y"]=m.index.year
    a=m.groupby("Y")["mean"].agg(["mean","count"])
    return a.loc[a["count"]==12,"mean"], m
def trend(a,y0,y1,label):
    a=a[(a.index>=y0)&(a.index<=y1)].dropna()
    X=sm.add_constant(a.index.values.astype(float))
    r=sm.OLS(a.values,X).fit()
    ts=stats.theilslopes(a.values,a.index.values)
    tau=stats.kendalltau(a.index.values,a.values)
    print(f"{label} {y0}-{y1}: n={len(a)} OLS slope={r.params[1]*10:.3f} C/decade, SE={r.bse[1]*10:.3f}, p={r.pvalues[1]:.4f}; Sen={ts[0]*10:.3f} C/dec (95% {ts[2]*10:.3f} to {ts[3]*10:.3f}); MK tau={tau[0]:.2f} p={tau[1]:.4f}")
    return r
ac,mc=annual(d["avg.cont"]); au,mu=annual(d["unheated"])
print("Control annual means:\n",ac.round(2).to_string())
print("missing years control:",sorted(set(range(1992,2024))-set(ac.index)))
for y0 in (1992,1994):
    trend(ac,y0,2023,"Control 6 plots 5cm")
    trend(au,y0,2023,"Control+DistCtrl 12 plots")
# per-plot trends
print("Per-plot Sen slopes 1992-2023 (C/dec):")
for c in ctrl+dcon:
    a,_=annual(d[c]); a=a[a.index>=1992]
    ts=stats.theilslopes(a.values,a.index.values); print(c,len(a),round(ts[0]*10,3))
# seasonal trends on control
mc=mc.copy(); mc["M"]=mc.index.month
seas={"DJF":[12,1,2],"MAM":[3,4,5],"JJA":[6,7,8],"SON":[9,10,11]}
for s,ms in seas.items():
    x=mc[mc.M.isin(ms)].copy(); x["SY"]=np.where(x.M==12,x.Y+1,x.Y)
    g=x.groupby("SY")["mean"].agg(["mean","count"]); g=g.loc[g["count"]==3,"mean"]
    trend(g,1992,2023,f"Control {s}")
