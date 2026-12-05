# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Harvard Forest soils have warmed over roughly the past 30 years. The longest record, 5 cm soil temperature in the six unheated control plots of the Prospect Hill Soil Warming Experiment (1992 to 2023), warmed by 0.93 ± 0.14 °C per decade (p < 0.001, 28 years). Removing the suspect 2011 to 2016 period (explained below) lowers this to 0.75 ± 0.10 °C per decade (p < 0.001), and the five-plot control average rose from 8.49 °C (1992 to 2001) to 10.1 °C (2017 to 2023). Warming showed up in every season but was largest in winter (1.23 °C per decade) and autumn (1.14 °C per decade) and smallest in summer (0.51 °C per decade, p = 0.016). The Fisher Met Station probe at 10 cm, in an open field, warmed more slowly: 0.41 ± 0.10 °C per decade from 2002 to 2025 (p < 0.001), about the same as local air temperature (0.43 °C per decade, 1992 to 2023, from the long-term climate record). Each trend is a straight-line fit to annual mean departures from the long-term monthly average, using only years with at least 10 good months, and Mann-Kendall tests agree.

![Figure 1](soil_temp_trends.png)

**Can the data answer it?** Yes

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-04-monthly-m.csv | 2001 to 2025 |

## Caveats

1. The control-plot temperatures were not meant as a climate record. Some dates in the file are wrong (day and month swapped, and repeated dates), so I rebuilt dates from the year and day-of-year columns.
2. From 2011 to 2016 the control and disturbance-control plots ran 1 to 3 °C warmer than the Fisher station, while Fisher showed no such jump. This looks like a sensor problem or heat spreading from the heated plots, so the trend is given with and without those years. One control plot (plot 18) also seems to read high after 2017.
3. Neither record comes with a sensor-drift correction, so part of the faster forest-soil warming could come from the instruments.
4. There are only two sites: one forest stand at 5 cm and one open field at 10 cm, which differ in depth, cover and length of record. Shaler station soil data from before 2001 are not in the archive tables I used.
5. I found no soil temperature data deeper than 10 cm, and the records cover 1992 to 2025 (about 32 years).

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.9 s |
| 2 | [step-02.py](step-02.py) | ran, 1.0 s |
| 3 | [step-03.py](step-03.py) | ran, 1.0 s |
| 4 | [step-04.py](step-04.py) | ran, 2.4 s |
| 5 | [step-05.py](step-05.py) | ran, 1.2 s |
| 6 | [step-06.py](step-06.py) | ran, 1.3 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 30 of 30.

## Run details

- Asked: 2026-12-05 17:10
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 11, tool calls: 15, scripts: 6, time: 88 s
- Tokens: 24 input, 191,420 read from cache, 34,156 written to cache, 8,708 output
- Estimated cost: $0.38 (list prices in answer/config.py; check current pricing)
- Ended: answered
