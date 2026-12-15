"""
Le décor de l'île hors bâtiments : fontaine de la place, arche d'entrée, piste et piscine.

    blender -b --factory-startup --python blender/decor.py

Écrit static/yani/decor.glb. Chaque racine (fontaine, portail, sport) est une zone
chargée comme un bâtiment par sources/yani/Batiments.js : un maillage physique fixe
avec ses boîtes de collision, un maillage purement visuel, des points d'interaction.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib import (ROOT, box, collider, colorize, cyl, empty, export, glow, image_plane, merge,  # noqa: E402
                 polar, put, reset, sphere, texte, torus, tris, tube)

import json  # noqa: E402

LAYOUT = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
R = random.Random(7)


class Zone:
    """une racine du décor : pièces physiques, pièces visuelles, collisions, points"""

    def __init__(self, nom, gx, gz):
        self.nom, self.gx, self.gz = nom, gx, gz
        self.dur, self.deco, self.cols, self.tubes, self.points, self.images = [], [], [], [], [], []

    def solide(self, size, loc, rz=0.0):
        self.cols.append((size, loc, rz))

    def build(self, rayon_vue, rayon_zone=None):
        root = empty(self.nom, (self.gx, -self.gz, 0))
        tops = []
        if self.dur:
            dur = merge(f"{self.nom}PhysicalFixed__{self.nom}", self.dur)
            for size, loc, rz in self.cols:
                collider(dur, size, loc, (0, 0, rz))
            for r, h, loc in self.tubes:
                tube(dur, r, h, loc)
            tops.append(dur)
        if self.deco:
            tops.append(merge(f"{self.nom}Deco__{self.nom}", self.deco))
        tops += self.images
        tops.append(empty(f"refZoneFrustum__{self.nom}", (0, 0, 0), (rayon_vue,) * 3))
        if rayon_zone:
            tops.append(empty(f"refZoneBounding__{self.nom}", (0, 0, 1), (rayon_zone,) * 3))
        for nom, loc in self.points:
            tops.append(empty(f"refPoint{nom}__{self.nom}", loc))
        for o in tops:
            o.parent = root
            o.matrix_parent_inverse.identity()
        print(f"{self.nom:9s} dur {tris(tops[0]) if self.dur else 0:6d}  deco {sum(tris(o) for o in tops if o.type == 'MESH') :6d}  collisions {len(self.cols) + len(self.tubes)}")
        return root


# ------------------------------------------------------------------ utilitaires

def anneau(nom, r0, r1, h, z, col, n=36, mat=None):
    """anneau plein (couronne) posé à plat, de r0 à r1, épaisseur h"""
    parts = []
    for k in range(n):
        a = (k + 0.5) / n * math.tau
        rm = (r0 + r1) / 2
        L = 2 * r1 * math.sin(math.pi / n) * 1.04
        parts.append(box(nom, (r1 - r0, L, h), (math.cos(a) * rm, math.sin(a) * rm, z), col, mat=mat, rot=(0, 0, a)))
    return parts


def stade(nom, rho0, rho1, z, col, a, n_arc=20, mat=None):
    """bande en forme de stade (deux droites, deux demi-cercles) entre les distances rho0 et rho1
    du segment [(-a, 0), (a, 0)] ; posée à plat à la hauteur z"""
    pts = []
    for cx, t0 in ((a, -90), (-a, 90)):
        for k in range(n_arc + 1):
            t = math.radians(t0 + 180 * k / n_arc)
            pts.append((cx, math.cos(t), math.sin(t)))
    bm = bmesh.new()
    inn = [bm.verts.new((cx + rho0 * c, rho0 * s, z)) for cx, c, s in pts]
    out = [bm.verts.new((cx + rho1 * c, rho1 * s, z)) for cx, c, s in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((inn[i], out[i], out[j], inn[j]))
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    colorize(ob, col, mat)
    return ob


def lanterne(x, y, z=0.0, h=2.6):
    return [cyl("mat", 0.07, h, (x, y, z + h / 2), "noir", verts=8),
            box("socle", (0.3, 0.3, 0.3), (x, y, z + 0.15), "ardoise", bevel=0.03),
            box("cage", (0.34, 0.34, 0.42), (x, y, z + h + 0.12), "noir", bevel=0.02),
            glow("feu", (0.26, 0.26, 0.34), (x, y, z + h + 0.12), "emissiveOrangeRadialGradient"),
            box("chapeau", (0.46, 0.46, 0.08), (x, y, z + h + 0.38), "noir")]


# ------------------------------------------------------------------ fontaine

def fontaine():
    Z = Zone("fontaine", 0, 0)
    rf = LAYOUT["plaza"]["fountainR"]
    Z.dur += anneau("margelle", rf - 0.35, rf, 0.55, 0.275, "pierre", n=32)
    Z.dur += anneau("rebord", rf - 0.42, rf + 0.06, 0.1, 0.6, "blanc", n=32)
    Z.dur.append(cyl("eau", rf - 0.3, 0.06, (0, 0, 0.42), "eau", verts=32))
    # vasques
    Z.dur.append(cyl("pied", 0.36, 1.1, (0, 0, 0.95), "pierre", verts=14))
    Z.dur.append(cyl("vasque", 0.45, 0.32, (0, 0, 1.55), "blanc", r2=1.15, verts=24))
    Z.dur.append(cyl("eauHaute", 1.05, 0.05, (0, 0, 1.69), "eau", verts=24))
    Z.dur.append(cyl("colonne", 0.18, 0.7, (0, 0, 2.0), "pierre", verts=12))
    Z.dur.append(cyl("coupe", 0.22, 0.2, (0, 0, 2.42), "blanc", r2=0.6, verts=18))
    Z.dur.append(cyl("eauCoupe", 0.54, 0.04, (0, 0, 2.5), "eau", verts=18))
    Z.dur.append(sphere("pomme", 0.16, (0, 0, 2.7), "or", subdiv=2))
    # nappes d'eau qui tombent : lumineuses la nuit
    Z.dur.append(cyl("nappe", 1.1, 1.2, (0, 0, 1.06), mat="emissiveBlueRadialGradient", verts=24, caps=False, r2=1.16))
    Z.dur.append(cyl("nappeHaute", 0.58, 0.75, (0, 0, 2.1), mat="emissiveBlueRadialGradient", verts=18, caps=False, r2=0.6))
    # poissons-jets autour
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        x, y = math.cos(a) * (rf - 0.2), math.sin(a) * (rf - 0.2)
        Z.dur.append(box("jet", (0.18, 0.18, 0.3), (x, y, 0.75), "bleuPierre", bevel=0.04, rot=(0, 0, a)))
    Z.tubes.append((rf + 0.06, 0.65, (0, 0, 0.325)))
    Z.tubes.append((0.5, 2.8, (0, 0, 1.4)))
    return Z.build(8)


# ------------------------------------------------------------------ arche d'entrée

def portail():
    gx, gz = polar(LAYOUT["portal"]["angle"], LAYOUT["portal"]["r"])
    Z = Zone("portail", gx, gz)
    ecart, h = 3.4, 4.2
    for s in (-1, 1):
        x = s * ecart
        Z.dur += [box("pilier", (0.7, 0.7, h), (x, 0, h / 2), "bleuPierre", bevel=0.06),
                  box("base", (1.0, 1.0, 0.5), (x, 0, 0.25), "pierre", bevel=0.05),
                  box("chapiteau", (0.95, 0.95, 0.25), (x, 0, h + 0.12), "pierre", bevel=0.04)]
        Z.dur += lanterne(x + s * 0.9, -0.2, 0, 2.2)
        Z.solide((0.8, 0.8, h + 0.3), (x, 0, (h + 0.3) / 2))
    Z.dur.append(box("linteau", (ecart * 2 + 1.4, 0.7, 0.6), (0, 0, h + 0.55), "bleuNuit", bevel=0.06))
    Z.dur.append(box("bandeau", (ecart * 2 + 1.0, 0.1, 0.42), (0, -0.37, h + 0.55), "creme", bevel=0.03))
    # texte des deux côtés (la caméra regarde vers le nord, mais on passe dans les deux sens)
    Z.dur.append(texte("nom", "LE MONDE DE YANI", 0.34, (0, -0.44, h + 0.43), col="bleuNuit", depth=0.05))
    Z.dur.append(box("bandeauNord", (ecart * 2 + 1.0, 0.1, 0.42), (0, 0.37, h + 0.55), "creme", bevel=0.03))
    t = texte("nomNord", "LE MONDE DE YANI", 0.34, (0, 0.44, h + 0.43), rot=(math.pi / 2, 0, math.pi), col="bleuNuit", depth=0.05)
    Z.dur.append(t)
    # petite étoile au sommet
    Z.dur.append(sphere("etoile", 0.3, (0, 0, h + 1.15), "jaune", subdiv=1, smooth=False))
    Z.dur.append(glow("etoileLueur", (0.32, 0.32, 0.32), (0, 0, h + 1.15), "emissiveOrangeRadialGradient"))
    Z.solide((ecart * 2 + 1.4, 0.7, 0.6), (0, 0, h + 0.55))
    return Z.build(9)


# ------------------------------------------------------------------ piste et piscine

def velo(x, y, rz, cadre="rouge"):
    p = []
    for s in (-0.55, 0.55):
        p.append(torus("roue", 0.34, 0.035, (s, 0, 0.36), "noir", rot=(math.pi / 2, 0, 0), major=20, minor=6))
        p.append(cyl("moyeu", 0.04, 0.06, (s, 0, 0.36), "metal", axis="Y", verts=6))
    tubes = [((-0.55, 0.36), (0.0, 0.36)), ((0.0, 0.36), (0.45, 0.82)), ((-0.12, 0.85), (0.45, 0.82)),
             ((-0.55, 0.36), (-0.12, 0.85)), ((0.0, 0.36), (-0.12, 0.85)), ((0.55, 0.36), (0.45, 0.82))]
    for (x0, z0), (x1, z1) in tubes:
        L = math.hypot(x1 - x0, z1 - z0)
        a = math.atan2(z1 - z0, x1 - x0)
        p.append(cyl("tube", 0.03, L, ((x0 + x1) / 2, 0, (z0 + z1) / 2), cadre, axis="X", verts=6, rot=(0, -a, 0)))
    p.append(box("selle", (0.26, 0.11, 0.06), (-0.14, 0, 0.92), "noir", bevel=0.02))
    p.append(cyl("guidon", 0.025, 0.5, (0.47, 0, 0.92), "chrome", axis="Y", verts=6))
    put(p, (x, y, 0), rz)
    return p


def sport():
    t, pool = LAYOUT["track"], LAYOUT["pool"]
    Z = Zone("sport", t["x"], t["z"])
    a = t["straight"] / 2
    R0, R1 = t["r"] - t["w"] / 2, t["r"] + t["w"] / 2
    # -------- piste : trois couloirs
    Z.deco.append(stade("piste", R0, R1, 0.04, "piste", a))
    for k in range(4):
        rho = R0 + k * t["w"] / 3
        Z.deco.append(stade("ligne", rho - 0.04, rho + 0.04, 0.05, "ligne", a))
    # ligne d'arrivée sur la droite nord, à x = +4 (on court dans le sens inverse des aiguilles)
    xa = 4.0
    Z.deco.append(box("arrivee", (0.18, t["w"], 0.012), (xa, t["r"], 0.052), "ligne"))
    for k in range(6):
        for j in range(2):
            if (k + j) % 2 == 0:
                Z.deco.append(box("damier", (0.18, t["w"] / 6, 0.013), (xa + 0.18 + j * 0.18, R0 + (k + 0.5) * t["w"] / 6, 0.053), "noir"))
    for k in range(3):
        n = texte("couloir", str(k + 1), 0.55, (xa - 1.0, R0 + (k + 0.5) * t["w"] / 3, 0.055), rot=(0, 0, -math.pi / 2), col="ligne", depth=0.01)
        Z.deco.append(n)
    # arche d'arrivée au-dessus de la piste
    ha = 3.3
    for y in (R0 - 0.45, R1 + 0.45):
        Z.dur += [box("poteau", (0.28, 0.28, ha), (xa, y, ha / 2), "blanc", bevel=0.03),
                  box("pied", (0.5, 0.5, 0.2), (xa, y, 0.1), "gris")]
        Z.solide((0.32, 0.32, ha), (xa, y, ha / 2))
    Z.dur.append(box("traverse", (0.32, R1 - R0 + 1.3, 0.75), (xa, t["r"], ha + 0.2), "bleuNuit", bevel=0.04))
    Z.dur.append(texte("ARRIVEE", "ARRIVÉE", 0.42, (xa + 0.17, t["r"], ha + 0.12), rot=(math.pi / 2, 0, math.pi / 2), col="jaune", depth=0.03))
    Z.dur.append(texte("ARRIVEE2", "ARRIVÉE", 0.42, (xa - 0.17, t["r"], ha + 0.12), rot=(math.pi / 2, 0, -math.pi / 2), col="jaune", depth=0.03))
    # tableau d'affichage derrière la tribune est, tourné vers le sud (vers la caméra)
    sx, sy = 6.7, R1 + 3.9
    for dx in (-1.5, 1.5):
        Z.dur.append(box("mat", (0.22, 0.22, 3.2), (sx + dx, sy + 0.1, 1.6), "gris"))
        Z.solide((0.26, 0.26, 3.2), (sx + dx, sy + 0.1, 1.6))
    Z.dur.append(box("cadre", (3.4, 0.25, 1.55), (sx, sy + 0.1, 3.6), "bleuNuit", bevel=0.05))
    Z.dur.append(texte("CHRONO", "CHRONO", 0.28, (sx, sy - 0.04, 4.55), col="jaune", depth=0.04))
    Z.dur.append(box("fronton", (1.9, 0.2, 0.45), (sx, sy + 0.1, 4.6), "bleuNuit", bevel=0.04))
    Z.images.append(put_image("imageChrono__sport", 3.1, 1.25, (sx, sy - 0.04, 3.6), 0.0))
    # tribunes au nord, de part et d'autre du chemin d'accès
    for s in (-1, 1):
        x0, x1 = s * 3.2, s * 10.2
        xm, w = (x0 + x1) / 2, abs(x1 - x0)
        for r in range(3):
            y = R1 + 1.2 + r * 0.8
            hz = 0.35 * (r + 1)
            Z.dur.append(box("gradin", (w, 0.8, hz), (xm, y, hz / 2), "pierre"))
            Z.dur.append(box("assise", (w - 0.2, 0.42, 0.08), (xm, y - 0.12, hz + 0.04), ["rouge", "bleu", "jaune"][r]))
        Z.solide((w, 2.4, 0.7), (xm, R1 + 2.0, 0.35))
        Z.solide((w, 0.8, 1.05), (xm, R1 + 2.8, 0.525))
    # -------- piscine (dans le creux peint par terrain.py ; l'eau est celle du moteur)
    pw, pd = pool["w"], pool["d"]
    fond = -1.4
    hw = pw / 2
    hd = pd / 2
    # margelle
    for x, y, sx, sy in ((0, hd + 0.25, pw + 1.0, 0.5), (0, -hd - 0.25, pw + 1.0, 0.5), (hw + 0.25, 0, 0.5, pd), (-hw - 0.25, 0, 0.5, pd)):
        Z.dur.append(box("margelle", (sx, sy, 0.14), (x, y, 0.05), "blanc", bevel=0.03))
        Z.solide((sx, sy, 0.14), (x, y, 0.05))
    # parois carrelées et fond
    for x, y, sx, sy in ((0, hd + 0.1, pw, 0.2), (0, -hd - 0.1, pw, 0.2), (hw + 0.1, 0, 0.2, pd), (-hw - 0.1, 0, 0.2, pd)):
        Z.dur.append(box("paroi", (sx, sy, -fond), (x, y, fond / 2), "turquoise"))
        Z.solide((sx, sy, -fond), (x, y, fond / 2))
    Z.dur.append(box("fond", (pw, pd, 0.1), (0, 0, fond - 0.05), "ciel"))
    Z.solide((pw, pd, 0.1), (0, 0, fond - 0.05))
    for k in range(4):
        y = -hd + (k + 0.5) * pd / 4
        Z.dur.append(box("repere", (pw - 2, 0.16, 0.01), (0, y, fond + 0.006), "bleuNuit"))
    # escalier dans l'angle est pour sortir de l'eau
    for k in range(4):
        hz = 0.35 * (k + 1)
        Z.dur.append(box("marche", (0.5, 1.4, hz), (hw - 0.25 - (3 - k) * 0.5, hd - 0.7, fond + hz / 2), "blanc"))
        Z.solide((0.5, 1.4, hz), (hw - 0.25 - (3 - k) * 0.5, hd - 0.7, fond + hz / 2))
    for s in (-1, 1):
        Z.dur.append(torus("rampe", 0.55, 0.035, (hw - 0.5, hd - 0.7 + s * 0.75, 0.15), "chrome", rot=(0, math.pi / 2, math.pi / 2), major=16, minor=5))
    # lignes d'eau
    for k in range(1, 4):
        y = -hd + k * pd / 4
        for i in range(28):
            x = -hw + 0.25 + i * (pw - 0.5) / 27
            Z.deco.append(cyl("bouee", 0.07, 0.18, (x, y, -0.29), "rouge" if (i // 3) % 2 == 0 else "blanc", axis="X", verts=6))
    # plots de départ à l'ouest
    for k in range(4):
        y = -hd + (k + 0.5) * pd / 4
        Z.dur.append(box("plot", (0.55, 0.55, 0.55), (-hw - 0.3, y, 0.3), "blanc", bevel=0.03, rot=(0, -0.12, 0)))
        Z.dur.append(box("numero", (0.02, 0.3, 0.3), (-hw - 0.02, y, 0.3), "bleu"))
        Z.dur.append(texte("n", str(k + 1), 0.24, (-hw - 0.005, y, 0.2), rot=(math.pi / 2, 0, math.pi / 2), col="blanc", depth=0.01))
        Z.solide((0.55, 0.55, 0.6), (-hw - 0.3, y, 0.3))
    # chaise de maître-nageur sur la plage nord
    cx, cy = 2.5, hd + 1.3
    for sx in (-0.35, 0.35):
        for sy in (-0.3, 0.3):
            Z.dur.append(cyl("pied", 0.045, 1.6, (cx + sx, cy + sy, 0.8), "blanc", verts=6))
    Z.dur += [box("siege", (0.8, 0.7, 0.08), (cx, cy, 1.6), "bois"),
              box("dossier", (0.8, 0.08, 0.6), (cx, cy + 0.33, 1.9), "bois"),
              box("croix1", (0.3, 0.02, 0.09), (cx, cy + 0.38, 1.95), "rouge"),
              box("croix2", (0.09, 0.02, 0.3), (cx, cy + 0.38, 1.95), "rouge"),
              cyl("parasol", 0.04, 1.2, (cx, cy + 0.2, 2.4), "blanc", verts=6),
              cyl("toile", 0.9, 0.3, (cx, cy + 0.2, 3.1), "rouge", r2=0.05, verts=10)]
    Z.solide((0.9, 0.8, 1.7), (cx, cy, 0.85))
    # panneau de la piscine (point natation)
    Z.dur += [box("panneau", (0.1, 1.6, 1.0), (-hw - 1.6, 0, 1.4), "bleuNuit", bevel=0.03),
              cyl("poteauP", 0.05, 1.0, (-hw - 1.6, -0.6, 0.5), "metal", verts=6),
              cyl("poteauP", 0.05, 1.0, (-hw - 1.6, 0.6, 0.5), "metal", verts=6),
              texte("PISCINE", "PISCINE", 0.3, (-hw - 1.54, 0, 1.55), rot=(math.pi / 2, 0, math.pi / 2), col="blanc", depth=0.02),
              texte("bassin", f"{int(pw)} m", 0.2, (-hw - 1.54, 0, 1.15), rot=(math.pi / 2, 0, math.pi / 2), col="ciel", depth=0.02)]
    Z.solide((0.2, 1.6, 1.9), (-hw - 1.6, 0, 0.95))
    # range-vélos près de l'entrée nord
    bx, by = -5.2, R1 + 5.6
    for i in range(4):
        Z.dur.append(torus("arceau", 0.36, 0.03, (bx + i * 0.7, by, 0.36), "metal", rot=(math.pi / 2, 0, 0), major=14, minor=5))
    Z.dur += velo(bx + 0.35, by - 0.05, 0.0, "rouge") + velo(bx + 1.75, by + 0.05, math.pi, "bleu")
    Z.solide((3.2, 0.6, 0.9), (bx + 1.05, by, 0.45))
    # lampadaires autour
    for x, y in ((-a - 1, R1 + 1.4), (a + 1, R1 + 1.4), (-a - 1, -R1 - 1.4), (a + 1, -R1 - 1.4)):
        Z.dur += lanterne(x, y, 0, 3.0)
        Z.solide((0.35, 0.35, 3.4), (x, y, 1.7))
    # points d'interaction
    Z.points += [("Course", (xa + 1.2, R1 + 0.7, 0.4)), ("Velo", (bx + 1.0, by - 0.9, 0.4)), ("Natation", (-hw - 1.0, -1.4, 0.4))]
    # le chrono lit ces deux valeurs : demi-longueur des droites et rayon de la piste
    return Z.build(26)


def put_image(nom, w, h, loc, rz):
    o = image_plane(nom, w, h, (0, 0, 0))
    put([o], loc, rz)
    return o


def main():
    reset()
    roots = [fontaine(), portail(), sport()]
    export(os.path.join(ROOT, "static", "yani", "decor.glb"), roots)


main()
