"""Zet een losse oude kaart (foto of scan) recht op het Rijksdriehoek-raster, voor de laag "Losse oude kaarten".

Invoer in oudekaarten/bron/:
  <naam>.jpg            de foto of scan
  <naam>.punten.json    {"punten": [{"tekening": [px, py], "rd": [x, y], "wat": "..."}, ...]}
                        minstens 3 punten; kies vaste punten die ook in de hoogtedata of op de kaart van nu
                        te zien zijn (kruisingen, grachthoeken, laanhoeken).
Uitvoer:
  oudekaarten/<naam>.webp   rechtgezet beeld, noorden boven, buiten de tekening doorzichtig
  oudekaarten.json          de lijst die de app leest; de regel voor <naam> wordt bijgewerkt (bb = RD-kader)

Het past een affiene transformatie (kleinste kwadraten) en drukt de rest per punt af in meters.
Oude kaarten zijn vaak vertekend; een rest van 10 tot 20 meter is normaal.

Gebruik:  python tools/oude_kaart.py <naam> "<titel>" "<bron/toelichting>" [meter_per_pixel]
"""
import json, sys, pathlib
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
naam, titel, bron = sys.argv[1], sys.argv[2], sys.argv[3]
mpp = float(sys.argv[4]) if len(sys.argv) > 4 else 0.3

pts = json.loads((ROOT / f"oudekaarten/bron/{naam}.punten.json").read_text(encoding="utf-8"))["punten"]
src = np.array([p["tekening"] for p in pts], float)
dst = np.array([p["rd"] for p in pts], float)
A = np.c_[src, np.ones(len(src))]
M = np.linalg.lstsq(A, dst, rcond=None)[0]  # [px py 1] @ M = [x y]
rest = np.hypot(*(A @ M - dst).T)
for p, r in zip(pts, rest):
    print(f"rest {r:5.1f} m  {p['wat']}")

img = Image.open(ROOT / f"oudekaarten/bron/{naam}.jpg").convert("RGBA")
w, h = img.size
hoeken = np.c_[[[0, 0], [w, 0], [0, h], [w, h]], np.ones(4)] @ M
x0, y0 = np.floor(hoeken.min(0))
x1, y1 = np.ceil(hoeken.max(0))
W, H = int((x1 - x0) / mpp), int((y1 - y0) / mpp)
# uitvoerpixel (u, v) -> RD (x0 + u*mpp, y1 - v*mpp) -> tekeningpixel
F = np.r_[M.T, [[0, 0, 1]]]
Fi = np.linalg.inv(F)
U = np.array([[mpp, 0, x0], [0, -mpp, y1], [0, 0, 1]])
T = Fi @ U
uit = img.transform((W, H), Image.AFFINE, tuple(T[:2].ravel()), resample=Image.BICUBIC)
uit.save(ROOT / f"oudekaarten/{naam}.webp", quality=82, method=6)

lijst_pad = ROOT / "oudekaarten.json"
lijst = json.loads(lijst_pad.read_text(encoding="utf-8")) if lijst_pad.exists() else []
lijst = [k for k in lijst if k["naam"] != naam]
lijst.append({"naam": naam, "titel": titel, "bron": bron, "bestand": f"oudekaarten/{naam}.webp",
              "bb": [x0, y0, x1, y1], "rest_m": round(float(rest.max()), 1)})
lijst_pad.write_text(json.dumps(lijst, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{W} x {H} px, kader RD {x0:.0f},{y0:.0f} tot {x1:.0f},{y1:.0f}")
