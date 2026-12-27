# Step 5 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-05.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----

import pandas as pd, numpy as np
import statsmodels.api as sm
from scipy import stats
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
m=pd.read_csv(DATA/"hf001"/"hf001-06-daily-m.csv",parse_dates=['date'])
m=m[(m.date.dt.year>=2002)&(m.date.dt.year<=2025)]
a=m.groupby(m.date.dt.year)[['airt','s10t']].mean()
def fit(s,label):
    s=s.dropna(); y=s.index.values.astype(float)
    r=sm.OLS(s.values,sm.add_constant(y)).fit(cov_type='HAC',cov_kwds={'maxlags':1})
    ci=r.conf_int()[1]; print(f"{label}: {r.params[1]*10:.2f} C/dec (95% {ci[0]*10:.2f} to {ci[1]*10:.2f}) p={r.pvalues[1]:.3g}")
    return r
fit(a.airt,'Fisher air temp 2002-2025'); rs=fit(a.s10t,'Fisher soil 10cm 2002-2025')
d=pd.read_csv(DATA/"hf005"/"hf005-04-soil-temp.csv").dropna(subset=['doy'])
d['date']=pd.to_datetime(d.Year.astype(int).astype(str))+pd.to_timedelta(d.doy-1,unit='D')
ctrl=['plot2c','plot4c','plot7c','plot11c','plot14c','plot18c']
d['cont']=d[ctrl].mean(axis=1); g=d.dropna(subset=['cont'])
ag=g.groupby(g.date.dt.year).agg(mean=('cont','mean'),n=('cont','size'),mo=('Month','nunique'))
ag=ag[(ag.n>=292)&(ag.mo==12)]['mean']
rc=fit(ag,'hf005 control 5cm 1992-2023')
# mean of control 1992-2002 vs 2013-2023
print("hf005 control mean complete yrs 1992-2002:",round(ag.loc[:2002].mean(),2)," 2013-2023:",round(ag.loc[2013:].mean(),2))
fig,ax=plt.subplots(figsize=(9,5))
ax.plot(ag.index,ag.values,'o',color='tab:green',label='Prospect Hill soil warming control plots, 5 cm (hf005)')
yy=np.array([1992,2023.]); ax.plot(yy,rc.params[0]+rc.params[1]*yy,'--',color='tab:green',label=f'trend {rc.params[1]*10:.2f} °C/decade (likely inflated, see text)')
s=a.s10t; ax.plot(s.index,s.values,'s',color='tab:red',label='Fisher Met Station open field, 10 cm (hf001)')
yy=np.array([2002,2025.]); ax.plot(yy,rs.params[0]+rs.params[1]*yy,'-',color='tab:red',label=f'trend {rs.params[1]*10:.2f} °C/decade')
ax.set_xlabel('Year'); ax.set_ylabel('Annual mean soil temperature (°C)')
ax.set_title('Harvard Forest annual mean soil temperature, 1992-2025')
ax.legend(fontsize=8,loc='upper left'); fig.text(0.01,0.01,'Data: Harvard Forest hf005 (control plots 2,4,7,11,14,18), hf001 daily s10t; complete years only',fontsize=7,color='gray')
plt.tight_layout(); plt.savefig(OUT/"soil_temp_trends.png",dpi=120)
