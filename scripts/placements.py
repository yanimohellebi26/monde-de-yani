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

import ile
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


# relief (scripts/terrain.py) : tout ce qui est posé au sol monte avec lui
REL = L.get("relief")
_rp = os.path.join(ROOT, "static", "terrain", "relief.png")
RELIEF = np.asarray(Image.open(_rp)).astype(float)[..., 0] / 255 * REL["hauteurMax"] if REL and os.path.exists(_rp) else None


def haut(x, z):
    """hauteur du sol au-dessus du niveau des routes"""
    return 0.0 if RELIEF is None else float(ile.echantillon(RELIEF, x, z))


def a_plat(x, z, rad):
    return max(haut(x + dx * rad, z + dz * rad) for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))) < 0.04


def face(x, z, tx, tz):
    """rotation Y pour que l'avant local (+z) regarde la cible"""
    return math.atan2(tx - x, tz - z)


C = ile.calculer(PX)
BIOMES = (C.get("biomes") or {}).get("poids", {})


def biome(nom, seuil=0.5):
    """filtre : le point est-il dans ce biome ?"""
    champ = BIOMES.get(nom)
    return (lambda x, z: False) if champ is None else (lambda x, z: ile.echantillon(champ, x, z) > seuil)


BATIMENTS = reseau.batiments()
BUILDINGS = [(b, b["cx"], b["cz"]) for b in BATIMENTS]
ROUTES = C["routes"]
CIRCUIT = reseau.circuit()
GEN = json.load(open(os.path.join(ROOT, "blender", "genere.json")))
# routes, circuit et leurs abords : rien n'y pousse
ROUTES_LARGES = ile.masque_routes(PX, ROUTES, CIRCUIT, marge=3.0)
ROUTES_SERREES = ile.masque_routes(PX, ROUTES, CIRCUIT, marge=0.6)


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


taken = []  # (x, z, rayon) déjà occupés


def free(x, z, rad, spots=True):
    if spots and dans_spot(x, z, min(rad, 2.0)):
        return False
    return all((x - px) ** 2 + (z - pz) ** 2 > (rad + pr) ** 2 for px, pz, pr in taken)


def grassy(x, z, need=0.75):
    return sample(x, z, 1) > need and sample(x, z, 0) < 0.1 and sample(x, z, 2) < 0.05


def hors_route(x, z, large=True):
    return ile.echantillon(ROUTES_LARGES if large else ROUTES_SERREES, x, z) < 0.05


def loin_eau(x, z, m):
    return ile.echantillon(C["d"], x, z) < -m


