"""
Le décor de l'île hors bâtiments : fontaine de la place, arche d'entrée, piste et piscine,
routes goudronnées, circuit automobile, ponts et rochers.

    python3 scripts/terrain.py          # écrit d'abord blender/genere.json
    blender -b --factory-startup --python blender/decor.py

Écrit static/yani/decor.glb. Chaque racine (fontaine, portail, sport, routes, circuit, ponts,
rochers) est une zone chargée comme un bâtiment par sources/yani/Batiments.js : un maillage
physique fixe avec ses boîtes de collision, un maillage purement visuel, un maillage plat
qui ne projette pas d'ombre, des points d'interaction.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib import (ROOT, box, collider, colorize, cyl, empty, export, glow, image_plane, langues, merge,  # noqa: E402
                 new_object, place, polar, put, reset, sphere, texte, texte2, torus, tris, tube)

import json  # noqa: E402

LAYOUT = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
GEN = json.load(open(os.path.join(ROOT, "blender", "genere.json")))
R = random.Random(7)


class Zone:
    """une racine du décor : pièces physiques, pièces visuelles, collisions, points"""

    def __init__(self, nom, gx, gz):
        self.nom, self.gx, self.gz = nom, gx, gz
        self.dur, self.deco, self.cols, self.tubes, self.points, self.images = [], [], [], [], [], []
        self.plat = []  # sols peints, lignes : pas d'ombre portée
        self.mobiles = []  # (nom, pièces autour de l'origine, position, collisions, masse) : objets qu'on renverse

    def loc(self, x, z, h=0.0):
        """point du jeu (x, z) vers les coordonnées Blender locales de la zone"""
        return (x - self.gx, -(z - self.gz), h)

    def solide(self, size, loc, rz=0.0):
        self.cols.append((size, loc, rz))

    def build(self, rayon_vue, rayon_zone=None):
        root = empty(self.nom, (self.gx, -self.gz, 0))
        tops = []
        for k, o in enumerate(langues([self.dur, self.deco, self.plat])):
            o.name = f"langue{o['langue']}{k}__{self.nom}"
            tops.append(o)
        if self.dur:
            dur = merge(f"{self.nom}PhysicalFixed__{self.nom}", self.dur)
            for size, loc, rz in self.cols:
                collider(dur, size, loc, (0, 0, rz))
            for r, h, loc in self.tubes:
                tube(dur, r, h, loc)
            tops.append(dur)
        if self.deco:
            tops.append(merge(f"{self.nom}Deco__{self.nom}", self.deco))
        if self.plat:
            plat = merge(f"{self.nom}Plat__{self.nom}", [o for o in self.plat if o is not None])
            plat["ombre"] = 0
            tops.append(plat)
        tops += self.images
        for nom, parts, loc, cols, masse in self.mobiles:
            o = merge(f"{nom}PhysicalDynamic__{self.nom}", parts)
            o.location = loc
            o["mass"] = masse
            for forme, size, cl in cols:
                empty(forme, cl, size, (0, 0, 0), o, kind="CUBE")
            tops.append(o)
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
    """lampadaire : une cage ajourée (quatre montants), le feu se voit de tous les côtés"""
    p = [cyl("mat", 0.07, h, (x, y, z + h / 2), "noir", verts=8),
         box("socle", (0.3, 0.3, 0.3), (x, y, z + 0.15), "ardoise", bevel=0.03),
         box("fond", (0.36, 0.36, 0.05), (x, y, z + h - 0.1), "noir"),
         glow("feu", (0.26, 0.26, 0.34), (x, y, z + h + 0.12), "emissiveOrangeRadialGradient"),
         box("chapeau", (0.46, 0.46, 0.08), (x, y, z + h + 0.34), "noir", bevel=0.02)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("montant", (0.05, 0.05, 0.44), (x + sx * 0.16, y + sy * 0.16, z + h + 0.12), "noir"))
    return p


# ------------------------------------------------------------------ fontaine

def fontaine():
    Z = Zone("fontaine", LAYOUT["place"]["x"], LAYOUT["place"]["z"])
    rf = LAYOUT["place"]["fountainR"]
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
    # filets d'eau qui tombent des vasques (plutôt que deux cylindres pleins qui ressemblaient à des lampes)
    def filets(r_haut, z_haut, z_bas, n, nom):
        for k in range(n):
            a = k * math.tau / n + 0.13
            ca, sa = math.cos(a), math.sin(a)
            h = z_haut - z_bas
            # un peu évasé vers le bas : l'eau s'écarte de la vasque en tombant
            for j, (t0, t1) in enumerate(((0.0, 0.5), (0.5, 1.0))):
                rr = r_haut + 0.04 + 0.1 * (t0 + t1) / 2
                zc = z_haut - h * (t0 + t1) / 2
                Z.dur.append(box(nom, (0.03, 0.1 - 0.02 * j, h * (t1 - t0) + 0.02), (ca * rr, sa * rr, zc), mat="emissiveBlueRadialGradient", rot=(0, 0, a)))
            # éclaboussure là où le filet touche l'eau
            rr = r_haut + 0.16
            Z.plat.append(cyl("ecume", 0.11, 0.012, (ca * rr, sa * rr, z_bas + 0.006), "blanc", verts=8))
    filets(1.15, 1.67, 0.45, 14, "filet")
    filets(0.6, 2.49, 1.71, 9, "filetHaut")
    # quatre jets en arc depuis les bouches, vers la vasque
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        ca, sa = math.cos(a), math.sin(a)
        r0, r1 = rf - 0.3, 1.25
        for j in range(9):
            t = (j + 0.5) / 9
            r = r0 + (r1 - r0) * t
            z = 0.82 + 0.9 * 4 * t * (1 - t) - 0.35 * t
            Z.dur.append(sphere("goutte", 0.06 - 0.015 * t, (ca * r, sa * r, z), mat="emissiveBlueRadialGradient", subdiv=1))
    # nénuphars et une fleur
    for k, (x, y, rr, rz) in enumerate(((1.55, 0.7, 0.24, 0.4), (-1.3, 1.25, 0.2, 2.1), (0.35, -1.75, 0.22, 4.0))):
        Z.plat.append(cyl("nenuphar", rr, 0.015, (x, y, 0.455), "vertClair", verts=10, rot=(0, 0, rz)))
        if k == 0:
            Z.dur.append(sphere("fleur", 0.07, (x + 0.05, y, 0.5), "rose", subdiv=1, scale=(1, 1, 0.7)))
    # petites lumières sous l'eau, au pied des vasques : elles éclairent la fontaine la nuit
    for k in range(6):
        a = k * math.tau / 6
        Z.dur.append(glow("spot", (0.2, 0.2, 0.04), (math.cos(a) * 1.55, math.sin(a) * 1.55, 0.43), "emissiveWhiteRadialGradient"))
    # poissons-jets autour
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        x, y = math.cos(a) * (rf - 0.2), math.sin(a) * (rf - 0.2)
        Z.dur.append(box("jet", (0.18, 0.18, 0.3), (x, y, 0.75), "bleuPierre", bevel=0.04, rot=(0, 0, a)))
        Z.dur.append(box("bouche", (0.1, 0.1, 0.06), (x - math.cos(a) * 0.1, y - math.sin(a) * 0.1, 0.84), "ardoise", rot=(0, 0, a)))
    Z.tubes.append((rf + 0.06, 0.65, (0, 0, 0.325)))
    Z.tubes.append((0.5, 2.8, (0, 0, 1.4)))
    return Z.build(8)


# ------------------------------------------------------------------ arche d'entrée

def etoile(nom, r_ext, r_int, epaisseur, loc, mat):
    """étoile à cinq branches, extrudée, dressée dans le plan XZ (visible du nord et du sud)"""
    bm = bmesh.new()
    pts = []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        r = r_ext if k % 2 == 0 else r_int
        pts.append((math.cos(a) * r, -epaisseur / 2, math.sin(a) * r))
    avant = [bm.verts.new(p) for p in pts]
    arriere = [bm.verts.new((x, -y, z)) for x, y, z in pts]
    ca, cb = bm.verts.new((0, -epaisseur / 2, 0)), bm.verts.new((0, epaisseur / 2, 0))
    for k in range(10):
        j = (k + 1) % 10
        bm.faces.new((ca, avant[j], avant[k]))
        bm.faces.new((cb, arriere[k], arriere[j]))
        bm.faces.new((avant[k], avant[j], arriere[j], arriere[k]))
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(nom, bm)
    colorize(ob, None, mat)
    return place(ob, loc)


def portail():
    Z = Zone("portail", LAYOUT["portal"]["x"], LAYOUT["portal"]["z"])
    ecart, h = 3.4, 4.2
    for s in (-1, 1):
        x = s * ecart
        Z.dur += [box("pilier", (0.7, 0.7, h), (x, 0, h / 2), "bleuPierre", bevel=0.06),
                  box("base", (1.0, 1.0, 0.5), (x, 0, 0.25), "pierre", bevel=0.05),
                  box("chapiteau", (0.95, 0.95, 0.25), (x, 0, h + 0.12), "pierre", bevel=0.04)]
        Z.dur += lanterne(x + s * 0.9, -0.2, 0, 2.2)
        Z.solide((0.8, 0.8, h + 0.3), (x, 0, (h + 0.3) / 2))
    Z.dur.append(box("linteau", (ecart * 2 + 1.4, 0.7, 0.6), (0, 0, h + 0.55), "bleuNuit", bevel=0.06))
    # bandeau sombre et lettres lumineuses : lisibles de jour comme de nuit
    Z.dur.append(box("bandeau", (ecart * 2 + 1.0, 0.1, 0.46), (0, -0.37, h + 0.55), "ardoise", bevel=0.03))
    # texte des deux côtés (la caméra regarde vers le nord, mais on passe dans les deux sens)
    Z.dur += texte2("nom", "LE MONDE DE YANI", "YANI'S WORLD", 0.34, (0, -0.44, h + 0.41), mat="emissiveWhiteRadialGradient", depth=0.05)
    Z.dur.append(box("bandeauNord", (ecart * 2 + 1.0, 0.1, 0.46), (0, 0.37, h + 0.55), "ardoise", bevel=0.03))
    Z.dur += texte2("nomNord", "LE MONDE DE YANI", "YANI'S WORLD", 0.34, (0, 0.44, h + 0.41), rot=(math.pi / 2, 0, math.pi), mat="emissiveWhiteRadialGradient", depth=0.05)
    # étoile à cinq branches au sommet, debout et lumineuse (une boule à facettes passait pour une bestiole)
    Z.dur.append(etoile("etoile", 0.55, 0.23, 0.16, (0, 0, h + 1.25), "emissiveOrangeRadialGradient"))
    Z.dur.append(box("etoilePied", (0.12, 0.12, 0.4), (0, 0, h + 0.95), "bleuNuit"))
    Z.solide((ecart * 2 + 1.4, 0.7, 0.6), (0, 0, h + 0.55))
    rz = math.radians(LAYOUT["portal"].get("rot", 0))
    if rz:
        put(Z.dur, (0, 0, 0), -rz)
        Z.cols = [(size, (math.cos(-rz) * x - math.sin(-rz) * y, math.sin(-rz) * x + math.cos(-rz) * y, zz), r - rz)
                  for size, (x, y, zz), r in Z.cols]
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
    Z.plat.append(stade("piste", R0, R1, 0.04, "piste", a))
    for k in range(4):
        rho = R0 + k * t["w"] / 3
        Z.plat.append(stade("ligne", rho - 0.04, rho + 0.04, 0.05, "ligne", a))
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
    Z.dur += texte2("ARRIVEE", "ARRIVÉE", "FINISH", 0.42, (xa + 0.17, t["r"], ha + 0.12), rot=(math.pi / 2, 0, math.pi / 2), col="jaune", depth=0.03)
    Z.dur += texte2("ARRIVEE2", "ARRIVÉE", "FINISH", 0.42, (xa - 0.17, t["r"], ha + 0.12), rot=(math.pi / 2, 0, -math.pi / 2), col="jaune", depth=0.03)
    # tableau d'affichage derrière la tribune est, tourné vers le sud (vers la caméra)
    sx, sy = 6.7, R1 + 3.9
    for dx in (-1.5, 1.5):
        Z.dur.append(box("mat", (0.22, 0.22, 3.2), (sx + dx, sy + 0.1, 1.6), "gris"))
        Z.solide((0.26, 0.26, 3.2), (sx + dx, sy + 0.1, 1.6))
    Z.dur.append(box("cadre", (3.4, 0.25, 1.55), (sx, sy + 0.1, 3.6), "bleuNuit", bevel=0.05))
    Z.dur += texte2("CHRONO", "CHRONO", "TIMER", 0.28, (sx, sy - 0.04, 4.55), col="jaune", depth=0.04)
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
              *texte2("PISCINE", "PISCINE", "POOL", 0.3, (-hw - 1.54, 0, 1.55), rot=(math.pi / 2, 0, math.pi / 2), col="blanc", depth=0.02),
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

# ------------------------------------------------------------------ sols plats le long d'une ligne

def _maillage(nom, verts, faces, col, mat=None):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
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


def normales(pts, ferme):
    """normale (vers la droite du sens de parcours) en chaque point d'une polyligne du jeu"""
    n = len(pts)
    out = []
    for i in range(n):
        if ferme:
            a, b = pts[i - 1], pts[(i + 1) % n]
        else:
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, tz) or 1.0
        out.append((-tz / l, tx / l))
    return out


