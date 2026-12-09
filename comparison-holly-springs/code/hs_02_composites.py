#!/usr/bin/env python
"""Step 2: Sentinel-2 L2A quarterly clear-pixel median composites over the shared grid, 2020Q2 to Oct 24, 2026.

The release's 03_composites.py, unchanged in its masking, scene-skip rule and medians, with two changes:
  - the grid is the two-town grid of hs_01_inputs.py;
  - reflectance offset by processing baseline, as in release-v2's s2_composites_2017.py: -1000 only where
    s2:processing_baseline >= 04.00 (scenes before late January 2022 have none).
Writes WORK/items.json, WORK/composite_<Q>.npz, WORK/scenes.csv.  Usage: python hs_02_composites.py [QUARTER ...]
"""
import json, os, sys, warnings
from concurrent.futures import ThreadPoolExecutor
import numpy as np, rasterio, pystac, pystac_client
import planetary_computer as pc
from rasterio.windows import from_bounds
from pyproj import Transformer
from scipy import ndimage
import hs_config as C
R = C.R
for k, v in dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MULTIRANGE="YES", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES",
                 VSI_CACHE="TRUE", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="2").items():
    os.environ.setdefault(k, v)
G = np.load(os.path.join(C.WORK, "grid.npz"))
X0, X1, Y0, Y1 = (int(G[k]) for k in ("X0", "X1", "Y0", "Y1"))
W, H = (X1 - X0) // 10, (Y1 - Y0) // 10
quarter_of = lambda d: f"{d.year}Q{(d.month - 1) // 3 + 1}"


def stac_items():
    fn = os.path.join(C.WORK, "items.json")
    if not os.path.exists(fn):
        lon, lat = Transformer.from_crs(C.EPSG, 4326, always_xy=True).transform([X0, X1], [Y0, Y1])
        bb = [min(lon), min(lat), max(lon), max(lat)]
        it = pystac_client.Client.open(R.STAC_URL).search(collections=[R.COLLECTION], bbox=bb, datetime=f"{C.DATE_START}/{C.DATE_END}").items()
        raw = [i.to_dict() for i in it if i.properties.get("s2:mgrs_tile") == R.MGRS_TILE]
        json.dump(raw, open(fn, "w")); print(f"bbox {bb}: {len(raw)} items on {R.MGRS_TILE}")
    best = {}
    for d in json.load(open(fn)):
        p = d["properties"]; key = (p["datetime"][:19], p["sat:relative_orbit"])
        if key not in best or d["id"] > best[key]["id"]:
            best[key] = d
    return sorted((pystac.Item.from_dict(d) for d in best.values()), key=lambda i: i.datetime)


def read_window(href):
    with rasterio.open(href) as src:
        win = from_bounds(X0, Y0, X1, Y1, transform=src.transform).round_offsets().round_lengths()
        return src.read(1, window=win, boundless=True, fill_value=0)


def read_band(href, res):
    a = read_window(href)
    if res == 20:
        a = np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)
    assert a.shape == (H, W), (a.shape, href)
    return a


def process_scene(item):
    item = pc.sign(item); a = item.assets
    offset = -1000.0 if float(item.properties.get("s2:processing_baseline", "0")) >= 4.0 else 0.0
    scl20, err = None, None
    for _ in range(3):
        try:
            scl20 = read_window(a["SCL"].href); break
        except Exception as e:
            err = e
    if scl20 is None:
        return item.id, None, f"error SCL {err}"
    cloud = ndimage.binary_dilation(np.isin(scl20, R.CLOUD_SCL), iterations=R.CLOUD_DILATE)
    clear20 = np.isin(scl20, R.KEEP_SCL) & ~cloud
    clear = np.repeat(np.repeat(clear20, 2, 0), 2, 1)
    frac = clear.mean(); covered = max(float((scl20 > 0).mean()), 1e-6)
    if frac < R.MIN_SCENE_CLEAR or clear20.mean() / covered < R.MIN_CLEAR_OF_COVERED:
        return item.id, {"frac": float(frac)}, "skip"
    for attempt in range(3):
        try:
            bands = {b: (read_band(a[b].href, r).astype(np.float32) + offset) / 10000.0
                     for b, r in (("B02", 10), ("B03", 10), ("B04", 10), ("B08", 10), ("B11", 20), ("B12", 20))}
            break
        except Exception as e:
            err = e
    else:
        return item.id, None, f"error bands {err}"
    valid = clear & (bands["B04"] > -0.05) & (bands["B08"] > 0)

    def nd(p, q):
        with np.errstate(divide="ignore", invalid="ignore"):
            v = (p - q) / (p + q)
        v[~valid] = np.nan
        return v.astype(np.float32)
    out = {"ndvi": nd(bands["B08"], bands["B04"]), "nbr": nd(bands["B08"], bands["B12"]), "ndmi": nd(bands["B08"], bands["B11"])}
    for b in ("B02", "B03", "B04"):
        v = bands[b].copy(); v[~valid] = np.nan; out[b] = v.astype(np.float32)
    out["frac"] = float(valid.mean())
    return item.id, out, "ok"


def main(quarters=None):
    items = stac_items(); byq = {}
    for it in items:
        byq.setdefault(quarter_of(it.datetime), []).append(it)
    qs = [q for q in sorted(byq) if not quarters or q in quarters]
    print(f"{len(items)} unique scenes in {len(byq)} quarters", flush=True)
    log_fn = os.path.join(C.WORK, "scenes.csv")
    done = {l.split(",")[1] for l in open(log_fn) if l.strip()} if os.path.exists(log_fn) else set()
    log = open(log_fn, "a")
    for q in qs:
        fn = os.path.join(C.WORK, f"composite_{q}.npz")
        if os.path.exists(fn):
            print(q, "cached"); continue
        stacks = {k: [] for k in ("ndvi", "nbr", "ndmi", "B02", "B03", "B04")}
        n_used, failed = 0, []
        with ThreadPoolExecutor(8) as ex:
            for iid, out, status in ex.map(process_scene, byq[q]):
                if status.startswith("error"):
                    failed.append((iid, status)); continue
                if iid not in done:
                    log.write(f"{q},{iid},{status},{out['frac']:.4f}\n"); log.flush()
                if status == "ok":
                    n_used += 1
                    for k in stacks:
                        stacks[k].append(out[k])
        if failed:
            for f in failed:
                print("FAILED", *f)
            sys.exit(f"{q}: {len(failed)} scene(s) failed to download; re-run to retry")
        res = {"n_scenes_total": len(byq[q]), "n_scenes_used": n_used}
        if n_used:
            res["count"] = np.isfinite(np.stack(stacks["ndvi"])).sum(0).astype(np.int16)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                for k, v in stacks.items():
                    res[k] = np.nanmedian(np.stack(v), axis=0).astype(np.float32)
        np.savez_compressed(fn, **res)
        print(q, "scenes", len(byq[q]), "used", n_used, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
