# What are trends in canopy nitrogen over time at the Harvard Forest?

I took "canopy nitrogen" to mean the nitrogen concentration of canopy leaves (% of dry mass) sampled each August from 1988 to 2011 in the Chronic Nitrogen Amendment Experiment (hf008). I fitted linear trends to the plot-level annual means. In the untreated control plots there was no clear trend: oak rose by 0.095 ± 0.047 %N per decade (p = 0.06, 20 years), red maple changed by -0.028 %N per decade (p = 0.31), black birch by +0.12 %N per decade (p = 0.23) and red pine by +0.027 %N per decade (p = 0.46). The oak gain shrinks to 0.055 %N per decade (p = 0.31) if 1988-89 are left out. The fertilized plots did rise: oak gained 0.27 %N per decade under high N (15 g N/m²/yr; p = 0.007) and 0.21 %N per decade under low N (5 g N/m²/yr; p = 0.004). Oak in the high-N plot averaged 2.94 %N in 1999-2011, against 2.34 %N in the control. Red pine under high N rose quickly to a peak of 2.20 %N in 1996, then fell by 0.63 %N per decade (p = 0.0001) to 1.13 %N in 2010, back to control levels, while low-N pine kept rising by 0.19 %N per decade (p = 0.0002).

![Figure 1](foliar_n_trends.png)

**Can the data answer it?** Partly

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf008](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF008) Chronic Nitrogen Amendment Experiment at Harvard Forest since 1988 | hf008-01-foliage.csv | 1988 to 2023 |

## Caveats

1. Data come only from the Chronic N plots on Prospect Hill: one hardwood stand and one red pine stand, one plot per treatment, so the treatments are not replicated.
2. The record ends in 2011 and has gaps (no 2000-2001, 2003-2004, and most treated plots were not sampled after 2010). Birch stops in 1997-2007 depending on the plot.
3. Foliar N was measured by near-infrared spectroscopy. The low 1988 values in all plots may partly be a first-year or calibration effect.
4. The tables give concentration (%N), not canopy N per unit ground area. Remote-sensing canopy N (hf062) exists only for 1992, so it can't show a trend.
5. This archive search found no long-term canopy N record for the broader forest, such as the EMS tower.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.2 s |
| 2 | [step-02.py](step-02.py) | ran, 1.5 s |
| 3 | [step-03.py](step-03.py) | ran, 1.8 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 33 of 34.
- Not found, check by hand: 89.

## Run details

- Asked: 2026-12-05 17:16
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 10, tool calls: 13, scripts: 3, time: 44 s
- Tokens: 22 input, 113,136 read from cache, 22,250 written to cache, 4,095 output
- Estimated cost: $0.22 (list prices in answer/config.py; check current pricing)
- Ended: answered
