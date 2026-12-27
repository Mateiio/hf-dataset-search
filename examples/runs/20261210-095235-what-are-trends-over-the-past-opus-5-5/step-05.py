# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import stats
def trend(y,label):
    x=y.index.values.astype(float); v=y.values
    r=sm.OLS(v,sm.add_constant(x)).fit(cov_type='HAC',cov_kwds={'maxlags':2}); ci=r.conf_int()[1]
    ts=stats.theilslopes(v,x); tau,p=stats.kendalltau(x,v)
    print(f"{label}: n={len(v)} {int(x.min())}-{int(x.max())}; OLS {r.params[1]*10:.3f} C/dec (CI {ci[0]*10:.3f} to {ci[1]*10:.3f}, p={r.pvalues[1]:.4f}); TS {ts[0]*10:.3f}; MK p={p:.3f}")
    return r
c=pd.read_csv(OUT.parent/'step-03'/'hf005_control_annual.csv',index_col=0) if (OUT.parent/'step-03').exists() else None
print(OUT)
