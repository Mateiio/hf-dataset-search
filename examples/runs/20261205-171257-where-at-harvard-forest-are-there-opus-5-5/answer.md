# Where at Harvard Forest are there recent (<10 years) openings of at least 0.1 ha in the forest canopy?

The archive has no gap map or lidar canopy-change product, so I estimated recent openings within the 35 ha ForestGEO megaplot only. I took trees alive in the 2018-19 census (hf253, which has stem maps), checked which were dead by the July 2024 mortality survey (hf453), and flagged 10 m cells where at least 50% of the 2019 live basal area (stems at least 10 cm dbh) had died. Joining touching flagged cells gives three openings of 0.1 ha or more that formed between 2019 and 2024: 0.35 ha at about 42.53904 N, 72.17750 W (plot x 150-230 m, y 0-110 m, 78% of basal area dead), 0.22 ha at about 42.53998 N, 72.17275 W (x 550-610 m, y 130-200 m, 74% dead), and 0.13 ha at about 42.53874 N, 72.17856 W (x 70-140 m, y 0-40 m, 65% dead). Two more patches of 0.08 ha each lie next to the 0.22 ha one. All of these patches are 93-99% dead red pine by basal area, which suggests the old red pine plantation stands in the south of the plot are dying back. Elsewhere, tree deaths (mostly hemlock) are scattered single trees or small groups, not openings of 0.1 ha or more.

![Figure 1](canopy_loss_patches.png)

**Can the data answer it?** Partly

## Data used

| # | Dataset | Table | Years |
|---|---|---|---|
| 1 | [hf453](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF453) Annual Tree Health and Mortality Survey of the Harvard Forest CTFS-ForestGEO Plot 2021-2024 | hf453-01-tree-census-2021-2024.csv | 2021 to 2024 |
| 2 | [hf253](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF253) Harvard Forest CTFS-ForestGEO Mapped Forest Plot since 2014 | hf253-06-stems-2019.csv | 2014 to 2019 |
| 3 | [hf253](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF253) Harvard Forest CTFS-ForestGEO Mapped Forest Plot since 2014 | hf253-05-stems-2014.csv | 2014 to 2019 |
| 4 | [hf253](https://harvardforest.fas.harvard.edu/exist/apps/datasets/showData.html?id=HF253) Harvard Forest CTFS-ForestGEO Mapped Forest Plot since 2014 | hf253-03-coordinates.csv | 2014 to 2019 |

## Caveats

1. This covers only the 35 ha ForestGEO plot on the Prospect Hill Tract. Openings from harvests or storms elsewhere at Harvard Forest after about 2016 are not in any tabular dataset I found. Lidar canopy-height change or recent aerial imagery would be needed to map them forest-wide.
2. Openings are inferred from tree deaths, not measured canopy cover. Dead trees still standing (most of the red pine) leave a skeletal canopy, and saplings may already be filling the gaps.
3. Patch sizes depend on my rules (at least 50% basal area dead, 10 m cells, cells counted as joined if they touch at edges or corners). With a stricter 75% rule there are only two patches of 0.1 ha or more (0.17 ha and 0.11 ha).
4. The 0.35 ha and 0.13 ha patches touch the plot's southern edge and may extend beyond it.
5. The central swamp was not censused in 2018-19, so it is excluded. It is naturally open, not a recent gap.
6. Older openings, such as the hemlock removal plots and the 2008 clearcut, are more than 10 years old and are not shown here.

## How it was worked out

| Step | Script | Result |
|---|---|---|
| 1 | [step-01.py](step-01.py) | error, not used, 0.9 s |
| 2 | [step-02.py](step-02.py) | ran, 1.0 s |
| 3 | [step-03.py](step-03.py) | ran, 2.9 s |
| 4 | [step-04.py](step-04.py) | ran, 1.7 s |
| 5 | [step-05.py](step-05.py) | ran, 1.8 s |

Each script's printed output is next to it as step-NN.out.txt. Every model turn and tool call is in transcript.jsonl.

## Checks

- Numbers in the answer found in the scripts' printed output: 39 of 40.
- Not found, check by hand: 2018.

## Run details

- Asked: 2026-12-05 17:12
- Model: claude-opus-5-5, effort high
- Search engine: keywords only (meaning search needs Ollama running with bge-m3)
- Model turns: 17, tool calls: 26, scripts: 5, time: 114 s
- Tokens: 36 input, 319,929 read from cache, 36,808 written to cache, 10,804 output
- Estimated cost: $0.46 (list prices in answer/config.py; check current pricing)
- Ended: answered
