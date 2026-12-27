# Step 8 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-08.py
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

# Load dataset hf018-03-soil-temp.csv
file = DATA / 'hf018' / 'hf018-03-soil-temp.csv'
df = pd.read_csv(file, parse_dates=['datetime'])
# Group by year, compute mean ctrl.av
annual = df.groupby('year')['ctrl.av'].agg(['mean','count']).reset_index()
# Only keep years with data
annual = annual[annual['count']>0]
# Prepare regression
x = annual['year'].values
y = annual['mean'].values
from scipy import stats
slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
r2 = r_value**2

# Save figure
fig_dir = Path('OUT')
fig_dir.mkdir(parents=True, exist_ok=True)
plt.figure(figsize=(8,5))
plt.plot(annual['year'], annual['mean'], 'o', label='Annual mean ctrl.av')
plt.plot(x, intercept + slope * x, 'r-', label=f'Fit: slope={slope:.4f} °C/yr')
plt.xlabel('Year')
plt.ylabel('Soil temperature (ctrl.av) (°C)')
plt.title('Annual mean control plot soil temperature (hf018) 2003-2022')
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig(fig_dir/'fig2.png')

# Print results
print('Slope (°C/year):', slope)
print('Intercept (°C):', intercept)
print('R^2:', r2)
print('p-value:', p_value)
print('Number of years used:', len(x))
print('First year mean (2003):', annual.loc[annual['year']==2003, 'mean'].values[0])
print('Last year mean (2022):', annual.loc[annual['year']==2022, 'mean'].values[0])
print('Change (2022-2003):', annual.loc[annual['year']==2022, 'mean'].values[0] - annual.loc[annual['year']==2003, 'mean'].values[0])
