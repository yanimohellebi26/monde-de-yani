"""
Les spots du sprint 3 (biomes) et les essences modelées : jardin zen et bassin koï, drive-in, quai des
bouquinistes et kiosque à musique, moulin à eau, crique, arbre géant et balançoire, belvédère aux jumelles,
potager, constellations dorées près de l'observatoire, palmiers et cyprès de la crique.

    python3 scripts/gen_layout.py && python3 scripts/terrain.py     # écrivent layout.json et genere.json
    blender -b --factory-startup --python blender/biomes.py          # ou scripts/blender-runpod.sh '…'
    ./scripts/compresser-yani.sh

Écrit static/yani/biomes.glb, chargé par sources/yani/Biomes.js. Chaque racine est une zone qui se charge comme
un bâtiment (sources/yani/Batiments.js, option decor) : un maillage physique fixe avec ses boîtes de collision,
un maillage visuel, un maillage plat sans ombre, des repères. Deux pièces bougent dans le jeu : « refRoue »
(la roue du moulin, qui tourne autour de son x local) et « refBalancoire » (pivot sur la branche, se balance
autour de son x local).

Positions : layout.json (clé spots), hauteurs du sol : genere.json (sols : la grille physique autour de chaque
spot ; buttes : hauteur du plateau des buttes ; vegetation : palmiers et cyprès). Couleurs : cases 192 à 239
(blender/palette_biomes.py).

APERCU=dossier : écrit aussi des rendus de contrôle dans ce dossier.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from formes import tour, tuyau  # noqa: E402
from lib import (IDX, LUMINEUX, ROOT, box, collider, colorize, cyl, ecrire_lumieres, empty, export, gable, glow,  # noqa: E402
                 langues, lumiere, merge, new_object, put, reset, sphere, texte2, torus, tris, tube, write_palette)
import palette_biomes  # noqa: E402,F401 — cases 192 à 239

LAYOUT = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
GEN = json.load(open(os.path.join(ROOT, "blender", "genere.json")))
SPOTS = LAYOUT["spots"]
EAU = -0.3            # surface de l'eau (sources/Game/Water.js)
R = random.Random(23)


# ------------------------------------------------------------------ sol

def sol(spot, x, z):
    """hauteur du sol physique (grille de 1,5 m de genere.json, bilinéaire) au point (x, z) du jeu"""
    g = GEN["sols"][spot]
    h = g["h"]
    fi, fj = (x - g["x0"]) / g["pas"], (z - g["z0"]) / g["pas"]
    i, j = max(0, min(len(h[0]) - 2, int(fi))), max(0, min(len(h) - 2, int(fj)))
    u, v = min(1.0, max(0.0, fi - i)), min(1.0, max(0.0, fj - j))
    return h[j][i] * (1 - u) * (1 - v) + h[j][i + 1] * u * (1 - v) + h[j + 1][i] * (1 - u) * v + h[j + 1][i + 1] * u * v


class Zone:
    """une racine : pièces physiques, visuelles, plates (sans ombre), collisions, repères, pièces qui bougent.
    Coordonnées locales Blender : (x - gx, -(z - gz), hauteur - y0)."""

    def __init__(self, nom, gx, gz, y0=0.0, spot=None):
        self.nom, self.gx, self.gz, self.y0, self.spot = nom, gx, gz, y0, spot
        self.dur, self.deco, self.plat, self.cols, self.tubes, self.refs, self.mobiles = [], [], [], [], [], [], []

    def loc(self, x, z, h=0.0):
        """point du jeu (x, z), h au-dessus du sol (si la zone a un spot) ou de y0"""
        base = sol(self.spot, x, z) - self.y0 if self.spot else 0.0
        return (x - self.gx, -(z - self.gz), base + h)

    def h(self, x, z):
        """hauteur locale du sol au point (x, z) du jeu"""
        return sol(self.spot, x, z) - self.y0 if self.spot else 0.0

    def solide(self, size, loc, rz=0.0):
        self.cols.append((size, loc, rz))

    def tronc(self, r, h, loc):
        self.tubes.append((r, h, loc))

    def lum(self, x, y, couleur="chaud", rayon=5.0, force=1.0):
        """lumière au sol la nuit, en coordonnées locales (Blender) de la zone"""
        lumiere(self.gx + x, self.gz - y, couleur, rayon, force)

    def bouge(self, nom, parts, loc, rz=0.0):
        """pièce animée par le jeu : construite autour de l'origine (son pivot), posée en loc, tournée de rz"""
        self.mobiles.append((nom, parts, loc, rz))

    def build(self, rayon_vue):
        root = empty(self.nom, (self.gx, -self.gz, self.y0))
        tops = []
        for k, o in enumerate(langues([self.dur, self.deco, self.plat])):
            o.name = f"langue{o['langue']}{k}__{self.nom}"
            tops.append(o)
        if self.dur:
            dur = merge(f"{self.nom}PhysicalFixed__{self.nom}", self.dur)
            for size, loc, rz in self.cols:
                collider(dur, size, loc, rz if isinstance(rz, tuple) else (0, 0, rz))
            for r, h, loc in self.tubes:
                tube(dur, r, h, loc)
            tops.append(dur)
        if self.deco:
            tops.append(merge(f"{self.nom}Deco__{self.nom}", self.deco))
        if self.plat:
            plat = merge(f"{self.nom}Plat__{self.nom}", self.plat)
            plat["ombre"] = 0
            tops.append(plat)
        for nom, parts, loc, rz in self.mobiles:
            o = merge(f"ref{nom}__{self.nom}", parts)
            o.location = loc
            o.rotation_euler = (0, 0, rz)
            tops.append(o)
        tops.append(empty(f"refZoneFrustum__{self.nom}", (0, 0, 0), (rayon_vue,) * 3))
        for nom, loc in self.refs:
            tops.append(empty(f"ref{nom}__{self.nom}", loc))
        for o in tops:
            o.parent = root
            o.matrix_parent_inverse.identity()
        n = sum(tris(o) for o in tops if o.type == "MESH")
        print(f"{self.nom:14s} {n:6d} triangles, collisions {len(self.cols) + len(self.tubes)}")
        return root


# ------------------------------------------------------------------ petites formes

def tourne(x, y, rz):
    return (math.cos(rz) * x - math.sin(rz) * y, math.sin(rz) * x + math.cos(rz) * y)


def rocher(nom, taille, loc, col="pierreZen", ecrase=0.7):
    o = sphere(nom, 1.0, (0, 0, 0), col, subdiv=1, smooth=False,
               scale=(taille * R.uniform(1.0, 1.4), taille * R.uniform(0.8, 1.1), taille * ecrase * R.uniform(0.8, 1.1)))
    for v in o.data.vertices:
        v.co *= R.uniform(0.86, 1.1)
    o.location = loc
    o.rotation_euler = (R.uniform(-0.12, 0.12), R.uniform(-0.12, 0.12), R.uniform(0, math.tau))
    return o


def _tri(nom, pts, col):
    """triangle visible des deux côtés"""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(p) for p in pts])
    bm.faces.new([bm.verts.new(p) for p in pts[::-1]])
    ob = new_object(nom, bm)
    colorize(ob, col)
    return ob


def guirlande(a, b, h, n=9, fleche_=0.4, mat="emissiveOrangeRadialGradient", za=None, zb=None):
    """fil d'ampoules entre deux points (x, y), accroché à la hauteur h (ou za et zb à chaque bout)"""
    za = h if za is None else za
    zb = h if zb is None else zb
    p = []
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    rz = math.atan2(dy, dx)

    def z_(t):
        return za + (zb - za) * t - fleche_ * 4 * t * (1 - t)
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        tm = (t0 + t1) / 2
        z0, z1 = z_(t0), z_(t1)
        p.append(box("fil", (L / n * 1.03, 0.015, 0.015), (a[0] + dx * tm, a[1] + dy * tm, (z0 + z1) / 2), "noir",
                     rot=(0, -math.atan2(z1 - z0, L / n), rz)))
        p.append(sphere("ampoule", 0.075, (a[0] + dx * tm, a[1] + dy * tm, (z0 + z1) / 2 - 0.09), mat=mat, subdiv=1))
    return p


def lanterne_or(x, y, z=0.0, h=2.3):
    """lanterne noire coiffée d'or (celles des ponts), allumée la nuit"""
    p = [cyl("mat", 0.065, h, (x, y, z + h / 2), "noir", verts=8),
         cyl("socle", 0.2, 0.3, (x, y, z + 0.15), "pierreFonce", verts=8, r2=0.14),
         box("fond", (0.34, 0.34, 0.05), (x, y, z + h - 0.08), "noir"),
         glow("feu", (0.24, 0.24, 0.32), (x, y, z + h + 0.12), "emissiveLanterne"),
         box("chapeau", (0.46, 0.46, 0.07), (x, y, z + h + 0.33), "or", bevel=0.02),
         cyl("pointe", 0.1, 0.2, (x, y, z + h + 0.46), "or", verts=6, r2=0.0)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("montant", (0.045, 0.045, 0.42), (x + sx * 0.15, y + sy * 0.15, z + h + 0.12), "noir"))
    return p


def banc(x, y, z, rz, col="bois"):
    """banc de bois à dossier, face -y avant rotation"""
    p = [box("assise", (1.7, 0.45, 0.07), (0, 0, 0.45), col, bevel=0.015),
         box("dossier", (1.7, 0.06, 0.38), (0, 0.22, 0.74), col, bevel=0.015, rot=(math.radians(-10), 0, 0))]
    for sx in (-0.72, 0.72):
        p.append(box("pied", (0.07, 0.42, 0.43), (sx, 0, 0.215), "noir"))
    return put(p, (x, y, z), rz)


# ------------------------------------------------------------------ palmier et cyprès

