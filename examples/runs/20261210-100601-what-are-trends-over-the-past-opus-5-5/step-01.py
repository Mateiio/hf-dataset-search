# Step 1 of an answer-agent run, written by claude-opus-5-5.
# Question: What are trends over the past 30 years in soil temperatures at the Harvard Forest?
# Re-run on its own with:  python step-01.py
from pathlib import Path

OUT = Path(__file__).resolve().parent          # this run's folder: save figures here
# downloaded tables: DATA / "hf001" / "<file>", in the repository's data/answer-cache
DATA = next((p / "data" / "answer-cache" for p in OUT.parents if (p / "data" / "answer-cache").is_dir()),
            (OUT / '../../data/answer-cache').resolve())
# ---- written by the model from here on ----
# Written by the trend_over_years tool (hf_analyst/trend.py) from these choices:
DATASET = 'hf005'
TABLE = 'hf005-04-soil-temp.csv'
VALUE = 'avg.cont'
UNIT = '°C'
YEAR_COL = 'Year'
DATE_COL = 'Date'
MONTH_COL = 'Month'
KEEP = {}
GROUP_COL = None
MONTHS = None
FIRST_YEAR = None
LAST_YEAR = None
MIN_FRACTION = 0.8
MIN_YEARS = 5
MISSING_CODES = [-9999, -999, -99.9, -99, 9999]

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.stattools import durbin_watson

label = f"{VALUE} ({UNIT})" if UNIT else VALUE
df = pd.read_csv(DATA / DATASET / TABLE, low_memory=False)
print(f"Table {DATASET}/{TABLE}: {len(df)} rows")
for col, wanted in KEEP.items():
    df = df[df[col].astype(str).str.strip().isin(wanted)]
    print(f"Kept rows where {col} is one of {wanted}: {len(df)} rows")

value = pd.to_numeric(df[VALUE], errors="coerce")
coded = value.isin(MISSING_CODES)
if coded.any():
    print(f"Missing-value codes {MISSING_CODES} in {VALUE}: {int(coded.sum())} rows, treated as gaps")
value = value.mask(coded)

date = None
if DATE_COL:
    raw = df[DATE_COL]
    as_number = pd.to_numeric(raw, errors="coerce")
    if as_number.notna().mean() > 0.9 and as_number.dropna().between(1000, 3000).all():
        # a "date" that is just the year (annual tables): read it as a year, not as
        # nanoseconds after 1970
        date = pd.to_datetime(as_number.astype("Int64").astype(str), format="%Y", errors="coerce")
    else:
        date = pd.to_datetime(raw.astype(str), errors="coerce")
if YEAR_COL:
    year = pd.to_numeric(df[YEAR_COL], errors="coerce")
    if DATE_COL:
        both = date.notna() & year.notna()
        differ = both & (date.dt.year != year)
        print(f"Year from {YEAR_COL}. {DATE_COL} gives a different year in "
              f"{differ.sum() / max(both.sum(), 1):.1%} of rows ({int(differ.sum())} of {int(both.sum())})")
else:
    year = date.dt.year
    print(f"Year from {DATE_COL}")

data = pd.DataFrame({"year": year, "value": value})
if MONTH_COL:
    data["month"] = pd.to_numeric(df[MONTH_COL], errors="coerce")
elif DATE_COL:
    data["month"] = date.dt.month
if GROUP_COL:
    data["group"] = df[GROUP_COL].astype(str)
if MONTHS:
    data = data[data["month"].isin(MONTHS)]
    print(f"Months kept: {MONTHS}")
data = data.dropna(subset=["year", "value"])
data["year"] = data["year"].astype(int)
if FIRST_YEAR is not None:
    data = data[data["year"] >= FIRST_YEAR]
if LAST_YEAR is not None:
    data = data[data["year"] <= LAST_YEAR]
print(f"Rows with a value and a year: {len(data)}, years {data['year'].min()} to {data['year'].max()}")

per = data.groupby("year").agg(rows=("value", "size"))
if GROUP_COL:
    group_means = data.groupby(["year", "group"])["value"].mean()
    per["groups"] = group_means.groupby("year").size()
    per["mean"] = group_means.groupby("year").mean()
else:
    per["mean"] = data.groupby("year")["value"].mean()
if "month" in data:
    per["months"] = data.groupby("year")["month"].nunique()

