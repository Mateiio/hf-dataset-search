# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

I read the question as asking about trends in annual mean soil temperature. Both of Harvard Forest's long soil records show warming. Under the forest, the six unheated control plots of the Prospect Hill Soil Warming Experiment (hf005, 5 cm depth) warmed by 0.93 °C per decade (±0.15 SE, p<0.0001, Theil-Sen 0.87 °C per decade) over 1992 to 2023. That estimate uses 28 years with at least 10 complete months, and each annual value is the average of monthly anomalies, which allows for months with missing data. Warming was strongest in winter (1.23 °C per decade) and autumn (1.14 °C per decade) and weakest in summer (0.51 °C per decade, p=0.016). The Fisher met station (hf001, 10 cm depth, open field) warmed by a more modest 0.41 °C per decade (±0.10 SE, p=0.0003) over 2002 to 2025, about the same rate as air temperature (0.41 °C per decade over the same years in hf300). The forest-plot rate is probably inflated: most of it comes from a jump of about 2 °C in the mid-2000s (mean anomaly -1.17 °C in 1992 to 2003 versus +0.77 °C in 2006 to 2023), there is no significant trend within either period, and the rate for individual plots ranges from 0.42 to 1.79 °C per decade. So the safest summary is that soils warmed by roughly 0.4 °C per decade, similar to the air, with the larger forest-plot figure treated as an upper bound.

![Figure 1](soil_temp_trends.png)

**Can the data answer it?** Yes

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-04-monthly-m.csv | 2001 to 2025 |

## Caveats

1. The hf005 Date column is wrong for many rows after 2012 (the dates appear to be misread), so I rebuilt the dates from the Year and day-of-year columns. Without this fix, the 2001 to 2012 years mix in later data.
2. The hf005 control-plot record has gaps, mainly in 1994, 1999, 2004, 2005 and 2012. Years with fewer than 10 complete months were left out.
3. The jump in the hf005 control plots in the mid-2000s, together with the growing spread between plots after 2010 (SD 0.5 to 1.6 °C) and the weak agreement with the Fisher station in overlapping years (r=0.38), points to sensor or system changes. I found no metadata confirming this, so the 0.93 °C per decade rate is uncertain.
4. The Fisher station record covers 24 years (2002 to 2025), not 30, from one sensor at 10 cm in an open field.
5. Both records come from the Prospect Hill tract only.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.2 s |
| 2 | [step-02.py](step-02.py) | ran, 0.6 s |
| 3 | [step-03.py](step-03.py) | ran, 0.8 s |
| 4 | [step-04.py](step-04.py) | ran, 2.3 s |
| 5 | [step-05.py](step-05.py) | ran, 1.9 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 29 of 29.

## Run details

- Asked: 2026-12-05 17:08
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 10, tool calls: 14, scripts: 5, time: 79 s
- Tokens: 22 input, 149,342 read from cache, 29,783 written to cache, 7,779 output
- Estimated cost: $0.33 (list prices in answer/config.py; check current pricing)
- Ended: answered
