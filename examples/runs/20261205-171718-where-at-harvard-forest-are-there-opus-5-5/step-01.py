# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, matplotlib.pyplot as plt
b=pd.read_csv(DATA/"hf267"/"hf267-01-bird-survey.csv")
v=pd.read_csv(DATA/"hf267"/"hf267-02-vegetation.csv")
print(b.columns.tolist())
s=b.groupby('site.id').agg(years=('year',lambda x:sorted(x.unique())),surveys=('survey.id','nunique'),detections=('species','size'),species=('species','nunique'),frac_inside=('inout','mean'))
print(s)
inside=b[b['inout']==1]
print(inside.groupby('site.id')['species'].nunique().rename('species_inside'))
vv=v.groupby('site.id').agg(points=('site.id','size'),
  cover_0_05=('substrate.1',lambda x:x.notna().mean()),
  cover_05_14=('substrate.2',lambda x:x.notna().mean()),
  cover_14_3=('substrate.3',lambda x:x.notna().mean()),
  cover_gt3=('substrate.4',lambda x:x.notna().mean()),
  mean_h4_cm=('height.4','mean'))
print(vv.round(2))
fig,ax=plt.subplots(figsize=(8,5))
vv[['cover_0_05','cover_05_14','cover_14_3','cover_gt3']].plot.bar(ax=ax)
ax.set_ylabel('Fraction of 20 random points with vegetation in height class')
ax.set_xlabel('Opening (site.id)')
ax.legend(['0-0.5 m','0.5-1.4 m','1.4-3 m','>3 m'],title='Height class')
ax.set_title('Vegetation structure in 7 Harvard Forest canopy openings, 2014-2015')
fig.text(0.01,0.01,'Data: Harvard Forest hf267 (King), vegetation table',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/"hf267_openings.png",dpi=120)
