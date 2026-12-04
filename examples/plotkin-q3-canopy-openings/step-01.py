# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----
import pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_colwidth',200)
p=pd.read_csv(DATA/"hf162"/"hf162-01-plots.csv")
print(p[['plot','name','treat','harv_date','acres','harvest_acres','comp','tree_ht_17','tree_ht_22','lat','long']].to_string())
for i,r in p.iterrows(): print(r.plot, r.treat, '|', r.notes_2017_2022)
