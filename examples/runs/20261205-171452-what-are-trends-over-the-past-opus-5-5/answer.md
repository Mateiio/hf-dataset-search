# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Harvard Forest soils have warmed over the past three decades, most likely by about 0.4 °C per decade. The best record is the Fisher Met Station (hf001), which measures at 10 cm depth in an open field. A linear trend fitted to its annual means, 2002 to 2025 (24 complete years), gives +0.41 ± 0.10 °C/decade (SE, p = 0.0003; Sen slope 0.46 °C/decade). Its annual mean rose from 10.68 °C in 2002 to a high of 11.99 °C in 2024, matching the air-temperature trend of +0.43 ± 0.11 °C/decade for 1992 to 2023 (hf300). The only record covering the full 30 years is the average of the six unheated control plots in the Prospect Hill Soil Warming Experiment (hf005, 5 cm depth). It shows a steeper +0.89 ± 0.16 °C/decade for 1992 to 2023 (22 complete years, p < 0.001), with the five earliest complete years averaging 8.43 °C and the five latest 10.43 °C. Warming was fastest in winter (+1.24 °C/decade) and autumn (+1.20 °C/decade) and slowest in summer (+0.51 °C/decade). However, that steeper rate is probably inflated. Compared with the Fisher station, the control plots gained an extra 0.62 °C/decade (p = 0.003) over the years both ran, and their year-to-year swings barely line up with Fisher's (r = 0.15). So I'd treat about 0.4 °C/decade as the more reliable figure and the hf005 rate as an upper bound.

![Figure 1](soil_temp_trends.png)

**Can the data answer it?** Yes

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-06-daily-m.csv | 2001 to 2025 |
| 3 | [hf300](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF300) Harvard Forest Climate Data since 1964 | hf300-01-annual-m.csv | 1964 to 2025 |

## Caveats

1. The Date column in hf005's soil-temperature table is scrambled after 2001 (day and month appear swapped and dates repeat), so I rebuilt dates from the Year and day-of-year columns.
2. hf005 control-plot data are missing for most of 1999 to 2005, plus 1994, 2010 and 2012. Only years with all 12 monthly means are used (each month needs at least 20 days). Counting years with at least 10 months gives a similar +0.93 °C/decade.
3. hf005 has a probable instrument problem: it drifts relative to the Fisher station and runs warm in 2011 to 2016. Its full-period trend is probably too high, and for 2006 to 2023 alone it is not significant (+0.32 °C/decade, p = 0.39).
4. The two records come from different settings (forest floor at 5 cm vs open field at 10 cm), so their absolute temperatures differ. No single homogeneous soil-temperature record covers the full 30 years.
5. Fisher station days flagged missing (M) were dropped; days flagged estimated (E) were kept.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.3 s |
| 2 | [step-02.py](step-02.py) | ran, 1.3 s |
| 3 | [step-03.py](step-03.py) | ran, 1.3 s |
| 4 | [step-04.py](step-04.py) | ran, 0.6 s |
| 5 | [step-05.py](step-05.py) | ran, 0.7 s |
| 6 | [step-06.py](step-06.py) | ran, 1.6 s |
| 7 | [step-07.py](step-07.py) | ran, 1.8 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 33 of 33.

## Run details

- Asked: 2026-12-05 17:14
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 13, tool calls: 17, scripts: 7, time: 102 s
- Tokens: 28 input, 235,018 read from cache, 33,217 written to cache, 9,437 output
- Estimated cost: $0.40 (list prices in answer/config.py; check current pricing)
- Ended: answered
