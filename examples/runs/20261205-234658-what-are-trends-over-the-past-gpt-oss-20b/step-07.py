# Step 7 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-07.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, os
from scipy.stats import linregress
path = os.path.join(DATA, 'hf005', 'hf005-04-soil-temp.csv')
# load columns
cols = ['Year'] + [c for c in pd.read_csv(path, nrows=5).columns if c not in ['Date','Year','doy','Month']]
# Actually, we need the plot columns; we'll read all columns.

df = pd.read_csv(path, usecols=['Year'] + [c for c in pd.read_csv(path, nrows=1).columns if c not in ['Date','Year','doy','Month']])
# compute annual mean across plot columns (excluding avg.*?) We'll average all columns that end with 'h', 'd', 'c', and maybe include avg.*.
plot_cols = [c for c in df.columns if c not in ['Year']]
# For clarity, we might just compute mean across all plot columns
annual_mean = df.groupby('Year')[plot_cols].mean()
# compute regression on yearly means
x = annual_mean.index.values
y = annual_mean.mean(axis=1).values
slope, intercept, r_value, p_value, std_err = linregress(x, y)
print('Overall 5 cm soil temp trend slope:', slope, '°C/yr')
print('p-value:', p_value)
print('Intercept:', intercept)
print('Annual mean values for first 5 years:', annual_mean.head())
print('Annual mean values for last 5 years:', annual_mean.tail())
