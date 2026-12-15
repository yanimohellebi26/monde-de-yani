"""
Place les objets du décor sur l'île (arbres, buissons, fleurs, lampadaires, bancs...).

    python3 scripts/placements.py

Lit blender/layout.json et static/terrain/terrain.png (pour savoir où pousse l'herbe) et
écrit sources/yani/placements.json : pour chaque type, une liste [x, y, z, rotationY, échelle].
Les modèles viennent des fichiers de Bruno Simon (MIT) ; seules les positions sont à nous.
"""
import json
import math
import os
import random

import numpy as np
from PIL import Image

import reseau

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
SIZE = L["worldSize"]
HALF = SIZE / 2
T = np.asarray(Image.open(os.path.join(ROOT, "static", "terrain", "terrain.png"))).astype(float) / 255
PX = T.shape[0]
rnd = random.Random(2026)


def sample(x, z, ch):
    c = int(np.clip((x / SIZE + 0.5) * PX, 0, PX - 1))
    r = int(np.clip((z / SIZE + 0.5) * PX, 0, PX - 1))
    return T[r, c, ch]


def polar(angle_deg, r):
    a = math.radians(angle_deg)
    return r * math.sin(a), -r * math.cos(a)


def face(x, z, tx, tz):
    """rotation Y pour que l'avant local (+z) regarde la cible"""
    return math.atan2(tx - x, tz - z)


BATIMENTS = reseau.batiments()
BUILDINGS = [(b, b["cx"], b["cz"]) for b in BATIMENTS]
ROUTES = reseau.routes()


def near_building(x, z, margin):
    for b, cx, cz in BUILDINGS:
        a = math.radians(b["angle"])
        ux, uz = math.cos(a), math.sin(a)
        vx, vz = math.sin(a), -math.cos(a)
        lu = (x - cx) * ux + (z - cz) * uz
        lv = (x - cx) * vx + (z - cz) * vz
        if abs(lu) < b["w"] / 2 + margin and lv < b["d"] / 2 + margin and lv > -b["d"] / 2 - margin - 5:
            return True
    return False


def coast_r(x, z):
    a = math.atan2(x, -z)
    r = L["coast"]["r"]
    for amp, freq, ph in L["coast"]["waves"]:
        r += amp * math.sin(a * freq + ph)
    return r


taken = []  # (x, z, rayon) déjà occupés


def free(x, z, rad):
    return all((x - px) ** 2 + (z - pz) ** 2 > (rad + pr) ** 2 for px, pz, pr in taken)


def grassy(x, z, need=0.75):
    return sample(x, z, 1) > need and sample(x, z, 0) < 0.1 and sample(x, z, 2) < 0.05


sp = L["spawn"]
taken.append((sp["x"], sp["z"], 5))
px_, pz_ = polar(L["portal"]["angle"], L["portal"]["r"])
taken.append((px_, pz_, 5))
# fontaine de la place
taken.append((0, 0, L["plaza"]["fountainR"] + 1.5))
# zone sportive (blender/decor.py) : piste, piscine, tribunes, tableau, range-vélos
_t = L["track"]
for _dx in (-10, -5, 0, 5, 10):
    taken.append((_t["x"] + _dx, _t["z"], 12.5))
for _dx in (-7, 7):
    taken.append((_t["x"] + _dx, _t["z"] - _t["r"] - _t["w"] / 2 - 2.6, 4.5))
taken.append((_t["x"] - 3.8, _t["z"] - _t["r"] - _t["w"] / 2 - 5.6, 2.8))

out = {k: [] for k in ["oak", "birch", "cherry", "bushes", "flowers", "poleLights", "lanterns", "benches",
                       "fences", "bricks", "crates", "respawns", "tornado"]}


