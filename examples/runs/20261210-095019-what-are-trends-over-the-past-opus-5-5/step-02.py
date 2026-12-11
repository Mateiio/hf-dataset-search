# Step 2 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-02.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
import pandas as pd, numpy as np, statsmodels.api as sm
from scipy import stats
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv")
f=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv"); f['date']=pd.to_datetime(f['date'])
f['Year']=f.date.dt.year; f['Month']=f.date.dt.month
f.loc[f['f.s10t']=='M','s10t']=np.nan
def annual(df,col,minday=20,minmon=10):
    mm=df.groupby(['Year','Month'])[col].agg(['mean','count']).reset_index()
    mm=mm[mm['count']>=minday]
    clim=mm.groupby('Month')['mean'].mean()
    mm['anom']=mm['mean']-mm['Month'].map(clim)
    a=mm.groupby('Year').agg(anom=('anom','mean'),nmon=('anom','size'))
    a=a[a.nmon>=minmon]
    return a, clim.mean()
def trend(a,y0,y1,lab):
    a=a[(a.index>=y0)&(a.index<=y1)]
    x=a.index.values.astype(float); y=a.anom.values
    m=sm.OLS(y,sm.add_constant(x)).fit(cov_type='HAC',cov_kwds={'maxlags':2})
    ci=m.conf_int()[1]
    ts=stats.theilslopes(y,x); tau,p=stats.kendalltau(x,y)
    print(f"{lab} {int(x.min())}-{int(x.max())} n={len(x)} OLS slope={m.params[1]*10:.3f} C/decade 95%CI [{ci[0]*10:.3f},{ci[1]*10:.3f}] p={m.pvalues[1]:.4f}; TheilSen={ts[0]*10:.3f} C/dec; MK tau={tau:.2f} p={p:.4f}")
    return m
out={}
for col in ['avg.cont','avg.dcon']:
    a,base=annual(d,col); out[col]=a
    print(col,'years kept',list(a.index),'dropped',sorted(set(range(1992,2024))-set(a.index)),'climatological mean',round(base,2))
    trend(a,1994,2023,col)
    trend(a,1992,2023,col)
a1,base1=annual(f,'s10t'); out['s10t']=a1
print('hf001 s10t years kept',list(a1.index),'clim mean',round(base1,2))
trend(a1,2002,2025,'hf001 s10t')
trend(a1,2002,2023,'hf001 s10t')
trend(out['avg.cont'],2002,2023,'hf005 control')
# overlap comparison
j=out['avg.cont'][['anom']].join(a1[['anom']],lsuffix='_ph',rsuffix='_fm',how='inner')
print('overlap years',len(j),'corr',round(j.corr().iloc[0,1],2))
j['diff']=j.anom_ph-j.anom_fm
print(j.round(2).to_string())
# air temp context
fa,_=annual(f,'airt'); trend(fa,2002,2025,'hf001 air temp')
# period means
c=out['avg.cont']
print('control anom mean 1994-2005:',round(c.loc[1994:2005,'anom'].mean(),2),' 2006-2023:',round(c.loc[2006:2023,'anom'].mean(),2))
print('control anom mean 1994-2010:',round(c.loc[1994:2010,'anom'].mean(),2),' 2011-2023:',round(c.loc[2011:2023,'anom'].mean(),2))
print(c.round(2).to_string())
