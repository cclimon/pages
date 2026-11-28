"""Embassies of Madrid - flag map, styled after the "Embassies of London" poster.

Offline build: schematic basemap (hand-drawn approximations of the Manzanares,
main parks, main avenues and Voronoi-style district areas) plus flags from the
`flag-icons` package placed at approximate embassy positions (embassies.csv).
Replace embassies.csv lat/lon with geocoded values to sharpen the map.

Usage:  python make_map.py [out.png]
"""
import csv
import io
import sys
from collections import Counter
from pathlib import Path

import cairosvg
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
from matplotlib.patches import Polygon as MplPolygon
from PIL import Image
from scipy.spatial import Voronoi
from shapely.geometry import LineString, Polygon, box

HERE = Path(__file__).parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "embassies_madrid.png"

# ---- style (matches the London poster) -------------------------------------
BG, LAND, OUTSIDE = "#f3efe4", "#e6dfd0", "#c4c6bb"
PARK, WATER, ROAD = "#aebd9f", "#4f86a8", "#f7f4ea"
BORDER, INK, SUB = "#8c8a80", "#1f2d2b", "#5e6a68"
BAR = "#5c7570"

# ---- map frame (lon/lat) and local km projection ----------------------------
LON0, LON1, LAT0, LAT1 = -3.770, -3.610, 40.405, 40.487
KX, KY = 111.32 * np.cos(np.radians(40.43)), 110.57


