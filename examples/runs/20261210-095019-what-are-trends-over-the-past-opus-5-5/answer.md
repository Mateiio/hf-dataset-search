# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Soil at Harvard Forest has warmed over the past 30 years. The longest record is the mean of the 6 unheated control plots at 5 cm in the Prospect Hill Soil Warming Experiment (hf005). There, annual soil temperature rose 0.92 °C per decade from 1994 to 2023 (95% CI 0.56 to 1.28 °C per decade; Theil-Sen slope 0.86 °C per decade; Mann-Kendall p = 0.0002; 26 usable years). The 6 disturbance-control plots show a similar 0.77 °C per decade. The Fisher met station (hf001) measures soil at 10 cm in an open field and gives an independent check: it warmed 0.41 °C per decade from 2002 to 2025 (95% CI 0.25 to 0.58 °C per decade; Mann-Kendall p = 0.0003), about the same as the station's air temperature trend of 0.41 °C per decade. For each series, I removed the seasonal cycle by converting monthly means to anomalies, averaged them into annual values, and fitted a linear trend with autocorrelation-robust (Newey-West) errors, leaving out years with fewer than 10 complete months.

![Figure 1](soil_temp_trends.png)

**Can the data answer it?** Yes

**Main result:** 0.918 °C per decade (soil temperature at 5 cm, mean of 6 control plots, linear trend of annual anomalies; hf005, 1994 to 2023)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-06-daily-m.csv | 2001 to 2026 |

## Caveats

1. The hf005 control plots have gaps. Years 1999, 2004, 2005 and 2012 had fewer than 10 complete months and were left out.
2. The hf005 controls ran about 1.4 to 2.5 °C warmer than the Fisher station's anomalies in 2011 to 2016. In the years both records cover (2002 to 2023), the two agree only weakly (r = 0.37). That warm stretch, which may come from an instrument or calibration problem, makes the hf005 slope steeper. A more conservative estimate of warming is roughly 0.4 to 0.9 °C per decade.
3. The Fisher station sits in an open field at 10 cm depth, and the hf005 plots are under forest at 5 cm, so their absolute temperatures differ. Only their anomalies are compared.
4. No single soil temperature record covers the full 30 years through 2025. The hf005 record ends in 2023, and hf001 starts in 2001.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.6 s |
| 2 | [step-02.py](step-02.py) | ran, 5.6 s |
| 3 | [step-03.py](step-03.py) | ran, 2.7 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 24 of 24.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf001, hf005 |
| 3 | Numbers traced | 24 of 24 |
| 4 | Scripts failed | 0 |
| 5 | Time | 57 s |
| 6 | Estimated cost | $0.24 |

## Run details

- Asked: 2026-12-10 09:50
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 7, tool calls: 11, scripts: 3, time: 57 s
- Tokens: 16 input, 92,379 read from cache, 23,081 written to cache, 5,379 output
- Estimated cost: $0.24 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
