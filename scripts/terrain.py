"""
Peint le terrain de l'île au format du moteur, à partir de blender/layout.json.

    python3 scripts/terrain.py

Écrit :
- static/terrain/terrain.png : 512×512, R = dalles, G = herbe, B = profondeur d'eau
  (le sol descend à −1.5·B ; l'eau apparaît dès que B dépasse ~0.2) ;
- static/terrain/terrain.glb : grille 129×129 aux mêmes hauteurs, pour la physique ;
- concepts/terrain-apercu.png : un aperçu en couleurs pour vérifier d'un coup d'œil.
"""
import json
import math
import os
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import ile
import reseau

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
SIZE = L["worldSize"]
PX = 512
HALF = SIZE / 2

# coordonnées monde de chaque pixel (ligne 0 = z = −96, comme le lit le moteur)
cs = (np.arange(PX) + 0.5) / PX * SIZE - HALF
X, Z = np.meshgrid(cs, cs)  # X[row, col] = x, Z[row, col] = z


def smooth(a, e0, e1):
    t = np.clip((a - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def noise(x, z, s=1.0):
    return (
        np.sin(x * 0.11 * s + np.sin(z * 0.07 * s) * 2.1)
        + np.sin(z * 0.09 * s - x * 0.05 * s)
        + 0.5 * np.sin((x + z) * 0.19 * s)
    ) / 2.5


def rect_mask(cx, cz, w, d, angle_deg, pad=0.0):
    """rectangle tourné (porte vers le centre : la face avant regarde l'origine)"""
    a = math.radians(angle_deg)
    # repère local : u le long de la façade, v vers l'extérieur
    ux, uz = math.cos(a), math.sin(a)
    vx, vz = math.sin(a), -math.cos(a)
    lu = (X - cx) * ux + (Z - cz) * uz
    lv = (X - cx) * vx + (Z - cz) * vz
    return (np.abs(lu) <= w / 2 + pad) & (np.abs(lv) <= d / 2 + pad), lu, lv


C = ile.calculer(PX)
B = C["B"].copy()
terre = C["terre"]
ROUTES = C["routes"]
CIRCUIT = reseau.circuit()

# ---------- routes ----------
# goudron (routes et circuit) : des maillages posés par blender/decor.py ; ici on enlève juste l'herbe dessous
goudron = ile.masque_routes(PX, [r for r in ROUTES if r["type"] == "route"], CIRCUIT, marge=1.0)
# chemins de terre battue
chemins = ile.dessiner_traits(PX, [(r["pts"], r["w"]) for r in ROUTES if r["type"] == "chemin"])
# allées pavées de chaque porte à la route
allees = ile.dessiner_traits(PX, [(r["pts"], r["w"]) for r in ROUTES if r["type"] == "allee"])
doors = [(b, b["cx"], b["cz"]) for b in reseau.batiments()]
t = L["track"]

# ---------- dalles ----------
slabs = allees.copy()
for b, cx, cz in doors:
    m, lu, lv = rect_mask(cx, cz, b["w"], b["d"], b["angle"], pad=1.2)
    slabs = np.maximum(slabs, m.astype(float))
    # parvis devant la porte (lv négatif : côté porte)
    fore = (np.abs(lu) < min(b["w"] / 2, 5)) & (lv < -b["d"] / 2) & (lv > -b["d"] / 2 - 4)
    slabs = np.maximum(slabs, fore.astype(float))
P_ = L["place"]
slabs = np.maximum(slabs, (np.hypot(X - P_["x"], Z - P_["z"]) < P_["r"]).astype(float))
po = L["portal"]
slabs = np.maximum(slabs, (np.hypot(X - po["x"], Z - po["z"]) < 4).astype(float))
bo = L["bowling"]
piste_bowling = (np.abs(X - bo["x"]) < bo["w"] / 2 + 2.6) & (Z > bo["z0"] - 3) & (Z < bo["z1"] + 1.5)
slabs = np.maximum(slabs, piste_bowling.astype(float))
p = L["pool"]
deck = (np.abs(X - p["x"]) < p["w"] / 2 + 2) & (np.abs(Z - p["z"]) < p["d"] / 2 + 2)
slabs = np.maximum(slabs, deck.astype(float))
# la piscine elle-même : un creux rempli par l'eau du moteur
pool = (np.abs(X - p["x"]) < p["w"] / 2) & (np.abs(Z - p["z"]) < p["d"] / 2)

# piste ovale : pas d'herbe dessous (le revêtement est un modèle posé dessus)
cx0 = np.clip(X - t["x"], -t["straight"] / 2, t["straight"] / 2)
track_d = np.hypot(X - t["x"] - cx0, Z - t["z"])
track = np.abs(track_d - t["r"]) < t["w"] / 2 + 0.6
inside_track = track_d < t["r"] - t["w"] / 2


def blur(a, r):
    img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.GaussianBlur(r))).astype(float) / 255


