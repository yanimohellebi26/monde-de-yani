"""
Peint le terrain de l'île au format du moteur, à partir de blender/layout.json.

    python3 scripts/terrain.py

Écrit :
- static/terrain/terrain.png : 0,375 m par pixel (704×704 pour 264 m), R = dalles, G = herbe, B = profondeur d'eau
  (le sol descend à −1.5·B ; l'eau apparaît dès que B dépasse ~0.2) ;
- static/terrain/relief.png : même taille, R = hauteur du relief (255 = relief.hauteurMax de layout.json), G et B =
  pente vers l'est et vers le sud (128 = à plat, 1 et 255 = ∓ relief.penteMax) : le sol du jeu monte de R et
  s'éclaire selon G et B ;
- static/terrain/biomes.webp : 512×256, moitié gauche = couleur de l'herbe, moitié droite = couleur de la terre nue,
  toutes deux fondues d'un biome à l'autre ;
- static/terrain/terrain.glb : grille à mailles de 1,5 m (177×177) aux mêmes hauteurs, pour la physique ;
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
PX = int(round(SIZE / 0.375 / 16)) * 16     # même finesse qu'à 192 m (512 px), multiple de 16
HALF = SIZE / 2

# coordonnées monde de chaque pixel (ligne 0 = z = −SIZE/2, comme le lit le moteur)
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
# sprint 6 (bords) : rochers, blocs, palmiers et cyprès de master repris hors des zones où une route a bougé
# (scripts/ancre.py) ; le tirage de ce script ne sert que dans ces zones
import ancre  # noqa: E402

ANCRE = ancre.charger()
ZONE_ANCRE = ancre.Zone(ANCRE, ROUTES, C["ponts"], SIZE, PX) if ANCRE else None
CIRCUIT = reseau.circuit()

# ---------- routes ----------
# goudron (routes et circuit) : des maillages posés par blender/decor.py ; ici on enlève juste l'herbe dessous
goudron = ile.masque_routes(PX, [r for r in ROUTES if r["type"] == "route"], CIRCUIT, marge=1.0)
# circuit v2 : la voie des stands est goudronnée elle aussi, et le sol des garages est dallé (plus bas)
STANDS = reseau.stands()
if STANDS:
    goudron = np.maximum(goudron, ile.dessiner_traits(PX, [(STANDS["pts"], STANDS["w"] + 1.0)]))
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
# la place centrale : son sol (ocre, promenade pavée) est un maillage posé par blender/place.py, comme le
# goudron des routes ; ici on enlève seulement l'herbe dessous (plus bas, avec les clairières)
P_ = L["place"]
po = L["portal"]
slabs = np.maximum(slabs, (np.hypot(X - po["x"], Z - po["z"]) < 4).astype(float))
bo = L["bowling"]
piste_bowling = (np.abs(X - bo["x"]) < bo["w"] / 2 + 2.6) & (Z > bo["z0"] - 3) & (Z < bo["z1"] + 1.5)
slabs = np.maximum(slabs, piste_bowling.astype(float))
p = L["pool"]
# la plage dallée posée par decor.py dépasse le bassin de 3,4 m : ni herbe ni terre sous elle
deck = (np.abs(X - p["x"]) < p["w"] / 2 + 3.6) & (np.abs(Z - p["z"]) < p["d"] / 2 + 3.6)
slabs = np.maximum(slabs, deck.astype(float))
# la piscine elle-même : un creux rempli par l'eau du moteur
pool = (np.abs(X - p["x"]) < p["w"] / 2) & (np.abs(Z - p["z"]) < p["d"] / 2)
# Le sol du jeu est un maillage à mailles de 1,5 m : entre un sommet au fond et un sommet sur la berge, il
# monte en pente, et cette pente traversait le bassin le long des parois (une bande de terrain dans l'eau).
# On creuse donc 1,8 m plus large que le bassin : la pente passe sous la plage dallée, plus dans l'eau.
MARGE_CREUX = 1.8
creux = (np.abs(X - p["x"]) < p["w"] / 2 + MARGE_CREUX) & (np.abs(Z - p["z"]) < p["d"] / 2 + MARGE_CREUX)

# îlot du phare (blender/archipel.py) : esplanade dallée au bout de la route, parvis du labo, pied du phare
clair_ilot = np.zeros_like(slabs)
for _il in L.get("archipel", {}).get("ilots", []):
    if "esplanade" in _il:
        _e = _il["esplanade"]
        slabs = np.maximum(slabs, (np.hypot(X - _e["x"], Z - _e["z"]) < _e["r"]).astype(float))
    if "labo" in _il:
        _b = _il["labo"]
        m, lu, lv = rect_mask(_b["x"], _b["z"], _b["w"], _b["d"], _b["angle"], pad=1.3)
        slabs = np.maximum(slabs, m.astype(float))
        # allée de la porte à l'esplanade
        fore = (np.abs(lu) < 2.2) & (lv < -_b["d"] / 2) & (lv > -_b["d"] / 2 - 6)
        slabs = np.maximum(slabs, fore.astype(float))
    if "phare" in _il:
        _f = _il["phare"]
        clair_ilot = np.maximum(clair_ilot, (np.hypot(X - _f["x"], Z - _f["z"]) < 5.4).astype(float))

# Car-Foot (blender/terrains.py) : la pelouse du stade est un maillage, comme le sol de la place ; pas d'herbe
# dessous, ni sous les cages et les gradins de l'ouest
clair_stade = np.zeros_like(slabs)
_cf = L.get("carfoot")
if _cf:
    _b = _cf["but"]
    clair_stade = ((np.abs(X - _cf["x"]) < _cf["demiX"] + 0.9) & (np.abs(Z - _cf["z"]) < _cf["demiZ"] + 0.9)).astype(float)
    clair_stade = np.maximum(clair_stade, (np.abs(X - _cf["x"]) < _b["largeur"] / 2 + 0.8) & (np.abs(Z - _cf["z"]) < _cf["demiZ"] + _b["profondeur"] + 0.8))
    clair_stade = np.maximum(clair_stade, (X > _cf["x"] - _cf["demiX"] - 5.2) & (X < _cf["x"] - _cf["demiX"]) & (np.abs(Z - _cf["z"]) < _cf["demiZ"] - 2.5))
# garages du circuit : un sol dallé sous chaque garage et devant lui
if STANDS:
    _g = STANDS["garage"]
    for _q in STANDS["garages"]:
        _lu = (X - _q["x"]) * _q["tx"] + (Z - _q["z"]) * _q["tz"]
        _lv = -(X - _q["x"]) * _q["tz"] + (Z - _q["z"]) * _q["tx"]
        slabs = np.maximum(slabs, ((np.abs(_lu) < _g["largeur"] / 2 + 0.3) & (np.abs(_lv) < _g["profondeur"] / 2 + 0.5)).astype(float))

# piste ovale : pas d'herbe dessous (le revêtement est un modèle posé dessus)
cx0 = np.clip(X - t["x"], -t["straight"] / 2, t["straight"] / 2)
track_d = np.hypot(X - t["x"] - cx0, Z - t["z"])
track = np.abs(track_d - t["r"]) < t["w"] / 2 + 0.6
inside_track = track_d < t["r"] - t["w"] / 2


def blur(a, r):
    img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.GaussianBlur(r))).astype(float) / 255


# ---------- spots (layout.json, clé spots) : emprise = disques [x, z, r] et rectangles [x0, z0, x1, z1]
def emprise(formes, marge=0.0):
    m = np.zeros(X.shape, bool)
    for f in formes:
        if len(f) == 3:
            m |= np.hypot(X - f[0], Z - f[1]) < f[2] + marge
        else:
            m |= (X > f[0] - marge) & (X < f[2] + marge) & (Z > f[1] - marge) & (Z < f[3] + marge)
    return m


SPOTS = L.get("spots", {})
spots_nus = np.zeros(X.shape, bool)
spots_plats = np.zeros(X.shape, bool)
for _sp in SPOTS.values():
    if "emprise" not in _sp:
        continue
    _m = emprise(_sp["emprise"])
    spots_plats |= emprise(_sp["emprise"], 1.0)
    if _sp.get("sol") == "dalles":
        slabs = np.maximum(slabs, _m.astype(float))
    elif _sp.get("sol") == "nu":
        spots_nus |= _m

slabs = blur(slabs, 0.7)

# ---------- herbe ----------
G = C["herbe"] * (0.8 + 0.2 * noise(X, Z, 1.7))
G = G * (1 - ile.smooth(goudron, 0.2, 0.6))
G = G * (1 - ile.smooth(chemins, 0.25, 0.6))
G = G * (1 - ile.smooth(slabs, 0.2, 0.5))
G = G * (1 - track.astype(float))
G = G * (1 - piste_bowling.astype(float))
# clairières : l'herbe ne pousse pas à travers les dalles basses du décor (kiosques des projets,
# poteaux indicateurs, parvis du belvédère) ni sur la terre battue du bivouac
clair = np.zeros_like(G)
_a = L["affiches"]
for _p in _a["projets"]:
    _n = math.radians(_p["angle"])
    clair = np.maximum(clair, np.hypot(X - _p["x"], Z - _p["z"]) < 2.0)
    clair = np.maximum(clair, np.hypot(X - (_p["x"] + math.sin(_n) * 1.5), Z - (_p["z"] + math.cos(_n) * 1.5)) < 1.4)
for _pn in L.get("panneaux", []):
    clair = np.maximum(clair, np.hypot(X - _pn["x"], Z - _pn["z"]) < 0.9)
_ob = L["observatoire"]
clair = np.maximum(clair, np.hypot(X - _ob["x"], Z - (_ob["z"] - _ob["rive"] - 2.4)) < 3.3)
clair = np.maximum(clair, (np.abs(X - _ob["x"]) < 1.9) & (Z > _ob["z"] - _ob["rive"] - 2.4) & (Z < _ob["z"] - _ob["rive"] + 1.0))
clair = np.maximum(clair, (np.abs(X - P_["x"]) < P_["demiX"] + 0.6) & (np.abs(Z - P_["z"]) < P_["demiZ"] + 0.6))
from rangees import RANGEES  # noqa: E402
for _rx0, _rz0, _rx1, _rz1 in RANGEES:
    clair = np.maximum(clair, (X > _rx0 - 0.3) & (X < _rx1 + 0.3) & (Z > _rz0) & (Z < _rz1 + 0.3))
_bi = L["bivouac"]
clair = np.maximum(clair, np.hypot(X - _bi["x"], Z - _bi["z"]) < 3.1)
clair = np.maximum(clair, np.hypot(X - (_bi["x"] - 3.3), Z - (_bi["z"] + 3.1)) < 2.6)
G = G * (1 - clair.astype(float))
G = G * (1 - clair_ilot)
G = G * (1 - clair_stade)
G = G * (1 - spots_nus)
G = np.where(inside_track & ~deck, np.maximum(G, 0.85 * terre), G)
G = blur(G, 0.8)

Rch = slabs * terre * (1 - pool)
G = G * (1 - creux)
B = np.where(creux, 1.0, B)
B = blur(B, 0.6)
B = np.where(pool, 1.0, B)
R = np.hypot(X, Z)

img = np.zeros((PX, PX, 4), np.uint8)
img[..., 0] = np.clip(Rch * 255, 0, 255)
img[..., 1] = np.clip(G * 255, 0, 255)
img[..., 2] = np.clip(B * 255, 0, 255)
img[..., 3] = 255
os.makedirs(os.path.join(ROOT, "static", "terrain"), exist_ok=True)
Image.fromarray(img, "RGBA").save(os.path.join(ROOT, "static", "terrain", "terrain.png"))

# ---------- relief : collines, crêtes, falaises, dunes, à plat partout où quelque chose est posé ----------
# Sprint 4 : le relief est d'abord dessiné (la cible T : collines de fond, talus, buttes et leurs crêtes, dunes de
# la crique, bosses de la pinède), puis borné par une pente maximale (enveloppe de Lipschitz, ancrée à 0 sur
# tout ce qui reste à plat) : « pente » (praticable en voiture) partout, « penteFalaise » dans les secteurs en
# falaise des buttes, « pente » de la pinède sur son îlot. Les falaises reçoivent des rochers à collisions
# (genere.json, clé falaises, posés par blender/biomes.py).
REL = L.get("relief")
M_PX = SIZE / PX
relief = np.zeros(X.shape)
rochers_relief = []
rampes = []           # [x0, z0, x1, z1, largeur] : les montées des buttes, sans arbre ni rocher
zone_falaise = np.zeros(X.shape, bool)
if REL:
    from scipy import ndimage
    dd_ = C["d"]
    _ids_ilots = [i["id"] for i in L.get("archipel", {}).get("ilots", [])]
    PI = REL.get("pinede")
    ilot_vallonne = (C["ilots"] == _ids_ilots.index(PI["ilot"]) + 1) if PI and PI["ilot"] in _ids_ilots else np.zeros(X.shape, bool)
    a_plat = ~terre | (dd_ > -REL["rive"]) | ((C["ilots"] > 0) & ~ilot_vallonne) | spots_plats | creux | deck
    a_plat |= ile.masque_routes(PX, ROUTES, CIRCUIT, marge=2 * REL["marge"]) > 0.05
    for b, cx, cz in doors:
        m, lu, lv = rect_mask(cx, cz, b["w"], b["d"], b["angle"], pad=REL["marge"] + 0.5)
        a_plat |= m | ((np.abs(lu) < min(b["w"] / 2, 5) + 1) & (lv < -b["d"] / 2) & (lv > -b["d"] / 2 - 6))
    a_plat |= (np.abs(X - P_["x"]) < P_["demiX"] + REL["marge"]) & (np.abs(Z - P_["z"]) < P_["demiZ"] + REL["marge"])
    a_plat |= np.hypot(X - po["x"], Z - po["z"]) < 6.5
    for _f in (-2.4, 0, 2.4):
        # la clairière de l'ancien panneau du CV, au nord de la route, reste à plat
        a_plat |= np.hypot(X - (13 + math.cos(math.radians(-10.6)) * _f), Z - (-10.8 - math.sin(math.radians(-10.6)) * _f)) < 5.5
    for _p in _a["projets"]:
        a_plat |= np.hypot(X - _p["x"], Z - _p["z"]) < 4.6
    for _pn in L.get("panneaux", []):
        a_plat |= np.hypot(X - _pn["x"], Z - _pn["z"]) < 2.5
    _pe = L["peche"]
    a_plat |= (X > min(_pe["x0"], _pe["x1"]) - 3) & (X < max(_pe["x0"], _pe["x1"]) + 5) & (np.abs(Z - _pe["z"]) < 4)
    if PI and ilot_vallonne.any():
        # îlot de la pinède : le décor de blender/decor.py y est posé à y = 0 ; restent à plat le circuit et ses
        # abords (murs de pneus, projecteurs), la voie des stands, les garages, le podium et le tableau des temps,
        # le bowling, le bivouac et l'observatoire
        rec = PI["recul"]
        a_plat |= ilot_vallonne & (ile.masque_routes(PX, [], CIRCUIT, marge=2 * rec) > 0.05)
        if STANDS:
            a_plat |= ilot_vallonne & (ile.dessiner_traits(PX, [(STANDS["pts"], STANDS["w"] + 2 * rec)]) > 0.05)
            _gs = STANDS["garages"]
            _gm = _gs[len(_gs) // 2]
            for _d in range(-20, 21, 2):
                a_plat |= np.hypot(X - (_gm["x"] + _gm["tx"] * _d), Z - (_gm["z"] + _gm["tz"] * _d)) < 7.5
        a_plat |= (np.abs(X - bo["x"]) < bo["w"] / 2 + 5) & (Z > bo["z0"] - 6) & (Z < bo["z1"] + 5)
        _bi = L["bivouac"]
        a_plat |= np.hypot(X - _bi["x"], Z - _bi["z"]) < 9.5
        _ob = L["observatoire"]
        a_plat |= np.hypot(X - _ob["x"], Z - (_ob["z"] - _ob["rive"] - 2.4)) < 7.0
    loin = ndimage.distance_transform_edt(~a_plat) * M_PX

    # --- la cible : collines de fond, talus, buttes, dunes, pinède
    co = REL["collines"]
    bruit = ile._bruit(PX, co["graine"], co["taille"], X, Z)
    T = co["hauteur"] * smooth(loin, 0, co["portee"]) * (0.35 + 0.65 * smooth(bruit, -1.2, 1.2))
    ta = REL["talus"]
    T += (ta["hauteur"] * smooth(-dd_, ta["debut"], ta["crete"]) * (1 - smooth(-dd_, ta["crete"], ta["fin"]))
          * (0.55 + 0.45 * noise(X, Z, 0.8)) * smooth(loin, 0, REL["raccord"]))
    pente = np.full(X.shape, float(REL["pente"]))
    ANGLE = None

    def secteur(cx, cz, a0, a1, flou=18.0):
        """poids 1 dans le secteur angulaire [a0, a1] (degrés, 0 = nord, sens horaire) vu de (cx, cz)"""
        ang = np.degrees(np.arctan2(X - cx, -(Z - cz))) % 360
        larg = (a1 - a0) % 360
        dans = (ang - a0) % 360                              # 0..larg dans le secteur
        hors = np.minimum(np.abs(dans - larg / 2) - larg / 2, 360)   # distance angulaire au secteur (négatif dedans)
        return 1 - smooth(hors, -flou / 2, flou / 2)

    for bu in REL["buttes"]:
        rz_ = bu.get("rz", bu["r"])
        rr_ = np.hypot(X - bu["x"], (Z - bu["z"]) * bu["r"] / rz_)
        forme = bu["h"] * (1 - smooth(rr_, bu["plat"], bu["r"]))
        # crête : la butte s'allonge le long d'une ligne de points [x, z, hauteur], plus basse au bout
        prec = (bu["x"], bu["z"], bu["h"])
        for q in bu.get("crete", []):
            l_ = math.hypot(q[0] - prec[0], q[1] - prec[1])
            for k in range(1, int(l_) + 1):
                f_ = k / max(1, int(l_))
                hx, hz = prec[0] + (q[0] - prec[0]) * f_, prec[1] + (q[1] - prec[1]) * f_
                hh = prec[2] + (q[2] - prec[2]) * f_
                forme = np.maximum(forme, hh * (1 - smooth(np.hypot(X - hx, Z - hz), 0.5, bu.get("rCrete", bu["r"] * 0.75))))
            prec = q
        fa = bu.get("falaise")
        if fa:
            # falaise : dans le rayon dit (et le secteur [de, a] s'il est donné), la pente peut aller jusqu'à
            # penteFalaise ; le plateau (une table) garde sa hauteur jusqu'à 1,5 m du bord, puis tombe
            w_ = secteur(bu["x"], bu["z"], fa["de"], fa["a"]) if "de" in fa else np.ones(X.shape)
            table = bu["h"] * (1 - smooth(rr_, fa["rayon"] - 1.5, fa["rayon"] + 1.5))
            forme = forme * (1 - w_) + np.maximum(forme, table) * w_
            zf = (w_ > 0.5) & (rr_ < fa["rayon"] + 3)
            ra = bu.get("rampe")
            if ra:
                # rampe : une montée droite de « largeur » mètres, du bord du plateau jusqu'au premier endroit
                # gardé à plat dans sa direction (une route), bordée de talus raides (et de rochers, plus bas)
                a_ = math.radians(ra["angle"])
                ux_, uz_ = math.sin(a_), -math.cos(a_)
                debut = fa["rayon"] - 1.5
                fin = debut
                while fin < 60 and not ile.echantillon(a_plat, bu["x"] + ux_ * fin, bu["z"] + uz_ * fin):
                    fin += 0.25
                fin -= 0.4
                le_long = (X - bu["x"]) * ux_ + (Z - bu["z"]) * uz_
                travers = np.abs(-(X - bu["x"]) * uz_ + (Z - bu["z"]) * ux_)
                montee = bu["h"] * np.clip((fin - le_long) / (fin - debut), 0, 1)
                demi = ra["largeur"] / 2
                talus_ = np.maximum(0, montee - ra.get("talus", 1.3) * np.maximum(0, travers - demi))
                axe = (le_long > debut - 1) & (le_long < fin + 1)
                forme = np.where(axe & (le_long > debut), np.where(travers < demi, montee, np.maximum(forme, talus_)), forme)
                bande = axe & (travers < demi + bu["h"] / ra.get("talus", 1.3) + 1)
                pente = np.where(bande, float(REL["penteFalaise"]), pente)
                zf = (zf & ~(axe & (travers < demi + 0.4))) | (bande & (travers >= demi + 0.4))
                rampes.append([round(bu["x"] + ux_ * debut, 2), round(bu["z"] + uz_ * debut, 2),
                               round(bu["x"] + ux_ * fin, 2), round(bu["z"] + uz_ * fin, 2), ra["largeur"]])
                print(f"  rampe {bu['id']:10s} {fin - debut:.1f} m pour {bu['h']:.1f} m : pente {bu['h'] / (fin - debut):.2f} "
                      f"({math.degrees(math.atan(bu['h'] / (fin - debut))):.0f}°)")
            pente = np.where(zf, float(REL["penteFalaise"]), pente)
            zone_falaise |= zf
        if bu["plat"]:
            T = T * smooth(rr_, bu["plat"] + 1.0, bu["r"])
        T = np.maximum(T, forme)
    # accès : sur une butte sans rampe, un couloir sans arbre ni rocher le long du versant doux (angle, largeur)
    for bu in REL["buttes"]:
        ac = bu.get("acces")
        if ac:
            a_ = math.radians(ac["angle"])
            ux_, uz_ = math.sin(a_), -math.cos(a_)
            fin = 1.0
            while fin < 60 and not ile.echantillon(a_plat, bu["x"] + ux_ * fin, bu["z"] + uz_ * fin):
                fin += 0.25
            rampes.append([bu["x"], bu["z"], round(bu["x"] + ux_ * (fin + 2), 2), round(bu["z"] + uz_ * (fin + 2), 2), ac["largeur"]])
    DU = REL.get("dunes")
    if DU:
        poids_du = C["biomes"]["poids"][DU["biome"]] if C.get("biomes") else np.ones(X.shape)
        a_ = math.radians(DU["angle"])
        onde = 0.5 + 0.5 * np.sin((X * math.cos(a_) + Z * math.sin(a_)) / DU["longueur"] * math.tau + 2.2 * ile.ondulation(X, Z, 1.3))
        loin_mer = ndimage.distance_transform_edt(~C["mer"]) * M_PX      # les dunes viennent de la mer, pas des lagunes
        cote_ = smooth(loin_mer, REL["rive"] + 0.5, REL["rive"] + 5) * (1 - smooth(loin_mer, DU["eau"] - 6, DU["eau"]))
        zd = smooth(poids_du, 0.5, 0.8) * (C["ilots"] == 0) * (cote_ > 0.05)
        T = np.maximum(T, DU["amplitude"] * onde * cote_ * zd)
        pente = np.where(zd > 0.5, np.minimum(pente, DU["pente"]), pente)
    if PI:
        poids_pi = C["biomes"]["poids"]["pinede"] if C.get("biomes") else np.zeros(X.shape)
        zp = ilot_vallonne | ((poids_pi > 0.6) & (C["ilots"] == 0))
        bp = ile._bruit(PX, PI["graine"], PI["taille"], X, Z)
        T = np.where(zp, np.maximum(T, PI["hauteur"] * smooth(bp, -0.4, 1.4) * smooth(loin, 0, 6)), T)
        pente = np.where(zp, np.minimum(pente, PI["pente"]), pente)

    def dist_rampe(x, z, rp):
        ax, az, bx, bz = rp[:4]
        l2 = (bx - ax) ** 2 + (bz - az) ** 2 or 1e-9
        t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / l2))
        return math.hypot(x - ax - t * (bx - ax), z - az - t * (bz - az))

    # --- l'enveloppe : nulle sur le plat, jamais plus raide que « pente » (8 voisins, distances en mètres)
    def enveloppe(cible, pente_, plat, iterations=400):
        E = np.where(plat, 0.0, cible)
        H_, W_ = E.shape
        voisins = [(dy, dx, math.hypot(dy, dx) * M_PX) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
        S = np.pad(pente_, 1, mode="edge")
        for it in range(iterations):
            P = np.pad(E, 1, constant_values=np.inf)
            E1 = E
            for dy, dx, d in voisins:
                # la pente permise entre deux voisins est la plus forte des deux : le bord d'une rampe peut
                # tomber dans la falaise qui la longe sans que la falaise rabaisse la rampe
                E1 = np.minimum(E1, P[1 + dy:1 + dy + H_, 1 + dx:1 + dx + W_] + np.maximum(pente_, S[1 + dy:1 + dy + H_, 1 + dx:1 + dx + W_]) * d)
            if np.abs(E1 - E).max() < 1e-4:
                E = E1
                break
            E = E1
        return E, it

    E, n_it = enveloppe(T, pente, a_plat)
    if os.environ.get("RELIEF_DEBUG"):
        np.savez(os.environ["RELIEF_DEBUG"], T=T, pente=pente, a_plat=a_plat, E=E, terre=terre,
                 routes=ile.masque_routes(PX, ROUTES, CIRCUIT, marge=0) > 0.5)
    relief = np.minimum(ndimage.gaussian_filter(E, 0.6 / M_PX), E)
    relief = np.clip(relief, 0, REL["hauteurMax"])
    gz_, gx_ = np.gradient(relief, M_PX)
    pente_reelle = np.hypot(gx_, gz_)
    hors_falaise = ~ndimage.binary_dilation(zone_falaise, iterations=int(2 / M_PX))
    print(f"relief : jusqu'à {relief.max():.2f} m ({n_it} passes), pente maximale {pente_reelle[hors_falaise].max():.2f} "
          f"({math.degrees(math.atan(pente_reelle[hors_falaise].max())):.0f}°) hors falaises, "
          f"{pente_reelle.max():.2f} dans les falaises ; "
          f"{(relief > 0.15).sum() * M_PX ** 2 / max(1, (terre & (C['ilots'] == 0)).sum() * M_PX ** 2) * 100:.0f} % de l'île principale au-dessus de 15 cm")
    _ou = np.argwhere(hors_falaise & (pente_reelle > 0.6))
    if len(_ou):
        print("  pentes > 0,6 hors falaises :", len(_ou), "px, dont", [(round(float(X[i, j]), 1), round(float(Z[i, j]), 1), round(float(pente_reelle[i, j]), 2)) for i, j in _ou[::max(1, len(_ou) // 8)]])
    for bu in REL["buttes"]:
        print(f"  butte {bu['id']:10s} voulue {bu['h']:.1f} m, obtenue {float(ile.echantillon(relief, bu['x'], bu['z'])):.2f} m")
    rimg = np.zeros((PX, PX, 3), np.uint8)
    rimg[..., 0] = np.clip(np.round(relief / REL["hauteurMax"] * 255), 0, 255)
    rimg[..., 1] = np.clip(np.round(128 + gx_ / REL["penteMax"] * 127), 0, 255)
    rimg[..., 2] = np.clip(np.round(128 + gz_ / REL["penteMax"] * 127), 0, 255)
    Image.fromarray(rimg, "RGB").save(os.path.join(ROOT, "static", "terrain", "relief.png"))
    relief_q = rimg[..., 0].astype(float) / 255 * REL["hauteurMax"]      # ce que le jeu lira : la physique s'y cale

    # --- contrôle : le sol affiché (sommets tous les 1,5 m, relief lu en bilinéaire) ne doit pas percer les
    # routes, le circuit ni la place : majorant = plus haut des 4 sommets de chaque maille qui touche une chaussée
    _n = int(round(SIZE / 1.5))
    _v = np.linspace(-SIZE / 2, SIZE / 2, _n + 1)
    _VX, _VZ = np.meshgrid(_v, _v)
    _fu = np.clip((_VX / SIZE + 0.5) * PX - 0.5, 0, PX - 1.001)
    _fv = np.clip((_VZ / SIZE + 0.5) * PX - 0.5, 0, PX - 1.001)
    _i0, _j0 = _fv.astype(int), _fu.astype(int)
    _ta, _tb = _fv - _i0, _fu - _j0
    _hv = (relief_q[_i0, _j0] * (1 - _ta) * (1 - _tb) + relief_q[_i0, _j0 + 1] * (1 - _ta) * _tb
           + relief_q[_i0 + 1, _j0] * _ta * (1 - _tb) + relief_q[_i0 + 1, _j0 + 1] * _ta * _tb)
    _maille = np.maximum(np.maximum(_hv[:-1, :-1], _hv[:-1, 1:]), np.maximum(_hv[1:, :-1], _hv[1:, 1:]))
    _chaussee = (ile.masque_routes(PX, ROUTES, CIRCUIT, marge=0) > 0.3) & terre
    _chaussee |= (np.abs(X - P_["x"]) < P_["demiX"]) & (np.abs(Z - P_["z"]) < P_["demiZ"])
    _ci = np.clip(((Z / SIZE + 0.5) * _n).astype(int), 0, _n - 1)
    _cj = np.clip(((X / SIZE + 0.5) * _n).astype(int), 0, _n - 1)
    _perce = _chaussee & (_maille[_ci, _cj] > 0.04)
    print(f"  sol sous les chaussées : {_perce.sum()} px où une maille voisine dépasse 4 cm"
          + (f" (au pire {_maille[_ci, _cj][_perce].max():.2f} m vers {[(round(float(X[i, j])), round(float(Z[i, j]))) for i, j in np.argwhere(_perce)[::max(1, _perce.sum() // 6)]]})" if _perce.any() else ""))

    # --- rochers des falaises : le long de la bande raide, tous les ~2,4 m, du pied au rebord (+0,5 m : un parapet)
    # sprint 6 (bords) : chaque rocher tire sa taille de sa propre position (pixel), chaque butte a son tirage :
    # retoucher une route ne change plus les rochers des autres falaises
    def tirage_pixel(rr, cc, k=0):
        return np.random.default_rng([47, int(rr), int(cc), k])
    raides = np.argwhere(zone_falaise & (pente_reelle > 0.85) & terre)
    raides = raides[np.argsort(-pente_reelle[raides[:, 0], raides[:, 1]])]
    for rr, cc in raides:
        x, z = float(X[rr, cc]), float(Z[rr, cc])
        if any((x - o[1]) ** 2 + (z - o[2]) ** 2 < 2.3 ** 2 for o in rochers_relief):
            continue
        nx_, nz_ = gx_[rr, cc], gz_[rr, cc]
        l_ = math.hypot(nx_, nz_) or 1
        nx_, nz_ = nx_ / l_, nz_ / l_                          # vers le haut de la pente
        bas = min(float(ile.echantillon(relief_q, x - nx_ * 2.2, z - nz_ * 2.2)), float(ile.echantillon(relief_q, x, z))) - 0.35
        haut_ = float(ile.echantillon(relief_q, x + nx_ * 1.6, z + nz_ * 1.6)) + 0.5
        if haut_ - bas < 1.2:
            continue
        rnd_r = tirage_pixel(rr, cc)
        larg_, prof_ = float(rnd_r.uniform(2.3, 3.0)), float(rnd_r.uniform(1.6, 2.2))
        # le long d'une rampe, le rocher borde la montée sans y mordre (il fait parapet)
        if any(dist_rampe(x, z, rp) < rp[4] / 2 + prof_ * 0.5 for rp in rampes):
            continue
        rochers_relief.append(["falaise", round(x, 2), round(z, 2), round(bas, 2), round(haut_ - bas, 2),
                               round(larg_, 2), round(prof_, 2), round(math.atan2(nx_, nz_), 3), int(rnd_r.integers(0, 1000))])
    # affleurements : quelques blocs à demi enterrés sur le haut des buttes qui en demandent
    for bu in REL["buttes"]:
        n_ = bu.get("rochers", 0)
        essais = 0
        rnd_r = np.random.default_rng([47] + [ord(c_) for c_ in bu["id"]])
        while n_ > 0 and essais < 400:
            essais += 1
            a_ = float(rnd_r.uniform(0, math.tau))
            fa_ = bu.get("falaise")
            # sur le rebord, côté falaise : jamais sur le versant doux par où l'on monte
            if fa_ and "de" in fa_ and (math.degrees(a_) - fa_["de"]) % 360 > (fa_["a"] - fa_["de"]) % 360 - 15:
                continue
            if fa_ and "de" in fa_ and (math.degrees(a_) - fa_["de"]) % 360 < 15:
                continue
            d_ = float(rnd_r.uniform(fa_["rayon"] - 3.0, fa_["rayon"] - 1.0)) if fa_ else float(rnd_r.uniform(bu["plat"] + 1.5, bu["r"] * 0.8))
            x, z = bu["x"] + math.sin(a_) * d_, bu["z"] - math.cos(a_) * d_ * bu.get("rz", bu["r"]) / bu["r"]
            if ile.echantillon(a_plat, x, z) or ile.echantillon(pente_reelle, x, z) > 0.7:
                continue
            if any((x - o[1]) ** 2 + (z - o[2]) ** 2 < 4.5 ** 2 for o in rochers_relief):
                continue
            couloir = any(f[0] < x < f[2] and f[1] < z < f[3] for sp_ in SPOTS.values() for f in sp_.get("couloir", []))
            couloir = couloir or any(dist_rampe(x, z, rp) < rp[4] / 2 + 2.5 for rp in rampes)
            if couloir:
                continue
            t_ = float(rnd_r.uniform(1.1, 1.8))
            y_ = float(ile.echantillon(relief_q, x, z))
            rochers_relief.append(["bloc", round(x, 2), round(z, 2), round(y_ - 0.45 * t_, 2), round(1.25 * t_, 2),
                                   round(1.5 * t_, 2), round(1.3 * t_, 2), round(a_, 3), int(rnd_r.integers(0, 1000))])
            n_ -= 1
    if ANCRE:
        # dans une zone retouchée, un rocher de master reste si le sol n'a pas bougé sous lui ni à 1,5 m autour (sa pente)
        _base = [list(o) for o in ANCRE["falaises"]]
        _sol = {id(o): s_ for o, s_ in zip(_base, ANCRE["sols"]["falaises"])}
        _h = lambda x, z: float(ile.echantillon(relief_q, x, z))
        _hm = {id(o): _h(o[1], o[2]) for o in _base}

        def _rocher_ok(o):
            if abs(_hm[id(o)] - _sol[id(o)]) > 0.05 or ile.echantillon(routes_larges_ancre, o[1], o[2]) > 0.05:
                return False
            # la pente autour n'a pas changé : les quatre voisins à 1,5 m gardent le même écart au centre que chez master
            # (approché : le centre n'a pas bougé et aucun voisin n'est sur la zone « dure » ni sur la route)
            return all(ile.echantillon(routes_larges_ancre, o[1] + dx, o[2] + dz) < 0.05
                       for dx, dz in ((1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5)))
        routes_larges_ancre = ile.masque_routes(PX, ROUTES, CIRCUIT, marge=6.0)
        rochers_relief, _r, _n = ancre.fusionner(_base, ANCRE["sols"]["falaises"], rochers_relief,
                                                 ZONE_ANCRE, lambda o: (o[1], o[2]), 2.3, haut=_h, valide=_rocher_ok)
        print(f"ancre des rochers du relief : {len(rochers_relief) - _n} repris de master, {_r} retirés, {_n} nouveaux")
    print(f"rochers du relief : {sum(1 for o in rochers_relief if o[0] == 'falaise')} de falaise, "
          f"{sum(1 for o in rochers_relief if o[0] == 'bloc')} blocs")

    # contrôle : concepts/relief-apercu.png (gris = gardé à plat, du vert au rouge = hauteur, bleu = eau, noir = rochers)
    ap = np.zeros((PX, PX, 3))
    ap[...] = (70, 110, 190)
    ap[terre] = (150, 150, 150)
    libre_ = terre & ~a_plat
    t_ = np.clip(relief / 7.5, 0, 1)[..., None]
    ap[libre_] = (np.array([90, 170, 90]) * (1 - t_) + np.array([230, 80, 50]) * t_)[libre_]
    for lv in range(1, 9):
        ap[(np.abs(relief - lv) < 0.06) & libre_] = (255, 255, 255)
    ap_img = Image.fromarray(ap.astype(np.uint8))
    d_ap = ImageDraw.Draw(ap_img)
    for o in rochers_relief:
        u, v = (o[1] / SIZE + 0.5) * PX, (o[2] / SIZE + 0.5) * PX
        d_ap.ellipse((u - 2, v - 2, u + 2, v + 2), fill=(20, 20, 20))
    ap_img.save(os.path.join(ROOT, "concepts", "relief-apercu.png"))
else:
    relief_q = relief

# ---------- biomes : couleurs de l'herbe et de la terre nue ----------
BIO = C.get("biomes")
if BIO:
    # une prairie n'est pas d'un seul vert : nappes plus claires ou plus sombres, taches d'herbe sèche (scripts/bruit.mjs)
    import subprocess
    import tempfile
    BPX = 512
    with tempfile.TemporaryDirectory() as _tmp:
        _f = os.path.join(_tmp, "bruit.f32")
        subprocess.run(["node", os.path.join(ROOT, "scripts", "bruit.mjs"), str(BPX), str(SIZE), _f], check=True)
        nappes, taches, secs = np.fromfile(_f, np.float32).reshape(3, BPX, BPX).astype(float)

    def reduire(a, n=BPX):
        return np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").resize((n, n), Image.LANCZOS)).astype(float)
    b_herbe, b_sol = reduire(BIO["herbe"]), reduire(BIO["sol"])
    b_herbe = b_herbe * np.minimum(1 + 0.30 * nappes + 0.14 * taches, 1.05)[..., None]      # pas de vert pastel
    _sec = ile.smooth(secs, 0.10, 0.50)[..., None] * 0.60
    b_herbe = b_herbe * (1 - _sec) + (b_herbe * 0.55 + b_sol * 0.45) * _sec
    b_sol = b_sol * (1 + 0.12 * nappes + 0.08 * taches)[..., None]
    Image.fromarray(np.clip(np.concatenate([b_herbe, b_sol], axis=1), 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(ROOT, "static", "terrain", "biomes.webp"), quality=90, method=6)

# ---------- aperçu ----------
dirt = np.array([217, 178, 124])
grass = np.array([110, 165, 70])
stone = np.array([226, 220, 206])
shallow = np.array([95, 208, 196])
deep = np.array([22, 63, 120])
col = dirt[None, None, :] * np.ones((PX, PX, 1))
if BIO:
    col = BIO["sol"] * (1 - smooth(B, 0.0, 0.08))[..., None] + col * smooth(B, 0.0, 0.08)[..., None]
w = smooth(B, 0.18, 0.3)[..., None]
col = col * (1 - w) + (shallow * (1 - B[..., None]) + deep * B[..., None]) * w
col = col * (1 - Rch[..., None]) + stone * Rch[..., None]
col = col * (1 - G[..., None]) + (BIO["herbe"] if BIO else grass) * G[..., None]
if REL:
    # ombrage du relief (lumière du nord-ouest) pour le voir sur l'aperçu
    col = col * np.clip(1 + (gx_ + gz_) * 1.4, 0.55, 1.45)[..., None]
Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)).save(os.path.join(ROOT, "concepts", "terrain-apercu.png"))

# ---------- grille physique à mailles de 1,5 m (sources/Game/Terrain.js : subdivision = taille / 1,5) ----------
N = int(round(SIZE / 1.5)) + 1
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
        e = (
            relief_q[v0, u0] * (1 - fu) * (1 - fv)
            + relief_q[v0, u0 + 1] * fu * (1 - fv)
            + relief_q[v0 + 1, u0] * (1 - fu) * fv
            + relief_q[v0 + 1, u0 + 1] * fu * fv
        )
        heights[j, i] = -1.5 * b + e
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



def raccorder(pts):
    """les deux bouts d'un tronçon : s'ils touchent un pont, on ramène les derniers mètres sur l'axe du
    tablier et on finit pile sous son bord, dans sa direction (sinon le goudron arrive de travers et
    s'arrête avant les planches)"""
    for bout in (0, 1):
        seq = pts[::-1] if bout == 0 else pts
        ex, ez = seq[-1]
        proche = None
        for pt in C["ponts"]:
            for k, autre in (("a", "b"), ("b", "a")):
                d = math.hypot(ex - pt[k][0], ez - pt[k][1])
                if d < 4 and (proche is None or d < proche[0]):
                    proche = (d, pt[k], pt[autre])
        if proche is None:
            continue
        (px, pz), (ox, oz) = proche[1], proche[2]
        l = math.hypot(ox - px, oz - pz)
        ux, uz = (ox - px) / l, (oz - pz) / l          # axe du pont, vers son milieu
        # seuls les quatorze derniers mètres bougent (la route peut repasser près du pont plus loin)
        reste, i0 = 0.0, len(seq) - 1
        while i0 > 0 and reste < 14:
            reste += math.dist(seq[i0], seq[i0 - 1])
            i0 -= 1
        neuf = [tuple(q) for q in seq[:i0]]
        for x, z in seq[i0:]:
            t_ = (x - px) * ux + (z - pz) * uz          # négatif avant le pont
            if t_ > -0.5:
                continue
            n_ = -(x - px) * uz + (z - pz) * ux         # écart latéral à l'axe
            k = float(smooth(1 + t_ / 10.0, 0, 1))      # 0 à dix mètres du pont, 1 au bord
            neuf.append((round(x + uz * n_ * k, 3), round(z - ux * n_ * k, 3)))
        neuf.append((round(px, 3), round(pz, 3)))
        neuf.append((round(px + ux * 0.45, 3), round(pz + uz * 0.45, 3)))   # glissé sous les premières planches
        pts = neuf[::-1] if bout == 0 else neuf
    return pts


for t_r in troncons:
    t_r["pts"] = raccorder(t_r["pts"])

# rochers : au bord de l'eau (mer et lagunes), loin des routes, des ponts et des bâtiments
dd = C["d"]
pres_eau = (dd > -1.6) & (dd < 1.2) & (np.abs(X) < HALF - 8) & (np.abs(Z) < HALF - 8)
libre = ile.masque_routes(PX, ROUTES, CIRCUIT, marge=6.0) < 0.05
cand = np.argwhere(pres_eau & libre)
# sprint 6 (bords) : l'ordre des candidats ne dépend que de leur pixel (avant, un mélange de toute la liste : un
# rivage retouché quelque part changeait tous les rochers de l'île)
cand = cand[np.argsort((cand[:, 0] * 7919 + cand[:, 1] * 104729 + (cand[:, 0] * cand[:, 1]) % 9973) % 1000003, kind="stable")]
rochers = []
for rr, cc in cand:
    x, z = float(X[rr, cc]), float(Z[rr, cc])
    if any((x - b["cx"]) ** 2 + (z - b["cz"]) ** 2 < (max(b["w"], b["d"]) / 2 + 5) ** 2 for b in reseau.batiments()):
        continue
    if any((x - a) ** 2 + (z - b_) ** 2 < 9 ** 2 for a, b_, *_ in rochers):
        continue
    # sprint 6 (bords) : pas au bout d'un pont (les tabliers de blender/decor.py sont plus larges que w, et leurs
    # culées se posent sur la rive)
    if any(math.hypot(x - e_[0], z - e_[1]) < pt["w"] / 2 + 6 for pt in C["ponts"] for e_ in (pt["a"], pt["b"])):
        continue
    mer_ = C["mer"][rr, cc] or ile.echantillon(C["mer"], x + 3, z) or ile.echantillon(C["mer"], x, z + 3)
    rnd = np.random.default_rng([31, int(rr), int(cc)])
    taille = float(rnd.uniform(0.9, 1.8) if mer_ else rnd.uniform(0.6, 1.2))
    y = -1.5 * float(B[rr, cc])
    rochers.append((round(x, 2), round(z, 2), round(taille, 2), round(y, 3)))
    if len(rochers) >= 46:    # 34 avant l'archipel : il y a plus de rivage
        break
if ANCRE:
    # sur la rive, le sol du relief ne compte pas (le rocher est posé sur le fond) : seule la zone retouchée décide
    _base = [tuple(o) for o in ANCRE["rochers"]
             if not any(math.hypot(o[0] - e_[0], o[1] - e_[1]) < pt["w"] / 2 + 6 for pt in C["ponts"] for e_ in (pt["a"], pt["b"]))]
    rochers, _r, _n = ancre.fusionner(_base, None, rochers, ZONE_ANCRE, lambda o: (o[0], o[1]), 9.0,
                                      valide=lambda o: bool(ile.echantillon(libre, o[0], o[1])))
    print(f"ancre des rochers de rive : {len(rochers) - _n} repris de master, {len(ANCRE['rochers']) - len(rochers) + _n} retirés, {_n} nouveaux")

# ---------- arbres modelés dans Blender (blender/biomes.py) : palmiers et cyprès du biome « crique » ----------
# [x, z, hauteur du sol, rotation, taille]. Les palmiers préfèrent le sable près de l'eau, les cyprès l'intérieur.
def hauteur_relief(x, z):
    return float(ile.echantillon(relief_q, x, z))


def sol_physique(x, z):
    """hauteur du sol physique (grille de 1,5 m, bilinéaire) : relief et fond de l'eau compris"""
    fi, fj = (x - gx[0]) / (gx[1] - gx[0]), (z - gx[0]) / (gx[1] - gx[0])
    i, j = int(np.clip(fi, 0, N - 2)), int(np.clip(fj, 0, N - 2))
    u, v = fi - i, fj - j
    return float(heights[j, i] * (1 - u) * (1 - v) + heights[j, i + 1] * u * (1 - v) + heights[j + 1, i] * (1 - u) * v + heights[j + 1, i + 1] * u * v)


vegetation = {"palmiers": [], "cypres": []}
if BIO and "crique" in BIO["poids"]:
    rv = np.random.default_rng(57)
    poids_crique = BIO["poids"]["crique"]
    routes_larges = ile.masque_routes(PX, ROUTES, CIRCUIT, marge=5.0)
    interdits = []                       # disques (x, z, r) où rien ne se plante
    for _sp in SPOTS.values():
        for f in _sp.get("emprise", []):
            if len(f) == 3:
                interdits.append((f[0], f[1], f[2] + 1.5))
            else:
                for fx in np.arange(f[0], f[2] + 0.1, 3.0):
                    for fz in np.arange(f[1], f[3] + 0.1, 3.0):
                        interdits.append((fx, fz, 3.6))
    for bu in (REL or {}).get("buttes", []):
        if bu["plat"]:
            interdits.append((bu["x"], bu["z"], bu["plat"] + 2.5))
    for dx_ in (-10, -5, 0, 5, 10):
        interdits.append((t["x"] + dx_, t["z"], 13.5))
    for dx_ in (-7, 7):
        interdits.append((t["x"] + dx_, t["z"] - t["r"] - t["w"] / 2 - 2.6, 5.5))
    _cf = L.get("carfoot")               # mini-stade de l'agent terrains, s'il est là
    if _cf:
        for fz in np.arange(_cf["z"] - _cf["demiZ"] - 4, _cf["z"] + _cf["demiZ"] + 4.1, 4.0):
            interdits.append((_cf["x"], fz, _cf["demiX"] + 5))
    for _p in _a["projets"]:
        interdits.append((_p["x"], _p["z"], 5.0))
    # sprint 6 (bords) : sortie du virage au sud du pont de la boucle ouest (voir scripts/placements.py)
    interdits.append((-55.0, 3.5, 4.5))
    for x, z, t_, y in rochers:
        interdits.append((x, z, t_ * 1.5 + 1.2))
    for o in rochers_relief:
        interdits.append((o[1], o[2], max(o[5], o[6]) / 2 + 1.5))
    for pt in C["ponts"]:
        for f in (0, 0.5, 1):
            interdits.append((pt["a"][0] + (pt["b"][0] - pt["a"][0]) * f, pt["a"][1] + (pt["b"][1] - pt["a"][1]) * f, pt["w"] + 2))

    # sprint 4 : le collider (0,24 m d'un palmier, 0,3 m d'un cyprès, à l'échelle 1,25 au plus) reste à 2,5 m au
    # moins du bord de tout ce qui se roule (scripts/degagements.py, comme les arbres de placements.py)
    import degagements
    champ_trajets = degagements.champ(0.5, ponts=C["ponts"], stands=STANDS or False)

    def plantable(x, z, ecart, deja):
        if degagements.lire_champ(champ_trajets, x, z) < 2.5 + 0.4 + 0.25:
            return False
        if REL and (ile.echantillon(pente_reelle, x, z) > 0.55 or ile.echantillon(zone_falaise, x, z)):
            return False
        if REL and any(dist_rampe(x, z, rp) < rp[4] / 2 + 2.0 for rp in rampes):
            return False
        if ile.echantillon(poids_crique, x, z) < 0.6 or ile.echantillon(routes_larges, x, z) > 0.05:
            return False
        if any((x - a) ** 2 + (z - b_) ** 2 < r ** 2 for a, b_, r in interdits):
            return False
        if any((x - b["cx"]) ** 2 + (z - b["cz"]) ** 2 < (max(b["w"], b["d"]) / 2 + 4.5) ** 2 for b in reseau.batiments()):
            return False
        return all((x - o[0]) ** 2 + (z - o[1]) ** 2 > ecart ** 2 for o in deja)

    tous = []
    for nom, combien, ecart, pres, taille in (("palmiers", 22, 6.5, True, (0.85, 1.2)), ("cypres", 14, 4.5, False, (0.8, 1.25))):
        for _ in range(60000):
            if len(vegetation[nom]) >= combien:
                break
            x, z = float(rv.uniform(-HALF + 8, HALF - 8)), float(rv.uniform(-HALF + 8, HALF - 8))
            d_ = float(ile.echantillon(dd, x, z))
            if (pres and not -10.5 < d_ < -2.4) or (not pres and d_ > -6.5):
                continue
            if not plantable(x, z, ecart, tous):
                continue
            o = [round(x, 2), round(z, 2), round(sol_physique(x, z), 3), round(float(rv.uniform(0, math.tau)), 2),
                 round(float(rv.uniform(*taille)), 2)]
            vegetation[nom].append(o)
            tous.append(o)
    if ANCRE:
        for nom in vegetation:
            vegetation[nom], _r, _n = ancre.fusionner([list(o) for o in ANCRE["vegetation"][nom]], ANCRE["sols"][nom], vegetation[nom],
                                                      ZONE_ANCRE, lambda o: (o[0], o[1]), 4.5,
                                                      haut=(lambda x, z: float(ile.echantillon(relief_q, x, z))) if REL else None,
                                                      valide=lambda o: plantable(o[0], o[1], 0, []))
            print(f"ancre des {nom} : {len(vegetation[nom]) - _n} repris de master, {_r} retirés, {_n} nouveaux")

# ---------- sprint 4 : panneaux d'entrée de biome, là où une route passe d'un biome à l'autre ----------
# [x, z, y, tx, tz, biome d'avant, biome d'après] : (tx, tz) = sens de la route ; la face qui regarde ceux qui
# arrivent du biome d'avant porte le nom du biome d'après, et inversement (blender/biomes.py, panneaux()).
panneaux_biomes = []
if BIO:
    import degagements
    if "champ_trajets" not in globals():
        champ_trajets = degagements.champ(0.5, ponts=C["ponts"], stands=STANDS or False)
    _ids = BIO["ids"]
    _dom = np.argmax(np.stack([BIO["poids"][i] for i in _ids]), axis=0)
    _bats = reseau.batiments()

    _refus = {}

    def _poteau_ok(x, z):
        def non(r):
            _refus[r] = _refus.get(r, 0) + 1
            return False
        if degagements.lire_champ(champ_trajets, x, z) < 2.5 + 0.35:
            return non("trajet")
        if ile.echantillon(C["d"], x, z) > -2.5:
            return non("eau")
        if ile.echantillon(spots_plats, x, z):
            return non("spot")
        if REL and (ile.echantillon(pente_reelle, x, z) > 0.25 or ile.echantillon(zone_falaise, x, z)):
            return non("pente")
        if any((x - o[1]) ** 2 + (z - o[2]) ** 2 < (max(o[5], o[6]) / 2 + 1.5) ** 2 for o in rochers_relief):
            return non("rocher")
        if any(abs(x - b["cx"]) < b["w"] / 2 + 2 and abs(z - b["cz"]) < b["d"] / 2 + 2 for b in _bats):
            return non("batiment")
        if not all((x - v[0]) ** 2 + (z - v[1]) ** 2 > 3.0 ** 2 for liste in vegetation.values() for v in liste):
            return non("arbre")
        return True

    for route in ROUTES:
        if route["type"] != "route":
            continue
        pts = reseau.le_long(route["pts"], 1.0)
        bio_pt = [int(_dom[min(PX - 1, int((z / SIZE + 0.5) * PX)), min(PX - 1, int((x / SIZE + 0.5) * PX))]) for x, z, _, _ in pts]
        k = 1
        while k < len(pts) - 8:
            # un changement qui dure : 8 m dans le nouveau biome, 8 m avant dans l'ancien
            if bio_pt[k] != bio_pt[k - 1] and len(set(bio_pt[k:k + 8])) == 1 and len(set(bio_pt[max(0, k - 8):k])) == 1:
                avant, apres = _ids[bio_pt[k - 1]], _ids[bio_pt[k]]
                pose = None
                _refus.clear()
                for glisse in sorted(range(-20, 21, 2), key=abs):
                    j = min(len(pts) - 1, max(0, k + glisse))
                    x, z, tx, tz = pts[j]
                    for cote, recul in ((1, 3.9), (-1, 3.9), (1, 5.5), (-1, 5.5), (1, 7.5), (-1, 7.5)):
                        off = route["w"] / 2 + recul
                        cx, cz = x - tz * off * cote, z + tx * off * cote
                        # deux poteaux à ±0,95 m le long de la normale à la route
                        if all(_poteau_ok(cx - tz * e * cote, cz + tx * e * cote) for e in (-0.95, 0, 0.95)):
                            pose = (cx, cz, tx, tz)
                            break
                    if pose:
                        break
                deja = any(math.hypot(p_[0] - (pose or (1e9,))[0], p_[1] - (pose or (0, 1e9))[1]) < 25 and {p_[5], p_[6]} == {avant, apres}
                           for p_ in panneaux_biomes)
                if pose and not deja:
                    cx, cz, tx, tz = pose
                    panneaux_biomes.append([round(cx, 2), round(cz, 2), round(float(ile.echantillon(relief_q, cx, cz)), 3),
                                            round(tx, 4), round(tz, 4), avant, apres])
                elif not pose:
                    print(f"  panneau {avant} → {apres} sur {route['id']} : pas de place vers ({pts[k][0]:.0f} ; {pts[k][1]:.0f}) {_refus}")
                k += 8
            k += 1
    print("panneaux d'entrée de biome :", len(panneaux_biomes), [(p_[5] + ">" + p_[6], round(p_[0]), round(p_[1])) for p_ in panneaux_biomes])

# ---------- route musicale : les dalles en travers de la route, devant un bâtiment ----------
dalles = []
RM = L.get("routeMusicale")
if RM:
    route = next(r for r in ROUTES if r["id"] == RM["route"])
    bat = next(b for b in reseau.batiments() if b["id"] == RM["batiment"])
    pts_r = route["pts"]
    s_r = [0.0]
    for (ax, az), (bx, bz) in zip(pts_r, pts_r[1:]):
        s_r.append(s_r[-1] + math.hypot(bx - ax, bz - az))
    i0 = min(range(len(pts_r)), key=lambda i: (pts_r[i][0] - bat["porte"][0]) ** 2 + (pts_r[i][1] - bat["porte"][1]) ** 2)

    def sur_route(s_):
        i = max(1, min(len(pts_r) - 1, int(np.searchsorted(s_r, s_))))
        f = (s_ - s_r[i - 1]) / max(1e-6, s_r[i] - s_r[i - 1])
        (ax, az), (bx, bz) = pts_r[i - 1], pts_r[i]
        l = math.hypot(bx - ax, bz - az) or 1
        return ax + (bx - ax) * f, az + (bz - az) * f, (bx - ax) / l, (bz - az) / l

    n_d = RM["dalles"]
    for k in range(n_d):
        x, z, tx, tz = sur_route(s_r[i0] + (k - (n_d - 1) / 2) * RM["pas"])
        dalles.append([round(x, 3), round(z, 3), round(tx, 4), round(tz, 4)])

# pour chaque point du circuit : le bord gauche (-norm) et le bord droit (+norm), à 3 m de la piste,
# sont-ils sur la terre ferme ? decor.py ne pose pas de piles de pneus dans l'eau.
cote_sec = []
for (x, z), (nx, nz) in zip(CIRCUIT["pts"], CIRCUIT["norm"]):
    off = CIRCUIT["w"] / 2 + 3.2
    cote_sec.append([bool(ile.echantillon(C["d"], x + s_ * nx * off, z + s_ * nz * off) < -1.0) for s_ in (-1, 1)])
circuit_genere = {k: CIRCUIT[k] for k in ("pts", "norm", "tang", "courb", "s", "w", "longueur", "depart")}
circuit_genere["sec"] = cote_sec
# circuit v2 : voie des stands et zones DRS (scripts/reseau.py), pour Blender, Circuit.js et la carte
if STANDS:
    circuit_genere["stands"] = STANDS
circuit_genere["drs"] = reseau.drs()
sols_spots = {}
_pas = float(gx[1] - gx[0])
for _id, _sp in SPOTS.items():
    _bu = next((b for b in (REL or {}).get("buttes", []) if b["id"] == _sp.get("butte")), None)
    _r = max(_bu["r"], _bu.get("rz", 0)) + 1 if _bu else 0
    _xs, _zs = [_sp["x"] - _r, _sp["x"] + _r], [_sp["z"] - _r, _sp["z"] + _r]
    for _f in _sp.get("emprise", []):
        _xs += [_f[0] - _f[2], _f[0] + _f[2]] if len(_f) == 3 else [_f[0], _f[2]]
        _zs += [_f[1] - _f[2], _f[1] + _f[2]] if len(_f) == 3 else [_f[1], _f[3]]
    _i0, _i1 = int((min(_xs) - 3 - gx[0]) / _pas), int((max(_xs) + 3 - gx[0]) / _pas) + 1
    _j0, _j1 = int((min(_zs) - 3 - gx[0]) / _pas), int((max(_zs) + 3 - gx[0]) / _pas) + 1
    sols_spots[_id] = {"x0": round(float(gx[_i0]), 3), "z0": round(float(gx[_j0]), 3), "pas": _pas,
                       "h": [[round(float(heights[j, i]), 2) for i in range(_i0, _i1 + 1)] for j in range(_j0, _j1 + 1)]}

genere = {
    "_doc": "Écrit par scripts/terrain.py à partir de layout.json : ne pas modifier à la main.",
    "routes": troncons,
    "circuit": circuit_genere,
    "ponts": C["ponts"],
    "rochers": rochers,
    # sprint 3, biomes : arbres modelés dans Blender, dalles de la route musicale ([x, z, tangente x, tangente z],
    # largeur = celle de la route), hauteur des buttes à plateau
    "vegetation": vegetation,
    "dalles": {"largeur": next((r["w"] for r in ROUTES if RM and r["id"] == RM["route"]), 6), "pts": dalles},
    "buttes": {bu["id"]: round(hauteur_relief(bu["x"], bu["z"]), 3) for bu in (REL or {}).get("buttes", [])},
    # sprint 4 : rochers des falaises et des affleurements, [genre, x, z, y du pied, hauteur, largeur, profondeur,
    # lacet (vers le haut de la pente, rad), graine] ; blender/biomes.py les modèle, avec une boîte de collision
    "falaises": rochers_relief,
    # sprint 4 : panneaux d'entrée de biome [x, z, y, tx, tz, biome d'avant, biome d'après]
    "panneauxBiomes": panneaux_biomes,
    # sprint 4 : montées des buttes en falaise [x0, z0, x1, z1, largeur] (placements.py n'y plante rien)
    "rampes": rampes,
    # le sol physique autour de chaque spot (morceau de la grille de 1,5 m) : blender/biomes.py y pose ses objets
    "sols": sols_spots,
}
json.dump(genere, open(os.path.join(ROOT, "blender", "genere.json"), "w"), separators=(",", ":"))
print("genere.json :", len(troncons), "tronçons,", len(C["ponts"]), "ponts,", len(rochers), "rochers,",
      len(vegetation["palmiers"]), "palmiers,", len(vegetation["cypres"]), "cyprès,", len(dalles), "dalles ; buttes", genere["buttes"])
