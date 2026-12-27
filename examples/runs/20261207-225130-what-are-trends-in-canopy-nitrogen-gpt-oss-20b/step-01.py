# Step 1 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import statsmodels.api as sm
import matplotlib.pyplot as plt

# Load table
path = DATA / "hf008" / "hf008-01-foliage.csv"
df = pd.read_csv(path)
# compute weighted mean av_n per year
wmean = df.groupby('year').apply(lambda g: np.average(g['av_n'], weights=g['n'])).reset_index(name='wmean')
print('Weighted mean av_n per year:')
print(wmean)
# Linear regression on weighted mean
X = sm.add_constant(wmean['year'])
model = sm.OLS(wmean['wmean'], X).fit()
print('Regression summary:')
print(model.summary())
# slope in % nitrogen per year
slope = model.params['year']
intercept = model.params['const']
print(f"Slope: {slope:.5f} %N per year")
print(f"Intercept: {intercept:.5f}")
print(f"R^2: {model.rsquared:.5f}")
print(f"p-value for slope: {model.pvalues['year']:.5g}")
# plot
plt.figure(figsize=(8,5))
plt.scatter(wmean['year'], wmean['wmean'], label='data')
plt.plot(wmean['year'], intercept + slope*wmean['year'], 'r-', label='fit')
plt.xlabel('Year')
plt.ylabel('Weighted mean foliar % N')
plt.title('Canopy (foliar) nitrogen over time (1988-2011)')
plt.legend()
# Save figure
fig_path = OUT / 'canopy_n_trend.png'
plt.savefig(fig_path)
print(f"Figure saved to {fig_path}")
