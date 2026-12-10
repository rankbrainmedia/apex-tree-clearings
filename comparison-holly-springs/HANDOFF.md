# Handoff: canopy loss since 2020, Apex vs. Holly Springs, and extending it to other Wake County towns

Written December 10, 2026 for a fresh Claude Code session. Everything referenced is on branch
`claude/trusting-ritchie-k9j7yy` of `rankbrainmedia/apex-tree-clearings`, in `comparison-holly-springs/`.
Read `README.md` in this folder first (results and caveats), then this file (how it was built and what to watch for).

## 1. What was done and found

**Question:** Since Wake County's 2010–2020 tree canopy study, has Holly Springs lost canopy faster, slower or at the same
rate as Apex? Holly Springs adopted a new UDO on March 1, 2022 with tree preservation minimums (Table 4.2-A: 25% RR,
20% SR/NR, 10% NCR/MXR/NMX/CB; conservation subdivisions 30–40% trees). Apex's conservation-area rule doesn't require trees.

**Method in one line:** the County's 2020 1 m canopy raster, minus the canopy on forest cleared in patches of an acre or
more since July 2020 (Sentinel-2, the release's own detection rule), per town, as a share of 2020 canopy per year.

**Results (corporate limits as in the County report; data through Oct 24, 2026):**

| | Apex | Holly Springs |
|---|---|---|
| County 2010→2020 (net, all canopy; different measure) | 58.2% → 44.6%, 2.33%/yr of 2010 canopy | 56.7% → 46.5%, 1.81%/yr |
| Mid-2020 → Oct 2026, share of 2020 canopy cleared per yr | 2.73% (strict: 2.52%) | 2.47% (strict: 2.07%) |
| Jul 2020 – Mar 2022 (before HS's UDO) | 2.50% | 3.76% |
| Apr 2022 – Dec 2023 | 3.15% | 2.55% |
| 2024 – Oct 2026 | 2.61% | 1.61% |
| 2025 – Oct 2026 | 3.33% | 1.24% |

Holly Springs went from clearing faster than Apex to about a third of Apex's pace. Apex didn't slow. Same pattern on the
strict baseline. Tables: `out/canopy_since_2020*.csv`, `out/canopy_since_2020_by_year*.csv`. The period table was
computed ad hoc from `work/detect.npz` (first-detection quarter per cell); see section 5 to reproduce.

**Checks that passed:**
- Town area and 2020 canopy on the grid match the County's own figures within 0.1% (Apex 16,219 vs 16,217 ac; HS 11,910 vs 11,914).
- The re-run finds 834 of the 929 acres of the published v1.1 Apex clearings (90%). It counts about 15% more in all,
  because the County's 2020 map calls more edge/mixed cells forest than the release's baselines (359 of 452 extra acres
  since late 2022 sit outside the release's 2022 forest). Apex "now" = 36.9% here vs the report's 37.9%; strict baseline 37.5%.
- The 20 largest Holly Springs clearings (75% of its cleared ground) checked by eye on 2020 vs 2026 Sentinel-2 pictures
  (`out/hs_top20_chips.png`): 19 clearly cleared, 1 partly forested in 2020. Two (#13, #15) are NC 540 highway work.

## 2. Pipeline (`code/`)

Run in order with Python 3.12+ (deps: numpy scipy rasterio geopandas shapely pyproj pandas pyogrio pystac pystac-client
planetary-computer affine requests matplotlib). `hs_config.py` imports the release's `code/config.py` for every threshold.

| Script | Does | Notes |
|---|---|---|
| `hs_config.py` | Towns, dates, paths | `TOWNS` = `LONG_NAME` values in Wake layer 3. `WORK` = cache (`HS_WORK` env var), not in git. |
| `hs_01_inputs.py` | Town boundaries, shared 10 m grid (EPSG:32617, bounds + 300 m pad, snapped to 10 m), County 2020 canopy averaged to 10 m | Writes `work/grid.npz`, `work/towns.gpkg`. Reuses cached canopy if the grid is unchanged. |
| `hs_02_composites.py` | Planetary Computer STAC query, quarterly clear-pixel medians 2020Q2 → Oct 24 2026 | ~1,000 scenes, 27 quarters; took roughly 40–60 min for the two-town grid. Resumable per quarter. |
| `hs_03_detect.py` | Release detection rule, per-town tables | Env: `HS_STABLE_ALL_Q3=1` (default), `HS_STRICT_BASE=1 HS_TAG=_strict` for the sensitivity run. |
| `hs_04_chips.py` | Before/after pictures of the 20 largest clearings in town 2 | Hardcodes `town_id == 2`; change for other towns. |

Data sources and hosts (all public, no keys):
- Wake canopy metrics: `services1.arcgis.com/a7CWfuGP5ZnLYE7I/.../Land_Cover_Canopy_Change_Metrics/FeatureServer` (layer 3 = corporate limits, 5 = planning jurisdiction).
- County 2020 1 m canopy raster: `maps.raleighnc.gov/images/rest/services/DeciduousConiferousCanopy2020/ImageServer` (values 1 deciduous, 2 coniferous). CRS EPSG:2264.
- Sentinel-2 L2A: `planetarycomputer.microsoft.com` (STAC) and `sentinel2l2a01.blob.core.windows.net` (data).

## 3. Method decisions (keep these identical across towns)

- **Baseline forest:** County 2020 raster, 10 m cells ≥ 50% canopy (the release used NAIP 2022; 2022 is too late for a since-2020 count).
- **Baseline composite:** 2020Q2 (last full quarter before the County's July 2020 flight). Detection counts from 2020Q3, as the report's `SINCE_Q`.
- **Stable-forest reference:** County interior forest (≥ 90%, eroded 20 m), NBR > 0.6 in the baseline and in **every** Q3 composite, NDVI > 0.6 in the last.
  With only the last two Q3s (the release's rule), six Q2/Q3 composites failed the leaf-on test on this larger grid. With every Q3, all Q2/Q3 pass, as in the release. The count was identical either way.
- **Reflectance offset by processing baseline:** −1000 only where `s2:processing_baseline` ≥ 04.00 (scenes before late Jan 2022 have none). Same as release-v2's 2017 series.
- **Everything else is the release's:** thresholds (T_NDVI 0.50, T_NBR 0.65), MIN_OBS 2, persistence through later leaf-on composites, 8-connected patches ≥ 41 px (1 acre).
- **Canopy lost** = sum of County canopy fraction over cleared cells (not cell count). **Rate** = lost ÷ 2020 canopy ÷ 6.32 years (2020-07-01 to 2026-10-24).
- **End date** fixed at 2026-10-24 to match the report. Extend it only for every town together.

## 4. Gotchas hit (and fixed)

1. **Boundary holes.** The ArcGIS `f=geojson` output fills interior rings; Apex came out 800 ac too big, HS 700 ac. Query with `f=json` and build polygons from Esri rings: clockwise = outer, counter-clockwise = hole (`hs_01_inputs.py` does this). Always check town acres against the layer's `ACRES` field.
2. **The Raleigh image service** reports no `wkid`; the CRS is hardcoded to EPSG:2264.
3. **Single satellite tile.** The code keeps only MGRS tile **17SPV** (UTM x 600,000–709,800). See section 6: most eastern Wake towns are outside it.
4. **Memory.** Each quarter stacks ~20–47 scenes × 6 float32 bands over the grid. The two-town grid (1,890 × 2,080 cells) was fine in 15 GB. A countywide grid (~5,000 × 5,000) would need ~15+ GB per quarter. Run one grid per town or per cluster of neighbors, or drop bands not used by detection (only ndvi, nbr, count are needed; B02–B04 are only for pictures).
5. **Calibration is per grid.** The stable/bare reference medians come from whatever is on the grid. Small differences between grids are expected. For a fair comparison, re-run Apex on each new grid as the control, or put neighbors on one grid.

## 5. Extending to other Wake towns

Wake layer 3 towns, from the County's own figures (2010 → 2020 canopy, corporate limits) and whether they fit tile 17SPV:

| Town | Acres | 2010 | 2020 | Fits 17SPV? |
|---|---|---|---|---|
| Cary | 37,847 | 51.7% | 47.7% | yes |
| Morrisville | 5,666 | 41.0% | 31.4% | yes |
| Fuquay-Varina | 12,044 | 42.7% | 36.1% | almost (east edge to x 710,627; ~0.8 km over) |
| Garner | 11,616 | 53.0% | 47.4% | no (x 707,936–725,409) |
| Raleigh | 95,722 | 49.5% | 48.2% | no (x 696,674–728,738) |
| Knightdale | 5,418 | 50.4% | 44.5% | no |
| Wake Forest | 12,209 | 50.9% | 42.0% | no |
| Rolesville | 3,925 | 46.8% | 36.3% | no |
| Wendell | 4,554 | 52.4% | 46.2% | no |
| Zebulon | 3,617 | 45.0% | 43.6% | no |
| Angier, Clayton, Durham | under 500 ac in Wake each | | | skip |

**Easy next runs:** Cary, Morrisville, Fuquay-Varina (set `TOWNS` and run 01 → 03; for Fuquay accept a sliver of missing edge or add 17SQV).

**Eastern towns need tile 17SQV** (origin x 699,960; same UTM zone and 10 m grid, so it aligns). Change `hs_02_composites.py` to:
keep items whose `s2:mgrs_tile` is in `{17SPV, 17SQV}`, de-duplicate on (datetime, relative orbit, **tile**), and let
`read_window(..., boundless=True)` return zeros where a tile has no data (already the case; zero SCL is masked). Check the
per-quarter scene counts and coverage afterwards. Re-run Apex on the same grid as a control.

**To reproduce the before/after-2022 period table:** load `work/detect.npz` (`first`, `kept`) and `grid.npz` (`frac2020`,
`town_id`); `det_quarters` is in `out/calibration.json`. Sum `frac2020` over `kept & (first == i)` per quarter per town,
then group quarters into periods and divide by years (2026Q4 counts as 0.26 of a quarter). Each new town's
"before/after" split should use **that town's own rule change date**, not Holly Springs'.

## 6. What to research per town (the story frame depends on it)

For each town: its tree preservation or conservation-area rule, the percentages, whether it must be trees, and the date it
took effect. Holly Springs' is in `RESEARCH_tree_rules.md`: UDO effective March 1, 2022 (§1.10.1); before that, tree saving
was mostly a landscaping credit (old UDO §7.01.I); the 2003 charter (S.L. 2003-73 §5.1) limited tree ordinances to
perimeter buffers; SB 254 (2021), which would have widened it, died in committee. Projects with complete applications
before a new UDO usually keep the old rules, so expect a lag.

## 7. How to describe results (house rules from this work)

- Compare towns **within** a period. Don't call a change between the County's 2010–2020 rate and the satellite rate a
  speed-up or slow-down: the County measured net change in all canopy, this counts forest cleared in patches ≥ 1 acre.
- Timing is not cause: say "consistent with", list confounders (vested projects, land supply, road projects, market).
- The estimate is a floor: no regrowth, no cuts under an acre. Same for every town.
- Quote the report's own Apex figures (37.9% now) for Apex alone; use these runs only for town-to-town comparison.
