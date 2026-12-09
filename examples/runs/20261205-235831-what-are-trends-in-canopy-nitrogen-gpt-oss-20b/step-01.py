# Step 1 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import statsmodels.api as sm
import os
from pathlib import Path

# Load dataset
path = Path('DATA') / 'hf008' / 'hf008-01-foliage.csv'
# For this environment, we can't directly read file? We need to call Data path? In run_python we use the provided path: DATA and OUT defined.
# Let's just assume we can read with pd.read_csv.

df = pd.read_csv(path)
# Check df
print('Rows:', len(df))
print(df.head())
# Compute weighted mean av_n per year
wmean = df.groupby('year').apply(lambda g: np.average(g['av_n'], weights=g['n'])).reset_index(name='wav_n')
print(wmean.head())
# Add total n per year
wmean['total_n'] = df.groupby('year')['n'].sum().values
# Regression: weighted mean av_n ~ year
X = sm.add_constant(wmean['year'])
model = sm.WLS(wmean['wav_n'], X, weights=wmean['total_n']).fit()
print(model.summary())
# Extract slope, p-value, R-squared
slope = model.params['year']
pval = model.pvalues['year']
rsq = model.rsquared
print('Slope (percent N per year):', slope)
print('p-value:', pval)
print('R^2:', rsq)

# Plot
plt.figure(figsize=(6,4))
plt.scatter(wmean['year'], wmean['wav_n'], color='steelblue', s=30, label='Weighted mean')
# regression line
x_vals = np.array([wmean['year'].min(), wmean['year'].max()])
y_vals = model.params['const'] + model.params['year'] * x_vals
plt.plot(x_vals, y_vals, color='red', label='Trend line')
plt.xlabel('Year')
plt.ylabel('Foliar N (%)')
plt.title('Canopy nitrogen trend at Harvard Forest (1988-2011)')
plt.legend()
plt.grid(True, alpha=0.3)
# Note dataset id
plt.figtext(0.01, 0.01, 'Dataset: hf008-01-foliage.csv', fontsize=8)
# Save figure
out_path = Path('OUT') / 'fig1.png'
plt.savefig(out_path)
print('Figure saved to', out_path)
# Print numbers for answer
print('slope_per_year', slope)
print('pvalue', pval)
print('rsq', rsq)
