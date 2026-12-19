"""
Les deux terrains de jeu en voiture du sprint 3 : le Car-Foot (îlot des sports) et le circuit v2 (îlot du circuit).

Appelé par blender/decor.py, qui fournit sa classe Zone :

    racines += [terrains.carfoot(Zone)]                 # une zone « carfoot » de plus dans decor.glb
    terrains.circuit_v2(Z, GEN["circuit"], P, rz, hp)   # dans circuit() : pièces ajoutées à la zone « circuit »

Car-Foot (layout.json, clé carfoot) : une pelouse tondue en bandes, fermée par un muret de bois surmonté de
vitres, pans coupés aux angles ; une cage à chaque bout (bleue au nord, rouge au sud) ; deux entrées dans le
mur est ; des gradins à l'ouest ; quatre mâts de projecteurs ; un tableau des buts derrière la cage sud ; un
ballon de 2 m, seul objet mobile. Le jeu (sources/yani/CarFoot.js) ajoute les parois invisibles qui gardent le
ballon dedans, compte les buts et allume les projecteurs la nuit.

Circuit v2 (genere.json, circuit.stands et circuit.drs, calculés par scripts/reseau.py) : voie des stands et
son muret, bâtiment des stands à trois garages avec une terrasse de spectateurs sur le toit, emplacement de
l'arrêt, cinq feux de départ séparés (Circuit.js les allume un par un), chevrons de la zone DRS, murs de pneus
à l'extérieur des virages, tableau des temps, podium.

Repère : comme decor.py. Dans une zone, x = est, y = nord (−z du jeu), z = haut.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from lib import (LAYOUT, LUMINEUX, VERS_CAMERA, ajouter_couleurs, box, colorize, cyl, glow, image_plane, material,
                 new_object, put, sphere, texte, texte2, torus)

# cases 160 à 191 de la palette (plage « terrains »)
ajouter_couleurs(160, [
    ("gazon", "#58a84c"), ("gazonClair", "#66b757"), ("asphalteStand", "#525b72"), ("betonStand", "#e4e7ec"),
    ("betonStandOmbre", "#c3c9d4"), ("solStand", "#8b93a6"), ("orTrophee", "#e9b93f"),
])

CF = LAYOUT.get("carfoot")
VERRE = "verreStade"            # vitre translucide (sources/yani/CarFoot.js)
PROJECTEUR = "projecteurStade"  # lampes des mâts : éteintes le jour, blanches la nuit, éclair à chaque but
R = random.Random(23)


# ------------------------------------------------------------------ outils

def _plat(nom, polys, col=None, h=0.0, mat=None):
    """polygones posés à plat à la hauteur h (coordonnées locales de la zone), normale vers le haut"""
    bm = bmesh.new()
    for poly in polys:
        try:
            bm.faces.new([bm.verts.new((x, y, h)) for x, y in poly])
        except ValueError:
            pass
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    ob = new_object(nom, bm)
    colorize(ob, col, mat)
    return ob


def _quad_jeu(Z, x, z, tx, tz, a0, a1, b0, b1):
    """rectangle du jeu autour de (x, z) : de a0 à a1 le long de (tx, tz), de b0 à b1 vers la droite (-tz, tx)"""
    nx, nz = -tz, tx
    return [Z.loc(x + tx * a + nx * b, z + tz * a + nz * b)[:2] for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]


def _angle(tx, tz):
    """rotation autour de z (Blender) qui aligne l'axe X local sur la direction (tx, tz) du jeu"""
    return math.atan2(-tz, tx)


def _pneus(x, y, n=3, z=0.0, haut=None):
    """pile de n pneus ; haut = couleur du pneu du dessus (les murs de pneus sont peints)"""
    parts = []
    for k in range(n):
        col = haut if haut and k == n - 1 else "pneu"
        parts.append(torus("pneu", 0.36, 0.16, (x, y, z + 0.16 + k * 0.3), col, major=9, minor=4))
    return parts


# ------------------------------------------------------------------ Car-Foot

def ballon(r):
    """ballon de football : icosaèdre tronqué gonflé en sphère, pentagones noirs et hexagones blancs"""
    phi = (1 + 5 ** 0.5) / 2
    V = [Vector(v).normalized() for v in [(-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0), (0, -1, phi), (0, 1, phi),
                                          (0, -1, -phi), (0, 1, -phi), (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1)]]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]

    def tiers(i, j):
        return V[i] + (V[j] - V[i]) / 3

    def eventail(centre, tour_):
        """triangles autour d'un centre, chacun recoupé en quatre, tous ramenés sur la sphère"""
        tris = []
        n = len(tour_)
        for k in range(n):
            a, b, c = centre, tour_[k], tour_[(k + 1) % n]
            ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
            tris += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
        return tris

    blancs, noirs = [], []
    for a, b, c in F:
        tour_ = [tiers(a, b), tiers(b, a), tiers(b, c), tiers(c, b), tiers(c, a), tiers(a, c)]
        blancs += eventail(sum(tour_, Vector()) / 6, tour_)
    for i in range(12):
        voisins = sorted({j for f in F if i in f for j in f if j != i})
        axe = V[i]
        u = (V[voisins[0]] - axe * V[voisins[0]].dot(axe)).normalized()
        w = axe.cross(u)
        voisins.sort(key=lambda j: math.atan2(V[j].dot(w), V[j].dot(u)))
        noirs += eventail(axe, [tiers(i, j) for j in voisins])

    def maillage(nom, tris, col):
        bm = bmesh.new()
        for tri in tris:
            p = [v.normalized() * r for v in tri]
            if (p[1] - p[0]).cross(p[2] - p[0]).dot(p[0] + p[1] + p[2]) < 0:
                p.reverse()
            bm.faces.new([bm.verts.new(q) for q in p])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.normal_update()
        ob = new_object(nom, bm)
        colorize(ob, col)
        for poly in ob.data.polygons:
            poly.use_smooth = True
        return ob

    return [maillage("ballonBlanc", blancs, "blanc"), maillage("ballonNoir", noirs, "noir")]


