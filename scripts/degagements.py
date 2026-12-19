"""
Contrôle des abords des trajets : arbres, buissons et lampadaires trop près de là où l'on roule.

    python3 scripts/degagements.py [--json fichier] [--detail]

Lit sources/yani/placements.json, blender/genere.json (palmiers, cyprès) et blender/layout.json. Pour chaque
trajet (routes, chemins, allées des portes, parvis, ponts, place, circuit et voie des stands, abords du stade
Car-Foot, piste et piscine), compte les obstacles dont le bord du collider est à moins de MARGE mètres du bord
de la chaussée (distance négative : l'obstacle est sur la chaussée). Les buissons n'ont pas de collider : ils
sont comptés à part, avec le rayon de leur feuillage.

Les rayons de collider viennent de RAYONS (mêmes valeurs que sources/Game/World/Trees.js, PoleLights.js et
blender/biomes.py) : changer l'un sans l'autre fausse le contrôle.
"""
import json
import math
import os
import sys

import numpy as np

import reseau

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
MARGE = 2.5

# rayon du collider (m) à l'échelle 1, multiplié par l'échelle de l'objet quand `echelle` est vrai
RAYONS = {
    "oak": (0.2, True), "platane": (0.2, True), "oakAutumn": (0.2, True), "cherry": (0.22, True),
    "birch": (0.13, True), "pine": (0.18, True),
    "poleLights": (0.28, False),
    "palmiers": (0.24, True), "cypres": (0.3, True),
}
# rayon du feuillage des buissons (pas de collider) à l'échelle 1
BUISSONS = {"bushes": 0.9, "bushesAutumn": 0.9, "bushesSakura": 0.9, "lavender": 0.6}
FAMILLE = {"poleLights": "lampadaires", **{k: "buissons" for k in BUISSONS}}


# colliders d'avant le sprint 4 (option --avant) : 0,15 m pour tous les arbres du moteur, quelle que soit leur
# échelle, 0,5 m (le feuillage) pour les cyprès, une boîte de 0,2 m de demi-côté pour les lampadaires
AVANT = {k: (0.15, False) for k in ("oak", "platane", "oakAutumn", "cherry", "birch", "pine")}
AVANT.update({"poleLights": (0.2, False), "palmiers": (0.24, True), "cypres": (0.5, True)})
if "--avant" in sys.argv:
    RAYONS = AVANT


def dist_segment(x, z, a, b):
    """distance au segment [a, b] ; x et z peuvent être des tableaux numpy"""
    (ax, az), (bx, bz) = a, b
    dx, dz = bx - ax, bz - az
    t = np.clip(((x - ax) * dx + (z - az) * dz) / ((dx * dx + dz * dz) or 1), 0.0, 1.0)
    return np.hypot(x - ax - t * dx, z - az - t * dz)


def dist_polyligne(x, z, pts, ferme=False):
    seq = list(pts) + ([pts[0]] if ferme else [])
    d = None
    for a, b in zip(seq, seq[1:]):
        e = dist_segment(x, z, a, b)
        d = e if d is None else np.minimum(d, e)
    return d


def dist_rectangle(x, z, cx, cz, demiX, demiZ):
    """distance signée au bord d'un rectangle aligné (négative dedans)"""
    dx, dz = np.abs(x - cx) - demiX, np.abs(z - cz) - demiZ
    dehors = np.hypot(np.maximum(dx, 0), np.maximum(dz, 0))
    return np.where((dx > 0) | (dz > 0), dehors, np.maximum(dx, dz))


def trajets(ponts=None, stands=None):
    """liste de (nom, famille, fonction distance au bord : négatif = sur la chaussée ; x, z scalaires ou tableaux)"""
    out = []
    for r in reseau.routes():
        fam = {"route": "routes", "chemin": "chemins", "allee": "portes"}[r["type"]]
        out.append((r["id"], fam, (lambda pts, w, f: lambda x, z: dist_polyligne(x, z, pts, f) - w / 2)(r["pts"], r["w"], r["ferme"])))
    # parvis : 6 m devant chaque porte, sur la largeur de la façade (au plus 10 m)
    for b in reseau.batiments():
        (px, pz), (ux, uz), (vx, vz) = b["porte"], b["u"], b["v"]
        demi = min(b["w"] / 2, 5)

        def parvis(x, z, px=px, pz=pz, ux=ux, uz=uz, vx=vx, vz=vz, demi=demi):
            lu = (x - px) * ux + (z - pz) * uz
            lv = -((x - px) * vx + (z - pz) * vz)          # positif devant la porte
            # rectangle |lu| < demi, 0 < lv < 6 (le bâtiment derrière compte comme obstacle à part)
            return dist_rectangle(lu, lv, 0.0, 3.0, demi, 3.0)
        out.append((f"parvis-{b['id']}", "portes", parvis))
    # ponts (avec 6 m d'approche de chaque côté)
    if ponts is None or stands is None:
        gen = json.load(open(os.path.join(ROOT, "blender", "genere.json")))
        ponts = gen["ponts"] if ponts is None else ponts
        stands = gen["circuit"].get("stands") if stands is None else stands
    for pt in ponts:
        (ax, az), (bx, bz) = pt["a"], pt["b"]
        l = math.hypot(bx - ax, bz - az) or 1
        ux, uz = (bx - ax) / l, (bz - az) / l
        a, b = (ax - ux * 6, az - uz * 6), (bx + ux * 6, bz + uz * 6)
        out.append((pt["id"], "ponts", (lambda a, b, w: lambda x, z: dist_segment(x, z, a, b) - w / 2)(a, b, pt["w"])))
    # place centrale (toute la surface pavée, promenade comprise)
    P = L["place"]
    out.append(("place", "place", lambda x, z: dist_rectangle(x, z, P["x"], P["z"], P["demiX"], P["demiZ"])))
    # circuit et voie des stands
    C = reseau.circuit()
    out.append(("circuit", "circuit", lambda x, z: dist_polyligne(x, z, C["pts"], True) - C["w"] / 2))
    st = stands
    if st:
        out.append(("stands", "circuit", lambda x, z: dist_polyligne(x, z, st["pts"]) - st["w"] / 2))
    # Car-Foot : les deux entrées est et le dégagement devant elles (8 m), plus le terrain lui-même
    CF = L.get("carfoot")
    if CF:
        for e in CF["entrees"]:
            x0 = CF["x"] + CF["demiX"]
            a, b = (x0 - 3, e["z"]), (x0 + 8, e["z"])
            out.append((f"carfoot-{e['z']}", "stade", (lambda a, b, w: lambda x, z: dist_segment(x, z, a, b) - w / 2)(a, b, e["largeur"])))
        out.append(("carfoot-terrain", "stade", lambda x, z: dist_rectangle(x, z, CF["x"], CF["z"], CF["demiX"], CF["demiZ"])))
    # piste d'athlétisme (anneau) autour de la piscine
    t = L["track"]

    def piste(x, z):
        cx = np.clip(x - t["x"], -t["straight"] / 2, t["straight"] / 2)
        return np.abs(np.hypot(x - t["x"] - cx, z - t["z"]) - t["r"]) - t["w"] / 2
    out.append(("piste", "stade", piste))
    return out


