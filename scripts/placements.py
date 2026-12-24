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


# sprint 4 : ni sur une pente raide (falaises, rampes, talus), ni dans un rocher du relief
if RELIEF is not None:
    _gz, _gx = np.gradient(RELIEF, SIZE / RELIEF.shape[0])
    PENTE = np.hypot(_gx, _gz)
else:
    PENTE = None
ROCHERS_RELIEF = [(o[1], o[2], max(o[5], o[6]) / 2 + 0.6) for o in GEN.get("falaises", [])]


RAMPES = GEN.get("rampes", [])


def sur_rampe(x, z, marge=1.5):
    for ax, az, bx, bz, w in RAMPES:
        l2 = (bx - ax) ** 2 + (bz - az) ** 2 or 1e-9
        t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / l2))
        if math.hypot(x - ax - t * (bx - ax), z - az - t * (bz - az)) < w / 2 + marge:
            return True
    return False


def terrain_praticable(x, z, rad=0.0):
    if PENTE is not None and float(ile.echantillon(PENTE, x, z)) > 0.5:
        return False
    if sur_rampe(x, z, 1.0 + rad):
        return False
    return all((x - rx) ** 2 + (z - rz) ** 2 > (rr + rad) ** 2 for rx, rz, rr in ROCHERS_RELIEF)


def free(x, z, rad, spots=True):
    if spots and dans_spot(x, z, min(rad, 2.0)):
        return False
    if not terrain_praticable(x, z, min(rad, 1.0)):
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
# cinq affiches de projets, clairière de l'ancien panneau du CV (vue dégagée vers la place) et ponton de pêche : rien devant, rien dessus
_a = L["affiches"]
taken.append((13, -10.8, 5.0))
taken.append((_a["cv"]["x"], _a["cv"]["z"], 2.6))      # le livre du CV
for _pn in L.get("panneaux", []):
    taken.append((_pn["x"], _pn["z"], 2.2))
_n = math.radians(-10.6)
taken.append((13 + math.sin(_n) * 4, -10.8 + math.cos(_n) * 4, 4))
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
# sprint 6 (bords) : rien de solide à la sortie du virage serré au sud du pont de la boucle ouest (côté extérieur,
# vers l'est) : une voiture qui en sort trop vite y finit sa glissade (scripts/terrain.py garde le même disque)
taken.append((-55.0, 3.5, 4.5))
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


_appels = {}


def scatter(kind, count, rad, need=0.8, margin=4, y=0.0, scale=(0.85, 1.15), tries=9000, where=None, eau=3.0, large=True,
            densite=None):
    """densite : probabilité de garder un essai qui passe « where » (fonction de x, z)"""
    # sprint 6 (bords) : chaque appel a son propre tirage, et chaque essai tire ses cinq nombres d'un coup, qu'il
    # soit gardé ou non. Un essai refusé ne décale plus les suivants, ni les essences tirées après : retoucher une
    # route ou un bâtiment ne déplace plus que le décor voisin (avant, tout le décor de l'île changeait de place).
    k = _appels[kind] = _appels.get(kind, 0) + 1
    r = random.Random(f"{kind}-{k}")
    n = 0
    # le monde est passé de 192 à 264 m : autant de tirages utiles qu'avant sur l'île
    for _ in range(int(tries * (SIZE / 192) ** 2)):
        if n >= count:
            break
        x, z = r.uniform(-HALF + 6, HALF - 6), r.uniform(-HALF + 6, HALF - 6)
        t_echelle, t_angle, t_garde = r.random(), r.random(), r.random()
        if where and not where(x, z):
            continue
        if densite and t_garde >= densite(x, z):
            continue
        if not loin_eau(x, z, eau) or not hors_route(x, z, large):
            continue
        if not grassy(x, z, need) or near_building(x, z, margin) or not free(x, z, rad):
            continue
        s = scale[0] + (scale[1] - scale[0]) * t_echelle
        taken.append((x, z, rad))
        out[kind].append([round(x, 2), y, round(z, 2), round(t_angle * math.tau, 3), round(s, 3)])
        n += 1


# distance aux trajets (routes, chemins, parvis, ponts, place, circuit, stade : scripts/degagements.py)
import degagements  # noqa: E402

DEGAGEMENT = 2.5
CHAMP = degagements.champ(0.5)


