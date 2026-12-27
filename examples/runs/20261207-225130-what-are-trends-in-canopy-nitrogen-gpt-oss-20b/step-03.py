# Step 3 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, numpy as np, statsmodels.api as sm, matplotlib.pyplot as plt
path = DATA / 'hf008' / 'hf008-01-foliage.csv'
df = pd.read_csv(path)
control = df[df['treat'].isin(['HC','PC'])]
wmean = control.groupby('year').apply(lambda g: np.average(g['av_n'], weights=g['n'])).reset_index(name='wmean')
X = sm.add_constant(wmean['year'])
model = sm.OLS(wmean['wmean'], X).fit()
print('Slope per year:', model.params['year'])
print('p-value:', model.pvalues['year'])
print('R^2:', model.rsquared)
# Save figure
plt.figure(figsize=(8,5))
plt.scatter(wmean['year'], wmean['wmean'], label='control mean')
plt.plot(wmean['year'], model.params['const'] + model.params['year']*wmean['year'], 'r-', label='trend')
plt.xlabel('Year')
plt.ylabel('Weighted mean foliar %N')
plt.title('Canopy nitrogen trend in control plots (1988-2011)')
plt.legend()
fig_path = OUT / 'canopy_n_trend_control.png'
plt.savefig(fig_path)
print('Figure path:', fig_path)
