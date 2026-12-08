# Step 3 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, numpy as np
from pathlib import Path
# load the table
path = Path('DATA') / 'hf008' / 'hf008-01-foliage.csv'
df = pd.read_csv(path)
# compute mean av_n per year, weighted by n? We could weight by n, but n is number of trees per sample; we could weight by n to approximate canopy nitrogen.
# We'll compute weighted mean: sum(av_n*n)/sum(n) per year.
by_year = df.groupby('year').apply(lambda g: pd.Series({'mean_av_n': (g['av_n']*g['n']).sum()/g['n'].sum(), 'n_obs': g.shape[0], 'total_n': g['n'].sum()}))
by_year = by_year.sort_index()
print(by_year.head())
print(by_year.tail())
# Let's compute linear regression of mean_av_n vs year
import statsmodels.api as sm
years = by_year.index.values
X = sm.add_constant(years)
model = sm.OLS(by_year['mean_av_n'], X).fit()
print('slope:', model.params[1], 'units: percent nitrogen per year')
print('p-value:', model.pvalues[1])
print('R^2:', model.rsquared)
# print all results for later output
results = []
for yr in years:
    results.append(f"{yr}: {by_year.loc[yr,'mean_av_n']:.3f} (n={by_year.loc[yr,'total_n']})")
print('mean_av_n per year:')
for r in results:
    print(r)
print('trend slope:', model.params[1])
print('p-value:', model.pvalues[1])
