# Step 17 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-17.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
path = DATA / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
# parse date
df['Date_parsed'] = pd.to_datetime(df['Date'], errors='coerce')
df['Date_year'] = df['Date_parsed'].dt.year
# mismatch counts per year
df['mismatch'] = df['Year'] != df['Date_year']
# counts
per_year_counts = df.groupby('Year').size()
per_year_mismatch = df.groupby('Year')['mismatch'].sum()
perc_mismatch = per_year_mismatch / per_year_counts * 100
# Print mismatch percentages
print(perc_mismatch.sort_values(ascending=False).head(20))
