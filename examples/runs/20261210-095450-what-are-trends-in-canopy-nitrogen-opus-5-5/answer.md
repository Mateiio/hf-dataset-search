# What are trends in canopy nitrogen over time at the Harvard Forest?

I read "canopy nitrogen" as the nitrogen content of green summer canopy leaves, mainly from the EMS tower plots on Prospect Hill (hf069; 1998, 2000 and 2006 to 2018). Leaf N in the broadleaf trees fell after about 2011: red oak averaged 2.37% N in 2006-2011 and 1.91% in 2013-2018, and red maple went from 2.01% to 1.67%. Linear trends on yearly species means for 1998-2018 were -0.26% N per decade for red oak (95% CI -0.45 to -0.07, p = 0.009), -0.22% for beech (p = 0.02) and -0.35% for black oak (p = 0.02). Red maple's -0.13% per decade was not significant (p = 0.22), though a Mann-Kendall test found a decline (p = 0.01); hemlock showed no trend (-0.003% per decade, p = 0.94). The 125 trees sampled in both 2006-2008 and 2016-2018 lost 0.38 percentage points of N on average (p < 0.001), and a model adjusting for species and following individual trees gives -0.37% N per decade for 2006-2018. Before that, species-adjusted leaf N rose from 1998 to a high around 2007-2011, so the 1998-2018 trend is weaker (-0.15% N per decade, p = 0.06). The unfertilized control plots of the nitrogen-addition experiment (hf008, plots HC and PC, 1988-2011) show no decline: oak rose slightly (+0.095% N per decade, p = 0.045), and red maple, black birch and red pine showed no clear trend.

![Figure 1](canopy_N_trends.png)

**Can the data answer it?** Yes

**Main result:** -0.367 % N (dry mass) per decade (green canopy leaf N, species-adjusted trend with individual trees followed over time (EMS tower plots); hf069, 2006 to 2018)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf069](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF069) Biomass Inventories at Harvard Forest EMS Tower since 1993 | hf069-04-canopy-chem.csv | 1998 to 2018 |
| 2 | [hf008](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF008) Chronic Nitrogen Amendment Experiment at Harvard Forest since 1988 | hf008-01-foliage.csv | 1988 to 2011 |

## Caveats

1. The decline looks more like a step around 2012-2013 than a steady slide. The hf069 methods say samples were measured on different instruments and in different labs over time, so an analysis artefact cannot be ruled out.
2. hf069 has no data for 1999, 2001-2005 or after 2018, and sample sizes shrink after 2012 (about 150 analyses a year, against about 300 before).
3. Results come from one site (the Prospect Hill tower plots). The species sampled vary by year, so trends are given by species or adjusted for species, not weighted by each species' share of the canopy.
4. These are leaf N concentrations, not canopy N per hectare, which would also need leaf mass or leaf area data.
5. The hf008 control-plot series stops in 2011, so it cannot confirm or rule out the later decline.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 2.7 s |
| 2 | [step-02.py](step-02.py) | error, not used, 12.0 s |
| 3 | [step-03.py](step-03.py) | ran, 17.1 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 42 of 49.
- Not found, check by hand: -0.26, 95, -0.22, -0.35, 0.22, -0.003, 0.94.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf008, hf069 |
| 3 | Numbers traced | 42 of 49 |
| 4 | Scripts failed | 1 |
| 5 | Time | 100 s |
| 6 | Estimated cost | $0.29 |

## Run details

- Asked: 2026-12-10 09:54
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 8, tool calls: 12, scripts: 3, time: 100 s
- Tokens: 18 input, 99,608 read from cache, 22,361 written to cache, 7,882 output
- Estimated cost: $0.29 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
