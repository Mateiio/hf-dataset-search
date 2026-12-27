# Step 5 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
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
# all years 1991-2023
annual_full = annual[(annual['Year'] >= 1991) & (annual['Year'] <= 2023)]
x = annual_full['Year'].values
y = annual_full['avg.cont'].values
slope, intercept, r_value, p_value, std_err = linregress(x, y)
print('full years slope', slope)
print('full years slope per decade', slope*10)
print('p', p_value)
print('R2', r_value**2)
