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
b=pd.read_csv(DATA/"hf267"/"hf267-01-bird-survey.csv")
v=pd.read_csv(DATA/"hf267"/"hf267-02-vegetation.csv")
print(b.columns.tolist())
s=b.groupby('site.id').agg(years=('year',lambda x: sorted(set(x))),surveys=('survey.id','nunique'),detections=('species','size'),species=('species','nunique'),inside=('inout','sum'))
print(s)
vs=v.groupby('site.id').agg(points=('site.id','size'),h1=('height.1','mean'),h2=('height.2','mean'),h3=('height.3','mean'),n_gt3m=('height.4','count'),max_h=('height.4','max'))
print(vs.round(1))
# shrubland specialists commonly
fig,ax=plt.subplots(figsize=(7,4))
vs['n_gt3m'].div(vs['points']).mul(100).plot.bar(ax=ax,color='seagreen')
ax.set_ylabel('% of vegetation points with plants >3.0 m')
ax.set_xlabel('Forest opening (site.id)')
ax.set_title('Seven surveyed forest openings at Harvard Forest, 2014-2015')
fig.text(0.01,0.01,'Data: Harvard Forest hf267 (vegetation table, 20 points per opening)',fontsize=7)
plt.tight_layout(); plt.savefig(OUT/"openings.png",dpi=120)
