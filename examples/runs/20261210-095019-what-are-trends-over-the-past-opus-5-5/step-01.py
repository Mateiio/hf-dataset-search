# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, numpy as np
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
d['Date']=pd.to_datetime(d['Date'])
c=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
g=d.groupby('Year')
print(pd.DataFrame({'rows':g.size(),'cont_n':g['avg.cont'].count(),'months':g.apply(lambda x:x.loc[x['avg.cont'].notna(),'Month'].nunique()),
 'cont_mean':g['avg.cont'].mean().round(2),'dcon_mean':g['avg.dcon'].mean().round(2),'heat_mean':g['avg.heat'].mean().round(2),
 'nplots_min':g.apply(lambda x:(x[c].count()>200).sum())}).to_string())
# monthly missing per year
m=d.groupby(['Year','Month'])['avg.cont'].count().unstack()
print(m.to_string())
