# Step 2 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
from scipy import stats

path = DATA / "hf008" / "hf008-01-foliage.csv"
df = pd.read_csv(path)
# Clean
mask = df['av_n'].notna() & df['n'].notna()
df = df[mask]
# Weighted regression: use statsmodels or custom
import statsmodels.api as sm
X = sm.add_constant(df['year'])
# Weighted least squares
weights = df['n']
model = sm.WLS(df['av_n'], X, weights=weights).fit()
print('Weighted regression slope:', model.params['year'])
print('Std err:', model.bse['year'])
print('p-value:', model.pvalues['year'])
print('R^2:', model.rsquared)