# ---------- éclairage d'abord (il doit suivre les routes) ----------
def poser_lampadaire(x, z, herbe=0.0):
    if dans_spot(x, z, 0.3):
        return False
    if degagements.lire_champ(CHAMP, x, z) < DEGAGEMENT + 0.6:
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
    _pts = route["pts"]
    for i, (x, z, dx, dz) in enumerate(reseau.le_long(_pts, 16, 8)):
        cote = 1 if i % 2 else -1
        # sprint 4 : le fût (0,28 m) à 2,5 m du bord de la chaussée, comme la marge des arbres (il était à 1 m :
        # on le prenait en coupant un virage) ; dans un virage serré, 2 m de plus (la voiture y élargit)
        # virage : sur 5 points de part et d'autre, de cette route ou d'une autre qui la rejoint à moins de 12 m
        _virage = 0.0
        for _r2 in ROUTES:
            _p2 = _r2["pts"]
            for k_ in range(5, len(_p2) - 5):
                if (_p2[k_][0] - x) ** 2 + (_p2[k_][1] - z) ** 2 < 12 ** 2:
                    a1 = math.atan2(_p2[k_][1] - _p2[k_ - 5][1], _p2[k_][0] - _p2[k_ - 5][0])
                    a2 = math.atan2(_p2[k_ + 5][1] - _p2[k_][1], _p2[k_ + 5][0] - _p2[k_][0])
                    _virage = max(_virage, abs((a2 - a1 + math.pi) % math.tau - math.pi))
        _plus = 2.0 if _virage > math.radians(20) else 0.0
        for off, glisse in ((2.8, 0), (2.8, 2.5), (2.8, -2.5), (3.6, 0), (3.6, 4.0), (3.6, -4.0), (4.4, 6.0), (4.4, -6.0)):
            off += _plus
            off = route["w"] / 2 + off
            if poser_lampadaire(x - dz * off * cote + dx * glisse, z + dx * off * cote + dz * glisse):
                break
# projecteurs le long du circuit, à l'extérieur
for i, (x, z, dx, dz) in enumerate(reseau.le_long(CIRCUIT["pts"] + CIRCUIT["pts"][:1], 24, 12)):
    for off, glisse in ((2.8, 0), (2.8, 3.0), (2.8, -3.0), (3.6, 0)):
        off = CIRCUIT["w"] / 2 + off
        if poser_lampadaire(x + dz * off + dx * glisse, z - dx * off + dz * glisse):
            break
# la place centrale a ses propres lampadaires, noir et or (blender/place.py)
# lanternes aux coins du parvis de chaque bâtiment
for b in BATIMENTS:
    (px, pz), (ux, uz), (vx, vz) = b["porte"], b["u"], b["v"]
    for side in (-1, 1):
        x = px - vx * 3.2 + ux * side * (min(b["w"] / 2, 5) + 0.7)
        z = pz - vz * 3.2 + uz * side * (min(b["w"] / 2, 5) + 0.7)
        out["lanterns"].append([round(x, 2), 0.48, round(z, 2), round(random.Random(f"lanterne-{b['id']}{side}").uniform(0, 6.28), 2), 1])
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
# ou de derrière, son feuillage passerait devant la voiture. Sprint 6 : le banc de l'est passe de z = 9,4 à 10,8 et
# un platane prend sa place en (21,8 ; 9,4), à la demande de l'agent place.
_x0, _x1 = P_["x"] - P_["demiX"] + P_["bordure"] / 2, P_["x"] + P_["demiX"] - P_["bordure"] / 2
_z1 = P_["z"] + P_["demiZ"] - P_["bordure"] / 2
_zn = P_["z"] - P_["demiZ"]
for x, z, vers_x, vers_z in ((_x0, _zn + 6.6, 1, 0), (_x0, _zn + 11.8, 1, 0), (_x1, _zn + 6.0, -1, 0), (_x1, _zn + 10.8, -1, 0),
                             (P_["x"] - 11.7, _z1, 0, -1), (P_["x"] - 6.3, _z1, 0, -1)):
    out["benches"].append([round(x, 2), BANC_Y, round(z, 2), round(face(x, z, x + vers_x, z + vers_z), 3), BANC])
BANCS_PROMENADE = {(o[0], o[2]) for o in out["benches"]}
_rp = random.Random(69)  # tirage à part : les platanes ne décalent pas le reste du décor
for x, z in ((_x0, _zn + 4.0), (_x0, _zn + 9.2), (P_["x"] - 14.4, _z1), (P_["x"] - 9.0, _z1), (_x1 + 0.35, _zn + 12.9),
             (_x1 + 0.55, _zn + 9.4)):   # sprint 6 (demande de l'agent place) : platane entre les deux bancs de l'est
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
    # entrée face au pont ; pas de barrière sur la grève. Sprint 6 (bords) : entrée de ±5 m (avant ±3,6 m) : le bout
    # de la barrière était à 0,4 m du goudron du pont des sports
    if abs(x - t["x"]) > 5.0 and loin_eau(x, z, 2.0):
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
scatter("oak", 10, 3.2, need=0.55, margin=4, tries=60000, where=biome("crique", 0.6))
scatter("bushesAutumn", 50, 1.3, need=0.45, margin=2.5, y=0.65, scale=(0.75, 0.95), eau=2.0, tries=90000, where=biome("automne"))
scatter("bushesSakura", 30, 1.3, need=0.45, margin=2.5, y=0.65, scale=(0.7, 0.9), eau=2.0, tries=90000, where=biome("sakura"))
scatter("lavender", 40, 1.1, need=0.3, margin=2.0, y=0.42, scale=(0.5, 0.66), eau=2.0, tries=30000, where=biome("crique"))
scatter("bushes", 115, 1.3, need=0.5, margin=2.5, y=0.65, scale=(0.75, 0.95), eau=2.0, tries=90000,
        densite=lambda x, z: 0.25 if biome("automne", 0.6)(x, z) or biome("sakura", 0.6)(x, z) else 1.0)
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