sp = L["spawn"]
taken.append((sp["x"], sp["z"], 5))
po = L["portal"]
taken.append((po["x"], po["z"], 5))
# la place centrale (blender/place.py) : rien n'y pousse, ni dessus ni au ras de ses bords
P_ = L["place"]
_px = int(P_["demiX"] // 3) + 1
_pz = int(P_["demiZ"] // 3) + 1
for _i in range(-_px, _px + 1):
    for _j in range(-_pz, _pz + 1):
        taken.append((P_["x"] + _i * (P_["demiX"] - 2) / _px, P_["z"] + _j * (P_["demiZ"] - 2) / _pz, 3.0))
# devant la place de départ, la première ligne droite reste libre jusqu'à l'accès au circuit
for _z in range(-16, 1, 2):
    taken.append((sp["x"], _z, 1.5))
# zone sportive (blender/decor.py) : piste, piscine, tribunes, tableau, range-vélos
_t = L["track"]
for _dx in (-10, -5, 0, 5, 10):
    taken.append((_t["x"] + _dx, _t["z"], 12.5))
for _dx in (-7, 7):
    taken.append((_t["x"] + _dx, _t["z"] - _t["r"] - _t["w"] / 2 - 2.6, 4.5))
taken.append((_t["x"] - 3.8, _t["z"] - _t["r"] - _t["w"] / 2 - 5.6, 2.8))
bo = L["bowling"]
for zz in range(int(bo["z0"]) - 2, int(bo["z1"]) + 3, 3):
    taken.append((bo["x"] + 0.8, zz, 4.2))
# affiches (mon CV, cinq projets) et ponton de pêche : rien devant, rien dessus
_a = L["affiches"]
taken.append((_a["cv"]["x"], _a["cv"]["z"], 5.0))
for _pn in L.get("panneaux", []):
    taken.append((_pn["x"], _pn["z"], 2.2))
_n = math.radians(_a["cv"]["angle"])
taken.append((_a["cv"]["x"] + math.sin(_n) * 4, _a["cv"]["z"] + math.cos(_n) * 4, 4))
for _p in _a["projets"]:
    taken.append((_p["x"], _p["z"], 2.5))
    _n = math.radians(_p["angle"])
    taken.append((_p["x"] + math.sin(_n) * 2.2, _p["z"] + math.cos(_n) * 2.2, 2))
# belvédère des étoiles (parvis sur la rive) et bivouac : rien n'y pousse
_ob = L["observatoire"]
taken.append((_ob["x"], _ob["z"] - _ob["rive"] - 2.4, 4.6))
taken.append((_ob["x"] - 3.9, _ob["z"] - _ob["rive"] - 2.7, 2.6))
_bi = L["bivouac"]
taken.append((_bi["x"], _bi["z"], 4.2))
taken.append((_bi["x"] - 3.6, _bi["z"] + 2.6, 3.4))
taken.append((_bi["x"] + 3.2, _bi["z"] + 2.2, 2.6))
_pe = L["peche"]
for _f in (0, 0.33, 0.66, 1):
    taken.append((_pe["x0"] + (_pe["x1"] - _pe["x0"]) * _f, _pe["z"], 3))
taken.append((_pe["x0"] + 1.5, _pe["z"], 4))
# rochers, ponts, tribune du circuit
for x, z, t_, y in GEN["rochers"]:
    taken.append((x, z, t_ * 2.2))
for pt in GEN["ponts"]:
    (ax, az), (bx, bz) = pt["a"], pt["b"]
    for f in (0, 0.25, 0.5, 0.75, 1):
        taken.append((ax + (bx - ax) * f, az + (bz - az) * f, pt["w"]))
# îlot du phare (blender/archipel.py) : rien sur l'esplanade, ni dans le labo, ni au pied du phare
ILOT_NO = next((i for i in L.get("archipel", {}).get("ilots", []) if i["id"] == "no"), None)
if ILOT_NO:
    _e, _f, _b = ILOT_NO["esplanade"], ILOT_NO["phare"], ILOT_NO["labo"]
    taken.append((_e["x"], _e["z"], _e["r"] + 1.6))
    taken.append((_f["x"], _f["z"], 7.0))
    taken.append((_b["x"], _b["z"], max(_b["w"], _b["d"]) / 2 + 2.2))
    taken.append(((_b["x"] + _e["x"]) / 2, (_b["z"] + _e["z"]) / 2, 3.0))
# spots du sprint 3 (blender/biomes.py) : rien dans leur emprise, ni au sommet des buttes à plateau, ni sur un
# palmier ou un cyprès (posés par Blender, positions dans genere.json)
SPOTS = L.get("spots", {})


def dans_spot(x, z, marge=0.0):
    for _sp in SPOTS.values():
        # couloir : rectangles sans arbre mais pas aplanis (la montée en voiture sur la crête du belvédère)
        for _f in _sp.get("emprise", []) + _sp.get("couloir", []):
            if len(_f) == 3:
                if (x - _f[0]) ** 2 + (z - _f[1]) ** 2 < (_f[2] + marge) ** 2:
                    return True
            elif _f[0] - marge < x < _f[2] + marge and _f[1] - marge < z < _f[3] + marge:
                return True
    return any(_bu["plat"] and (x - _bu["x"]) ** 2 + (z - _bu["z"]) ** 2 < (_bu["plat"] + 1.2 + marge) ** 2
               for _bu in (REL or {}).get("buttes", []))


# voie des stands de l'agent terrains (clé circuit.stands, si elle est là) : pas d'arbre du côté intérieur de la
# ligne droite de départ
STANDS = L["circuit"].get("stands")

i0 = CIRCUIT["depart"]
(x0, z0), (tx0, tz0), (nx0, nz0) = CIRCUIT["pts"][i0], CIRCUIT["tang"][i0], CIRCUIT["norm"][i0]
# circuit v2 (blender/terrains.py) : voie des stands, bâtiment des stands, tableau des temps, podium
# (l'ancienne tribune de l'herbe intérieure est devenue la terrasse du toit des stands)
_st = GEN["circuit"].get("stands")
if _st:
    for _x, _z in _st["pts"][::4]:
        taken.append((_x, _z, _st["w"] / 2 + 1.6))
    _g = _st["garages"]
    _gm = _g[len(_g) // 2]
    for _d in range(-16, 17, 3):   # du podium (ouest) au tableau des temps (est)
        taken.append((_gm["x"] + _gm["tx"] * _d, _gm["z"] + _gm["tz"] * _d, 3.6))
# Car-Foot (blender/terrains.py) : pelouse, cages, gradins à l'ouest, tableau au sud, mâts, panneau à l'est
CF = L.get("carfoot")
if CF:
    for _i in range(-4, 4):
        for _j in range(-6, 7):
            taken.append((CF["x"] - 1.5 + _i * 4 + 2, CF["z"] + _j * 3.6, 3.2))
    taken.append((CF["x"] + CF["demiX"] + 4.6, CF["z"], 2.6))
if STANDS:
    for _k in range(-34, 40, 4):
        for _ec in (6, 11, 16):   # (pas _e : c'est l'esplanade de l'îlot du phare, relue plus bas)
            taken.append((x0 + tx0 * _k - nx0 * _ec, z0 + tz0 * _k - nz0 * _ec, 4.5))
            taken.append((x0 + tx0 * _k + nx0 * _ec, z0 + tz0 * _k + nz0 * _ec, 4.5))
for k in range(-2, 2):
    taken.append((x0 + tx0 * (-10 + k * 4) + nx0 * 9, z0 + tz0 * (-10 + k * 4) + nz0 * 9, 5))

out = {k: [] for k in ["oak", "birch", "cherry", "platane", "pine", "oakAutumn", "bushes", "bushesAutumn", "bushesSakura",
                       "lavender", "flowers", "poleLights", "lanterns", "benches",
                       "fences", "bricks", "crates", "respawns", "tornado"]}


def scatter(kind, count, rad, need=0.8, margin=4, y=0.0, scale=(0.85, 1.15), tries=9000, where=None, eau=3.0, large=True):
    n = 0
    # le monde est passé de 192 à 264 m : autant de tirages utiles qu'avant sur l'île
    for _ in range(int(tries * (SIZE / 192) ** 2)):
        if n >= count:
            break
        x, z = rnd.uniform(-HALF + 6, HALF - 6), rnd.uniform(-HALF + 6, HALF - 6)
        if where and not where(x, z):
            continue
        if not loin_eau(x, z, eau) or not hors_route(x, z, large):
            continue
        if not grassy(x, z, need) or near_building(x, z, margin) or not free(x, z, rad):
            continue
        s = rnd.uniform(*scale)
        taken.append((x, z, rad))
        out[kind].append([round(x, 2), y, round(z, 2), round(rnd.uniform(0, math.tau), 3), round(s, 3)])
        n += 1


# ---------- éclairage d'abord (il doit suivre les routes) ----------
def poser_lampadaire(x, z, herbe=0.0):
    if dans_spot(x, z, 0.3):
        return False
    if near_building(x, z, 1.5) or not free(x, z, 3.5, spots=False) or not loin_eau(x, z, 1.5) or not hors_route(x, z, False):
        return False
    if herbe and not grassy(x, z, herbe):
        return False
    out["poleLights"].append([round(x, 2), 1.75, round(z, 2), 0, 1])
    taken.append((x, z, 1.2))
    return True


for route in ROUTES:
    if route["type"] != "route":
        continue
    for i, (x, z, dx, dz) in enumerate(reseau.le_long(route["pts"], 16, 8)):
        cote = 1 if i % 2 else -1
        off = route["w"] / 2 + 1.2
        poser_lampadaire(x - dz * off * cote, z + dx * off * cote)
# projecteurs le long du circuit, à l'extérieur
for i, (x, z, dx, dz) in enumerate(reseau.le_long(CIRCUIT["pts"] + CIRCUIT["pts"][:1], 24, 12)):
    off = CIRCUIT["w"] / 2 + 2.4
    poser_lampadaire(x + dz * off, z - dx * off)
# la place centrale a ses propres lampadaires, noir et or (blender/place.py)
# lanternes aux coins du parvis de chaque bâtiment
for b in BATIMENTS:
    (px, pz), (ux, uz), (vx, vz) = b["porte"], b["u"], b["v"]
    for side in (-1, 1):
        x = px - vx * 3.2 + ux * side * (min(b["w"] / 2, 5) + 0.7)
        z = pz - vz * 3.2 + uz * side * (min(b["w"] / 2, 5) + 0.7)
        out["lanterns"].append([round(x, 2), 0.48, round(z, 2), round(rnd.uniform(0, 6.28), 2), 1])
        taken.append((x, z, 1))

# palmiers et cyprès de Blender : après les lampadaires, qui gardent leur place le long des routes
for _liste in GEN.get("vegetation", {}).values():
    for _o in _liste:
        if all((_o[0] - l_[0]) ** 2 + (_o[1] - l_[2]) ** 2 > 2.0 ** 2 for l_ in out["poleLights"]):
            taken.append((_o[0], _o[1], 1.6))

# ---------- bancs : autour de la fontaine et au bord des lagunes, tournés vers l'eau ----------
# à l'échelle du personnage : assise au quart de sa taille, dossier à mi-hauteur (ils lui arrivaient au menton)
BANC = 0.68
BANC_Y = round(0.697 * BANC, 3)
# sur la promenade pavée de la place, dos à l'herbe, tournés vers l'esplanade, avec des platanes entre eux
# (les lampadaires noir et or sont dans blender/place.py : aux angles, à l'entrée sud, derrière le paddock).
# Pas d'arbre derrière les places de parking, ni à l'est entre z = 3 et z = 10 : vu par la caméra du départ
# ou de derrière, son feuillage passerait devant la voiture.
_x0, _x1 = P_["x"] - P_["demiX"] + P_["bordure"] / 2, P_["x"] + P_["demiX"] - P_["bordure"] / 2
_z1 = P_["z"] + P_["demiZ"] - P_["bordure"] / 2
_zn = P_["z"] - P_["demiZ"]
for x, z, vers_x, vers_z in ((_x0, _zn + 6.6, 1, 0), (_x0, _zn + 11.8, 1, 0), (_x1, _zn + 6.0, -1, 0), (_x1, _zn + 9.4, -1, 0),
                             (P_["x"] - 11.7, _z1, 0, -1), (P_["x"] - 6.3, _z1, 0, -1)):
    out["benches"].append([round(x, 2), BANC_Y, round(z, 2), round(face(x, z, x + vers_x, z + vers_z), 3), BANC])
_rp = random.Random(69)  # tirage à part : les platanes ne décalent pas le reste du décor
for x, z in ((_x0, _zn + 4.0), (_x0, _zn + 9.2), (P_["x"] - 14.4, _z1), (P_["x"] - 9.0, _z1), (_x1 + 0.35, _zn + 12.9)):
    out["platane"].append([round(x, 2), 0, round(z, 2), round(_rp.uniform(0, math.tau), 3), round(_rp.uniform(1.12, 1.26), 3)])
for lag in ile.lagunes(bancs=True):
    cx = sum(p[0] for p in lag) / len(lag)
    cz = sum(p[1] for p in lag) / len(lag)
    poses = 0
    for k in range(0, len(lag), max(1, len(lag) // 7)):
        lx, lz = lag[k]
        dx, dz = lx - cx, lz - cz
        l = math.hypot(dx, dz) or 1
        bx, bz = lx + dx / l * 5.2, lz + dz / l * 5.2
        if poses < 2 and loin_eau(bx, bz, 3.5) and free(bx, bz, 2.5) and hors_route(bx, bz) and not near_building(bx, bz, 2):
            out["benches"].append([round(bx, 2), BANC_Y, round(bz, 2), round(face(bx, bz, cx, cz), 3), BANC])
            taken.append((bx, bz, 1.6))
            poses += 1

# ---------- barrières autour du sport ----------
t = L["track"]
fx0, fx1 = t["x"] - t["straight"] / 2 - t["r"] - t["w"] - 1, t["x"] + t["straight"] / 2 + t["r"] + t["w"] + 1
x = fx0
while x <= fx1:
    z = t["z"] - t["r"] - t["w"] - 5.8
    if abs(x - t["x"]) > 3.6 and loin_eau(x, z, 2.0):  # entrée face au pont ; pas de barrière sur la grève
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


def place_libre(x0, z0, rad, herbe=0.0):
    """la place libre la plus proche d'un point voulu, hors routes et hors de l'eau"""
    for k in range(600):
        a, d = k * 2.4, 0.35 * k ** 0.5 * 3
        x, z = x0 + math.cos(a) * d, z0 + math.sin(a) * d
        if (not herbe or grassy(x, z, herbe)) and loin_eau(x, z, 2) and hors_route(x, z) and free(x, z, rad) and not near_building(x, z, rad) and a_plat(x, z, rad):
            return x, z
    return x0, z0


def pyramid(cx, cz, ang, base):
    ux, uz = math.cos(ang), -math.sin(ang)
    for row in range(base):
        n = base - row
        for c in range(n):
            off = (c - (n - 1) / 2) * 1.08
            out["crates"].append([round(cx + ux * off, 2), round(0.53 + row * 1.07, 2), round(cz + uz * off, 2), 0, 1])
    taken.append((cx, cz, base * 0.7))


# dans les dégagements du circuit (on y arrive lancé) et çà et là
# (les deux premiers murs sont dans les dégagements du circuit : ils ont suivi l'îlot, décalé de +14, −16)
# (le deuxième était à l'emplacement du bâtiment des stands : il est passé à l'est, au débouché de la voie des stands)
for (wx, wz, ang, cols, rows) in ((92, -76, 70, 6, 4), (66, -71, -10, 5, 3), (-30, 24, 80, 4, 3)):
    x, z = place_libre(wx, wz, cols * 0.7 + 1)
    wall(x, z, math.radians(ang), cols, rows)
for (wx, wz, ang, base) in ((60, -4, 20, 4), (-14, -64, -40, 3), (28, 25, 10, 3), (-58, 12, 30, 3)):
    x, z = place_libre(wx, wz, base * 0.7 + 1)
    pyramid(x, z, math.radians(ang), base)

# ---------- végétation, une essence par biome ----------
# centre : platanes (plus haut) ; nord-est : sapins ; sud-est : cerisiers ; nord-ouest : bouleaux dorés et chênes
# roux ; sud-ouest : palmiers et cyprès (modelés dans Blender, scripts/terrain.py) et quelques chênes verts
anime = next(b for b in BATIMENTS if b["id"] == "anime")
_cp = np.array(CIRCUIT["pts"])[:, :2]


def loin_piste(x, z, recul=9.0):
    """sur l'îlot du circuit, les arbres restent loin de la piste : on doit voir la voiture en course"""
    return float(np.min(np.hypot(_cp[:, 0] - x, _cp[:, 1] - z))) > recul


def et(*filtres):
    return lambda x, z: all(f(x, z) for f in filtres)


# rayons : deux arbres de la même forêt se serrent plus que ceux du reste de l'île
scatter("cherry", 8, 2.6, need=0.5, margin=3, where=lambda x, z: (x - anime["cx"]) ** 2 + (z - anime["cz"]) ** 2 < 26 ** 2)
scatter("cherry", 17, 2.6, need=0.6, margin=3.5, tries=30000, where=biome("sakura"))
scatter("oak", 4, 3.2, need=0.55, margin=4, tries=20000, where=biome("sakura", 0.7))
scatter("cherry", 2, 3.2, need=0.6, margin=3, where=et(biome("centre", 0.3), lambda x, z: (x - P_["x"]) ** 2 + (z - P_["z"]) ** 2 < 30 ** 2))
scatter("platane", 5, 3.0, need=0.5, margin=3.5, scale=(1.0, 1.2), tries=20000, where=biome("centre", 0.35))
# les sapins poussent aussi sur la terre brune
scatter("pine", 46, 2.0, need=-1, margin=3.5, tries=60000, scale=(0.8, 1.3), eau=2.5, where=et(biome("pinede"), loin_piste))
scatter("birch", 4, 2.6, need=0.3, margin=3, tries=20000, eau=2.5, where=et(biome("pinede"), loin_piste))
scatter("birch", 24, 2.5, need=0.5, margin=3, tries=40000, where=biome("automne"))
scatter("oakAutumn", 22, 2.7, need=0.5, margin=4, tries=40000, where=biome("automne"))
scatter("oak", 3, 3.2, need=0.55, margin=4, tries=20000, where=biome("automne", 0.7))
scatter("oak", 10, 3.2, need=0.55, margin=4, tries=30000, where=biome("crique", 0.6))
scatter("bushesAutumn", 50, 1.3, need=0.45, margin=2.5, y=0.65, scale=(0.75, 0.95), eau=2.0, tries=30000, where=biome("automne"))
scatter("bushesSakura", 30, 1.3, need=0.45, margin=2.5, y=0.65, scale=(0.7, 0.9), eau=2.0, tries=30000, where=biome("sakura"))
scatter("lavender", 40, 1.1, need=0.3, margin=2.0, y=0.42, scale=(0.5, 0.66), eau=2.0, tries=30000, where=biome("crique"))
scatter("bushes", 115, 1.3, need=0.5, margin=2.5, y=0.65, scale=(0.75, 0.95), eau=2.0, tries=30000,
        where=lambda x, z: rnd.random() < (0.25 if biome("automne", 0.6)(x, z) or biome("sakura", 0.6)(x, z) else 1.0))
scatter("flowers", 190, 0.8, need=0.55, margin=1.5, y=0.38, scale=(3.14, 3.14), eau=2.0, large=False)

# l'intérieur de la boucle du circuit : un bois clair de sapins (plus haut, avec le biome), des buissons et des
# fleurs (les arbres restent loin de la piste : on doit voir la voiture en course)


def dans_boucle(x, z, recul=7.5):
    dedans = False
    n_ = len(_cp)
    for i_ in range(n_):
        (ax, az), (bx, bz) = _cp[i_], _cp[(i_ + 1) % n_]
        if (az > z) != (bz > z) and x < ax + (bx - ax) * (z - az) / (bz - az):
            dedans = not dedans
    return dedans and float(np.min(np.hypot(_cp[:, 0] - x, _cp[:, 1] - z))) > recul


scatter("bushes", 26, 1.4, need=0.3, margin=2.5, y=0.65, scale=(0.75, 0.95), eau=2.0, tries=20000, where=lambda x, z: dans_boucle(x, z, 6.0))
scatter("flowers", 30, 0.8, need=0.4, margin=1.5, y=0.38, scale=(3.14, 3.14), eau=2.0, large=False, tries=20000, where=lambda x, z: dans_boucle(x, z, 5.5))

# l'îlot du phare : quelques bouleaux et buissons au nord, des fleurs partout, un banc tourné vers le large
if ILOT_NO:
    _cn = np.array(ile.ilots()[[i["id"] for i in L["archipel"]["ilots"]].index("no")]["contour"])


    def sur_ilot_no(x, z):
        dedans = False
        n_ = len(_cn)
        for i_ in range(n_):
            (ax, az), (bx, bz) = _cn[i_], _cn[(i_ + 1) % n_]
            if (az > z) != (bz > z) and x < ax + (bx - ax) * (z - az) / (bz - az):
                dedans = not dedans
        return dedans


    _bx, _bz = _e["x"] + 1.6, _e["z"] - _e["r"] - 1.9
    if free(_bx, _bz, 0.4) and loin_eau(_bx, _bz, 2.0):
        out["benches"].append([round(_bx, 2), BANC_Y, round(_bz, 2), round(face(_bx, _bz, _bx + 6, _bz - 10), 3), BANC])
        taken.append((_bx, _bz, 1.6))
    scatter("birch", 4, 2.8, need=0.3, margin=3, tries=20000, eau=3.0, where=sur_ilot_no)
    scatter("bushes", 9, 1.4, need=0.3, margin=2.5, y=0.65, scale=(0.75, 0.95), eau=2.0, tries=20000, where=sur_ilot_no)
    scatter("flowers", 16, 0.8, need=0.4, margin=1.5, y=0.38, scale=(3.14, 3.14), eau=1.5, large=False, tries=20000, where=sur_ilot_no)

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
out["respawns"].append(["sport", t["x"], 0.5, round(t["z"] - t["r"] - t["w"] - 9, 2), heading(0)])
# devant l'entrée nord du Car-Foot, sur le chemin, tourné vers la pelouse (épingle « Car-Foot » de la carte)
if CF:
    out["respawns"].append(["carfoot", round(CF["x"] + CF["demiX"] + 4.6, 2), 0.5, CF["entrees"][0]["z"], heading(270)])
# sur la grille du circuit, dans le sens de la course
gx, gz = x0 - tx0 * 5 + nx0 * CIRCUIT["w"] / 4, z0 - tz0 * 5 + nz0 * CIRCUIT["w"] / 4
out["respawns"].append(["circuit", round(gx, 2), 0.5, round(gz, 2), heading(math.degrees(math.atan2(tx0, -tz0)))])
# à l'entrée du ponton de pêche, tourné vers l'étang
_pe = L["peche"]
out["respawns"].append(["peche", round(_pe["x0"] + 3.5, 2), 0.5, round(_pe["z"] - 2.5, 2), heading(270)])
# à côté du départ de la piste de bowling, tourné vers les quilles (demandé par la carte : épingle « Bowling »)
out["respawns"].append(["bowling", round(bo["x"] + 6.0, 2), 0.5, round(bo["z0"] - 1.0, 2), heading(180)])  # à 2,5 m du râtelier de boules

# sur l'esplanade de l'îlot du phare, tourné vers le labo (épingle « Phare et labo IA » de la carte)
if ILOT_NO:
    out["respawns"].append(["phare", round(_e["x"] + 0.6, 2), 0.5, round(_e["z"], 2), heading(270)])

# ---------- trajet de la tornade : un tour de l'île à 60 m du centre ----------
for i in range(16):
    a = i * math.tau / 16
    r = 0.82 * float(ile.rayon_cote(np.array(a))) - 8
    out["tornado"].append([round(r * math.sin(a), 2), 3.27, round(-r * math.cos(a), 2), 0, 1])

# rien de solide sur un point d'apparition : la voiture tomberait dessus
SOLIDES = {"oak": 3.0, "birch": 2.5, "cherry": 3.0, "platane": 3.0, "pine": 2.8, "oakAutumn": 3.0, "poleLights": 3.5, "lanterns": 3.0, "benches": 3.5,
           "fences": 3.5, "bricks": 4.0, "crates": 4.0}
for k, r in SOLIDES.items():
    avant = len(out[k])
    out[k] = [o for o in out[k] if all(math.hypot(o[0] - rp[1], o[2] - rp[3]) > r for rp in out["respawns"])]
    if len(out[k]) != avant:
        print(f"retiré près d'un point d'apparition : {avant - len(out[k])} {k}")

# l'allée devant chaque porte reste dégagée : un arbre entre la caméra et la voiture garée
# cachait la voiture et le panneau « Entrer » (vu devant le musée)
def dist_segment(x, z, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az
    t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / ((dx * dx + dz * dz) or 1)))
    return math.hypot(x - ax - t * dx, z - az - t * dz)


ALLEES = [r["pts"] for r in ROUTES if r["type"] == "allee"]
for k, r in {"oak": 5.0, "birch": 4.5, "cherry": 5.0, "pine": 4.5, "oakAutumn": 5.0, "bushes": 3.0, "bushesAutumn": 3.0,
             "bushesSakura": 3.0, "lavender": 2.5}.items():
    avant = len(out[k])
    out[k] = [o for o in out[k] if all(dist_segment(o[0], o[2], *pts[0], *pts[-1]) > r for pts in ALLEES)]
    if len(out[k]) != avant:
        print(f"retiré le long des allées : {avant - len(out[k])} {k}")

# tout ce qui est posé au sol monte avec le relief (les briques et les caisses sont sur du plat)
for k, v in out.items():
    if k in ("respawns", "tornado"):
        continue
    for o in v:
        o[1] = round(o[1] + haut(o[0], o[2]), 3)

os.makedirs(os.path.join(ROOT, "sources", "yani"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "sources", "yani", "placements.json"), "w"), separators=(",", ":"))
print({k: len(v) for k, v in out.items()})
