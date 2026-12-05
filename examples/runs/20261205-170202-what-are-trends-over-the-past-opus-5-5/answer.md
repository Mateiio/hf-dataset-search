# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Soil at Harvard Forest has warmed over the last three decades, but the size of the warming depends on which record you use. I fitted linear trends (OLS, checked with Theil-Sen and Mann-Kendall tests) to annual means, counting only years where all 12 months had at least 20 days of data. In the six unheated control plots of the Prospect Hill Soil Warming Experiment (forest, 5 cm depth, hf005), soil warmed by 0.89 ± 0.17 °C per decade from 1992 to 2023 (p < 0.001, 21 complete years, mean 10.05 °C). The warming was largest in winter (1.22 °C/decade) and fall (1.14 °C/decade) and smallest in summer (0.52 °C/decade). At the Fisher Meteorological Station (open field, 10 cm depth, hf001), soil warmed more slowly, by 0.41 ± 0.10 °C per decade from 2002 to 2025 (p < 0.001, 24 years). That matches the station's air-temperature trend of 0.41 ± 0.17 °C per decade (p = 0.025). So the most defensible figure is about 0.4 °C per decade since 2002; the larger forest-plot trend is real in direction but probably inflated by sensor problems (see caveats).

![Figure 1](soil_temp_trends.png)

**Can the data answer it?** Yes

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-06-daily-m.csv | 2001 to 2025 |

## Caveats

1. The forest-plot record is uneven. 1999 to 2006, 2010 and 2012 are left out because months are missing, so the 1992-2023 trend rests largely on the 1990s compared with 2007-2023.
2. The six control plots disagree with each other, ranging from 0.37 to 1.78 °C per decade. Plot 18 is the steepest.
3. The forest plots match Fisher poorly year to year (correlation of annual means r = 0.14). They also drift warmer than Fisher by 0.59 °C per decade, with odd warm years in 2011 to 2016. This points to sensor or calibration problems, so the forest-plot trend may be too high.
4. Over the years both records cover (2007-2023), the forest-plot trend alone is not significant: 0.36 °C/decade, p = 0.41.
5. The date column in hf005 is garbled, so I rebuilt the dates from the year and day-of-year columns.
6. Both records come from one area (the Prospect Hill tract) and shallow depths (5 and 10 cm). No 30-year record of deeper soil temperature was found in the archive.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.3 s |
| 2 | [step-02.py](step-02.py) | ran, 0.6 s |
| 3 | [step-03.py](step-03.py) | ran, 4.4 s |
| 4 | [step-04.py](step-04.py) | ran, 1.4 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 23 of 23.

## Run details

- Asked: 2026-12-05 17:02
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 9, tool calls: 12, scripts: 4, time: 76 s
- Tokens: 20 input, 122,856 read from cache, 31,388 written to cache, 6,846 output
- Estimated cost: $0.32 (list prices in answer/config.py; check current pricing)
- Ended: answered
