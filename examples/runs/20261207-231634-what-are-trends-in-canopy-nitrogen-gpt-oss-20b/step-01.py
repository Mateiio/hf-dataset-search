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
from scipy import stats
import matplotlib.pyplot as plt

# Load the table
path = DATA / "hf008" / "hf008-01-foliage.csv"
print('Reading table')
df = pd.read_csv(path)
print('Rows:', len(df))
# Clean missing av_n or n
mask = df['av_n'].notna() & df['n'].notna()
df = df[mask]
print('After cleaning, rows:', len(df))
# Group by year, compute weighted mean av_n
by_year = df.groupby('year').apply(lambda g: pd.Series({
    'sum_n': g['n'].sum(),
    'w_mean_av_n': np.average(g['av_n'], weights=g['n']),
    'w_sd_av_n': np.sqrt(np.average((g['av_n']-np.average(g['av_n'], weights=g['n']))**2, weights=g['n']))
}))
print(by_year.head())
# Sort by year
by_year = by_year.sort_index()
print(by_year)
# Linear regression of weighted mean vs year
years = by_year.index.values
w_means = by_year['w_mean_av_n'].values
slope, intercept, r_value, p_value, std_err = stats.linregress(years, w_means)
print('Slope:', slope)
print('Intercept:', intercept)
print('R^2:', r_value**2)
print('p-value:', p_value)
print('Std err:', std_err)
# Plot
plt.figure(figsize=(6,4))
plt.plot(years, w_means, 'o-', label='Weighted mean foliar N (%)')
plt.plot(years, intercept + slope*years, 'r--', label=f'Linear trend ({slope:.3f} %/yr)')
plt.xlabel('Year')
plt.ylabel('Foliar N (%)')
plt.title('Canopy nitrogen trend at Harvard Forest (hf008)')
plt.legend()
plt.tight_layout()
plt.savefig(OUT / 'canopy_n_trend.png')
print('Figure saved')
# Print key numbers
print('Weighted mean av_n per year:')
for yr, val in zip(years, w_means):
    print(f'{yr}: {val:.3f}')
# Print slope
print(f'Slope: {slope:.5f} % per year')
print(f'p-value: {p_value:.3e}')
