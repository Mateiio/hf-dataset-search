# Step 7 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-07.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from scipy.stats import linregress
import pathlib

file = pathlib.Path(DATA) / 'hf005' / 'hf005-04-soil-temp.csv'
df = pd.read_csv(file)
annual = df.groupby('Year')['avg.cont'].mean().reset_index()
annual_full = annual[(annual['Year'] >= 1991) & (annual['Year'] <= 2023)]

x = annual_full['Year'].values
y = annual_full['avg.cont'].values
slope, intercept, r_value, p_value, std_err = linregress(x, y)

x_fit = np.linspace(x.min(), x.max(), 100)
y_fit = intercept + slope * x_fit

plt.figure(figsize=(6,4))
plt.scatter(x, y, color='blue', s=20, label='Annual mean')
plt.plot(x_fit, y_fit, color='red', label='Linear trend')
plt.xlabel('Year')
plt.ylabel('Soil temp (°C)')
plt.title('Annual mean 5‑cm soil temp in control plots (1991‑2023)')
plt.legend()

fig_path = pathlib.Path(OUT) / 'soil_temp_trend_all.png'
fig_path.parent.mkdir(parents=True, exist_ok=True)
plt.savefig(fig_path)
print(f"Figure saved to {fig_path}")
