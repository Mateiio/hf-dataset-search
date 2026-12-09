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
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
w=m.pivot_table(index='StemTag',columns='year',values='status',aggfunc='first')
cp=m[m.year==2021].set_index('StemTag').CP
d=s19.set_index('stem.tag').loc[w.index,['sp','dbh','gx','gy','df.status']]
d=d.join(w).join(cp)
d=d[(d['df.status']=='alive')&d.dbh.notna()]
dead=lambda s: s.isin(['DS','DC','DN'])
d['dead24']=dead(d[2024]); d['dead21']=dead(d[2021])
d['ba']=np.pi*(d.dbh/200)**2
print('stems alive 2019 in survey', len(d), 'BA m2', d.ba.sum().round(1))
print('dead by 2021', d.dead21.sum(),'dead by 2024',d.dead24.sum())
print('BA lost by 2024 m2',d.loc[d.dead24,'ba'].sum().round(1), 'frac', (d.loc[d.dead24,'ba'].sum()/d.ba.sum()).round(3))
print('dead24 by species (BA m2):'); print(d[d.dead24].groupby('sp').ba.agg(['count','sum']).sort_values('sum',ascending=False).head(8).round(2))
can=d[(d.CP>=3)|(d.dbh>=25)]
print('canopy stems',len(can),'dead by 2024',can.dead24.sum())
# 10 m grid
for cell in [10,20]:
    nx,ny=int(700/cell),int(500/cell)
    d['ix']=np.clip((d.gx//cell).astype(int),0,nx-1); d['iy']=np.clip((d.gy//cell).astype(int),0,ny-1)
    g=d.groupby(['ix','iy']).apply(lambda t: pd.Series({'ba':t.ba.sum(),'lost':t.loc[t.dead24,'ba'].sum(),
        'can_live24':((t.CP>=3)|(t.dbh>=25))[~t.dead24].sum()}),include_groups=False)
    g['frac']=g.lost/g.ba
    print(cell,'m cells with data',len(g)); print(g.frac.describe(percentiles=[.5,.9,.95,.99]).round(3))
    print('cells frac>=0.5',(g.frac>=0.5).sum(),' >=0.75',(g.frac>=0.75).sum())
    g.to_csv(OUT/f"grid{cell}.csv")
d.to_csv(OUT/"stems.csv")