def palmier(x, y, z, rz, taille=1.0, pres=None):
    """tronc courbe en anneaux, couronne de palmes tombantes, trois noix de coco"""
    H = 5.6 * taille
    pench = R.uniform(0.6, 1.3) * taille
    n = 7
    pts = [(math.sin(t * 1.3) * pench * t ** 1.6 / 1.3, 0, H * t) for t in (k / n for k in range(n + 1))]
    p = [tuyau("tronc", pts, [0.24 * taille - 0.08 * taille * k / n for k in range(n + 1)], "troncPalmier", seg=7)]
    for k in range(1, n, 2):
        p.append(torus("anneau", 0.2 * taille - 0.06 * taille * k / n, 0.035, pts[k], "noixCoco", major=8, minor=4))
    top = Vector(pts[-1])
    for i in range(8):
        a = i / 8 * math.tau + R.uniform(-0.2, 0.2)
        L = R.uniform(2.1, 2.7) * taille
        d = Vector((math.cos(a), math.sin(a), 0))
        chemin = [top + d * (L * t) + Vector((0, 0, 0.55 * L * t - 1.3 * L * t * t)) for t in (0, 0.25, 0.5, 0.75, 1.0)]
        col = ("palme", "palmeClaire", "palmeFonce")[i % 3]
        # une palme : un ruban plat qui s'affine
        p.append(ruban("palme", chemin, [0.3 * taille, 0.42 * taille, 0.36 * taille, 0.22 * taille, 0.03], col))
    for i in range(3):
        a = i / 3 * math.tau + 0.4
        p.append(sphere("coco", 0.13 * taille, (top.x + math.cos(a) * 0.22 * taille, top.y + math.sin(a) * 0.22 * taille, top.z - 0.2 * taille),
                        "noixCoco", subdiv=1))
    return put(p, (x, y, z), rz), (pts[-1][0], pts[-1][1])


def ruban(nom, chemin, largeurs, col):
    """feuille : bande pliée en V le long du chemin, de la largeur donnée à chaque point, visible des deux côtés"""
    bm = bmesh.new()
    for dessous in (0.0, 0.012):        # deux nappes (dessus, dessous) : la feuille se voit des deux côtés
        rangs = []
        for i, (p, w) in enumerate(zip(chemin, largeurs)):
            d = (chemin[min(i + 1, len(chemin) - 1)] - chemin[max(i - 1, 0)]).normalized()
            cote = Vector((-d.y, d.x, 0)).normalized() * (w / 2)
            bas = Vector((0, 0, dessous))
            rangs.append([bm.verts.new(p - cote - Vector((0, 0, w * 0.18)) - bas), bm.verts.new(p - bas),
                          bm.verts.new(p + cote - Vector((0, 0, w * 0.18)) - bas)])
        for a, b in zip(rangs, rangs[1:]):
            for k in range(2):
                if dessous:
                    bm.faces.new((b[k], b[k + 1], a[k + 1], a[k]))
                else:
                    bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    ob = new_object(nom, bm)
    colorize(ob, col)
    return ob


def cypres(x, y, z, rz, taille=1.0):
    """fuseau sombre et haut sur un tronc court"""
    H = 6.2 * taille
    profil = [(0.0, 0.5), (0.55, 0.9), (0.85, 1.8), (0.9, 2.8), (0.8, 3.9), (0.6, 4.9), (0.32, 5.7), (0.0, H)]
    p = [cyl("tronc", 0.14 * taille, 0.9, (0, 0, 0.45), "ecorceGeant", verts=6),
         tour("cypres", [(r * taille, h * taille if h != H else H) for r, h in profil], col="cypres", seg=9)]
    return put(p, (x, y, z), rz)


# ------------------------------------------------------------------ jardin zen

def zen():
    S = SPOTS["zen"]
    Z = Zone("zen", S["x"], S["z"], 0.0, "zen")
    cx, cz = S["x"], S["z"]
    koi = next(g for g in LAYOUT["lagunes"] if g["id"] == "koi")["pts"]

    # pont rouge en arc du nord au sud, au milieu du bassin
    bx = cx - 0.3
    z0, z1 = cz - 3.6, cz + 3.6
    L = z1 - z0
    fl = 0.75
    n = 8
    bas = Z.h(bx, z0)
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        h0, h1 = bas + 0.12 + fl * 4 * t0 * (1 - t0), bas + 0.12 + fl * 4 * t1 * (1 - t1)
        za, zb = z0 + L * t0, z0 + L * t1
        mx, my, mh = bx - cx, -((za + zb) / 2 - cz), (h0 + h1) / 2
        # le tablier monte vers le nord (+y de Blender) quand le jeu va vers le sud : pente vue depuis +y
        pente = -math.atan2(h1 - h0, L / n)
        Z.dur.append(box("tablier", (1.5, L / n * 1.04, 0.12), (mx, my, mh), "rougePont", rot=(pente, 0, 0)))
        Z.solide((1.5, L / n * 1.06, 0.16), (mx, my, mh - 0.02), (pente, 0, 0))
    # garde-corps : deux lisses qui suivent l'arc, poteaux aux deux bouts et au milieu
    for sx in (-0.7, 0.7):
        rail = [(bx - cx + sx, -(z0 + L * t - cz), bas + 0.12 + fl * 4 * t * (1 - t) + 0.75) for t in (k / 10 for k in range(11))]
        Z.dur.append(tuyau("lisse", rail, 0.05, "rougePont", seg=6))
        rail2 = [(x_, y_, h_ - 0.38) for x_, y_, h_ in rail]
        Z.deco.append(tuyau("lisse2", rail2, 0.03, "rougePontFonce", seg=5))
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            hh = bas + 0.12 + fl * 4 * t * (1 - t)
            Z.dur.append(box("poteau", (0.1, 0.1, 0.85), (bx - cx + sx, -(z0 + L * t - cz), hh + 0.42), "rougePontFonce"))
            if t in (0.0, 1.0):
                Z.deco.append(cyl("giboshi", 0.07, 0.14, (bx - cx + sx, -(z0 + L * t - cz), hh + 0.92), "or", verts=8, r2=0.0))

    # torii à l'entrée nord (du côté de la route)
    tx, tz = cx - 0.3, cz - 5.4
    tl = Z.loc(tx, tz)
    for sx in (-1.25, 1.25):
        Z.dur.append(cyl("pilier", 0.13, 2.7, (tl[0] + sx, tl[1], tl[2] + 1.35), "rougePont", verts=10))
        Z.deco.append(cyl("pied", 0.17, 0.25, (tl[0] + sx, tl[1], tl[2] + 0.12), "noir", verts=10))
        Z.tronc(0.16, 2.7, (tl[0] + sx, tl[1], tl[2] + 1.35))
    Z.dur.append(box("nuki", (2.9, 0.12, 0.16), (tl[0], tl[1], tl[2] + 2.15), "rougePont"))
    Z.dur.append(box("kasagi", (3.6, 0.26, 0.18), (tl[0], tl[1], tl[2] + 2.72), "noir", bevel=0.03))
    Z.dur.append(box("shimaki", (3.3, 0.22, 0.12), (tl[0], tl[1], tl[2] + 2.58), "rougePont"))

    # lanterne de pierre (tōrō), allumée la nuit
    lx, lz = cx + 3.6, cz - 2.9
    l = Z.loc(lx, lz)
    Z.dur += [cyl("base", 0.36, 0.2, (l[0], l[1], l[2] + 0.1), "pierreZen", verts=6),
              cyl("fut", 0.13, 0.7, (l[0], l[1], l[2] + 0.55), "pierreZen", verts=6),
              cyl("plateau", 0.33, 0.12, (l[0], l[1], l[2] + 0.96), "pierreZenFonce", verts=6),
              glow("feu", (0.3, 0.3, 0.28), (l[0], l[1], l[2] + 1.17), "emissiveLanterne"),
              cyl("toit", 0.5, 0.3, (l[0], l[1], l[2] + 1.45), "pierreZenFonce", verts=6, r2=0.08),
              sphere("hoju", 0.08, (l[0], l[1], l[2] + 1.66), "pierreZen", subdiv=1)]
    Z.tronc(0.3, 1.6, (l[0], l[1], l[2] + 0.8))
    Z.lum(l[0], l[1], "chaud", 3.2, 0.5)

    # gravier ratissé à l'est, trois pierres dressées
    gx0, gx1, gz0, gz1 = cx + 3.9, cx + 7.3, cz - 1.0, cz + 4.4
    g = Z.loc((gx0 + gx1) / 2, (gz0 + gz1) / 2)
    Z.plat.append(box("gravier", (gx1 - gx0, gz1 - gz0, 0.04), (g[0], g[1], g[2] + 0.02), "gravierZen"))
    for k in range(9):
        zz = gz0 + 0.35 + k * (gz1 - gz0 - 0.7) / 8
        Z.plat.append(box("raie", (gx1 - gx0 - 0.3, 0.05, 0.02), (g[0], -(zz - cz), g[2] + 0.045), "gravierZenRaie"))
    Z.plat.append(box("bordure", (gx1 - gx0 + 0.2, 0.12, 0.08), (g[0], -(gz0 - cz) + 0.0, g[2] + 0.04), "pierreZenFonce"))
    for (px, pz, t) in ((cx + 5.0, cz + 0.8, 0.55), (cx + 6.4, cz + 2.9, 0.42), (cx + 5.6, cz + 3.4, 0.3)):
        q = Z.loc(px, pz)
        Z.dur.append(rocher("pierre", t, (q[0], q[1], q[2] + t * 0.3), "pierreZenFonce", ecrase=1.2))
        Z.deco.append(sphere("mousse", t * 0.9, (q[0], q[1], q[2] + 0.02), "mousseZen", subdiv=1, scale=(1.3, 1.3, 0.25)))
        Z.tronc(t * 0.9, 0.8, (q[0], q[1], q[2] + 0.4))

    # bambouseraie au sud-ouest
    for k in range(16):
        a, r = R.uniform(0, math.tau), R.uniform(0, 1.3)
        px, pz = cx - 4.4 + math.cos(a) * r, cz + 3.1 + math.sin(a) * r * 0.8
        q = Z.loc(px, pz)
        hh = R.uniform(3.0, 4.6)
        col = "bambou" if k % 3 else "bambouFonce"
        Z.deco.append(cyl("bambou", 0.055, hh, (q[0], q[1], q[2] + hh / 2), col, verts=5))
        for j in range(1, int(hh / 0.7)):
            Z.deco.append(cyl("noeud", 0.065, 0.04, (q[0], q[1], q[2] + j * 0.7), "bambouFonce", verts=5))
        for j in range(2):
            fa = R.uniform(0, math.tau)
            Z.deco.append(sphere("touffe", 0.32, (q[0] + math.cos(fa) * 0.25, q[1] + math.sin(fa) * 0.25, q[2] + hh - 0.2 - j * 0.6),
                                 "bambouFeuille", subdiv=1, scale=(1.4, 0.8, 0.55)))
    Z.tronc(1.2, 4.0, (*Z.loc(cx - 4.4, cz + 3.1)[:2], 2.0))

    # carpes koï et nénuphars à la surface du bassin
    kx = sum(p[0] for p in koi) / len(koi)
    kz = sum(p[1] for p in koi) / len(koi)
    for k, (dx, dz, a) in enumerate(((-1.6, -0.5, 0.4), (1.2, 0.3, 2.1), (-0.4, 0.9, 4.0), (2.0, -0.8, 5.2), (-2.4, 0.6, 1.2))):
        q = (kx + dx - cx, -(kz + dz - cz), EAU + 0.015)
        Z.deco.append(sphere("koi", 0.26, (0, 0, 0), "koiOrange" if k % 2 == 0 else "koiBlanc", subdiv=1, scale=(1.0, 0.36, 0.14)))
        Z.deco.append(sphere("tache", 0.12, (0.06, 0, 0.02), "koiBlanc" if k % 2 == 0 else "koiOrange", subdiv=1, scale=(1.0, 0.7, 0.4)))
        Z.deco.append(cyl("queue", 0.1, 0.03, (-0.3, 0, 0), "koiOrange", verts=3))
        put(Z.deco[-3:], q, a)
    for dx, dz, r in ((1.8, 1.0, 0.32), (2.4, 0.6, 0.24), (-2.6, -0.9, 0.3), (0.6, -1.2, 0.22), (-1.0, 1.5, 0.26)):
        Z.plat.append(cyl("nenuphar", r, 0.02, (kx + dx - cx, -(kz + dz - cz), EAU + 0.01), "nenuphar", verts=9))
    Z.plat.append(sphere("fleur", 0.07, (kx + 1.8 - cx, -(kz + 1.0 - cz), EAU + 0.06), "rose", subdiv=1))
    # pas japonais vers la lanterne
    for k in range(4):
        q = Z.loc(cx + 2.4 + k * 0.7, cz - 3.9 + k * 0.25)
        Z.plat.append(cyl("pas", 0.3, 0.06, (q[0], q[1], q[2] + 0.03), "pierreZen", verts=7))
    return Z.build(16)


