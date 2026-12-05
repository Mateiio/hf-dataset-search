# What are trends in canopy nitrogen over time at the Harvard Forest?

I read the question as asking about August upper-to-lower canopy foliar nitrogen (% of dry mass) in the Chronic Nitrogen Amendment plots (HF008). This is the only long canopy nitrogen record in the archive, and it runs from 1988 to 2011 with gaps. I fitted linear trends to the yearly means for each species and plot. In the unfertilized control plots there was no clear trend: oak rose 0.095 ± 0.047 %/decade (p = 0.06, 20 years), red pine rose 0.027 ± 0.036 %/decade (p = 0.46), red maple fell 0.028 ± 0.027 %/decade (p = 0.31) and black birch rose 0.12 ± 0.09 %/decade (p = 0.23). In the plots that received added nitrogen, foliar nitrogen climbed steeply over the first decade (1988 to 1999). For example, high-N oak rose 0.80 %/decade (p = 0.0001) and high-N red pine rose 0.64 %/decade (p = 0.0005). Foliar nitrogen then levelled off or fell after 2002, most sharply in high-N red pine (-0.72 %/decade, p = 0.01, only 4 years). Averaged over all years, the high-N plots stayed 0.39 to 0.56 percentage points above their controls, depending on species.

![Figure 1](foliar_n_trends.png)

**Can the data answer it?** Partly

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf008](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF008) Chronic Nitrogen Amendment Experiment at Harvard Forest since 1988 | hf008-01-foliage.csv | 1988 to 2023 |
| 2 | [hf008](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF008) Chronic Nitrogen Amendment Experiment at Harvard Forest since 1988 | hf008-02-litter.csv | 1988 to 2023 |

## Caveats

1. The record ends in 2011, so the archive says nothing about canopy nitrogen trends since then.
2. Data come from one site: two stands on Prospect Hill, the red pine plantation and the mixed hardwood stand, with one plot per treatment, so plots are not replicated.
3. Years are missing: none from 2000-2001 or 2003-2004, black birch stops in 1998 in the fertilized plots and in 2007 in the control, and the late-period fits (2002 onward) rest on only 4 to 8 years.
4. Foliar nitrogen was estimated by near-infrared spectroscopy (NIRS) on composite samples; values are concentrations, not canopy nitrogen per unit ground area.
5. hf062 (1992) and hf297 (1995-2009 nitrogen compounds, but no total nitrogen) are snapshots or different variables, so they were not used for trends.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.2 s |
| 2 | [step-02.py](step-02.py) | ran, 1.9 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 27 of 27.

## Run details

- Asked: 2026-12-05 17:12
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 8, tool calls: 12, scripts: 2, time: 36 s
- Tokens: 18 input, 82,723 read from cache, 21,694 written to cache, 3,576 output
- Estimated cost: $0.20 (list prices in answer/config.py; check current pricing)
- Ended: answered
