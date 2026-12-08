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
print(b.groupby('site.id').agg(years=('year',lambda x:sorted(set(x))),surveys=('survey.id','nunique'),birds=('species','size'),inside=('inout','sum'),species=('species','nunique')))
cov=v.groupby('site.id').apply(lambda d: pd.Series({f'cover_{i}':d[f'substrate.{i}'].notna().mean()*100 for i in range(1,5)}|{'n_pts':len(d),'mean_h4_cm':d['height.4'].mean()}))
print(cov.round(1))
fig,ax=plt.subplots(figsize=(7,4))
cov[[f'cover_{i}' for i in range(1,5)]].plot.bar(ax=ax)
ax.set_ylabel('% of 20 sample points with vegetation')
ax.set_xlabel('Opening (site.id)')
ax.legend(['0-0.5 m','0.5-1.4 m','1.4-3 m','>3 m'],title='Height class')
ax.set_title('Vegetation structure in 7 forest canopy openings, Harvard Forest 2014-2015')
fig.text(0.01,0.01,'Data: hf267',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/"hf267_openings.png",dpi=120)
