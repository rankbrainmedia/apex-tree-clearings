#!/usr/bin/env python
"""Step 1: the two towns' corporate limits as in the County report (layer 3), the shared grid, and the
County's 2020 1 m canopy raster averaged to 10 m. Writes WORK/grid.npz, WORK/towns.gpkg."""
import io, json, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np, geopandas as gpd, requests, rasterio, shapely
from shapely.geometry import Polygon, LinearRing
from affine import Affine
from rasterio import features
from rasterio.warp import reproject, Resampling
from pyproj import Transformer
import hs_config as C

def get(url, params):
    for i in range(5):
        try:
            r = requests.get(url, params=params, timeout=180); r.raise_for_status(); return r
        except Exception as e:
            err = e
    raise err

def town_geometry(name):
    """Esri JSON rings: outer rings clockwise, holes counter-clockwise. (The geojson output fills the holes.)"""
    j = get(f"{C.WAKE_LAYERS}/3/query", dict(where=f"LONG_NAME='{name}'", outFields="LONG_NAME,ACRES,CANOPY_ACRES,CANOPY_PERCENT,CANOPY_ACRES2010,CANOPY_PERCENT2010", outSR=C.EPSG, f="json")).json()
    f = j["features"][0]
    rings = f["geometry"]["rings"]
    P = lambda rs: shapely.union_all([shapely.make_valid(Polygon(r)) for r in rs])
    g = P([r for r in rings if not LinearRing(r).is_ccw]).difference(P([r for r in rings if LinearRing(r).is_ccw]))
    return dict(f["attributes"], geometry=g)

T = gpd.GeoDataFrame([town_geometry(t) for t in C.TOWNS], crs=C.EPSG)
T.to_file(os.path.join(C.WORK, "towns.gpkg"))
x0, y0, x1, y1 = T.total_bounds
X0, Y0 = int((x0 - C.PAD) // 10 * 10), int((y0 - C.PAD) // 10 * 10)
X1, Y1 = int(-(-(x1 + C.PAD) // 10) * 10), int(-(-(y1 + C.PAD) // 10) * 10)
W, H = (X1 - X0) // 10, (Y1 - Y0) // 10
T10 = Affine(10, 0, X0, 0, -10, Y1)
print("grid", X0, X1, Y0, Y1, W, H)
town_id = features.rasterize([(g, i + 1) for i, g in enumerate(T.geometry)], out_shape=(H, W), transform=T10, dtype="uint8")

# County 2020 canopy (1 deciduous, 2 coniferous) at 1 m, in blocks, then averaged to the 10 m grid
GRID = os.path.join(C.WORK, "grid.npz")
cached = None
if os.path.exists(GRID):
    z = np.load(GRID)
    if [int(z[k]) for k in ("X0", "X1", "Y0", "Y1")] == [X0, X1, Y0, Y1]:
        cached = z["frac2020"]
info = get(C.CANOPY_2020_IMG, {"f": "json"}).json()
e, px = info["extent"], info["pixelSizeX"]
crs_src = "EPSG:2264"   # NC State Plane (ft), as in the release's wake_tca.py
tr = Transformer.from_crs(C.EPSG, crs_src, always_xy=True)
xs, ys = tr.transform([X0, X1, X0, X1], [Y0, Y0, Y1, Y1])
c0, c1 = int((min(xs) - e["xmin"]) / px) - 4, int((max(xs) - e["xmin"]) / px) + 5
r0, r1 = int((e["ymax"] - max(ys)) / px) - 4, int((e["ymax"] - min(ys)) / px) + 5
B = 3500
frac = np.zeros((H, W), np.float32); wsum = np.zeros((H, W), np.float32)
jobs = [(r, c) for r in range(r0, r1, B) for c in range(c0, c1, B)]
print("canopy blocks", len(jobs), "pixel", px, crs_src, flush=True)

def one(rc):
    r, c = rc
    h, w = min(B, r1 - r), min(B, c1 - c)
    bb = (e["xmin"] + c * px, e["ymax"] - (r + h) * px, e["xmin"] + (c + w) * px, e["ymax"] - r * px)
    t = get(C.CANOPY_2020_IMG + "/exportImage", dict(bbox=",".join(f"{v:.6f}" for v in bb), size=f"{w},{h}", format="tiff", pixelType="U8", interpolation="RSP_NearestNeighbor", f="image"))
    with rasterio.open(io.BytesIO(t.content)) as s:
        a = s.read(1)
    assert a.shape == (h, w), (a.shape, h, w)
    src = (((a == 1) | (a == 2)) * 100).astype(np.uint8)
    tf = Affine(px, 0, e["xmin"] + c * px, 0, -px, e["ymax"] - r * px)
    dst = np.full((H, W), np.nan, np.float32)
    reproject(src, dst, src_transform=tf, src_crs=crs_src, dst_transform=T10, dst_crs=f"EPSG:{C.EPSG}", resampling=Resampling.average, dst_nodata=np.nan)
    return dst

with ThreadPoolExecutor(4) as ex:
    for i, d in enumerate(ex.map(one, [] if cached is not None else jobs)):
        ok = np.isfinite(d); frac[ok] += d[ok]; wsum[ok] += 1
        print(f"  block {i + 1}/{len(jobs)}", flush=True)
frac = cached if cached is not None else np.where(wsum > 0, frac / np.maximum(wsum, 1) / 100, np.nan).astype(np.float32)
np.savez_compressed(GRID, X0=X0, X1=X1, Y0=Y0, Y1=Y1, frac2020=frac, town_id=town_id)
for i, r in T.iterrows():
    m = town_id == i + 1
    print(f"{r.LONG_NAME}: {m.sum() * 100 / 4046.8564:,.0f} ac on grid (County {r.ACRES:,.0f}); canopy 2020 {np.nansum(frac[m]) * 100 / 4046.8564:,.0f} ac (County {r.CANOPY_ACRES:,.0f})")
