"""Shared settings for the Apex / Holly Springs canopy-since-2020 comparison.

One 10 m grid (EPSG:32617, Sentinel-2 17SPV pixel grid) covers both towns, so both get the identical method.
Thresholds and masking rules are the release's (code/config.py); only the area, dates and baseline change.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "code"))
import config as R  # noqa: E402  the release's settings

WORK = os.environ.get("HS_WORK", os.path.join(HERE, "..", "work"))   # cache, not in git
OUT = os.path.join(HERE, "..", "out")
os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)

WAKE_LAYERS = "https://services1.arcgis.com/a7CWfuGP5ZnLYE7I/arcgis/rest/services/Land_Cover_Canopy_Change_Metrics/FeatureServer"
CANOPY_2020_IMG = "https://maps.raleighnc.gov/images/rest/services/DeciduousConiferousCanopy2020/ImageServer"
TOWNS = ("APEX", "HOLLY SPRINGS")
DATE_START = "2020-04-01T00:00:00Z"     # 2020Q2 = baseline composite (the County's NAIP flight was July 2020)
DATE_END = "2026-10-24T23:59:59Z"       # the release's cut-off
BASE_Q = "2020Q2"
FIRST_Q = "2020Q3"                       # first quarter counted, as in the report (SINCE_Q)
EPSG = 32617
PAD = 300                                # metres around the two towns
