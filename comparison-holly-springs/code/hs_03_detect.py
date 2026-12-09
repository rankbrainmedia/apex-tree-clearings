#!/usr/bin/env python
"""Step 3: forest clearings of an acre or more since mid-2020, by the release's rule (code/04_detect.py), and each
town's canopy now = the County's 2020 canopy minus the canopy on those clearings (as in release-v2 wake_tca.py).

Changes from 04_detect.py, all forced by the start date:
  - baseline forest = the County's 2020 canopy raster, cells at least half canopy (the release used NAIP 2022);
  - baseline composite = 2020Q2 (Apr-Jun 2020, the last full quarter before the County's July 2020 flight);
    detection counts from 2020Q3, as the report's SINCE_Q does;
  - stable-forest and bare references are drawn from the County raster the same way the release drew them from NAIP.
Everything else (thresholds, leaf-on test, persistence, 1-acre patches) is the release's.
Writes WORK/detect.npz, OUT/canopy_since_2020.csv, OUT/canopy_since_2020_by_year.csv, OUT/summary.txt.
Sensitivity: HS_STRICT_BASE=1 HS_TAG=_strict writes the _strict files beside the main ones.
"""
import glob, json, os, warnings
import numpy as np, pandas as pd
from scipy import ndimage
import hs_config as C
warnings.simplefilter("ignore")
R = C.R
PX = 100 / R.M2_PER_AC

G = np.load(os.path.join(C.WORK, "grid.npz"))
frac, town = G["frac2020"], G["town_id"]
inb = np.isfinite(frac)                                  # inside the County's study area
frac0 = np.nan_to_num(frac)
forest = inb & (frac0 >= R.FOREST_FRAC)
Cz = {}
for f in sorted(glob.glob(os.path.join(C.WORK, "composite_*.npz"))):
    z = dict(np.load(f))
    if "ndvi" in z:
        Cz[os.path.basename(f)[10:16]] = z
Q = sorted(Cz)
assert Q[0] == C.BASE_Q, Q[:3]
STABLE_ALL_Q3 = os.environ.get("HS_STABLE_ALL_Q3", "1") == "1"   # stable forest: NBR > 0.6 in every Q3, not only the last two
FORCE_LEAFON = os.environ.get("HS_FORCE_LEAFON", "0") == "1"     # treat every Q2/Q3 as leaf-on, as every one was in the release
last_q3 = [q for q in Q if q.endswith("Q3")] if STABLE_ALL_Q3 else [q for q in Q if q.endswith("Q3")][-2:]

interior = ndimage.binary_erosion(forest & (frac0 >= 0.9), iterations=2)
stable = interior & (Cz[C.BASE_Q]["nbr"] > 0.6)
for q in last_q3:
    stable &= Cz[q]["nbr"] > 0.6
stable &= Cz[Q[-1]]["ndvi"] > 0.6
bare = inb & (frac0 == 0) & (Cz[C.BASE_Q]["ndvi"] < 0.25)

cal, state = {}, {}
for q in Q:
    z = Cz[q]; ok = z["count"] >= R.MIN_OBS
    rec = {"n_scenes": int(z["n_scenes_total"]), "n_used": int(z["n_scenes_used"])}
    s = {}
    for k, Tn in (("ndvi", R.T_NDVI), ("nbr", R.T_NBR)):
        fm = float(np.nanmedian(z[k][stable & ok])); bm = float(np.nanmedian(z[k][bare & ok]))
        s[k] = (z[k] - bm) / (fm - bm)
        p1 = float(np.nanpercentile(s[k][stable & ok], 1))
        rec[k] = dict(forest_med=round(fm, 4), bare_med=round(bm, 4), stable_p1_s=round(p1, 3), T_s=round(min(Tn, p1), 3))
    leafon = q[-1] in "23" and (FORCE_LEAFON or rec["nbr"]["stable_p1_s"] >= R.LEAFON_NBR_P1)
    rec["leaf_on"] = bool(leafon)
    cl = s["ndvi"] < rec["ndvi"]["T_s"]
    if leafon:
        cl |= s["nbr"] < rec["nbr"]["T_s"]
    st = np.where(cl, 1, 0).astype(np.int8)
    st[~ok | ~np.isfinite(s["ndvi"]) | (leafon & ~np.isfinite(s["nbr"]))] = -1
    state[q] = st
    rec["coverage_pct_towns"] = round(100 * float((ok & (town > 0)).sum()) / (town > 0).sum(), 1)
    rec["stable_fp_pct"] = round(100 * float(((st == 1) & stable).sum()) / max(1, ((st >= 0) & stable).sum()), 2)
    cal[q] = rec

