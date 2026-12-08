# Step 4 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-04.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import ndimage
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
g=pd.read_csv(OUT.parent/ [p.name for p in OUT.parent.iterdir()][0] / "grid10.csv") if False else None
# recompute (nothing carries over)
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
w=m.pivot_table(index='StemTag',columns='year',values='status',aggfunc='first')
cp=m[m.year==2021].set_index('StemTag').CP
d=s19.set_index('stem.tag').loc[w.index,['sp','dbh','gx','gy','df.status']].join(w).join(cp)
d=d[(d['df.status']=='alive')&d.dbh.notna()]
d['dead24']=d[2024].isin(['DS','DC','DN']); d['ba']=np.pi*(d.dbh/200)**2
cell=10; nx,ny=70,50
d['ix']=np.clip((d.gx//cell).astype(int),0,nx-1); d['iy']=np.clip((d.gy//cell).astype(int),0,ny-1)
BA=np.zeros((ny,nx)); L=np.zeros((ny,nx))
np.add.at(BA,(d.iy,d.ix),d.ba); np.add.at(L,(d.iy,d.ix),d.ba*d.dead24)
# smooth 3x3 (30 m window) to represent canopy opening neighbourhood
BAs=ndimage.uniform_filter(BA,3,mode='constant'); Ls=ndimage.uniform_filter(L,3,mode='constant')
frac=np.where(BA>0,L/np.maximum(BA,1e-9),np.nan)
crit=(frac>=0.5)&(BA*100>=10)  # >=50% of 2019 BA (>=10 m2/ha baseline) dead by 2024
lab,n=ndimage.label(crit,structure=np.ones((3,3)))
co=pd.read_csv(DATA/"hf253"/"hf253-03-coordinates.csv").set_index('corner')
def ll(x,y):
    fx,fy=x/700,y/500
    lat=(1-fx)*(1-fy)*co.loc['SW','latitude']+fx*(1-fy)*co.loc['SE','latitude']+fx*fy*co.loc['NE','latitude']+(1-fx)*fy*co.loc['NW','latitude']
    lon=(1-fx)*(1-fy)*co.loc['SW','longitude']+fx*(1-fy)*co.loc['SE','longitude']+fx*fy*co.loc['NE','longitude']+(1-fx)*fy*co.loc['NW','longitude']
    return lat,lon
rows=[]
for k in range(1,n+1):
    iy,ix=np.where(lab==k); a=len(iy)*0.01
    if a>=0.05:
        cx,cy=(ix.mean()+.5)*10,(iy.mean()+.5)*10
        sub=d[(lab[d.iy,d.ix]==k)&d.dead24]
        sp=sub.groupby('sp').ba.sum().sort_values(ascending=False)
        lat,lon=ll(cx,cy)
        rows.append(dict(id=k,area_ha=round(a,2),cx=cx,cy=cy,xr=f"{ix.min()*10}-{ix.max()*10+10}",yr=f"{iy.min()*10}-{iy.max()*10+10}",
          lat=round(lat,5),lon=round(lon,5),BA19_m2ha=round(BA[iy,ix].sum()/a,1),lost_pct=round(100*L[iy,ix].sum()/BA[iy,ix].sum()),
          n_dead=len(sub),dead_ge25cm=(sub.dbh>=25).sum(),top_sp=", ".join(f"{s}:{v/sp.sum()*100:.0f}%" for s,v in sp.head(2).items()),
          dead21_share=round(sub[2021].isin(['DS','DC','DN']).mean(),2)))
r=pd.DataFrame(rows).sort_values('area_ha',ascending=False)
pd.set_option('display.width',250); print(r.to_string(index=False))
print('n patches>=0.1 ha:',(r.area_ha>=0.1).sum(),' total area',r.loc[r.area_ha>=0.1,'area_ha'].sum())
# sensitivity: threshold 0.75
crit2=(frac>=0.75)&(BA*100>=10); lab2,n2=ndimage.label(crit2,structure=np.ones((3,3)))
sz=np.bincount(lab2.ravel())[1:]*0.01; print('at >=75% loss: patches>=0.1 ha',(sz>=0.1).sum(), 'sizes',sorted(sz[sz>=0.05],reverse=True))
sz=np.bincount(lab.ravel())[1:]*0.01; print('>=50% loss sizes >=0.03',sorted(sz[sz>=0.03],reverse=True))
# figure
fig,ax=plt.subplots(figsize=(10,7.5))
im=ax.imshow(frac*100,origin='lower',extent=[0,700,0,500],cmap='magma_r',vmin=0,vmax=100)
plt.colorbar(im,ax=ax,label='% of 2019 live basal area (stems >=10 cm) dead by July 2024')
big=r[r.area_ha>=0.1]
for _,q in r.iterrows():
    ax.contour(np.arange(5,700,10),np.arange(5,500,10),(lab==q.id).astype(float),levels=[0.5],colors='cyan' if q.area_ha>=0.1 else 'grey',linewidths=1.5)
    ax.text(q.cx,q.cy+12,f"{q.area_ha} ha",color='blue' if q.area_ha>=0.1 else 'grey',fontsize=8,ha='center')
ax.set_xlabel('Plot x, m east of SW corner (42.53862 N, 72.17985 W)'); ax.set_ylabel('Plot y, m north of SW corner')
ax.set_title('Recent canopy-loss patches, Harvard Forest ForestGEO plot, 2019 to 2024\n(cyan: contiguous 10 m cells with >=50% basal area dead, >=0.1 ha; grey: 0.05-0.1 ha; white = no data/swamp)')
fig.text(0.01,0.01,'Data: hf253 (2018-19 census, stem maps), hf453 (2021-2024 mortality survey)',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/'canopy_loss_patches.png',dpi=130)
