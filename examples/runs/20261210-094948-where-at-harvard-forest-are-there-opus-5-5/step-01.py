# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd
b=pd.read_csv(DATA/"hf267"/"hf267-01-bird-survey.csv"); v=pd.read_csv(DATA/"hf267"/"hf267-02-vegetation.csv")
print("bird columns:",list(b.columns)); print("veg columns:",list(v.columns))
print("sites by year:\n",b.groupby('year')['site.id'].unique())
print("survey years range:",b.year.min(),b.year.max())
print("veg points per site:\n",v['site.id'].value_counts().sort_index())