# ------------------------------------------------------------------ drive-in

def drivein():
    S = SPOTS["drivein"]
    Z = Zone("drivein", S["x"], S["z"], 0.0, "drivein")
    E = S["ecran"]
    # écran : portique sombre, toile posée par le jeu (sources/yani/DriveIn.js) ; on construit face au sud (-y),
    # puis on tourne de l'angle de l'écran (sens antihoraire de Blender)
    ex, ey, eh = E["x"] - S["x"], -(E["z"] - S["z"]), Z.h(E["x"], E["z"])
    W, H, bas = E["largeur"], E["hauteur"], E["bas"]
    rz = math.radians(E["angle"])
    p = [box("cadre", (W + 0.5, 0.3, 0.25), (0, 0.12, bas - 0.12), "portique"),
         box("cadre", (W + 0.5, 0.3, 0.25), (0, 0.12, bas + H + 0.12), "portique"),
         box("cadre", (0.25, 0.3, H + 0.5), (-W / 2 - 0.12, 0.12, bas + H / 2), "portique"),
         box("cadre", (0.25, 0.3, H + 0.5), (W / 2 + 0.12, 0.12, bas + H / 2), "portique"),
         box("dos", (W, 0.08, H), (0, 0.2, bas + H / 2), "portique"),
         box("socle", (W + 1.2, 0.9, 0.35), (0, 0.4, 0.17), "pierreMoulin", bevel=0.03)]
    for sx in (-W / 2 + 0.4, -W / 6, W / 6, W / 2 - 0.4):
        p.append(box("pied", (0.22, 0.22, bas + H + 0.2), (sx, 0.55, (bas + H + 0.2) / 2), "portique"))
        p.append(box("jambe", (0.14, 0.14, (bas + H) * 1.05), (sx, 1.4, (bas + H) / 2 - 0.1), "portique",
                     rot=(math.radians(-17), 0, 0)))
    # bandeau lumineux au-dessus de l'écran
    # sprint 4 (enseignes) : lettres découpées rétroéclairées (avant : rouge lumineux). Sprint 5 : crème sur rouge
    # brique, le rouge sur crème ne se lisait plus de jour
    import enseignes as EN
    p += put(EN.relief("DRIVE-IN", "DRIVE-IN", 0.62, col="enseigneCreme", fond="emailRouge", larg=4.2, haut=0.85, fonte="slab"), (0, 0.04, bas + H + 0.62))
    for k in range(14):
        p.append(sphere("ampoule", 0.06, (-2.0 + k * 4.0 / 13, -0.04, bas + H + 0.16), mat="emissiveLanterne", subdiv=1))
    put(p, (ex, ey, eh), rz)
    Z.dur += p
    Z.solide((W + 1.2, 1.0, bas + H + 0.4), (ex + tourne(0, 0.45, rz)[0], ey + tourne(0, 0.45, rz)[1], eh + (bas + H + 0.4) / 2), rz)

    # places de parking (traits blancs) et bornes-hautparleurs entre les places
    P_ = S["places"]
    n, lg, lng = P_["nombre"], P_["largeur"], P_["longueur"]
    for k in range(n + 1):
        x = P_["x"] - n * lg / 2 + k * lg
        q = Z.loc(x, P_["z"])
        Z.plat.append(box("trait", (0.12, lng, 0.02), (q[0], q[1], q[2] + 0.02), "blanc"))
        b = Z.loc(x, P_["z"] + lng / 2 + 0.6)
        Z.dur += [cyl("borne", 0.06, 1.05, (b[0], b[1], b[2] + 0.52), "portique", verts=6),
                  box("hautparleur", (0.34, 0.16, 0.24), (b[0], b[1], b[2] + 1.1), "zinc", bevel=0.02),
                  box("grille", (0.26, 0.02, 0.16), (b[0], b[1] + 0.09, b[2] + 1.1), "noir")]
        Z.tronc(0.1, 1.2, (b[0], b[1], b[2] + 0.6))
    # guirlandes en zigzag au-dessus de l'esplanade, sur six poteaux
    x0, x1 = S["x"] - S["demiX"] + 0.4, S["x"] + S["demiX"] - 0.4
    zs = [S["z"] - S["demiZ"] + 1.2, S["z"] - 1.0, S["z"] + S["demiZ"] - 3.4]
    poteaux = [(x, z) for z in zs for x in (x0, x1)]
    for x, z in poteaux:
        q = Z.loc(x, z)
        Z.dur.append(cyl("mat", 0.07, 3.6, (q[0], q[1], q[2] + 1.8), "portique", verts=8))
        Z.deco.append(sphere("pomme", 0.1, (q[0], q[1], q[2] + 3.64), "or", subdiv=1))
        Z.tronc(0.1, 3.6, (q[0], q[1], q[2] + 1.8))
    for (ax, az), (bx_, bz) in zip(poteaux, poteaux[1:]):
        qa, qb = Z.loc(ax, az), Z.loc(bx_, bz)
        Z.deco += guirlande(qa[:2], qb[:2], 0, n=10, fleche_=0.45, mat="emissiveLanterne", za=qa[2] + 3.45, zb=qb[2] + 3.45)
    for x, z in poteaux[::2]:
        q = Z.loc(x + S["demiX"] - 0.4, z)
        Z.lum(q[0], q[1], "chaud", 4.5, 0.55)

    # stand de pop-corn rayé rouge et crème, au nord de la pyramide
    pc = S["popcorn"]
    sx, sz = pc["x"] + 2.2, pc["z"] - 3.2
    q = Z.loc(sx, sz)
    st = [box("comptoir", (2.0, 1.0, 1.0), (0, 0, 0.5), "cremePop", bevel=0.03)]
    for k in range(5):
        st.append(box("raie", (0.2, 1.02, 1.0), (-0.8 + k * 0.4, 0, 0.5), "rougePop"))
    st += [box("plateau", (2.2, 1.15, 0.08), (0, 0, 1.04), "portique"),
           box("vitrine", (1.0, 0.6, 0.6), (0.3, 0, 1.38), "verreSerre"),
           sphere("popcorn", 0.24, (0.3, 0, 1.25), "cremePop", subdiv=1, scale=(1.6, 0.9, 0.6)),
           cyl("montant", 0.04, 1.3, (-0.95, -0.5, 1.7), "portique", verts=6),
           cyl("montant", 0.04, 1.3, (0.95, -0.5, 1.7), "portique", verts=6),
           cyl("montant", 0.04, 1.3, (-0.95, 0.5, 1.7), "portique", verts=6),
           cyl("montant", 0.04, 1.3, (0.95, 0.5, 1.7), "portique", verts=6)]
    for k in range(6):
        st.append(gable("auvent", 0.4, 1.3, 0.22, (-1.0 + 0.2 + k * 0.4, 0, 2.35), "rougePop" if k % 2 else "cremePop",
                        rot=(0, 0, 0)))
    st += texte2("enseignePop", "POP-CORN", "POPCORN", 0.26, (0, -0.52, 0.62), col="rougePop", depth=0.03)
    put(st, q, math.radians(20))
    Z.dur += st
    Z.solide((2.2, 1.2, 2.5), (q[0], q[1], q[2] + 1.25), math.radians(20))
    return Z.build(18)


# ------------------------------------------------------------------ quai des bouquinistes

