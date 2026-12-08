# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-05.py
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
cp=m.dropna(subset=['CP']).groupby('StemTag').CP.max()
t=pd.DataFrame(index=w.index)
t['st19']=s19['df.status'].reindex(t.index); t['st14']=s14['df.status'].reindex(t.index)
t['gx']=s14.gx.reindex(t.index).fillna(s19.gx.reindex(t.index)); t['gy']=s14.gy.reindex(t.index).fillna(s19.gy.reindex(t.index))
t['dbh']=s19.dbh.reindex(t.index).fillna(s14.dbh.reindex(t.index))
t['cp']=cp.reindex(t.index); t['sp']=s14.sp.reindex(t.index).fillna(s19.sp.reindex(t.index))
isdead=lambda v: isinstance(v,str) and v.startswith('D')
dd=pd.concat({y:w[y].map(isdead) for y in [2021,2022,2023,2024]},axis=1)
t['base_alive']=(t.st19=='alive')|((t.st19.isna()|(t.st19=='missing'))&(t.st14=='alive'))
t['died']=t.base_alive & dd.any(axis=1)
t['yrdied']=dd.idxmax(axis=1).where(t.died)
t['ba']=np.pi*(t.dbh/200)**2
can=t[t.base_alive&(t.cp>=3)].dropna(subset=['gx','gy']).copy()
for cell in [10,20]:
    nx,ny=700//cell,500//cell
    ix=np.clip((can.gx//cell).astype(int),0,nx-1); iy=np.clip((can.gy//cell).astype(int),0,ny-1)
    base=np.zeros((nx,ny)); dead=np.zeros((nx,ny)); ntr=np.zeros((nx,ny))
    np.add.at(base,(ix,iy),can.ba); np.add.at(dead,(ix,iy),can.ba*can.died); np.add.at(ntr,(ix,iy),can.died.astype(int))
    frac=np.divide(dead,base,out=np.zeros_like(base),where=base>0)
    print(f'--- {cell} m cells: median baseline canopy BA {np.median(base[base>0])/(cell*cell/1e4):.1f} m2/ha')
    for thr in [0.5,0.75]:
        g=(frac>=thr)&(dead>0)&(ntr>=1)
        lab,n=ndimage.label(g,structure=np.ones((3,3)))
        sizes=ndimage.sum(g,lab,range(1,n+1))*cell*cell
        big=[i+1 for i,s in enumerate(sizes) if s>=1000]
        print(f' thr {thr}: gap cells {g.sum()}, clusters {n}, largest {sizes.max() if n else 0:.0f} m2, clusters>=0.1ha {len(big)}')
        for b in big:
            xs,ys=np.where(lab==b)
            sel=can[np.isin(ix*1000+iy,(xs*1000+ys))]
            dsel=sel[sel.died]
            print(f'   cluster area {len(xs)*cell*cell} m2, gx {xs.min()*cell}-{(xs.max()+1)*cell} m, gy {ys.min()*cell}-{(ys.max()+1)*cell} m; canopy BA lost {dsel.ba.sum():.2f} of {sel.ba.sum():.2f} m2 ({len(dsel)} trees); species {dsel.groupby("sp").ba.sum().sort_values(ascending=False).round(2).head(3).to_dict()}; deaths by yr {dsel.yrdied.value_counts().sort_index().to_dict()}')
# overall canopy mortality 
print('canopy BA lost frac overall', round(can[can.died].ba.sum()/can.ba.sum(),3))