cand = forest & (state[C.BASE_Q] == 0)
STRICT_BASE = os.environ.get("HS_STRICT_BASE", "0") == "1"      # sensitivity: also require clearly forest (NDVI-s and NBR-s >= 0.8) in 2020Q2
if STRICT_BASE:
    z, c = Cz[C.BASE_Q], cal[C.BASE_Q]
    sn = (z["ndvi"] - c["ndvi"]["bare_med"]) / (c["ndvi"]["forest_med"] - c["ndvi"]["bare_med"])
    sb = (z["nbr"] - c["nbr"]["bare_med"]) / (c["nbr"]["forest_med"] - c["nbr"]["bare_med"])
    cand &= (sn >= 0.8) & (sb >= 0.8)
ambig = forest & (state[C.BASE_Q] != 0)
det_q = Q[1:]
first = np.full(frac.shape, -1, np.int16); confirmed = np.zeros(frac.shape, bool)
later_ok = np.ones(frac.shape, bool); later_has = np.zeros(frac.shape, bool)
for i in range(len(det_q) - 1, -1, -1):
    q = det_q[i]; st = state[q]
    hit = cand & (st == 1) & later_ok
    first[hit] = i; confirmed[hit] = later_has[hit]
    later_has |= st == 1
    if cal[q]["leaf_on"]:
        later_ok &= st != 0
cleared = first >= 0
lab, n = ndimage.label(cleared, structure=np.ones((3, 3), int))
sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1))
kept = np.isin(lab, np.where(sizes >= R.MIN_PX)[0] + 1)
np.savez_compressed(os.path.join(C.WORK, f"detect{os.environ.get('HS_TAG', '')}.npz"), first=first, confirmed=confirmed, kept=kept, cand=cand, ambig=ambig, stable=stable, bare=bare)
json.dump(dict(quarters=Q, det_quarters=det_q, calibration=cal), open(os.path.join(C.OUT, f"calibration{os.environ.get('HS_TAG', '')}.json"), "w"), indent=1)

# ------------------------------------------------------------------ per town
span = (pd.Timestamp("2026-10-24") - pd.Timestamp("2020-07-01")).days / 365.25
COUNTY = {"APEX": dict(c10=58.163629, c20=44.596960, acres=16217.17), "HOLLY SPRINGS": dict(c10=56.731947, c20=46.454721, acres=11913.66)}
qyear = np.array([int(q[:4]) for q in det_q])
rows, yrows = [], []
for i, name in enumerate(C.TOWNS):
    m = town == i + 1
    a = m.sum() * PX; c20 = float(frac0[m].sum()) * PX
    lost = float(frac0[m & kept].sum()) * PX
    lost_conf = float(frac0[m & kept & confirmed].sum()) * PX
    now = 100 * (c20 - lost) / a
    k = COUNTY[name]
    rows.append(dict(town=name.title(), acres=round(a), canopy_2010_pct_county=round(k["c10"], 1), canopy_2020_pct_county=round(k["c20"], 1),
                     canopy_2020_acres_grid=round(c20), canopy_2020_pct_grid=round(100 * c20 / a, 1),
                     forest_cells_2020_acres=round((m & forest).sum() * PX), baseline_ambiguous_acres=round((m & ambig).sum() * PX),
                     cleared_cells_acres=round((m & kept).sum() * PX), canopy_cleared_acres=round(lost), canopy_cleared_confirmed_acres=round(lost_conf),
                     share_of_2020_canopy_cleared_pct=round(100 * lost / c20, 1), est_canopy_now_pct=round(now, 1),
                     points_2020_to_now=round(now - 100 * c20 / a, 1), points_per_year_2020_to_now=round((now - 100 * c20 / a) / span, 2),
                     share_of_canopy_lost_per_year_2020_to_now_pct=round(100 * lost / c20 / span, 2),
                     points_per_year_2010_2020_county=round((k["c20"] - k["c10"]) / 10, 2),
                     share_of_canopy_lost_per_year_2010_2020_county_pct=round(100 * (k["c10"] - k["c20"]) / k["c10"] / 10, 2)))
    for y in range(2020, 2027):
        mm = m & kept & (first >= 0) & (qyear[np.maximum(first, 0)] == y)
        yrows.append(dict(town=name.title(), year=y, canopy_cleared_acres=round(float(frac0[mm].sum()) * PX, 1), cleared_cells_acres=round(mm.sum() * PX, 1)))
T = pd.DataFrame(rows); Y = pd.DataFrame(yrows)
TAG = os.environ.get("HS_TAG", "")
T.to_csv(os.path.join(C.OUT, f"canopy_since_2020{TAG}.csv"), index=False); Y.to_csv(os.path.join(C.OUT, f"canopy_since_2020_by_year{TAG}.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print(T.T.to_string()); print(Y.pivot(index="year", columns="town", values="canopy_cleared_acres").to_string())
print("quarters:", " ".join(f"{q}{'*' if cal[q]['leaf_on'] else ''}:{cal[q]['n_used']}/{cal[q]['n_scenes']} cov{cal[q]['coverage_pct_towns']}% fp{cal[q]['stable_fp_pct']}" for q in Q))
