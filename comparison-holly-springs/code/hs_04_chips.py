#!/usr/bin/env python
"""Step 4: before (2020Q3) / after (2026Q3) Sentinel-2 true-colour pictures of the 20 largest clearings in Holly Springs
(main run), with the detected outline in yellow, for a check by eye. Writes OUT/hs_top20_chips.png and OUT/hs_top20.csv."""
import os, json
import numpy as np, pandas as pd
from scipy import ndimage
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import hs_config as C
PX = 100 / C.R.M2_PER_AC
G = np.load(os.path.join(C.WORK, "grid.npz")); D = np.load(os.path.join(C.WORK, "detect.npz"))
dq = json.load(open(os.path.join(C.OUT, "calibration.json")))["det_quarters"]
m = D["kept"] & (G["town_id"] == 2)
lab, n = ndimage.label(m, structure=np.ones((3, 3), int))
sz = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1))
top = np.argsort(sz)[::-1][:20] + 1
rgb = lambda q: np.dstack([np.load(os.path.join(C.WORK, f"composite_{q}.npz"))[b] for b in ("B04", "B03", "B02")])
A, B = rgb("2020Q3"), rgb("2026Q3")
show = lambda x: np.clip(np.nan_to_num(x) / 0.15, 0, 1) ** 0.8
fig, ax = plt.subplots(10, 4, figsize=(12, 30)); rows = []
X0, Y1 = int(G["X0"]), int(G["Y1"])
for k, pid in enumerate(top):
    sl = ndimage.find_objects((lab == pid).astype(int))[0]
    cy, cx = (sl[0].start + sl[0].stop) // 2, (sl[1].start + sl[1].stop) // 2
    r = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) // 2 + 15
    win = (slice(max(cy - r, 0), cy + r), slice(max(cx - r, 0), cx + r))
    fq = D["first"][lab == pid]; q = dq[int(np.median(fq))]
    ac = sz[pid - 1] * PX
    rows.append(dict(rank=k + 1, acres=round(ac, 1), first_quarter=q, x_utm=X0 + cx * 10 + 5, y_utm=Y1 - cy * 10 - 5))
    for j, (img, t) in enumerate(((A, "Jul-Sep 2020"), (B, "Jul-Sep 2026"))):
        a = ax[k // 2, (k % 2) * 2 + j]
        a.imshow(show(img[win])); a.contour(lab[win] == pid, levels=[0.5], colors="yellow", linewidths=0.8)
        a.set_title(f"#{k + 1} {ac:.0f} ac {q} | {t}", fontsize=8); a.axis("off")
plt.tight_layout(); plt.savefig(os.path.join(C.OUT, "hs_top20_chips.png"), dpi=80)
pd.DataFrame(rows).to_csv(os.path.join(C.OUT, "hs_top20.csv"), index=False)
print(pd.DataFrame(rows).to_string(index=False), "\ntop-20 share of HS cleared cells:", round(sum(r["acres"] for r in rows) / (m.sum() * PX) * 100), "%")
