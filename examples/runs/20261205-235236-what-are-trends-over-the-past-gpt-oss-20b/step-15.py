# Step 15 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-15.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
from pathlib import Path

path = DATA / "hf005" / "hf005-04-soil-temp.csv"
df = pd.read_csv(path)
# Add a column for the year extracted from Date string
# For safety, parse Date as datetime
# Use pandas to parse date

# But some dates may be strings like '2001-01-16'
# Let's convert
try:
    df['Date_parsed'] = pd.to_datetime(df['Date'], errors='coerce')
except Exception as e:
    print('Error parsing dates:', e)

# Extract year from Date
df['Date_year'] = df['Date_parsed'].dt.year
# Check mismatch
mismatch = df[df['Year'] != df['Date_year']]
print('Total rows:', len(df))
print('Rows with mismatch between Year and Date_year:', mismatch.shape[0])
print('Percentage mismatch:', mismatch.shape[0]/len(df)*100)
# Group by Year to see mismatch counts per year
mismatch_counts = mismatch.groupby('Year').size().sort_values(ascending=False)
print('Mismatch counts per year:')
print(mismatch_counts)
# Show years with >10 mismatches
print('Years with >10 mismatches:')
print(mismatch_counts[mismatch_counts > 10])
