"""
Le tour de la place centrale, façon place Bellecour : trois rangées de maisons lyonnaises, une statue équestre
sur son piédestal, des lampadaires à globes, une balustrade fleurie et deux bandes de pierre dans l'axe de l'arche.

    blender -b --factory-startup -P blender/bellecour.py      → static/yani/bellecour.glb, léger, tourne en local

Séparé de decor.py (le sol, le paddock, le kiosque et le panneau du CV restent dans place.py) : on peut le refaire
sans régénérer tout le décor. Les cotes des façades et de la statue sont relevées sur deux planches de travail
(correctifs/captures-place-9/ref) : facades.png, 262 px pour une maison ; statue.png, 665 px de haut.

Chaque face est écrite une par une (classe Fab) : on ne pose que ce qui se voit, et chaque rangée sort en deux
maillages, le bas (toujours visible, avec les collisions) et « refHaut » (étages et toit), que le jeu cache quand
la rangée passe entre la caméra et le joueur (Batiments.js).
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import (IDX, ROOT, langues, merge, put, collider, ecrire_lumieres, empty, export, lumiere, material, materiau_repli, reset,  # noqa: E402
                 tris, tube, write_palette)
import enseignes as EN  # noqa: E402
import palette_bellecour  # noqa: E402,F401
import palette_place  # noqa: E402,F401
import palette_placelabo  # noqa: E402,F401

LAYOUT = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
VITRE, VITRE_B, LAMPE = "emissiveVitre", "emissiveVitreB", "emissiveLanterne"


class Fab:
    """des faces rangées par matériau, dans un repère local (T) qu'on déplace d'une maison à l'autre"""

    def __init__(self):
        self.faces = []
        self.T = lambda x, y, z: (x, y, z)

    def poly(self, pts, col, uv=None):
        self.faces.append(([self.T(*p) for p in pts], col, uv))

    def bx(self, x0, x1, y0, y1, z0, z1, col, f="flrt"):
        """boîte dont on n'écrit que les faces f(ront, -y) b(ack) l(eft) r(ight) t(op) u(nder)"""
        p = {
            "f": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            "b": [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
            "l": [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
            "r": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
            "t": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            "u": [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)],
        }
        for c in f:
            self.poly(p[c], col)

    def verre(self, x0, x1, y, z0, z1, mat=VITRE, dos=False):
        q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
        if dos:
            q, uv = q[::-1], uv[::-1]
        self.poly(q, mat, uv)

    def objet(self, nom):
        bm = bmesh.new()
        couche = bm.loops.layers.uv.new("UVMap")
        mats = []
        for pts, col, uv in self.faces:
            m = "yani" if col in IDX else col
            if m not in mats:
                mats.append(m)
            f = bm.faces.new([bm.verts.new(p) for p in pts])
            f.material_index = mats.index(m)
            if col in IDX:
                i = IDX[col]
                u = (((i % 128) + 0.5) / 128, 0.125 if i >= 128 else 0.5)
                for lp in f.loops:
                    lp[couche].uv = u
            else:
                for lp, c in zip(f.loops, uv or [(0.5, 0.5)] * len(pts)):
                    lp[couche].uv = c
        me = bpy.data.meshes.new(nom)
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(material(m))
        ob = bpy.data.objects.new(nom, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def repere(x, y, rz):
    c, s = math.cos(rz), math.sin(rz)
    return lambda a, b, h: (x + a * c - b * s, y + a * s + b * c, h)


def racine(nom, gx, gz, objets, cols=(), tubes=(), rayon=12, **props):
    """même contrat que decor.Zone : une racine, un maillage fixe avec ses collisions, le reste en décor"""
    root = empty(nom, (gx, -gz, 0), **props)
    for size, loc, rz in cols:
        collider(objets[0], size, loc, (0, 0, rz))
    for r, h, loc in tubes:
        tube(objets[0], r, h, loc)
    objets.append(empty(f"refZoneFrustum__{nom}", (0, 0, 3), (rayon,) * 3))
    for o in objets:
        o.parent = root
        o.matrix_parent_inverse.identity()
    print(f"{nom:12s} {sum(tris(o) for o in objets if o.type == 'MESH'):6d} triangles")
    return root


# ------------------------------------------------------------------ les maisons

PIERRE, PIERRE_OMBRE = "marbre2", "marbreVeine"
RDC = 2.25          # hauteur du rez-de-chaussée, bandeau compris (173 px de la planche)
CORNICHE = 0.32
TOIT = 1.25
VOLET = "bleuPierre"

# crépi, étages, couleur de la devanture, toile du store (deux couleurs = rayures), porte à droite
MAISONS = {
    "ocre": ("or", 2, "briqueFonce", ("rouge2", "blanc"), True),
    "rose": ("saumon", 3, "olive", ("creme", None), True),
    "creme": ("creme", 2, "ardoise", ("toileParasol", "blanc"), True),
    "terre": ("terreCuite", 3, "briqueFonce", ("veloRouge", None), True),
    "sable": ("sable", 2, "boisFonce", ("vertFonteClair", "blanc"), True),
    "pierre": ("pierreDoree", 3, "vertFonte", ("vertFonte", None), True),
}
ALIAS = {"rouge2": "veloRouge"}


def fenetre(F, x, y, z, w, h, allumee, volets=True, dos=False):
    """fenêtre haute : vitre, croisée, linteau et appui de pierre, garde-corps, deux volets persiennés"""
    a, b = x - w / 2, x + w / 2
    if dos:         # façade arrière : l'essentiel seulement
        F.verre(a, b, y + 0.01, z, z + h, VITRE if allumee else VITRE_B, dos=True)
        F.bx(a - 0.07, b + 0.07, y, y + 0.05, z + h, z + h + 0.13, PIERRE, "bu")
        F.bx(a - 0.07, b + 0.07, y, y + 0.08, z - 0.09, z, PIERRE, "bt")
        return
    F.verre(a, b, y - 0.012, z, z + h, VITRE if allumee else VITRE_B)
    for u in (a, x - 0.018, b - 0.036):                 # montants
        F.bx(u, u + 0.036, y - 0.04, y, z, z + h, "blanc", "flr")
    for v in (0.36, 0.7, 0.97):                          # traverses
        F.bx(a, b, y - 0.035, y, z + h * v - 0.014, z + h * v + 0.018, "blanc", "ftu")
    F.bx(a - 0.09, b + 0.09, y - 0.05, y, z + h, z + h + 0.17, PIERRE, "flrtu")
    F.bx(a - 0.11, b + 0.11, y - 0.13, y, z - 0.1, z, PIERRE, "flrtu")
    for u in (a - 0.05, b - 0.03):                       # corbeaux de l'appui
        F.bx(u, u + 0.08, y - 0.09, y, z - 0.2, z - 0.1, PIERRE_OMBRE, "flru")
    # garde-corps
    F.bx(a - 0.02, b + 0.02, y - 0.115, y - 0.085, z + 0.36, z + 0.395, "sombre", "ftub")
    F.bx(a - 0.02, b + 0.02, y - 0.115, y - 0.085, z + 0.05, z + 0.075, "sombre", "ftub")
    n = 6
    for k in range(n + 1):
        u = a - 0.01 + (w + 0.02) * k / n
        F.bx(u - 0.009, u + 0.009, y - 0.108, y - 0.09, z + 0.05, z + 0.37, "sombre", "flr")
    if volets:
        lv = w * 0.46
        for s in (-1, 1):
            u0, u1 = (a - 0.05 - lv, a - 0.05) if s < 0 else (b + 0.05, b + 0.05 + lv)
            F.bx(u0, u1, y - 0.05, y, z - 0.02, z + h + 0.02, VOLET, "flrtu")
            for k in range(9):                              # lames : une face inclinée par lame
                v0 = z + 0.05 + (h - 0.1) * k / 9
                v1 = v0 + (h - 0.1) / 9 * 0.72
                F.poly([(u0 + 0.035, y - 0.075, v0), (u1 - 0.035, y - 0.075, v0), (u1 - 0.035, y - 0.052, v1), (u0 + 0.035, y - 0.052, v1)], VOLET)


def chainage(F, x, sens, y, z0, z1):
    """pierres d'angle, une longue, une courte"""
    n = max(1, round((z1 - z0) / 0.24))
    h = (z1 - z0) / n
    for k in range(n):
        w = 0.26 if k % 2 else 0.17
        a, b = (x, x + w) if sens > 0 else (x - w, x)
        F.bx(a, b, y - 0.035, y, z0 + k * h + 0.012, z0 + (k + 1) * h - 0.012, PIERRE, "flrtu")


def store(F, x0, x1, y, z, toile):
    """store de toile, rayé ou uni, avec son lambrequin festonné"""
    c1, c2 = (ALIAS.get(c, c) for c in toile)
    n = 10
    L = (x1 - x0) / n
    av, bas, lam = 0.72, 0.42, 0.13
    for k in range(n):
        a, b = x0 + k * L, x0 + (k + 1) * L
        col = c1 if (k % 2 == 0 or not c2) else c2
        F.poly([(a, y - av, z - bas), (b, y - av, z - bas), (b, y, z), (a, y, z)], col)
        F.poly([(a, y - av, z - bas), (a, y, z - 0.02), (b, y, z - 0.02), (b, y - av, z - bas)], col)      # dessous
        m = (a + b) / 2
        feston = [(a, y - av, z - bas - lam * 0.55), (m, y - av, z - bas - lam), (b, y - av, z - bas - lam * 0.55), (b, y - av, z - bas), (a, y - av, z - bas)]
        F.poly(feston, col)
        F.poly(feston[::-1], col)
    for x, s in ((x0, -1), (x1, 1)):                      # joues
        j = [(x, y - av, z - bas), (x, y, z), (x, y, z - bas)]
        F.poly(j if s > 0 else j[::-1], c1)
        F.poly(j[::-1] if s > 0 else j, c1)


def porte(F, x, y, w=0.62, h=1.35):
    """porte cochère en bois sous son arc de pierre, imposte vitrée"""
    r = w / 2
    n = 8
    arc = [(x + r * math.cos(math.pi * k / n), h + r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    ext = [(x + (r + 0.15) * math.cos(math.pi * k / n), h + (r + 0.15) * math.sin(math.pi * k / n)) for k in range(n + 1)]
    for k in range(n):
        (ax, az), (bx, bz), (cx, cz), (dx, dz) = arc[k], arc[k + 1], ext[k + 1], ext[k]
        F.poly([(ax, y - 0.07, az), (dx, y - 0.07, dz), (cx, y - 0.07, cz), (bx, y - 0.07, bz)], PIERRE if k % 2 else "marbre")
        F.poly([(dx, y - 0.07, dz), (dx, y, dz), (cx, y, cz), (cx, y - 0.07, cz)], PIERRE_OMBRE)
    F.poly([(px, y - 0.012, pz) for px, pz in arc], VITRE, [(0.5 + (px - x) / w, (pz - h) / r) for px, pz in arc])
    for k in (2, 4, 6):
        a = math.pi * k / n
        dx, dz = math.cos(a), math.sin(a)
        F.poly([(x - dz * 0.012, y - 0.03, h + dx * 0.012), (x + dz * 0.012, y - 0.03, h - dx * 0.012), (x + dx * r + dz * 0.012, y - 0.03, h + dz * r), (x + dx * r - dz * 0.012, y - 0.03, h + dz * r)], "boisFonce")
    for s in (-1, 1):
        a, b = sorted((x + s * r, x + s * (r + 0.15)))
        F.bx(a, b, y - 0.07, y, 0, h, PIERRE, "flr")
        a, b = sorted((x + s * 0.008, x + s * r))
        F.bx(a, b, y - 0.03, y, 0.03, h, "boisFonce", "f")
        for z0, z1 in ((0.12, 0.45), (0.55, 0.95), (1.03, 1.26)):
            F.bx(a + 0.05, b - 0.05, y - 0.05, y - 0.03, z0, z1, "bois", "flrtu")
    F.bx(x - r - 0.18, x + r + 0.18, y - 0.22, y, -0.4, 0.05, PIERRE, "flrt")
    F.bx(x + 0.05, x + 0.085, y - 0.08, y - 0.05, 0.68, 0.72, "laiton", "flrt")


def devanture(F, x0, x1, y, col, R):
    """boutique en bois peint : trois vitrines, soubassement à panneaux, étagère et marchandises derrière la vitre"""
    F.bx(x0, x1, y - 0.1, y, 1.62, 1.82, col, "flrt")
    F.bx(x0, x1, y - 0.1, y, -0.4, 0.42, col, "flrt")
    n = 3
    L = (x1 - x0) / n
    for k in range(n + 1):
        u = x0 + k * L
        a, b = max(x0, u - 0.045), min(x1, u + 0.045)
        F.bx(a, b, y - 0.1, y, 0.42, 1.62, col, "flr")
    for k in range(n):
        a, b = x0 + k * L + 0.045, x0 + (k + 1) * L - 0.045
        F.verre(a, b, y - 0.03, 0.42, 1.62, VITRE)
        F.bx(a + 0.04, b - 0.04, y - 0.12, y - 0.1, 0.1, 0.34, "bois" if col != "boisFonce" else "boisClair", "flrtu")
        # marchandises posées au bas de la vitrine
        for j in range(3):
            c = a + (b - a) * (j + 0.5) / 3
            h = R.uniform(0.08, 0.2)
            F.bx(c - 0.05, c + 0.05, y - 0.08, y - 0.035, 0.42, 0.42 + h, R.choice(("boisClair", "creme", "brique", "vertFonte")), "flrt")


def pot(F, x, y, R):
    """bac de bois et boule de buis devant une porte"""
    F.bx(x - 0.16, x + 0.16, y - 0.16, y + 0.16, -0.1, 0.3, "vertFonte", "flrbt")
    boule(F, x, y, 0.52, 0.25, ("vertFonte", "vertFonce", "vertFonteClair"), R)


def boule(F, x, y, z, r, cols, R, n=7, m=4, ecrase=1.0):
    """boule à facettes irrégulières"""
    S = [[(x, y, z - r * ecrase)] * n]
    for i in range(1, m):
        a = math.pi * i / m
        S.append([(x + r * math.sin(a) * math.cos(2 * math.pi * (k + i * 0.5) / n) * R.uniform(0.9, 1.08), y + r * math.sin(a) * math.sin(2 * math.pi * (k + i * 0.5) / n) * R.uniform(0.9, 1.08), z - r * ecrase * math.cos(a)) for k in range(n)])
    S.append([(x, y, z + r * ecrase)] * n)
    for i in range(m):
        for k in range(n):
            a, b, c, d = S[i][k], S[i][(k + 1) % n], S[i + 1][(k + 1) % n], S[i + 1][k]
            if i == 0:
                F.poly([a, c, d], R.choice(cols))
            elif i == m - 1:
                F.poly([a, b, c], R.choice(cols))
            else:
                F.poly([a, b, c], R.choice(cols))
                F.poly([a, c, d], R.choice(cols))


def maison(B, H, nom, x0, w, prof, R, bouts):
    """une maison de x0 à x0 + w, façade en y = 0. B : rez-de-chaussée, H : étages et toit. Rend sa hauteur."""
    crepi, etages, bois, toile, _ = MAISONS[nom]
    x1 = x0 + w
    he = 2.0 if etages == 2 else 1.55
    zc = RDC + etages * he                                 # dessous de la corniche
    g, d = "l" if bouts[0] else "", "r" if bouts[1] else ""
    # murs : le bas descend dans le sol (le terrain monte derrière les rangées)
    B.bx(x0, x1, 0, prof, -1.0, RDC, PIERRE, "f")
    B.bx(x0, x1, 0, prof, -1.0, RDC, crepi, "b" + g + d)
    H.bx(x0, x1, 0, prof, RDC, zc + 0.02, crepi, "fb" + "lr")
    H.bx(x0, x1, 0, prof, zc, zc + CORNICHE, PIERRE_OMBRE, "fblr")      # derrière les modillons
    # le bas seul, étages cachés : un dessus sombre pour ne pas voir dans la maison
    B.bx(x0, x1, 0, prof, RDC - 0.02, RDC - 0.01, "ardoise", "t")
    # rez-de-chaussée
    xp = x1 - 0.62
    xd0, xd1 = x0 + 0.22, xp - 0.62
    devanture(B, xd0, xd1, 0, bois, R)
    porte(B, xp, 0)
    store(B, xd0 - 0.08, xd1 + 0.08, -0.02, 2.02, toile)
    pot(B, xp - 0.52, -0.34, R)
    B.bx(x0, x1, -0.09, 0, RDC - 0.13, RDC, PIERRE, "flrtu")
    # étages
    H.bx(x0, x1, -0.06, 0, RDC, RDC + 0.05, PIERRE_OMBRE, "flrt")
    chainage(H, x0, 1, 0, RDC + 0.06, zc)
    chainage(H, x1, -1, 0, RDC + 0.06, zc)
    lw, hw = 0.56, he * 0.62
    for e in range(etages):
        z = RDC + e * he + he * 0.2 + 0.08
        for k in (0, 1):
            cx = x0 + w * (0.29 if k == 0 else 0.71)
            fenetre(H, cx, 0, z, lw, hw, R.random() < 0.62)
            fenetre(H, cx, prof, z, lw, hw * 0.9, R.random() < 0.45, dos=True)
            if e == 0 or R.random() < 0.35:               # jardinière fleurie
                H.bx(cx - 0.3, cx + 0.3, -0.27, -0.12, z - 0.02, z + 0.13, "terreCuiteFonce", "flrt")
                for j in range(5):
                    boule(H, cx - 0.24 + j * 0.12, -0.2, z + 0.18, 0.075, (R.choice(("rose", "rouge", "blanc", "lavande")), "vertFonce", "feuille"), R, n=5, m=3)
    corniche(H, x0, x1, prof, zc)
    z2 = mansarde(H, x0, x1, prof, zc + CORNICHE, crepi)
    for k in (0, 1):
        lucarne(H, x0 + w * (0.29 if k == 0 else 0.71), zc + CORNICHE, R)
    return z2


def corniche(H, x0, x1, prof, zc):
    """corniche à modillons"""
    H.bx(x0, x1, -0.12, 0, zc, zc + 0.1, PIERRE, "flru")
    nm = round((x1 - x0) / 0.24)
    for k in range(nm):
        c = x0 + (k + 0.5) * (x1 - x0) / nm
        H.bx(c - 0.045, c + 0.045, -0.2, -0.0, zc + 0.1, zc + 0.19, PIERRE_OMBRE, "flru")
    H.bx(x0 - 0.02, x1 + 0.02, -0.27, prof + 0.12, zc + 0.19, zc + CORNICHE, PIERRE, "flrutb")


def mansarde(H, x0, x1, prof, z0, crepi):
    """toit à la Mansart : brisis raide, terrasson presque plat, joints debout du zinc. Rend la hauteur du faîte."""
    z1, z2 = z0 + TOIT, z0 + TOIT + 0.28
    ya, yb, yc, yd = -0.16, 0.42, prof - 0.42, prof + 0.06
    H.poly([(x0, ya, z0), (x1, ya, z0), (x1, yb, z1), (x0, yb, z1)], "zincOmbre")
    H.poly([(x1, yd, z0), (x0, yd, z0), (x0, yc, z1), (x1, yc, z1)], "zincOmbre")
    ym = (yb + yc) / 2
    H.poly([(x0, yb, z1), (x1, yb, z1), (x1, ym, z2), (x0, ym, z2)], "zinc")
    H.poly([(x1, yc, z1), (x0, yc, z1), (x0, ym, z2), (x1, ym, z2)], "zinc")
    for x, s in ((x0, -1), (x1, 1)):                      # pignons : les maisons voisines n'ont pas la même hauteur
        p = [(x, ya, z0), (x, yd, z0), (x, yc, z1), (x, ym, z2), (x, yb, z1)]
        H.poly(p if s > 0 else p[::-1], crepi)
    H.bx(x0, x1, yb - 0.05, yb + 0.05, z1 - 0.05, z1 + 0.04, "zinc", "ftlr")
    nj = round((x1 - x0) / 0.38)
    for k in range(1, nj):
        u = x0 + (x1 - x0) * k / nj
        H.poly([(u - 0.014, ya - 0.022, z0), (u + 0.014, ya - 0.022, z0), (u + 0.014, yb - 0.022, z1), (u - 0.014, yb - 0.022, z1)], "zinc")
    return z2


def lucarne(H, cx, z0, R):
    """lucarne à fronton"""
    yl, zl, dl, hl = -0.12, z0 + 0.12, 0.27, 0.62
    H.bx(cx - dl, cx + dl, yl, 0.5, zl, zl + hl, PIERRE, "flr")
    H.verre(cx - 0.17, cx + 0.17, yl - 0.012, zl + 0.08, zl + hl - 0.06, VITRE if R.random() < 0.5 else VITRE_B)
    H.bx(cx - 0.015, cx + 0.015, yl - 0.03, yl, zl + 0.08, zl + hl - 0.06, "blanc", "flr")
    H.bx(cx - 0.17, cx + 0.17, yl - 0.03, yl, zl + 0.3, zl + 0.33, "blanc", "ftu")
    H.bx(cx - dl - 0.05, cx + dl + 0.05, yl - 0.06, yl, zl - 0.03, zl + 0.04, PIERRE, "flrtu")
    zt, zf = zl + hl, zl + hl + 0.3
    H.poly([(cx - dl, yl, zt), (cx + dl, yl, zt), (cx, yl, zf)], PIERRE)
    for s in (-1, 1):
        e = [(cx + s * (dl + 0.07), yl - 0.08, zt - 0.05), (cx + s * (dl + 0.07), 0.62, zt - 0.05), (cx, 0.62, zf + 0.03), (cx, yl - 0.08, zf + 0.03)]
        H.poly(e if s > 0 else e[::-1], "zinc")
        b = [(cx + s * (dl + 0.07), yl - 0.08, zt - 0.11), (cx + s * (dl + 0.07), yl - 0.08, zt - 0.05), (cx, yl - 0.08, zf + 0.03), (cx, yl - 0.08, zf - 0.05)]
        H.poly(b if s > 0 else b[::-1], "zincOmbre")


def cheminee(H, x, y, z0, z1):
    H.bx(x - 0.21, x + 0.21, y - 0.3, y + 0.3, z0, z1, "brique", "flrb")
    H.bx(x - 0.26, x + 0.26, y - 0.35, y + 0.35, z1, z1 + 0.1, "briqueFonce", "flrbtu")
    for s in (-1, 1):
        H.bx(x - 0.075, x + 0.075, y + s * 0.15 - 0.075, y + s * 0.15 + 0.075, z1 + 0.1, z1 + 0.36, "terreCuite", "flrb")
        H.bx(x - 0.09, x + 0.09, y + s * 0.15 - 0.09, y + s * 0.15 + 0.09, z1 + 0.36, z1 + 0.41, "noir", "flrbt")


def rangee(nom, gx, gz, rz, noms, prof, graine, largeur=3.4, trottoir=1.3):
    """(gx, gz) : milieu de la façade ; rz : 0 = la façade regarde le sud du jeu, π = le nord, π/2 = l'est"""
    R = random.Random(graine)
    B, H = Fab(), Fab()
    B.T = H.T = repere(0, 0, rz)
    L = largeur * len(noms)
    hauts = []
    for k, n in enumerate(noms):
        hauts.append(maison(B, H, n, -L / 2 + k * largeur, largeur, prof, R, (k == 0, k == len(noms) - 1)))
    for k in range(len(noms) + 1):
        x = -L / 2 + k * largeur
        v = [hauts[i] for i in (k - 1, k) if 0 <= i < len(noms)]
        cheminee(H, x + (0.24 if k == 0 else -0.24 if k == len(noms) else 0), prof * 0.52, min(v) - 1.4, max(v) + 0.35)
    # trottoir de dalles devant les boutiques
    n = round(L / 0.85)
    for k in range(n):
        for j, (y0, y1) in enumerate(((-trottoir, -trottoir / 2 - 0.02), (-trottoir / 2, 0.0))):
            a = -L / 2 + (k + (0.5 if j else 0)) * L / n
            b = min(L / 2, a + L / n - 0.025)
            B.poly([(a, y0, 0.045), (b, y0, 0.045), (b, y1, 0.045), (a, y1, 0.045)], R.choice(("pave", "pave3", "granit", "pave2")))
    B.bx(-L / 2, L / 2, -trottoir - 0.12, -trottoir, -0.3, 0.05, "granitClair", "flrt")
    bas = B.objet(f"{nom}PhysicalFixed__{nom}")
    haut = H.objet(f"refHaut__{nom}")
    T = repere(0, 0, rz)
    h = max(hauts)
    # façade : lumière des vitrines sur le trottoir
    for k in range(len(noms)):
        x, y, _ = T(-L / 2 + (k + 0.4) * largeur, -1.1, 0)
        lumiere(gx + x, gz - y, "or", 5.2, 1.9)
    return racine(nom, gx, gz, [bas, haut], [((L, prof, h + 1), (*T(0, prof / 2, 0)[:2], h / 2 - 0.5), rz)], rayon=11,
                  rangee=1, facade=1, largeur=L, profondeur=prof, hauteur=round(h, 2), rotation=rz, mur=0, sol=0)


# ------------------------------------------------------------------ la statue équestre

ECH = 3.1 / 665        # mètres par pixel de la planche


class Bronze:
    """volumes à facettes le long d'un chemin relevé sur la vue de profil : (X, Y, rayon dans le plan, demi-largeur)"""

    def __init__(self, F, R):
        self.F, self.R = F, R

    def p(self, X, Y, lat):
        return ((315 - X) * ECH, lat * ECH, (697 - Y) * ECH)

    def col(self):
        return self.R.choice(("bronze",) * 6 + ("bronzeClair", "bronzeOmbre"))

    def tube(self, pts, lat=0.0, n=8, bouts=True, phase=0.5):
        """lat : décalage latéral constant, ou une valeur par point"""
        S = []
        for i, (X, Y, r, w) in enumerate(pts):
            a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = math.hypot(dx, dy) or 1
            nx, ny = -dy / d, dx / d                      # perpendiculaire au chemin, dans le plan de profil
            L = lat[i] if isinstance(lat, (list, tuple)) else lat
            S.append([self.p(X + nx * r * math.cos(t), Y + ny * r * math.cos(t), L + w * math.sin(t))
                      for t in (2 * math.pi * (k + phase) / n for k in range(n))])
        self.peau(S, bouts)

    def peau(self, S, bouts=True, ferme=True):
        n = len(S[0])
        faces = []
        for A, B in zip(S, S[1:]):
            for k in range(n if ferme else n - 1):
                a, b, c, d = A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]
                if self.R.random() < 0.5:
                    faces += [[a, b, c], [a, c, d]]
                else:
                    faces += [[a, b, d], [b, c, d]]
        if bouts:
            faces += [list(S[0])[::-1], list(S[-1])]
        # sens des faces : vers l'extérieur du volume
        v = 0
        for f in faces:
            o = Vector(f[0])
            for i in range(1, len(f) - 1):
                v += o.dot(Vector(f[i]).cross(Vector(f[i + 1])))
        for f in faces:
            self.F.poly(f if v > 0 else f[::-1], self.col())


def cavalier(F, R):
    b = Bronze(F, R)
    t = b.tube
    # corps du cheval, de la poitrine à la croupe : (X, dessus, dessous, demi-largeur)
    corps = [(117, 368, 384, 10), (122, 342, 408, 36), (134, 305, 440, 58), (165, 272, 462, 71), (215, 276, 474, 76), (285, 318, 481, 79), (350, 338, 476, 82),
             (415, 332, 464, 87), (470, 322, 474, 88), (508, 336, 462, 78), (530, 366, 432, 50)]
    n = 10
    S = [[b.p(X, (h + d) / 2 + (d - h) / 2 * math.cos(a), w * math.sin(a)) for a in (2 * math.pi * (k + 0.5) / n for k in range(n))] for X, h, d, w in corps]
    b.peau(S)
    t([(222, 345, 92, 62), (182, 280, 66, 46), (146, 224, 52, 35), (112, 184, 40, 28)])                         # encolure
    t([(116, 172, 26, 24), (96, 192, 42, 33), (74, 226, 36, 26), (52, 258, 25, 20), (38, 282, 21, 19), (28, 294, 11, 13)])  # tête
    t([(60, 262, 13, 14), (46, 290, 11, 12), (44, 302, 5, 8)], n=6)                                               # mâchoire du bas
    for s in (-1, 1):
        t([(98, 168, 11, 9), (95, 152, 8, 6), (96, 141, 1, 1)], lat=s * 15, n=5)                                  # oreilles
    # crinière en mèches le long de l'encolure
    creme = [(84, 160), (112, 160), (140, 172), (166, 190), (190, 212), (212, 236), (234, 260), (254, 282)]
    for (ax, ay), (bx, by) in zip(creme, creme[1:]):
        t([(ax, ay + 4, 14, 9), ((ax + bx) / 2 + 5, (ay + by) / 2 + 3, 19, 13), (bx + 6, by + 14, 7, 7)], n=6)
    # queue
    t([(488, 352, 16, 16), (512, 338, 17, 17), (540, 340, 19, 19), (566, 368, 22, 24), (580, 420, 26, 30), (584, 480, 27, 30), (592, 540, 21, 22), (606, 600, 3, 4)], n=7)
    # jambes : antérieur levé, antérieur d'appui, postérieurs
    t([(176, 420, 52, 34), (130, 462, 30, 24), (92, 484, 22, 20), (76, 500, 20, 19), (79, 540, 14, 13), (84, 572, 13, 12), (96, 588, 15, 13), (104, 606, 18, 16), (106, 622, 15, 16)], lat=-38)
    t([(212, 440, 46, 34), (216, 500, 27, 23), (222, 552, 20, 19), (226, 584, 18, 18), (228, 630, 12, 13), (232, 654, 14, 14), (222, 672, 17, 16), (212, 684, 22, 21), (208, 697, 26, 24)], lat=38)
    t([(474, 420, 66, 40), (506, 492, 40, 28), (532, 546, 25, 21), (541, 576, 19, 18), (548, 630, 13, 14), (552, 655, 15, 15), (546, 672, 17, 17), (540, 684, 22, 22), (538, 697, 26, 25)], lat=42)
    t([(430, 430, 56, 38), (430, 505, 32, 26), (430, 548, 22, 20), (418, 578, 18, 17), (396, 628, 13, 13), (384, 654, 15, 14), (374, 672, 17, 16), (366, 684, 22, 21), (364, 697, 26, 24)], lat=-42)
    # tapis de selle
    S = [[b.p(X, 326 + 16 * abs(X - 330) / 70 * 0.4 + 150 * (1 - math.cos(a)) / 2, 86 * math.sin(a)) for a in (math.pi * (k / 8 - 0.5) * 1.15 for k in range(9))] for X in (262, 330, 398)]
    b.peau(S, bouts=False, ferme=False)
    # cavalier : jupe, torse, cou, tête
    t([(318, 372, 58, 88), (326, 318, 48, 70), (334, 262, 36, 48), (338, 236, 34, 46)], n=10)
    t([(338, 250, 35, 46), (340, 205, 40, 56), (346, 160, 38, 66), (350, 132, 26, 52), (350, 118, 15, 20)], n=10)
    t([(350, 126, 17, 18), (350, 100, 16, 17)], n=7)
    t([(340, 108, 15, 16), (346, 92, 27, 26), (350, 66, 34, 31), (352, 46, 27, 25), (352, 34, 10, 10)], n=9)
    t([(322, 66, 6, 6), (312, 80, 7, 7), (320, 87, 4, 5)], n=5)                                                    # nez
    for k in range(11):                                                                                              # couronne de laurier
        a = 2 * math.pi * k / 11
        X, lat = 350 + 34 * math.cos(a), 33 * math.sin(a)
        t([(X - 5, 60 - 5 * math.cos(a), 7, 6), (X + 5, 53 - 5 * math.cos(a), 3, 3)], lat=lat, n=5)
    # bras droit tendu vers l'avant, bras gauche sur les rênes
    t([(348, 156, 27, 24), (322, 180, 20, 19), (296, 186, 15, 15), (262, 186, 14, 13), (240, 186, 10, 10), (222, 182, 13, 9), (204, 188, 5, 7)], lat=[-66, -84, -94, -102, -108, -112, -114], n=7)
    t([(354, 156, 27, 24), (360, 200, 21, 20), (356, 226, 18, 18), (328, 254, 15, 15), (304, 266, 11, 12), (286, 274, 15, 13), (276, 280, 6, 8)], lat=[68, 80, 84, 82, 78, 74, 72], n=7)
    # jambes du cavalier, sandale
    for s in (-1, 1):
        t([(330, 330, 34, 30), (300, 352, 30, 27), (290, 380, 25, 23), (306, 412, 20, 20), (316, 446, 17, 17), (320, 462, 17, 16)], lat=[s * v for v in (60, 82, 92, 98, 101, 102)], n=7)
        t([(328, 462, 15, 14), (300, 469, 12, 16), (276, 476, 6, 13), (268, 479, 2, 8)], lat=s * 104, n=6)
        t([(309, 414, 24, 23), (311, 426, 24, 23)], lat=s * 99, n=7)
    # cape : une nappe épaisse, des épaules à la croupe, qui s'ouvre vers le bas
    nappe = [(112, 338, 372, 56), (150, 356, 400, 82), (205, 362, 420, 100), (262, 366, 446, 112), (318, 372, 482, 120), (352, 392, 500, 122)]
    m = 12
    ext, inte = [], []
    for i, (Y, av, ar, w) in enumerate(nappe):
        e, d = [], []
        for k in range(m + 1):
            a = math.pi * (k / m - 0.5) * 1.12
            pli = (5 if k % 2 else -5) * min(1, i / 2)
            X = av + (ar - av + pli) * max(-0.2, math.cos(a))
            bas = Y + (26 * abs(math.sin(a)) ** 2 if i == len(nappe) - 1 else 0)
            e.append(b.p(X, bas, (w + pli * 0.6) * math.sin(a)))
            d.append(b.p(X - 9 * math.cos(a), bas, (w - 9) * math.sin(a)))
        ext.append(e)
        inte.append(d)
    b.peau([e + d[::-1] for e, d in zip(ext, inte)])
    t([(330, 132, 9, 12), (322, 137, 3, 5)], lat=34, n=6)                                                          # fibule


def statue(gx, gz, rz):
    R = random.Random(11)
    F = Fab()
    F.T = repere(0, 0, rz)
    # emmarchement, piédestal mouluré, cadres en creux sur les quatre faces
    for a, c, z0, z1, col in ((3.7, 2.7, -0.1, 0.16, "granit"), (3.1, 2.1, 0.16, 0.32, "granitClair")):
        F.bx(-a / 2, a / 2, -c / 2, c / 2, z0, z1, col, "flrbt")
    niveaux = [(2.6, 1.6, 0.32, 0.56, PIERRE), (2.42, 1.42, 0.56, 0.66, PIERRE_OMBRE), (2.26, 1.26, 0.66, 1.72, "marbre"), (2.42, 1.42, 1.72, 1.82, PIERRE_OMBRE), (2.62, 1.62, 1.82, 1.98, PIERRE)]
    for a, c, z0, z1, col in niveaux:
        F.bx(-a / 2, a / 2, -c / 2, c / 2, z0, z1, col, "flrbtu")
    for a, c, col, e in ((1.9, 0.92, PIERRE_OMBRE, 0.012), (1.78, 0.8, PIERRE, 0.02)):
        F.bx(-a / 2, a / 2, -1.26 / 2 - e, 1.26 / 2 + e, 0.8 + e * 4, 1.58 - e * 4, col, "fb")
        F.bx(-2.26 / 2 - e, 2.26 / 2 + e, -c / 2, c / 2, 0.8 + e * 4, 1.58 - e * 4, col, "lr")
    F.bx(-1.24, 1.24, -0.4, 0.4, 1.98, 2.03, "bronzeOmbre", "flrbt")
    # couronne de fleurs au pied
    for k in range(30):
        u = k / 30 * 2 * (3.4 + 2.4)
        x, y = (u - 1.7, -1.2) if u < 3.4 else (1.7, u - 3.4 - 1.2) if u < 5.8 else (1.7 - (u - 5.8), 1.2) if u < 9.2 else (-1.7, 1.2 - (u - 9.2))
        boule(F, x, y, 0.24, 0.17, (R.choice(("rose", "blanc", "lavande", "rose")), "vertFonce", "feuille"), R, n=6, m=3)
    T = F.T
    F.T = lambda x, y, z: T(x, y, z + 2.03)
    cavalier(F, R)
    ob = F.objet("statuePhysicalFixed__statue")
    for x, y in ((2.0, 1.7), (-2.0, 1.7), (2.0, -1.7), (-2.0, -1.7)):
        X, Y, _ = T(x, y, 0)
        lumiere(gx + X, gz - Y, "or", 3.8, 1.2)
    return racine("statue", gx, gz, [ob], [((3.7, 2.7, 0.5), (0, 0, 0.0), rz), ((2.6, 1.6, 2.1), (0, 0, 1.0), rz)], [(0.75, 3, (0, 0, 3.4))], rayon=6, facade=1)


# ------------------------------------------------------------------ mobilier : globes, balustrade, bandes au sol

def tournee(F, x, y, profil, col, n=8):
    """pièce tournée : profil = [(rayon, hauteur)]"""
    S = [[(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n), z) for k in range(n)] for r, z in profil]
    for A, B in zip(S, S[1:]):
        for k in range(n):
            F.poly([A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]], col)
    F.poly(S[-1], col)


def globe(F, x, y, z, r):
    n, m = 9, 6
    S = [[(x + r * math.sin(math.pi * i / m) * math.cos(2 * math.pi * k / n), y + r * math.sin(math.pi * i / m) * math.sin(2 * math.pi * k / n), z - r * math.cos(math.pi * i / m)) for k in range(n)] for i in range(m + 1)]
    for i in range(m):
        for k in range(n):
            q = [S[i][k], S[i][(k + 1) % n], S[i + 1][(k + 1) % n], S[i + 1][k]]
            F.poly(q[1:] if i == 0 else q[:3] if i == m - 1 else q, LAMPE)


def candelabre(F, x, y, rz=0.0):
    """lampadaire de fonte à trois globes"""
    tournee(F, x, y, [(0.26, 0), (0.26, 0.14), (0.19, 0.2), (0.17, 0.5), (0.2, 0.55), (0.1, 0.7), (0.065, 0.9), (0.055, 2.5), (0.1, 2.55), (0.06, 2.65), (0.05, 2.95), (0.1, 3.0)], "vertFonte")
    globe(F, x, y, 3.17, 0.2)
    for s in (-1, 1):
        c, d = math.cos(rz) * s, math.sin(rz) * s
        for k in range(4):                                 # bras courbe
            a0, a1 = k / 4, (k + 1) / 4
            f = lambda a: (0.5 * a, 2.45 + 0.24 * math.sin(a * math.pi) * (1 - a) - 0.05 * a)  # noqa: E731
            (u0, z0), (u1, z1) = f(a0), f(a1)
            for e, o in ((0.022, 1), (-0.022, -1)):
                q = [(x + c * u0 - d * e, y + d * u0 + c * e, z0 - 0.025), (x + c * u1 - d * e, y + d * u1 + c * e, z1 - 0.025), (x + c * u1 - d * e, y + d * u1 + c * e, z1 + 0.025), (x + c * u0 - d * e, y + d * u0 + c * e, z0 + 0.025)]
                F.poly(q if o < 0 else q[::-1], "vertFonte")
        gx, gy = x + c * 0.5, y + d * 0.5
        tournee(F, gx, gy, [(0.03, 2.36), (0.09, 2.44), (0.1, 2.5)], "vertFonte", 6)
        globe(F, gx, gy, 2.66, 0.18)


def balustrade(F, x, y0, y1, R):
    """balustrade de pierre le long de y, dés à chaque bout portant une vasque de fleurs"""
    for y in (y0, y1):
        F.bx(x - 0.24, x + 0.24, y - 0.24, y + 0.24, -0.2, 0.86, PIERRE, "flrb")
        F.bx(x - 0.29, x + 0.29, y - 0.29, y + 0.29, 0.86, 0.96, "marbre", "flrbtu")
        tournee(F, x, y, [(0.13, 0.96), (0.07, 1.04), (0.09, 1.1), (0.23, 1.26), (0.27, 1.34)], "marbre", 8)
        for k in range(6):
            a = 2 * math.pi * k / 6
            boule(F, x + 0.14 * math.cos(a), y + 0.14 * math.sin(a), 1.42, 0.13, (R.choice(("rose", "blanc", "rose", "lavande")), "rose", "feuille"), R, n=6, m=3)
        boule(F, x, y, 1.53, 0.14, ("rose", "blanc", "feuille"), R, n=6, m=3)
    a, b = y0 + 0.24, y1 - 0.24
    F.bx(x - 0.16, x + 0.16, a, b, -0.2, 0.16, PIERRE_OMBRE, "lrt")
    F.bx(x - 0.18, x + 0.18, a, b, 0.72, 0.84, "marbre", "lrtu")
    n = round((b - a) / 0.3)
    for k in range(n):
        tournee(F, x, a + (k + 0.5) * (b - a) / n, [(0.075, 0.16), (0.05, 0.24), (0.095, 0.38), (0.045, 0.58), (0.075, 0.72)], PIERRE, 6)


def mobilier():
    R = random.Random(4)
    gx, gz = 4.0, 8.25
    F, P = Fab(), Fab()
    cols, tubes = [], []
    loc = lambda x, z: (x - gx, -(z - gz))  # noqa: E731
    # quatre candélabres : deux au bord de la route, deux au fond, de part et d'autre de l'axe
    for x, z in ((22.3, 8.4),):
        lx, ly = loc(x, z)
        candelabre(F, lx, ly, 0 if x < 20 else math.pi / 2)
        tubes.append((0.2, 3.2, (lx, ly, 1.6)))
        lumiere(x, z, "or", 9.5, 2.4)
    for x in (-8.0, 4.0, 16.0):                            # lueur d'ensemble des façades éclairées sur l'esplanade
        lumiere(x, 9.0, "or", 13.0, 0.75)
    # balustrade à l'est, ouverte au milieu, et son massif d'hortensias derrière
    for z0, z1 in ((5.6, 8.0), (9.9, 15.9)):
        lx, y0 = loc(23.0, z1)
        _, y1 = loc(23.0, z0)
        balustrade(F, lx, y0, y1, R)
        cols.append(((0.5, y1 - y0 + 0.5, 1.4), (lx, (y0 + y1) / 2, 0.5), 0))
        F.bx(lx + 0.3, lx + 1.25, y0, y1, -0.2, 0.16, "granit", "flrbt")
        n = round((y1 - y0) / 0.42)
        for k in range(n):
            for j in range(2):
                boule(F, lx + 0.55 + j * 0.42 + R.uniform(-0.05, 0.05), y0 + (k + 0.5) * (y1 - y0) / n + R.uniform(-0.08, 0.08), 0.34 + 0.08 * j, 0.25,
                      (R.choice(("rose", "blanc", "lavande")), "rose", "vertFonce", "feuille"), R, n=6, m=3)
    # deux bandes de pierre, de l'arche à la route, qui s'arrêtent sur l'anneau de la rosace (centre 4 ; 8,6, rayon 3,6)
    dx = 2.6
    dz = math.sqrt(3.6 ** 2 - dx ** 2)
    for s in (-1, 1):
        for z0, z1 in ((0.6, 8.6 - dz), (8.6 + dz, 13.9)):
            n = max(1, round((z1 - z0) / 0.7))
            for k in range(n):
                a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n - 0.03
                (xa, ya), (xb, yb) = loc(4 + s * dx - 0.2, b), loc(4 + s * dx + 0.2, a)
                P.poly([(xa, ya, 0.034), (xb, ya, 0.034), (xb, yb, 0.034), (xa, yb, 0.034)], R.choice(("marbre2", "ocreLigne", "marbreVeine")))
    plat = P.objet("bellecourPlat__bellecour")
    plat["ombre"] = 0
    return racine("bellecour", gx, gz, [F.objet("bellecourPhysicalFixed__bellecour"), plat], cols, tubes, rayon=24)


# ------------------------------------------------------------------ le passage voûté (ancienne arche)

def lanterne_suspendue(H, x, y, z0, z1):
    """lanterne à six pans pendue à la voûte, de z1 (accroche) à z0 (dessous)"""
    H.bx(x - 0.015, x + 0.015, y - 0.015, y + 0.015, z0 + 0.62, z1, "sombre", "flrb")
    tournee(H, x, y, [(0.04, z0 + 0.62), (0.1, z0 + 0.58), (0.27, z0 + 0.42)], "sombre", 6)
    tournee(H, x, y, [(0.13, z0 + 0.05), (0.22, z0 + 0.42)], LAMPE, 6)
    tournee(H, x, y, [(0.03, z0 - 0.06), (0.15, z0 + 0.02), (0.15, z0 + 0.06)], "sombre", 6)


def etoile(F, x, y, z, r, ep, col):
    """étoile à cinq branches, en relief des deux côtés"""
    P = [(x + (r if k % 2 == 0 else r * 0.42) * math.sin(math.pi * k / 5), z + (r if k % 2 == 0 else r * 0.42) * math.cos(math.pi * k / 5)) for k in range(10)]
    for k in range(10):
        (ax, az), (bx, bz) = P[k], P[(k + 1) % 10]
        F.poly([(x, y - ep, z), (bx, y, bz), (ax, y, az)], col)
        F.poly([(x, y + ep, z), (ax, y, az), (bx, y, bz)], col)


def horloge(H, y, z, r):
    n = 24
    cercle = lambda q: [(q * math.sin(2 * math.pi * k / n), q * math.cos(2 * math.pi * k / n)) for k in range(n)]  # noqa: E731
    H.poly([(u, y - 0.07, z + v) for u, v in cercle(r + 0.09)][::-1], "laiton")
    H.poly([(u, y - 0.08, z + v) for u, v in cercle(r)][::-1], "blanc")
    A, B = cercle(r + 0.09), cercle(r + 0.09)
    for k in range(n):
        (a, b), (c, d) = A[k], B[(k + 1) % n]
        H.poly([(a, y - 0.07, z + b), (a, y + 0.02, z + b), (c, y + 0.02, z + d), (c, y - 0.07, z + d)], "laiton")

    def trait(angle, r0, r1, e, prof, col):
        s, c = math.sin(angle), math.cos(angle)
        H.poly([(s * a + c * o, y - prof, z + c * a - s * o) for a, o in ((r0, e), (r0, -e), (r1, -e), (r1, e))][::-1], col)
    for k in range(12):
        trait(2 * math.pi * k / 12, r * 0.78, r * 0.93, 0.022 if k % 3 else 0.034, 0.085, "noir")
    trait(2 * math.pi * 10 / 60 * 1.0, -0.06, r * 0.74, 0.02, 0.095, "noir")           # dix heures dix
    trait(2 * math.pi * (10 + 1 / 6) / 12, -0.05, r * 0.5, 0.028, 0.09, "noir")


def passage():
    """la maison du milieu, à cheval sur la route : passage voûté au rez-de-chaussée, le nom du jeu sur la frise des
    deux côtés, un étage, le même toit que les voisines, une horloge et l'étoile. Elle remplace l'arche.
    Concept : correctifs/captures-cv-10/ref/passage.png."""
    R = random.Random(5)
    gx, gz, L, prof = 4.0, 17.7, 11.6, 5.6
    a, zs, fl = 4.4, 2.6, 1.75          # demi-ouverture, naissance de la voûte, flèche
    zf0, zf1, zc = 4.76, 5.62, 6.9      # frise, corniche (celle des maisons à trois étages)
    crepi = "pierreDoree"
    rz = math.pi
    B, H, P = Fab(), Fab(), Fab()
    n = 17
    arc = lambda q, k: ((a + q) * math.cos(math.pi * k / n), zs + (fl + q) * math.sin(math.pi * k / n))  # noqa: E731
    avant = repere(0, 0, rz)
    dos = lambda x, y, z: avant(-x, prof - y, z)  # noqa: E731
    for T in (avant, dos):
        B.T = H.T = T
        for s in (-1, 1):
            x0, x1 = sorted((s * a, s * L / 2))
            B.bx(x0, x1, 0, prof, -1.0, zs, PIERRE_OMBRE, "f")
            B.bx(x0 - 0.05, x1 + 0.05 * (s > 0), -0.12, 0, -0.4, 0.42, "marbre", "flrt")
            for k in range(5):                                  # bossages
                z = 0.44 + k * (zs - 0.44) / 5
                B.bx(x0, x1, -0.07, 0, z + 0.015, z + (zs - 0.44) / 5 - 0.015, PIERRE, "flrtu")
            H.bx(x0 - 0.06, x1 + 0.06, -0.13, 0, zs, zs + 0.17, "marbre", "flrtu")       # imposte
            H.bx(x0, x1, 0, prof, zs, zf0, crepi, "f")
            chainage(H, s * L / 2, -s, 0, zs + 0.2, zf0)
            chainage(H, s * L / 2, -s, 0, zf1 + 0.08, zc)
        for k in range(n):
            (x0, z0), (x1, z1) = arc(0, k), arc(0, k + 1)
            H.poly([(x1, 0, z1), (x0, 0, z0), (x0, 0, zf0), (x1, 0, zf0)], crepi)
            (u0, w0), (u1, w1) = arc(0.38, k), arc(0.38, k + 1)
            e = 0.09
            c = "marbre" if k % 2 else PIERRE
            H.poly([(x1, -e, z1), (x0, -e, z0), (u0, -e, w0), (u1, -e, w1)], c)
            H.poly([(u1, -e, w1), (u0, -e, w0), (u0, 0, w0), (u1, 0, w1)], PIERRE_OMBRE)
            H.poly([(x0, -e, z0), (x1, -e, z1), (x1, 0, z1), (x0, 0, z0)], PIERRE_OMBRE)
        zk = zs + fl                                            # clef de voûte
        H.poly([(-0.2, -0.24, zk - 0.12), (0.2, -0.24, zk - 0.12), (0.32, -0.24, zf0 + 0.04), (-0.32, -0.24, zf0 + 0.04)], "marbre")
        H.poly([(-0.2, 0, zk - 0.12), (0.2, 0, zk - 0.12), (0.2, -0.24, zk - 0.12), (-0.2, -0.24, zk - 0.12)], PIERRE_OMBRE)
        for s in (-1, 1):
            q = [(s * 0.2, -0.24, zk - 0.12), (s * 0.2, 0, zk - 0.12), (s * 0.32, 0, zf0 + 0.04), (s * 0.32, -0.24, zf0 + 0.04)]
            H.poly(q if s > 0 else q[::-1], PIERRE)
        # frise de pierre, entre deux moulures, une rosace à chaque bout
        H.bx(-L / 2, L / 2, -0.06, 0, zf0, zf1, PIERRE, "flrtu")
        H.bx(-L / 2 - 0.03, L / 2 + 0.03, -0.17, 0, zf0 - 0.06, zf0 + 0.05, "marbre", "flrtu")
        H.bx(-L / 2 - 0.03, L / 2 + 0.03, -0.2, 0, zf1 - 0.04, zf1 + 0.08, "marbre", "flrtu")
        for s in (-1, 1):
            etoile(H, s * (L / 2 - 0.42), -0.07, (zf0 + zf1) / 2, 0.2, 0.06, "laiton")
        # étage : quatre fenêtres et une porte-fenêtre double sur son balcon
        H.bx(-L / 2, L / 2, 0, prof, zf0, zc + CORNICHE, crepi, "f")
        z, h = zf1 + 0.24, 0.8
        for x in (-4.55, -2.75, 2.75, 4.55):
            fenetre(H, x, 0, z, 0.56, h, R.random() < 0.7)
            H.bx(x - 0.3, x + 0.3, -0.27, -0.12, z - 0.02, z + 0.12, "terreCuiteFonce", "flrt")
            for j in range(5):
                boule(H, x - 0.24 + j * 0.12, -0.2, z + 0.17, 0.075, (R.choice(("rose", "rouge", "blanc", "lavande")), "vertFonce", "feuille"), R, n=5, m=3)
        for x in (-0.42, 0.42):
            fenetre(H, x, 0, zf1 + 0.17, 0.62, h + 0.13, True, volets=False)
        H.bx(-1.15, 1.15, -0.5, 0, zf1 + 0.02, zf1 + 0.14, "marbre", "flrtu")
        for x in (-0.95, 0.95):
            H.bx(x - 0.08, x + 0.08, -0.36, 0, zf1 - 0.2, zf1 + 0.02, PIERRE_OMBRE, "flru")
        for zz in (zf1 + 0.2, zf1 + 0.54):
            H.bx(-1.1, 1.1, -0.47, -0.43, zz, zz + 0.035, "sombre", "ftub")
            for s in (-1, 1):
                H.bx(s * 1.09 - 0.02, s * 1.09 + 0.02, -0.45, 0, zz, zz + 0.035, "sombre", "lrtu")
        for k in range(17):
            x = -1.08 + 2.16 * k / 16
            H.bx(x - 0.011, x + 0.011, -0.462, -0.438, zf1 + 0.14, zf1 + 0.55, "sombre", "flrb")
        corniche(H, -L / 2, L / 2, prof / 2, zc)
        z0 = zc + CORNICHE
        for x in (-4.55, -2.75, 2.75, 4.55):
            lucarne(H, x, z0, R)
        # fronton : pilastres, horloge, triangle mouluré
        H.bx(-1.1, 1.1, -0.2, 0.9, z0, z0 + 1.3, PIERRE, "flr")
        for s in (-1, 1):
            u0, u1 = sorted((s * 0.86, s * 1.14))
            H.bx(u0, u1, -0.28, -0.2, z0, z0 + 1.3, "marbre", "flr")
        H.bx(-1.3, 1.3, -0.34, 0.9, z0 + 1.3, z0 + 1.42, "marbre", "flrtu")
        zt = z0 + 1.42
        H.poly([(-1.12, -0.2, zt), (1.12, -0.2, zt), (0, -0.2, zt + 0.55)], crepi)
        for s in (-1, 1):
            q = [(s * 1.34, -0.36, zt), (s * 1.34, prof / 2, zt), (0, prof / 2, zt + 0.68), (0, -0.36, zt + 0.68)]
            H.poly(q if s > 0 else q[::-1], "zinc")
            q = [(s * 1.34, -0.36, zt), (0, -0.36, zt + 0.68), (0, -0.36, zt + 0.54), (s * 1.06, -0.36, zt)]
            H.poly(q[::-1] if s > 0 else q, "marbre")
            q = [(s * 1.06, -0.36, zt), (0, -0.36, zt + 0.54), (0, -0.2, zt + 0.54), (s * 1.06, -0.2, zt)]
            H.poly(q[::-1] if s > 0 else q, PIERRE_OMBRE)
        horloge(H, -0.2, z0 + 0.68, 0.5)
    # ce qui n'est pas propre à une façade : flancs, toit, voûte, murs du passage
    B.T = H.T = avant
    H.bx(-L / 2, L / 2, 0, prof, zs, zc + CORNICHE, crepi, "lr")
    B.bx(-L / 2, L / 2, 0, prof, -1.0, zs, crepi, "lr")
    faite = mansarde(H, -L / 2, L / 2, prof, zc + CORNICHE, crepi)
    zt = zc + CORNICHE + 1.42 + 0.68
    ym = prof / 2
    H.bx(-0.16, 0.16, ym - 0.16, ym + 0.16, zt - 0.2, zt + 0.16, "marbre", "flrbt")
    etoile(H, 0, ym, zt + 0.72, 0.6, 0.14, "or")
    for x in (-L / 2 + 0.24, L / 2 - 0.24):
        cheminee(H, x, prof / 2, zc + 0.8, faite + 0.4)
    baies = 5
    for s in (-1, 1):
        x0, x1 = sorted((s * a, s * L / 2))
        B.bx(x0, x1, 0, prof, zs - 0.02, zs - 0.01, PIERRE_OMBRE, "t")
        B.bx(x0, x1, 0, prof, -0.4, zs, PIERRE, "l" if s > 0 else "r")
        p0, p1 = sorted((s * a, s * (a - 0.12)))
        cote = "l" if s > 0 else "r"
        B.bx(p0, p1, 0, prof, -0.2, 0.42, "marbre", cote + "tfb")
        H.bx(p0, p1, -0.05, prof + 0.05, zs, zs + 0.17, "marbre", cote + "tufb")
        for k in range(baies + 1):
            y = min(max(prof * k / baies, 0.16), prof - 0.16)
            B.bx(p0, p1, y - 0.16, y + 0.16, 0.42, zs, "marbre", cote + "fb")
        for k in range(baies):                                  # panneau de crépi entre deux pilastres
            y0, y1 = prof * k / baies + 0.36, prof * (k + 1) / baies - 0.36
            x = s * (a - 0.015)
            q = [(x, y1, 0.7), (x, y0, 0.7), (x, y0, zs - 0.3), (x, y1, zs - 0.3)]
            B.poly(q if s > 0 else q[::-1], crepi)
    for k in range(n):
        (x0, z0), (x1, z1) = arc(0, k), arc(0, k + 1)
        (u0, w0), (u1, w1) = arc(-0.1, k), arc(-0.1, k + 1)
        H.poly([(x0, 0, z0), (x1, 0, z1), (x1, prof, z1), (x0, prof, z0)], PIERRE_OMBRE)
        for j in range(baies + 1):                              # doubleaux
            y = min(max(prof * j / baies, 0.16), prof - 0.16)
            H.poly([(u0, y - 0.16, w0), (u1, y - 0.16, w1), (u1, y + 0.16, w1), (u0, y + 0.16, w0)], "marbre")
            H.poly([(x1, y - 0.16, z1), (u1, y - 0.16, w1), (u0, y - 0.16, w0), (x0, y - 0.16, z0)][::-1], PIERRE)
            H.poly([(x1, y + 0.16, z1), (u1, y + 0.16, w1), (u0, y + 0.16, w0), (x0, y + 0.16, z0)], PIERRE)
        if 0 < k < n - 1 and k % 2 == 0:                        # caissons : un creux plus clair, peint
            for j in range(baies):
                y0, y1 = prof * j / baies + 0.34, prof * (j + 1) / baies - 0.34
                (c0, d0), (c1, d1) = arc(-0.012, k + 0.12), arc(-0.012, k + 0.88)
                H.poly([(c0, y0, d0), (c1, y0, d1), (c1, y1, d1), (c0, y1, d0)], "sable")
    for y in (prof * 0.3, prof * 0.7):
        lanterne_suspendue(H, 0, y, zs + fl - 1.12, zs + fl)
    # dalles sous la voûte, sous le goudron de la route (0,04)
    nx, ny = 11, 9
    for i in range(nx):
        for j in range(ny):
            x0, y0 = -a + 0.02 + (2 * a - 0.04) * i / nx, -1.15 + (prof + 1.6) * j / ny
            P.T = avant
            P.poly([(x0, y0, 0.032), (x0 + (2 * a - 0.04) / nx - 0.025, y0, 0.032), (x0 + (2 * a - 0.04) / nx - 0.025, y0 + (prof + 1.6) / ny - 0.025, 0.032), (x0, y0 + (prof + 1.6) / ny - 0.025, 0.032)], R.choice(("pave", "pave3", "granit", "pave2")))
    for x, z in ((4.0, 19.4), (4.0, 21.8)):
        lumiere(x, z, "or", 7.5, 3.2)
    for z in (16.6, 24.2):
        lumiere(4.0, z, "or", 6.0, 1.8)
    bas, haut, plat = B.objet("passagePhysicalFixed__passage"), H.objet("refHaut__passage"), P.objet("passagePlat__passage")
    plat["ombre"] = 0
    # le nom du jeu, sur les deux faces ; il s'efface avec les étages
    lettres = []
    for y, tour in ((0.0, 0.0), (prof, math.pi)):
        mots = EN.relief("LE MONDE DE YANI", "YANI'S WORLD", 0.62, col="enseigneCreme", fond="emailBleu", larg=7.4, haut=0.72, fonte="slab", depth=0.05, ecart=0.03, contour=0.04)
        put(mots, (0, y - math.cos(tour) * 0.09, (zf0 + zf1) / 2), tour)
        put(mots, (0, 0, 0), rz)
        lettres += mots
    groupes = {lg: [q for q in lettres if q.get("langue") == lg] for lg in ("Fr", "En")}  # avant toute fusion
    plaque = merge("hautPlaque__passage", [q for q in lettres if not q.get("langue")])
    plaque.parent = haut
    for lg, groupe in groupes.items():
        o = merge(f"langue{lg}0__passage", groupe)
        o["langue"] = lg
        o.parent = haut
    pile = L / 2 - a
    cols = [((pile, prof, 5.0), (s * (a + pile / 2), -prof / 2, 2.0), 0) for s in (-1, 1)]
    cols.append(((L, prof, faite - zs - fl), (0, -prof / 2, (faite + zs + fl) / 2), 0))
    return racine("passage", gx, gz, [bas, haut, plat], cols, rayon=11, rangee=1, facade=1, largeur=L, profondeur=prof,
                  hauteur=round(faite, 2), rotation=rz, mur=0, sol=3.2)


# ------------------------------------------------------------------ le CV : un livre ouvert, au centre de la rosace

PAGE_L, PAGE_H = 2.75, 3.85              # une page ; l'image couvre les deux (static/yani/affiches/livre-*.webp)


def livre():
    """livre géant ouvert, sur un socle allongé à deux marches fleuri ; les deux mêmes pages au nord et au sud. Le socle
    est étroit : une voiture passe entre lui et la statue, ou devant le paddock.
    Concept : correctifs/captures-cv-10/ref/cv-livre.png."""
    R = random.Random(9)
    c = LAYOUT["affiches"]["cv"]
    rz = math.radians(c["angle"])
    tourne = repere(0, 0, rz)
    F = Fab()
    F.T = tourne
    I = [Fab(), Fab()]

    def stade(hx, r, m=8):
        return [(hx + r * math.cos(t), r * math.sin(t)) for t in (math.pi * (k / m - 0.5) for k in range(m + 1))] + \
               [(-hx - r * math.cos(t), -r * math.sin(t)) for t in (math.pi * (k / m - 0.5) for k in range(m + 1))]
    for hx, r, z0, z1, col, bord in ((1.9, 1.36, -0.1, 0.2, "granitClair", "granit"), (1.85, 1.16, 0.2, 0.48, "marbre", PIERRE)):
        S = stade(hx, r)
        for (ax, ay), (bx, by) in zip(S, S[1:] + S[:1]):
            F.poly([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], bord)
        F.poly([(x, y, z1) for x, y in S], col)
    F.bx(-1.9, 1.9, -0.42, 0.42, 0.48, 0.74, PIERRE, "flrbt")
    zb = 0.86
    zh = zb + PAGE_H
    xc = PAGE_L + 0.16                                     # demi-largeur de la couverture
    F.bx(-xc, xc, -0.09, 0.09, zb - 0.14, zh + 0.14, "bleuNuit", "flrbtu")
    F.bx(-0.16, 0.16, -0.13, 0.13, zb - 0.16, zh + 0.16, "bleuNuit", "flrbtu")
    for s in (-1, 1):                                      # filet et coins de laiton
        F.bx(s * xc - 0.03, s * xc + 0.03, -0.11, 0.11, zb - 0.17, zh + 0.17, "laiton", "flrbtu")
        for z in (zb - 0.14, zh + 0.14):
            F.bx(min(0, s * xc), max(0, s * xc), -0.11, 0.11, z - 0.03, z + 0.03, "laiton", "fbtu")
            u0, u1 = sorted((s * xc, s * (xc - 0.42)))
            v0, v1 = (z, z + 0.42) if z < 2 else (z - 0.42, z)
            F.bx(u0, u1, -0.13, 0.13, v0, v1, "laiton", "fblrtu")
    galbe = lambda u: 0.1 + 0.46 * (1 - math.exp(-7 * u)) * (1 - 0.5 * u)  # noqa: E731  # profondeur de la page, du pli (0) au bord (1)
    m = 14
    U = [(k / m) ** 1.5 for k in range(m + 1)]
    for face, sens in ((0, 1), (1, -1)):
        T = tourne if sens > 0 else repere(0, 0, rz + math.pi)
        F.T = I[face].T = T
        for s in (-1, 1):
            for u0, u1 in zip(U, U[1:]):
                x0, x1 = s * u0 * PAGE_L, s * u1 * PAGE_L
                y0, y1 = -galbe(u0), -galbe(u1)
                q = [(x0, y0, zb), (x1, y1, zb), (x1, y1, zh), (x0, y0, zh)]
                uv = [(0.5 + x / PAGE_L / 2, v) for x, v in ((x0, 0), (x1, 0), (x1, 1), (x0, 1))]
                I[face].poly(q if s > 0 else q[::-1], "image", uv if s > 0 else uv[::-1])
                # tranches du haut et du bas : trois cahiers de tons voisins
                for j, col in enumerate(("marbreVeine", "creme", "marbre2")):
                    a0, a1 = [-(0.09 + (galbe(u) - 0.09) * j / 3) for u in (u0, u1)]
                    b0, b1 = [-(0.09 + (galbe(u) - 0.09) * (j + 1) / 3) for u in (u0, u1)]
                    h = [(x0, b0, zh), (x1, b1, zh), (x1, a1, zh), (x0, a0, zh)]
                    F.poly(h if s > 0 else h[::-1], col)
                    b = [(x0, a0, zb), (x1, a1, zb), (x1, b1, zb), (x0, b0, zb)]
                    F.poly(b if s > 0 else b[::-1], col)
            x = s * PAGE_L
            for j in range(6):                             # tranche du côté
                a0, a1 = [-(0.09 + (galbe(1) - 0.09) * q / 6) for q in (j, j + 1)]
                q = [(x, a1, zb), (x, a0, zb), (x, a0, zh), (x, a1, zh)]
                F.poly(q if s > 0 else q[::-1], ("creme", "marbreVeine")[j % 2])
        # lampes de lecture en laiton, une par page
        for x in (-PAGE_L / 2, PAGE_L / 2):
            pts = [(-0.02, zh + 0.14), (-0.1, zh + 0.5), (-0.45, zh + 0.74), (-0.88, zh + 0.66)]
            for (ya, za), (yb, zb_) in zip(pts, pts[1:]):
                for e in (-1, 1):
                    q = [(x + e * 0.028, ya, za - 0.028), (x + e * 0.028, yb, zb_ - 0.028), (x + e * 0.028, yb, zb_ + 0.028), (x + e * 0.028, ya, za + 0.028)]
                    F.poly(q if e < 0 else q[::-1], "laiton")
                F.poly([(x - 0.028, ya, za + 0.028), (x - 0.028, yb, zb_ + 0.028), (x + 0.028, yb, zb_ + 0.028), (x + 0.028, ya, za + 0.028)][::-1], "laiton")
                F.poly([(x - 0.028, ya, za - 0.028), (x - 0.028, yb, zb_ - 0.028), (x + 0.028, yb, zb_ - 0.028), (x + 0.028, ya, za - 0.028)], "laiton")
            tournee(F, x, -0.94, [(0.3, zh + 0.36), (0.24, zh + 0.54), (0.1, zh + 0.68), (0.05, zh + 0.74)], "laiton", 9)
            F.poly([(x + 0.27 * math.cos(-2 * math.pi * k / 9), -0.94 + 0.27 * math.sin(-2 * math.pi * k / 9), zh + 0.37) for k in range(9)], LAMPE)
        # ruban marque-page, du pli au socle
        for (ya, za), (yb, zb_) in (((-0.14, zb + 0.1), (-0.5, 0.78)), ((-0.5, 0.78), (-0.56, 0.5)), ((-0.56, 0.5), (-1.02, 0.5))):
            F.poly([(-0.12, yb, zb_), (0.12, yb, zb_), (0.12, ya, za), (-0.12, ya, za)], "veloRouge")
        # massif : hortensias et lavandes, le milieu reste libre pour le ruban
        for s in (-1, 1):
            for k in range(8):
                x = s * (0.55 + k * 0.32)
                y = -0.86 + 0.3 * max(0, (k - 5) / 3) + R.uniform(-0.05, 0.05)
                if k % 3 == 1:
                    for j in range(4):
                        tournee(F, x + R.uniform(-0.12, 0.12), y + R.uniform(-0.1, 0.1), [(0.02, 0.46), (0.06, 0.72), (0.045, 0.95), (0.01, 1.08)], R.choice(("lavande", "lavande", "violet" if "violet" in IDX else "lavande")), 5)
                    boule(F, x, y, 0.55, 0.17, ("vertFonce", "feuille"), R, n=6, m=3)
                else:
                    boule(F, x, y, 0.66 + R.uniform(-0.04, 0.05), 0.21, (R.choice(("rose", "blanc", "blanc")),) * 3 + ("rose",), R, n=7, m=4)
                    boule(F, x, y - 0.06, 0.52, 0.2, ("vertFonce", "feuille"), R, n=6, m=3)
    F.T = lambda x, y, z: (x, y, z)
    ob = F.objet("cvPhysicalFixed__cv")
    images = [I[0].objet("imageDos__cv"), I[1].objet("imageAffiche__cv")]
    points = [empty("refPointCv__cv", tourne(0, s * 2.3, 0.4)) for s in (1, -1)]
    points[1].name = "refPointCv__cv.001"
    zone = empty("refZoneBounding__cv", (0, 0, 1), (9, 9, 9))
    for s in (-1, 1):
        for x, y, r, f in ((0, 1.8, 6.0, 2.0), (-2.0, 1.5, 3.2, 1.2), (2.0, 1.5, 3.2, 1.2)):
            lx, ly, _ = tourne(x, s * y, 0)
            lumiere(c["x"] + lx, c["z"] - ly, "or", r, f)
    return racine("cv", c["x"], c["z"], [ob, *images, *points, zone],
                  [((3.8, 2.72, 0.5), (0, 0, 0.23), rz), ((2 * xc, 1.1, zh), (0, 0, zh / 2), rz)],
                  [(1.36, 0.5, tourne(s * 1.9, 0, 0.23)) for s in (-1, 1)], rayon=15)


def main():
    reset()
    for m in (VITRE, VITRE_B, LAMPE):
        materiau_repli(m)
    roots = [
        rangee("rangOuest", -15.7, 8.6, math.pi / 2, ["sable", "terre", "creme", "rose"], 2.7, 3),
        rangee("rangSudOuest", -8.6, 18.3, math.pi, ["creme", "rose", "ocre", "terre"], 4.0, 8, trottoir=1.7),
        rangee("rangSudEst", 16.6, 18.3, math.pi, ["sable", "pierre", "creme", "rose"], 4.0, 21, trottoir=1.7),
        passage(),
        livre(),
        statue(-5.1, 11.0, math.pi / 2),
        mobilier(),
    ]
    export(os.path.join(ROOT, "static", "yani", "bellecour.glb"), roots)
    write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
    ecrire_lumieres("bellecour")


main()
