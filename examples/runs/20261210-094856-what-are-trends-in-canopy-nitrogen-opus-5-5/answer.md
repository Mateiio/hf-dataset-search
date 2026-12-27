# What are trends in canopy nitrogen over time at the Harvard Forest?

I took "canopy nitrogen" to mean foliar nitrogen (% of dry mass). The only long record of it is the August leaf sampling in the Chronic Nitrogen Amendment plots on Prospect Hill (hf008), which runs from 1988 to 2011 with gaps after 1999. In the untreated control plots, foliar nitrogen shows no clear trend. I fitted a linear trend to each plot's yearly values and checked it with a Theil-Sen slope and a Mann-Kendall test:
- **Black/red oak (hardwood control):** about 2.3% N, rising +0.095% N per decade (95% CI 0.008 to 0.182, p = 0.033; Mann-Kendall p = 0.051, 20 years). The rise depends on a low first year. Without 1988 it is +0.069% N per decade (p = 0.117).
- **Red maple (hardwood control):** about 1.7% N, changing -0.028% N per decade (p = 0.20).
- **Red pine (pine control):** about 1.1% N, changing +0.027% N per decade (p = 0.26).

The clear changes are in the fertilized plots. Oaks and red pine under the low-N treatment rose by about 0.2% N per decade (p ≤ 0.002), and on average high-N leaves held about 0.4 to 0.5% N more than the controls. In the high-N pine plot, needle nitrogen peaked at 2.197% in 1996 and fell back to 1.13% (control level) by 2010.

![Figure 1](foliar_n.png)

**Can the data answer it?** Partly

**Main result:** 0.095 % N per decade (foliar %N of black/red oak in the hardwood control plot, linear trend of annual August values; hf008, 1988 to 2011)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf008](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF008) Chronic Nitrogen Amendment Experiment at Harvard Forest since 1988 | hf008-01-foliage.csv | 1988 to 2011 |

## Caveats

1. Only two control plots, each 0.09 ha, on Prospect Hill. The data cover three hardwood species and red pine, not the whole forest canopy.
2. There are gaps after 1999 (2000, 2001, 2003 and 2004 are missing), and some species were not sampled in later years. Black birch stops after 2007 in the control plot and after 1997 or 1998 in the treated plots.
3. The data end in 2011, so nothing here shows canopy nitrogen after that.
4. The values are concentrations measured by near-infrared spectroscopy, not canopy nitrogen per unit area. hf062 has a canopy-wide estimate for 1992 only.
5. The small oak rise depends on the low first year, 1988. Fertilizer was first applied that same summer, so 1988 is close to pre-treatment for the fertilized plots.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 1.7 s |
| 2 | [step-02.py](step-02.py) | ran, 6.9 s |
| 3 | [step-03.py](step-03.py) | ran, 5.3 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 27 of 27.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf008 |
| 3 | Numbers traced | 27 of 27 |
| 4 | Scripts failed | 0 |
| 5 | Time | 52 s |
| 6 | Estimated cost | $0.19 |

## Run details

- Asked: 2026-12-10 09:48
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 7, tool calls: 9, scripts: 3, time: 52 s
- Tokens: 16 input, 69,133 read from cache, 19,348 written to cache, 4,151 output
- Estimated cost: $0.19 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