# rien de solide sur un point d'apparition : la voiture tomberait dessus (les arbres et les buissons sont déplacés
# plus bas, le reste est retiré)
SOLIDES = {"oak": 3.0, "birch": 2.5, "cherry": 3.0, "platane": 3.0, "pine": 2.8, "oakAutumn": 3.0, "poleLights": 3.5, "lanterns": 3.0, "benches": 3.5,
           "fences": 3.5, "bricks": 4.0, "crates": 4.0}
VEGETAUX = ("oak", "birch", "cherry", "pine", "oakAutumn", "bushes", "bushesAutumn", "bushesSakura", "lavender")
for k, r in SOLIDES.items():
    if k in VEGETAUX:
        continue
    avant = len(out[k])
    # sprint 6 : les bancs posés à la main sur la promenade restent (celui de l'est est à 2,6 m de l'axe de la
    # place 1, à 1,3 m de son bord : la voiture posée sur la place ne le touche pas)
    out[k] = [o for o in out[k] if (k == "benches" and (o[0], o[2]) in BANCS_PROMENADE)
              or all(math.hypot(o[0] - rp[1], o[2] - rp[3]) > r for rp in out["respawns"])]
    if len(out[k]) != avant:
        print(f"retiré près d'un point d'apparition : {avant - len(out[k])} {k}")

# ---------- sprint 4 : une marge sans arbre le long de tout ce qui se roule ----------
# Routes, chemins, allées et parvis des portes, ponts et leurs approches, circuit et voie des stands, entrées du
# Car-Foot, piste d'athlétisme (scripts/degagements.py). Un arbre ou un buisson dont le collider (le feuillage
# pour un buisson) arrive à moins de DEGAGEMENT mètres du bord est déplacé au plus près, hors de cette marge, dans
# le même biome : l'île garde autant d'arbres. Les platanes de la place sont posés à la main sur la promenade,
# entre les bancs : ils restent.
RAYON_COLLIDER = {k: v[0] for k, v in degagements.RAYONS.items()}
RAYON_COLLIDER.update(degagements.BUISSONS)
ECART = {"oak": 2.6, "birch": 2.2, "cherry": 2.4, "pine": 1.8, "oakAutumn": 2.4, "platane": 2.6,
         "bushes": 1.2, "bushesAutumn": 1.2, "bushesSakura": 1.2, "lavender": 1.0}
_dom = None
if BIOMES:
    _noms = list(BIOMES.keys())
    _dom = np.argmax(np.stack([BIOMES[n] for n in _noms]), 0)


def biome_dominant(x, z):
    return -1 if _dom is None else int(ile.echantillon(_dom, x, z))


def loin_circuit(x, z):
    return float(np.min(np.hypot(_cp[:, 0] - x, _cp[:, 1] - z)))


def besoin(k, o):
    return DEGAGEMENT + RAYON_COLLIDER[k] * o[4] + 0.25      # + 0,25 : la grille du champ fait 0,5 m


def trop_pres(k, o):
    if degagements.lire_champ(CHAMP, o[0], o[2]) < besoin(k, o):
        return True
    return any(math.hypot(o[0] - rp[1], o[2] - rp[3]) < SOLIDES.get(k, 2.0) for rp in out["respawns"])


def autres_objets(sauf):
    for k2 in VEGETAUX + ("platane",):
        for o2 in out[k2]:
            if o2 is not sauf:
                yield k2, o2


AUTRES_SOLIDES = [(o[0], o[2]) for k2 in ("poleLights", "lanterns", "benches", "fences", "bricks", "crates") for o in out[k2]]
AUTRES_SOLIDES += [(o[0], o[1]) for liste in GEN.get("vegetation", {}).values() for o in liste]


def place_valide(k, o, x, z, b0, circ0):
    if not (-HALF + 6 < x < HALF - 6 and -HALF + 6 < z < HALF - 6):
        return False
    essai = [x, o[1], z, o[3], o[4]]
    if trop_pres(k, essai) or not terrain_praticable(x, z, 0.8) or not loin_eau(x, z, 2.0) or near_building(x, z, 2.5) or dans_spot(x, z, 1.0):
        return False
    if sample(x, z, 0) > 0.1 or sample(x, z, 2) > 0.05 or (k != "pine" and sample(x, z, 1) < 0.25):
        return False
    if biome_dominant(x, z) != b0 or loin_circuit(x, z) < min(circ0, 9.0):
        return False
    if any((x - a) ** 2 + (z - c) ** 2 < 2.0 ** 2 for a, c in AUTRES_SOLIDES):
        return False
    return all((x - o2[0]) ** 2 + (z - o2[2]) ** 2 > (0.8 * (ECART[k] + ECART.get(k2, 2.6))) ** 2 for k2, o2 in autres_objets(o))


