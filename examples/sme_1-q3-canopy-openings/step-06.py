# Step 6 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-06.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
DATA = (OUT / '../../data/answer-cache').resolve()           # downloaded tables: DATA / "hf001" / "<file>"
# ---- written by the model from here on ----
import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import ndimage
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv",encoding='latin-1')
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv").drop_duplicates('stem.tag').set_index('stem.tag')
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv").drop_duplicates('stem.tag').set_index('stem.tag')
co=pd.read_csv(DATA/"hf253"/"hf253-03-coordinates.csv").set_index('corner')
w=m.pivot_table(index='StemTag',columns='year',values='status',aggfunc='first')
cp=m.dropna(subset=['CP']).groupby('StemTag').CP.max()
fad=m.dropna(subset=['FAD']).groupby('StemTag').FAD.agg(lambda s:';'.join(s))
notes=m.dropna(subset=['Notes']).groupby('StemTag').Notes.agg(lambda s:' | '.join(s))
t=pd.DataFrame(index=w.index)
t['st19']=s19['df.status'].reindex(t.index); t['st14']=s14['df.status'].reindex(t.index)
t['gx']=s14.gx.reindex(t.index).fillna(s19.gx.reindex(t.index)); t['gy']=s14.gy.reindex(t.index).fillna(s19.gy.reindex(t.index))
t['dbh']=s19.dbh.reindex(t.index).fillna(s14.dbh.reindex(t.index))
t['cp']=cp.reindex(t.index); t['sp']=s14.sp.reindex(t.index).fillna(s19.sp.reindex(t.index))
isdead=lambda v: isinstance(v,str) and v.startswith('D')
dd=pd.concat({y:w[y].map(isdead) for y in [2021,2022,2023,2024]},axis=1)
t['base_alive']=(t.st19=='alive')|((t.st19.isna()|(t.st19=='missing'))&(t.st14=='alive'))
t['died']=t.base_alive & dd.any(axis=1)
t['ba']=np.pi*(t.dbh/200)**2
can=t[t.base_alive&(t.cp>=3)].dropna(subset=['gx','gy']).copy()
cell=10; nx,ny=70,50
ix=np.clip((can.gx//cell).astype(int),0,nx-1); iy=np.clip((can.gy//cell).astype(int),0,ny-1)
base=np.zeros((nx,ny)); dead=np.zeros((nx,ny))
np.add.at(base,(ix,iy),can.ba); np.add.at(dead,(ix,iy),can.ba*can.died)
frac=np.divide(dead,base,out=np.full_like(base,np.nan),where=base>0)
g=(np.nan_to_num(frac)>=0.5)&(dead>0)
lab,n=ndimage.label(g,structure=np.ones((3,3)))
sizes=ndimage.sum(g,lab,range(1,n+1))*100
print('n clusters',n,'size distribution m2:',np.sort(sizes)[::-1][:8])
def ll(x,y):
    sw,se,nw,ne=[co.loc[k,['latitude','longitude']].values for k in ['SW','SE','NW','NE']]
    u,v=x/700,y/500
    return (1-u)*(1-v)*sw+u*(1-v)*se+(1-u)*v*nw+u*v*ne
fig,ax=plt.subplots(figsize=(10,7.5))
im=ax.imshow(frac.T,origin='lower',extent=[0,700,0,500],cmap='YlOrRd',vmin=0,vmax=1)
plt.colorbar(im,ax=ax,label='Fraction of canopy basal area (CP>=3, dbh>=10 cm) dead by 2024',shrink=0.8)
k=0
for i,s in enumerate(sizes):
    if s<1000: continue
    k+=1; b=i+1; xs,ys=np.where(lab==b)
    cx,cy=(xs.mean()+.5)*cell,(ys.mean()+.5)*cell
    sel=can[np.isin(ix*1000+iy,xs*1000+ys)]; ds=sel[sel.died]
    f=fad.reindex(ds.index).dropna().str.split(';').explode().str.strip().value_counts().head(5).to_dict()
    nt=notes.reindex(ds.index).dropna().head(6).tolist()
    lat,lon=ll(cx,cy)
    print(f'Gap {k}: {s:.0f} m2 ({s/1e4:.2f} ha); centre gx {cx:.0f} m, gy {cy:.0f} m; lat {lat:.5f}, lon {lon:.5f}; canopy BA lost {ds.ba.sum():.1f}/{sel.ba.sum():.1f} m2 ({100*ds.ba.sum()/sel.ba.sum():.0f}%), {len(ds)} of {len(sel)} canopy trees; red pine share of lost BA {ds[ds.sp=="pinure"].ba.sum()/ds.ba.sum():.2f}')
    print('   FAD codes:',f); print('   notes:',nt)
    ax.contour(np.arange(nx)*cell+5,np.arange(ny)*cell+5,(lab==b).T.astype(float),levels=[0.5],colors='blue',linewidths=2)
    ax.text(cx+12,cy+12,f'Gap {k}\n{s/1e4:.2f} ha',color='blue',fontsize=10,weight='bold')
ax.set_xlabel('gx: metres east of SW plot corner'); ax.set_ylabel('gy: metres north of SW plot corner')
ax.set_title('Canopy openings >=0.1 ha formed 2019-2024 in the 35-ha ForestGEO megaplot\n(10x10 m cells where >=50% of canopy basal area died; blue = clusters >=1000 m2)')
fig.text(0.01,0.01,'Data: HF253 (2014, 2018-19 stem census, coordinates) + HF453 (2021-2024 annual mortality survey). Grey/white = no canopy trees (e.g. swamp).',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/'megaplot_gaps.png',dpi=130)
# hemlock context
print('hemlock canopy deaths',int((can.died&(can.sp=='tsugca')).sum()),'red pine canopy deaths',int((can.died&(can.sp=='pinure')).sum()))
rp=can[can.sp=='pinure']; print('red pine canopy BA lost frac',round(rp[rp.died].ba.sum()/rp.ba.sum(),2), 'n red pine canopy trees',len(rp))
