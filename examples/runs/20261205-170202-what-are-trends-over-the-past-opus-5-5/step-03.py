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
from scipy import stats
import statsmodels.api as sm
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

s=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=["Year","doy"])
s["D"]=pd.to_datetime(s.Year.astype(int).astype(str)+"-01-01")+pd.to_timedelta(s.doy-1,unit="D")
s=s.drop_duplicates("D")
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
dcon=['plot3d','plot5d','plot9d','plot10d','plot13d','plot17d']
s["ctrl"]=s[ctrl].mean(axis=1); s["unh"]=s[ctrl+dcon].mean(axis=1)
s.loc[s[ctrl].notna().sum(axis=1)<4,"ctrl"]=np.nan
print("check Month vs D month mismatch:",(s.Month!=s.D.dt.month).sum())

def annual(df,col,datecol):
    d=df[[datecol,col]].dropna()
    g=d.groupby([d[datecol].dt.year.rename("y"),d[datecol].dt.month.rename("m")])[col].agg(["mean","count"])
    g=g[g["count"]>=20]["mean"].unstack()
    full=g.dropna()  # all 12 months
    return full.mean(axis=1), g
def trend(a,label):
    x=a.index.values.astype(float); y=a.values
    r=stats.linregress(x,y); ts=stats.theilslopes(y,x); kt=stats.kendalltau(x,y)
    print(f"{label}: {int(x.min())}-{int(x.max())}, n={len(x)} yrs, mean={y.mean():.2f} C, OLS slope={r.slope*10:.3f}+/-{r.stderr*10:.3f} C/decade (p={r.pvalue:.3f}), Theil-Sen={ts[0]*10:.3f} C/decade [95%CI {ts[2]*10:.3f},{ts[3]*10:.3f}], Kendall tau={kt.statistic:.2f} p={kt.pvalue:.3f}")
    return r

A_c,Mc=annual(s,"ctrl","D"); A_u,Mu=annual(s,"unh","D")
print("hf005 years excluded (incomplete):",sorted(set(range(1991,2024))-set(A_c.index)))
print(A_c.round(2).to_dict())
rc=trend(A_c,"hf005 control plots 5cm annual")
trend(A_u,"hf005 all 12 unheated plots 5cm annual")
for p in ctrl:
    a,_=annual(s,p,"D"); trend(a,f"  {p}")
# seasonal
seas={"DJF":[12,1,2],"MAM":[3,4,5],"JJA":[6,7,8],"SON":[9,10,11]}
for k,v in seas.items():
    sub=Mc[v].dropna().mean(axis=1); trend(sub,f"hf005 control {k}")

f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=["date"])
f=f[f.date<"2026-01-01"]
A_f,Mf=annual(f,"s10t","date"); A_a,Ma=annual(f,"airt","date")
print("Fisher years:",list(A_f.index))
rf=trend(A_f,"Fisher s10t 10cm annual")
ra=trend(A_a,"Fisher air temp annual")
for k,v in seas.items():
    trend(Mf[v].dropna().mean(axis=1),f"Fisher s10t {k}")
# overlap comparison
ov=pd.concat([A_c,A_f,A_a],axis=1,keys=["ctrl","fisher","air"]).dropna()
print("overlap years",list(ov.index)); print(ov.corr().round(2))
trend(A_a.loc[2002:2023],"Fisher air 2002-2023")
trend(A_c.loc[2002:2023],"hf005 control 2002-2023")

fig,ax=plt.subplots(figsize=(9,5))
for a,r,lab,c in [(A_c,rc,"Prospect Hill forest control plots, 5 cm (hf005)","tab:green"),(A_f,rf,"Fisher station open field, 10 cm (hf001)","tab:brown"),(A_a,ra,"Fisher air temperature (hf001)","tab:blue")]:
    ax.plot(a.index,a.values,"o-",color=c,label=lab,ms=4)
    ax.plot(a.index,r.intercept+r.slope*a.index,"--",color=c)
ax.set_xlabel("Year"); ax.set_ylabel("Annual mean temperature (°C)")
ax.set_title("Harvard Forest annual mean soil temperature, 1992-2025")
ax.legend(fontsize=8); ax.grid(alpha=.3)
fig.text(0.01,0.01,"Data: HF005 (control plots 2,4,7,11,14,18), HF001 daily. Years with all 12 months >=20 days. Dashed: OLS trend.",fontsize=7)
plt.tight_layout(rect=[0,0.03,1,1]); plt.savefig(OUT/"soil_temp_trends.png",dpi=130)