def quai():
    S = SPOTS["quai"]
    Z = Zone("quai", S["x"], S["z"], 0.0, "quai")
    pts = S["parapet"]
    boites = []
    for (ax, az), (bx_, bz) in zip(pts, pts[1:]):
        L = math.hypot(bx_ - ax, bz - az)
        rz = math.atan2(-(bz - az), bx_ - ax)
        qa = Z.loc((ax + bx_) / 2, (az + bz) / 2)
        Z.dur.append(box("parapet", (L + 0.4, 0.42, 0.6), (qa[0], qa[1], qa[2] + 0.3), "pierreMoulin", rot=(0, 0, rz)))
        Z.dur.append(box("couvertine", (L + 0.5, 0.5, 0.08), (qa[0], qa[1], qa[2] + 0.64), "pierreZen", rot=(0, 0, rz)))
        Z.solide((L + 0.4, 0.45, 1.0), (qa[0], qa[1], qa[2] + 0.5), rz)
        k = 0.9
        while k < L - 1.0:
            boites.append((ax + (bx_ - ax) * k / L, az + (bz - az) * k / L, rz))
            k += 2.4
    # boîtes vertes des bouquinistes sur le parapet, couvercle ouvert, livres serrés
    for i, (x, z, rz) in enumerate(boites):
        q = Z.loc(x, z)
        b = [box("boite", (1.8, 0.5, 0.42), (0, 0, 0.89), "vertBouquin", bevel=0.02),
             box("couvercle", (1.8, 0.05, 0.62), (0, 0.33, 1.32), "vertBouquinFonce", rot=(math.radians(-18), 0, 0))]
        cols = ("rougePop", "cremePop", "bleuJumelles", "rucheMiel", "vertKiosque", "crepi", "rougePontFonce")
        x0 = -0.8
        while x0 < 0.8:
            e = R.uniform(0.05, 0.11)
            hh = R.uniform(0.22, 0.32)
            b.append(box("livre", (e, 0.26, hh), (x0 + e / 2, -0.02, 1.1 + hh / 2 - 0.02), cols[R.randrange(len(cols))]))
            x0 += e + 0.008
        put(b, q, rz)
        Z.dur += b
    # kiosque à musique : estrade octogonale, colonnes fines, toit de zinc et frise dorée
    K = S["kiosque"]
    kq = Z.loc(K["x"], K["z"])
    r = K["rayon"]
    Z.dur.append(cyl("estrade", r, 0.32, (kq[0], kq[1], kq[2] + 0.16), "pierreMoulin", verts=8, rot=(0, 0, math.radians(22.5))))
    Z.dur.append(cyl("plancher", r - 0.1, 0.04, (kq[0], kq[1], kq[2] + 0.34), "boisClair", verts=8, rot=(0, 0, math.radians(22.5))))
    Z.tronc(r, 0.32, (kq[0], kq[1], kq[2] + 0.16))
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        px, py = kq[0] + math.cos(a) * (r - 0.25), kq[1] + math.sin(a) * (r - 0.25)
        Z.dur.append(cyl("colonne", 0.07, 2.6, (px, py, kq[2] + 1.6), "vertKiosque", verts=8))
        Z.deco.append(cyl("chapiteau", 0.13, 0.12, (px, py, kq[2] + 2.86), "or", verts=8))
        Z.tronc(0.1, 2.6, (px, py, kq[2] + 1.6))
        b0, b1 = math.radians(22.5 + 45 * k), math.radians(22.5 + 45 * (k + 1))
        if k != 5:                    # l'entrée, côté nord-ouest
            mx = kq[0] + (math.cos(b0) + math.cos(b1)) / 2 * (r - 0.25)
            my = kq[1] + (math.sin(b0) + math.sin(b1)) / 2 * (r - 0.25)
            Z.deco.append(box("garde", (2 * (r - 0.25) * math.sin(math.radians(22.5)), 0.05, 0.06), (mx, my, kq[2] + 1.15), "vertKiosque",
                              rot=(0, 0, (b0 + b1) / 2 + math.pi / 2)))
    Z.deco.append(cyl("frise", r + 0.15, 0.3, (kq[0], kq[1], kq[2] + 3.05), "vertKiosque", verts=8, rot=(0, 0, math.radians(22.5)), caps=False))
    Z.deco.append(cyl("frise", r + 0.17, 0.06, (kq[0], kq[1], kq[2] + 2.92), "or", verts=8, rot=(0, 0, math.radians(22.5)), caps=False))
    Z.dur.append(cyl("toit", r + 0.45, 1.5, (kq[0], kq[1], kq[2] + 3.95), "zinc", verts=8, r2=0.12, rot=(0, 0, math.radians(22.5))))
    Z.deco.append(cyl("lanterneau", 0.22, 0.5, (kq[0], kq[1], kq[2] + 4.9), "vertKiosque", verts=8))
    Z.deco.append(cyl("pointe", 0.12, 0.6, (kq[0], kq[1], kq[2] + 5.4), "or", verts=8, r2=0.0))
    for k in range(8):
        a = math.radians(45 * k)
        Z.deco.append(sphere("ampoule", 0.07, (kq[0] + math.cos(a) * (r + 0.1), kq[1] + math.sin(a) * (r + 0.1), kq[2] + 2.85),
                             mat="emissiveLanterne", subdiv=1))
    Z.deco.append(glow("lustre", (0.35, 0.35, 0.3), (kq[0], kq[1], kq[2] + 2.9), "emissiveLanterne"))
    Z.lum(kq[0], kq[1], "chaud", 4.0, 0.7)
    # pupitres de musique sur l'estrade
    for k in range(3):
        a = math.radians(200 + k * 40)
        px, py = kq[0] + math.cos(a) * 1.1, kq[1] + math.sin(a) * 1.1
        pup = [cyl("tige", 0.02, 1.0, (0, 0, 0.84), "noir", verts=5),
               box("pupitre", (0.45, 0.03, 0.32), (0, 0, 1.38), "noir", rot=(math.radians(-25), 0, 0)),
               box("partition", (0.36, 0.01, 0.26), (0, -0.025, 1.39), "papier", rot=(math.radians(-25), 0, 0))]
        put(pup, (px, py, kq[2]), a + math.pi / 2)
        Z.deco += pup
    # table d'échecs et deux tabourets
    E = S["echecs"]
    eq = Z.loc(E["x"], E["z"])
    Z.dur += [cyl("pied", 0.09, 0.72, (eq[0], eq[1], eq[2] + 0.36), "pierreMoulin", verts=8),
              box("plateau", (0.9, 0.9, 0.08), (eq[0], eq[1], eq[2] + 0.76), "pierreZen", bevel=0.02)]
    for i in range(8):
        for j in range(8):
            if (i + j) % 2:
                Z.plat.append(box("case", (0.09, 0.09, 0.01), (eq[0] - 0.315 + i * 0.09, eq[1] - 0.315 + j * 0.09, eq[2] + 0.805), "vertBouquinFonce"))
    for k, (dx, dy, col) in enumerate(((-0.2, -0.27, "crepi"), (0.1, -0.27, "crepi"), (0.0, 0.27, "noir"), (0.2, 0.18, "noir"), (-0.25, 0.27, "noir"))):
        Z.deco.append(cyl("piece", 0.03, 0.08 + 0.03 * (k % 2), (eq[0] + dx, eq[1] + dy, eq[2] + 0.85), col, verts=6))
    for dy in (-0.85, 0.85):
        Z.dur.append(cyl("tabouret", 0.22, 0.45, (eq[0], eq[1] + dy, eq[2] + 0.225), "pierreMoulin", verts=8))
    Z.tronc(0.5, 0.8, (eq[0], eq[1], eq[2] + 0.4))
    # deux lanternes et un banc tourné vers l'eau
    for x, z in ((-52.0, -19.0), (-40.5, -21.2)):
        q = Z.loc(x, z)
        Z.dur += lanterne_or(q[0], q[1], q[2], 2.4)
        Z.tronc(0.2, 2.6, (q[0], q[1], q[2] + 1.3))
        Z.lum(q[0], q[1], "chaud", 4.0, 0.6)
    q = Z.loc(-45.0, -20.9)
    Z.dur += banc(q[0], q[1], q[2], math.radians(180 - 8))
    Z.solide((1.8, 0.55, 0.9), (q[0], q[1], q[2] + 0.45), math.radians(180 - 8))
    return Z.build(16)


# ------------------------------------------------------------------ moulin à eau

def moulin():
    S = SPOTS["moulin"]
    Z = Zone("moulin", S["x"], S["z"], 0.0, "moulin")
    M = S["roue"]
    # repère du moulin : u = le long du canal (sens du courant), n = de la berge vers l'eau
    ux, uz = M["courant"]
    nx, nz = -uz, ux
    if (M["x"] - S["x"]) * nx + (M["z"] - S["z"]) * nz < 0:
        nx, nz = -nx, -nz
    rz = math.atan2(-uz, ux)              # +x local = sens du courant (Blender : y = -z)
    # la maison, sur la berge
    mx, mz = S["x"] - nx * 1.6, S["z"] - nz * 1.6
    q = Z.loc(mx, mz)
    m = [box("soubassement", (3.6, 3.2, 0.9), (0, 0, 0.45), "pierreMoulin", bevel=0.04),
         box("murs", (3.4, 3.0, 2.0), (0, 0, 1.9), "crepi"),
         gable("toit", 3.4, 3.0, 1.5, (0, 0, 2.9), "tuile", overhang=0.3, rot=(0, 0, math.pi / 2)),
         box("cheminee", (0.4, 0.4, 0.9), (0.9, 0.6, 3.9), "pierreMoulin"),
         box("porte", (0.06, 0.9, 1.6), (-1.72, -0.4, 1.6), "boisFonce"),
         glow("fenetre", (0.6, 0.06, 0.6), (-0.8, 1.52, 2.1), "emissiveVitre"),
         glow("fenetre", (0.06, 0.6, 0.6), (-1.72, -0.5, 2.1), "emissiveVitre")]
    for sx in (-1.7, 1.7):
        m.append(box("colombage", (0.12, 3.05, 0.12), (sx, 0, 2.85), "boisFonce"))
    # n (vers l'eau) = -y local après rotation : la roue est du côté -y
    put(m, q, rz)
    Z.dur += m
    Z.solide((3.7, 3.3, 3.6), (q[0], q[1], q[2] + 1.8), rz)
    # la roue : axe le long de n, centre au-dessus de l'eau ; elle tourne dans le sens du courant
    R_, larg = 1.55, 0.8
    roue = []
    for sy in (-larg / 2, larg / 2):
        roue.append(torus("jante", R_, 0.06, (0, sy, 0), "boisFonce", rot=(math.pi / 2, 0, 0), major=20, minor=5))
        roue.append(torus("moyeu", 0.32, 0.06, (0, sy, 0), "boisFonce", rot=(math.pi / 2, 0, 0), major=10, minor=4))
    for k in range(10):
        a = k / 10 * math.tau
        roue.append(box("rayon", (0.07, 0.05, R_ * 2 - 0.1), (0, 0, 0), "bois", rot=(0, a, 0)))
        roue[-1].location = (0, larg / 2 - 0.02, 0)
        roue.append(box("rayon", (0.07, 0.05, R_ * 2 - 0.1), (0, -larg / 2 + 0.02, 0), "bois", rot=(0, a, 0)))
        roue.append(box("pale", (0.06, larg + 0.1, 0.5), (math.cos(a) * (R_ - 0.15), 0, math.sin(a) * (R_ - 0.15)), "planche",
                        rot=(0, -a, 0)))
    # l'axe va jusqu'au mur de la maison (côté -y local, vers la berge)
    roue.append(cyl("axe", 0.1, 2.3, (0, -1.1, 0), "noir", axis="Y", verts=8))
    wx, wz = M["x"], M["z"]
    wy = EAU + R_ - 0.45
    Z.bouge("Roue", roue, (wx - S["x"], -(wz - S["z"]), wy), rz)
    # bief et cascade : un seuil de pierre en travers du canal, en amont de la roue, et des nappes d'écume
    cx_, cz_ = wx - ux * 3.2 + nx * M["axe"], wz - uz * 3.2 + nz * M["axe"]
    larg_canal = M["largeur"]
    seuil = [box("seuil", (0.7, larg_canal, 0.5), (0, 0, EAU + 0.05), "pierreMoulin", bevel=0.05),
             box("seuil2", (0.6, larg_canal, 0.3), (0.55, 0, EAU - 0.18), "pierreZenFonce")]
    for k in range(7):
        y = -larg_canal / 2 + (k + 0.5) * larg_canal / 7
        seuil.append(box("nappe", (0.9, larg_canal / 7 * 0.92, 0.05), (0.62, y, EAU + 0.0), mat=LUMINEUX["eau"], rot=(0, math.radians(32), 0)))
        seuil.append(sphere("ecume", 0.22, (1.15, y + R.uniform(-0.15, 0.15), EAU + 0.02), "blanc", subdiv=1, scale=(1.4, 1.6, 0.35)))
    put(seuil, (cx_ - S["x"], -(cz_ - S["z"]), 0), rz)
    Z.deco += seuil
    # écume sous la roue
    for k in range(4):
        Z.deco.append(sphere("ecume", 0.2, (wx - S["x"] + ux * R.uniform(0.6, 1.6) + R.uniform(-0.2, 0.2),
                                            -(wz - S["z"] + uz * R.uniform(0.6, 1.6)), EAU + 0.02), "blanc", subdiv=1, scale=(1.5, 1.2, 0.3)))
    Z.lum(*Z.loc(mx + nx * 1.6, mz + nz * 1.6)[:2], "chaud", 3.5, 0.5)
    return Z.build(14)


