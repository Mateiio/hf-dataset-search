# Step 7 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-07.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, statsmodels.api as sm
a=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv").set_index("year")["airt"]
for y0,y1 in [(1992,2023),(2002,2025),(1996,2025)]:
    s=a.loc[y0:y1].dropna(); r=sm.OLS(s.values,sm.add_constant(s.index.values.astype(float))).fit()
    print(f"hf300 air temp {y0}-{y1}: n={len(s)} slope {r.params[1]*10:.3f}+/-{r.bse[1]*10:.3f} C/dec p={r.pvalues[1]:.4f}")