def ruban(Z, nom, pts, d0, d1, h, col, ferme=False, norms=None, mat=None):
    """bande plate entre les décalages latéraux d0 et d1 (négatif = à gauche) le long d'une polyligne du jeu"""
    if len(pts) < 2:
        return None
    norms = norms or normales(pts, ferme)
    verts, faces = [], []
    for (x, z), (nx, nz) in zip(pts, norms):
        verts.append(Z.loc(x + nx * d0, z + nz * d0, h))
        verts.append(Z.loc(x + nx * d1, z + nz * d1, h))
    n = len(pts)
    for i in range(n if ferme else n - 1):
        j = (i + 1) % n
        faces.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    return _maillage(nom, verts, faces, col, mat)


def troncons_libres(pts, libre):
    """découpe une polyligne en morceaux continus là où libre[i] est vrai"""
    out, cur = [], []
    for p, ok in zip(pts, libre):
        if ok:
            cur.append(p)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [c for c in out if len(c) > 1]


def pointilles(pts, plein, vide):
    """morceaux de polyligne de longueur « plein » tous les plein + vide mètres"""
    out, cur, s = [], [], 0.0
    for i, p in enumerate(pts):
        if i:
            s += math.dist(pts[i - 1], p)
        if (s % (plein + vide)) < plein:
            cur.append(p)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [c for c in out if len(c) > 1]


