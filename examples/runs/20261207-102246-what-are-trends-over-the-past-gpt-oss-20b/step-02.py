# Step 2 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
from scipy.stats import linregress
import matplotlib.pyplot as plt
import pathlib

# Data directory is provided as variable DATA
file = pathlib.Path(DATA) / "hf005" / "hf005-04-soil-temp.csv"
# Load

df = pd.read_csv(file)
# Compute annual mean of avg.cont
annual = df.groupby('Year')["avg.cont"].mean().reset_index()
# Filter years 1996-2023 inclusive
annual = annual[(annual['Year'] >= 1996) & (annual['Year'] <= 2023)]
print('Annual mean avg.cont (1996-2023):')
print(annual.head(), annual.tail(), sep='\n')
# Linear regression
x = annual['Year'].values
y = annual['avg.cont'].values
slope, intercept, r_value, p_value, std_err = linregress(x, y)
# slope per decade
slope_per_decade = slope * 10
print(f"Slope per year: {slope:.5f} °C/year")
print(f"Slope per decade: {slope_per_decade:.5f} °C/decade")
print(f"Intercept: {intercept:.5f} °C")
print(f"R-squared: {r_value**2:.5f}")
print(f"p-value: {p_value:.5e}")
print(f"Std error: {std_err:.5f} °C/year")
print(f"Number of years: {len(x)}")

# Plot
plt.figure(figsize=(6,4))
plt.scatter(x, y, color='blue', s=20, label='Annual mean')
# Trend line
x_fit = np.linspace(x.min(), x.max(), 100)
y_fit = intercept + slope * x_fit
plt.plot(x_fit, y_fit, color='red', label='Linear trend')
plt.xlabel('Year')
plt.ylabel('Soil temp (°C)')
plt.title('Annual mean 5‑cm soil temp in control plots (1996‑2023)')
plt.legend()
# Save figure
fig_path = pathlib.Path(OUT) / 'soil_temp_trend.png'
fig_path.parent.mkdir(parents=True, exist_ok=True)
plt.savefig(fig_path)
print(f"Figure saved to {fig_path}")
