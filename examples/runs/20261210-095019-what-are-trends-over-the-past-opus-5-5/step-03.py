# Step 3 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-03.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv"); f['date']=pd.to_datetime(f['date'])
f['Year']=f.date.dt.year; f['Month']=f.date.dt.month; f.loc[f['f.s10t']=='M','s10t']=np.nan
def annual(df,col):
    mm=df.groupby(['Year','Month'])[col].agg(['mean','count']).reset_index(); mm=mm[mm['count']>=20]
    mm['anom']=mm['mean']-mm.Month.map(mm.groupby('Month')['mean'].mean())
    a=mm.groupby('Year').agg(anom=('anom','mean'),n=('anom','size')); return a[a.n>=10]
a=annual(d,'avg.cont').loc[1994:2023]; b=annual(f,'s10t').loc[2002:2025]
fig,ax=plt.subplots(figsize=(9,5))
for s,c,l in [(a,'tab:brown','Prospect Hill warming expt., 6 control plots, 5 cm (hf005)'),(b,'tab:blue','Fisher met station, open field, 10 cm (hf001)')]:
    ax.plot(s.index,s.anom,'o-',color=c,label=l)
    p=np.polyfit(s.index,s.anom,1); ax.plot(s.index,np.polyval(p,s.index),'--',color=c)
    print(l,'slope/decade',round(p[0]*10,3))
ax.axhline(0,color='grey',lw=.5)
ax.set_xlabel('Year'); ax.set_ylabel('Annual soil temperature anomaly (°C)\n(mean of monthly anomalies)')
ax.set_title('Harvard Forest soil temperature, 1994-2025')
ax.legend(loc='upper left',fontsize=9)
fig.text(0.01,0.01,'Data: HF005 (avg.cont), HF001 (s10t). Years with <10 complete months omitted; dashed = OLS trend.',fontsize=7)
plt.tight_layout(); plt.savefig(OUT/'soil_temp_trends.png',dpi=130)