def rectangle_plat(Z, nom, x, z, tx, tz, longueur, largeur, h, col):
    """rectangle posé à plat, centré en (x, z), long de « longueur » dans la direction (tx, tz)"""
    nx, nz = -tz, tx
    coins = [(-longueur / 2, -largeur / 2), (longueur / 2, -largeur / 2), (longueur / 2, largeur / 2), (-longueur / 2, largeur / 2)]
    verts = [Z.loc(x + tx * a + nx * b, z + tz * a + nz * b, h) for a, b in coins]
    return _maillage(nom, verts, [(0, 1, 2, 3)], col)


def angle_blender(tx, tz):
    """rotation autour de z (Blender) qui aligne l'axe X local sur la direction (tx, tz) du jeu"""
    return math.atan2(-tz, tx)


# ------------------------------------------------------------------ routes goudronnées

def routes():
    Z = Zone("routes", 0, 0)
    tr = GEN["routes"]
    circuit_pts = [tuple(p) for p in GEN["circuit"]["pts"]]
    for k, t in enumerate(tr):
        pts = [tuple(p) for p in t["pts"]]
        ferme = bool(t.get("ferme"))
        w = t["w"]
        h = 0.02 + 0.005 * (k % 3)
        Z.plat.append(ruban(Z, "goudron", pts, -w / 2, w / 2, h, "asphalte", ferme))
        # lignes interrompues aux carrefours (près d'une autre route ou du circuit)
        autres = [(tuple(p), o["w"]) for o in tr if o["route"] != t["route"] for p in o["pts"]]
        autres += [(p, GEN["circuit"]["w"]) for p in circuit_pts]
        libre = [all((x - ox) ** 2 + (z - oz) ** 2 > (ow / 2 + w / 2 + 1.2) ** 2 for (ox, oz), ow in autres) for x, z in pts]
        norms = normales(pts, ferme)
        for morceau in troncons_libres(pts, libre):
            nm = normales(morceau, False)
            for cote in (-1, 1):
                d = cote * (w / 2 - 0.35)
                Z.plat.append(ruban(Z, "bord", morceau, d - 0.08, d + 0.08, h + 0.004, "asphalteBord", norms=nm))
            for tiret in pointilles(morceau, 2.0, 2.5):
                Z.plat.append(ruban(Z, "tiret", tiret, -0.08, 0.08, h + 0.004, "asphalteBord"))
    return Z.build(140)


# ------------------------------------------------------------------ circuit

def pile_pneus(Z, x, z, n=3):
    parts = []
    for k in range(n):
        parts.append(torus("pneu", 0.36, 0.16, Z.loc(x, z, 0.16 + k * 0.3), "pneu", major=12, minor=6))
    parts.append(cyl("jante", 0.22, 0.02, Z.loc(x, z, 0.32 + (n - 1) * 0.3), "blanc" if R.random() < 0.5 else "rouge", verts=10))
    Z.tubes.append((0.52, n * 0.3 + 0.05, Z.loc(x, z, (n * 0.3 + 0.05) / 2)))
    return parts


