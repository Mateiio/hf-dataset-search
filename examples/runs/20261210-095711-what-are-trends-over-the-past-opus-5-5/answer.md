# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

The most reliable soil temperature record shows warming of about 0.4 °C per decade. At the Fisher Met Station (10 cm depth, open field), annual mean soil temperature rose 0.41 °C per decade from 2002 to 2025 (95% CI 0.25 to 0.57, Newey-West p < 0.001; Theil-Sen 0.45 °C per decade; Mann-Kendall p = 0.0003; 24 complete years). That is about 0.95 °C over the record and matches the 0.41 °C per decade rise in air temperature (hf300) over the same years. The only series that covers about 30 years is the mean of the 6 unheated control plots in the Prospect Hill soil warming experiment (5 cm depth, under forest, 1992 to 2023, 24 complete years). It gives a steeper 0.93 °C per decade (95% CI 0.64 to 1.22, p < 0.001), but I don't trust that number. These plots' gap above air temperature shifts in steps: about 1.0 °C in 1992 to 1998, 3.2 °C in 2011 to 2016 and 1.7 °C in 2017 to 2023. At the Fisher station the same gap stays steady at 2.6 to 2.8 °C, which points to sensor or calibration changes in the plots rather than real warming. Since 2006 the plots show no significant trend (0.30 °C per decade, p = 0.33). So a defensible answer is that Harvard Forest soils warmed by roughly 0.4 °C per decade over the last 24 years, in step with the air. A clean 30-year soil figure isn't available from these data.

![Figure 1](soil_temp_trends.png)

![Figure 2](trend-hf001-s10t.png)

![Figure 3](trend-hf005-avg.cont.png)

**Can the data answer it?** Partly

**Main result:** 0.413 °C per decade (soil temperature at 10 cm (Fisher Met Station), linear trend of annual means; hf001, 2002 to 2025)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-06-daily-m.csv | 2001 to 2026 |
| 3 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-01-station-log.csv | 2001 to 2026 |
| 4 | [hf300](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF300) Harvard Forest Climate Data since 1964 | hf300-01-annual-m.csv | 1964 to 2025 |

## Caveats

1. The consistent Fisher Met Station record covers 24 years (2002 to 2025), not 30. It is one probe under an open field, and the probe was replaced in 2003 and again in 2005.
2. The hf005 control-plot series (1992 to 2023) is the only roughly 30-year record. It is missing 8 years (1994, 1999 to 2001, 2003 to 2005, 2012), and its gap above air temperature shifts in steps, which suggests sensor or calibration changes. So its 0.93 °C per decade trend is probably too high.
3. The date column in hf005 is garbled for about 3,100 rows, so I took years and months from its Year and Month columns.
4. The two records are at different depths (5 cm vs 10 cm) and different cover (forest vs open field), so they cannot be joined into one series.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 2.1 s |
| 2 | [step-02.py](step-02.py) | ran, 2.8 s |
| 3 | [step-03.py](step-03.py) | ran, 4.1 s |
| 4 | [step-04.py](step-04.py) | ran, 22.7 s |
| 5 | [step-05.py](step-05.py) | ran, 29.5 s |
| 6 | [step-06.py](step-06.py) | error, not used, 9.5 s |
| 7 | [step-07.py](step-07.py) | ran, 59.5 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 40 of 40.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf001, hf005, hf300 |
| 3 | Numbers traced | 40 of 40 |
| 4 | Scripts failed | 1 |
| 5 | Time | 199 s |
| 6 | Estimated cost | $0.38 |

## Run details

- Asked: 2026-12-10 09:57
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 12, tool calls: 18, scripts: 7, time: 199 s
- Tokens: 26 input, 251,459 read from cache, 35,589 written to cache, 7,545 output
- Estimated cost: $0.38 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
