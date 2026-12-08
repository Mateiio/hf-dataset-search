# Step 4 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-04.py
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

path = DATA / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
annual = df.groupby('Year')['avg.cont'].mean().reset_index()
annual = annual.sort_values('Year')
print(annual.head(5))
print(annual.tail(5))

x = annual['Year'].values
y = annual['avg.cont'].values
slope, intercept, r_value, p_value, std_err = stats.linregress(x, y)
print('slope:', slope)