def carfoot(Zone):
    Z = Zone("carfoot", CF["x"], CF["z"])
    DX, DY, K, HM = CF["demiX"], CF["demiZ"], CF["coin"], CF["mur"]
    B = CF["but"]
    DB = B["largeur"] / 2
    H_SOL, H_LIGNE = 0.03, 0.055

    # ---------- pelouse : huit bandes de tonte, pans coupés compris
    def demi(y):
        return DX if abs(y) <= DY - K else DX - (abs(y) - (DY - K))

    coupes = sorted({-DY, DY, -(DY - K), DY - K, *[y for y in range(-int(DY), int(DY) + 1, 4)]})
    bandes = {"gazon": [], "gazonClair": []}
    for y0, y1 in zip(coupes, coupes[1:]):
        col = "gazon" if int(((y0 + y1) / 2 + DY) // 4) % 2 == 0 else "gazonClair"
        bandes[col].append([(-demi(y0), y0), (demi(y0), y0), (demi(y1), y1), (-demi(y1), y1)])
    for col, polys in bandes.items():
        Z.plat.append(_plat("pelouse", polys, col, H_SOL))
    # le fond des cages, à l'extérieur de la ligne de but
    for s in (-1, 1):
        y0, y1 = sorted((s * DY, s * (DY + B["profondeur"])))
        Z.plat.append(_plat("fondCage", [[(-DB, y0), (DB, y0), (DB, y1), (-DB, y1)]], "gazon", H_SOL))

    # ---------- lignes blanches
    def octogone(d):
        c = d * (math.sqrt(2) - 1)
        a, b = DY - K - c, DX - K - c
        return [(DX - d, -a), (DX - d, a), (b, DY - d), (-b, DY - d), (-(DX - d), a), (-(DX - d), -a), (-b, -(DY - d)), (b, -(DY - d))]

    lignes = []
    e0, e1 = octogone(0.34), octogone(0.48)
    for k in range(8):
        j = (k + 1) % 8
        lignes.append([e0[k], e0[j], e1[j], e1[k]])
    lignes.append([(-(DX - 0.48), -0.07), (DX - 0.48, -0.07), (DX - 0.48, 0.07), (-(DX - 0.48), 0.07)])
    n = 40
    for k in range(n):
        a0, a1 = k / n * math.tau, (k + 1) / n * math.tau
        lignes.append([(math.cos(a0) * 3.0, math.sin(a0) * 3.0), (math.cos(a1) * 3.0, math.sin(a1) * 3.0),
                       (math.cos(a1) * 3.14, math.sin(a1) * 3.14), (math.cos(a0) * 3.14, math.sin(a0) * 3.14)])
    lignes.append([(math.cos(k / 10 * math.tau) * 0.28, math.sin(k / 10 * math.tau) * 0.28) for k in range(10)])
    for s in (-1, 1):
        ya, yb = s * (DY - 0.48), s * (DY - 5.2)
        lignes.append([(-5.6, min(ya, yb)), (-5.46, min(ya, yb)), (-5.46, max(ya, yb)), (-5.6, max(ya, yb))])
        lignes.append([(5.46, min(ya, yb)), (5.6, min(ya, yb)), (5.6, max(ya, yb)), (5.46, max(ya, yb))])
        y0, y1 = sorted((yb, yb + s * 0.14))
        lignes.append([(-5.6, y0), (5.6, y0), (5.6, y1), (-5.6, y1)])
        lignes.append([(math.cos(k / 8 * math.tau) * 0.2, s * (DY - 3.6) + math.sin(k / 8 * math.tau) * 0.2) for k in range(8)])
    Z.plat.append(_plat("lignes", lignes, "ligne", H_LIGNE))

    # ---------- parois : muret de bois, vitre, lisse
    vitres = []

    def paroi(a, b):
        (ax, ay), (bx, by) = a, b
        L = math.hypot(bx - ax, by - ay)
        mx, my = (ax + bx) / 2, (ay + by) / 2
        nx, ny = (by - ay) / L, -(bx - ax) / L
        if nx * mx + ny * my < 0:
            nx, ny = -nx, -ny
        rz = math.atan2(by - ay, bx - ax)
        cx, cy = mx + nx * 0.15, my + ny * 0.15
        Z.dur += [box("muret", (L, 0.3, 0.9), (cx, cy, 0.45), "bois", rot=(0, 0, rz)),
                  box("lisseBasse", (L + 0.04, 0.38, 0.07), (cx, cy, 0.93), "boisFonce", rot=(0, 0, rz)),
                  box("lisseHaute", (L + 0.04, 0.12, 0.08), (cx, cy, HM + 0.04), "sombre", rot=(0, 0, rz))]
        vitres.append(box("vitre", (L, 0.05, HM - 0.96), (cx, cy, 0.96 + (HM - 0.96) / 2), mat=VERRE, rot=(0, 0, rz)))
        # un montant à chaque bout et tous les 4 m environ
        pas = max(1, round(L / 4))
        for k in range(pas + 1):
            f = k / pas
            Z.dur.append(box("montant", (0.16, 0.16, HM + 0.1), (ax + (bx - ax) * f + nx * 0.15, ay + (by - ay) * f + ny * 0.15, (HM + 0.1) / 2),
                             "boisFonce", rot=(0, 0, rz)))
        Z.solide((L, 0.3, HM + 0.1), (cx, cy, (HM + 0.1) / 2), rz)

    # mur est, percé des deux entrées
    trous = sorted((-(e["z"] - CF["z"]) - e["largeur"] / 2, -(e["z"] - CF["z"]) + e["largeur"] / 2) for e in CF["entrees"])
    y = -(DY - K)
    for t0, t1 in trous:
        paroi((DX, y), (DX, t0))
        y = t1
        for yy in (t0, t1):
            # poteau d'entrée, coiffé de jaune : on le voit de loin
            Z.dur += [box("poteauEntree", (0.34, 0.34, 3.0), (DX + 0.15, yy, 1.5), "boisFonce", bevel=0.03),
                      box("coiffe", (0.44, 0.44, 0.24), (DX + 0.15, yy, 3.1), "jaune", bevel=0.04)]
            Z.tubes.append((0.22, 3.0, (DX + 0.15, yy, 1.5)))
        # seuil : une bande de terre battue plus claire sous l'entrée
        Z.plat.append(_plat("seuil", [[(DX - 0.2, t0), (DX + 0.9, t0), (DX + 0.9, t1), (DX - 0.2, t1)]], "sable", 0.02))
    paroi((DX, y), (DX, DY - K))
    paroi((-DX, -(DY - K)), (-DX, DY - K))
    for sx in (-1, 1):
        for sy in (-1, 1):
            paroi((sx * DX, sy * (DY - K)), (sx * (DX - K), sy * DY))
            paroi((sx * (DX - K), sy * DY), (sx * (DB + 0.14), sy * DY))
    Z.deco += vitres

    # ---------- cages : bleue au nord, rouge au sud
    hb, pb = B["hauteur"], B["profondeur"]
    for s, teinte in ((1, "cyan"), (-1, "rouge")):
        yl, yf = s * DY, s * (DY + pb)
        cage = []
        for sx in (-1, 1):
            cage += [cyl("poteau", 0.12, hb, (sx * DB, yl, hb / 2), "blanc", verts=10),
                     cyl("poteauFond", 0.07, hb, (sx * DB, yf, hb / 2), "blanc", verts=8),
                     cyl("barreCote", 0.07, pb, (sx * DB, (yl + yf) / 2, hb), "blanc", axis="Y", verts=8),
                     box("led", (0.07, 0.07, hb - 0.1), (sx * (DB - 0.15), yl - s * 0.02, hb / 2), mat=LUMINEUX[teinte])]
        cage += [cyl("transversale", 0.12, 2 * DB + 0.24, (0, yl, hb), "blanc", axis="X", verts=10),
                 cyl("barreFond", 0.07, 2 * DB + 0.14, (0, yf, hb), "blanc", axis="X", verts=8),
                 box("ledHaut", (2 * DB - 0.3, 0.07, 0.07), (0, yl - s * 0.02, hb - 0.16), mat=LUMINEUX[teinte])]
        # filet : des fils blancs sur le fond, les côtés et le dessus
        fil = 0.035
        nx_ = int(2 * DB / 0.7)
        for k in range(1, nx_):
            x = -DB + k * 2 * DB / nx_
            cage.append(box("fil", (fil, fil, hb), (x, yf, hb / 2), "blanc"))
            cage.append(box("fil", (fil, pb, fil), (x, (yl + yf) / 2, hb), "blanc"))
        for k in range(1, 5):
            z = k * hb / 5
            cage.append(box("fil", (2 * DB, fil, fil), (0, yf, z), "blanc"))
            for sx in (-1, 1):
                cage.append(box("fil", (fil, pb, fil), (sx * DB, (yl + yf) / 2, z), "blanc"))
        for k in range(1, 4):
            yy = yl + (yf - yl) * k / 4
            cage.append(box("fil", (2 * DB, fil, fil), (0, yy, hb), "blanc"))
            for sx in (-1, 1):
                cage.append(box("fil", (fil, fil, hb), (sx * DB, yy, hb / 2), "blanc"))
        Z.dur += cage
        Z.solide((2 * DB + 0.5, 0.2, hb + 0.2), (0, yf + s * 0.1, (hb + 0.2) / 2))
        Z.solide((2 * DB + 0.5, pb, 0.2), (0, (yl + yf) / 2, hb + 0.12))
        for sx in (-1, 1):
            Z.solide((0.22, pb, hb), (sx * (DB + 0.1), (yl + yf) / 2, hb / 2))
        Z.lum(0, s * (DY - 1.5), teinte, 7.0, 0.7)

    # ---------- gradins à l'ouest, derrière la vitre
    long_ = 2 * (DY - K) - 4
    for r in range(3):
        x = -(DX + 0.95 + r * 0.85)
        hz = 0.38 * (r + 1)
        Z.dur.append(box("gradin", (0.85, long_, hz), (x, 0, hz / 2), "pierre"))
        Z.dur.append(box("assise", (0.44, long_ - 0.3, 0.09), (x + 0.12, 0, hz + 0.045), ["bleu", "blanc", "rouge"][r]))
    xg = -(DX + 0.95 + 0.85)
    Z.solide((2.55, long_, 0.76), (xg, 0, 0.38))
    Z.solide((0.85, long_, 1.14), (xg - 0.85, 0, 0.57))
    # garde-corps derrière le dernier rang
    xr = -(DX + 0.95 + 2 * 0.85 + 0.5)
    for k in range(7):
        yy = -long_ / 2 + k * long_ / 6
        Z.dur.append(box("barreau", (0.07, 0.07, 2.0), (xr, yy, 1.0), "sombre"))
    Z.dur.append(box("mainCourante", (0.08, long_, 0.07), (xr, 0, 2.0), "sombre"))
    Z.dur.append(box("lisse", (0.05, long_, 0.05), (xr, 0, 1.55), "sombre"))

    # ---------- quatre mâts de projecteurs, dans les angles
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, yy = sx * (DX - 0.1), sy * (DY + 0.7)
            hmat = 7.4
            Z.dur += [cyl("mat", 0.13, hmat, (x, yy, hmat / 2), "gris", verts=8, r2=0.09),
                      box("embase", (0.5, 0.5, 0.3), (x, yy, 0.15), "pierreFonce", bevel=0.04)]
            tete = [box("rampe", (1.9, 0.26, 1.15), (0, 0, 0), "sombre", bevel=0.04),
                    box("visiere", (2.0, 0.5, 0.07), (0, -0.2, 0.62), "sombre")]
            for i in range(3):
                for j in range(2):
                    tete.append(glow("lampe", (0.5, 0.08, 0.44), ((i - 1) * 0.6, -0.15, (j - 0.5) * 0.52), PROJECTEUR))
            put(tete, (x, yy, hmat + 0.3), math.atan2(-x, yy))
            Z.dur += tete
            Z.tubes.append((0.2, hmat, (x, yy, hmat / 2)))
            Z.lum(x * 0.62, yy * 0.62, "blanc", 13.0, 0.95)
    Z.lum(0, 0, "blanc", 12.0, 0.6)

    # ---------- tableau des buts, derrière la cage sud, tourné vers le terrain (et vers la caméra)
    yt = -(DY + pb + 2.0)
    for sx in (-1, 1):
        Z.dur.append(box("poteauTableau", (0.26, 0.26, 4.4), (sx * 2.6, yt, 2.2), "gris", bevel=0.03))
        Z.tubes.append((0.2, 4.4, (sx * 2.6, yt, 2.2)))
    Z.dur += [box("cadre", (6.6, 0.3, 2.7), (0, yt, 5.45), "bleuNuit", bevel=0.06),
              box("fronton", (3.4, 0.24, 0.62), (0, yt, 7.05), "bleuNuit", bevel=0.05),
              texte("CARFOOT", "CAR-FOOT", 0.42, (0, yt + 0.14, 7.05), rot=(math.pi / 2, 0, math.pi), mat=LUMINEUX["or"], depth=0.06)]
    img = image_plane("imageScore__carfoot", 6.2, 2.3, (0, 0, 0))
    put([img], (0, yt + 0.17, 5.45), math.pi)
    Z.images.append(img)

    # ---------- panneau au bord du chemin, entre les deux entrées, et point « remettre le ballon »
    xp, yp = DX + 4.6, 0.0
    pan = [box("panneau", (2.3, 0.1, 1.0), (0, 0, 1.7), "bleuNuit", bevel=0.03),
           box("filet", (2.3, 0.12, 0.06), (0, 0, 1.17), "jaune"),
           cyl("poteauP", 0.05, 1.2, (-0.9, 0, 0.6), "metal", verts=6),
           cyl("poteauP", 0.05, 1.2, (0.9, 0, 0.6), "metal", verts=6)]
    for sy_, rot_ in ((-1, (math.pi / 2, 0, 0)), (1, (math.pi / 2, 0, math.pi))):
        pan.append(texte("CARFOOT", "CAR-FOOT", 0.36, (0, sy_ * 0.07, 1.84), rot=rot_, mat=LUMINEUX["blanc"], depth=0.04))
        pan += texte2("regle", "en voiture", "by car", 0.2, (0, sy_ * 0.07, 1.42), rot=rot_, mat=LUMINEUX["or"], depth=0.04)
    put(pan, (xp, yp, 0), VERS_CAMERA)
    Z.dur += pan
    Z.solide((2.3, 0.2, 2.2), (xp, yp, 1.1), VERS_CAMERA)
    Z.points.append(("Carfoot", (xp - 1.5, yp + 0.3, 0.4)))

    # ---------- le ballon, au centre
    rb = CF["ballon"]["rayon"]
    Z.mobiles.append(("ballon", ballon(rb), (0, 0, rb + 0.05), [("ball", (2 * rb, 2 * rb, 2 * rb), (0, 0, 0))], 0.3))

    racine = Z.build(34)
    for o in racine.children:
        if o.name.startswith("ballonPhysicalDynamic"):
            o["restitution"] = 0.8
            o["friction"] = 0.35
    return racine


# ------------------------------------------------------------------ circuit v2

def feux_de_depart(Z, P, rz, hp, ecart=0.62):
    """cinq feux séparés sous la poutre du portique : des cylindres qui traversent le panneau noir, visibles des
    pilotes qui arrivent comme de la caméra, de l'autre côté. Circuit.js leur donne leur matériau."""
    for k in range(5):
        feu = cyl(f"feuDepart{k}__circuit", 0.22, 0.56, (-0.1, (k - 2) * ecart, hp - 0.85), mat="feuDepart", axis="X", verts=14)
        put([feu], P, rz)
        Z.images.append(feu)


def voie_des_stands(Z, C):
    S = C["stands"]
    pts, w = [tuple(p) for p in S["pts"]], S["w"]
    n = len(pts)
    # ---- le goudron de la voie, un cran sous celui de la piste (qui le recouvre aux deux raccords)
    bord, milieu = [], []
    for i in range(n - 1):
        (ax, az), (bx, bz) = pts[i], pts[i + 1]
        (px, pz), (qx, qz) = pts[max(i - 1, 0)], pts[min(i + 2, n - 1)]

        def normale(x0, z0, x1, z1):
            l = math.hypot(x1 - x0, z1 - z0) or 1
            return -(z1 - z0) / l, (x1 - x0) / l

        na, nb = normale(px, pz, bx, bz), normale(ax, az, qx, qz)
        for d0, d1, liste in ((-w / 2, -w / 2 + 0.14, bord), (-w / 2 + 0.14, w / 2 - 0.14, milieu), (w / 2 - 0.14, w / 2, bord)):
            liste.append([Z.loc(ax + na[0] * d0, az + na[1] * d0)[:2], Z.loc(bx + nb[0] * d0, bz + nb[1] * d0)[:2],
                          Z.loc(bx + nb[0] * d1, bz + nb[1] * d1)[:2], Z.loc(ax + na[0] * d1, az + na[1] * d1)[:2]])
    Z.plat += [_plat("voieStands", milieu, "asphalteStand", 0.03), _plat("voieStandsBord", bord, "blanc", 0.03)]

    # ---- l'emplacement de l'arrêt : un cadre jaune devant le garage du milieu
    b = S["box"]
    lo, la, e = b["longueur"] / 2, b["largeur"] / 2, 0.16
    cadre = [_quad_jeu(Z, b["x"], b["z"], b["tx"], b["tz"], -lo, lo, -la, -la + e),
             _quad_jeu(Z, b["x"], b["z"], b["tx"], b["tz"], -lo, lo, la - e, la),
             _quad_jeu(Z, b["x"], b["z"], b["tx"], b["tz"], -lo, -lo + e, -la + e, la - e),
             _quad_jeu(Z, b["x"], b["z"], b["tx"], b["tz"], lo - e, lo, -la + e, la - e)]
    # hachures en travers, à l'avant : la ligne où le nez s'arrête
    for k in range(4):
        cadre.append(_quad_jeu(Z, b["x"], b["z"], b["tx"], b["tz"], lo - 0.75, lo - 0.3, -la + 0.4 + k * 0.62, -la + 0.4 + k * 0.62 + 0.3))
    Z.plat.append(_plat("cadreArret", cadre, "jaune", 0.045))

    # ---- repère du bâtiment : X le long de la piste, +Y vers la piste, −Y vers l'intérieur de la boucle
    g, G = S["garages"], S["garage"]
    gm = g[len(g) // 2]
    rz = _angle(gm["tx"], gm["tz"])
    O = Z.loc(gm["x"], gm["z"])
    pas = math.dist((g[0]["x"], g[0]["z"]), (g[1]["x"], g[1]["z"])) if len(g) > 1 else G["largeur"]
    L, PR, H = pas * len(g), G["profondeur"], G["hauteur"]

    def tourne(x, y):
        return O[0] + math.cos(rz) * x - math.sin(rz) * y, O[1] + math.sin(rz) * x + math.cos(rz) * y

    bat = [box("fond", (L, 0.2, H), (0, -PR / 2 + 0.1, H / 2), "betonStand"),
           box("sol", (L, PR, 0.05), (0, 0, 0.025), "solStand"),
           box("toit", (L + 0.5, PR + 0.5, 0.2), (0, 0, H + 0.1), "betonStandOmbre", bevel=0.03),
           box("bandeau", (L + 0.5, 0.14, 0.52), (0, PR / 2 + 0.2, H - 0.1), "bleuNuit", bevel=0.02)]
    bat += texte2("STANDS", "STANDS", "PITS", 0.34, (-L / 2 + 2.0, PR / 2 + 0.29, H - 0.1), mat=LUMINEUX["or"], depth=0.05,
                  rot=(math.pi / 2, 0, math.pi))
    for k in range(len(g) + 1):
        x = -L / 2 + k * pas
        bat.append(box("refend", (0.2, PR, H), (x, 0, H / 2), "betonStand"))
        cx, cy = tourne(x, 0)
        Z.solide((0.2, PR, H), (cx, cy, H / 2), rz)
    cx, cy = tourne(0, -PR / 2 + 0.1)
    Z.solide((L, 0.2, H), (cx, cy, H / 2), rz)
    couleurs = ["rouge", "jaune", "bleu"]
    for k in range(len(g)):
        x = -L / 2 + (k + 0.5) * pas
        col = couleurs[k % 3]
        # numéro du garage sur le bandeau, liseré de couleur autour de l'ouverture, rampe de lumière sous le toit
        bat += [texte("numero", str(k + 1), 0.4, (x, PR / 2 + 0.29, H - 0.1), mat=LUMINEUX["blanc"], depth=0.05, rot=(math.pi / 2, 0, math.pi)),
                box("lisere", (pas - 0.2, 0.08, 0.1), (x, PR / 2 + 0.05, H - 0.42), col),
                glow("rampe", (pas - 1.6, 0.5, 0.06), (x, 0.2, H - 0.04), "emissiveLanterne"),
                # au fond : établi, servante, pneus de rechange
                box("etabli", (2.2, 0.55, 0.85), (x - 1.4, -PR / 2 + 0.5, 0.425), "gris", bevel=0.02),
                box("plateau", (2.3, 0.62, 0.06), (x - 1.4, -PR / 2 + 0.5, 0.88), "boisClair"),
                box("servante", (0.7, 0.45, 0.8), (x + 0.5, -PR / 2 + 0.48, 0.48), col, bevel=0.03),
                box("servanteHaut", (0.74, 0.49, 0.05), (x + 0.5, -PR / 2 + 0.48, 0.9), "sombre")]
        bat += _pneus(x + 2.0, -PR / 2 + 0.75, 3) + _pneus(x + 2.0, -PR / 2 + 1.75, 2)
        lx, ly = tourne(x, PR / 2 + 1.0)
        Z.lum(lx, ly, "or", 6.5, 0.85)
    # ---- terrasse des spectateurs sur le toit : deux rangs de sièges tournés vers la ligne droite, garde-corps,
    # escalier au bout ouest (les spectateurs de l'ancienne tribune de l'herbe sont montés ici)
    zt = H + 0.2
    bat += [box("gradinToit", (L - 1.0, 1.0, 0.36), (0, -0.75, zt + 0.18), "pierre"),
            box("siegesBas", (L - 1.4, 0.44, 0.1), (0, 0.45, zt + 0.42), "rouge"),
            box("piedsBas", (L - 1.4, 0.12, 0.38), (0, 0.45, zt + 0.19), "gris"),
            box("siegesHaut", (L - 1.4, 0.44, 0.1), (0, -0.7, zt + 0.41 + 0.36), "bleu"),
            box("parapet", (L + 0.5, 0.12, 0.5), (0, -PR / 2 - 0.19, zt + 0.25), "betonStand")]
    for k in range(int(L // 2) + 1):
        x = -L / 2 + k * L / int(L // 2)
        bat.append(box("barreau", (0.06, 0.06, 0.95), (x, PR / 2 + 0.15, zt + 0.475), "sombre"))
    bat += [box("mainCourante", (L + 0.4, 0.07, 0.07), (0, PR / 2 + 0.15, zt + 0.95), "sombre"),
            box("lisse", (L + 0.4, 0.05, 0.05), (0, PR / 2 + 0.15, zt + 0.5), "sombre")]
    marches = 8
    for k in range(marches):
        hz = zt * (k + 1) / marches
        bat.append(box("marche", (1.1, PR / marches, hz), (-L / 2 - 0.8, PR / 2 - (k + 0.5) * PR / marches, hz / 2), "betonStandOmbre"))
    cx, cy = tourne(-L / 2 - 0.8, 0)
    Z.solide((1.1, PR, zt), (cx, cy, zt / 2), rz)
    # fanions au-dessus de la terrasse
    for k, x in enumerate((-L / 2 + 0.3, 0, L / 2 - 0.3)):
        bat += [cyl("hampe", 0.035, 2.2, (x, -PR / 2 - 0.1, zt + 1.1), "metal", verts=6),
                box("fanion", (0.9, 0.03, 0.5), (x + 0.48, -PR / 2 - 0.1, zt + 1.9), ["rouge", "jaune", "bleu"][k])]
    put(bat, (O[0], O[1], 0), rz)
    Z.dur += bat

    # ---- muret des stands, entre la piste et la voie : blocs rouges et blancs, coupé au pied du portique
    (e0, e1) = S["droite"]
    xm, zm = pts[0]
    murets = []
    i0 = C["depart"]
    (x0, z0), (tx, tz) = C["pts"][i0], C["tang"][i0]
    nx, nz = -tz, tx
    ecart_mur = C["w"] / 2 + 1.25
    s = e0 + 1.0
    k = 0
    while s < e1 - 1.0:
        # le pilier sud du portique est à 1,2 m après la ligne : pas de bloc à cet endroit
        if not (0.2 < s + 1.0 < 2.2 or 0.2 < s < 2.2):
            x, z = x0 + tx * (s + 1.0) + nx * ecart_mur, z0 + tz * (s + 1.0) + nz * ecart_mur
            P = Z.loc(x, z, 0.35)
            murets.append(box("blocStand", (1.96, 0.3, 0.7), P, "rouge" if k % 2 == 0 else "blanc", bevel=0.03, rot=(0, 0, _angle(tx, tz))))
            Z.solide((2.0, 0.3, 0.7), P, _angle(tx, tz))
        s += 2.0
        k += 1
    Z.dur += murets

    # ---- tableau des temps, au bout est du bâtiment, tourné vers la ligne droite
    xt, yt = L / 2 + 3.2, -0.2
    tab = []
    for sx in (-1, 1):
        tab.append(box("poteauTemps", (0.24, 0.24, 2.9), (xt + sx * 1.9, yt, 1.45), "gris", bevel=0.03))
    tab += [box("cadreTemps", (4.6, 0.28, 2.9), (xt, yt, 4.2), "nuit", bevel=0.06),
            box("frontonTemps", (2.6, 0.22, 0.5), (xt, yt, 5.85), "nuit", bevel=0.04)]
    tab += texte2("TEMPS", "TEMPS", "TIMES", 0.32, (xt, yt + 0.13, 5.85), rot=(math.pi / 2, 0, math.pi), mat=LUMINEUX["or"], depth=0.05)
    put(tab, (O[0], O[1], 0), rz)
    Z.dur += tab
    for sx in (-1, 1):
        cx, cy = tourne(xt + sx * 1.9, yt)
        Z.tubes.append((0.2, 2.9, (cx, cy, 1.45)))
    img = image_plane("imageTemps__circuit", 4.2, 2.5, (0, 0, 0))
    cx, cy = tourne(xt, yt + 0.16)
    put([img], (cx, cy, 4.2), rz + math.pi)
    Z.images.append(img)
    lx, ly = tourne(xt, yt + 1.5)
    Z.lum(lx, ly, "ecran", 5.0, 0.6)

    # ---- podium et coupe, au bout ouest
    xpod, ypod = -L / 2 - 3.6, -0.1
    pod = [box("marche1", (1.2, 1.1, 0.75), (xpod, ypod, 0.375), "blanc", bevel=0.03),
           box("marche2", (1.2, 1.1, 0.5), (xpod - 1.2, ypod, 0.25), "blanc", bevel=0.03),
           box("marche3", (1.2, 1.1, 0.32), (xpod + 1.2, ypod, 0.16), "blanc", bevel=0.03)]
    for txt, dx, hz in (("1", 0, 0.75), ("2", -1.2, 0.5), ("3", 1.2, 0.32)):
        pod.append(texte("rang", txt, 0.3, (xpod + dx, ypod + 0.56, hz * 0.55), rot=(math.pi / 2, 0, math.pi), col="bleuNuit", depth=0.03))
    # la coupe, posée sur la plus haute marche
    zc = 0.75
    pod += [cyl("socleCoupe", 0.16, 0.1, (xpod, ypod, zc + 0.05), "sombre", verts=10),
            cyl("piedCoupe", 0.045, 0.22, (xpod, ypod, zc + 0.21), "orTrophee", verts=8),
            cyl("coupe", 0.11, 0.3, (xpod, ypod, zc + 0.47), "orTrophee", verts=12, r2=0.24),
            torus("anse", 0.11, 0.022, (xpod - 0.24, ypod, zc + 0.47), "orTrophee", rot=(math.pi / 2, 0, 0), major=10, minor=5),
            torus("anse", 0.11, 0.022, (xpod + 0.24, ypod, zc + 0.47), "orTrophee", rot=(math.pi / 2, 0, 0), major=10, minor=5)]
    put(pod, (O[0], O[1], 0), rz)
    Z.dur += pod
    for dx, hz in ((0, 0.75), (-1.2, 0.5), (1.2, 0.32)):
        cx, cy = tourne(xpod + dx, ypod)
        Z.solide((1.2, 1.1, hz), (cx, cy, hz / 2), rz)


def zone_drs(Z, C):
    """chevrons cyan peints sur la piste, pointés dans le sens de la course, et un panneau DRS à l'entrée"""
    pts, tang, n, w = C["pts"], C["tang"], len(C["pts"]), C["w"]
    for zone in C.get("drs", []):
        polys = []
        i, k = zone["debut"], 0
        while i != zone["fin"]:
            if k % 3 == 0:
                (x, z), (tx, tz) = pts[i], tang[i]
                nx, nz = -tz, tx
                # un V : deux bras qui reculent du milieu vers les bords
                for s_ in (-1, 1):
                    polys.append([Z.loc(x + tx * a + nx * s_ * b, z + tz * a + nz * s_ * b)[:2]
                                  for a, b in ((1.1, 0.0), (1.7, 0.0), (0.5, w / 2 - 1.3), (-0.1, w / 2 - 1.3))])
            i = (i + 1) % n
            k += 1
        for i_, a in ((zone["debut"], -0.8), (zone["fin"], 0.6)):
            (x, z), (tx, tz) = pts[i_], tang[i_]
            polys.append(_quad_jeu(Z, x, z, tx, tz, a, a + 0.3, -(w / 2 - 0.5), w / 2 - 0.5))
        Z.plat.append(_plat("chevronsDrs", polys, None, 0.062, mat=LUMINEUX["cyan"]))
        # panneau à l'entrée de la zone, des deux côtés de la piste, tourné vers les pilotes qui arrivent
        (x, z), (tx, tz) = pts[zone["debut"]], tang[zone["debut"]]
        nx, nz = -tz, tx
        for s_ in (-1, 1):
            P = Z.loc(x + nx * s_ * (w / 2 + 1.7), z + nz * s_ * (w / 2 + 1.7))
            pan = [cyl("poteauDrs", 0.06, 2.3, (0, 0, 1.15), "metal", verts=6),
                   box("plaqueDrs", (0.1, 1.5, 0.75), (0, 0, 2.3), "nuit", bevel=0.03),
                   texte("DRS", "DRS", 0.44, (-0.07, 0, 2.3), rot=(math.pi / 2, 0, -math.pi / 2), mat=LUMINEUX["cyan"], depth=0.05),
                   texte("DRS2", "DRS", 0.44, (0.07, 0, 2.3), rot=(math.pi / 2, 0, math.pi / 2), mat=LUMINEUX["cyan"], depth=0.05)]
            put(pan, (P[0], P[1], 0), _angle(tx, tz))
            Z.dur += pan
            Z.tubes.append((0.12, 2.3, (P[0], P[1], 1.15)))
        (x, z) = pts[(zone["debut"] + (zone["fin"] - zone["debut"]) % n // 2) % n]
        lx, ly, _ = Z.loc(x, z)
        Z.lum(lx, ly, "cyan", 9.0, 0.6)


def murs_de_pneus(Z, C):
    """un mur continu de piles de pneus à l'extérieur de chaque virage, là où le bord est sur la terre ferme.
    Les piles isolées qu'on envoie valser sont des objets dégommables (sources/yani/degommables/terrains.json)."""
    pts, norms, n, w = C["pts"], C["norm"], len(C["pts"]), C["w"]
    virage = [abs(k) > 1 / 36 for k in C["courb"]]
    zone = [any(virage[(i + d) % n] for d in range(-5, 6)) for i in range(n)]
    i = 0
    total = 0
    while i < n:
        if not zone[i]:
            i += 1
            continue
        j = i
        while j < n and zone[j]:
            j += 1
        if j - i < 12:   # le bout d'un virage qui passe par l'origine du tracé : son mur est déjà posé de l'autre côté
            i = j
            continue
        k = max(range(i, j), key=lambda q: abs(C["courb"][q]))
        dehors = -1 if C["courb"][k] > 0 else 1   # virage à droite : l'extérieur est à gauche
        for q_ in range(max(i, k - 10), min(j, k + 11)):
            q = q_ % n
            if "sec" in C and not C["sec"][q][0 if dehors < 0 else 1]:
                continue
            x = pts[q][0] + norms[q][0] * dehors * (w / 2 + 3.4)
            z = pts[q][1] + norms[q][1] * dehors * (w / 2 + 3.4)
            P = Z.loc(x, z)
            haut = "rouge" if (q_ // 2) % 2 == 0 else "blanc"
            Z.dur += _pneus(P[0], P[1], 3, haut=haut)
            Z.tubes.append((0.52, 0.95, (P[0], P[1], 0.475)))
            total += 1
        i = j
    print(f"murs de pneus : {total} piles")


def circuit_v2(Z, C, P, rz, hp):
    feux_de_depart(Z, P, rz, hp)
    if "stands" in C:
        voie_des_stands(Z, C)
    zone_drs(Z, C)
    murs_de_pneus(Z, C)
