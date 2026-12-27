# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, matplotlib.pyplot as plt
p=pd.read_csv(DATA/"hf162"/"hf162-01-plots.csv")
h=p[p.treat=="Harvest"].copy()
h["harv_year"]=h.harv_date.str[:4].astype(int)
u=h.groupby(["name","comp","harv_date","harv_year"]).agg(harvest_acres=("harvest_acres","first"),lat=("lat","mean"),lon=("long","mean"),nplots=("plot","count")).reset_index()
u["harvest_ha"]=u.harvest_acres*0.404686
u["years_before_2026"]=2026-u.harv_year
print(u.to_string())
print("harvest units:",len(u),"ha range",u.harvest_ha.min().round(2),u.harvest_ha.max().round(2))
print("units >=0.1 ha:",(u.harvest_ha>=0.1).sum(),"; harvested in last 10 yr (>=2017):",(u.harv_year>=2017).sum())
print("harvest years:",sorted(u.harv_year.unique()))
print(p[["plot","name","treat","tree_ht_07m","tree_ht_12m","tree_ht_17","tree_ht_22"]].to_string())
b=pd.read_csv(DATA/"hf267"/"hf267-01-bird-survey.csv")
print("hf267 sites:",sorted(b["site.id"].unique()),"years",b.year.min(),b.year.max())
fig,ax=plt.subplots(figsize=(7,4))
ax.scatter(u.harv_year+ (u.index%3)*0.08,u.harvest_ha,s=60)
for _,r in u.iterrows(): ax.annotate(r["name"][:10],(r.harv_year,r.harvest_ha),fontsize=7,xytext=(4,2),textcoords="offset points")
ax.axvspan(2016.9,2026.9,color="orange",alpha=0.2,label="last 10 years (2017-2026): no harvest units")
ax.axhline(0.1,ls="--",c="k",lw=0.8,label="0.1 ha threshold")
ax.set_xlim(2005,2027);ax.set_xlabel("Harvest year");ax.set_ylabel("Harvested area (ha)")
ax.set_title("Documented canopy openings (plantation harvests) at Harvard Forest")
ax.legend(fontsize=8,loc="upper center");fig.text(0.01,0.01,"Data: HF162 plots table",fontsize=7)
plt.tight_layout();plt.savefig(OUT/"openings.png",dpi=120)