# ------------------------------------------------------------------ crique

def crique():
    S = SPOTS["crique"]
    Z = Zone("crique", S["x"], S["z"], 0.0, "crique")
    C = S["details"]
    # hamac entre deux palmiers
    (ax, az), (bx_, bz) = C["hamac"]
    for x, z, rz in ((ax, az, 0.3), (bx_, bz, 2.1)):
        q = Z.loc(x, z)
        parts, _ = palmier(q[0], q[1], q[2], rz, 0.95)
        Z.dur += parts
        Z.tronc(0.25, 5.0, (q[0], q[1], q[2] + 2.5))
    qa, qb = Z.loc(ax, az), Z.loc(bx_, bz)
    L = math.hypot(qb[0] - qa[0], qb[1] - qa[1])
    rzh = math.atan2(qb[1] - qa[1], qb[0] - qa[0])
    toile = []
    for k in range(10):
        t0, t1 = k / 10, (k + 1) / 10
        z0, z1 = 1.35 - 0.75 * 4 * t0 * (1 - t0), 1.35 - 0.75 * 4 * t1 * (1 - t1)
        toile.append(box("toile", (L / 10 * 1.04, 0.9, 0.03), ((t0 + t1) / 2 * L, 0, (z0 + z1) / 2), "hamacBleu" if k % 2 else "crepi",
                         rot=(0, -math.atan2(z1 - z0, L / 10), 0)))
    for sy in (-0.45, 0.45):
        toile.append(tuyau("corde", [(0, sy * 0.2, 1.55), (0.55, sy, 1.3)], 0.015, "boisFlotte", seg=4))
        toile.append(tuyau("corde", [(L, sy * 0.2, 1.55), (L - 0.55, sy, 1.3)], 0.015, "boisFlotte", seg=4))
    put(toile, (qa[0], qa[1], (qa[2] + qb[2]) / 2), rzh)
    Z.deco += toile
    # barque tirée sur le sable, la proue vers l'eau
    bxq, bzq, ba = C["barque"]
    q = Z.loc(bxq, bzq)
    coque = tour("coque", [(0.0, -0.05), (0.42, 0.0), (0.62, 0.3), (0.66, 0.5)], col="barqueBleu", seg=12)
    coque.scale = (2.6, 1.0, 1.0)
    br = [coque,
          box("plat-bord", (3.3, 0.08, 0.08), (0, 0.63, 0.52), "blanc"),
          box("plat-bord", (3.3, 0.08, 0.08), (0, -0.63, 0.52), "blanc"),
          box("banc", (0.3, 1.2, 0.06), (-0.4, 0, 0.36), "bois"),
          box("banc", (0.3, 1.2, 0.06), (0.7, 0, 0.36), "bois"),
          box("fond", (2.6, 0.7, 0.04), (0, 0, 0.12), "planche")]
    for sy in (-1, 1):
        br.append(cyl("rame", 0.035, 2.4, (-0.1, sy * 0.85, 0.5), "bois", axis="X", verts=5, rot=(0, math.radians(8), math.radians(sy * 12))))
    put(br, (q[0], q[1], max(q[2], EAU + 0.05) - 0.05), math.radians(ba))
    Z.dur += br
    Z.solide((3.3, 1.4, 0.7), (q[0], q[1], max(q[2], EAU) + 0.3), math.radians(ba))
    # parasol rayé et serviette
    px, pz = C["parasol"]
    q = Z.loc(px, pz)
    Z.dur.append(cyl("mat", 0.04, 2.3, (q[0], q[1], q[2] + 1.15), "blanc", verts=6, rot=(math.radians(8), 0, 0)))
    for k in range(8):
        a0, a1 = k / 8 * math.tau, (k + 1) / 8 * math.tau
        Z.deco.append(_tri("toile", [(q[0] + math.cos(a0) * 1.4, q[1] - 0.16 + math.sin(a0) * 1.4, q[2] + 2.05),
                                     (q[0] + math.cos(a1) * 1.4, q[1] - 0.16 + math.sin(a1) * 1.4, q[2] + 2.05),
                                     (q[0], q[1] - 0.16, q[2] + 2.5)], "rougePop" if k % 2 else "cremePop"))
    for k in range(8):
        a = (k + 0.5) / 8 * math.tau
        Z.deco.append(box("baleine", (1.35, 0.03, 0.03), (q[0] + math.cos(a) * 0.68, q[1] - 0.16 + math.sin(a) * 0.68, q[2] + 2.18), "blanc",
                          rot=(0, math.radians(17), a)))
    Z.tronc(0.1, 2.3, (q[0], q[1], q[2] + 1.15))
    Z.plat.append(box("serviette", (0.9, 1.8, 0.02), (q[0] + 0.9, q[1] + 0.3, q[2] + 0.02), "hamacBleu", rot=(0, 0, 0.3)))
    Z.plat.append(box("raie", (0.9, 0.15, 0.025), (q[0] + 0.9, q[1] + 0.3, q[2] + 0.025), "crepi", rot=(0, 0, 0.3)))
    # feu de bois flotté entouré de pierres, deux troncs pour s'asseoir
    fx, fz = C["feu"]
    q = Z.loc(fx, fz)
    for k in range(9):
        a = k / 9 * math.tau
        Z.dur.append(rocher("pierre", 0.18, (q[0] + math.cos(a) * 0.65, q[1] + math.sin(a) * 0.65, q[2] + 0.06), "pierreMoulin"))
    for k in range(4):
        a = k / 4 * math.tau + 0.3
        Z.deco.append(cyl("buche", 0.07, 0.8, (q[0], q[1], q[2] + 0.22), "boisFlotte", verts=6, rot=(math.radians(60), 0, a)))
    Z.deco.append(glow("braises", (0.42, 0.42, 0.14), (q[0], q[1], q[2] + 0.08), "emissiveOrangeRadialGradient"))
    Z.deco.append(sphere("flamme", 0.22, (q[0], q[1], q[2] + 0.42), mat="emissiveOrangeRadialGradient", subdiv=1, scale=(1, 1, 1.7)))
    Z.lum(q[0], q[1], "chaud", 4.5, 0.9)
    for a, d in ((0.4, 1.9), (2.6, 1.9)):
        Z.dur.append(cyl("tronc", 0.2, 1.6, (q[0] + math.cos(a) * d, q[1] + math.sin(a) * d, q[2] + 0.18), "boisFlotte", axis="X", verts=7,
                         rot=(0, 0, a + math.pi / 2)))
        Z.solide((1.6, 0.42, 0.4), (q[0] + math.cos(a) * d, q[1] + math.sin(a) * d, q[2] + 0.2), a + math.pi / 2)
    Z.tronc(0.9, 0.3, (q[0], q[1], q[2] + 0.15))
    return Z.build(16)


# ------------------------------------------------------------------ arbre géant et balançoire

