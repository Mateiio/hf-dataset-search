# Step 2 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, numpy as np, statsmodels.api as sm
path = DATA / 'hf008' / 'hf008-01-foliage.csv'
df = pd.read_csv(path)
# Filter control plots: HC and PC only
control = df[df['treat'].isin(['HC','PC'])]
# Weighted mean per year
wmean = control.groupby('year').apply(lambda g: np.average(g['av_n'], weights=g['n'])).reset_index(name='wmean')
print(wmean)
# Regression
X = sm.add_constant(wmean['year'])
model = sm.OLS(wmean['wmean'], X).fit()
print('Slope control:', model.params['year'])
print('p-value control:', model.pvalues['year'])
print('R^2 control:', model.rsquared)
