# What are trends in canopy nitrogen over time at the Harvard Forest?

The only long foliar nitrogen record in the archive is from the Chronic Nitrogen Amendment plots on Prospect Hill (hf008), sampled in August from 1988 to 2011 with gaps after 1999. On the untreated control plots, canopy N changed little. Oak rose by about 0.095 % N per decade (95% CI 0.002 to 0.188, OLS p = 0.045, Mann-Kendall p = 0.051, 20 years, 1988 to 2011). Red pine (+0.027 % N per decade, p = 0.33, 1988 to 2010), red maple (-0.028 % N per decade, p = 0.17) and black birch (+0.120 % N per decade, p = 0.21, 1988 to 2007) showed no clear trend. On the fertilized plots foliar N rose much more: high-N oak by 0.270 % N per decade (p = 0.013, Mann-Kendall p = 0.001) and low-N red pine by 0.193 % N per decade (p < 0.001). The exception is high-N red pine, which peaked at 2.2 % N in 1996 and then fell back to about 1.1 % N by 2010, with no net trend (p = 0.63). Each trend is a linear fit to the yearly plot mean for each species and treatment, using Newey-West errors, and is checked with a Theil-Sen slope and a Mann-Kendall test.

![Figure 1](foliar_N_trends.png)

**Can the data answer it?** Partly

**Main result:** 0.095 % N (dry mass) per decade (foliar N of oak on the hardwood control plot (HC), linear trend of annual means; hf008, 1988 to 2011)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf008](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF008) Chronic Nitrogen Amendment Experiment at Harvard Forest since 1988 | hf008-01-foliage.csv | 1988 to 2011 |

## Caveats

1. Here canopy nitrogen means August foliar % N measured by near-infrared spectroscopy on one control plot per stand (0.09 ha each). It is not N per unit ground area or a whole-forest canopy estimate.
2. The record ends in 2011 (2010 for pine) and has gaps (no samples in 2000-2001 or 2003-2004, and patchy species coverage after 1999). Black birch was not sampled after 2007.
3. The number of samples behind each yearly mean grew after 1999 (for example 30 pine samples in 2002 against 5 before). The 1988 values on the hardwood plots are low, and they push the slopes upward.
4. Each species and treatment has one plot, so these are within-plot time series with no plot replication. Nothing tells whether trends at the ambient-deposition plots reflect the wider forest.
5. The trends on treated plots reflect the fertilizer, not ambient change. The drop in high-N pine after 1996 matches the stress and decline reported for that stand.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 2.3 s |
| 2 | [step-02.py](step-02.py) | ran, 37.6 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 31 of 31.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf008 |
| 3 | Numbers traced | 31 of 31 |
| 4 | Scripts failed | 0 |
| 5 | Time | 132 s |
| 6 | Estimated cost | $0.18 |

## Run details

- Asked: 2026-12-10 10:09
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 6, tool calls: 9, scripts: 2, time: 132 s
- Tokens: 14 input, 53,713 read from cache, 20,519 written to cache, 3,382 output
- Estimated cost: $0.18 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
