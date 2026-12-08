# Step 6 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-06.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
# hf005 control annual
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=["doy"])
d["D"]=pd.to_datetime(d.Year.astype(int).astype(str)+"-"+d.doy.astype(int).astype(str),format="%Y-%j")
d=d.drop_duplicates("D").set_index("D")
mm=d["avg.cont"].resample("MS").agg(["mean","count"]); mm.loc[mm["count"]<20,"mean"]=np.nan
mm["Y"]=mm.index.year; a=mm.groupby("Y")["mean"].agg(["mean","count"]); ac=a.loc[(a["count"]==12)&(a.index>=1992),"mean"]
# hf001
m=pd.read_csv(DATA/"hf001"/"hf001-04-monthly-m.csv"); m["Y"]=m.date.str[:4].astype(int)
g=m[(m.Y>=2002)&(m.Y<=2025)].groupby("Y")["s10t"].agg(["mean","count"]); fs=g.loc[g["count"]==12,"mean"]
# hf300 air
air=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv") if (DATA/"hf300"/"hf300-01-annual-m.csv").exists() else None
print("hf300 present:",air is not None)
def tr(s,label):
    X=sm.add_constant(s.index.values.astype(float)); r=sm.OLS(s.values,X).fit()
    ts=stats.theilslopes(s.values,s.index.values)
    print(f"{label}: {s.index.min()}-{s.index.max()} n={len(s)} OLS {r.params[1]*10:.3f}+/-{r.bse[1]*10:.3f} C/dec p={r.pvalues[1]:.4f}; Sen {ts[0]*10:.3f} C/dec")
    return r
r1=tr(ac,"hf005 control 5cm annual"); r2=tr(fs,"hf001 Fisher 10cm annual")
tr(ac[ac.index>=2002],"hf005 control 5cm, 2002-2023 only")
tr(fs[fs.index<=2023],"hf001 Fisher 10cm 2002-2023")
ov=pd.concat([ac,fs],axis=1,keys=["ctrl","fisher"]).dropna()
print("overlap years",list(ov.index)," r=",round(ov.corr().iloc[0,1],2)); print("ctrl-fisher diff by year:\n",(ov.ctrl-ov.fisher).round(2).to_string())
print("hf005 control mean 1992-1998:",round(ac[ac.index<=1998].mean(),2)," 2013-2023:",round(ac[ac.index>=2013].mean(),2))
fig,ax=plt.subplots(figsize=(9,5))
ax.plot(ac.index,ac.values,"o-",color="tab:brown",label="Prospect Hill warming expt, control plots, 5 cm (hf005)")
ax.plot(ac.index,r1.predict(sm.add_constant(ac.index.values.astype(float))),"--",color="tab:brown")
ax.plot(fs.index,fs.values,"s-",color="tab:blue",label="Fisher Met Station, open field, 10 cm (hf001)")
ax.plot(fs.index,r2.predict(sm.add_constant(fs.index.values.astype(float))),"--",color="tab:blue")
ax.set_xlabel("Year"); ax.set_ylabel("Annual mean soil temperature (°C)")
ax.set_title("Harvard Forest annual mean soil temperature, 1992-2025")
ax.text(0.01,0.02,f"Trends (OLS): control plots {r1.params[1]*10:.2f} °C/decade (p={r1.pvalues[1]:.3f}); Fisher {r2.params[1]*10:.2f} °C/decade (p={r2.pvalues[1]:.3f})\nYears with any month <20 days of data omitted. Data: HF005, HF001",transform=ax.transAxes,fontsize=8)
ax.legend(loc="upper left",fontsize=8); ax.grid(alpha=.3); plt.tight_layout(); plt.savefig(OUT/"soil_temp_trends.png",dpi=120)