deplaces, retires = {}, {}
_PL = L["place"]


def sur_promenade(x, z):
    """les platanes posés à la main sur la promenade de la place"""
    return abs(x - _PL["x"]) < _PL["demiX"] + 4 and abs(z - _PL["z"]) < _PL["demiZ"] + 4


for k in VEGETAUX + ("platane",):
    garde = []
    for o in out[k]:
        if (k == "platane" and sur_promenade(o[0], o[2])) or (not trop_pres(k, o) and terrain_praticable(o[0], o[2], 0.8)):
            garde.append(o)
            continue
        b0, circ0 = biome_dominant(o[0], o[2]), loin_circuit(o[0], o[2])
        trouve = None
        for i in range(1, 30):
            d = 0.75 * i
            for j in range(max(8, int(d * 4))):
                a = j / max(8, int(d * 4)) * math.tau
                x, z = o[0] + math.cos(a) * d, o[2] + math.sin(a) * d
                if place_valide(k, o, x, z, b0, circ0):
                    trouve = (x, z)
                    break
            if trouve:
                break
        if trouve:
            o[0], o[2] = round(trouve[0], 2), round(trouve[1], 2)
            garde.append(o)
            deplaces[k] = deplaces.get(k, 0) + 1
        else:
            retires[k] = retires.get(k, 0) + 1
    out[k] = garde
# ceux qui n'ont pas trouvé de place à moins de 22 m repoussent ailleurs dans leur biome, loin des trajets
_REPOUSSE = {"bushes": (1.3, 0.65, (0.75, 0.95), None), "bushesAutumn": (1.3, 0.65, (0.75, 0.95), "automne"),
             "bushesSakura": (1.3, 0.65, (0.7, 0.9), "sakura"), "lavender": (1.1, 0.42, (0.5, 0.66), "crique"),
             "oak": (3.2, 0.0, (0.85, 1.15), None), "birch": (2.5, 0.0, (0.85, 1.15), None),
             "cherry": (2.6, 0.0, (0.85, 1.15), "sakura"), "oakAutumn": (2.7, 0.0, (0.85, 1.15), "automne"),
             "pine": (2.0, 0.0, (0.8, 1.3), "pinede")}
for k, n in retires.items():
    _r, _y, _s, _b = _REPOUSSE[k]
    _loin = (lambda k: lambda x, z: degagements.lire_champ(CHAMP, x, z) > DEGAGEMENT + RAYON_COLLIDER[k] * 1.3 + 0.3)(k)
    scatter(k, n, _r, need=0.45, margin=2.5, y=_y, scale=_s, eau=2.0, tries=30000, where=et(biome(_b), _loin) if _b else _loin)
# la forêt ne doit pas maigrir : le relief (falaises, rochers) et le dégagement des routes changent le tirage au
# sort, donc on complète chaque essence jusqu'au compte du sprint 3 (dans son biome, loin des trajets)
CIBLES = {"oak": 14, "birch": 24, "cherry": 24, "platane": 7, "pine": 27, "oakAutumn": 16, "bushes": 72,
          "bushesAutumn": 50, "bushesSakura": 30, "lavender": 40, "flowers": 135}
_REPOUSSE.update({"platane": (3.0, 0.0, (1.0, 1.2), "centre"), "flowers": (0.8, 0.38, (3.14, 3.14), None)})
completes = {}
for k, n in CIBLES.items():
    manque = n - len(out[k])
    if manque <= 0:
        continue
    _r, _y, _s, _b = _REPOUSSE[k]
    _loin = (lambda k: lambda x, z: degagements.lire_champ(CHAMP, x, z) > DEGAGEMENT + RAYON_COLLIDER.get(k, 0.3) * 1.3 + 0.3)(k)
    avant_ = len(out[k])
    _ou = et(biome(_b), _loin) if _b else _loin
    if k == "pine":
        _ou = et(_ou, loin_piste)
    # l'île est pleine à ce stade : un arbre ajouté peut se serrer un peu plus contre ses voisins
    scatter(k, manque, min(_r, 2.0), need=0.3 if k != "pine" else -1, margin=2.0, y=_y, scale=_s, eau=1.5, tries=60000, where=_ou,
            large=k != "flowers")
    if len(out[k]) < n and k in ("pine", "oakAutumn", "platane", "cherry", "bushes", "bushesAutumn", "bushesSakura"):
        # biome plein : en lisière (poids du biome 0,12), et les pins aussi dans la crique (des pins maritimes)
        if k == "pine":
            _bio = lambda x, z: biome("pinede", 0.25)(x, z) or biome("crique", 0.5)(x, z)
        else:
            _bio = biome(_b, 0.12) if _b else (lambda x, z: True)
        scatter(k, n - len(out[k]), min(_r, 1.8 if _y == 0 else 1.0), need=0.2, margin=1.5, y=_y, scale=_s, eau=1.5, tries=150000,
                where=et(_bio, _loin, loin_piste))
    completes[k] = len(out[k]) - avant_
