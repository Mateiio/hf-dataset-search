# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, statsmodels.api as sm
a=pd.read_csv(DATA/"hf300"/"hf300-01-annual-m.csv")
for y0,y1 in [(1994,2023),(1996,2025),(2002,2025)]:
    s=a[(a.year>=y0)&(a.year<=y1)].dropna(subset=['airt'])
    r=sm.OLS(s.airt.values,sm.add_constant(s.year.values)).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    print(f"air temp trend {y0}-{y1}: {r.params[1]*10:.3f} C/decade CI {r.conf_int()[1][0]*10:.3f}-{r.conf_int()[1][1]*10:.3f} p={r.pvalues[1]:.3g} n={len(s)}")
