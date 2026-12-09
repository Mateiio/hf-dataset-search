# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
from scipy import ndimage
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
w=m.pivot_table(index='StemTag',columns='year',values='status',aggfunc='first')
d=s19.set_index('stem.tag').loc[w.index,['sp','dbh','gx','gy','df.status']].join(w)
d=d[(d['df.status']=='alive')&d.dbh.notna()]
d['dead24']=d[2024].isin(['DS','DC','DN']); d['ba']=np.pi*(d.dbh/200)**2
d['ix']=np.clip((d.gx//10).astype(int),0,69); d['iy']=np.clip((d.gy//10).astype(int),0,49)
BA=np.zeros((50,70)); L=np.zeros((50,70))
np.add.at(BA,(d.iy,d.ix),d.ba); np.add.at(L,(d.iy,d.ix),d.ba*d.dead24)
frac=np.where(BA>0,L/np.maximum(BA,1e-9),np.nan)
lab,n=ndimage.label((frac>=0.5)&(BA*100>=10),structure=np.ones((3,3)))
sz=np.bincount(lab.ravel())*0.01
fig,ax=plt.subplots(figsize=(10,7.2))
im=ax.imshow(frac*100,origin='lower',extent=[0,700,0,500],cmap='magma_r',vmin=0,vmax=100)
plt.colorbar(im,ax=ax,label='% of 2019 live basal area (stems >=10 cm) dead by July 2024')
for k in range(1,n+1):
    if sz[k]>=0.05:
        iy,ix=np.where(lab==k)
        ax.contour(np.arange(5,700,10),np.arange(5,500,10),(lab==k).astype(float),levels=[0.5],colors='cyan' if sz[k]>=0.1 else 'grey',linewidths=1.5)
        ax.text((ix.max()+1.5)*10,(iy.max()+.5)*10,f"{sz[k]:.2f} ha",color='blue' if sz[k]>=0.1 else 'dimgrey',fontsize=9,fontweight='bold')
ax.set_xlabel('Plot x, m east of SW corner (42.53862 N, 72.17985 W)'); ax.set_ylabel('Plot y, m north of SW corner')
ax.set_title('Canopy-loss patches 2019-2024, ForestGEO plot, Harvard Forest\ncyan: >=0.1 ha of contiguous 10 m cells with >=50% basal area dead; grey: 0.05-0.1 ha',fontsize=10)
fig.text(0.01,0.01,'Data: hf253 (2018-19 census, stem maps), hf453 (2021-2024 mortality survey). White = no data (central swamp).',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/'canopy_loss_patches.png',dpi=130)
print(sorted(sz[1:][sz[1:]>=0.05],reverse=True))
