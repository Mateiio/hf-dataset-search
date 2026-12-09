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
m=pd.read_csv(DATA/"hf453"/"hf453-01-tree-census-2021-2024.csv")
s19=pd.read_csv(DATA/"hf253"/"hf253-06-stems-2019.csv")
a=s19[(s19['df.status']=='alive')&(s19.dbh>=10)][['stem.tag','sp','gx','gy','dbh']].copy()
st=m.pivot(index='StemTag',columns='year',values='status')
isd=st.apply(lambda col: col.astype(str).str.startswith('D'))
first=isd.idxmax(axis=1).where(isd.any(axis=1))
a['dyear']=a['stem.tag'].map(first); a['died']=a.dyear.notna()
a['ba']=np.pi*(a.dbh/200)**2
c=10
a['ix']=np.clip((a.gx//c).astype(int),0,69); a['iy']=np.clip((a.gy//c).astype(int),0,49)
tot=np.zeros((50,70)); dd=np.zeros((50,70))
np.add.at(tot,(a.iy,a.ix),a.ba); np.add.at(dd,(a.iy,a.ix),a.ba*a.died)
frac=np.where(tot>0,dd/np.where(tot>0,tot,1),np.nan)
print("cells with live BA in 2019:",(tot>0).sum(),"of",tot.size)
print("mean live BA (>=10cm) m2/ha:",round(tot.sum()/((tot>0).sum()*0.01),1))
def latlon(cx,cy):
    lat=42.538618+(cy/500)*(42.543116-42.538618)+(cx/700)*(42.538408-42.538618)
    lon=-72.179849+(cx/700)*(-72.171335+72.179849)+(cy/500)*(-72.179646+72.179849)
    return lat,lon
res={}
for thr in [0.5,0.75]:
    g=(frac>=thr)
    lab,k=ndimage.label(g)
    sizes=ndimage.sum(g,lab,range(1,k+1))
    big=[i+1 for i,s in enumerate(sizes) if s>=10]
    res[thr]=(lab,big)
    print(f"\nthreshold {thr}: gap cells {g.sum()}, clusters {k}, clusters >=0.1 ha: {len(big)}")
    for L in big:
        yy,xx=np.where(lab==L)
        cx,cy=(xx.mean()+.5)*c,(yy.mean()+.5)*c
        sel=a[lab[a.iy,a.ix]==L]; dsel=sel[sel.died]
        dsp=(dsel.groupby('sp').ba.sum()/dsel.ba.sum()*100).sort_values(ascending=False)
        lat,lon=latlon(cx,cy)
        print(f" cl{L}: {len(xx)*c*c/1e4:.2f} ha, centre gx={cx:.0f} gy={cy:.0f} (lat {lat:.5f}, lon {lon:.5f}), gx {xx.min()*c}-{(xx.max()+1)*c}, gy {yy.min()*c}-{(yy.max()+1)*c}; BA2019 {sel.ba.sum():.2f} m2, died {dsel.ba.sum():.2f} m2 ({dsel.ba.sum()/sel.ba.sum()*100:.0f}%), stems died {len(dsel)}/{len(sel)}; dead BA % by sp {dict(dsp.head(3).round(0))}; first-dead yr {dsel.dyear.value_counts().sort_index().to_dict()}")
np.save(OUT/"frac.npy",frac); np.save(OUT/"lab50.npy",res[0.5][0])
a.to_csv(OUT/"a.csv",index=False)
