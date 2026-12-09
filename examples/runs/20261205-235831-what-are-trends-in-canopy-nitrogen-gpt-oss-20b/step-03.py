# Step 3 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import statsmodels.api as sm

path = DATA / 'hf008' / 'hf008-01-foliage.csv'

df = pd.read_csv(path)
# Simple mean per year
mean = df.groupby('year')['av_n'].mean().reset_index(name='mean_n')
print(mean.head())
# Regression unweighted
X = sm.add_constant(mean['year'])
model = sm.OLS(mean['mean_n'], X).fit()
print(model.summary())
print('Slope:', model.params['year'])
print('pval:', model.pvalues['year'])
print('R2:', model.rsquared)
