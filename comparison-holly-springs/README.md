# Apex and Holly Springs: tree canopy, 2010 to 2020

From Wake County's Land Cover Analysis / Tree Canopy Assessment (NAIP aerial imagery, 2010 and 2020), the County's
`Land_Cover_Canopy_Change_Metrics` service, layers 3 (corporate limits) and 5 (planning jurisdiction). Pulled 2026-12-09;
the raw responses are in `raw_2026-12-09/`. Apex's figures match the report's `canopy.town.*` and `canopy.planning.*` exactly.

| Corporate limits (as of 2020) | Apex | Holly Springs |
|---|---|---|
| Canopy 2010 | 58.2% | 56.7% |
| Canopy 2020 | 44.6% | 46.5% |
| Canopy lost | 2,200 ac | 1,224 ac |
| Change | -13.6 points | -10.3 points |
| Share of 2010 canopy lost | 23.3% | 18.1% |

| Planning jurisdiction | Apex | Holly Springs |
|---|---|---|
| Canopy 2010 | 59.4% | 61.1% |
| Canopy 2020 | 50.4% | 54.8% |
| Canopy lost | 2,180 ac | 1,292 ac |
| Change | -9.0 points | -6.3 points |
| Share of 2010 canopy lost | 15.2% | 10.3% |

Caveats: these are the County's figures for net change in all tree canopy, not forest clearings. Both towns are measured
inside their 2020 boundaries, so land annexed during the decade counts for both. The figures show different results under
different rules; they don't by themselves show the rules caused the difference (growth pace, land and annexations differ).
No "now" estimate for Holly Springs: that needs the satellite clearing pipeline re-run over Holly Springs.

# Since 2020: canopy cleared, mid-2020 to October 24, 2026

The County's 2020 canopy minus the canopy on forest cleared since, in patches of an acre or more, as the report
estimates Apex's "canopy now". Both towns on one grid with one method. Code in `code/` (run `hs_01` to `hs_04` in order);
tables in `out/`.

| Corporate limits (County's 2020 boundaries) | Apex | Holly Springs |
|---|---|---|
| Canopy 2020 (County) | 44.6% | 46.5% |
| Canopy cleared since mid-2020 | 1,246 ac | 863 ac |
| Share of 2020 canopy cleared | 17.2% | 15.6% |
| **Share of 2020 canopy cleared per year** | **2.73%** | **2.47%** |
| Canopy now, estimate | 36.9% | 39.3% |
| Stricter baseline (sensitivity): per year / now | 2.52% / 37.5% | 2.07% / 40.4% |

Canopy cleared by year first seen (acres; 2020 is Jul-Dec, 2026 is through Oct 24):

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| Apex | 33 | 227 | 185 | 245 | 120 | 247 | 191 |
| Holly Springs | 56 | 203 | 194 | 132 | 153 | 61 | 64 |

**Holly Springs cleared a smaller share of its canopy per year than Apex: about 10% less (18% less on the stricter
baseline).** In 2010-2020 the County's figures put it 22% below Apex (1.81% against 2.33% of 2010 canopy a year).

## How it was checked
- Boundaries and 2020 canopy on the grid match the County's figures within 0.1% for both towns.
- Apex against the report: this run finds 834 of the 929 acres of the published v1.1 clearings (90%). It counts more in
  all (Apex now 36.9% against the report's 37.9%) because its starting forest is the County's 2020 map, which calls more
  edge and mixed cells forest than the report's satellite-era baselines: 359 of its 452 extra acres since late 2022 are on
  cells outside the release's 2022 forest. The stricter baseline (also clearly forest on satellite in spring 2020) gives
  37.5%. Holly Springs is lower than Apex on both.
- The 20 largest Holly Springs clearings (75% of its cleared ground) checked by eye on Sentinel-2 pictures,
  2020 against 2026 (`out/hs_top20_chips.png`): 19 clearly cleared, 1 (#17) partly forested in 2020. Two (#13, #15)
  are NC 540 highway work, which town tree rules do not govern.

## Caveats
- An estimate and a floor: it subtracts clearings of an acre or more and adds no regrowth. Same for both towns.
- Don't set the since-2020 rates beside the 2010-2020 ones as a speed-up or slow-down: the County measured net change
  in all canopy from aerial photos; this counts forest cleared in patches of an acre or more from satellite. Compare the
  towns within each period.
- Lower clearing under different rules doesn't show the rules caused it: growth, land and road projects differ.
- Changes from the release's method, forced by the 2020 start: baseline forest from the County's 2020 raster (cells at
  least half canopy), baseline composite 2020Q2, detection from 2020Q3, stable-forest reference required to be dense in
  every summer composite (with it every Q2/Q3 composite passes the leaf-on test, as in the release; the count is the
  same either way). Reflectance offset by processing baseline, as in release-v2's 2017 series.

## Before and after Holly Springs' March 1, 2022 UDO

Share of 2020 canopy cleared per year, by quarter first seen (main run; stricter baseline in brackets):

| Period | Apex | Holly Springs | Holly Springs as share of Apex |
|---|---|---|---|
| County study, 2010-2020 (different measure) | 2.33% | 1.81% | 0.78 |
| Jul 2020 - Mar 2022 (before the UDO) | 2.50% [2.23] | 3.76% [3.23] | 1.50 [1.45] |
| Apr 2022 - Dec 2023 | 3.15% [2.88] | 2.55% [1.89] | 0.81 [0.66] |
| Jan 2024 - Oct 2026 | 2.61% [2.48] | 1.61% [1.46] | 0.62 [0.59] |
| of which Jan 2025 - Oct 2026 | 3.33% [3.17] | 1.24% [1.08] | 0.37 [0.34] |

Consistent with the UDO slowing clearing in Holly Springs; it does not show cause. Projects complete before March 1, 2022
kept the old rules, and other things changed too (land left, roads, the market). The two NC 540 clearings (about 33 acres)
fall in the first period; without them Holly Springs is still above Apex there (about 3.4%).
