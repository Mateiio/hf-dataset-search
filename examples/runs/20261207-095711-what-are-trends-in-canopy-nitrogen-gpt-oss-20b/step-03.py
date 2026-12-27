# Step 3 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import statsmodels.api as sm
from pathlib import Path
# load
path = DATA / 'hf008' / 'hf008-01-foliage.csv'
df = pd.read_csv(path)
# compute weighted annual mean
# use weight n
wmean = df.groupby('year').apply(lambda g: (g['av_n']*g['n']).sum()/g['n'].sum()).reset_index(name='wmean_n')
print('Weighted annual mean av_n:')
print(wmean)
# compute simple mean
smean = df.groupby('year')['av_n'].mean().reset_index(name='smean_n')
print('Simple mean av_n:')
print(smean)
# Merge for regression using weighted mean
wmean['year_num'] = wmean['year']
# Add intercept
X = sm.add_constant(wmean['year_num'])
model = sm.WLS(wmean['wmean_n'], X, weights=wmean['year_num'].map(df.groupby('year')['n'].sum()))
res = model.fit()
print('Regression slope (per year):', res.params['year_num'])
print('Intercept:', res.params['const'])
print('R-squared:', res.rsquared)
print('p-value for slope:', res.pvalues['year_num'])
# Print slope per decade
slope_per_decade = res.params['year_num']*10
print('Slope per decade:', slope_per_decade)
# Also output number of observations per year
print('Years and n counts:')
print(df['year'].value_counts().sort_index())
