# Step 11 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-11.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
from scipy import stats
from pathlib import Path
file = DATA / 'hf018' / 'hf018-03-soil-temp.csv'
df = pd.read_csv(file, parse_dates=['datetime'])
annual = df.groupby('year')['ctrl.av'].agg(['mean','count']).reset_index()
annual = annual[annual['count']>0]
# Regression
x = annual['year'].values
y = annual['mean'].values
slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
print('slope', slope)
print('intercept', intercept)
print('r_value', r_value)
print('p_value', p_value)
print('r2', r_value**2)
print('change', y[-1] - y[0])