print("complétés jusqu'aux comptes du sprint 3 :", completes)
print("dégagement des trajets : déplacés", deplaces, "; sans place à moins de 22 m, replantés ailleurs", retires)

# ---------- sprint 4 : petit décor des biomes (blender/biomes.py, decor()) ----------
# Sans collision : fougères, champignons et pierres moussues dans la pinède, feuilles mortes dans le campus
# d'automne, pétales et fleurs blanches sous les cerisiers, coquillages, galets et oyats dans la crique.
# [genre, x, y, z, lacet, échelle] dans blender/decor-biomes.json.
DECOR_BIOMES = {
    "pinede": (110, [("fougere", 0.45), ("champignon", 0.2), ("caillouMousse", 0.35)]),
    "automne": (130, [("feuilles", 0.55), ("champignonBrun", 0.15), ("caillou", 0.3)]),
    "sakura": (110, [("petales", 0.55), ("fleursBlanches", 0.25), ("caillou", 0.2)]),
    "crique": (130, [("coquillage", 0.35), ("galet", 0.35), ("oyat", 0.3)]),
    "centre": (30, [("fleursBlanches", 0.5), ("caillou", 0.5)]),
}
decor = []
for bio_, (n_, genres) in DECOR_BIOMES.items():
    poses = []
    # sprint 6 (bords) : un tirage par biome, cinq nombres par essai (voir scatter)
    rnd_d = random.Random(f"decor-{bio_}")
    for _ in range(40000):
        if len(poses) >= n_:
            break
        x, z = rnd_d.uniform(-HALF + 6, HALF - 6), rnd_d.uniform(-HALF + 6, HALF - 6)
        t_genre, t_angle, t_taille = rnd_d.random(), rnd_d.random(), rnd_d.random()
        if not biome(bio_, 0.6)(x, z):
            continue
        if not loin_eau(x, z, 0.8 if bio_ == "crique" else 1.5) or not hors_route(x, z, False) or sample(x, z, 0) > 0.1:
            continue
        if degagements.lire_champ(CHAMP, x, z) < 0.8 or near_building(x, z, 0.6) or dans_spot(x, z, 0.3):
            continue
        if not terrain_praticable(x, z, 0.2) or any((x - p_[0]) ** 2 + (z - p_[1]) ** 2 < 2.2 ** 2 for p_ in poses):
            continue
        r_ = t_genre
        for genre, part in genres:
            r_ -= part
            if r_ <= 0:
                break
        poses.append((x, z))
        decor.append([genre, round(x, 2), round(haut(x, z), 3), round(z, 2), round(t_angle * math.tau, 2),
                      round(0.8 + 0.45 * t_taille, 2)])
# sprint 6 (bords) : petit décor de master hors des zones retouchées (scripts/ancre.py)
import ancre  # noqa: E402

_A = ancre.charger()
if _A:
    _Z = ancre.Zone(_A, ROUTES, GEN["ponts"], SIZE, PX)
    _base = [[o[0], o[1], round(o[2] + haut(o[1], o[3]), 3), *o[3:]] for o in _A["decorBiomes"]]
    decor, _r, _n = ancre.fusionner(
        _base, _A["sols"]["decorBiomes"], decor, _Z, lambda o: (o[1], o[3]), 1.5, haut=haut,
        valide=lambda o: (hors_route(o[1], o[3], False) and degagements.lire_champ(CHAMP, o[1], o[3]) >= 0.8
                          and not near_building(o[1], o[3], 0.6) and not dans_spot(o[1], o[3], 0.3)
                          and terrain_praticable(o[1], o[3], 0.2) and loin_eau(o[1], o[3], 0.8) and sample(o[1], o[3], 0) <= 0.1))
    print(f"ancre du petit décor : {len(_base) - _r} repris de master, {_r} retirés, {_n} nouveaux")
json.dump({"_doc": "Écrit par scripts/placements.py : petit décor des biomes, posé par blender/biomes.py.", "decor": decor},
          open(os.path.join(ROOT, "blender", "decor-biomes.json"), "w"), separators=(",", ":"))
print("décor des biomes :", {g: sum(1 for d_ in decor if d_[0] == g) for g in sorted({d_[0] for d_ in decor})})

