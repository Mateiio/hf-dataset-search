# The 7 EDI datasets whose metadata cannot be read

EDI listed 10,779 current contributed datasets when the data snapshot was downloaded (26–27 December 2026). PASTA+ refused the metadata of 7 of them with HTTP 403, so the snapshot and the search engines hold 10,772. The refused ids are recorded in the baseline manifest, [data/baselines/2026-12-27.json](../data/baselines/2026-12-27.json) (`edi.refused`).

## Why they cannot be read

PASTA+ decides access per dataset from the access rules its submitter gives it. For these 7, every request from a public caller is refused, not only the metadata: the list of revisions, the resource metadata (owner, dates) and the access rules themselves. The download used an authenticated EDI account and was refused in the same way. So the submitters have not granted public read access, and who restricted them, and why, cannot be read from EDI. Asked on 2 January 2027 with `python -m edisearch.measure.unreadable`:

| Dataset | Title (from EDI's search) | Publisher | Revisions | Metadata | Resource metadata | Access rules |
|---|---|---|---:|---:|---:|---:|
| edi.1154.1 | Analysis of papers produced and cited by synthesis center-type groups in the USA and France, 2010-2020 | University of Queensland; Syracuse University | 403 | 403 | 403 | 403 |
| edi.1250.1 | Ayres 2019: Quantitative Guidelines for Establishing and Operating Soil Archives (repackaging of occurrences) | NEON Biorepository Data Portal | 403 | 403 | 403 | 403 |
| edi.2304.1 | Ammonia-oxidizer abundance, soil chemistry, stream chemistry, and meteorological data from two Adirondack headwater catchments | SUNY College of Environmental Science and Forestry | 403 | 403 | 403 | 403 |
| edi.865.1 | Pepperwood MET soil moisture sites 2019 - 2021 | Pepperwood Preserve; North Carolina State University | 403 | 403 | 403 | 403 |
| edi.943.1 | Pepperwood Long-Term Soil and MET Data - Oak and Grass Stations | Pepperwood Foundation; Cal Fire; US Geological Survey; North Carolina State University | 403 | 403 | 403 | 403 |
| icarus.13.1 | Old-Growth Forest Bird Point Count Survey Data: Central Ridge Plot (2025) | Mountain Ecology Research Institute | 403 | 403 | 403 | 403 |
| knb-lter-kbs.140.5 | Infiltration rates on the Main Cropping System Experiment at the Kellogg Biological Station, Hickory Corners | Michigan State University | 403 | 403 | 403 | 403 |

EDI's search (Solr, queried with the EDI account) does list all 7, with their titles, so it searches a slightly larger set than the search engines.

## Whether this affects the comparison with EDI's search

The saved comparison keeps only the target's rank, so on 2 January 2027 the 186 questions were sent to EDI's search again (PORTAL_PARAMS, depth 100) and the 7 looked for in each ranking. One of them is in EDI's top 100 for 10 questions and in its top 5 for one (Luquillo stream chemistry, rank 5, target at rank 1). None is ranked above a target that EDI's search ranked in its top 100, so leaving them out of the search engines changes no count of targets found. EDI's live index has changed since 27 December 2026; the check holds for the day it was run.
