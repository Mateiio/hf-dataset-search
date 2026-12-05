# Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?

The archive has no map of canopy gaps for Harvard Forest, so I used tree death in the 35-ha ForestGEO megaplot on the Prospect Hill Tract as a stand-in for new openings. I took trees at least 10 cm in diameter that were alive in the 2018-19 census and checked which were dead in the 2021-24 mortality surveys. I then mapped the share of basal area lost in 10 m x 10 m cells and grouped touching cells that lost at least 50% into patches. Only two patches of at least 0.1 ha turned up, and both are red pine plantations that died off between 2019 and 2024. The larger one covers 0.31 ha, centred about 195 m east and 57 m north of the plot's southwest corner (lat 42.53907, lon -72.17745); 78% of its basal area died (166 of 302 stems), and red pine was 97% of the dead basal area. The second covers 0.21 ha, centred at about 579 m east and 172 m north (lat 42.53999, lon -72.17273); 75% of its basal area died (80 of 186 stems), and nearly all the dead trees were red pine that were first recorded dead in 2021. Across the whole plot, 9.4% of the 2019 live basal area had died by 2024, but the losses outside these two stands (mostly hemlock) are scattered single-tree or small gaps, not 0.1-ha openings.

![Figure 1](canopy_openings_megaplot.png)

**Can the data answer it?** Partly

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf453](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF453) Annual Tree Health and Mortality Survey of the Harvard Forest CTFS-ForestGEO Plot 2021-2024 | hf453-01-tree-census-2021-2024.csv | 2021 to 2024 |
| 2 | [hf253](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF253) Harvard Forest CTFS-ForestGEO Mapped Forest Plot since 2014 | hf253-06-stems-2019.csv | 2014 to 2019 |

## Caveats

1. This answer covers only the 35-ha ForestGEO plot (data from 2019 to 2024). Openings elsewhere on Harvard Forest, such as harvests, blowdowns or the clearcuts studied in the 2000s and 2010s, are not mapped in any table I found.
2. These openings are inferred from where trees died, not measured directly. Standing dead red pines may still shade the ground, and gaps made by cutting or by stems the census missed would not show up.
3. The results depend on the choices made. With a 40% loss threshold or diagonal cell connections, one to two more small patches near the southwest edge also reach 0.1 ha. With a 75% threshold, only the 0.13-ha core of the western red pine patch remains.
4. The central swamp was not covered by the 2018-19 census, so it could not be checked.
5. Patch locations come from plot coordinates. The latitude and longitude were interpolated from the plot's corner coordinates.
6. Lidar canopy-height change or aerial imagery would be needed to map openings directly across the whole forest.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | error, not used, 1.1 s |
| 2 | [step-02.py](step-02.py) | ran, 1.0 s |
| 3 | [step-03.py](step-03.py) | ran, 1.7 s |
| 4 | [step-04.py](step-04.py) | ran, 1.2 s |
| 5 | [step-05.py](step-05.py) | ran, 1.1 s |
| 6 | [step-06.py](step-06.py) | ran, 1.9 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 33 of 34.
- Not found, check by hand: 2018.

## Run details

- Asked: 2026-12-05 17:06
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 18, tool calls: 27, scripts: 6, time: 124 s
- Tokens: 38 input, 331,029 read from cache, 34,631 written to cache, 11,403 output
- Estimated cost: $0.47 (list prices in answer/config.py; check current pricing)
- Ended: answered
