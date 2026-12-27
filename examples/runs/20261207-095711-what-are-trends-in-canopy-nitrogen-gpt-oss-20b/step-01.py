# Step 1 of an answer-agent run, written by ollama:gpt-oss:20b.
# Question: What are trends in canopy nitrogen over time at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "answer").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
import numpy as np
from pathlib import Path
path=Path('DATA')/'hf297'/'hf297-01-pine-site-data.csv'
df=pd.read_csv(path)
print('Columns:',df.columns.tolist())
print('N columns containing nitrogen or N?',[c for c in df.columns if 'n' in c.lower() or 'nitrogen' in c.lower()])
print('Head of df:')
print(df.head())