slabs = blur(slabs, 0.7)

# ---------- herbe ----------
G = C["herbe"] * (0.8 + 0.2 * noise(X, Z, 1.7))
G = G * (1 - ile.smooth(goudron, 0.2, 0.6))
G = G * (1 - ile.smooth(chemins, 0.25, 0.6))
G = G * (1 - ile.smooth(slabs, 0.2, 0.5))
G = G * (1 - track.astype(float))
G = G * (1 - piste_bowling.astype(float))
G = np.where(inside_track & ~deck, np.maximum(G, 0.85 * terre), G)
G = blur(G, 0.8)

Rch = slabs * terre * (1 - pool)
G = G * (1 - pool)
B = np.where(pool, 1.0, B)
B = blur(B, 0.6)
B = np.where(pool, np.maximum(B, 0.85), B)
R = np.hypot(X, Z)

img = np.zeros((PX, PX, 4), np.uint8)
img[..., 0] = np.clip(Rch * 255, 0, 255)
img[..., 1] = np.clip(G * 255, 0, 255)
img[..., 2] = np.clip(B * 255, 0, 255)
img[..., 3] = 255
os.makedirs(os.path.join(ROOT, "static", "terrain"), exist_ok=True)
Image.fromarray(img, "RGBA").save(os.path.join(ROOT, "static", "terrain", "terrain.png"))

# ---------- aperçu ----------
dirt = np.array([217, 178, 124])
grass = np.array([110, 165, 70])
stone = np.array([226, 220, 206])
shallow = np.array([95, 208, 196])
deep = np.array([22, 63, 120])
col = dirt[None, None, :] * np.ones((PX, PX, 1))
w = smooth(B, 0.18, 0.3)[..., None]
col = col * (1 - w) + (shallow * (1 - B[..., None]) + deep * B[..., None]) * w
col = col * (1 - Rch[..., None]) + stone * Rch[..., None]
col = col * (1 - G[..., None]) + grass * G[..., None]
Image.fromarray(col.astype(np.uint8)).save(os.path.join(ROOT, "concepts", "terrain-apercu.png"))

# ---------- grille physique 129×129 ----------
N = 129
gx = np.linspace(-HALF, HALF, N)
heights = np.zeros((N, N), np.float32)
Bimg = img[..., 2].astype(float) / 255
for j, z in enumerate(gx):
    for i, x in enumerate(gx):
        u = (x / SIZE + 0.5) * PX - 0.5
        v = (z / SIZE + 0.5) * PX - 0.5
        u0, v0 = int(np.clip(math.floor(u), 0, PX - 2)), int(np.clip(math.floor(v), 0, PX - 2))
        fu, fv = np.clip(u - u0, 0, 1), np.clip(v - v0, 0, 1)
        b = (
            Bimg[v0, u0] * (1 - fu) * (1 - fv)
            + Bimg[v0, u0 + 1] * fu * (1 - fv)
            + Bimg[v0 + 1, u0] * (1 - fu) * fv
            + Bimg[v0 + 1, u0 + 1] * fu * fv
        )
        heights[j, i] = -1.5 * b
pos = []
for j, z in enumerate(gx):
    for i, x in enumerate(gx):
        pos += [x, float(heights[j, i]), z]
idx = []
for j in range(N - 1):
    for i in range(N - 1):
        a, b_, c, d = j * N + i, j * N + i + 1, (j + 1) * N + i, (j + 1) * N + i + 1
        idx += [a, c, b_, b_, c, d]