def proj(lon, lat):
    return (np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY


def P(pts):
    a = np.array(pts)
    x, y = proj(a[:, 0], a[:, 1])
    return np.c_[x, y]


W, H = (LON1 - LON0) * KX, (LAT1 - LAT0) * KY
FRAME = box(0, 0, W, H)

# ---- districts (centroids, lon/lat); shown as nearest-centroid areas --------
DISTRICTS = {
    "Centro": (-3.7038, 40.4153), "Arganzuela": (-3.6980, 40.3980),
    "Retiro": (-3.6760, 40.4070), "Salamanca": (-3.6770, 40.4290),
    "Chamartín": (-3.6780, 40.4600), "Tetuán": (-3.7010, 40.4600),
    "Chamberí": (-3.7040, 40.4350), "Fuencarral-\nEl Pardo": (-3.7250, 40.4950),
    "Moncloa-\nAravaca": (-3.7500, 40.4400), "Latina": (-3.7500, 40.3950),
    "Carabanchel": (-3.7300, 40.3780), "Usera": (-3.7050, 40.3780),
    "Puente de\nVallecas": (-3.6600, 40.3900), "Moratalaz": (-3.6450, 40.4050),
    "Ciudad Lineal": (-3.6500, 40.4400), "Hortaleza": (-3.6400, 40.4780),
    "San Blas": (-3.6100, 40.4300),
}
names = list(DISTRICTS)
cent = P(list(DISTRICTS.values()))

# ---- schematic geography (lon, lat) -----------------------------------------
RIVER = [(-3.752, 40.505), (-3.745, 40.488), (-3.738, 40.470), (-3.736, 40.455),
         (-3.731, 40.444), (-3.728, 40.4375), (-3.7240, 40.4285), (-3.7226, 40.4167),
         (-3.7203, 40.4120), (-3.7188, 40.4065), (-3.7100, 40.3980), (-3.6985, 40.3910),
         (-3.6890, 40.3790), (-3.6850, 40.3700)]
PARKS = {
    "Casa de Campo": [(-3.790, 40.405), (-3.775, 40.398), (-3.752, 40.402), (-3.735, 40.412),
                      (-3.738, 40.428), (-3.750, 40.440), (-3.772, 40.442), (-3.790, 40.430)],
    "Parque del Oeste": [(-3.7275, 40.4245), (-3.7215, 40.4245), (-3.7185, 40.4340), (-3.7215, 40.4400),
                         (-3.7260, 40.4380)],
    "Retiro": [(-3.6925, 40.4100), (-3.6760, 40.4100), (-3.6745, 40.4170), (-3.6800, 40.4215),
               (-3.6900, 40.4215)],
    "Dehesa de la Villa": [(-3.7300, 40.4510), (-3.7190, 40.4500), (-3.7180, 40.4600), (-3.7280, 40.4610)],
    "Ciudad Universitaria": [(-3.7350, 40.4400), (-3.7250, 40.4400), (-3.7240, 40.4490), (-3.7340, 40.4500)],
    "Monte de El Pardo": [(-3.775, 40.470), (-3.745, 40.468), (-3.742, 40.500), (-3.775, 40.500)],
    "Juan Carlos I": [(-3.6240, 40.4560), (-3.6070, 40.4560), (-3.6050, 40.4680), (-3.6230, 40.4690)],
    "El Capricho": [(-3.6120, 40.4560), (-3.6030, 40.4560), (-3.6030, 40.4620), (-3.6120, 40.4620)],
    "Tierno Galván": [(-3.6900, 40.3850), (-3.6700, 40.3860), (-3.6700, 40.3960), (-3.6890, 40.3950)],
    "Quinta Molinos": [(-3.6450, 40.4430), (-3.6380, 40.4430), (-3.6380, 40.4480), (-3.6450, 40.4480)],
    "Madrid Río": [(-3.7265, 40.4170), (-3.7195, 40.4170), (-3.7120, 40.3990), (-3.7190, 40.4060)],
}
AVENUES = {  # (lon, lat) polylines
    "Castellana": [(-3.6925, 40.4950), (-3.6893, 40.4660), (-3.6925, 40.4465), (-3.6892, 40.4254),
                   (-3.6932, 40.4192), (-3.6905, 40.4065), (-3.6900, 40.3900)],
    "Serrano": [(-3.6865, 40.4200), (-3.6865, 40.4480)],
    "Velázquez": [(-3.6830, 40.4210), (-3.6840, 40.4470)],
    "Alcalá": [(-3.6932, 40.4192), (-3.6700, 40.4235), (-3.6450, 40.4330), (-3.6100, 40.4400)],
    "Gran Vía-Princesa": [(-3.7000, 40.4200), (-3.7100, 40.4230), (-3.7250, 40.4320)],
    "Arturo Soria": [(-3.6700, 40.4400), (-3.6560, 40.4520), (-3.6400, 40.4620)],
    "Av. América": [(-3.6800, 40.4390), (-3.6600, 40.4430)],
    "Raimundo Fdez. Villaverde": [(-3.7100, 40.4470), (-3.6940, 40.4500)],
    "Atocha-Delicias": [(-3.6905, 40.4065), (-3.7000, 40.3990)],
}

# ---- voronoi district areas clipped to frame --------------------------------
far = np.array([[-1e3, -1e3], [1e3, -1e3], [-1e3, 1e3], [1e3, 1e3]])
vor = Voronoi(np.vstack([cent, far]))
cells = []
for i in range(len(cent)):
    reg = vor.regions[vor.point_region[i]]
    cells.append(Polygon(vor.vertices[reg]).intersection(FRAME))

# ---- embassies --------------------------------------------------------------
rows = list(csv.DictReader(open(HERE / "embassies.csv", encoding="utf-8")))
ex, ey = proj([float(r["lon"]) for r in rows], [float(r["lat"]) for r in rows])
true_xy = np.c_[ex, ey]
dist_of = [names[int(np.argmin(((cent - p) ** 2).sum(1)))] for p in true_xy]
counts = Counter(dist_of)

# ---- flag layout: repulsion with weak spring to the true point --------------
FW, FH = 0.36, 0.27  # km
pos = true_xy.copy()
rng = np.random.default_rng(7)
pos += rng.normal(0, 0.02, pos.shape)
for _ in range(4000):
    d = pos[:, None, :] - pos[None, :, :]
    dx, dy = np.abs(d[..., 0]), np.abs(d[..., 1])
    ox, oy = FW * 1.12 - dx, FH * 1.2 - dy
    hit = (ox > 0) & (oy > 0) & ~np.eye(len(pos), dtype=bool)
    force = np.zeros_like(pos)
    for i, j in zip(*np.where(hit)):
        if ox[i, j] < oy[i, j]:
            force[i, 0] += np.sign(d[i, j, 0] or rng.normal()) * ox[i, j] * 0.25
        else:
            force[i, 1] += np.sign(d[i, j, 1] or rng.normal()) * oy[i, j] * 0.25
    force += (true_xy - pos) * 0.004
    pos += force
    if not hit.any():
        break


def flag_img(iso):
    png = cairosvg.svg2png(url=str(HERE / "flags" / f"{iso}.svg"), output_width=96)
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGBA"))


# ---- draw -------------------------------------------------------------------
FIG_W, FIG_H = 16, 13.4
fig = plt.figure(figsize=(FIG_W, FIG_H), dpi=140, facecolor=BG)
ax_w = 0.95
ax_h = ax_w * FIG_W / FIG_H * H / W
ax = fig.add_axes([0.025, 0.075, ax_w, ax_h])
ax.set_xlim(0, W), ax.set_ylim(0, H), ax.set_aspect("equal"), ax.axis("off")
ax.add_patch(MplPolygon(FRAME.exterior.coords, fc=LAND, ec="none", zorder=0))

for c in cells:  # district borders
    xs, ys = c.exterior.xy
    ax.plot(xs, ys, color=BORDER, lw=0.8, alpha=0.7, zorder=1)
for name, pts in PARKS.items():
    ax.add_patch(MplPolygon(P(pts), fc=PARK, ec="none", alpha=0.9, zorder=2))
for pts in AVENUES.values():
    ax.plot(*P(pts).T, color=ROAD, lw=2.2, solid_capstyle="round", zorder=3)
rv = LineString(P(RIVER))
ax.add_patch(MplPolygon(np.array(rv.buffer(0.09, cap_style=2).exterior.coords), fc=WATER, ec="none", zorder=4))
ax.plot(*P(RIVER).T, color=WATER, lw=6, solid_capstyle="round", zorder=4)

for n, (cx, cy) in zip(names, cent):  # district labels
    if 0.4 < cx < W - 0.4 and 0.4 < cy < H - 0.4:
        ax.text(cx, cy, n.replace("\n", "\n"), ha="center", va="center", fontsize=9.5,
                color="#55574f", alpha=0.85, zorder=5)

for p, q in zip(true_xy, pos):  # leader lines + true location dots
    if np.hypot(*(p - q)) > 0.12:
        ax.plot([p[0], q[0]], [p[1], q[1]], color="#222", lw=0.6, ls=(0, (1, 1.5)), zorder=6)
    ax.plot(*p, marker="o", ms=1.8, color="#222", zorder=6)
for r, q in zip(rows, pos):
    px_w = FW * ax_w * FIG_W * fig.dpi / W  # flag width in output pixels
    im = OffsetImage(flag_img(r["iso"]), zoom=px_w / 96 * 72 / fig.dpi)
    ab = AnnotationBbox(im, q, frameon=True, pad=0.0, zorder=7,
                        bboxprops=dict(ec="#333", lw=0.4, fc="none"))
    ax.add_artist(ab)

sx = 2.0  # scale bar
ax.plot([0.9, 0.9 + sx], [0.7, 0.7], color="#222", lw=1.5, zorder=8)
ax.text(0.9, 0.85, "2 km", fontsize=9, color="#222", zorder=8)
ax.add_patch(MplPolygon(FRAME.exterior.coords, fc="none", ec=BORDER, lw=1, zorder=9))

# ---- title, subtitle, bar chart, credits ------------------------------------
fig.text(0.026, 0.925, "EMBASSIES OF MADRID", fontsize=34, fontweight="bold", color=INK, va="center")
fig.text(0.026, 0.874, f"Approximate locations of {len(rows)} embassies in Madrid (schematic map).",
         fontsize=12.5, color=SUB, va="center")

top = [(n, c) for n, c in counts.most_common()]
shown = [n for n, _ in top[:9]]
shown = sorted(shown, key=lambda n: -counts[n])
bx0, bw = 0.60, 0.37
fig.text(bx0, 0.935, "Embassies by Madrid district (approximate)", fontsize=9.5, color=INK)
bax = fig.add_axes([bx0, 0.855, bw, 0.07])
bax.axis("off")
mx = max(counts.values())
for i, n in enumerate(shown):
    bax.bar(i, counts[n], width=0.62, color=BAR)
    bax.text(i, counts[n] + mx * 0.04, str(counts[n]), ha="center", fontsize=7.5, color=INK)
    bax.text(i, -mx * 0.08, n.replace("\n", " "), ha="center", va="top", fontsize=6.5, color=SUB, wrap=True)
bax.set_xlim(-0.6, len(shown) - 0.4), bax.set_ylim(-mx * 0.45, mx * 1.2)

fig.text(0.975, 0.045,
         "Sources: embassy positions approximate (street/area level, compiled by hand; see embassies.csv) • "
         "Flags: flag-icons (MIT) •\nBasemap schematic: river, parks, avenues and district areas are "
         "hand-drawn approximations, not survey data.",
         fontsize=7.5, color=SUB, ha="right", va="center", linespacing=1.6)
fig.text(0.026, 0.028, 'Style after "Embassies of London".', fontsize=7, color=SUB)

fig.savefig(OUT, facecolor=BG)
print("wrote", OUT, "| embassies:", len(rows))
print(dict(counts.most_common()))
