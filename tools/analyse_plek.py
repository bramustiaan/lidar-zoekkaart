"""Maak analysebeelden van de hoogtedata (AHN) rond een plek, voor visuele interpretatie.

Per plek komen in analyses/<naam>/:
  lrm_klein.png    lokaal reliëf, straal 10 m  (kleine sporen: greppels, muurruggen, huisplaatsen)
  lrm_groot.png    lokaal reliëf, straal 25 m  (grachten, kasteelterreinen, heuvels)
  schaduw.png      schaduwreliëf uit vier richtingen
  kaart1850.png    historische kaart (Kadaster Topotijdreis, rond 1850)
  luchtfoto.png    actuele luchtfoto (PDOK)
  info.json        coördinaten, hoogtes en instellingen
Alle beelden hebben hetzelfde raster van 50 m (kolommen A, B, C..., rijen 1, 2, 3...),
zodat je plekken kunt aanwijzen als bijvoorbeeld "vak F7".

Gebruik:  python tools/analyse_plek.py <naam> <x_rd> <y_rd> [grootte_in_meters] [contrast]
  contrast: 1 = standaard (±25 en ±50 cm), 0.4 = gevoeliger (±10 en ±20 cm)
Voorbeeld: python tools/analyse_plek.py lichtenberg 224339 435178 600
"""
import io, json, sys, pathlib, urllib.request
import numpy as np
import tifffile
from scipy import ndimage
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "zoekkaart/1.0"}
CEL = 0.5  # AHN-resolutie in meters
RASTER = 50  # rasterlijnen om de 50 m