pos_b = struct.pack(f"<{len(pos)}f", *pos)
idx_b = struct.pack(f"<{len(idx)}I", *idx)
p_arr = np.array(pos, np.float32).reshape(-1, 3)
gltf = {
    "asset": {"version": "2.0", "generator": "monde-yani terrain.py"},
    "scene": 0,
    "scenes": [{"nodes": [0]}],
    "nodes": [{"name": "terrain", "mesh": 0}],
    "meshes": [{"name": "terrain", "primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
    "accessors": [
        {"bufferView": 0, "componentType": 5126, "count": len(pos) // 3, "type": "VEC3",
         "min": p_arr.min(0).tolist(), "max": p_arr.max(0).tolist()},
        {"bufferView": 1, "componentType": 5125, "count": len(idx), "type": "SCALAR"},
    ],
    "bufferViews": [
        {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_b), "target": 34962},
        {"buffer": 0, "byteOffset": len(pos_b), "byteLength": len(idx_b), "target": 34963},
    ],
    "buffers": [{"byteLength": len(pos_b) + len(idx_b)}],
}
js = json.dumps(gltf).encode()
js += b" " * (-len(js) % 4)
binb = pos_b + idx_b
binb += b"\0" * (-len(binb) % 4)
out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binb))
out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binb), 0x004E4942) + binb
open(os.path.join(ROOT, "static", "terrain", "terrain.glb"), "wb").write(out)
print("terrain ok", PX, "px,", N, "x", N, "grille")


# ---------- données pour Blender : routes goudronnées hors ponts, circuit, ponts, rochers ----------
def sur_pont(x, z, marge=0.0):
    for pt in C["ponts"]:
        (ax, az), (bx, bz) = pt["a"], pt["b"]
        l = math.hypot(bx - ax, bz - az)
        ux, uz = (bx - ax) / l, (bz - az) / l
        t_ = (x - ax) * ux + (z - az) * uz
        n_ = abs(-(x - ax) * uz + (z - az) * ux)
        if -marge < t_ < l + marge and n_ < pt["w"]:
            return True
    return False


troncons = []
for r in ROUTES:
    if r["type"] != "route":
        continue
    courant = []
    for x, z in r["pts"]:
        if sur_pont(x, z, 0.3):
            if len(courant) > 1:
                troncons.append({"route": r["id"], "w": r["w"], "pts": courant})
            courant = []
        else:
            courant.append((round(x, 3), round(z, 3)))
    if len(courant) > 1:
        troncons.append({"route": r["id"], "w": r["w"], "pts": courant, "ferme": r["ferme"] and len(troncons) == 0})

# rochers : au bord de l'eau (mer et lagunes), loin des routes, des ponts et des bâtiments
rnd = np.random.default_rng(31)
dd = C["d"]
pres_eau = (dd > -1.6) & (dd < 1.2) & (np.abs(X) < HALF - 8) & (np.abs(Z) < HALF - 8)
libre = ile.masque_routes(PX, ROUTES, CIRCUIT, marge=6.0) < 0.05
cand = np.argwhere(pres_eau & libre)
rnd.shuffle(cand)
rochers = []
for rr, cc in cand:
    x, z = float(X[rr, cc]), float(Z[rr, cc])
    if any((x - b["cx"]) ** 2 + (z - b["cz"]) ** 2 < (max(b["w"], b["d"]) / 2 + 5) ** 2 for b in reseau.batiments()):
        continue
    if any((x - a) ** 2 + (z - b_) ** 2 < 9 ** 2 for a, b_, *_ in rochers):
        continue
    mer_ = C["mer"][rr, cc] or ile.echantillon(C["mer"], x + 3, z) or ile.echantillon(C["mer"], x, z + 3)
    taille = float(rnd.uniform(0.9, 1.8) if mer_ else rnd.uniform(0.6, 1.2))
    y = -1.5 * float(B[rr, cc])
    rochers.append((round(x, 2), round(z, 2), round(taille, 2), round(y, 3)))
    if len(rochers) >= 34:
        break

# pour chaque point du circuit : le bord gauche (-norm) et le bord droit (+norm), à 3 m de la piste,
# sont-ils sur la terre ferme ? decor.py ne pose pas de piles de pneus dans l'eau.
cote_sec = []
for (x, z), (nx, nz) in zip(CIRCUIT["pts"], CIRCUIT["norm"]):
    off = CIRCUIT["w"] / 2 + 3.2
    cote_sec.append([bool(ile.echantillon(C["d"], x + s_ * nx * off, z + s_ * nz * off) < -1.0) for s_ in (-1, 1)])
circuit_genere = {k: CIRCUIT[k] for k in ("pts", "norm", "tang", "courb", "s", "w", "longueur", "depart")}
circuit_genere["sec"] = cote_sec
genere = {
    "_doc": "Écrit par scripts/terrain.py à partir de layout.json : ne pas modifier à la main.",
    "routes": troncons,
    "circuit": circuit_genere,
    "ponts": C["ponts"],
    "rochers": rochers,
}
json.dump(genere, open(os.path.join(ROOT, "blender", "genere.json"), "w"), separators=(",", ":"))
print("genere.json :", len(troncons), "tronçons,", len(C["ponts"]), "ponts,", len(rochers), "rochers")