def circuit():
    C = GEN["circuit"]
    pts = [tuple(p) for p in C["pts"]]
    norms = [tuple(v) for v in C["norm"]]
    tang = [tuple(v) for v in C["tang"]]
    n, w = len(pts), C["w"]
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    gx, gz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    rayon = max(max(xs) - min(xs), max(zs) - min(zs)) / 2 + 12
    Z = Zone("circuit", gx, gz)

    # goudron et lignes de bord
    Z.plat.append(ruban(Z, "piste", pts, -w / 2, w / 2, 0.035, "asphalte", True, norms))
    for cote in (-1, 1):
        d = cote * (w / 2 - 0.3)
        Z.plat.append(ruban(Z, "bord", pts, d - 0.12, d + 0.12, 0.04, "blanc", True, norms))

    # vibreurs rouges et blancs dans les virages, des deux côtés
    virage = [abs(k) > 1 / 36 for k in C["courb"]]
    zone = [any(virage[(i + d) % n] for d in range(-5, 6)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        if not (zone[i] and zone[j]):
            continue
        rouge = int(C["s"][i] / 1.6) % 2 == 0
        for d0, d1 in ((w / 2, w / 2 + 1.1), (-w / 2 - 1.1, -w / 2)):
            verts = [Z.loc(pts[i][0] + norms[i][0] * d0, pts[i][1] + norms[i][1] * d0, 0.055),
                     Z.loc(pts[j][0] + norms[j][0] * d0, pts[j][1] + norms[j][1] * d0, 0.055),
                     Z.loc(pts[j][0] + norms[j][0] * d1, pts[j][1] + norms[j][1] * d1, 0.055),
                     Z.loc(pts[i][0] + norms[i][0] * d1, pts[i][1] + norms[i][1] * d1, 0.055)]
            Z.plat.append(_maillage("vibreur", verts, [(0, 1, 2, 3)], "rouge" if rouge else "blanc"))

    # piles de pneus à l'extérieur des virages les plus serrés
    i = 0
    while i < n:
        if not zone[i]:
            i += 1
            continue
        j = i
        while j < n and zone[j]:
            j += 1
        k = max(range(i, j), key=lambda q: abs(C["courb"][q]))
        dehors = -1 if C["courb"][k] > 0 else 1   # virage à droite : l'extérieur est à gauche
        for dk in (-6, -3, 0, 3, 6):
            q = (k + dk) % n
            if "sec" in C and not C["sec"][q][0 if dehors < 0 else 1]:
                continue  # le bord du virage donne sur l'eau : pas de pneus qui flottent
            x = pts[q][0] + norms[q][0] * dehors * (w / 2 + 3.2)
            z = pts[q][1] + norms[q][1] * dehors * (w / 2 + 3.2)
            Z.dur += pile_pneus(Z, x, z, 3 if dk % 2 == 0 else 2)
        i = j

    # ligne de départ en damier et grille
    i0 = C["depart"]
    (x0, z0), (tx, tz), (nx, nz) = pts[i0], tang[i0], norms[i0]
    for a in range(8):
        for b in range(2):
            col = "noir" if (a + b) % 2 else "blanc"
            cx = x0 + tx * (b - 0.5) * 0.9 + nx * (a - 3.5) * w / 8
            cz = z0 + tz * (b - 0.5) * 0.9 + nz * (a - 3.5) * w / 8
            Z.plat.append(rectangle_plat(Z, "damier", cx, cz, tx, tz, 0.9, w / 8, 0.045, col))
    for k in range(4):
        recul = 5 + k * 4.5
        lat = (1 if k % 2 == 0 else -1) * w / 4
        cx, cz = x0 - tx * recul + nx * lat, z0 - tz * recul + nz * lat
        Z.plat.append(rectangle_plat(Z, "grille", cx, cz, tx, tz, 0.22, 2.2, 0.045, "blanc"))
        for s_ in (-1, 1):
            Z.plat.append(rectangle_plat(Z, "grille", cx - tx * 0.6 + nx * s_ * 1.0, cz - tz * 0.6 + nz * s_ * 1.0, tx, tz, 1.2, 0.2, 0.045, "blanc"))

    # portique de départ, feux vers les voitures qui arrivent
    rz = angle_blender(tx, tz)
    P = Z.loc(x0 + tx * 1.2, z0 + tz * 1.2)
    port = []
    ecart = w / 2 + 1.2
    hp = 5.4
    for s_ in (-1, 1):
        port += [box("poteau", (0.42, 0.42, hp), (0, s_ * ecart, hp / 2), "bleuNuit", bevel=0.04),
                 box("pied", (0.8, 0.8, 0.3), (0, s_ * ecart, 0.15), "gris", bevel=0.03)]
    port += [box("poutre", (0.6, 2 * ecart + 0.6, 0.9), (0, 0, hp), "bleuNuit", bevel=0.05),
             box("bandeau", (0.08, 2 * ecart - 0.4, 0.6), (-0.33, 0, hp), "jaune", bevel=0.02),
             box("bandeauDos", (0.08, 2 * ecart - 0.4, 0.6), (0.33, 0, hp), "jaune", bevel=0.02),
             texte("CIRCUIT", "CIRCUIT", 0.4, (-0.38, 0, hp - 0.16), rot=(math.pi / 2, 0, -math.pi / 2), col="bleuNuit", depth=0.03),
             texte("CIRCUIT2", "CIRCUIT", 0.4, (0.38, 0, hp - 0.16), rot=(math.pi / 2, 0, math.pi / 2), col="bleuNuit", depth=0.03),
             box("panneauFeux", (0.2, 3.2, 0.7), (-0.2, 0, hp - 0.85), "noir", bevel=0.04)]
    for k in range(5):
        port.append(glow("feu", (0.12, 0.42, 0.42), (-0.32, (k - 2) * 0.62, hp - 0.85), "emissiveRedRadialGradient"))
    put(port, P, rz)
    Z.dur += port
    for s_ in (-1, 1):
        lx, ly = -math.sin(rz) * s_ * ecart, math.cos(rz) * s_ * ecart
        Z.solide((0.5, 0.5, hp), (P[0] + lx, P[1] + ly, hp / 2), rz)

    # tribune dans l'herbe intérieure, face à la ligne droite
    tri = []
    long_ = 14.0
    for r in range(3):
        y = -(w / 2 + 3.4 + r * 0.9)
        hz = 0.38 * (r + 1)
        tri.append(box("gradin", (long_, 0.9, hz), (0, y, hz / 2), "pierre"))
        tri.append(box("siege", (long_ - 0.4, 0.45, 0.1), (0, y + 0.15, hz + 0.05), ["rouge", "blanc", "bleu"][r]))
    for s_ in (-1, 1):
        for y in (-(w / 2 + 3.0), -(w / 2 + 5.7)):
            tri.append(cyl("pilier", 0.08, 3.6, (s_ * (long_ / 2 - 0.3), y, 1.8), "metal", verts=6))
    tri.append(box("toit", (long_ + 0.6, 3.6, 0.14), (0, -(w / 2 + 4.35), 3.65), "rouge", bevel=0.03, rot=(-0.12, 0, 0)))
    tri.append(box("toitBord", (long_ + 0.6, 0.1, 0.32), (0, -(w / 2 + 2.6), 3.6), "blanc"))
    Pt = Z.loc(x0 - tx * 10, z0 - tz * 10)
    put(tri, Pt, rz)
    Z.dur += tri
    cy = -(w / 2 + 4.3)
    Z.solide((long_, 3.0, 1.2), (Pt[0] - math.sin(rz) * cy, Pt[1] + math.cos(rz) * cy, 0.6), rz)

    # point d'interaction : au bord de la grille, côté tribune
    px, pz = x0 - tx * 3 + nx * (w / 2 + 1.6), z0 - tz * 3 + nz * (w / 2 + 1.6)
    Z.points.append(("Circuit", Z.loc(px, pz, 0.4)))
    return Z.build(rayon)


# ------------------------------------------------------------------ ponts

def ponts():
    zones = []
    for k, pt in enumerate(GEN["ponts"]):
        (ax, az), (bx, bz) = pt["a"], pt["b"]
        L_ = math.hypot(bx - ax, bz - az)
        tx, tz = (bx - ax) / L_, (bz - az) / L_
        mx, mz = (ax + bx) / 2, (az + bz) / 2
        Z = Zone(f"pont{k}", mx, mz)
        rz = angle_blender(tx, tz)
        w = pt["w"]
        parts = []
        # tablier : poutres et planches en travers
        for s_ in (-1, 1):
            parts.append(box("longeron", (L_, 0.35, 0.4), (0, s_ * (w / 2 - 0.3), -0.18), "boisFonce"))
        nb = int(L_ / 0.55)
        for i in range(nb):
            x = -L_ / 2 + (i + 0.5) * L_ / nb
            parts.append(box("planche", (L_ / nb - 0.05, w, 0.1), (x, 0, 0.02), "planche" if i % 2 else "plancheClaire"))
        # garde-corps : poteaux, lisse haute, lisse basse
        np_ = max(2, int(L_ / 2.2) + 1)
        for s_ in (-1, 1):
            y = s_ * (w / 2 - 0.15)
            for i in range(np_):
                x = -L_ / 2 + 0.2 + i * (L_ - 0.4) / (np_ - 1)
                parts.append(box("poteau", (0.18, 0.18, 1.15), (x, y, 0.62), "boisFonce", bevel=0.02))
            parts.append(box("lisse", (L_, 0.12, 0.12), (0, y, 1.12), "bois", bevel=0.02))
            parts.append(box("lisseBasse", (L_, 0.08, 0.08), (0, y, 0.6), "bois"))
            # lanternes aux quatre coins
            for ex in (-1, 1):
                parts += lanterne(ex * (L_ / 2 - 0.2), y + s_ * 0.05, 1.15, 0.6)
        # piles dans l'eau
        for ex in (-0.3, 0.3):
            for s_ in (-1, 1):
                parts.append(cyl("pile", 0.16, 2.0, (ex * L_, s_ * (w / 2 - 0.3), -1.1), "boisFonce", verts=8))
        put(parts, (0, 0, 0), rz)
        Z.dur += parts
        # le tablier tient la voiture ; garde-corps de chaque côté
        Z.solide((L_, w, 0.3), (0, 0, -0.1), rz)
        for s_ in (-1, 1):
            ly = s_ * (w / 2 - 0.15)
            Z.solide((L_, 0.2, 1.3), (-math.sin(rz) * ly, math.cos(rz) * ly, 0.65), rz)
        zones.append(Z.build(L_ / 2 + 8))
    return zones


# ------------------------------------------------------------------ rochers

def rocher(nom, taille, loc, col, rnd):
    o = sphere(nom, 1.0, (0, 0, 0), col, subdiv=1, smooth=False,
               scale=(taille * rnd.uniform(1.0, 1.5), taille * rnd.uniform(0.8, 1.2), taille * rnd.uniform(0.55, 0.85)))
    me = o.data
    for v in me.vertices:
        v.co.x *= rnd.uniform(0.82, 1.12)
        v.co.y *= rnd.uniform(0.82, 1.12)
        v.co.z *= rnd.uniform(0.85, 1.1)
    o.location = loc
    o.rotation_euler = (rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), rnd.uniform(0, math.tau))
    return o


def rochers():
    Z = Zone("rochers", 0, 0)
    rnd = random.Random(12)
    for x, z, t, y in GEN["rochers"]:
        col = rnd.choice(["roche", "rocheClaire", "roche", "rocheFoncee"])
        Z.dur.append(rocher("rocher", t, Z.loc(x, z, y + t * 0.25), col, rnd))
        Z.solide((t * 2.0, t * 1.7, t * 1.3), Z.loc(x, z, y + t * 0.3), rnd.uniform(0, math.pi))
        for _ in range(rnd.randint(1, 2)):
            a = rnd.uniform(0, math.tau)
            d = t * rnd.uniform(1.3, 1.9)
            tt = t * rnd.uniform(0.35, 0.55)
            Z.dur.append(rocher("caillou", tt, Z.loc(x + math.cos(a) * d, z + math.sin(a) * d, y + tt * 0.2),
                                rnd.choice(["roche", "rocheClaire", "rocheFoncee"]), rnd))
    return Z.build(140)



# ------------------------------------------------------------------ bowling en plein air

def quille():
    """une quille à l'échelle de la voiture : 1 m de haut"""
    p = [cyl("pied", 0.11, 0.12, (0, 0, 0.06), "blanc", r2=0.15, verts=10),
         cyl("ventre", 0.15, 0.3, (0, 0, 0.27), "blanc", r2=0.17, verts=10),
         cyl("epaule", 0.17, 0.25, (0, 0, 0.545), "blanc", r2=0.075, verts=10),
         cyl("col", 0.075, 0.14, (0, 0, 0.74), "rouge", r2=0.08, verts=10),
         sphere("tete", 0.1, (0, 0, 0.86), "blanc", subdiv=1)]
    return p


def bowling():
    B = LAYOUT["bowling"]
    x, z0, z1, w = B["x"], B["z0"], B["z1"], B["w"]
    Z = Zone("bowling", x, (z0 + z1) / 2)
    zq = z1 - 4.2                    # quille de tête
    # piste en lattes, gouttières, ligne de faute, flèches de visée, aire des quilles
    for k in range(8):
        xa = x - w / 2 + (k + 0.5) * w / 8
        Z.plat.append(rectangle_plat(Z, "latte", xa, (z0 + z1) / 2, 0, 1, z1 - z0, w / 8, 0.035, "plancheClaire" if k % 2 else "boisClair"))
    for s_ in (-1, 1):
        Z.plat.append(rectangle_plat(Z, "goutte", x + s_ * (w / 2 + 0.22), (z0 + z1) / 2, 0, 1, z1 - z0, 0.44, 0.03, "ardoise"))
    Z.plat.append(rectangle_plat(Z, "faute", x, z0 + 2.5, 0, 1, 0.12, w, 0.04, "rouge"))
    for k in range(5):
        dx = (k - 2) * 0.55
        Z.plat.append(rectangle_plat(Z, "fleche", x + dx, z0 + 6.5 + abs(k - 2) * 0.5, 0, 1, 0.5, 0.12, 0.04, "violet"))
    Z.plat.append(rectangle_plat(Z, "aire", x, zq + 2.0, 0, 1, 4.6, w, 0.038, "creme"))
    # bordures basses le long de la piste : la boule reste dedans
    for s_ in (-1, 1):
        bx = x + s_ * (w / 2 + 0.55)
        Z.dur.append(box("bordure", (0.2, z1 - z0, 0.28), Z.loc(bx, (z0 + z1) / 2, 0.14), "violet", bevel=0.03))
        Z.solide((0.2, z1 - z0, 0.5), Z.loc(bx, (z0 + z1) / 2, 0.25))
    # fond : mur et côtés hauts qui retiennent les quilles
    Z.dur.append(box("fond", (w + 1.6, 0.4, 1.5), Z.loc(x, z1 + 0.3, 0.75), "ardoise", bevel=0.05))
    Z.solide((w + 1.6, 0.4, 1.5), Z.loc(x, z1 + 0.3, 0.75))
    for s_ in (-1, 1):
        bx = x + s_ * (w / 2 + 0.75)
        Z.dur.append(box("joue", (0.3, 6.0, 1.2), Z.loc(bx, z1 - 2.8, 0.6), "violet", bevel=0.04))
        Z.solide((0.3, 6.0, 1.2), Z.loc(bx, z1 - 2.8, 0.6))
    # fronton au-dessus des quilles
    hf = 2.7
    for s_ in (-1, 1):
        Z.dur.append(box("pilier", (0.35, 0.35, hf), Z.loc(x + s_ * (w / 2 + 0.75), zq - 0.6, hf / 2), "bleuNuit", bevel=0.03))
        Z.solide((0.35, 0.35, hf), Z.loc(x + s_ * (w / 2 + 0.75), zq - 0.6, hf / 2))
    Z.dur.append(box("fronton", (w + 2.0, 0.5, 1.1), Z.loc(x, zq - 0.6, hf + 0.3), "bleuNuit", bevel=0.05))
    Z.dur.append(box("liseré", (w + 1.7, 0.06, 0.82), Z.loc(x, zq - 0.87, hf + 0.3), "jaune", bevel=0.02))
    # le texte regarde vers le lanceur (vers −z du jeu, donc +y de Blender)
    Z.dur.append(texte("BOWLING", "BOWLING", 0.42, Z.loc(x, zq - 0.92, hf + 0.13), rot=(math.pi / 2, 0, math.pi), col="bleuNuit", depth=0.03))
    for k in range(6):
        Z.dur.append(glow("ampoule", (0.14, 0.14, 0.14), Z.loc(x + (k - 2.5) * 0.75, zq - 0.9, hf + 0.85), "emissivePurpleRadialGradient"))
    # retour de boules et deux boules de décor
    rx, rz_ = x + w / 2 + 1.6, z0 + 1.0
    Z.dur.append(box("retour", (0.9, 2.4, 0.7), Z.loc(rx, rz_, 0.35), "violet", bevel=0.06))
    Z.dur.append(box("rail", (0.7, 2.2, 0.08), Z.loc(rx, rz_, 0.74), "chrome"))
    Z.dur.append(sphere("bouleDeco", 0.3, Z.loc(rx, rz_ - 0.5, 1.05), "bleu", subdiv=2))
    Z.dur.append(sphere("bouleDeco", 0.3, Z.loc(rx, rz_ + 0.5, 1.05), "jaune", subdiv=2))
    Z.solide((0.9, 2.4, 1.3), Z.loc(rx, rz_, 0.65))
    # tableau des scores sur pied
    Z.dur.append(box("pied", (0.18, 0.18, 2.0), Z.loc(x - w / 2 - 1.6, z0 + 1.0, 1.0), "gris"))
    Z.dur.append(box("ecran", (0.16, 1.6, 0.9), Z.loc(x - w / 2 - 1.6, z0 + 1.0, 2.3), "noir", bevel=0.04))
    Z.solide((0.3, 0.3, 2.4), Z.loc(x - w / 2 - 1.6, z0 + 1.0, 1.2))
    # dix quilles en triangle, tête vers le lanceur
    n = 0
    for rang in range(4):
        for i in range(rang + 1):
            qx = x + (i - rang / 2) * 0.62
            qz = zq + rang * 0.6
            n += 1
            Z.mobiles.append((f"quille{n}", quille(), Z.loc(qx, qz, 0.04), [("tube", (0.34, 0.34, 0.92), (0, 0, 0.46))], 0.5))
    # la boule, sur la piste devant la ligne de faute
    rb = 0.42
    boule = [sphere("boule", rb, (0, 0, 0), "violet", subdiv=2)]
    for k, (dx, dz) in enumerate(((-0.09, 0.1), (0.09, 0.1), (0, -0.05))):
        boule.append(cyl("trou", 0.05, 0.06, (dx, -rb + 0.02, dz + 0.12), "noir", axis="Y", verts=8))
    Z.mobiles.append(("boule", boule, Z.loc(x, z0 + 1.2, rb + 0.06), [("ball", (2 * rb, 2 * rb, 2 * rb), (0, 0, 0))], 4.0))
    Z.points.append(("Bowling", Z.loc(x - w / 2 - 1.4, z0 + 2.6, 0.4)))
    return Z.build(16)



# ------------------------------------------------------------------ affiches : mon CV, cinq projets

def tourne(x, y, rz):
    """point local (Blender) tourné autour de z"""
    return (math.cos(rz) * x - math.sin(rz) * y, math.sin(rz) * x + math.cos(rz) * y)


def affiche_cv():
    """grand panneau publicitaire, deux faces, à côté de l'arche : on le voit dès l'arrivée"""
    a = LAYOUT["affiches"]["cv"]
    Z = Zone("cv", a["x"], a["z"])
    rz = math.radians(a["angle"])
    W, H, zc = 6.4, 6.4 / 1.5, 3.25
    hp = zc + H / 2 + 0.55             # les poteaux dépassent un peu du toit
    dur, deco = [], []
    for sx in (-1, 1):
        x = sx * (W / 2 + 0.5)
        dur.append(box("mat", (0.36, 0.36, hp), (x, 0, hp / 2), "ardoise", bevel=0.04))
        dur.append(box("socle", (0.8, 0.8, 0.4), (x, 0, 0.2), "pierre", bevel=0.05))
        for zz in (zc - 1.4, zc + 1.4):
            deco.append(box("bras", (0.5, 0.16, 0.16), (sx * (W / 2 + 0.22), 0, zz), "ardoise"))
    # cadre : fond nuit, filet or des deux côtés
    deco.append(box("cadre", (W + 0.3, 0.24, H + 0.3), (0, 0, zc), "bleuNuit", bevel=0.03))
    for sy in (-1, 1):
        y = sy * 0.135
        for zz in (zc - H / 2 - 0.08, zc + H / 2 + 0.08):
            deco.append(box("filet", (W + 0.3, 0.05, 0.1), (0, y, zz), "or"))
        for xx in (-W / 2 - 0.08, W / 2 + 0.08):
            deco.append(box("filet", (0.1, 0.05, H + 0.3), (xx, y, zc), "or"))
    # toit et rampe de projecteurs (côté face) : la nuit, l'affiche reste éclairée
    deco.append(box("toit", (W + 1.5, 1.0, 0.14), (0, 0, zc + H / 2 + 0.42), "ardoise", bevel=0.03))
    for xx in (-W / 3, 0, W / 3):
        deco.append(cyl("tige", 0.035, 0.9, (xx, -0.75, zc + H / 2 + 0.42), "noir", axis="Y", verts=6))
        deco.append(box("projecteur", (0.42, 0.26, 0.2), (xx, -1.15, zc + H / 2 + 0.36), "noir", bevel=0.03))
        deco.append(glow("feu", (0.34, 0.06, 0.14), (xx, -1.15, zc + H / 2 + 0.24), "emissiveWhiteRadialGradient"))
    images = [image_plane("imageAffiche__cv", W, H, (0, -0.125, zc)),
              image_plane("imageDos__cv", W, H, (0, 0.125, zc), rot=(0, 0, math.pi))]
    put(dur + deco + images, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    Z.images += images
    for sx in (-1, 1):
        Z.solide((0.45, 0.45, hp), (*tourne(sx * (W / 2 + 0.5), 0, rz), hp / 2), rz)
    Z.solide((W + 0.3, 0.3, H + 0.3), (*tourne(0, 0, rz), zc), rz)
    Z.points.append(("Cv", (*tourne(0, -3.2, rz), 0.4)))
    return Z.build(16, 9)


def affiche_projet(p):
    """petite affiche sur deux piquets, au bord d'une route : discrète, on tombe dessus en roulant"""
    Z = Zone(f"projet-{p['id']}", p["x"], p["z"])
    rz = math.radians(p["angle"])
    W, H, zc = 1.8, 1.2, 2.3
    dur, deco = [], []
    for sx in (-1, 1):
        dur.append(cyl("piquet", 0.06, 2.95, (sx * 0.78, 0, 1.475), "noir", verts=8))
    deco.append(box("cadre", (W + 0.16, 0.1, H + 0.16), (0, 0, zc), "bleuNuit", bevel=0.02))
    deco.append(box("chapeau", (W + 0.4, 0.36, 0.07), (0, 0, zc + H / 2 + 0.16), "ardoise", bevel=0.02))
    for sy in (-1, 1):
        deco.append(box("filet", (W + 0.16, 0.03, 0.05), (0, sy * 0.055, zc - H / 2 - 0.05), "or"))
    images = [image_plane(f"imageAffiche__{Z.nom}", W, H, (0, -0.055, zc)),
              image_plane(f"imageDos__{Z.nom}", W, H, (0, 0.055, zc), rot=(0, 0, math.pi))]
    put(dur + deco + images, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    Z.images += images
    Z.solide((1.75, 0.25, 2.95), (*tourne(0, 0, rz), 1.475), rz)
    Z.points.append(("Projet", (*tourne(0, -1.7, rz), 0.4)))
    return Z.build(7, 4)


def affiches():
    return [affiche_cv()] + [affiche_projet(p) for p in LAYOUT["affiches"]["projets"]]


# ------------------------------------------------------------------ la pêche : un ponton sur l'étang

def peche():
    """ponton de bois qui part de la rive est de l'étang ; on pêche au bout, face à l'ouest"""
    P = LAYOUT["peche"]
    x0, x1, zc, w = P["x0"], P["x1"], P["z"], P["w"]
    xp = x1 + 3.0                       # la plateforme va de x1 à xp, plus large que l'allée
    Z = Zone("peche", (x0 + x1) / 2, zc)
    dessus = 0.22
    dur, deco = [], []
    L_ = x0 - xp
    # allée : planches en travers sur deux longerons
    n = int(L_ / 0.5)
    for i in range(n):
        x = xp + (i + 0.5) * L_ / n
        dur.append(box("planche", (L_ / n - 0.05, w, 0.08), Z.loc(x, zc, dessus - 0.04), "planche" if i % 2 else "plancheClaire"))
    for sy in (-1, 1):
        deco.append(box("longeron", (L_, 0.2, 0.26), Z.loc((x0 + xp) / 2, zc + sy * (w / 2 - 0.15), dessus - 0.2), "boisFonce"))
    # plateforme du bout, planches dans l'autre sens
    lp = 4.0
    m = int(lp / 0.5)
    for i in range(m):
        z = zc - lp / 2 + (i + 0.5) * lp / m
        dur.append(box("planche", (xp - x1, lp / m - 0.05, 0.08), Z.loc((x1 + xp) / 2, z, dessus - 0.04), "plancheClaire" if i % 2 else "planche"))
    # pieux : sous l'allée, et aux quatre coins de la plateforme où ils dépassent (bittes d'amarrage)
    for k in range(int(L_ / 2.2) + 1):
        x = xp + 0.4 + k * 2.2
        for sy in (-1, 1):
            deco.append(cyl("pieu", 0.12, 1.9, Z.loc(x, zc + sy * (w / 2 - 0.1), -0.85), "boisFonce", verts=8))
    for xx in (x1 + 0.2, xp - 0.2):
        for sy in (-1, 1):
            dur.append(cyl("bitte", 0.14, 2.6, Z.loc(xx, zc + sy * (lp / 2 - 0.2), -0.6), "boisFonce", verts=10))
            deco.append(cyl("bitteHaut", 0.17, 0.06, Z.loc(xx, zc + sy * (lp / 2 - 0.2), 0.72), "ecorce", verts=10))
    # bouée sur un pieu, lanterne sur l'autre, banc tourné vers l'eau, seau et canne de rechange
    bx, by_ = xp - 0.2, zc + lp / 2 - 0.2
    deco.append(torus("bouee", 0.32, 0.09, Z.loc(bx, by_ - 0.12, 0.55), "rouge", rot=(math.pi / 2, 0, 0), major=20, minor=8))
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        deco.append(box("bandeBouee", (0.1, 0.2, 0.2), tuple(v + d for v, d in zip(Z.loc(bx, by_ - 0.12, 0.55), (math.cos(a) * 0.32, 0, math.sin(a) * 0.32))), "blanc"))
    lx, lz = xp - 0.2, zc - lp / 2 + 0.2
    deco += lanterne(*Z.loc(lx, lz)[:2], 0.72, 0.7)
    for sx_ in (-0.5, 0.5):
        deco.append(box("pied", (0.1, 0.36, 0.42), Z.loc(xp - 0.75 + sx_ * 0.9, zc + 0.9, dessus + 0.21), "boisFonce"))
    deco.append(box("assise", (1.4, 0.42, 0.07), Z.loc(xp - 0.75, zc + 0.9, dessus + 0.45), "bois", bevel=0.02))
    deco.append(cyl("seau", 0.17, 0.3, Z.loc(x1 + 0.9, zc - 1.4, dessus + 0.15), "bleu", r2=0.21, verts=12))
    deco.append(cyl("eauSeau", 0.19, 0.02, Z.loc(x1 + 0.9, zc - 1.4, dessus + 0.27), "eau", verts=12))
    deco.append(cyl("canne", 0.025, 2.2, Z.loc(xp - 0.5, zc + 1.6, dessus + 1.0), "boisClair", verts=6, rot=(0.0, 0.5, 0.2)))
    # barque amarrée au sud de la plateforme
    bq = Z.loc(x1 + 1.5, zc + lp / 2 + 1.2, -0.32)
    deco.append(sphere("coque", 1.0, bq, "bois", scale=(1.45, 0.62, 0.42)))
    deco.append(sphere("fond", 1.0, (bq[0], bq[1], bq[2] + 0.06), "boisFonce", scale=(1.3, 0.5, 0.33)))
    for dx in (-0.55, 0.45):
        deco.append(box("banc", (0.22, 1.0, 0.06), (bq[0] + dx, bq[1], bq[2] + 0.34), "boisClair"))
    # écriteau à l'entrée, tourné vers l'arrivée (nord-est)
    ex, ez = x0 - 0.4, zc - w / 2 - 1.0
    rz = math.radians(135)
    ecr = [cyl("poteau", 0.05, 1.5, (sx_ * 0.5, 0, 0.75), "boisFonce", verts=6) for sx_ in (-1, 1)]
    ecr.append(box("planchette", (1.3, 0.08, 0.6), (0, 0, 1.25), "bois", bevel=0.02))
    img = image_plane("imagePanneau__peche", 1.16, 0.48, (0, -0.045, 1.25))
    put(ecr + [img], Z.loc(ex, ez), rz)
    deco += ecr
    Z.images.append(img)
    Z.dur += dur
    Z.deco += deco
    # collisions : allée, plateforme, bittes, banc, barque
    Z.solide((L_, w, 0.3), Z.loc((x0 + xp) / 2, zc, dessus - 0.15))
    Z.solide((xp - x1, lp, 0.3), Z.loc((x1 + xp) / 2, zc, dessus - 0.15))
    for xx in (x1 + 0.2, xp - 0.2):
        for sy in (-1, 1):
            Z.solide((0.3, 0.3, 1.0), Z.loc(xx, zc + sy * (lp / 2 - 0.2), dessus + 0.4))
    Z.solide((1.4, 0.45, 0.5), Z.loc(xp - 0.75, zc + 0.9, dessus + 0.25))
    Z.points.append(("Peche", Z.loc(x1 + 1.0, zc, dessus + 0.4)))
    return Z.build(14, 8)

def put_image(nom, w, h, loc, rz):
    o = image_plane(nom, w, h, (0, 0, 0))
    put([o], loc, rz)
    return o


def main():
    reset()
    roots = [fontaine(), portail(), sport(), routes(), circuit(), *ponts(), rochers(), bowling(), *affiches(), peche()]
    export(os.path.join(ROOT, "static", "yani", "decor.glb"), roots)


main()
