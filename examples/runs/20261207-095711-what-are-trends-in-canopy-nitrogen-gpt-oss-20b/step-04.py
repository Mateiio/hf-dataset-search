# Step 4 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import statsmodels.api as sm
import matplotlib.pyplot as plt
from pathlib import Path
# load
path = DATA / 'hf008' / 'hf008-01-foliage.csv'
df = pd.read_csv(path)
# weighted mean
wmean = df.groupby('year').apply(lambda g: (g['av_n']*g['n']).sum()/g['n'].sum()).reset_index(name='wmean_n')
# regression
X = sm.add_constant(wmean['year'])
model = sm.WLS(wmean['wmean_n'], X, weights=wmean['year'].map(df.groupby('year')['n'].sum()))
res = model.fit()
# predictions
wmean['fit'] = res.predict(X)
# plot
plt.figure(figsize=(8,5))
plt.scatter(wmean['year'], wmean['wmean_n'], color='blue', label='Weighted mean av_n')
plt.plot(wmean['year'], wmean['fit'], color='red', label=f'Linear fit slope {res.params["year"]:.4f} %N/yr')
plt.xlabel('Year')
plt.ylabel('Canopy nitrogen % (av_n)')
plt.title('Trend of canopy nitrogen at Harvard Forest (1988-2011)')
plt.legend()
# annotate slope per decade
plt.annotate(f'Slope per decade: {res.params["year"]*10:.3f} %N/decade', xy=(0.05,0.95), xycoords='axes fraction', fontsize=10, ha='left')
# save
fig_path = OUT / 'hf008_n_trend.png'
plt.savefig(fig_path)
print('Figure saved to', fig_path)
print('Slope per decade', res.params["year"]*10)
print('p-value', res.pvalues["year"])
print('R^2', res.rsquared)
