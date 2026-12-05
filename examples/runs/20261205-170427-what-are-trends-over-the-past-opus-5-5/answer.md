# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Soil at Harvard Forest has warmed, and the most reliable estimate is about 0.4 °C per decade. That comes from the Fisher Met Station's 10 cm soil probe in an open field (HF001): a linear trend fitted to annual means for 2002 to 2025 (24 complete years) gives 0.41 ± 0.10 °C per decade (p = 0.0003), about the same as the station's air temperature trend of 0.41 °C per decade (HF300). The longer record, from the 6 unheated control plots at 5 cm in the forest of the Prospect Hill Soil Warming Experiment (HF005), gives a steeper 0.88 ± 0.17 °C per decade (p < 0.001; Sen slope 0.80 °C per decade) for 1992 to 2023, warming most in winter (1.23 °C per decade) and fall (1.20) and least in summer (0.51). That steeper rate rests on only 22 complete years: the 1992 to 1998 mean was 8.59 °C and the 2013 to 2023 mean was 10.84 °C, with no complete years from 1999 to 2005 in between. For 2006 to 2023 alone, the control plots show no clear trend (0.31 ± 0.37 °C per decade, p = 0.42). So the data support warming of roughly 0.4 °C per decade, and I would not trust the near 0.9 °C per decade figure from the experiment plots.

![Figure 1](soil_temp_trends.png)

**Can the data answer it?** Partly

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-04-monthly-m.csv | 2001 to 2025 |

## Caveats

1. No single continuous 30-year soil temperature record exists in the archive. The Fisher station covers 24 years (2002-2025); the warming-experiment control plots span 1992-2023 but have 10 incomplete years.
2. Annual means were averaged from monthly means. A year was used only if all 12 months had at least 20 days of data.
3. The control plots and the Fisher station barely agree from year to year (r = 0.14 over 16 shared years). This points to sensor or plot problems, such as the unusually warm 2015-2016 control-plot values, so the HF005 trend may partly reflect the instruments.
4. In HF005 the text Date column is garbled for many rows, so dates were rebuilt from the Year and day-of-year columns.
5. The two records differ in depth (5 cm vs 10 cm) and cover (closed forest vs open field). Each is one site.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 0.7 s |
| 2 | [step-02.py](step-02.py) | ran, 0.6 s |
| 3 | [step-03.py](step-03.py) | ran, 0.7 s |
| 4 | [step-04.py](step-04.py) | ran, 1.9 s |
| 5 | [step-05.py](step-05.py) | ran, 1.7 s |
| 6 | [step-06.py](step-06.py) | ran, 2.2 s |
| 7 | [step-07.py](step-07.py) | ran, 1.8 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 35 of 35.

## Run details

- Asked: 2026-12-05 17:04
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 13, tool calls: 16, scripts: 7, time: 83 s
- Tokens: 28 input, 206,039 read from cache, 26,559 written to cache, 7,483 output
- Estimated cost: $0.32 (list prices in answer/config.py; check current pricing)
- Ended: answered
