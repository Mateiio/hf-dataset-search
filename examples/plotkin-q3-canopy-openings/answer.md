# Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?

I found three recent canopy openings of at least 0.1 ha, all in the 35-ha ForestGEO megaplot on the Prospect Hill Tract. The archive has no ready-made map of canopy gaps, so I worked them out from tree mortality. I took the stems mapped in the plot's tree censuses (HF253, last measured 2018-19) and checked which canopy trees had died by the yearly health surveys of 2021 to 2024 (HF453). "Canopy" here means trees at least 10 cm across with crown position 3 or higher. I then divided the plot into 10 m by 10 m cells, flagged cells where at least 50% of the canopy basal area died, and kept connected groups of flagged cells covering at least 1,000 m².

- **Gap 1:** about 0.35 ha near 42.53903 N, 72.17751 W, 190 m east and 52 m north of the plot's southwest corner. It lost 15.3 of 19.0 m² of canopy basal area (80%), or 171 of 291 canopy trees.
- **Gap 2:** about 0.21 ha near 42.53999 N, 72.17273 W, 579 m east and 172 m north of that corner. It lost 7.9 of 10.0 m² (78%), or 79 of 152 trees. Most of these were already dead by July 2021.
- **Gap 3:** about 0.15 ha near 42.53875 N, 72.17854 W, 107 m east and 18 m north of that corner. It lost 5.3 of 8.0 m² (66%), or 57 of 119 trees.

In all three, 98 to 100% of the lost basal area was red pine, with field notes of bark beetles and stems "covered in many tiny holes". Across the plot, 78% of red pine canopy basal area died (520 trees at the start). Hemlock deaths (311 canopy trees) were scattered and did not form openings of 0.1 ha or larger.

How sure this is depends on the rule. With a stricter rule (at least 75% of canopy basal area dead) only two openings pass, both at Gaps 1 and 2 above, at 0.18 and 0.12 ha. Using 20 m cells gives the same three locations.

Other recorded openings at Harvard Forest are older than 10 years. The plantation clearcuts at Prospect Hill and Tom Swamp were cut in 2008-2009 (HF162), and the openings in the 2014-15 shrubland bird study (HF267) predate the window and have no recorded size.

Map: `megaplot_gaps.png`

**Limits:**
- These openings are inferred from where canopy trees died, not measured from LiDAR or air photos. Many dead red pines may still be standing, so the canopy may only be partly open.
- Only the 35-ha megaplot is covered. Openings elsewhere on Harvard Forest land (harvests, storms after 2016) are not in the archive in a usable form.
- Trees under 10 cm across and deaths before the 2018-19 census are left out. Crowns can spread beyond the cell where a trunk stands, so the areas and edges are approximate.
- Gaps 1 and 3 run up to the plot's south edge and may extend beyond it.
- The results depend on the rules I chose (50% basal area lost, 10 m cells, 1,000 m² minimum).

**Can the data answer it?** Unknown

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf267](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF267) Bird Communities in Forest Openings at Harvard Forest 2014-2015 | hf267-01-bird-survey.csv | 2014 to 2015 |
| 2 | [hf162](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF162) Plantation Biodiversity Plots at Harvard Forest since 2007 | hf162-01-plots.csv | 2007 to 2022 |
| 3 | [hf453](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF453) Annual Tree Health and Mortality Survey of the Harvard Forest CTFS-ForestGEO Plot 2021-2024 | hf453-01-tree-census-2021-2024.csv | 2021 to 2024 |
| 4 | [hf253](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF253) Harvard Forest CTFS-ForestGEO Mapped Forest Plot since 2014 | hf253-06-stems-2019.csv | 2014 to 2019 |
| 5 | [hf253](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF253) Harvard Forest CTFS-ForestGEO Mapped Forest Plot since 2014 | hf253-05-stems-2014.csv | 2014 to 2019 |
| 6 | [hf253](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF253) Harvard Forest CTFS-ForestGEO Mapped Forest Plot since 2014 | hf253-03-coordinates.csv | 2014 to 2019 |

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | ran, 0.6 s |
| 2 | [step-02.py](step-02.py) | error, not used, 0.6 s |
| 3 | [step-03.py](step-03.py) | ran, 1.0 s |
| 4 | [step-04.py](step-04.py) | ran, 1.2 s |
| 5 | [step-05.py](step-05.py) | ran, 1.3 s |
| 6 | [step-06.py](step-06.py) | ran, 1.9 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 67 of 73.
- Not found, check by hand: 2018, 0.18, 0.12, 2014, 2016, 2018.

## Run details

- Asked: 2026-12-03 18:52
- Model: claude-opus-5-5, effort high
- Search engine: hybrid: meaning and keywords
- Model turns: 19, tool calls: 30, scripts: 6, time: 140 s
- Tokens: 40 input, 472,025 read from cache, 51,961 written to cache, 12,772 output
- Estimated cost: $0.61 (list prices in answer/config.py; check current pricing)
- Ended: the model stopped without calling final_answer