def champ(pas=0.5, familles=None, ponts=None, stands=None):
    """distance (m) au bord du trajet le plus proche, sur une grille de « pas » mètres couvrant le monde :
    renvoie (D, x0, pas) ; D[j, i] est la distance au point (x0 + i·pas, x0 + j·pas), négative sur un trajet"""
    n = int(round(L["worldSize"] / pas)) + 1
    x0 = -L["worldSize"] / 2
    g = x0 + np.arange(n) * pas
    X, Z = np.meshgrid(g, g)
    D = np.full(X.shape, 1e9)
    for nom, fam, f in trajets(ponts, stands):
        if familles and fam not in familles:
            continue
        D = np.minimum(D, f(X, Z))
    return D, x0, pas


def lire_champ(C, x, z):
    D, x0, pas = C
    i = int(np.clip(round((x - x0) / pas), 0, D.shape[1] - 1))
    j = int(np.clip(round((z - x0) / pas), 0, D.shape[0] - 1))
    return float(D[j, i])


def obstacles():
    P = json.load(open(os.path.join(ROOT, "sources", "yani", "placements.json")))
    gen = json.load(open(os.path.join(ROOT, "blender", "genere.json")))
    out = []
    for k, (r, ech) in RAYONS.items():
        if k in ("palmiers", "cypres"):
            for o in gen.get("vegetation", {}).get(k, []):
                out.append((k, o[0], o[1], r * (o[4] if ech else 1)))
        else:
            for o in P.get(k, []):
                out.append((k, o[0], o[2], r * (o[4] if ech else 1)))
    for k, r in BUISSONS.items():
        for o in P.get(k, []):
            out.append((k, o[0], o[2], r * o[4]))
    return out


def mesurer(marge=MARGE):
    T = trajets()
    O = obstacles()
    res = {}
    proches = []
    for nom, fam, d in T:
        lignes = {"arbres": 0, "buissons": 0, "lampadaires": 0}
        for k, x, z, r in O:
            # préfiltre grossier : les trajets font au plus ~200 m, mais d() coûte ; on le calcule quand même
            e = float(d(x, z)) - r
            if e < marge:
                f = FAMILLE.get(k, "arbres")
                lignes[f] += 1
                proches.append((nom, fam, k, round(x, 2), round(z, 2), round(e, 2)))
        res[nom] = {"famille": fam, **lignes}
    return res, proches


if __name__ == "__main__":
    res, proches = mesurer()
    total = {"arbres": 0, "buissons": 0, "lampadaires": 0}
    par_famille = {}
    for nom, v in res.items():
        for k in total:
            total[k] += v[k]
            par_famille.setdefault(v["famille"], {"arbres": 0, "buissons": 0, "lampadaires": 0})[k] += v[k]
    # un obstacle proche de deux trajets compte deux fois dans les lignes, une fois ici
    uniques = {}
    for nom, fam, k, x, z, e in proches:
        cle = (k, x, z)
        uniques[cle] = min(e, uniques.get(cle, 99))
    print(f"obstacles à moins de {MARGE} m du bord d'un trajet (collider ; buissons : feuillage)")
    for fam, v in sorted(par_famille.items()):
        print(f"  {fam:12s} arbres {v['arbres']:3d}  buissons {v['buissons']:3d}  lampadaires {v['lampadaires']:3d}")
    u = {"arbres": 0, "buissons": 0, "lampadaires": 0}
    sur = {"arbres": 0, "buissons": 0, "lampadaires": 0}
    for (k, x, z), e in uniques.items():
        u[FAMILLE.get(k, "arbres")] += 1
        if e < 0:
            sur[FAMILLE.get(k, "arbres")] += 1
    print(f"  objets distincts : {u} ; dont sur la chaussée ou dedans : {sur}")
    if "--detail" in sys.argv:
        for p in sorted(proches, key=lambda p: p[5]):
            print("   ", p)
    if "--json" in sys.argv:
        f = sys.argv[sys.argv.index("--json") + 1]
        json.dump({"marge": MARGE, "trajets": res, "uniques": u, "dessus": sur,
                   "proches": proches}, open(f, "w"), ensure_ascii=False, indent=1)