# ---------- sprint 5 : sommets des buttes et piles de caisses (corrections après coup) ----------
# Faites ici, une fois tout le reste tiré, pour ne pas changer le tirage au sort des arbres et du petit décor
# (blender/decor-biomes.json, déjà écrit, reste tel quel : pas de biomes.glb à refaire).
# - Le sommet d'une butte reste dégagé (4,5 m autour du point haut) : un cerisier poussait au sommet de la butte
#   des cerisiers, à 1,1 m du point haut, et le buggy s'y coinçait ; deux autres sur l'étang. Ils sont replantés
#   plus bas sur le versant, dans leur direction, là où il y a la place.
# - Une pile de caisses ne se pose que sur du plat : celle des cerisiers était sur le versant (place_libre n'avait
#   rien trouvé de plat et rendait le point voulu), de travers, et barrait la montée.
_SOLIDES_K = ("oak", "birch", "cherry", "pine", "oakAutumn", "platane", "poleLights", "lanterns", "benches", "fences", "bricks", "crates")


def _loin_des_autres(x, z, r, sauf=None):
    return all(o is sauf or (x - o[0]) ** 2 + (z - o[2]) ** 2 > r * r for k in _SOLIDES_K for o in out[k])


_deplaces_sommets = []
for _b in (REL or {}).get("buttes", []):
    if _b.get("plat", 0) > 2:          # arbre géant, belvédère : leur sommet est déjà aménagé
        continue
    for k in ("oak", "birch", "cherry", "pine", "oakAutumn", "platane"):
        for o in out[k]:
            dx, dz = o[0] - _b["x"], o[2] - _b["z"]
            d = math.hypot(dx, dz)
            if d >= 4.5:
                continue
            a0 = math.atan2(dz, dx) if d > 0.3 else 0.0
            pose = None
            # en diagonale de préférence : les montées tout droit par les quatre côtés restent dégagées
            # (replanté plein est, le cerisier se trouvait sur la montée est, prise au turbo)
            for r in (7.5, 8.5, 9.5, 10.5, 11.5):
                for da in sorted((0, 0.25, -0.25, 0.5, -0.5, 0.8, -0.8, 1.2, -1.2),
                                 key=lambda da: (min(abs(math.sin(2 * (a0 + da))) < 0.7, 1), abs(da))):
                    x, z = _b["x"] + math.cos(a0 + da) * r, _b["z"] + math.sin(a0 + da) * r
                    if (hors_route(x, z) and loin_eau(x, z, 2) and not near_building(x, z, 1.5) and terrain_praticable(x, z, 1.0)
                            and not dans_spot(x, z, 1.0) and _loin_des_autres(x, z, 2.6, o)
                            and degagements.lire_champ(CHAMP, x, z) > DEGAGEMENT + RAYON_COLLIDER.get(k, 0.3) * 1.3 + 0.3):
                        pose = (x, z)
                        break
                if pose:
                    break
            if pose:
                _deplaces_sommets.append((_b["id"], k, round(o[0], 2), round(o[2], 2), round(pose[0], 2), round(pose[1], 2)))
                o[0], o[2] = round(pose[0], 2), round(pose[1], 2)
print("sommets dégagés :", _deplaces_sommets)

# piles de caisses : 6 caisses (base 3) ou 10 (base 4), regroupées par proximité
_piles = []
for o in out["crates"]:
    for g in _piles:
        if abs(g[0][0] - o[0]) < 4 and abs(g[0][2] - o[2]) < 4:
            g.append(o)
            break
    else:
        _piles.append([o])
for g in _piles:
    cx = sum(o[0] for o in g) / len(g)
    cz = sum(o[2] for o in g) / len(g)
    if max(haut(o[0], o[2]) for o in g) < 0.15:
        continue
    base = 4 if len(g) >= 10 else 3
    rad = base * 0.7 + 1
    for kk in range(1, 1500):
        a, d = kk * 2.4, 0.35 * kk ** 0.5 * 3
        x, z = cx + math.cos(a) * d, cz + math.sin(a) * d
        if (a_plat(x, z, rad) and hors_route(x, z) and loin_eau(x, z, 2) and not near_building(x, z, rad) and terrain_praticable(x, z, rad)
                and not dans_spot(x, z, rad) and all(math.hypot(x - rp[1], z - rp[3]) > rad + 6 for rp in out["respawns"])
                and free(x, z, rad) and all(o in g or (x - o[0]) ** 2 + (z - o[2]) ** 2 > (rad + 1.0) ** 2 for k in _SOLIDES_K for o in out[k])):
            break
    else:
        continue
    # même pyramide, posée à plat au nouvel endroit (même angle)
    dx, dz = x - cx, z - cz
    for o in g:
        o[0], o[2] = round(o[0] + dx, 2), round(o[2] + dz, 2)
        o[1] = round(0.53 + round((o[1] - min(q[1] for q in g)) / 1.07) * 1.07, 2)
    print(f"pile de caisses déplacée sur du plat : ({cx:.1f} ; {cz:.1f}) → ({x:.1f} ; {z:.1f})")