def arbre():
    S = SPOTS["arbre"]
    y0 = GEN["buttes"][S["butte"]]
    Z = Zone("arbre", S["x"], S["z"], y0, None)
    tronc = tour("tronc", [(1.35, -0.4), (1.0, 0.4), (0.82, 1.6), (0.72, 3.6), (0.66, 5.4), (0.52, 7.2), (0.36, 8.8), (0.2, 10.2)],
                 col="ecorceGeant", seg=12)
    Z.dur.append(tronc)
    Z.tronc(0.85, 6.0, (0, 0, 3.0))
    # racines
    for k in range(6):
        a = k / 6 * math.tau + 0.3
        d = Vector((math.cos(a), math.sin(a), 0))
        Z.deco.append(tuyau("racine", [d * 0.6 + Vector((0, 0, 0.7)), d * 1.6 + Vector((0, 0, 0.15)), d * 2.6 + Vector((0, 0, -0.15))],
                            [0.42, 0.25, 0.08], "ecorceGeant", seg=6))
    # branches maîtresses vers les boules de feuillage
    for dx, hh, dz, t in S["feuillage"]:
        if hh > 11:
            continue
        cible = Vector((dx * 0.85, -dz * 0.85, hh - 0.8))
        depart = Vector((0, 0, min(hh - 3.5, 6.5)))
        if (cible - depart).length < 1.0:
            continue
        Z.deco.append(tuyau("branche", [depart, depart.lerp(cible, 0.5) + Vector((0, 0, 0.4)), cible], [0.32, 0.2, 0.08], "ecorceGeant", seg=6))
    # la branche de la balançoire, presque horizontale
    B = S["balancoire"]
    piv = Vector((B["dx"], -B["dz"], B["hauteur"]))
    d = Vector((piv.x, piv.y, 0)).normalized()
    Z.dur.append(tuyau("brancheBalancoire", [Vector((0, 0, B["hauteur"] - 0.6)), piv + d * 0.4 + Vector((0, 0, 0.12)), piv + d * 1.6 + Vector((0, 0, 0.5))],
                       [0.34, 0.2, 0.1], "ecorceGeant", seg=7))
    # la balançoire : pivot à l'origine (sur la branche), cordes et planche qui pendent ; axe de balancement : x local
    corde = B["hauteur"] - 0.62
    sw = [tuyau("corde", [(-0.32, 0, 0), (-0.32, 0, -corde)], 0.022, "boisFlotte", seg=5),
          tuyau("corde", [(0.32, 0, 0), (0.32, 0, -corde)], 0.022, "boisFlotte", seg=5),
          box("planche", (0.85, 0.32, 0.06), (0, 0, -corde - 0.02), "planche", bevel=0.01)]
    # la balançoire se balance perpendiculairement à la branche : son x local suit la branche
    Z.bouge("Balancoire", sw, tuple(piv), math.atan2(d.y, d.x))
    # quelques fleurs et un banc rond au pied
    for k in range(7):
        a = k / 7 * math.tau + 0.2
        Z.deco.append(sphere("fleur", 0.12, (math.cos(a) * 2.2, math.sin(a) * 2.2, 0.12), ("rose", "jaune", "blanc")[k % 3], subdiv=1))
    Z.refs.append(("Feuillage", (0, 0, 0)))
    return Z.build(18)


# ------------------------------------------------------------------ belvédère aux jumelles

def belvedere():
    S = SPOTS["belvedere"]
    y0 = GEN["buttes"][S["butte"]]
    Z = Zone("belvedere", S["x"], S["z"], y0, None)
    J = S["jumelles"]
    jx, jy = J["dx"], -J["dz"]
    # tourné vers le nord (l'îlot du circuit) : l'avant des jumelles regarde +y de Blender
    jum = [cyl("pied", 0.09, 1.05, (0, 0, 0.52), "bleuJumelles", verts=8),
           cyl("base", 0.28, 0.12, (0, 0, 0.06), "zinc", verts=8),
           box("tete", (0.62, 0.38, 0.34), (0, 0, 1.25), "bleuJumelles", bevel=0.05),
           cyl("oculaire", 0.08, 0.2, (-0.14, -0.26, 1.3), "noir", axis="Y", verts=8),
           cyl("oculaire", 0.08, 0.2, (0.14, -0.26, 1.3), "noir", axis="Y", verts=8),
           cyl("objectif", 0.13, 0.3, (-0.16, 0.3, 1.28), "bleuJumelles", axis="Y", verts=10),
           cyl("objectif", 0.13, 0.3, (0.16, 0.3, 1.28), "bleuJumelles", axis="Y", verts=10),
           cyl("verre", 0.1, 0.02, (-0.16, 0.46, 1.28), "ciel", axis="Y", verts=10),
           cyl("verre", 0.1, 0.02, (0.16, 0.46, 1.28), "ciel", axis="Y", verts=10),
           box("fente", (0.12, 0.02, 0.04), (0, 0.0, 1.43), "or")]
    put(jum, (jx, jy, 0), math.radians(-12))
    Z.dur += jum
    Z.tronc(0.3, 1.5, (jx, jy, 0.75))
    Z.refs.append(("Jumelles", (jx, jy - 0.8, 0.4)))
    # garde-fou côté mer (est), un banc tourné vers le large
    for k in range(5):
        y = -2.2 + k * 1.1
        Z.dur.append(box("poteau", (0.1, 0.1, 1.0), (2.1, y, 0.5), "boisFonce"))
    Z.dur.append(box("lisse", (0.1, 4.6, 0.08), (2.1, 0, 0.98), "bois"))
    Z.dur.append(box("lisse", (0.06, 4.6, 0.06), (2.1, 0, 0.55), "bois"))
    Z.solide((0.2, 4.6, 1.1), (2.1, 0, 0.55))
    Z.dur += banc(1.2, 1.6, 0.0, math.radians(90))
    Z.solide((0.6, 1.8, 0.9), (1.2, 1.6, 0.45))
    # sprint 4 : la rampe arrive par le sud ; la lanterne passe à l'ouest pour ne pas gêner l'arrivée
    Z.dur += lanterne_or(-2.1, 0.5, 0.0, 2.3)
    Z.tronc(0.2, 2.5, (-2.1, 0.5, 1.25))
    Z.lum(-2.1, 0.5, "chaud", 3.5, 0.5)
    return Z.build(10)


# ------------------------------------------------------------------ potager, serre et ruches

def potager():
    S = SPOTS["potager"]
    Z = Zone("potager", S["x"], S["z"], 0.0, "potager")
    x0, z0, x1, z1 = S["emprise"][0]
    # trois carrés surélevés au centre
    for k in range(3):
        bx_, bz = x0 + 4.2 + k * 2.2, (z0 + z1) / 2
        q = Z.loc(bx_, bz)
        Z.dur += [box("bac", (1.5, 4.2, 0.45), (q[0], q[1], q[2] + 0.22), "planche", bevel=0.02),
                  box("terreau", (1.3, 4.0, 0.06), (q[0], q[1], q[2] + 0.43), "terreau")]
        Z.solide((1.5, 4.2, 0.5), (q[0], q[1], q[2] + 0.25))
        for j in range(6):
            yy = q[1] - 1.6 + j * 0.64
            if k == 0:      # choux
                Z.deco.append(sphere("chou", 0.24, (q[0], yy, q[2] + 0.6), "vertClair", subdiv=1, scale=(1, 1, 0.75)))
            elif k == 1:    # tomates sur tuteurs
                Z.deco.append(cyl("tuteur", 0.02, 1.2, (q[0], yy, q[2] + 1.0), "boisClair", verts=4))
                Z.deco.append(sphere("plant", 0.2, (q[0], yy, q[2] + 0.9), "vert", subdiv=1, scale=(1, 1, 1.6)))
                Z.deco.append(sphere("tomate", 0.07, (q[0] + 0.12, yy, q[2] + 0.8), "rouge", subdiv=1))
                Z.deco.append(sphere("tomate", 0.06, (q[0] - 0.1, yy + 0.08, q[2] + 1.0), "rouge", subdiv=1))
            else:           # fanes de carottes et fleurs
                for s in (-0.3, 0.3):
                    Z.deco.append(cyl("fane", 0.09, 0.3, (q[0] + s, yy, q[2] + 0.6), "vertClair", verts=5, r2=0.0))
                    Z.deco.append(cyl("carotte", 0.04, 0.05, (q[0] + s, yy, q[2] + 0.46), "orange", verts=5))
    # la serre, à l'ouest
    sx, sz = x0 + 1.6, (z0 + z1) / 2
    q = Z.loc(sx, sz)
    serre = [box("socle", (2.4, 3.6, 0.3), (0, 0, 0.15), "pierreMoulin"),
             box("verre", (2.3, 3.5, 1.7), (0, 0, 1.15), "verreSerre"),
             gable("toitVerre", 2.3, 3.5, 0.9, (0, 0, 2.0), "verreSerre")]
    for sy in (-1.75, -0.6, 0.6, 1.75):
        serre.append(box("arceau", (2.36, 0.05, 0.05), (0, sy, 2.0), "blanc"))
        for sxx in (-1.15, 1.15):
            serre.append(box("montant", (0.05, 0.05, 1.7), (sxx, sy, 1.15), "blanc"))
    serre.append(box("faitage", (0.06, 3.6, 0.06), (0, 0, 2.9), "blanc"))
    for sy in (-1.1, 0.0, 1.1):
        serre.append(sphere("plante", 0.35, (0.5, sy, 0.6), "vert", subdiv=1, scale=(1, 1, 0.8)))
    put(serre, q, 0)
    Z.dur += serre
    Z.solide((2.4, 3.6, 3.0), (q[0], q[1], q[2] + 1.5))
    # ruches à l'est, sur un banc de bois
    for k in range(3):
        rx, rzz = x1 - 1.2, z0 + 2.0 + k * 1.6
        q = Z.loc(rx, rzz)
        r = [box("pied", (0.6, 0.6, 0.3), (0, 0, 0.15), "boisFonce"),
             box("corps", (0.55, 0.55, 0.32), (0, 0, 0.46), "ruche", bevel=0.01),
             box("hausse", (0.55, 0.55, 0.26), (0, 0, 0.75), "rucheMiel", bevel=0.01),
             box("toit", (0.66, 0.66, 0.08), (0, 0, 0.92), "zinc"),
             box("trou", (0.3, 0.02, 0.04), (0, -0.28, 0.34), "noir")]
        put(r, q, math.radians(-90))
        Z.dur += r
        Z.solide((0.66, 0.66, 1.0), (q[0], q[1], q[2] + 0.5))
    # arrosoir et brouette
    q = Z.loc(x0 + 3.0, z1 - 0.7)
    Z.deco += [cyl("arrosoir", 0.16, 0.32, (q[0], q[1], q[2] + 0.16), "vertKiosque", verts=8),
               cyl("bec", 0.025, 0.4, (q[0] + 0.24, q[1], q[2] + 0.3), "vertKiosque", verts=5, rot=(0, math.radians(55), 0))]
    q = Z.loc(x1 - 3.0, z1 - 0.8)
    br = [box("caisse", (0.7, 1.0, 0.35), (0, 0, 0.5), "rougePop", bevel=0.03),
          torus("roue", 0.18, 0.05, (0, -0.6, 0.2), "noir", rot=(0, math.pi / 2, 0), major=10, minor=4),
          box("bras", (0.05, 1.2, 0.05), (-0.3, 0.4, 0.45), "bois"),
          box("bras", (0.05, 1.2, 0.05), (0.3, 0.4, 0.45), "bois")]
    put(br, q, 0.5)
    Z.dur += br
    Z.solide((0.8, 1.6, 0.7), (q[0], q[1], q[2] + 0.35), 0.5)
    return Z.build(12)


# ------------------------------------------------------------------ constellations dorées près de l'observatoire

