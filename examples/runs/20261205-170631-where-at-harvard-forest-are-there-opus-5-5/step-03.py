# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import ndimage
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv")
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
co=pd.read_csv(DATA/"hf253"/"hf253-03-coordinates.csv"); print(co)
# stems alive in 2019 census with dbh>=10
a19=s19[(s19['df.status']=='alive')&(s19.dbh>=10)][['stem.tag','sp','gx','gy','dbh']].copy()
print("alive >=10cm in 2019 census:",len(a19))
st=m.pivot(index='StemTag',columns='year',values='status')
dead=st.apply(lambda r: next((y for y in [2021,2022,2023,2024] if str(r[y]).startswith('D')),np.nan),axis=1)
a19['dyear']=a19['stem.tag'].map(dead)
a19['insurvey']=a19['stem.tag'].isin(st.index)
print("in hf453:",a19.insurvey.mean())
a19['ba']=np.pi*(a19.dbh/200)**2
a19['died']=a19.dyear.notna()
print("died by 2024:",a19.died.sum(), "BA frac died:", a19.loc[a19.died,'ba'].sum()/a19.ba.sum())
print(a19[a19.died].groupby('sp').ba.agg(['count','sum']).sort_values('sum',ascending=False).head(8))
a19.to_csv(OUT/"a19.csv",index=False)
