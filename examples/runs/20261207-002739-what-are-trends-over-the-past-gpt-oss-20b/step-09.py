# Step 9 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-09.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path

# Load hf004-01-final.csv
file = DATA / 'hf004' / 'hf004-01-final.csv'
df = pd.read_csv(file, parse_dates=['datetime'])
annual = df.groupby('year')['ts.20m'].agg(['mean','count']).reset_index()
annual = annual[annual['count']>0]
# Regression
x = annual['year'].values
y = annual['mean'].values
from scipy import stats
slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
r2 = r_value**2
# Figure
fig_dir = Path('OUT')
fig_dir.mkdir(parents=True, exist_ok=True)
plt.figure(figsize=(8,5))
plt.plot(annual['year'], annual['mean'], 'o', label='Annual mean')
plt.plot(x, intercept + slope * x, 'r-', label=f'Slope={slope:.4f}°C/yr')
plt.xlabel('Year')
plt.ylabel('Soil temperature at 20 cm (°C)')
plt.title('Annual mean soil temperature at 20 cm, Harvard Forest EMS Tower 1991-2016')
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig(fig_dir/'fig1.png')
# Print results
print('Slope (°C/year):', slope)
print('Intercept (°C):', intercept)
print('R^2:', r2)
print('p-value:', p_value)
print('Number of years used:', len(x))
first_year = annual['year'].min()
last_year = annual['year'].max()
print('First year mean ({}):'.format(first_year), annual.loc[annual['year']==first_year, 'mean'].values[0])
print('Last year mean ({}):'.format(last_year), annual.loc[annual['year']==last_year, 'mean'].values[0])
print('Change ({}-{}):'.format(last_year, first_year), annual.loc[annual['year']==last_year, 'mean'].values[0] - annual.loc[annual['year']==first_year, 'mean'].values[0])
