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
from pathlib import Path

# Load the table
path = Path('DATA') / 'hf008' / 'hf008-01-foliage.csv'
# Use pandas
foliar = pd.read_csv(path)
# Inspect columns
print('Columns:', foliar.columns.tolist())
print('Head:', foliar.head())
# Compute yearly mean av_n and standard error
year_stats = foliar.groupby('year')['av_n'].agg(['mean','count','std'])
# Add standard error
year_stats['se'] = year_stats['std']/np.sqrt(year_stats['count'])
print(year_stats.head())
# Fit linear regression to mean av_n vs year
import statsmodels.api as sm
Y = year_stats['mean']
X = sm.add_constant(year_stats.index)
model = sm.OLS(Y, X).fit()
print('Regression summary:')
print(model.summary())
# Plot
plt.figure(figsize=(8,5))
plt.errorbar(year_stats.index, year_stats['mean'], yerr=year_stats['se'], fmt='o', ecolor='gray', capsize=3)
plt.plot(year_stats.index, model.predict(X), 'r-')
plt.xlabel('Year')
plt.ylabel('Mean leaf nitrogen (% of dry mass)')
plt.title('Trend of mean leaf nitrogen in Harvard Forest 1988-2023')
plt.grid(True)
plt.tight_layout()
fig_path = Path('OUT') / 'leaf_n_trend.png'
plt.savefig(fig_path)
print('Figure saved to', fig_path)

# Print relevant numbers
slope = model.params[1]
se_slope = model.bse[1]
pvalue = model.pvalues[1]
print('Slope:', slope, '±', se_slope, 'p-value:', pvalue)
# Determine slope per year in percent nitrogen per year

# also print start and end mean values
print('Year start mean:', year_stats.iloc[0]['mean'], 'Year end mean:', year_stats.iloc[-1]['mean'])
