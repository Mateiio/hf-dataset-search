# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Soil at Harvard Forest has warmed over the past three decades, but the archive's ~30-year record probably overstates how much. That record is the six unheated control plots of the Prospect Hill Soil Warming Experiment (hf005; plots 2, 4, 7, 11, 14 and 18, 5 cm depth). A linear trend fitted to its annual means for 24 complete years, 1992 to 2023, gives 0.93 °C per decade (95% interval 0.64 to 1.22, p < 0.001; Theil-Sen 0.85 °C per decade). Much of that rise is a jump from about 8.56 °C (1992 to 2002) to 10.88 °C (2013 to 2023) across the 2003 to 2005 data gaps. Measured against the nearby Fisher station, these plots read about 2 °C cooler in 2002 to 2004 and about 1 °C warmer in 2015 to 2016, which suggests the thermistors shifted. The more reliable figure comes from the Fisher Meteorological Station's 10 cm soil probe in an open field (hf001): 0.41 °C per decade (95% interval 0.25 to 0.57, p < 0.001) over 2002 to 2025, the same rate as air temperature at that station (0.41 °C per decade).

![Figure 1](soil_temp_trends.png)

![Figure 2](trend-hf001-s10t.png)

![Figure 3](trend-hf005-avg.cont.png)

**Can the data answer it?** Yes

**Main result:** 0.41 °C per decade (soil temperature at 10 cm, Fisher Met Station, linear trend of annual means; hf001, 2002 to 2025)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-06-daily-m.csv | 2001 to 2026 |

## Caveats

1. The only record close to 30 years long (hf005 controls, 1992 to 2023) is missing whole years: 1994, 1999 to 2001 and 2003 to 2005 fail the completeness rule, and 2012 is also left out. Its 0.93 °C per decade trend is likely inflated by a sensor shift or recalibration, because its offset from the Fisher station changes by about 2 to 3 °C over time.
2. Neither the 1992 to 2002 nor the 2006 to 2023 part of hf005 shows a clear trend on its own (0.17 and 0.30 °C per decade, p > 0.3).
3. The Fisher station probe covers only 24 complete years (2002 to 2025), sits under an open field rather than forest, and is a single sensor.
4. The Date column in hf005 table 4 is garbled after 2001, so dates were rebuilt from the Year and day-of-year columns.
5. The trends are for annual means. Seasonal trends (for example winter versus summer) were not tested.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 12.1 s |
| 2 | [step-02.py](step-02.py) | ran, 9.6 s |
| 3 | [step-03.py](step-03.py) | ran, 19.5 s |
| 4 | [step-04.py](step-04.py) | ran, 28.0 s |
| 5 | [step-05.py](step-05.py) | ran, 35.2 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 38 of 38.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf001, hf005 |
| 3 | Numbers traced | 38 of 38 |
| 4 | Scripts failed | 0 |
| 5 | Time | 208 s |
| 6 | Estimated cost | $0.28 |

## Run details

- Asked: 2026-12-10 10:06
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 8, tool calls: 12, scripts: 5, time: 208 s
- Tokens: 18 input, 109,620 read from cache, 28,140 written to cache, 5,823 output
- Estimated cost: $0.28 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
