# Step 5 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, os
from scipy.stats import linregress
path = os.path.join(DATA, 'hf006', 'hf006-01-soil-respiration.csv')
# read relevant columns
cols = ['date', 'soilt']
df = pd.read_csv(path, usecols=cols)
# parse year
df['year'] = pd.to_datetime(df['date']).dt.year
annual = df.groupby('year')['soilt'].mean()
# compute regression
x = annual.index.values
y = annual.values
slope, intercept, r_value, p_value, std_err = linregress(x, y)
print('10cm (hf006) slope:', slope, '°C/yr')
print('intercept:', intercept)
print('p-value:', p_value)
print('annual means:', annual.head(), annual.tail())
