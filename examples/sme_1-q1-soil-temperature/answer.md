# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Harvard Forest soils have warmed, but no single clean 30-year record shows it. The best continuous record is the Fisher Met Station probe at 10 cm depth in an open field (hf001). A linear trend fitted to its annual means for 2002 to 2025 (24 complete years) gives +0.41 °C per decade (95% CI 0.21 to 0.61, p = 0.0003). The 5-year mean rose from 10.65 °C (2002 to 2006) to 11.62 °C (2021 to 2025), about the same rate as air temperature (hf300: +0.41 °C per decade, p = 0.02, 2002 to 2025). To cover 30 years, I used the forest control plots of the Prospect Hill soil warming experiment (hf005; average of control plots 2, 4, 7, 11, 14 and 18 at 5 cm depth). Comparing the same calendar months, they averaged 8.65 °C in 1992 to 2000 and 10.84 °C in 2013 to 2023, 2.19 °C warmer (Welch t-test on annual anomalies, p < 0.001), with the largest increases in winter and early spring (about 2.8 to 3.0 °C in December, February, March and April). However, this rise is much larger than the air-temperature rise between the same periods (7.76 to 8.54 °C), so part of it may come from instrument changes. I did not fit a single 1992 to 2023 trend because the hf005 values for 2001 to 2012 are not physically plausible.

![Figure 1](soil_temp_trends.png)

**Can the data answer it?** Partly

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-04-monthly-m.csv | 2001 to 2025 |
| 3 | [hf300](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF300) Harvard Forest Climate Data since 1964 | hf300-01-annual-m.csv | 1964 to 2025 |

## Caveats

1. The hf005 control-plot record for 2001 to 2012 is not usable for trends. Summer means were near 9 °C in 2001 to 2003 and winter means were 10 to 12 °C in 2007 to 2009, likely sensor or calibration problems. I excluded those years, so the 30-year view rests on comparing two separate periods, not on one continuous trend.
2. The 2013 to 2023 hf005 values track the Fisher probe closely (monthly correlation 0.987, offset -0.27 °C, 132 months). But a probe or calibration change before 2013 can't be ruled out, so the 2.19 °C forest-soil difference may overstate the real warming.
3. Fisher is a single 10 cm probe in an open field, not under forest canopy, and covers only 24 years (2002 to 2025).
4. 1994 and 1999 were dropped from the hf005 annual means because too many months were incomplete. Fisher months with 10 or more flagged missing days were excluded.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 0.7 s |
| 2 | [step-02.py](step-02.py) | ran, 4.2 s |
| 3 | [step-03.py](step-03.py) | ran, 0.6 s |
| 4 | [step-04.py](step-04.py) | ran, 2.3 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 44 of 44.

## Run details

- Asked: 2026-12-03 18:50
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 11, tool calls: 15, scripts: 4, time: 93 s
- Tokens: 24 input, 165,976 read from cache, 34,008 written to cache, 8,753 output
- Estimated cost: $0.38 (list prices in answer/config.py; check current pricing)
- Ended: answered
