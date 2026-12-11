# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Soil at Harvard Forest has warmed over the past three decades, but how fast depends on the record. The only soil temperature record covering about 30 years is from the 6 unheated control plots of the Prospect Hill Soil Warming Experiment (hf005, 5 cm depth, 1994 to 2023). A linear trend fitted to annual means of daily anomalies there gives +0.92 °C per decade (95% CI 0.59 to 1.25, p < 0.001, 26 usable years). The standard trend fit to the plain control average gave a similar +1.0 °C per decade over 24 complete years, 1995 to 2023. The better-checked Fisher Meteorological Station (hf001, open field, 10 cm depth) shows a smaller rise, +0.41 °C per decade from 2002 to 2025 (95% CI 0.25 to 0.57, p < 0.001; Theil-Sen 0.45, Mann-Kendall p < 0.001). That matches the air temperature trend in hf300 over the same years, +0.41 °C per decade. The hf005 control-plot rate is about twice the warming in air (+0.39 °C per decade, 1994 to 2023) and in the Fisher soil record, so it is probably inflated by sensor or site effects. A best estimate of soil warming is roughly 0.4 °C per decade, with the forest-plot record pointing higher.

![Figure 1](soil_temp_anomalies.png)

![Figure 2](trend-hf001-s10t.png)

![Figure 3](trend-hf005-avg.cont.png)

**Can the data answer it?** Yes

**Main result:** 0.92 °C per decade (annual mean soil temperature anomaly at 5 cm, Prospect Hill warming-experiment control plots, linear trend; hf005+hf001, 1994 to 2023)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-06-daily-m.csv | 2001 to 2026 |

## Caveats

1. The hf005 control-plot record has gaps: 1999, 2004, 2005 and 2012 are incomplete, and 2012 looks anomalously warm. In 2015 and 2016 the anomalies reach +2 °C. Its annual anomalies correlate only weakly with the Fisher station's (r = 0.37, 19 years), which suggests sensor drift or replacement.
2. The six control plots differ a lot: their trends range from 0.43 to 1.80 °C per decade, and plot 18c pulls the average up.
3. The hf005 Date column swaps day and month for days 1 to 12, so the analysis took the year from the Year, doy and Month columns.
4. The Fisher station covers only 2002 to 2025 (24 years), measures at 10 cm under an open field rather than forest, and is a single site.
5. There is no soil temperature record that is both continuous and fully quality-checked for the full 30 years. Deeper soil and forest-stand records from other sites (for example the EMS tower in hf006, 1995 to 2014) were not analyzed.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 6.7 s |
| 2 | [step-02.py](step-02.py) | ran, 6.4 s |
| 3 | [step-03.py](step-03.py) | ran, 1.5 s |
| 4 | [step-04.py](step-04.py) | ran, 6.9 s |
| 5 | [step-05.py](step-05.py) | ran, 5.4 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 27 of 27.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf001, hf005 |
| 3 | Numbers traced | 27 of 27 |
| 4 | Scripts failed | 0 |
| 5 | Time | 80 s |
| 6 | Estimated cost | $0.31 |

## Run details

- Asked: 2026-12-10 09:47
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 9, tool calls: 15, scripts: 5, time: 80 s
- Tokens: 20 input, 144,129 read from cache, 31,652 written to cache, 5,910 output
- Estimated cost: $0.31 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
