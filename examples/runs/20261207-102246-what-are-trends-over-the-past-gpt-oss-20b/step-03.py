# Step 3 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
from scipy.stats import linregress
import pathlib

file = pathlib.Path(DATA) / 'hf005' / 'hf005-04-soil-temp.csv'
df = pd.read_csv(file)
annual = df.groupby('Year')['avg.cont'].mean().reset_index()
annual = annual[(annual['Year'] >= 1996) & (annual['Year'] <= 2023)]
print('annual length', len(annual))
# compute slope via numpy polyfit
x = annual['Year'].values
y = annual['avg.cont'].values
coef = np.polyfit(x, y, 1)
print('np.polyfit slope', coef[0])
# linear regression
slope, intercept, r_value, p_value, std_err = linregress(x, y)
print('linregress slope', slope)
# compute difference between first and last
print('diff', y[-1]-y[0])
print('years difference', x[-1]-x[0])
print('slope per year from diff', (y[-1]-y[0])/(x[-1]-x[0]))