CONSTELLATIONS = [
    # (étoiles en mètres autour du centre de la constellation, traits entre étoiles)
    ([(-1.9, 0.5), (-1.2, 0.9), (-0.4, 0.8), (0.3, 0.4), (0.4, -0.4), (1.5, -0.5), (1.6, 0.3)], [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)]),
    ([(-1.8, 0.4), (-0.9, -0.5), (0.0, 0.3), (0.9, -0.6), (1.8, 0.3)], [(0, 1), (1, 2), (2, 3), (3, 4)]),
    ([(-1.0, 1.0), (1.0, 1.1), (-0.3, -0.1), (0.0, -0.05), (0.3, 0.0), (-0.9, -1.1), (1.1, -1.0)],
     [(0, 2), (1, 4), (2, 3), (3, 4), (2, 5), (4, 6)]),
    ([(-1.4, -0.6), (-0.5, 0.2), (0.6, 0.6), (1.5, 0.1), (0.4, -0.8)], [(0, 1), (1, 2), (2, 3), (1, 4)]),
]


def etoiles():
    S = SPOTS["etoiles"]
    Z = Zone("etoiles", S["x"], S["z"], 0.0, "etoiles")
    for (cx, cz), (pts, traits) in zip(S["centres"], CONSTELLATIONS):
        q = Z.loc(cx, cz)
        for k, (u, v) in enumerate(pts):
            r = 0.16 if k % 3 == 0 else 0.11
            Z.plat.append(cyl("etoile", r, 0.03, (q[0] + u, q[1] - v, q[2] + 0.02), mat=LUMINEUX["or"], verts=5))
        for a, b in traits:
            (ax, ay), (bx_, by) = pts[a], pts[b]
            L = math.hypot(bx_ - ax, by - ay)
            Z.plat.append(box("trait", (max(0.05, L - 0.3), 0.05, 0.02), (q[0] + (ax + bx_) / 2, q[1] - (ay + by) / 2, q[2] + 0.015), "or",
                              rot=(0, 0, math.atan2(-(by - ay), bx_ - ax))))
    # deux transats tournés vers la lagune de l'observatoire
    for x, z, a in S["transats"]:
        q = Z.loc(x, z)
        t = [box("toile", (0.6, 1.2, 0.04), (0, -0.15, 0.32), "bleuJumelles", rot=(math.radians(-8), 0, 0)),
             box("dossier", (0.6, 0.8, 0.04), (0, 0.65, 0.62), "bleuJumelles", rot=(math.radians(-55), 0, 0)),
             box("pied", (0.62, 0.05, 0.3), (0, -0.7, 0.15), "bois"),
             box("pied", (0.62, 0.05, 0.6), (0, 0.85, 0.3), "bois")]
        put(t, q, math.radians(a))
        Z.dur += t
        Z.solide((0.7, 1.9, 0.7), (q[0], q[1], q[2] + 0.35), math.radians(a))
    return Z.build(20)


# ------------------------------------------------------------------ palmiers et cyprès (genere.json)

