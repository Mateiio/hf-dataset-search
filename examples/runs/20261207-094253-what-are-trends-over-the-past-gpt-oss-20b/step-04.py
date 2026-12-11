# Step 4 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

# Load data
path = DATA / 'hf001' / 'hf001-06-daily-m.csv'
df = pd.read_csv(path, parse_dates=['date'])
# Extract year
df['year'] = df['date'].dt.year
# Compute annual mean soil temperature at 10 cm
annual = df.groupby('year')['s10t'].mean().reset_index()
annual = annual.sort_values('year')
print('Annual mean soil temperature table:')
print(annual.head())
print(annual.tail())

# Compute linear regression
years = annual['year'].values
temps = annual['s10t'].values
slope, intercept, r_value, p_value, std_err = stats.linregress(years, temps)
print('Slope (°C/year):', slope)
print('Slope per decade (°C/decade):', slope*10)
print('Intercept:', intercept)
print('p-value for slope:', p_value)
print('R-squared:', r_value**2)

# Plot
plt.figure(figsize=(8,5))
plt.plot(years, temps, 'o', label='Annual mean')
plt.plot(years, intercept + slope*years, '-', color='red', label='Trend line')
plt.xlabel('Year')
plt.ylabel('Soil temperature at 10 cm (°C)')
plt.title('Annual mean soil temperature at 10 cm, Harvard Forest (Fisher Met Station)')
plt.legend()
plt.tight_layout()
plt.savefig(OUT / 'soil_temp_trend.png')
print('Figure saved to', OUT / 'soil_temp_trend.png')
