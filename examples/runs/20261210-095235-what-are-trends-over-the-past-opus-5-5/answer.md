# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

Over roughly the past 30 years, Harvard Forest soils have warmed. The longest record comes from the six unheated control plots of the Prospect Hill soil-warming experiment (hf005, 5 cm depth, forest). Their annual means rose by 0.86 °C per decade (95% CI 0.57 to 1.15, p < 0.001; Theil-Sen 0.74 °C per decade; Mann-Kendall p = 0.002), going from 8.59 °C in 1992-1998 to 10.8 °C in 2013-2023. This is a linear trend fitted to annual means, but only 20 of the years 1992-2023 had complete data. The Fisher Met Station (hf001, 10 cm depth, open field) has a full record for 2002-2025 and shows a smaller, steadier rise of 0.41 °C per decade (95% CI 0.25 to 0.57, p < 0.001), about 0.95 °C over 24 years. In the control plots, warming was fastest in winter (1.27 °C per decade) and fall (1.26 °C per decade) and slowest in summer (0.47 °C per decade), all for 1994-2023. For comparison, air temperature (hf300) rose 0.43 °C per decade over 1992-2023.

![Figure 1](soil_temp_trends.png)

![Figure 2](trend-hf001-s10t.png)

**Can the data answer it?** Yes

**Main result:** 0.86 °C per decade (soil temperature at 5 cm in the Prospect Hill control plots, linear trend of annual means; hf005+hf001, 1992 to 2023)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |
| 2 | [hf001](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF001) Fisher Meteorological Station at Harvard Forest since 2001 | hf001-06-daily-m.csv | 2001 to 2026 |

## Caveats

1. The forest control-plot record (hf005) is missing whole years: 1994, 1999-2005, 2010 and 2012 lacked all 12 months with at least 20 days and were left out, so the 30-year trend rests heavily on a cool 1990s compared with a warmer period after 2007.
2. Within 2007-2023 alone, the control-plot trend is not significant (0.44 °C per decade, p = 0.26). The large forest warming, about twice the air-temperature trend, may partly reflect sensor or site changes that these data cannot rule out.
3. Year values were taken from the Year and Month columns of hf005 because the Date column there appears to be mis-encoded (day and month swapped after 2001).
4. The two records differ in depth (5 cm vs 10 cm) and setting (forest floor vs open field), and both come from the Prospect Hill tract only. The hf005 record ends in 2023.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 3.5 s |
| 2 | [step-02.py](step-02.py) | ran, 2.3 s |
| 3 | [step-03.py](step-03.py) | ran, 7.1 s |
| 4 | [step-04.py](step-04.py) | ran, 7.7 s |
| 5 | [step-05.py](step-05.py) | ran, 17.5 s |
| 6 | [step-06.py](step-06.py) | ran, 17.0 s |
| 7 | [step-07.py](step-07.py) | ran, 11.0 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 34 of 34.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf001, hf005 |
| 3 | Numbers traced | 34 of 34 |
| 4 | Scripts failed | 0 |
| 5 | Time | 136 s |
| 6 | Estimated cost | $0.35 |

## Run details

- Asked: 2026-12-10 09:52
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 12, tool calls: 16, scripts: 7, time: 136 s
- Tokens: 26 input, 224,254 read from cache, 28,496 written to cache, 7,996 output
- Estimated cost: $0.35 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