# ---------- sprint 6 (bords) : décor de master hors des zones retouchées (scripts/ancre.py) ----------
# Le tirage ci-dessus sert dans les zones où une route a bougé ; ailleurs, on reprend tel quel le décor de master
# 7d547bb, vérifié par les agents précédents (sommets dégagés, cerisiers replantés, trajets du pilote auto).
import ancre  # noqa: E402

ANCRE = ancre.charger()
if ANCRE:
    ZONE = ancre.Zone(ANCRE, ROUTES, GEN["ponts"], SIZE, PX)
    _xz = lambda o: (o[0], o[2])
    _ECARTS = {"oak": 2.6, "birch": 2.6, "cherry": 2.6, "platane": 2.6, "pine": 2.6, "oakAutumn": 2.6, "bushes": 1.3,
               "bushesAutumn": 1.3, "bushesSakura": 1.3, "lavender": 1.1, "flowers": 0.8, "poleLights": 8.0,
               "lanterns": 1.0, "bricks": 3.0, "crates": 3.0, "benches": 2.0}
    _SOMMETS = [(b["x"], b["z"]) for b in (REL or {}).get("buttes", []) if b.get("plat", 0) <= 2]

    def _valide(k):
        """les règles de pose, avec les routes d'aujourd'hui, pour un objet de master dans une zone retouchée"""
        if k == "lanterns":       # posées par bâtiment : gardée si le nouveau tirage en pose une au même endroit
            return lambda o: any(math.dist(_xz(o), _xz(q)) < 0.3 for q in out["lanterns"])
        if k == "poleLights":
            return lambda o: (not dans_spot(o[0], o[2], 0.3) and degagements.lire_champ(CHAMP, o[0], o[2]) >= DEGAGEMENT + 0.6
                              and not near_building(o[0], o[2], 1.5) and loin_eau(o[0], o[2], 1.5) and hors_route(o[0], o[2], False)
                              and all(math.hypot(o[0] - rp[1], o[2] - rp[3]) > SOLIDES[k] for rp in out["respawns"]))
        if k == "bricks":
            return None
        if k == "benches":        # bancs : posés par des règles fixes ; celui de master reste s'il n'est sur rien
            return lambda o: (hors_route(o[0], o[2], False) and not dans_spot(o[0], o[2], 0.3)
                              and all(math.hypot(o[0] - rp[1], o[2] - rp[3]) > SOLIDES[k] for rp in out["respawns"]))
        if k == "crates":         # une pile reste si chacune de ses caisses est encore sur du plat, hors route et hors spot
            return lambda o: (a_plat(o[0], o[2], 1.0) and hors_route(o[0], o[2]) and not near_building(o[0], o[2], 1.5)
                              and not dans_spot(o[0], o[2], 1.0) and loin_eau(o[0], o[2], 2)
                              and all(math.hypot(o[0] - rp[1], o[2] - rp[3]) > SOLIDES[k] + 2 for rp in out["respawns"]))
        petit = k == "flowers"
        return lambda o: ((degagements.lire_champ(CHAMP, o[0], o[2]) >= (0.8 if petit else besoin(k, o)))
                          and terrain_praticable(o[0], o[2], 0.2 if petit else 0.8) and hors_route(o[0], o[2], not petit)
                          and loin_eau(o[0], o[2], 2.0) and not near_building(o[0], o[2], 1.0 if petit else 2.5)
                          and not dans_spot(o[0], o[2], 0.3 if petit else 1.0)
                          and all(math.hypot(o[0] - rp[1], o[2] - rp[3]) > SOLIDES.get(k, 2.0) for rp in out["respawns"])
                          and (petit or k.startswith("bushes") or k == "lavender"
                               or all(math.hypot(o[0] - bx, o[2] - bz) >= 4.5 for bx, bz in _SOMMETS)))

    _bilan, _ajouts = {}, {}
    # piles de caisses : une pile de master qui gêne glisse au plus près (même pyramide, même angle), sinon elle part
    _ok_caisse = _valide("crates")
    _cm = [list(o) for o in ANCRE["placements"]["crates"]]
    _sol_c = {id(o): s_ for o, s_ in zip(_cm, ANCRE["sols"]["crates"])}
    _piles_m = ancre._groupes(_cm, _xz, 4.0)
    _autres = [o for k2 in ("oak", "birch", "cherry", "pine", "oakAutumn", "platane", "poleLights", "lanterns", "benches",
                            "fences", "bricks") for o in out[k2]]
    _caisses, _glisses = [], []
    for g in _piles_m:
        if all(not ZONE.dedans(o[0], o[2]) and abs(haut(o[0], o[2]) - _sol_c[id(o)]) <= 0.05 for o in g) or all(
                not ZONE.interdit(o[0], o[2]) and _ok_caisse(o) for o in g):
            _caisses += g
            continue
        cx, cz = sum(o[0] for o in g) / len(g), sum(o[2] for o in g) / len(g)
        for kk in range(0, 900):
            a, d = kk * 2.4, 0.35 * kk ** 0.5
            dx, dz = math.cos(a) * d, math.sin(a) * d
            if d > 12:
                break
            if all(not ZONE.interdit(o[0] + dx, o[2] + dz) and _ok_caisse([o[0] + dx, o[1], o[2] + dz]) for o in g) and all(
                    math.hypot(cx + dx - q[0], cz + dz - q[2]) > 4.0 for q in _autres + _caisses):
                break
        else:
            continue
        if d > 12:
            continue
        for o in g:
            o[0], o[2] = round(o[0] + dx, 2), round(o[2] + dz, 2)
        _caisses += g
        _glisses.append(((round(cx, 1), round(cz, 1)), round(d, 1)))
    _bilan["crates"] = (len(_caisses), len(ANCRE["placements"]["crates"]) - len(_caisses), 0)
    _ajouts["crates"] = []
    out["crates"] = _caisses
    print("piles de caisses de master déplacées (centre, distance) :", _glisses)
    # arbres, buissons et fleurs de master qui gênent : glissés au plus près (10 m au plus) là où les règles passent,
    # comme le fait plus haut le dégagement des trajets ; ceux qui ne trouvent pas de place sont remplacés
    _BASE = {k: [list(o) for o in v] for k, v in ANCRE["placements"].items()}
    _glis = {}
    for k in ("oak", "birch", "cherry", "platane", "pine", "oakAutumn", "bushes", "bushesAutumn", "bushesSakura", "lavender", "flowers"):
        ok_ = _valide(k)
        for o, s_ in zip(_BASE[k], ANCRE["sols"][k]):
            if not ZONE.dedans(o[0], o[2]) and abs(haut(o[0], o[2]) - s_) <= 0.05:
                continue
            if not ZONE.interdit(o[0], o[2]) and ok_(o):
                continue
            r_ = 2.0 if k in SOLIDES else 1.0
            voisins = [q for k2, v2 in _BASE.items() for q in v2 if q is not o]
            for i in range(1, 21):
                d = 0.5 * i
                n_ = max(8, int(d * 6))
                for j in range(n_):
                    a = j / n_ * math.tau
                    e = [round(o[0] + math.cos(a) * d, 2), o[1], round(o[2] + math.sin(a) * d, 2), *o[3:]]
                    if (not ZONE.interdit(e[0], e[2]) and ok_(e)
                            and all(math.hypot(e[0] - q[0], e[2] - q[2]) > r_ for q in voisins)):
                        o[0], o[2] = e[0], e[2]
                        _glis.setdefault(k, []).append(round(d, 1))
                        break
                else:
                    continue
                break
    print("ancre : objets de master glissés (m) :", _glis)
    for k, base in _BASE.items():
        if k == "crates":
            continue
        neufs = out[k]
        out[k], n_ret, n_aj = ancre.fusionner(base, ANCRE["sols"][k], neufs, ZONE, _xz, _ECARTS[k],
                                              haut=haut, groupe=4.0 if k in ("bricks", "crates") else 0.0, valide=_valide(k))
        _ajouts[k] = out[k][len(out[k]) - n_aj:]
        _bilan[k] = (len(base) - n_ret, n_ret, n_aj)
    # un nouvel objet ne se serre pas contre un objet solide repris de master (les deux tirages ne se voyaient pas)
    _SOL_K = ("oak", "birch", "cherry", "pine", "oakAutumn", "platane", "poleLights", "lanterns", "bricks", "crates")
    _repris = [o for k in _SOL_K for o in out[k] if not any(o is a for a in _ajouts[k])]
    for k, aj in _ajouts.items():
        r_ = 2.0 if k in _SOL_K else 1.0
        trop = [o for o in aj if any(math.dist(_xz(o), _xz(q)) < r_ for q in _repris)]
        out[k] = [o for o in out[k] if not any(o is t_ for t_ in trop)]
        _bilan[k] = (_bilan[k][0], _bilan[k][1], _bilan[k][2] - len(trop))
    print("ancre (repris de master, retirés, nouveaux) :", _bilan)

# tout ce qui est posé au sol monte avec le relief (les briques et les caisses sont sur du plat)
for k, v in out.items():
    if k in ("respawns", "tornado"):
        continue
    for o in v:
        o[1] = round(o[1] + haut(o[0], o[2]), 3)

os.makedirs(os.path.join(ROOT, "sources", "yani"), exist_ok=True)

# ---------- tour de la place (blender/bellecour.py) : rien ne pousse dans les maisons ni sur leur trottoir ----------
from rangees import RANGEES  # noqa: E402
for _k in ("platane", "cherry", "bushes", "flowers"):
    out[_k] = [o for o in out.get(_k, []) if not any(a - 1 <= o[0] <= c + 1 and b + 0.4 <= o[2] <= d + 1 for a, b, c, d in RANGEES)]

json.dump(out, open(os.path.join(ROOT, "sources", "yani", "placements.json"), "w"), separators=(",", ":"))
print({k: len(v) for k, v in out.items()})
