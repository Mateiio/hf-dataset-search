# What are trends over the past 30 years in soil temperatures at the Harvard Forest?

The 5‑cm soil temperature measured in the control plots of the Prospect Hill soil‑warming experiment shows a statistically significant upward trend from 1991 to 2023.  A linear regression of the annual mean temperatures gives a slope of 0.07859 °C per year, which is 0.78586 °C per decade (p = 2.03 × 10⁻³, R² = 0.26805).  The trend is based on 33 annual observations, covering 1991‑2023.  The result is illustrated in the plot soil_temp_trend_all.png.

![Figure 1](soil_temp_trend_all.png)

**Can the data answer it?** Yes

**Main result:** 0.78586 °C per decade (Annual mean 5‑cm soil temperature (control plots); hf005, 1991 to 2023)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf005](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF005) Prospect Hill Soil Warming Experiment at Harvard Forest since 1991 | hf005-04-soil-temp.csv | 1991 to 2023 |

## Caveats

1. Data come from a single soil‑warming experiment (Prospect Hill) rather than the entire Harvard Forest; results may not be representative of all forest plots.
2. The analysis uses control plots only, so warming treatments are excluded.
3. The 33‑year record includes a pronounced high in 2012, which drives part of the upward slope.
4. Temperature is measured at 5 cm depth; deeper layers may exhibit different trends.
5. Annual means were derived from daily records, so the trend reflects long‑term change rather than short‑term variability.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | error, not used, 17.6 s |
| 2 | [step-02.py](step-02.py) | ran, 3.4 s |
| 3 | [step-03.py](step-03.py) | ran, 2.3 s |
| 4 | [step-04.py](step-04.py) | ran, 1.1 s |
| 5 | [step-05.py](step-05.py) | ran, 2.2 s |
| 6 | [step-06.py](step-06.py) | ran, 2.2 s |
| 7 | [step-07.py](step-07.py) | ran, 2.5 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 10 of 11.
- Not found, check by hand: 2.03.

## Metrics

Worked out by answer/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf005 |
| 3 | Numbers traced | 10 of 11 |
| 4 | Scripts failed | 1 |
| 5 | Time | 1192 s |
| 6 | Estimated cost | $0.00 |

## Run details

- Asked: 2026-12-07 10:22
- Model: ollama:gpt-oss:20b, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 13, tool calls: 13, scripts: 7, time: 1192 s
- Tokens: 141,867 input, 9,759 output (as Ollama counts them)
- Cost: none (a free model on this computer)
- Ended: answered
