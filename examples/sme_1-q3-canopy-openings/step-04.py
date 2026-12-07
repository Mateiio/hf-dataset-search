# Step 4 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----
import pandas as pd, numpy as np
from scipy import ndimage
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv",encoding='latin-1')
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv").drop_duplicates('stem.tag').set_index('stem.tag')
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv").drop_duplicates('stem.tag').set_index('stem.tag')
w=m.pivot_table(index='StemTag',columns='year',values='status',aggfunc='first')
cp=m.dropna(subset=['CP']).sort_values('year').groupby('StemTag').CP.max()
t=pd.DataFrame(index=w.index)
t['st19']=s19['df.status'].reindex(t.index); t['st14']=s14['df.status'].reindex(t.index)
t['gx']=s14.gx.reindex(t.index).fillna(s19.gx.reindex(t.index)); t['gy']=s14.gy.reindex(t.index).fillna(s19.gy.reindex(t.index))
t['dbh']=s19.dbh.reindex(t.index).fillna(s14.dbh.reindex(t.index))
t['cp']=cp.reindex(t.index)
t['sp']=s14.sp.reindex(t.index).fillna(s19.sp.reindex(t.index))
isdead=lambda v: isinstance(v,str) and v.startswith('D')
for y in [2021,2022,2023,2024]: t[f'd{y}']=w[y].map(isdead)
print(pd.crosstab(t.st19.fillna('NA'),t.d2021))
# baseline alive: alive at 2019 census, or (no 2019 record/stem_gone? ) alive 2014 & not in 2019 census (swamp)
t['base_alive']=(t.st19=='alive')|((t.st19.isna()|(t.st19=='missing'))&(t.st14=='alive'))
t['died']=t.base_alive & t[['d2021','d2022','d2023','d2024']].any(axis=1)
t['ba']=np.pi*(t.dbh/200)**2
print('baseline alive >=10cm stems',t.base_alive.sum(),'died 2019-2024',t.died.sum())
can=t[t.base_alive & (t.cp>=3)]
print('canopy (CP>=3) baseline',len(can),'died',can.died.sum(), 'BA m2 base',round(can.ba.sum(),1),'BA died',round(can[can.died].ba.sum(),1))
print('canopy deaths by species:'); print(can[can.died].groupby('sp').ba.agg(['size','sum']).sort_values('sum',ascending=False).head(8))
t.to_pickle(OUT/'trees.pkl')