def scatter(kind, count, rad, rmin, rmax, need=0.8, margin=4, y=0.0, scale=(0.85, 1.15), tries=6000, where=None):
    n = 0
    for _ in range(tries):
        if n >= count:
            break
        a = rnd.uniform(0, 360)
        r = math.sqrt(rnd.uniform(rmin ** 2, rmax ** 2))
        x, z = polar(a, r)
        if where and not where(x, z):
            continue
        if r > coast_r(x, z) - L["coast"]["beach"] - 3:
            continue
        if not grassy(x, z, need) or near_building(x, z, margin) or not free(x, z, rad):
            continue
        s = rnd.uniform(*scale)
        taken.append((x, z, rad))
        out[kind].append([round(x, 2), y, round(z, 2), round(rnd.uniform(0, math.tau), 3), round(s, 3)])
        n += 1


# ---------- éclairage d'abord (il doit suivre les routes) ----------
def poser_lampadaire(x, z):
    if near_building(x, z, 1.5) or not free(x, z, 3.5) or not grassy(x, z, 0.35):
        return False
    out["poleLights"].append([round(x, 2), 1.75, round(z, 2), 0, 1])
    taken.append((x, z, 1.2))
    return True


for route in ROUTES:
    if route["type"] != "route":
        continue
    ecart = 26 if route["id"] == "littoral" else 15
    for i, (x, z, dx, dz) in enumerate(reseau.le_long(route["pts"], ecart, ecart / 2)):
        cote = 1 if i % 2 else -1
        off = route["w"] / 2 + 1.3
        poser_lampadaire(x - dz * off * cote, z + dx * off * cote)
for i in range(6):
    a = i * 60 + 30
    x, z = polar(a, L["plaza"]["r"] - 0.8)
    out["poleLights"].append([round(x, 2), 1.75, round(z, 2), 0, 1])
    taken.append((x, z, 1.2))
# lanternes aux coins du parvis de chaque bâtiment
for b in BATIMENTS:
    (px, pz), (ux, uz), (vx, vz) = b["porte"], b["u"], b["v"]
    for side in (-1, 1):
        x = px - vx * 3.2 + ux * side * (min(b["w"] / 2, 5) + 0.7)
        z = pz - vz * 3.2 + uz * side * (min(b["w"] / 2, 5) + 0.7)
        out["lanterns"].append([round(x, 2), 0.48, round(z, 2), round(rnd.uniform(0, 6.28), 2), 1])
        taken.append((x, z, 1))

# ---------- bancs ----------
for a in (45, 135, 225, 315):
    x, z = polar(a, 9.6)
    out["benches"].append([round(x, 2), 0.76, round(z, 2), round(face(x, z, 0, 0), 3), 1.09])
    taken.append((x, z, 1.6))
t = L["track"]
# le long de la route du littoral, tournés vers la mer
littoral = next(r for r in ROUTES if r["id"] == "littoral")
for x, z, dx, dz in reseau.le_long(littoral["pts"], 45, 20):
    for cote in (1, -1):
        bx, bz = x - dz * cote * (littoral["w"] / 2 + 1.6), z + dx * cote * (littoral["w"] / 2 + 1.6)
        if math.hypot(bx, bz) < math.hypot(x, z) and grassy(bx, bz, 0.5) and free(bx, bz, 2) and not near_building(bx, bz, 2):
            out["benches"].append([round(bx, 2), 0.76, round(bz, 2), round(face(bx, bz, bx * 2, bz * 2), 3), 1.09])
            taken.append((bx, bz, 1.6))

# ---------- barrières autour du sport ----------
p = L["pool"]
fx0, fx1 = t["x"] - t["straight"] / 2 - t["r"] - t["w"] - 1, t["x"] + t["straight"] / 2 + t["r"] + t["w"] + 1
x = fx0
while x <= fx1:
    z = t["z"] - t["r"] - t["w"] - 5.8
    if abs(x - t["x"]) > 2.6:  # entrée face au chemin
        out["fences"].append([round(x, 2), 1.04, round(z, 2), 0, 1])
    x += 2.14