def vegetation():
    """palmiers et cyprès, regroupés par carrés de 48 m (une zone chacun, pour le tri hors champ)"""
    groupes = {}
    for nom, liste in GEN.get("vegetation", {}).items():
        for o in liste:
            cle = (int((o[0] + 200) // 48), int((o[1] + 200) // 48))
            groupes.setdefault(cle, []).append((nom, o))
    racines = []
    for k, (cle, arbres) in enumerate(sorted(groupes.items())):
        cx = sum(o[0] for _, o in arbres) / len(arbres)
        cz = sum(o[1] for _, o in arbres) / len(arbres)
        Z = Zone(f"essences{k}", cx, cz, 0.0, None)
        rayon = 0
        for nom, (x, z, y, rz, s) in arbres:
            lx, ly = x - cx, -(z - cz)
            rayon = max(rayon, math.hypot(lx, ly))
            if nom == "palmiers":
                parts, _ = palmier(lx, ly, y, rz, s)
                Z.dur += parts
                Z.tronc(0.24 * s, 4.0 * s, (lx, ly, y + 2.0 * s))
            else:
                Z.dur += cypres(lx, ly, y, rz, s)
                # sprint 4 : le tronc et le bas du fuseau (0,3 m), plus le feuillage entier (0,5 m)
                Z.tronc(0.3 * s, 3.0 * s, (lx, ly, y + 1.5 * s))
        racines.append(Z.build(rayon + 9))
    return racines


# ------------------------------------------------------------------ sprint 4 : rochers, panneaux, petit décor

BIOMES_LISTE = LAYOUT.get("biomes", {}).get("liste", [])
DECOR = json.load(open(os.path.join(ROOT, "blender", "decor-biomes.json"))).get("decor", []) \
    if os.path.exists(os.path.join(ROOT, "blender", "decor-biomes.json")) else []


def biome_en(x, z):
    """même règle que sources/yani/zonesBiomes.js (sans les îlots) : l'ellipse du centre, sinon la graine la plus proche"""
    proche, dmin = "centre", 1e9
    for b in BIOMES_LISTE:
        dx, dz = x - b["graine"][0], z - b["graine"][1]
        if "rayon" in b:
            if math.hypot(dx / b["rayon"][0], dz / b["rayon"][1]) < 1.05:
                return b["id"]
            continue
        if math.hypot(dx, dz) < dmin:
            proche, dmin = b["id"], math.hypot(dx, dz)
    return proche


def par_carres(objets, cle_xz, taille=48):
    groupes = {}
    for o in objets:
        x, z = cle_xz(o)
        groupes.setdefault((int((x + 200) // taille), int((z + 200) // taille)), []).append(o)
    return sorted(groupes.items())


ROCHE_BIOME = {"crique": ("rocheChaude", "rocheClaire"), "sakura": ("rocheChaude", "roche"),
               "automne": ("roche", "rocheFoncee"), "pinede": ("rocheFoncee", "roche"), "centre": ("roche", "rocheClaire")}


def falaises():
    """rochers des falaises et affleurements (genere.json, falaises) : un bloc taillé gros, une boîte de collision"""
    racines = []
    for k, (cle, rochers) in enumerate(par_carres(GEN.get("falaises", []), lambda o: (o[1], o[2]))):
        cx = sum(o[1] for o in rochers) / len(rochers)
        cz = sum(o[2] for o in rochers) / len(rochers)
        Z = Zone(f"falaises{k}", cx, cz, 0.0, None)
        rayon = 0
        for genre, x, z, y, h, w, d, lacet, graine in rochers:
            rr = random.Random(graine)
            lx, ly = x - cx, -(z - cz)
            rayon = max(rayon, math.hypot(lx, ly) + max(w, d))
            couleurs = ROCHE_BIOME.get(biome_en(x, z), ROCHE_BIOME["centre"])
            rz = lacet + math.pi
            o = sphere("roche", 1.0, (0, 0, 0), couleurs[0 if rr.random() < 0.7 else 1], subdiv=2, smooth=False,
                       scale=(w / 2, d / 2, h / 2))
            for v in o.data.vertices:
                f = rr.uniform(0.84, 1.1)
                v.co.x *= f
                v.co.y *= f
                # dessus aplati par endroits : des strates
                if v.co.z > h * 0.3:
                    v.co.z = h * 0.3 + (v.co.z - h * 0.3) * rr.uniform(0.35, 0.8)
            o.location = (lx, ly, y + h / 2)
            o.rotation_euler = (rr.uniform(-0.08, 0.08), rr.uniform(-0.08, 0.08), rz + rr.uniform(-0.3, 0.3))
            Z.dur.append(o)
            Z.solide((w * 0.78, d * 0.78, h * 0.92), (lx, ly, y + h * 0.46), rz)
        racines.append(Z.build(rayon + 6))
    return racines


COULEUR_BIOME = {"centre": "pierreDoree", "pinede": "cypres", "sakura": "petale", "automne": "feuilleMorte",
                 "crique": "hamacBleu"}


def panneaux():
    """panneaux d'entrée de biome (genere.json, panneauxBiomes), dans le style des enseignes du sprint 4
    (blender/enseignes.py) : une planche de bois peinte sur deux poteaux, le nom peint en crème de chaque côté
    (celui du biome où l'on entre), une bande mate de la couleur du biome sous le nom"""
    import enseignes as EN
    noms = {b["id"]: b["nom"] for b in BIOMES_LISTE}
    racines = []
    taille = 0.19
    for k, (x, z, y, tx, tz, avant, apres) in enumerate(GEN.get("panneauxBiomes", [])):
        Z = Zone(f"panneauBiome{k}", x, z, y, None)
        rz = math.atan2(-tx, -tz)
        na, nb = noms.get(apres, {"fr": apres, "en": apres}), noms.get(avant, {"fr": avant, "en": avant})
        larg = max(EN.largeur(na["fr"], na["en"], taille), EN.largeur(nb["fr"], nb["en"], taille)) + 0.45
        haut, ep, zc = 0.5, 0.07, 1.55
        # face -y : on la lit en arrivant du biome d'avant, elle annonce le biome d'après
        planche = EN.planche(na["fr"], na["en"], taille, larg=larg, haut=haut, ep=ep, dos=True)
        # dos=True a écrit le même nom derrière : on garde la planche et ses clous, on remplace le texte du dos
        dos = [o for o in planche if o.location.y > 0.02 and o.name.startswith("lettres")]
        for o in dos:
            planche.remove(o)
            bpy.data.objects.remove(o)
        planche += EN.mots("lettres", nb["fr"], nb["en"], taille, (0, ep / 2 + 0.002 + 0.006, 0), "enseigneCreme",
                           depth=0.012, rot=(math.pi / 2, 0, math.pi))
        for cote, bio in ((-1, apres), (1, avant)):
            planche.append(box("bande", (larg - 0.3, 0.008, 0.045), (0, cote * (ep / 2 + 0.004), -haut / 2 + 0.07),
                               COULEUR_BIOME.get(bio, "bois")))
        parts = put(planche, (0, 0, zc), 0.0)
        for sx in (-1, 1):
            parts.append(box("poteau", (0.12, 0.12, zc + haut / 2 + 0.12), (sx * (larg / 2 - 0.18), ep / 2 + 0.07, (zc + haut / 2 + 0.12) / 2 - 0.1),
                             "boisPanneau", bevel=0.015))
        parts.append(box("chapeau", (larg + 0.2, 0.2, 0.05), (0, 0, zc + haut / 2 + 0.09), "boisPanneau", bevel=0.01))
        put(parts, (0, 0, 0), rz)
        Z.dur += parts
        Z.solide((larg - 0.1, 0.3, 2.0), (0, 0, 1.0), rz)
        racines.append(Z.build(8))
    return racines


def _brin(nom, base, angle, longueur, largeur, monte, col):
    """une feuille plate (deux triangles) qui part de base dans la direction angle, en montant de monte"""
    ca, sa = math.cos(angle), math.sin(angle)
    bx, by, bz = base
    bout = (bx + ca * longueur, by + sa * longueur, bz + monte)
    milieu = (bx + ca * longueur * 0.45, by + sa * longueur * 0.45, bz + monte * 0.6)
    g = (milieu[0] - sa * largeur, milieu[1] + ca * largeur, milieu[2])
    d = (milieu[0] + sa * largeur, milieu[1] - ca * largeur, milieu[2])
    return [_tri(nom, [base, g, bout], col), _tri(nom, [base, bout, d], col)]


def decor_piece(genre, lx, ly, y, rz, s, rr):
    P = []
    if genre == "fougere":
        for i in range(6):
            a = rz + i / 6 * math.tau + rr.uniform(-0.2, 0.2)
            P += _brin("fronde", (lx, ly, y + 0.02), a, 0.55 * s, 0.11 * s, 0.32 * s, "feuille" if i % 2 else "vertFonce")
    elif genre in ("champignon", "champignonBrun"):
        for j in range(rr.randint(1, 3)):
            ox, oy = rr.uniform(-0.25, 0.25), rr.uniform(-0.25, 0.25)
            t_ = s * rr.uniform(0.75, 1.15)
            P.append(cyl("pied", 0.035 * t_, 0.16 * t_, (lx + ox, ly + oy, y + 0.08 * t_), "coquillage", verts=6))
            P.append(sphere("chapeau", 1.0, (lx + ox, ly + oy, y + 0.17 * t_), "champignon" if genre == "champignon" else "feuilleMorteBrune",
                            subdiv=1, smooth=False, scale=(0.11 * t_, 0.11 * t_, 0.055 * t_)))
    elif genre == "caillouMousse":
        P.append(sphere("caillou", 1.0, (lx, ly, y + 0.05 * s), "roche", subdiv=1, smooth=False, scale=(0.38 * s, 0.3 * s, 0.2 * s)))
        P.append(sphere("mousse", 1.0, (lx, ly, y + 0.17 * s), "mousse", subdiv=1, smooth=False, scale=(0.3 * s, 0.24 * s, 0.07 * s)))
    elif genre == "caillou":
        for j in range(rr.randint(1, 2)):
            P.append(sphere("caillou", 1.0, (lx + rr.uniform(-0.3, 0.3), ly + rr.uniform(-0.3, 0.3), y + 0.04 * s), rr.choice(("roche", "rocheClaire")),
                            subdiv=1, smooth=False, scale=(0.26 * s * rr.uniform(0.7, 1.2), 0.2 * s, 0.13 * s)))
    elif genre == "galet":
        for j in range(3):
            P.append(sphere("galet", 1.0, (lx + rr.uniform(-0.35, 0.35), ly + rr.uniform(-0.35, 0.35), y + 0.025), rr.choice(("rocheClaire", "rocheChaude", "coquillage")),
                            subdiv=1, smooth=False, scale=(0.13 * s, 0.09 * s, 0.045 * s)))
    elif genre == "coquillage":
        for j in range(rr.randint(2, 4)):
            ox, oy = rr.uniform(-0.45, 0.45), rr.uniform(-0.45, 0.45)
            a = rr.uniform(0, math.tau)
            for i in range(3):
                P += _brin("coquille", (lx + ox, ly + oy, y + 0.015), a + (i - 1) * 0.45, 0.13 * s, 0.05 * s, 0.03 * s,
                           "coquillage" if i != 1 else "petale")
    elif genre == "oyat":
        for i in range(7):
            a = rz + i / 7 * math.tau + rr.uniform(-0.3, 0.3)
            P += _brin("oyat", (lx, ly, y), a, 0.22 * s, 0.025 * s, 0.6 * s * rr.uniform(0.8, 1.2), "olive" if "olive" in IDX else "feuille")
    elif genre in ("feuilles", "petales"):
        cols = ("feuilleMorte", "feuilleMorteBrune", "orange") if genre == "feuilles" else ("petale", "petale", "rose")
        for i in range(9):
            ox, oy = rr.uniform(-0.7, 0.7), rr.uniform(-0.7, 0.7)
            a = rr.uniform(0, math.tau)
            t_ = (0.13 if genre == "feuilles" else 0.07) * s
            P.append(_tri("feuille", [(lx + ox, ly + oy, y + 0.02), (lx + ox + math.cos(a) * t_, ly + oy + math.sin(a) * t_, y + 0.03),
                                      (lx + ox + math.cos(a + 1.9) * t_ * 0.7, ly + oy + math.sin(a + 1.9) * t_ * 0.7, y + 0.025)],
                          cols[i % 3]))
    elif genre == "fleursBlanches":
        for j in range(4):
            ox, oy = rr.uniform(-0.3, 0.3), rr.uniform(-0.3, 0.3)
            h_ = rr.uniform(0.14, 0.26) * s
            P += _brin("tige", (lx + ox, ly + oy, y), rr.uniform(0, math.tau), 0.04, 0.02, h_, "feuille")
            P.append(sphere("fleur", 0.05 * s, (lx + ox, ly + oy, y + h_), "blanc", subdiv=1, smooth=False))
    return P


def decor():
    """petit décor des biomes (blender/decor-biomes.json) : sans collision ni ombre, une zone par carré de 48 m"""
    racines = []
    for k, (cle, items) in enumerate(par_carres(DECOR, lambda o: (o[1], o[3]))):
        cx = sum(o[1] for o in items) / len(items)
        cz = sum(o[3] for o in items) / len(items)
        Z = Zone(f"decorBiome{k}", cx, cz, 0.0, None)
        rayon = 0
        for n_, (genre, x, y, z, rz, s) in enumerate(items):
            rr = random.Random(int(round(x * 100)) * 7919 + int(round(z * 100)) * 31 + len(genre))
            lx, ly = x - cx, -(z - cz)
            rayon = max(rayon, math.hypot(lx, ly))
            Z.plat += decor_piece(genre, lx, ly, y, rz, s, rr)
        racines.append(Z.build(rayon + 4))
    return racines


# ------------------------------------------------------------------ aperçu

def apercu(dossier, vues):
    """rendus Workbench en couleurs de sommets (cases de la palette)"""
    from lib import PALETTE, PALETTE_SALLES, PALETTE_PERSO, PALETTE_ARCHIPEL, PALETTE_SUITE
    couleurs = {}
    for liste in (PALETTE, PALETTE_SALLES, PALETTE_PERSO, PALETTE_ARCHIPEL):
        couleurs.update(dict(liste))
    inverse = {v: k for k, v in IDX.items()}
    lumineux = {"emissiveEnseigneOr": "#f2c14e", "emissiveEnseigneRouge": "#ff5a4a", "emissiveLanterne": "#ffe0a0",
                "emissiveOrangeRadialGradient": "#ffb060", "eauPiscine": "#5fd0e4", "emissiveVitre": "#ffe4ad"}

    def rgb(h):
        return (int(h[1:3], 16) / 255, int(h[3:5], 16) / 255, int(h[5:7], 16) / 255, 1.0)
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.data.uv_layers:
            continue
        me = ob.data
        attr = me.color_attributes.new("apercu", "FLOAT_COLOR", "CORNER")
        uv = me.uv_layers.active.data
        for p in me.polygons:
            nom = me.materials[p.material_index].name if me.materials else ""
            if nom == "yani":
                u, v = uv[p.loop_indices[0]].uv
                case = int(u * 128) + (128 if v < 0.3 else 0)
                c = PALETTE_SUITE.get(case) if case >= 128 else couleurs.get(inverse.get(case))
                c = rgb(c or "#ff00ff")
            else:
                c = rgb(lumineux.get(nom, "#ff00ff"))
            for li in p.loop_indices:
                attr.data[li].color = c
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "VERTEX"
    scene.display.shading.show_shadows = True
    scene.render.resolution_x, scene.render.resolution_y = 900, 640
    scene.world = bpy.data.worlds.new("fond")
    scene.world.color = (0.55, 0.72, 0.85)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    os.makedirs(dossier, exist_ok=True)
    for nom, pos, cible, focale in vues:
        cam.location = pos
        d = Vector(cible) - Vector(pos)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = focale
        scene.render.filepath = os.path.join(dossier, nom + ".png")
        bpy.ops.render.render(write_still=True)


def main():
    reset()
    roots = [zen(), drivein(), quai(), moulin(), crique(), arbre(), belvedere(), potager(), etoiles(), *vegetation(),
             *falaises(), *panneaux(), *decor()]
    export(os.path.join(ROOT, "static", "yani", "biomes.glb"), roots)
    write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
    ecrire_lumieres("biomes")
    dossier = os.environ.get("APERCU")
    S_b = SPOTS["belvedere"]
    if dossier:
        def vue(nom, sp, dist=14, haut=9, focale=35, y0=0.0):
            S = SPOTS[sp]
            return (nom, (S["x"] + dist * 0.7, -S["z"] - dist * 0.7, y0 + haut), (S["x"], -S["z"], y0 + 1.0), focale)
        apercu(dossier, [vue("zen", "zen"), vue("drivein", "drivein", 26, 14), vue("quai", "quai", 22, 12), vue("moulin", "moulin"),
                         vue("crique", "crique", 16, 9), vue("arbre", "arbre", 22, 10, y0=2.4), vue("belvedere", "belvedere", 10, 6, y0=2.5),
                         vue("potager", "potager", 16, 10), vue("etoiles", "etoiles", 20, 14)]
               + [(f"panneau{k}", (p[0] - p[3] * 5 + p[4] * 1.5, -(p[1] - p[4] * 5 - p[3] * 1.5), p[2] + 1.7), (p[0], -p[1], p[2] + 1.45), 35)
                  for k, p in enumerate(GEN.get("panneauxBiomes", [])[:2])]
               + [("falaisesBelvedere", (S_b["x"] - 22, -S_b["z"] - 16, 12), (S_b["x"], -S_b["z"], 4), 30),
                  ("falaisesArbre", (SPOTS["arbre"]["x"] + 6, -SPOTS["arbre"]["z"] - 30, 14), (SPOTS["arbre"]["x"], -SPOTS["arbre"]["z"], 3), 30)])


main()