# Completeness rule: which years count
need_rows = int(np.ceil(MIN_FRACTION * per["rows"].median()))
per["complete"] = per["rows"] >= need_rows
rule = [f"at least {need_rows} rows ({MIN_FRACTION:.0%} of the median {per['rows'].median():.0f})"]
if "months" in per and (MONTHS or per["months"].median() >= 12):   # not for annual tables
    need_months = len(MONTHS) if MONTHS else 12
    per["complete"] &= per["months"] >= need_months
    rule.append(f"all {need_months} months")
if GROUP_COL:
    need_groups = int(np.ceil(MIN_FRACTION * per["groups"].max()))
    per["complete"] &= per["groups"] >= need_groups
    rule.append(f"at least {need_groups} of {per['groups'].max()} groups ({GROUP_COL})")
print("Completeness rule: a year counts if it has " + ", ".join(rule))
print()
print("Annual means:")
print(per.round(4).to_string())
dropped = per.index[~per["complete"]].tolist()
print(f"Incomplete years left out: {dropped if dropped else 'none'}")

good = per[per["complete"]]
x, y = good.index.to_numpy(dtype=float), good["mean"].to_numpy(dtype=float)
print(f"Complete years: {len(good)}, {int(x.min()) if len(x) else '-'} to {int(x.max()) if len(x) else '-'}")
if len(good) < MIN_YEARS:
    print(f"Fewer than {MIN_YEARS} complete years: no trend fitted.")
    raise SystemExit(0)

X = sm.add_constant(x)
ols = sm.OLS(y, X).fit()
hac = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": 1})
slope = ols.params[1]
lo, hi = hac.conf_int(0.05)[1]
ts = stats.theilslopes(y, x, 0.95)
tau, mk_p = stats.kendalltau(x, y)
resid = ols.resid
lag1 = float(np.corrcoef(resid[:-1], resid[1:])[0, 1]) if len(resid) > 2 else float("nan")
unit_y = f"{UNIT} per year" if UNIT else "per year"
unit_d = f"{UNIT} per decade" if UNIT else "per decade"

print()
print(f"Linear trend (OLS) on {len(good)} annual means, {int(x.min())} to {int(x.max())}:")
print(f"  slope {slope:.4g} {unit_y} = {slope * 10:.4g} {unit_d}")
print(f"  95% interval allowing for autocorrelation (Newey-West, lag 1): {lo:.4g} to {hi:.4g} {unit_y}"
      f" = {lo * 10:.4g} to {hi * 10:.4g} {unit_d}")
print(f"  p = {hac.pvalues[1]:.3g} (Newey-West); p = {ols.pvalues[1]:.3g} (ordinary); R^2 = {ols.rsquared:.3f}")
print(f"Theil-Sen slope: {ts.slope:.4g} {unit_y} = {ts.slope * 10:.4g} {unit_d}"
      f" (95% interval {ts.low_slope:.4g} to {ts.high_slope:.4g} {unit_y})")
print(f"Mann-Kendall test: Kendall's tau = {tau:.3f}, p = {mk_p:.3g}")
print(f"Residuals: lag-1 autocorrelation = {lag1:.3f}, Durbin-Watson = {durbin_watson(resid):.3f}")
clear = hac.pvalues[1] < 0.05 and mk_p < 0.05 and np.sign(slope) == np.sign(tau)
direction = ("up" if slope > 0 else "down") if clear else "no clear change"
print(f"Direction: {direction} (up or down only if both tests give p < 0.05 and agree)")
print(f"Change over the complete years, from the linear trend: {slope * (x.max() - x.min()):.4g} {UNIT}".rstrip())

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(x, y, "o", color="tab:blue", label="annual mean (complete years)")
bad = per[~per["complete"]]
if len(bad):
    ax.plot(bad.index, bad["mean"], "o", mfc="none", color="tab:gray", label="incomplete year (left out)")
ax.plot(x, ols.params[0] + slope * x, "--", color="tab:red",
        label=f"linear trend {slope * 10:.3g} {unit_d}")
ax.plot(x, ts.intercept + ts.slope * x, ":", color="black",
        label=f"Theil-Sen {ts.slope * 10:.3g} {unit_d}")
ax.set_xlabel("Year")
ax.set_ylabel(label)
ax.set_title(f"{label}: annual means and trend, {int(x.min())} to {int(x.max())}")
ax.legend(fontsize=8)
fig.text(0.01, 0.01, f"Data: Harvard Forest {DATASET}, {TABLE}", fontsize=7, color="gray")
fig.tight_layout()
name = f"trend-{DATASET}-{VALUE}".replace("/", "-").replace(" ", "-") + ".png"
fig.savefig(OUT / name, dpi=120)
print(f"Figure: {name}")
