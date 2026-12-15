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
from PIL import Image, ImageFilter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
SIZE = L["worldSize"]
PX = 512
HALF = SIZE / 2

# coordonnées monde de chaque pixel (ligne 0 = z = −96, comme le lit le moteur)
cs = (np.arange(PX) + 0.5) / PX * SIZE - HALF
X, Z = np.meshgrid(cs, cs)  # X[row, col] = x, Z[row, col] = z
R = np.hypot(X, Z)
A = np.arctan2(X, -Z)  # 0 = nord, sens horaire


def coast(a):
    r = L["coast"]["r"]
    for amp, freq, ph in L["coast"]["waves"]:
        r = r + amp * np.sin(a * freq + ph)
    return r


def smooth(a, e0, e1):
    t = np.clip((a - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def noise(x, z, s=1.0):
    return (
        np.sin(x * 0.11 * s + np.sin(z * 0.07 * s) * 2.1)
        + np.sin(z * 0.09 * s - x * 0.05 * s)
        + 0.5 * np.sin((x + z) * 0.19 * s)
    ) / 2.5


def seg_dist(ax, az, bx, bz):
    dx, dz = bx - ax, bz - az
    t = np.clip(((X - ax) * dx + (Z - az) * dz) / (dx * dx + dz * dz), 0, 1)
    return np.hypot(X - (ax + dx * t), Z - (az + dz * t))


def polar(angle_deg, r):
    a = math.radians(angle_deg)
    return r * math.sin(a), -r * math.cos(a)


def rect_mask(cx, cz, w, d, angle_deg, pad=0.0):
    """rectangle tourné (porte vers le centre : la face avant regarde l'origine)"""
    a = math.radians(angle_deg)
    # repère local : u le long de la façade, v vers l'extérieur
    ux, uz = math.cos(a), math.sin(a)
    vx, vz = math.sin(a), -math.cos(a)
    lu = (X - cx) * ux + (Z - cz) * uz
    lv = (X - cx) * vx + (Z - cz) * vz
    return (np.abs(lu) <= w / 2 + pad) & (np.abs(lv) <= d / 2 + pad), lu, lv


d_coast = R - coast(A)
land = d_coast < 0

# ---------- eau ----------
beach = L["coast"]["beach"]
B = np.where(d_coast < -beach, 0.0, 0.0)
B = np.where((d_coast >= -beach) & (d_coast < 0), smooth(d_coast, -beach, 0) * 0.2, B)
B = np.where(d_coast >= 0, 0.2 + 0.8 * smooth(d_coast, 0, 22), B)
# bord du monde : toujours la mer profonde
edge = np.maximum(np.abs(X), np.abs(Z))
B = np.maximum(B, smooth(edge, HALF - 6, HALF - 1))

# ---------- chemins (terre) ----------
paths = np.zeros_like(R)
ring = L["ring"]
paths = np.maximum(paths, (np.abs(R - ring["r"]) < ring["w"] / 2).astype(float))
bike = L["bikePath"]
paths = np.maximum(paths, (np.abs(R - bike["r"]) < bike["w"] / 2).astype(float))
plaza_r = L["plaza"]["r"]
for ang in (0, 90, 180, 270):
    ax, az = polar(ang, plaza_r - 1)
    bx, bz = polar(ang, ring["r"])
    paths = np.maximum(paths, (seg_dist(ax, az, bx, bz) < 2.4).astype(float))
doors = []
for b in L["buildings"]:
    cx, cz = polar(b["angle"], b["r"])
    door_r = b["r"] - b["d"] / 2 - 2.5
    dx, dz = polar(b["angle"], door_r)
    sx, sz = polar(b["angle"], ring["r"] + ring["w"] / 2 - 0.5)
    paths = np.maximum(paths, (seg_dist(sx, sz, dx, dz) < 1.9).astype(float))
    doors.append((b, cx, cz))
# chemin vers le sport et vers la piste cyclable au sud
t = L["track"]
ax, az = polar(180, ring["r"])
paths = np.maximum(paths, (seg_dist(ax, az, t["x"], t["z"] - t["r"] - t["w"]) < 2.2).astype(float))
# petits sentiers qui serpentent entre l'anneau et la côte
for i in range(6):
    a0 = math.radians(i * 60 + 17)
    pts = []
    for k in range(25):
        f = k / 24
        r = ring["r"] + ring["w"] / 2 + f * (bike["r"] - ring["r"] - ring["w"] / 2)
        a = a0 + math.sin(f * 5 + i) * 0.07
        pts.append((r * math.sin(a), -r * math.cos(a)))
    for (px, pz), (qx, qz) in zip(pts, pts[1:]):
        paths = np.maximum(paths, (seg_dist(px, pz, qx, qz) < 0.9).astype(float))

# ---------- dalles ----------
slabs = np.zeros_like(R)
lawns = (R > 4.6) & (R < 8.6) & (np.abs(((np.degrees(A) % 90) - 45)) < 31)
slabs = np.maximum(slabs, ((R < plaza_r) & ~lawns).astype(float))
for b, cx, cz in doors:
    m, lu, lv = rect_mask(cx, cz, b["w"], b["d"], b["angle"], pad=1.2)
    slabs = np.maximum(slabs, m.astype(float))
    # parvis devant la porte (côté centre : lv négatif)
    fore = (np.abs(lu) < min(b["w"] / 2, 5)) & (lv < -b["d"] / 2) & (lv > -b["d"] / 2 - 4)
    slabs = np.maximum(slabs, fore.astype(float))
px_, pz_ = polar(L["portal"]["angle"], L["portal"]["r"])
slabs = np.maximum(slabs, (np.hypot(X - px_, Z - pz_) < 4).astype(float))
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


paths = blur(paths, 1.0)
slabs = blur(slabs, 0.7)

# ---------- herbe ----------
G = land.astype(float) * (1 - smooth(d_coast, -beach - 2, -beach + 0.5))
G = G * (0.78 + 0.22 * noise(X, Z, 1.7))
G = G * (1 - smooth(paths, 0.25, 0.6))
G = G * (1 - smooth(slabs, 0.2, 0.5))
G = G * (1 - track.astype(float))
G = np.where(inside_track & ~deck, G * 0.9, G)
G = blur(G, 0.8)

Rch = slabs * land * (1 - pool)
G = G * (1 - pool)
B = np.where(pool, 1.0, B)
B = blur(B, 0.6)
B = np.where(pool, np.maximum(B, 0.85), B)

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
