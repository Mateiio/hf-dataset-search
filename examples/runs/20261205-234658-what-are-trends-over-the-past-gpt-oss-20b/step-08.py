# Step 8 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-08.py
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
cols = pd.read_csv(path, nrows=1).columns
# Determine plot columns: those that match pattern plot[0-9]+[hdc]
plot_cols = [c for c in cols if c.startswith('plot')]
# Load only Year and plot columns
usecols = ['Year'] + plot_cols
# read data
import numpy as np

df = pd.read_csv(path, usecols=usecols)
# Compute annual mean across plot columns
annual_mean = df.groupby('Year')[plot_cols].mean()
# Compute trend on yearly mean of all plots (average across plots)
years = annual_mean.index.values
annual_avg = annual_mean.mean(axis=1).values
slope, intercept, r_value, p_value, std_err = linregress(years, annual_avg)
print('Slope:', slope, '°C/yr')
print('p-value:', p_value)
print('Intercept:', intercept)
print('Annual average first 5 years:', annual_avg[:5])
print('Annual average last 5 years:', annual_avg[-5:])
