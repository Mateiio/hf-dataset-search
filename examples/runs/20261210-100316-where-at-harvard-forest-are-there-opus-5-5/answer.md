# Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?

The archive can't show where recent openings of 0.1 ha or more are. No dataset maps canopy gaps or openings across Harvard Forest in the last 10 years (2017 to 2026), and the canopy lidar and GIS layers I found date from 2005. The best documented openings are the plantation harvests in HF162: 8 harvest units of 0.40 to 15.38 ha, cut in 2008 and 2009, about 17 to 18 years ago. Six are on the Prospect Hill tract (for example PH20B19C28H29G34C35H and PH16H in compartment PH5, 6.07 ha each, and PH25H22A in PH1, 3.12 ha). Two are on the Tom Swamp tract (TS30A in TS7, 15.38 ha, and TS27E/TS27G in TS9, 1.62 ha each). By 2022 the tallest trees in these harvested plots were about 9.6 to 13.8 m, against about 23 to 37.6 m in the unharvested control plots, except plot 2, where the measured tree (33.7 m) was probably one that was left standing. Mapping current openings would need recent airborne lidar or aerial imagery for the whole property, or the Forest's own harvest and disturbance records after 2016.

![Figure 1](openings.png)

**Can the data answer it?** No

**Main result:** 0 openings of 0.1 ha or more (documented harvest openings of 0.1 ha or more made in the last 10 years; hf162, 2007 to 2022)

## Data used

| # | Dataset | Table | Years in the table |
|---|---|---|---|
| 1 | [hf267](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF267) Bird Communities in Forest Openings at Harvard Forest 2014-2015 | hf267-01-bird-survey.csv | 2014 to 2015 |
| 2 | [hf162](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF162) Plantation Biodiversity Plots at Harvard Forest since 2007 | hf162-01-plots.csv |  |

## Caveats

1. Finding none in the archive doesn't mean there are none. Windthrow, hemlock woolly adelgid mortality, or harvests after 2016 may have made openings that no archived dataset records.
2. HF162 covers only the plantation harvests. Its coordinates are for the 20 x 20 m plots, not the outlines of the harvest units.
3. HF267 surveyed birds in 7 openings (HP1, LH1-3, UH1-3) in 2014-2015, but gives no area or creation date for them, and those openings are now more than 10 years old.
4. The Prospect Hill clearcut around the flux tower (HF222, surveyed from 2010) is also more than 10 years old.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 12.9 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 21 of 24.
- Not found, check by hand: 2005, 2022, 2016.

## Metrics

Worked out by hf_analyst/metrics.py when the run ended.

| # | Metric | Value |
|---|---|---|
| 1 | Finished | yes (answered) |
| 2 | Datasets analyzed | hf162, hf267 |
| 3 | Numbers traced | 21 of 24 |
| 4 | Scripts failed | 0 |
| 5 | Time | 165 s |
| 6 | Estimated cost | $0.26 |

## Run details

- Asked: 2026-12-10 10:03
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 12, tool calls: 19, scripts: 1, time: 165 s
- Tokens: 26 input, 164,474 read from cache, 29,011 written to cache, 4,232 output
- Estimated cost: $0.26 (list prices in hf_analyst/config.py; check current pricing)
- Ended: answered