# ---------- briques et caisses : de quoi tout faire tomber ----------
def wall(cx, cz, ang, cols, rows):
    ux, uz = math.cos(ang), -math.sin(ang)
    for row in range(rows):
        for c in range(cols - (row % 2)):
            off = (c - (cols - 1) / 2 + (0.5 if row % 2 else 0)) * 1.13
            out["bricks"].append([round(cx + ux * off, 2), round(0.38 + row * 0.76, 2), round(cz + uz * off, 2), round(ang, 3), 1])
    taken.append((cx, cz, cols * 0.7))


def place_libre(x0, z0, rad):
    """la place libre et herbeuse la plus proche d'un point voulu"""
    for k in range(400):
        a, d = k * 2.4, 0.35 * k ** 0.5 * 3
        x, z = x0 + math.cos(a) * d, z0 + math.sin(a) * d
        if grassy(x, z, 0.5) and free(x, z, rad) and not near_building(x, z, rad):
            return x, z
    return x0, z0


gx, gz = place_libre(16, -16, 4.5)
wall(gx, gz, math.radians(-40), 6, 4)
bx, bz = place_libre(-34, 14, 3.5)
wall(bx, bz, math.radians(80), 4, 3)


def pyramid(cx, cz, ang, base):
    ux, uz = math.cos(ang), -math.sin(ang)
    for row in range(base):
        n = base - row
        for c in range(n):
            off = (c - (n - 1) / 2) * 1.08
            out["crates"].append([round(cx + ux * off, 2), round(0.53 + row * 1.07, 2), round(cz + uz * off, 2), 0, 1])
    taken.append((cx, cz, base * 0.7))


ax_, az_ = place_libre(-14, 20, 3.5)
pyramid(ax_, az_, math.radians(20), 4)
cx_, cz_ = place_libre(44, -32, 3)
pyramid(cx_, cz_, math.radians(-50), 3)

# ---------- végétation ----------
# cerisiers : autour de la place et près de la boutique anime
scatter("cherry", 8, 3.2, 14, 22, need=0.7, margin=3)
anime = next(b for b in BATIMENTS if b["id"] == "anime")
ax, az = anime["cx"], anime["cz"]
scatter("cherry", 8, 3.2, 30, 60, margin=3, where=lambda x, z: (x - ax) ** 2 + (z - az) ** 2 < 18 ** 2)
# bouleaux le long de la côte, chênes partout ailleurs
scatter("birch", 24, 3.0, 52, 72, margin=3)
scatter("oak", 30, 3.6, 18, 64, margin=4)
scatter("cherry", 4, 3.2, 30, 60, margin=4)
scatter("bushes", 120, 1.4, 13, 72, need=0.6, margin=2.5, y=0.65, scale=(0.75, 0.95))
scatter("flowers", 110, 0.8, 4, 72, need=0.6, margin=1.5, y=0.38, scale=(3.14, 3.14))

# ---------- points de réapparition (le premier est celui du départ) ----------
# le véhicule avance selon +x : pour regarder vers l'angle a (0 = nord), rotation = pi/2 - a
def heading(a_deg):
    return round(math.pi / 2 - math.radians(a_deg), 3)


out["respawns"].append(["landing", sp["x"], 0.5, sp["z"], heading(sp["angle"])])
# devant chaque bâtiment, sur la route, la voiture tournée vers la porte
for route in ROUTES:
    if route["type"] != "allee":
        continue
    (px, pz), _, (x, z) = route["pts"]
    a = math.degrees(math.atan2(px - x, -(pz - z)))
    out["respawns"].append([route["batiment"], round(x, 2), 0.5, round(z, 2), heading(a)])
out["respawns"].append(["sport", t["x"], 0.5, round(t["z"] - t["r"] - t["w"] - 9, 2), heading(180)])

# ---------- trajet de la tornade ----------
for i in range(16):
    x, z = polar(i * 22.5, 50 + 6 * math.sin(i * 1.3))
    out["tornado"].append([round(x, 2), 3.27, round(z, 2), 0, 1])

os.makedirs(os.path.join(ROOT, "sources", "yani"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "sources", "yani", "placements.json"), "w"), separators=(",", ":"))
print({k: len(v) for k, v in out.items()})
