"""
Objets dégommables des terrains (circuit v2 et Car-Foot) pour sources/yani/Degommables.js :
écrit sources/yani/degommables/terrains.json, une liste de { type, x, z, rot, pile } en coordonnées du jeu
(nord = −z ; rot en degrés dans le sens horaire, 0 = nord ; pile = nombre d'objets empilés).

  python3 scripts/degommables_terrains.py     (après terrain.py et placements.py)

- pneus : une rangée de piles de trois pneus libres devant chaque mur de pneus fixe (blender/terrains.py), du
  côté de la piste : c'est ce qu'on envoie valser quand on élargit trop, le mur fixe derrière arrête la voiture ;
- cônes : trois à la corde de chaque virage, deux à chaque bout du muret des stands, deux de chaque côté des
  entrées du Car-Foot.
Rien à moins de 1,4 m d'un lampadaire ni dans l'eau.
"""
import json
import math
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
GEN = json.load(open(os.path.join(ROOT, "blender", "genere.json")))
P = json.load(open(os.path.join(ROOT, "sources", "yani", "placements.json")))
C = GEN["circuit"]
pts, norms, tang, n, w = C["pts"], C["norm"], C["tang"], len(C["pts"]), C["w"]
FIXES = [(o[0], o[2]) for k in ("poleLights", "lanterns", "benches", "bricks", "crates") for o in P.get(k, [])]

out = []


def poser(type_, x, z, rot=0.0, pile=1):
    if any(math.hypot(x - fx, z - fz) < 1.4 for fx, fz in FIXES):
        return
    if any(math.hypot(x - o["x"], z - o["z"]) < 0.9 for o in out):
        return
    o = {"type": type_, "x": round(x, 2), "z": round(z, 2), "rot": round(rot % 360, 1)}
    if pile > 1:
        o["pile"] = pile
    out.append(o)


# ---------- virages du circuit (même découpage que blender/terrains.py : murs_de_pneus)
virage = [abs(k) > 1 / 36 for k in C["courb"]]
zone = [any(virage[(i + d) % n] for d in range(-5, 6)) for i in range(n)]
i = 0
while i < n:
    if not zone[i]:
        i += 1
        continue
    j = i
    while j < n and zone[j]:
        j += 1
    if j - i < 12:
        i = j
        continue
    k = max(range(i, j), key=lambda q: abs(C["courb"][q]))
    dehors = -1 if C["courb"][k] > 0 else 1
    cote = 0 if dehors < 0 else 1
    for q_ in range(max(i, k - 9), min(j, k + 10), 2):
        q = q_ % n
        if not C["sec"][q][cote]:
            continue
        rot = math.degrees(math.atan2(tang[q][0], -tang[q][1]))
        poser("pneu", pts[q][0] + norms[q][0] * dehors * (w / 2 + 2.25), pts[q][1] + norms[q][1] * dehors * (w / 2 + 2.25), rot, pile=3)
    for d in (-3, 0, 3):
        q = (k + d) % n
        if C["sec"][q][1 - cote]:
            poser("cone", pts[q][0] - norms[q][0] * dehors * (w / 2 + 1.6), pts[q][1] - norms[q][1] * dehors * (w / 2 + 1.6))
    i = j

# ---------- les deux bouts du muret des stands
S = C.get("stands")
if S:
    i0 = C["depart"]
    (x0, z0), (tx, tz) = pts[i0], tang[i0]
    nx, nz = -tz, tx
    e0, e1 = S["droite"]
    for s_, lat in ((e0 + 1.2, 5.2), (e0 - 0.3, 5.05), (e1 + 0.9, 5.2), (e1 + 2.4, 5.05)):
        poser("cone", x0 + tx * s_ + nx * lat, z0 + tz * s_ + nz * lat)

# ---------- Car-Foot : deux cônes de chaque côté des entrées, sur le chemin
CF = L.get("carfoot")
if CF:
    x = CF["x"] + CF["demiX"] + 1.1
    for e in CF["entrees"]:
        for s_ in (-1, 1):
            poser("cone", x, e["z"] + s_ * (e["largeur"] / 2 + 0.4))
            poser("cone", x + 1.3, e["z"] + s_ * (e["largeur"] / 2 + 1.1))

chemin = os.path.join(ROOT, "sources", "yani", "degommables", "terrains.json")
os.makedirs(os.path.dirname(chemin), exist_ok=True)
json.dump(out, open(chemin, "w"), indent=1)
print(f"{chemin} : " + ", ".join(f"{sum(1 for o in out if o['type'] == t)} {t}" for t in sorted({o['type'] for o in out})))
