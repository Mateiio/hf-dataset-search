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
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
dc=['plot3d','plot5d','plot9d','plot10d','plot13d','plot17d']
print((d['Date'].dt.year!=d['Year']).sum(),"year mismatches")
g=d.groupby('Year')
cov=pd.DataFrame({'rows':g.size(),'avgcont_n':g['avg.cont'].count(),'months':g['Month'].nunique(),
  'ctrl_mean':g['avg.cont'].mean().round(2),'dcon_mean':g['avg.dcon'].mean().round(2),'heat_mean':g['avg.heat'].mean().round(2)})
cov['ctrl_plots_n']=g[ctrl].count().min(axis=1)
print(cov.to_string())
# check avg.cont equals mean of control plots
print("avg.cont vs mean of plots diff:", (d['avg.cont']-d[ctrl].mean(axis=1)).abs().describe())
# monthly days present
m=d.groupby(['Year','Month'])['avg.cont'].count().unstack()
print(m.to_string())
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv")
f['date']=pd.to_datetime(f['date'])
f['y']=f.date.dt.year;f['m']=f.date.dt.month
print(f['f.s10t'].value_counts())
print(f.groupby(['y','m'])['s10t'].count().unstack().to_string())
