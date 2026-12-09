# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
v=pd.read_csv(DATA/"hf267"/"hf267-02-vegetation.csv")
g=v.groupby('site.id')
s=pd.DataFrame({'n_points':g.size()})
for k in range(1,5):
    s[f'pct_hc{k}']=(g[f'substrate.{k}'].apply(lambda x:x.notna().mean())*100).round(0)
s['max_height_cm']=g[['height.1','height.2','height.3','height.4']].max().max(axis=1)
s['median_tallest_cm']=g.apply(lambda d:d[['height.1','height.2','height.3','height.4']].max(axis=1).median())
print(s)
print('overall % points with veg >3 m:', round(v['substrate.4'].notna().mean()*100,1))
print('overall median tallest plant cm:', v[['height.1','height.2','height.3','height.4']].max(axis=1).median())
ax=s[['pct_hc1','pct_hc2','pct_hc3','pct_hc4']].plot.bar(figsize=(8,4.5))
ax.legend(['0-0.5 m','0.5-1.4 m','1.4-3 m','>3 m'],title='Height class')
ax.set_ylabel('% of 20 sample points with vegetation'); ax.set_xlabel('Opening (site.id)')
ax.set_title('Vegetation structure in 7 forest openings, Harvard Forest 2014-2015')
plt.figtext(0.01,0.01,'Data: Harvard Forest hf267',fontsize=8); plt.tight_layout()
plt.savefig(OUT/'hf267_openings.png',dpi=120)
