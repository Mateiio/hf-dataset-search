# Step 6 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-06.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
import scipy.stats as stats

path = DATA / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
annual = df.groupby('Year')['avg.cont'].mean().reset_index()
annual = annual.sort_values('Year')
# Filter years 2000-2023 inclusive
annual_filtered = annual[(annual['Year'] >= 2000) & (annual['Year'] <= 2023)]
print('Filtered years:', annual_filtered['Year'].min(), annual_filtered['Year'].max(), len(annual_filtered))
# Compute regression
x = annual_filtered['Year'].values
y = annual_filtered['avg.cont'].values
slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
print('slope per year:', slope)
print('slope per decade:', slope*10)
print('p_value:', p_value)
print('r_squared:', r_value**2)
