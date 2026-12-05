# What are trends in canopy nitrogen over time at the Harvard Forest?

I read "canopy nitrogen" as August foliar nitrogen (% of dry mass) measured each year in the Chronic Nitrogen Amendment Experiment on Prospect Hill (hf008, 1988 to 2011, 20 sampled years). I fitted a linear trend to the yearly plot means. In the unfertilized control plots there was no clear trend: oak rose by 0.095 ± 0.047 %N per decade (p = 0.06), but this rests mostly on a low 1988 value and drops to 0.069 %N per decade (p = 0.17) without that year. Red maple changed by -0.028 %N per decade (p = 0.31), black birch by +0.12 %N per decade (p = 0.23, 1988 to 2007) and red pine by +0.027 %N per decade (p = 0.46). The clear trends were in the fertilized plots: in the high-N hardwood plot (15 g N/m²/yr), oak foliar N rose by 0.27 %N per decade (p = 0.007), and from 1996 to 2011 it was on average 0.56 %N above the control (1.94% in 1988, 3.13% in 1999). In the high-N pine plot, foliar N climbed from 1.21% in 1988 to 2.20% in 1996, then fell to 1.13% in 2010, close to the control (no linear trend overall, p = 0.54), while the low-N pine plot kept rising by 0.19 %N per decade (p = 0.0002).

![Figure 1](foliar_n_trends.png)

**Can the data answer it?** Partly

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf008](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF008) Chronic Nitrogen Amendment Experiment at Harvard Forest since 1988 | hf008-01-foliage.csv | 1988 to 2023 |

## Caveats

1. The data cover one experiment's 30 x 30 m plots (one control plot per stand, no replication) at Prospect Hill, not the whole forest or a remote-sensing canopy N product; the record ends in 2011.
2. Sampling is uneven: there are no data for 2000-2001 or 2003-2004, black birch stops in 2007 in the control and in 1997-1998 in the fertilized plots, and the 1992 canopy chemistry study (hf062) is a single year.
3. Each value is a plot mean of about 4 composite samples measured by near-infrared spectroscopy; 1988 was the first fertilization year, so it is not a true pre-treatment baseline.
4. The high-N pine plot's fall after 1996 likely reflects stand decline, not a change in canopy N across the forest.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.2 s |
| 2 | [step-02.py](step-02.py) | ran, 1.9 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 36 of 36.

## Run details

- Asked: 2026-12-05 17:05
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 7, tool calls: 11, scripts: 2, time: 40 s
- Tokens: 16 input, 61,018 read from cache, 19,627 written to cache, 3,886 output
- Estimated cost: $0.19 (list prices in answer/config.py; check current pricing)
- Ended: answered
