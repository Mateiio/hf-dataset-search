# Step 6 of an answer-agent run, written by claude-opus-5-5.
# Question: Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?
# Re-run on its own with:  python step-06.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import ndimage
a=pd.read_csv(OUT/"a.csv"); frac=np.load(OUT/"frac.npy")
s14=pd.read_csv(DATA/"hf253"/"hf253-05-stems-2014.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
# sensitivity: 8-connectivity and thresholds
for thr in [0.4,0.5,0.6,0.75]:
    for conn,name in [(None,'4-conn'),(np.ones((3,3)),'8-conn')]:
        lab,k=ndimage.label(frac>=thr,structure=conn)
        sz=np.bincount(lab.ravel())[1:]
        big=np.where(sz>=10)[0]+1
        cents=[(round(np.where(lab==L)[1].mean()*10+5),round(np.where(lab==L)[0].mean()*10+5),int(sz[L-1])) for L in big]
        print(f"thr {thr} {name}: clusters>=0.1ha (gx,gy,ncells10m): {cents}")
# moving 30x30 m window (0.09 ha) and 40x40 (0.16 ha) of pooled BA
tot=np.zeros((50,70)); dd=np.zeros((50,70))
np.add.at(tot,(a.iy,a.ix),a.ba); np.add.at(dd,(a.iy,a.ix),a.ba*a.died)
for w in [3,4]:
    T=ndimage.uniform_filter(tot,w,mode='constant')*w*w; D=ndimage.uniform_filter(dd,w,mode='constant')*w*w
    F=np.where(T>0,D/np.where(T>0,T,1),0)
    for thr in [0.5,0.75]:
        lab,k=ndimage.label(F>=thr)
        cents=[(round(np.where(lab==L)[1].mean()*10+5),round(np.where(lab==L)[0].mean()*10+5)) for L in range(1,k+1)]
        print(f"window {w*10}x{w*10} m, pooled BA loss>={thr}: {k} areas, centres {cents}, max loss {F.max():.2f}")
# deaths between census1 and census2 (2010-11 to 2018-19) for context
al14=s14[(s14['df.status']=='alive')&(s14.dbh>=10)]
d19=s19.set_index('stem.tag')['df.status']
x=al14.assign(st19=al14['stem.tag'].map(d19))
x['ba']=np.pi*(x.dbh/200)**2
print(x.st19.value_counts(dropna=False))
dead1=x[x.st19.isin(['stem dead','broken below'])]
print("BA died between censuses (m2):",round(dead1.ba.sum(),1),"by sp:",(dead1.groupby('sp').ba.sum().sort_values(ascending=False).head(4)).round(1).to_dict())
# figure
fig,ax=plt.subplots(figsize=(10,7.5))
im=ax.imshow(np.ma.masked_invalid(frac)*100,origin='lower',extent=[0,700,0,500],cmap='YlOrRd',vmin=0,vmax=100)
lab,k=ndimage.label(frac>=0.5); sz=np.bincount(lab.ravel())[1:]
for L in np.where(sz>=10)[0]+1:
    ax.contour((lab==L).astype(float),levels=[0.5],extent=[0,700,0,500],origin='lower',colors='blue',linewidths=2)
ax.set_xlabel('Plot x (m, east from SW corner)'); ax.set_ylabel('Plot y (m, north from SW corner)')
ax.set_title('Share of 2019 live basal area (trees >=10 cm DBH) dead by 2024, 10 m cells\nHarvard Forest ForestGEO 35-ha plot; blue = contiguous >=50% loss patches >=0.1 ha')
plt.colorbar(im,ax=ax,label='Basal area lost 2019-2024 (%)',shrink=0.8)
ax.annotate('Data: hf253 (2018-19 census), hf453 (2021-24 mortality survey). Grey/white = no live trees >=10 cm or not censused (central swamp).',(0,-0.12),xycoords='axes fraction',fontsize=8)
plt.tight_layout(); plt.savefig(OUT/"canopy_openings_megaplot.png",dpi=130)