def haal(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()


def hoogtedata(x0, y0, x1, y1, cov="dtm_05m"):
    url = (f"https://service.pdok.nl/rws/ahn/wcs/v1_0?service=WCS&version=2.0.1&request=GetCoverage"
           f"&CoverageId={cov}&format=image/tiff&subset=x({x0},{x1})&subset=y({y0},{y1})")
    z = tifffile.imread(io.BytesIO(haal(url))).astype("float64")
    z[~(z < 1e30)] = np.nan
    return z


def gemiddelde(z, straal_px):
    """Gemiddelde in een vierkant, alleen over geldige cellen."""
    geldig = ~np.isnan(z)
    w = 2 * straal_px + 1
    s = ndimage.uniform_filter(np.where(geldig, z, 0), w, mode="nearest")
    c = ndimage.uniform_filter(geldig.astype(float), w, mode="nearest")
    with np.errstate(invalid="ignore", divide="ignore"):
        m = s / c
    m[~geldig] = np.nan
    return m


def schaduw(z, overdrijving=3):
    zf = np.where(np.isnan(z), np.nanmean(z), z)
    gy, gx = np.gradient(zf, CEL)  # gy: naar het zuiden (rij omlaag)
    gx, gn = gx * overdrijving, -gy * overdrijving  # gn: helling naar het noorden
    n = np.sqrt(gx ** 2 + gn ** 2 + 1)
    tot = 0
    for az in (225, 270, 315, 360):
        t, a = np.radians(az), np.radians(35)
        L = (np.sin(t) * np.cos(a), np.cos(t) * np.cos(a), np.sin(a))
        tot = tot + np.clip((-gx * L[0] - gn * L[1] + L[2]) / n, 0, None)
    hs = np.clip(tot / 4 * 1.25, 0, 1)
    hs[np.isnan(z)] = np.nan
    return hs


def kaart_1850(x0, y0, x1, y1, jaar=1850):
    """Plak Topotijdreis-tegels (niveau 11, 1,5875 m/px) aan elkaar en snij het gebied uit."""
    ox, oy, res, ts = -30515500.0, 31112400.0, 3251.206502413005 / 2 ** 11, 256
    c0, c1 = int((x0 - ox) / (res * ts)), int((x1 - ox) / (res * ts))
    r0, r1 = int((oy - y1) / (res * ts)), int((oy - y0) / (res * ts))
    beeld = Image.new("RGB", ((c1 - c0 + 1) * ts, (r1 - r0 + 1) * ts), "white")
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            u = (f"https://tiles.arcgis.com/tiles/nSZVuSZjHpEZZbRo/arcgis/rest/services/"
                 f"Historische_tijdreis_{jaar}/MapServer/tile/11/{r}/{c}")
            try:
                beeld.paste(Image.open(io.BytesIO(haal(u))).convert("RGB"), ((c - c0) * ts, (r - r0) * ts))
            except Exception:
                pass
    lx, ty = ox + c0 * ts * res, oy - r0 * ts * res
    box = [round((x0 - lx) / res), round((ty - y1) / res), round((x1 - lx) / res), round((ty - y0) / res)]
    return np.asarray(beeld.crop(box))


def luchtfoto(x0, y0, x1, y1, px):
    u = (f"https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0?service=WMS&version=1.3.0&request=GetMap"
         f"&layers=Actueel_orthoHR&styles=&crs=EPSG:28992&bbox={x0},{y0},{x1},{y1}"
         f"&width={px}&height={px}&format=image/jpeg")
    return np.asarray(Image.open(io.BytesIO(haal(u))).convert("RGB"))


def teken(beeld, pad, titel, x0, y0, x1, y1, cmap=None, vmin=None, vmax=None, legenda=None):
    RASTER = 50 if (x1 - x0) >= 400 else 25
    fig, ax = plt.subplots(figsize=(11, 11), dpi=110)
    ax.imshow(beeld, extent=(x0, x1, y0, y1), cmap=cmap, vmin=vmin, vmax=vmax, interpolation="bilinear")
    kol = range(int(x0), int(x1), RASTER)
    rij = range(int(y1), int(y0), -RASTER)
    for i, x in enumerate(kol):
        ax.axvline(x, color="k", lw=0.4, alpha=0.45)
        ax.text(x + RASTER / 2, y1 + 4, chr(65 + i), ha="center", va="bottom", fontsize=9)
    for j, y in enumerate(rij):
        ax.axhline(y, color="k", lw=0.4, alpha=0.45)
        ax.text(x0 - 4, y - RASTER / 2, str(j + 1), ha="right", va="center", fontsize=9)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ax.plot(cx, cy, marker="+", color="lime", ms=22, mew=2.5)
    sb = 100 if (x1 - x0) >= 400 else 50
    ax.plot([x0 + 10, x0 + 10 + sb], [y0 + 10, y0 + 10], color="k", lw=4)
    ax.text(x0 + 10 + sb / 2, y0 + 10 + (x1 - x0) / 100, f"{sb} m", ha="center", fontsize=10, weight="bold")
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(titel + "   (noorden boven, groen kruis = plek)", fontsize=11)
    if legenda:
        ax.text(0.01, -0.025, legenda, transform=ax.transAxes, fontsize=9, va="top")
    fig.savefig(pad, bbox_inches="tight"); plt.close(fig)


def main():
    naam, x, y = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    half = (float(sys.argv[4]) if len(sys.argv) > 4 else 600) / 2
    k = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
    x0, y0, x1, y1 = int(x - half), int(y - half), int(x + half), int(y + half)
    uit = ROOT / "analyses" / naam
    uit.mkdir(parents=True, exist_ok=True)

    z = hoogtedata(x0, y0, x1, y1)
    zs = gemiddelde(z, 1)  # lichte ruisonderdrukking (1,5 m)
    lrm10, lrm25 = zs - gemiddelde(zs, 20), zs - gemiddelde(zs, 50)
    kenmerk = lambda a, k: np.ma.masked_invalid(a)

    teken(kenmerk(lrm10, .25), uit / "lrm_klein.png", f"{naam}: lokaal reliëf, straal 10 m", x0, y0, x1, y1,
          cmap="RdBu_r", vmin=-.25*k, vmax=.25*k, legenda=f"blauw = lager dan omgeving, rood = hoger; schaal ±{25*k:.0f} cm")
    teken(kenmerk(lrm25, .5), uit / "lrm_groot.png", f"{naam}: lokaal reliëf, straal 25 m", x0, y0, x1, y1,
          cmap="RdBu_r", vmin=-.5*k, vmax=.5*k, legenda=f"blauw = lager dan omgeving, rood = hoger; schaal ±{50*k:.0f} cm")
    teken(np.ma.masked_invalid(schaduw(zs)), uit / "schaduw.png", f"{naam}: schaduwreliëf (3x overdreven)",
          x0, y0, x1, y1, cmap="gray", vmin=0, vmax=1)
    try:
        teken(kaart_1850(x0, y0, x1, y1), uit / "kaart1850.png", f"{naam}: kaart rond 1850", x0, y0, x1, y1)
    except Exception as e:
        print("kaart 1850 mislukt:", e)
    try:
        teken(luchtfoto(x0, y0, x1, y1, 1200), uit / "luchtfoto.png", f"{naam}: luchtfoto", x0, y0, x1, y1)
    except Exception as e:
        print("luchtfoto mislukt:", e)

    info = dict(naam=naam, x=x, y=y, bbox=[x0, y0, x1, y1], raster_m=50 if 2 * half >= 400 else 25, contrast=k,
                hoogte_min=round(float(np.nanmin(z)), 2), hoogte_max=round(float(np.nanmax(z)), 2),
                hoogte_plek=round(float(zs[int((y1 - y) / CEL), int((x - x0) / CEL)]), 2),
                leeg_percentage=round(float(np.isnan(z).mean() * 100), 1))
    (uit / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps(info))


if __name__ == "__main__":
    main()
