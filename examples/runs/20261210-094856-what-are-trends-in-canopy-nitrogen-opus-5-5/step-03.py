# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
d=pd.read_csv(DATA/"hf008"/"hf008-01-foliage.csv")
for t,sp in [('HC','QUVE'),('HC','ACRU'),('PC','PIRE')]:
    s=d[(d.treat==t)&(d.species==sp)&(d.year>=1989)].set_index('year').av_n.sort_index()
    x=s.index.values.astype(float); m=sm.OLS(s.values,sm.add_constant(x)).fit(cov_type='HAC',cov_kwds={'maxlags':2})
    tau,p=stats.kendalltau(x,s.values)
    print(t,sp,'1989-',int(x.max()),'n',len(s),'OLS/dec',round(m.params[1]*10,3),'p',round(m.pvalues[1],3),'TS/dec',round(stats.theilslopes(s.values,x)[0]*10,3),'MKp',round(p,3))
ph=d[(d.treat=='PH')].set_index('year').av_n
print('PH PIRE peak',ph.idxmax(),ph.max(),'last',ph.index.max(),ph.iloc[-1])
