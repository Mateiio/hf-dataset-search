# Step 1 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, numpy as np, matplotlib.pyplot as plt, os
from scipy.stats import linregress

# Load only relevant columns to reduce memory
cols = ['year', 'ts.srfm', 'ts.a2.10cm', 'ts.a3.20cm', 'ts.a4.50cm']
path = os.path.join(DATA, 'hf004', 'hf004-01-final.csv')
# read with usecols
df = pd.read_csv(path, usecols=cols)
# Filter years 1994-2023 inclusive
df = df[(df['year'] >= 1994) & (df['year'] <= 2023)]

# Compute annual mean per depth
annual = df.groupby('year').mean()
# ensure no missing columns
print('Annual mean summary:')
print(annual.head())

# Depth labels mapping
depth_labels = {
    'ts.srfm': 'Surface (≈0 cm)',
    'ts.a2.10cm': '10 cm',
    'ts.a3.20cm': '20 cm',
    'ts.a4.50cm': '50 cm'
}

# Prepare figure
plt.figure(figsize=(10,6))

# For each depth compute trend
for col, label in depth_labels.items():
    # Drop years with NaN
    y = annual[col].dropna()
    years = y.index.values
    temps = y.values
    slope, intercept, r_value, p_value, std_err = linregress(years, temps)
    print(f"{label}: slope={slope:.4f} °C/yr, intercept={intercept:.4f}, r={r_value:.4f}, p={p_value:.4g}, se={std_err:.4f}")
    # Plot points
    plt.scatter(years, temps, s=10, label=f"{label} points")
    # Plot trend line
    trend = slope*years + intercept
    plt.plot(years, trend, lw=2, label=f"{label} trend")

plt.xlabel('Year')
plt.ylabel('Soil Temperature (°C)')
plt.title('Annual mean soil temperature trends at Harvard Forest (1994-2023)')
plt.legend()
plt.tight_layout()

# Save figure
fig_path = os.path.join(OUT, 'soil_temp_trends.png')
plt.savefig(fig_path)
print('Figure saved to', fig_path)
