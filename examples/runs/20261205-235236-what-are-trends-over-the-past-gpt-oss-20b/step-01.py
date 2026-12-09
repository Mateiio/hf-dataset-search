# Step 1 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import scipy.stats as stats
import matplotlib.pyplot as plt
from pathlib import Path

# Load table
path = Path("DATA") / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
# Compute annual mean of avg.cont
annual = df.groupby('Year')['avg.cont'].mean().reset_index()
annual = annual.sort_values('Year')
# Linear regression
x = annual['Year'].values
y = annual['avg.cont'].values
slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
# Compute r_squared
r_squared = r_value**2
# Print results
print(f"start_year: {int(x.min())}")
print(f"end_year: {int(x.max())}")
print(f"n_years: {len(x)}")
print(f"slope_per_year: {slope:.4f} degC/year")
print(f"slope_per_decade: {slope*10:.4f} degC/decade")
print(f"intercept: {intercept:.4f} degC")
print(f"p_value: {p_value:.4e}")
print(f"r_squared: {r_squared:.4f}")

# Plot
plt.figure(figsize=(8,5))
plt.plot(annual['Year'], annual['avg.cont'], 'o', label='Annual mean 5 cm soil temp (control)')
# Trend line
trend_line = intercept + slope * annual['Year']
plt.plot(annual['Year'], trend_line, 'r-', label='Linear trend')
plt.xlabel('Year')
plt.ylabel('Soil temperature (°C)')
plt.title('Annual mean 5 cm soil temperature (control plots) 1991-2023')
plt.legend()
plt.tight_layout()
fig_path = Path("OUT") / "fig1.png"
plt.savefig(fig_path)
print(f"figure_saved: {fig_path}")
