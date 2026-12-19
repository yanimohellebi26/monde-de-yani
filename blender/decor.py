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

from formes import arc, balle, lisser, tour, tuyau  # noqa: E402
from lib import (LUMINEUX, ROOT, VERS_CAMERA, box, collider, colorize, cyl, ecrire_lumieres, empty, export, gable,  # noqa: E402
                 glow, image_plane, langues, lumiere, merge, new_object, place, polar, put, reset, sphere, texte,
                 texte2, torus, tris, tube)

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

    def lum(self, x, y, couleur="chaud", rayon=5.0, force=1.0):
        """source de lumière en coordonnées locales (Blender) de la zone : un halo au sol la nuit"""
        lumiere(self.gx + x, self.gz - y, couleur, rayon, force)

    def build(self, rayon_vue, rayon_zone=None):
        root = empty(self.nom, (self.gx, -self.gz, 0))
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


def tourne(x, y, rz):
    """point local (Blender) tourné autour de z"""
    return (math.cos(rz) * x - math.sin(rz) * y, math.sin(rz) * x + math.cos(rz) * y)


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
    # l'eau dépasse nettement le fond de la vasque (4 cm) et reste sous une lèvre : plus de scintillement
    Z.dur += anneau("levre", 1.04, 1.2, 0.1, 1.75, "blanc", n=24)
    Z.dur.append(cyl("eauHaute", 1.06, 0.05, (0, 0, 1.73), "eau", verts=24))
    Z.dur.append(cyl("colonne", 0.18, 0.7, (0, 0, 2.05), "pierre", verts=12))
    Z.dur.append(cyl("coupe", 0.22, 0.2, (0, 0, 2.42), "blanc", r2=0.6, verts=18))
    Z.dur += anneau("levreHaute", 0.5, 0.64, 0.08, 2.555, "blanc", n=18)
    Z.dur.append(cyl("eauCoupe", 0.52, 0.04, (0, 0, 2.545), "eau", verts=18))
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
    filets(1.2, 1.72, 0.45, 14, "filet")
    filets(0.64, 2.53, 1.76, 9, "filetHaut")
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
    Z.lum(0, 0, "cyan", 6.5, 0.9)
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
    Z.dur.append(box("bandeau", (ecart * 2 + 1.0, 0.1, 0.62), (0, -0.37, h + 0.55), "nuit", bevel=0.03))
    # texte des deux côtés (la caméra regarde vers le nord, mais on passe dans les deux sens) : lettres
    # épaisses d'une seule couleur lumineuse, en relief franc de 6 cm devant le bandeau
    Z.dur += texte2("nom", "LE MONDE DE YANI", "YANI'S WORLD", 0.5, (0, -0.47, h + 0.55), mat=LUMINEUX["blanc"], depth=0.1)
    Z.dur.append(box("bandeauNord", (ecart * 2 + 1.0, 0.1, 0.62), (0, 0.37, h + 0.55), "nuit", bevel=0.03))
    Z.dur += texte2("nomNord", "LE MONDE DE YANI", "YANI'S WORLD", 0.5, (0, 0.47, h + 0.55), rot=(math.pi / 2, 0, math.pi), mat=LUMINEUX["blanc"], depth=0.1)
    for s in (-1, 1):
        Z.lum(s * (ecart + 0.9), -0.2, "chaud", 5.0, 1.0)
    # étoile à cinq branches au sommet, debout et lumineuse (une boule à facettes passait pour une bestiole)
    Z.dur.append(etoile("etoile", 0.5, 0.21, 0.16, (0, 0, h + 1.3), LUMINEUX["or"]))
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
    # couloirs et lignes côte à côte, au même niveau : rien ne se superpose, rien ne scintille
    for k in range(4):
        rho = R0 + k * t["w"] / 3
        Z.plat.append(stade("ligne", rho - 0.05, rho + 0.05, 0.045, "ligne", a))
        if k < 3:
            Z.plat.append(stade("piste", rho + 0.05, rho + t["w"] / 3 - 0.05, 0.045, "piste", a))
    # ligne d'arrivée sur la droite nord, à x = +4 (on court dans le sens inverse des aiguilles)
    xa = 4.0
    Z.deco.append(box("arrivee", (0.18, t["w"], 0.03), (xa, t["r"], 0.06), "ligne"))
    for k in range(6):
        for j in range(2):
            if (k + j) % 2 == 0:
                Z.deco.append(box("damier", (0.18, t["w"] / 6, 0.03), (xa + 0.18 + j * 0.18, R0 + (k + 0.5) * t["w"] / 6, 0.061), "noir"))
    for k in range(3):
        n = texte("couloir", str(k + 1), 0.55, (xa - 1.0, R0 + (k + 0.5) * t["w"] / 3, 0.07), rot=(0, 0, -math.pi / 2), col="ligne", depth=0.02)
        Z.deco.append(n)
    # arche d'arrivée au-dessus de la piste
    ha = 3.3
    for y in (R0 - 0.45, R1 + 0.45):
        Z.dur += [box("poteau", (0.28, 0.28, ha), (xa, y, ha / 2), "blanc", bevel=0.03),
                  box("pied", (0.5, 0.5, 0.2), (xa, y, 0.1), "gris")]
        Z.solide((0.32, 0.32, ha), (xa, y, ha / 2))
    Z.dur.append(box("traverse", (0.32, R1 - R0 + 1.3, 0.75), (xa, t["r"], ha + 0.2), "bleuNuit", bevel=0.04))
    Z.dur += texte2("ARRIVEE", "ARRIVÉE", "FINISH", 0.46, (xa + 0.18, t["r"], ha + 0.2), rot=(math.pi / 2, 0, math.pi / 2), mat=LUMINEUX["or"], depth=0.06)
    Z.dur += texte2("ARRIVEE2", "ARRIVÉE", "FINISH", 0.46, (xa - 0.18, t["r"], ha + 0.2), rot=(math.pi / 2, 0, -math.pi / 2), mat=LUMINEUX["or"], depth=0.06)
    # tableau d'affichage derrière la tribune est, tourné vers le sud (vers la caméra)
    sx, sy = 6.7, R1 + 3.9
    for dx in (-1.5, 1.5):
        Z.dur.append(box("mat", (0.22, 0.22, 3.2), (sx + dx, sy + 0.1, 1.6), "gris"))
        Z.solide((0.26, 0.26, 3.2), (sx + dx, sy + 0.1, 1.6))
    Z.dur.append(box("cadre", (3.4, 0.25, 1.55), (sx, sy + 0.1, 3.6), "bleuNuit", bevel=0.05))
    Z.dur += texte2("CHRONO", "CHRONO", "TIMER", 0.3, (sx, sy - 0.02, 4.6), mat=LUMINEUX["or"], depth=0.06)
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
    # plage dallée tout autour : le terrain est creusé 1,8 m plus large que le bassin (scripts/terrain.py),
    # sa pente remonte sous ces dalles ; on marche dessus, au niveau de la margelle
    lp_ = 2.9
    for x, y, sx, sy in ((0, hd + 0.5 + lp_ / 2, pw + 1.0 + 2 * lp_, lp_), (0, -hd - 0.5 - lp_ / 2, pw + 1.0 + 2 * lp_, lp_),
                         (hw + 0.5 + lp_ / 2, 0, lp_, pd + 1.0), (-hw - 0.5 - lp_ / 2, 0, lp_, pd + 1.0)):
        Z.dur.append(box("plage", (sx, sy, 0.5), (x, y, -0.225), "pierre", bevel=0.02))
        Z.solide((sx, sy, 0.5), (x, y, -0.225))
    for k in range(-4, 5):
        Z.plat.append(box("joint", (0.05, pd + 1.0 + 2 * lp_ - 0.3, 0.01), (k * 2.2, 0, 0.03), "pierreFonce"))
    # l'eau : une surface translucide à la hauteur de flottaison (−0,3), animée par le jeu
    Z.deco.append(box("eauPiscine", (pw, pd, 0.02), (0, 0, -0.31), mat=LUMINEUX["eau"]))
    for k in range(4):
        Z.dur.append(glow("spotBassin", (0.3, 0.06, 0.2), (-hw + (k + 0.5) * pw / 4, hd - 0.04, -0.85), "emissiveWhiteRadialGradient"))
    Z.lum(0, 0, "cyan", 9.0, 0.8)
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
    # lignes d'eau : un câble tendu d'un mur à l'autre, accroché à deux pitons, sur lequel les flotteurs
    # sont enfilés (ils flottaient seuls, sans rien pour les tenir)
    for k in range(1, 4):
        y = -hd + k * pd / 4
        Z.deco.append(cyl("cable", 0.018, pw, (0, y, -0.29), "chrome", axis="X", verts=6))
        for sx in (-1, 1):
            Z.deco.append(cyl("piton", 0.05, 0.05, (sx * (hw - 0.025), y, -0.29), "metal", axis="X", verts=8))
        for i in range(28):
            x = -hw + 0.3 + i * (pw - 0.6) / 27
            Z.deco.append(cyl("flotteur", 0.07, 0.3, (x, y, -0.29), "rouge" if (i // 3) % 2 == 0 else "blanc", axis="X", verts=8, bevel=0.02, seg=1))
    # plots de départ à l'ouest
    for k in range(4):
        y = -hd + (k + 0.5) * pd / 4
        # un vrai plot : socle, colonne, plateau incliné vers l'eau avec son tapis antidérapant, marche à
        # l'arrière, poignée de départ de dos côté bassin, numéro sur la face qui regarde les nageurs
        xp_ = -hw - 0.3
        Z.dur += [box("plotSocle", (0.5, 0.5, 0.06), (xp_, y, 0.15), "pierreFonce", bevel=0.015),
                  box("plotColonne", (0.26, 0.3, 0.3), (xp_ + 0.02, y, 0.32), "chrome", bevel=0.03),
                  box("plotPlateau", (0.58, 0.56, 0.08), (xp_, y, 0.5), "blanc", bevel=0.025, rot=(0, 0.14, 0)),
                  box("plotTapis", (0.48, 0.46, 0.02), (xp_, y, 0.545), "bleu", rot=(0, 0.14, 0)),
                  box("plotMarche", (0.16, 0.4, 0.05), (xp_ - 0.3, y, 0.3), "blanc", bevel=0.015),
                  box("plotBras", (0.2, 0.06, 0.05), (xp_ - 0.2, y, 0.3), "chrome"),
                  box("numero", (0.03, 0.3, 0.26), (-hw - 0.085, y, 0.31), "bleu", bevel=0.01),
                  tuyau("plotPoignee", [(-hw - 0.07, y - 0.2, 0.42), (-hw + 0.04, y - 0.2, 0.4), (-hw + 0.04, y + 0.2, 0.4), (-hw - 0.07, y + 0.2, 0.42)], 0.016, "chrome", seg=5)]
        Z.dur.append(texte("n", str(k + 1), 0.2, (-hw - 0.066, y, 0.31), rot=(math.pi / 2, 0, math.pi / 2), col="blanc", depth=0.012))
        Z.solide((0.55, 0.55, 0.6), (-hw - 0.3, y, 0.3))
    # chaise de maître-nageur sur la plage nord : montants épais et entretoises, échelle côté plage, dossier
    # blanc où la croix rouge se lit, des deux côtés
    cx, cy = 2.5, hd + 1.3
    for sx in (-0.35, 0.35):
        for sy in (-0.3, 0.3):
            Z.dur.append(box("pied", (0.09, 0.09, 1.6), (cx + sx, cy + sy, 0.8), "blanc", bevel=0.015))
        Z.dur.append(box("entretoise", (0.06, 0.6, 0.06), (cx + sx, cy, 0.55), "blanc"))
        Z.dur.append(box("entretoise", (0.06, 0.6, 0.06), (cx + sx, cy, 1.15), "blanc"))
    for zz in (0.3, 0.62, 0.94, 1.26):
        Z.dur.append(box("barreau", (0.7, 0.06, 0.05), (cx, cy + 0.3, zz), "bois"))
    Z.dur += [box("siege", (0.86, 0.74, 0.08), (cx, cy, 1.6), "bois", bevel=0.02),
              box("dossier", (0.86, 0.08, 0.66), (cx, cy + 0.33, 1.95), "blanc", bevel=0.02),
              box("accoudoir", (0.07, 0.6, 0.06), (cx - 0.4, cy + 0.02, 1.86), "bois"),
              box("accoudoir", (0.07, 0.6, 0.06), (cx + 0.4, cy + 0.02, 1.86), "bois"),
              # le mât du parasol est fixé derrière le dossier (il flottait au-dessus du siège)
              cyl("parasol", 0.035, 2.0, (cx - 0.3, cy + 0.42, 2.25), "chrome", verts=6),
              cyl("toile", 0.95, 0.32, (cx - 0.3, cy + 0.42, 3.2), "rouge", r2=0.06, verts=12),
              cyl("toileBord", 0.95, 0.07, (cx - 0.3, cy + 0.42, 3.02), "blanc", verts=12, caps=False),
              sphere("pommeau", 0.06, (cx - 0.3, cy + 0.42, 3.38), "blanc", subdiv=1)]
    for sy_ in (-1, 1):
        Z.dur += [box("croix1", (0.36, 0.02, 0.11), (cx, cy + 0.33 + sy_ * 0.045, 1.98), "rouge"),
                  box("croix2", (0.11, 0.02, 0.36), (cx, cy + 0.33 + sy_ * 0.045, 1.98), "rouge")]
    Z.solide((0.9, 0.8, 1.7), (cx, cy, 0.85))
    # panneau de la piscine (point natation)
    # tourné vers la caméra par défaut, écrit des deux côtés ; son repère est devant, jamais caché derrière
    px_, py_ = -hw - 2.3, hd + 1.6
    pan = [box("panneau", (1.7, 0.1, 1.05), (0, 0, 1.55), "bleuNuit", bevel=0.03),
           box("filetP", (1.7, 0.12, 0.06), (0, 0, 1.0), "ciel"),
           cyl("poteauP", 0.05, 1.1, (-0.65, 0, 0.55), "metal", verts=6),
           cyl("poteauP", 0.05, 1.1, (0.65, 0, 0.55), "metal", verts=6)]
    for sy_, rot_ in ((-1, (math.pi / 2, 0, 0)), (1, (math.pi / 2, 0, math.pi))):
        pan += texte2("PISCINE", "PISCINE", "POOL", 0.34, (0, sy_ * 0.07, 1.68), rot=rot_, mat=LUMINEUX["blanc"], depth=0.04)
        pan.append(texte("bassin", f"{int(pw)} m", 0.22, (0, sy_ * 0.07, 1.27), rot=rot_, mat=LUMINEUX["cyan"], depth=0.04))
    put(pan, (px_, py_, 0), VERS_CAMERA)
    Z.dur += pan
    Z.solide((1.7, 0.2, 2.1), (px_, py_, 1.05), VERS_CAMERA)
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
        Z.lum(x, y, "chaud", 6.5, 1.0)
    # points d'interaction
    Z.points += [("Course", (xa + 1.2, R1 + 0.7, 0.4)), ("Velo", (bx + 1.0, by - 0.9, 0.4)), ("Natation", (px_ + 0.9, py_ + 1.3, 0.4))]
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


def bandes(Z, nom, pts, norms, limites, cols, h, ferme=False):
    """bandes côte à côte en travers d'une polyligne du jeu. limites = décalages latéraux croissants ;
    cols = couleur de chaque intervalle, ou une fonction de l'indice du segment. Tout est au même
    niveau et bord à bord : rien ne se superpose, donc rien ne scintille (lignes de route, de circuit)."""
    n, m = len(pts), len(limites)
    par_col = {}
    for i in range(n if ferme else n - 1):
        j = (i + 1) % n
        for b in range(m - 1):
            c = cols[b](i) if callable(cols[b]) else cols[b]
            coins = []
            for q, d in ((i, limites[b]), (j, limites[b]), (j, limites[b + 1]), (i, limites[b + 1])):
                (x, z), (nx, nz) = pts[q], norms[q]
                coins.append(Z.loc(x + nx * d, z + nz * d, h))
            verts, faces = par_col.setdefault(c, ([], []))
            faces.append(tuple(range(len(verts), len(verts) + 4)))
            verts.extend(coins)
    sortie = []
    for c, (verts, faces) in par_col.items():
        ob = _maillage(nom, verts, faces, c)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(ob.data)
        bm.free()
        sortie.append(ob)
    return sortie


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
        # chaque tronçon a son niveau (1 cm d'écart) : aux carrefours, deux goudrons de même couleur se croisent
        h = 0.035 + 0.01 * (k % 3)
        # lignes interrompues aux carrefours (près d'une autre route ou du circuit)
        autres = [(tuple(p), o["w"]) for o in tr if o["route"] != t["route"] for p in o["pts"]]
        autres += [(p, GEN["circuit"]["w"]) for p in circuit_pts]
        libre = [all((x - ox) ** 2 + (z - oz) ** 2 > (ow / 2 + w / 2 + 1.2) ** 2 for (ox, oz), ow in autres) for x, z in pts]
        norms = normales(pts, ferme)
        n = len(pts)
        absc = [0.0]
        for i in range(1, n):
            absc.append(absc[-1] + math.dist(pts[i - 1], pts[i]))

        def bord(i):
            return "asphalteBord" if libre[i] and libre[(i + 1) % n] else "asphalte"

        def tiret(i):
            return "asphalteBord" if bord(i) == "asphalteBord" and (absc[i] % 4.5) < 2.0 else "asphalte"

        e0, e1 = w / 2 - 0.45, w / 2 - 0.27
        # le goudron, ses deux lignes de rive et ses tirets : sept bandes dans le même plan
        Z.plat += bandes(Z, "goudron", pts, norms, [-w / 2, -e1, -e0, -0.09, 0.09, e0, e1, w / 2],
                         ["asphalte", bord, "asphalte", tiret, "asphalte", bord, "asphalte"], h, ferme)
    return Z.build(200)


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
    Z.plat += bandes(Z, "piste", pts, norms, [-w / 2, -(w / 2 - 0.18), -(w / 2 - 0.42), w / 2 - 0.42, w / 2 - 0.18, w / 2],
                     ["asphalte", "blanc", "asphalte", "blanc", "asphalte"], 0.04, True)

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
            Z.plat.append(rectangle_plat(Z, "damier", cx, cz, tx, tz, 0.9, w / 8, 0.07, col))
    for k in range(4):
        recul = 5 + k * 4.5
        lat = (1 if k % 2 == 0 else -1) * w / 4
        cx, cz = x0 - tx * recul + nx * lat, z0 - tz * recul + nz * lat
        Z.plat.append(rectangle_plat(Z, "grille", cx, cz, tx, tz, 0.22, 2.2, 0.07, "blanc"))
        for s_ in (-1, 1):
            Z.plat.append(rectangle_plat(Z, "grille", cx - tx * 0.6 + nx * s_ * 1.0, cz - tz * 0.6 + nz * s_ * 1.0, tx, tz, 1.2, 0.2, 0.07, "blanc"))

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
             box("plaque", (0.1, 3.4, 0.62), (-0.35, 0, hp), "nuit", bevel=0.02),
             box("plaqueDos", (0.1, 3.4, 0.62), (0.35, 0, hp), "nuit", bevel=0.02),
             texte("CIRCUIT", "CIRCUIT", 0.46, (-0.42, 0, hp), rot=(math.pi / 2, 0, -math.pi / 2), mat=LUMINEUX["or"], depth=0.06),
             texte("CIRCUIT2", "CIRCUIT", 0.46, (0.42, 0, hp), rot=(math.pi / 2, 0, math.pi / 2), mat=LUMINEUX["or"], depth=0.06),
             box("panneauFeux", (0.2, 3.2, 0.7), (-0.2, 0, hp - 0.85), "noir", bevel=0.04)]
    for k in range(5):
        port.append(glow("feu", (0.12, 0.42, 0.42), (-0.32, (k - 2) * 0.62, hp - 0.85), "emissiveRedRadialGradient"))
    put(port, P, rz)
    Z.dur += port
    Z.lum(P[0], P[1], "rouge", 8.0, 0.7)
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
        parts, lumieres, culees = [], [], []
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
            # culées de pierre aux quatre coins, une lanterne sur chacune
            for ex in (-1, 1):
                cx_, cy_ = ex * (L_ / 2 + 0.2), s_ * (w / 2 + 0.2)
                parts.append(box("culee", (1.6, 1.0, 1.5), (cx_, cy_, 0.2), "pierre", bevel=0.05))
                parts.append(box("couronne", (1.8, 1.2, 0.14), (cx_, cy_, 1.0), "pierreFonce", bevel=0.03))
                parts += lanterne(cx_, cy_, 1.07, 0.75)
                # coiffe dorée (plan directeur : lanternes dorées sur les ponts de l'archipel)
                parts.append(box("coiffe", (0.52, 0.52, 0.05), (cx_, cy_, 1.07 + 0.75 + 0.4), "or", bevel=0.015))
                parts.append(cyl("pointe", 0.09, 0.2, (cx_, cy_, 1.07 + 0.75 + 0.52), "or", verts=6, r2=0.0))
                lumieres.append((cx_, cy_))
                culees.append((cx_, cy_))
        # seuil de pierre en travers à chaque bout : le goudron vient mourir contre lui, sous les planches
        for ex in (-1, 1):
            parts.append(box("seuil", (0.6, w - 0.7, 0.16), (ex * (L_ / 2 + 0.2), 0, 0.0), "pierreFonce", bevel=0.02))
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
        for cx_, cy_ in culees:
            Z.solide((1.6, 1.0, 1.5), (*tourne(cx_, cy_, rz), 0.35), rz)
        for cx_, cy_ in lumieres:
            Z.lum(*tourne(cx_, cy_, rz), "chaud", 5.0, 0.9)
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
    return Z.build(200)



# ------------------------------------------------------------------ bowling en plein air

def quille():
    """une quille à l'échelle de la voiture : 1 m de haut. Une seule surface de révolution à seize côtés,
    lissée : plus de facettes ni d'ombres en dents de scie. Deux filets rouges au col."""
    p = [tour("quille", [(0.1, 0.0), (0.128, 0.035), (0.16, 0.17), (0.172, 0.3), (0.158, 0.44), (0.112, 0.57), (0.078, 0.67),
                         (0.07, 0.74), (0.082, 0.815), (0.094, 0.875), (0.08, 0.935), (0.045, 0.962), (0.0, 0.97)],
              (0, 0, 0), "blanc", seg=16, lisse=50)]
    for z0 in (0.655, 0.715):
        p.append(tour("filet", [(0.083, z0), (0.0795, z0 + 0.018), (0.076, z0 + 0.036)], (0, 0, 0), "rouge", seg=16, bouts=(False, False), lisse=50))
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
        # flèches de visée : de vrais triangles qui pointent vers les quilles
        fx, fz = x + (k - 2) * 0.55, z0 + 6.5 - abs(k - 2) * 0.5
        Z.plat.append(_maillage("fleche", [Z.loc(fx - 0.11, fz, 0.04), Z.loc(fx + 0.11, fz, 0.04), Z.loc(fx, fz + 0.5, 0.04)], [(0, 1, 2)], "violet"))
    # aire des quilles : les lattes continuent jusqu'au fond (le grand rectangle crème les coupait net) ;
    # un filet sombre marque le début de l'aire et chaque quille a sa pastille
    Z.plat.append(rectangle_plat(Z, "seuilAire", x, zq - 0.45, 0, 1, 0.07, w, 0.04, "boisFonce"))
    for rang in range(4):
        for i in range(rang + 1):
            Z.plat.append(cyl("pastille", 0.19, 0.004, Z.loc(x + (i - rang / 2) * 0.62, zq + rang * 0.6, 0.039), "boisFonce", verts=12))
    # bordures basses le long de la piste : la boule reste dedans
    for s_ in (-1, 1):
        bx = x + s_ * (w / 2 + 0.55)
        Z.dur.append(box("bordure", (0.2, z1 - z0, 0.28), Z.loc(bx, (z0 + z1) / 2, 0.14), "violet", bevel=0.03))
        Z.solide((0.2, z1 - z0, 0.5), Z.loc(bx, (z0 + z1) / 2, 0.25))
    # fond : mur et côtés hauts qui retiennent les quilles
    Z.dur.append(box("fond", (w + 1.6, 0.4, 1.5), Z.loc(x, z1 + 0.3, 0.75), "ardoise", bevel=0.05))
    Z.solide((w + 1.6, 0.4, 1.5), Z.loc(x, z1 + 0.3, 0.75))
    # le fond n'est plus un mur aveugle : un coussin d'arrêt capitonné, une fosse sombre à ses pieds et le
    # balai qui relève les quilles, pendu au fronton
    Z.dur.append(box("coussin", (w + 0.9, 0.16, 0.8), Z.loc(x, z1 + 0.05, 0.62), "nuit", bevel=0.05))
    for k in range(5):
        Z.dur.append(box("couture", (0.03, 0.17, 0.74), Z.loc(x + (k - 2) * 0.62, z1 + 0.045, 0.62), "violet"))
    Z.plat.append(rectangle_plat(Z, "fosse", x, z1 - 0.3, 0, 1, 0.6, w + 0.9, 0.041, "nuit"))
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
    Z.dur.append(box("liseré", (w + 1.7, 0.06, 0.82), Z.loc(x, zq - 0.87, hf + 0.3), "nuit", bevel=0.02))
    # le texte regarde vers le lanceur (vers −z du jeu, donc +y de Blender)
    Z.dur.append(texte("BOWLING", "BOWLING", 0.5, Z.loc(x, zq - 0.93, hf + 0.3), rot=(math.pi / 2, 0, math.pi), mat=LUMINEUX["rose"], depth=0.06))
    Z.lum(*Z.loc(x, zq - 1.5)[:2], "violet", 7.0, 0.8)
    for k in range(6):
        Z.dur.append(glow("ampoule", (0.14, 0.14, 0.14), Z.loc(x + (k - 2.5) * 0.75, zq - 0.9, hf + 0.85), "emissivePurpleRadialGradient"))
    # retour de boules et deux boules de décor
    rx, rz_ = x + w / 2 + 1.6, z0 + 1.0
    Z.dur.append(box("retour", (0.9, 2.4, 0.7), Z.loc(rx, rz_, 0.35), "violet", bevel=0.06))
    Z.dur.append(box("rail", (0.7, 2.2, 0.08), Z.loc(rx, rz_, 0.74), "chrome"))
    Z.dur.append(sphere("bouleDeco", 0.3, Z.loc(rx, rz_ - 0.5, 1.05), "bleu", subdiv=2))
    Z.dur.append(sphere("bouleDeco", 0.3, Z.loc(rx, rz_ + 0.5, 1.05), "jaune", subdiv=2))
    Z.solide((0.9, 2.4, 1.3), Z.loc(rx, rz_, 0.65))
    # balai : une barre chromée au-dessus des quilles, tenue par deux bras ; elle reste au-dessus du toit de
    # la voiture (2 m), qui peut rouler jusqu'aux quilles
    for s_ in (-1, 1):
        Z.dur.append(box("brasBalai", (0.07, 0.07, 0.32), Z.loc(x + s_ * (w / 2 + 0.3), zq - 0.6, hf - 0.4), "chrome"))
    Z.dur.append(box("balai", (w + 0.74, 0.1, 0.16), Z.loc(x, zq - 0.6, hf - 0.5), "chrome", bevel=0.03))
    # tableau des scores sur pied : un écran allumé (les dix quilles en points lumineux, un bandeau rose),
    # dessiné sur ses deux faces
    ex_, ez_ = x - w / 2 - 1.6, z0 + 1.0
    Z.dur.append(box("pied", (0.18, 0.18, 2.0), Z.loc(ex_, ez_, 1.0), "gris", bevel=0.02))
    Z.dur.append(box("piedSocle", (0.5, 0.5, 0.14), Z.loc(ex_, ez_, 0.07), "ardoise", bevel=0.03))
    Z.dur.append(box("ecran", (0.16, 1.6, 0.9), Z.loc(ex_, ez_, 2.3), "noir", bevel=0.04))
    for s_ in (-1, 1):
        fx_ = ex_ + s_ * 0.083
        Z.dur.append(box("dalle", (0.01, 1.44, 0.74), Z.loc(fx_, ez_, 2.3), "nuit"))
        Z.dur.append(box("bandeauScore", (0.012, 1.3, 0.07), Z.loc(fx_ + s_ * 0.002, ez_, 2.6), mat=LUMINEUX["rose"]))
        for rang in range(4):
            for i in range(rang + 1):
                Z.dur.append(cyl("point", 0.045, 0.012, Z.loc(fx_ + s_ * 0.002, ez_ + s_ * (i - rang / 2) * 0.17, 2.1 + rang * 0.12), mat=LUMINEUX["blanc"], axis="X", verts=8))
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

def jardiniere(x, y, long_=0.9, rz=0.0):
    """bac de bois garni de feuillage et de quelques fleurs, au pied d'un panneau"""
    p = [box("bac", (long_, 0.34, 0.3), (0, 0, 0.15), "boisFonce", bevel=0.02),
         box("terre", (long_ - 0.08, 0.26, 0.04), (0, 0, 0.3), "ecorce")]
    n = max(2, int(long_ / 0.3))
    for k in range(n):
        u = (k + 0.5) / n - 0.5
        p.append(sphere("touffe", 0.17 + 0.03 * (k % 2), (u * (long_ - 0.2), 0.02 * (-1) ** k, 0.4), "vert" if k % 2 else "vertFonce", subdiv=1, scale=(1, 0.9, 0.8)))
        if k % 2 == 0:
            p.append(sphere("fleur", 0.06, (u * (long_ - 0.2) + 0.08, -0.08, 0.55), ["rose", "jaune", "lavande"][k % 3], subdiv=1))
    put(p, (x, y, 0), rz)
    return p


def affiche_cv():
    """panneau de mon CV, deux faces, à côté de l'arche : tourné vers la caméra, il se lit dès l'arrivée
    et depuis son point d'interaction"""
    a = LAYOUT["affiches"]["cv"]
    Z = Zone("cv", a["x"], a["z"])
    rz = math.radians(a["angle"])
    W, H, zc = 4.2, 4.2 / 1.5, 2.45
    hp = zc + H / 2 + 0.45             # les poteaux dépassent un peu du toit
    dur, deco = [], []
    # dalle de pierre et marche : le panneau a un vrai pied, plus de poteaux plantés dans l'herbe
    dur.append(box("dalle", (W + 2.4, 2.2, 0.16), (0, -0.35, 0.05), "pierre", bevel=0.04))
    dur.append(box("marche", (W + 1.2, 0.5, 0.1), (0, -1.6, 0.03), "pierreFonce", bevel=0.03))
    for sx in (-1, 1):
        x = sx * (W / 2 + 0.42)
        dur.append(box("mat", (0.3, 0.3, hp), (x, 0, hp / 2), "ardoise", bevel=0.04))
        dur.append(box("socle", (0.7, 0.7, 0.55), (x, 0, 0.3), "pierreFonce", bevel=0.05))
        deco.append(box("coiffe", (0.42, 0.42, 0.1), (x, 0, hp + 0.05), "or", bevel=0.02))
        for zz in (zc - 0.9, zc + 0.9):
            deco.append(box("bras", (0.42, 0.14, 0.14), (sx * (W / 2 + 0.2), 0, zz), "ardoise"))
        deco += jardiniere(sx * (W / 2 - 0.55), 0.55, 1.5)
    # cadre : fond nuit, filet or des deux côtés
    deco.append(box("cadre", (W + 0.28, 0.22, H + 0.28), (0, 0, zc), "bleuNuit", bevel=0.03))
    for sy in (-1, 1):
        y = sy * 0.125
        for zz in (zc - H / 2 - 0.07, zc + H / 2 + 0.07):
            deco.append(box("filet", (W + 0.28, 0.05, 0.08), (0, y, zz), "or"))
        for xx in (-W / 2 - 0.07, W / 2 + 0.07):
            deco.append(box("filet", (0.08, 0.05, H + 0.28), (xx, y, zc), "or"))
    # auvent et deux projecteurs (côté face) : la nuit, l'affiche reste éclairée
    deco.append(box("toit", (W + 1.3, 0.9, 0.12), (0, 0, zc + H / 2 + 0.36), "ardoise", bevel=0.03))
    for xx in (-W / 4, W / 4):
        deco.append(cyl("tige", 0.03, 0.8, (xx, -0.7, zc + H / 2 + 0.36), "noir", axis="Y", verts=6))
        deco.append(box("projecteur", (0.36, 0.24, 0.18), (xx, -1.05, zc + H / 2 + 0.3), "noir", bevel=0.03))
        deco.append(glow("feu", (0.28, 0.06, 0.12), (xx, -1.05, zc + H / 2 + 0.2), "emissiveWhiteRadialGradient"))
    images = [image_plane("imageAffiche__cv", W, H, (0, -0.115, zc)),
              image_plane("imageDos__cv", W, H, (0, 0.115, zc), rot=(0, 0, math.pi))]
    put(dur + deco + images, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    Z.images += images
    for sx in (-1, 1):
        Z.solide((0.6, 0.6, hp), (*tourne(sx * (W / 2 + 0.42), 0, rz), hp / 2), rz)
    Z.solide((W + 0.3, 0.3, H + 0.3), (*tourne(0, 0, rz), zc), rz)
    Z.solide((W + 2.4, 2.2, 0.16), (*tourne(0, -0.35, rz), 0.05), rz)
    Z.lum(*tourne(0, -1.6, rz), "blanc", 5.5, 0.9)
    Z.points.append(("Cv", (*tourne(0, -3.0, rz), 0.4)))
    return Z.build(12, 7)


def affiche_projet(p):
    """kiosque d'affichage au bord d'une route : socle de pierre, deux montants de bois, un petit toit
    de tuiles bleues et une lampe ; l'affiche se lit des deux côtés"""
    Z = Zone(f"projet-{p['id']}", p["x"], p["z"])
    rz = math.radians(p["angle"])
    W, H, zc = 1.8, 1.2, 2.0
    dur, deco = [], []
    dur.append(box("socle", (2.9, 1.0, 0.2), (0, 0, 0.07), "pierre", bevel=0.04))
    for sx in (-1, 1):
        dur.append(box("montant", (0.15, 0.15, 2.85), (sx * 1.06, 0, 1.52), "boisFonce", bevel=0.02))
        deco.append(box("sabot", (0.26, 0.26, 0.16), (sx * 1.06, 0, 0.25), "ardoise", bevel=0.02))
        deco.append(box("jambe", (0.09, 0.09, 0.7), (sx * 0.86, 0, 2.86), "boisFonce", rot=(0, sx * 0.75, 0)))
    deco.append(box("traverse", (2.3, 0.12, 0.12), (0, 0, 2.9), "boisFonce"))
    deco.append(box("cadre", (W + 0.16, 0.1, H + 0.16), (0, 0, zc), "bleuNuit", bevel=0.02))
    for sy in (-1, 1):
        for zz in (zc - H / 2 - 0.05, zc + H / 2 + 0.05):
            deco.append(box("filet", (W + 0.16, 0.03, 0.05), (0, sy * 0.055, zz), "or"))
        deco.append(glow("lampe", (0.5, 0.08, 0.07), (0, sy * 0.2, 2.8), "emissiveOrangeRadialGradient"))
    deco.append(gable("toit", 0.75, 2.7, 0.34, (0, 0, 2.98), "tuileBleue", overhang=0.08, rot=(0, 0, math.pi / 2)))
    deco += jardiniere(-0.55, 0.0, 0.8) + jardiniere(0.55, 0.0, 0.8)
    images = [image_plane(f"imageAffiche__{Z.nom}", W, H, (0, -0.055, zc)),
              image_plane(f"imageDos__{Z.nom}", W, H, (0, 0.055, zc), rot=(0, 0, math.pi))]
    put(dur + deco + images, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    Z.images += images
    Z.solide((2.5, 0.4, 2.95), (*tourne(0, 0, rz), 1.475), rz)
    Z.lum(0, 0, "chaud", 4.5, 0.9)
    Z.points.append(("Projet", (*tourne(0, -1.7, rz), 0.4)))
    return Z.build(7, 4)


def affiches():
    return [affiche_cv()] + [affiche_projet(p) for p in LAYOUT["affiches"]["projets"]]


# ------------------------------------------------------------------ la pêche : un ponton sur l'étang

def canne_a_peche(P, eau):
    """une canne posée sur sa fourche au bord du ponton, qui pêche toute seule : talon au sol, scion ployé
    au-dessus de l'eau, moulinet, fil et bouchon. P = pied de la fourche (Blender) ; eau = hauteur de l'eau
    par rapport à P. La canne pointe vers l'ouest, un peu vers le sud."""
    p = []
    # fourche : un piquet et ses deux branches
    p.append(cyl("piquet", 0.022, 0.5, (0, 0, 0.25), "boisFonce", verts=6))
    for sy in (-1, 1):
        p.append(tuyau("branche", [(0, 0, 0.48), (0, sy * 0.05, 0.6)], 0.016, "boisFonce", seg=5))
    # la canne : du talon (posé sur les planches, côté rive) au scion qui plie sous le poids du fil
    ligne = [(0.95, 0, 0.03), (0.45, 0, 0.3), (0.0, 0, 0.54), (-0.6, 0, 0.86), (-1.2, 0, 1.13), (-1.75, 0, 1.3), (-2.15, 0, 1.33), (-2.42, 0, 1.24)]
    rayons = [0.024, 0.022, 0.019, 0.016, 0.013, 0.01, 0.008, 0.006]
    p.append(tuyau("canne", ligne, rayons, "boisClair", seg=6, lisse=50))
    # poignée de liège et talon
    p.append(tuyau("poignee", [(0.97, 0, 0.02), (0.5, 0, 0.273)], 0.032, "sable", seg=8, lisse=50))
    p.append(sphere("talon", 0.04, (0.99, 0, 0.01), "ardoise", subdiv=1))
    # moulinet sous la canne : pied, tambour, manivelle
    mx, mz = 0.34, 0.3
    p.append(box("piedMoulinet", (0.05, 0.03, 0.09), (mx, 0, mz - 0.0), "ardoise", rot=(0, -0.5, 0)))
    p.append(cyl("tambour", 0.062, 0.05, (mx + 0.035, 0, mz - 0.075), "ardoise", axis="Y", verts=12))
    p.append(cyl("bobine", 0.045, 0.062, (mx + 0.035, 0, mz - 0.075), "blanc", axis="Y", verts=12))
    p.append(tuyau("manivelle", [(mx + 0.035, -0.03, mz - 0.075), (mx + 0.035, -0.06, mz - 0.075), (mx + 0.08, -0.06, mz - 0.11)], 0.008, "chrome", seg=5))
    p.append(sphere("bouton", 0.016, (mx + 0.08, -0.07, mz - 0.11), "rouge", subdiv=1))
    # anneaux le long de la canne
    for (ax, az) in ((-0.6, 0.86), (-1.2, 1.13), (-1.75, 1.3), (-2.15, 1.33)):
        p.append(torus("anneau", 0.022, 0.005, (ax, 0, az - 0.03), "chrome", rot=(0, math.pi / 2, 0), major=8, minor=4))
    # le fil : du scion au bouchon, avec un peu de mou, puis sous l'eau
    bout, flot = (-2.42, 0, 1.24), (-2.62, 0, eau + 0.02)
    fil = [bout] + [(bout[0] + (flot[0] - bout[0]) * t ** 0.6, 0, bout[2] + (flot[2] - bout[2]) * t) for t in (0.25, 0.5, 0.75, 1.0)]
    p.append(tuyau("fil", fil, 0.0045, "blanc", seg=4, bouts=False))
    # le bouchon : blanc dessous, rouge dessus, une antenne
    p.append(tour("bouchonBas", [(0.0, -0.09), (0.04, -0.045), (0.058, 0.0)], flot, "blanc", seg=10, bouts=(False, False), lisse=50))
    p.append(tour("bouchonHaut", [(0.058, 0.0), (0.045, 0.045), (0.0, 0.075)], flot, "rouge", seg=10, bouts=(False, False), lisse=50))
    p.append(cyl("antenne", 0.006, 0.14, (flot[0], 0, flot[2] + 0.13), "orange", verts=5))
    put(p, P, 0.2)
    return p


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
    # bouée pendue à une cheville de bois, sur le flanc du pieu qui regarde la rive : elle ne traverse plus
    # le pieu. Lanterne sur l'autre pieu, banc tourné vers l'eau, seau, canne posée sur sa fourche.
    bx, by_ = xp - 0.2, zc + lp / 2 - 0.2
    cb = Z.loc(bx + 0.31, by_, 0.4)                      # centre de la bouée, 31 cm à l'est de l'axe du pieu
    deco.append(cyl("cheville", 0.028, 0.34, (cb[0] - 0.12, cb[1], cb[2] + 0.26), "boisFonce", axis="X", verts=6))
    deco.append(torus("bouee", 0.32, 0.09, cb, "rouge", rot=(0, math.pi / 2, 0), major=24, minor=8))
    for k in range(4):
        # quatre manchons blancs qui épousent l'anneau
        a0 = k * math.pi / 2 + math.pi / 4
        pts = [(cb[0], cb[1] + math.cos(a0 + d) * 0.32, cb[2] + math.sin(a0 + d) * 0.32) for d in (-0.2, -0.1, 0.0, 0.1, 0.2)]
        deco.append(tuyau("bandeBouee", pts, 0.099, "blanc", seg=8, lisse=50))
    lx, lz = xp - 0.2, zc - lp / 2 + 0.2
    deco += lanterne(*Z.loc(lx, lz)[:2], 0.72, 0.7)
    Z.lum(*Z.loc(lx, lz)[:2], "chaud", 5.0, 0.9)
    for sx_ in (-0.5, 0.5):
        deco.append(box("pied", (0.1, 0.36, 0.42), Z.loc(xp - 0.75 + sx_ * 0.9, zc + 0.9, dessus + 0.21), "boisFonce"))
    deco.append(box("assise", (1.4, 0.42, 0.07), Z.loc(xp - 0.75, zc + 0.9, dessus + 0.45), "bois", bevel=0.02))
    deco.append(cyl("seau", 0.17, 0.3, Z.loc(x1 + 0.9, zc - 1.4, dessus + 0.15), "bleu", r2=0.21, verts=12))
    deco.append(cyl("eauSeau", 0.19, 0.02, Z.loc(x1 + 0.9, zc - 1.4, dessus + 0.27), "eau", verts=12))
    deco += canne_a_peche(Z.loc(x1 + 0.45, zc + 1.3, dessus), -0.3 - dessus)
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

# ------------------------------------------------------------------ observatoire et bivouac (boucle du circuit)

def fanions(a, b, h, n=9, fleche_=0.35):
    """guirlande de fanions tendue entre deux poteaux : (x, y) de chaque pied, hauteur d'accroche"""
    p = []
    cols = ["rouge", "jaune", "turquoise", "blanc", "orange", "lavande"]
    dx, dy = b[0] - a[0], b[1] - a[1]
    rz = math.atan2(dy, dx)
    for pied in (a, b):
        p.append(cyl("mat", 0.045, h + 0.15, (pied[0], pied[1], (h + 0.15) / 2), "boisFonce", verts=6))
    L = math.hypot(dx, dy)
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        tm = (t0 + t1) / 2
        z0, z1 = h - fleche_ * 4 * t0 * (1 - t0), h - fleche_ * 4 * t1 * (1 - t1)
        zm = (z0 + z1) / 2
        p.append(box("fil", (L / n * 1.03, 0.015, 0.015), (a[0] + dx * tm, a[1] + dy * tm, zm), "noir", rot=(0, -math.atan2(z1 - z0, L / n), rz)))
        # un prisme triangulaire, pointe en bas
        p.append(gable("fanion", 0.3, 0.02, 0.34, (a[0] + dx * tm, a[1] + dy * tm, zm), cols[k % len(cols)], rot=(0, math.pi, rz)))
    return p


def guirlande(a, b, h, n=9, fleche_=0.4, mat="emissiveOrangeRadialGradient"):
    """fil d'ampoules entre deux points (x, y) à la hauteur h"""
    p = []
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    rz = math.atan2(dy, dx)
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        tm = (t0 + t1) / 2
        z0, z1 = h - fleche_ * 4 * t0 * (1 - t0), h - fleche_ * 4 * t1 * (1 - t1)
        zm = (z0 + z1) / 2
        p.append(box("fil", (L / n * 1.03, 0.015, 0.015), (a[0] + dx * tm, a[1] + dy * tm, zm), "noir", rot=(0, -math.atan2(z1 - z0, L / n), rz)))
        p.append(sphere("ampoule", 0.07, (a[0] + dx * tm, a[1] + dy * tm, zm - 0.08), mat=mat, subdiv=1))
    return p


CONSTELLATIONS = [
    # (étoiles en coordonnées de la carte, de -1 à 1 ; traits entre étoiles)
    ([(-0.80, 0.30), (-0.62, 0.42), (-0.45, 0.38), (-0.30, 0.26), (-0.28, 0.06), (-0.06, 0.02), (-0.04, 0.24)],
     [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)]),                                    # la casserole
    ([(0.22, 0.62), (0.36, 0.40), (0.50, 0.56), (0.64, 0.36), (0.78, 0.54)], [(0, 1), (1, 2), (2, 3), (3, 4)]),   # le W
    ([(0.10, -0.20), (0.44, -0.16), (0.20, -0.44), (0.28, -0.47), (0.36, -0.50), (0.14, -0.78), (0.50, -0.74)],
     [(0, 2), (1, 4), (2, 3), (3, 4), (2, 5), (4, 6), (0, 1), (5, 6)]),                           # le chasseur
    ([(-0.62, -0.30), (-0.44, -0.48), (-0.56, -0.66), (-0.30, -0.70)], [(0, 1), (1, 2), (1, 3)]),
]


def observatoire():
    """belvédère des étoiles : un ponton octogonal sur la lagune que le circuit entoure, avec sa lunette, la
    carte du ciel incrustée dans le plancher, ses guirlandes et des lanternes qui flottent sur l'eau. C'était
    le coin mort de l'île ; c'est maintenant l'endroit fait pour sa nuit."""
    O = LAYOUT["observatoire"]
    Z = Zone("observatoire", O["x"], O["z"])
    h = 0.22                      # dessus du plancher
    R0 = 4.0                      # rayon du ponton (aux sommets)
    dur, deco = [], []
    som = [(math.cos(math.radians(22.5 + 45 * k)) * R0, math.sin(math.radians(22.5 + 45 * k)) * R0) for k in range(8)]

    # ---- plancher : couronnes de planches dont les teintes alternent, autour de la carte du ciel
    rc = 2.45                     # rayon de la carte
    rayons = [rc, 3.0, 3.55, R0]
    for i in range(len(rayons) - 1):
        for k in range(8):
            a0, a1 = math.radians(22.5 + 45 * k), math.radians(22.5 + 45 * (k + 1))
            f0, f1 = rayons[i] / R0, rayons[i + 1] / R0
            # la couronne intérieure épouse le cercle de la carte, les autres suivent l'octogone
            def pt(a, f, rond):
                if rond:
                    return (math.cos(a) * rc, math.sin(a) * rc, h)
                return (math.cos(a) * R0 * f, math.sin(a) * R0 * f, h)
            if i == 0:
                n = 4
                for j in range(n):
                    b0, b1 = a0 + (a1 - a0) * j / n, a0 + (a1 - a0) * (j + 1) / n
                    # bord extérieur : sur la corde de l'octogone
                    def corde(b):
                        t_ = (b - a0) / (a1 - a0)
                        x = math.cos(a0) * R0 * f1 * (1 - t_) + math.cos(a1) * R0 * f1 * t_
                        y = math.sin(a0) * R0 * f1 * (1 - t_) + math.sin(a1) * R0 * f1 * t_
                        return (x, y, h)
                    dur.append(_maillage("planches", [pt(b0, 0, True), pt(b1, 0, True), corde(b1), corde(b0)], [(0, 1, 2, 3)],
                                         "plancheClaire" if (k + i) % 2 else "planche"))
            else:
                dur.append(_maillage("planches", [pt(a0, f0, False), pt(a1, f0, False), pt(a1, f1, False), pt(a0, f1, False)], [(0, 1, 2, 3)],
                                     "plancheClaire" if (k + i) % 2 else "planche"))
    dur.append(cyl("rive", R0, 0.2, (0, 0, h - 0.1), "boisFonce", verts=8, rot=(0, 0, math.radians(22.5)), caps=False))
    for x, y in som:
        deco.append(cyl("pieu", 0.13, 2.2, (x * 0.93, y * 0.93, h - 1.2), "boisFonce", verts=8))
    deco.append(cyl("pieuCentre", 0.16, 2.2, (0, 0, h - 1.25), "boisFonce", verts=8))

    # ---- carte du ciel : disque bleu nuit cerclé d'or, étoiles et traits lumineux en léger relief
    dur.append(cyl("carte", rc + 0.02, 0.12, (0, 0, h - 0.04), "nuit", verts=40))
    deco += anneau("cercle", rc - 0.1, rc, 0.05, h + 0.02, "or", n=40)
    for k in range(4):
        a = k * math.pi / 2
        deco.append(box("cardinal", (0.1, 0.34, 0.05), (math.cos(a) * (rc - 0.32), math.sin(a) * (rc - 0.32), h + 0.02), "or", rot=(0, 0, a + math.pi / 2)))
    ech = rc - 0.5
    for i, (etoiles_, traits) in enumerate(CONSTELLATIONS):
        for j, (u, v) in enumerate(etoiles_):
            r = 0.085 if (i + j) % 3 == 0 else 0.06
            deco.append(cyl("etoile", r, 0.05, (u * ech, v * ech, h + 0.045), mat=LUMINEUX["blanc"], verts=6))
        for a, b in traits:
            (ax, ay), (bx, by) = etoiles_[a], etoiles_[b]
            L = math.hypot(bx - ax, by - ay) * ech
            deco.append(box("trait", (max(0.05, L - 0.2), 0.03, 0.04), ((ax + bx) / 2 * ech, (ay + by) / 2 * ech, h + 0.035),
                            mat=LUMINEUX["cyan"], rot=(0, 0, math.atan2(by - ay, bx - ax))))
    for k in range(14):
        a, r = R.uniform(0, math.tau), R.uniform(0.3, rc - 0.55)
        deco.append(cyl("poussiere", 0.028, 0.04, (math.cos(a) * r, math.sin(a) * r, h + 0.04), mat=LUMINEUX["blanc"], verts=5))

    # ---- garde-corps sur sept côtés (le côté nord reste ouvert : la passerelle arrive par là)
    for k in range(8):
        (x0, y0), (x1, y1) = som[k], som[(k + 1) % 8]
        ouvert = k == 1            # entre les sommets à 67,5° et 112,5° : plein nord
        for x, y in ((x0, y0),):
            haut = 3.1 if k % 2 == 0 else 1.0
            dur.append(box("poteau", (0.14, 0.14, haut), (x * 0.97, y * 0.97, h + haut / 2), "boisFonce"))
            if k % 2 == 0:
                deco.append(sphere("pomme", 0.1, (x * 0.97, y * 0.97, h + haut + 0.06), "or", subdiv=1))
        if ouvert:
            continue
        mx, my = (x0 + x1) / 2 * 0.97, (y0 + y1) / 2 * 0.97
        L = math.hypot(x1 - x0, y1 - y0) * 0.97
        rz = math.atan2(y1 - y0, x1 - x0)
        dur.append(box("lisse", (L, 0.1, 0.08), (mx, my, h + 0.92), "bois", rot=(0, 0, rz)))
        dur.append(box("lisse", (L, 0.06, 0.06), (mx, my, h + 0.5), "bois", rot=(0, 0, rz)))
        Z.solide((L, 0.16, 1.0), (mx, my, h + 0.5), rz)
    # guirlandes d'ampoules entre les quatre grands poteaux
    grands = [som[k] for k in (0, 2, 4, 6)]
    for k in range(4):
        (x0, y0), (x1, y1) = grands[k], grands[(k + 1) % 4]
        deco += guirlande((x0 * 0.97, y0 * 0.97), (x1 * 0.97, y1 * 0.97), h + 3.0, n=9, fleche_=0.5)
        Z.lum(x0 * 0.9, y0 * 0.9, "chaud", 4.2, 0.6)

    # ---- la lunette : trépied de bois, monture de laiton, tube bleu nuit pointé vers le ciel de l'est
    lx, ly = -1.5, -2.2
    lun = []
    for k in range(3):
        a = k * math.tau / 3 + 0.5
        lun.append(cyl("pied", 0.035, 1.45, (math.cos(a) * 0.34, math.sin(a) * 0.34, 0.66), "bois", verts=6,
                       rot=(math.sin(a) * 0.5, -math.cos(a) * 0.5, 0)))
        lun.append(sphere("sabot", 0.06, (math.cos(a) * 0.68, math.sin(a) * 0.68, 0.04), "or", subdiv=1))
    lun += [cyl("moyeu", 0.11, 0.16, (0, 0, 1.32), "or", verts=10),
            box("fourche", (0.12, 0.3, 0.3), (0, 0, 1.52), "or", bevel=0.02)]
    incl = math.radians(38)
    ux, uz = math.cos(incl), math.sin(incl)
    centre = (0.12, 0, 1.72)
    def sur_tube(t_, dz=0.0):
        return (centre[0] + ux * t_ - uz * dz, 0, centre[2] + uz * t_ + ux * dz)
    rot_tube = (0, math.pi / 2 - incl, 0)
    lun += [cyl("tube", 0.13, 1.5, sur_tube(0.1), "bleuNuit", verts=12, rot=rot_tube),
            cyl("bague", 0.15, 0.1, sur_tube(0.82), "or", verts=12, rot=rot_tube),
            cyl("bague", 0.15, 0.08, sur_tube(-0.3), "or", verts=12, rot=rot_tube),
            cyl("pareBuee", 0.165, 0.22, sur_tube(0.95), "nuit", verts=12, rot=rot_tube),
            cyl("lentille", 0.12, 0.02, sur_tube(1.06), mat=LUMINEUX["cyan"], verts=12, rot=rot_tube),
            cyl("oculaire", 0.06, 0.3, sur_tube(-0.78), "or", verts=8, rot=rot_tube),
            cyl("chercheur", 0.04, 0.5, sur_tube(0.2, 0.2), "or", verts=8, rot=rot_tube)]
    put(lun, (lx, ly, h), math.radians(20))
    deco += lun
    Z.solide((0.9, 0.9, 1.9), (lx, ly, h + 0.95))

    # ---- deux transats tournés vers le large, une table basse, un atlas et deux tasses
    def transat(col):
        t_ = [box("cadre", (0.62, 1.5, 0.06), (0, 0.05, 0.3), "bois", rot=(0.42, 0, 0)),
              box("toile", (0.54, 1.3, 0.03), (0, 0.05, 0.345), col, rot=(0.42, 0, 0)),
              box("pied", (0.62, 0.06, 0.62), (0, 0.45, 0.31), "bois", rot=(-0.5, 0, 0)),
              box("traverse", (0.66, 0.06, 0.06), (0, -0.62, 0.05), "bois")]
        for k in range(3):
            t_.append(box("rayure", (0.1, 1.3, 0.034), (-0.18 + k * 0.18, 0.05, 0.347), "blanc", rot=(0.42, 0, 0)))
        return t_
    for (x, y, rz, col) in ((1.25, -2.3, 0.35, "rouge"), (2.55, -1.3, 0.75, "turquoise")):
        t_ = transat(col)
        put(t_, (x, y, h), rz)
        deco += t_
        Z.solide((0.7, 1.5, 0.7), (x, y, h + 0.35), rz)
    tx, ty = 2.2, -2.5
    deco += [cyl("tablette", 0.3, 0.05, (tx, ty, h + 0.4), "boisClair", verts=12),
             cyl("piedTable", 0.04, 0.4, (tx, ty, h + 0.2), "boisFonce", verts=6),
             box("atlas", (0.26, 0.2, 0.04), (tx - 0.05, ty, h + 0.445), "bleuNuit", rot=(0, 0, 0.4)),
             box("atlasEtoile", (0.08, 0.08, 0.045), (tx - 0.05, ty, h + 0.447), "or", rot=(0, 0, 0.4 + math.pi / 4)),
             cyl("tasse", 0.045, 0.09, (tx + 0.14, ty + 0.1, h + 0.47), "creme", verts=8)]

    # ---- passerelle vers la rive nord, entre deux lanternes
    y0, y1 = math.cos(math.radians(22.5)) * R0 - 0.05, O["rive"]
    Lp, wp = y1 - y0, 2.6
    n = int(Lp / 0.5)
    for i in range(n):
        y = y0 + (i + 0.5) * Lp / n
        dur.append(box("planche", (wp, Lp / n - 0.05, 0.08), (0, y, h - 0.04), "planche" if i % 2 else "plancheClaire"))
    for sx in (-1, 1):
        deco.append(box("longeron", (0.2, Lp, 0.26), (sx * (wp / 2 - 0.15), (y0 + y1) / 2, h - 0.2), "boisFonce"))
        for k in range(int(Lp / 2.0) + 1):
            deco.append(cyl("pieu", 0.11, 1.9, (sx * (wp / 2 - 0.1), y0 + 0.5 + k * 2.0, h - 1.05), "boisFonce", verts=8))
        # main courante de corde entre petits poteaux
        for k in range(3):
            y = y0 + 0.3 + k * (Lp - 0.6) / 2
            dur.append(box("potelet", (0.1, 0.1, 0.9), (sx * (wp / 2 - 0.06), y, h + 0.45), "boisFonce"))
        dur.append(box("corde", (0.05, Lp - 0.6, 0.05), (sx * (wp / 2 - 0.06), (y0 + y1) / 2, h + 0.82), "sable"))
        Z.solide((0.12, Lp - 0.4, 0.95), (sx * (wp / 2 - 0.06), (y0 + y1) / 2, h + 0.47))
    Z.solide((wp, Lp + 0.3, 0.3), (0, (y0 + y1) / 2, h - 0.15))
    # seuil : une planche inclinée, on monte sans marche
    dur.append(box("seuil", (wp, 1.0, 0.07), (0, y1 + 0.45, h - 0.13), "plancheClaire", rot=(-0.2, 0, 0)))
    Z.cols.append(((wp, 1.0, 0.07), (0, y1 + 0.45, h - 0.13), (-0.2, 0, 0)))
    # parvis de pierre sur la rive et ses deux lanternes
    yp = y1 + 2.4
    dur.append(cyl("parvis", 2.7, 0.6, (0, yp, -0.25), "pierre", verts=14, bevel=0.04))
    dur.append(cyl("parvisCoeur", 1.5, 0.6, (0, yp, -0.235), "pierreFonce", verts=14))
    for sx in (-1, 1):
        deco += lanterne(sx * 1.75, y1 + 0.9, 0.05, 2.3)
        Z.tubes.append((0.2, 2.6, (sx * 1.75, y1 + 0.9, 1.3)))
        Z.lum(sx * 1.75, y1 + 0.9, "chaud", 5.0, 0.9)

    # ---- écriteau tourné vers la caméra, à gauche de l'entrée
    ecr = [cyl("poteau", 0.06, 1.9, (sx * 1.2, 0, 0.95), "boisFonce", verts=6) for sx in (-1, 1)]
    ecr += [box("planche", (3.0, 0.1, 0.62), (0, 0, 1.55), "nuit", bevel=0.03),
            box("lisere", (3.1, 0.06, 0.72), (0, 0.03, 1.55), "or")]
    ecr += texte2("enseigne", "OBSERVATOIRE", "OBSERVATORY", 0.32, (0, -0.07, 1.55), mat=LUMINEUX["blanc"], depth=0.05)
    ecr.append(sphere("astre", 0.16, (-1.2, 0, 2.02), mat=LUMINEUX["or"], subdiv=1))
    ecr.append(sphere("astre", 0.1, (1.2, 0, 1.98), mat=LUMINEUX["cyan"], subdiv=1))
    ex, ey = -3.9, yp + 0.3
    put(ecr, (ex, ey, 0), VERS_CAMERA)
    deco += ecr
    c_, s_ = math.cos(VERS_CAMERA), math.sin(VERS_CAMERA)
    for sx in (-1, 1):
        Z.tubes.append((0.14, 1.9, (ex + c_ * sx * 1.2, ey + s_ * sx * 1.2, 0.95)))

    # ---- lanternes flottantes sur la lagune
    for (x, y) in O["flottantes"]:
        z = -0.3
        rz = R.uniform(0, math.tau)
        fl = [box("radeau", (0.52, 0.52, 0.07), (0, 0, 0.0), "boisClair", bevel=0.01),
              glow("lueur", (0.3, 0.3, 0.34), (0, 0, 0.22), "emissiveOrangeRadialGradient"),
              box("toit", (0.36, 0.36, 0.035), (0, 0, 0.41), "papier")]
        for sx in (-1, 1):
            for sy in (-1, 1):
                fl.append(box("arete", (0.03, 0.03, 0.36), (sx * 0.155, sy * 0.155, 0.22), "boisFonce"))
        put(fl, (x, y, z), rz)
        deco += fl
        Z.lum(x, y, "chaud", 3.4, 0.75)

    Z.lum(0, 0, "cyan", 7.0, 0.7)
    Z.dur += dur
    Z.deco += deco
    # le plancher : quatre pavés croisés couvrent l'octogone
    for k in range(4):
        Z.solide((2 * R0 * math.cos(math.radians(22.5)), 2 * R0 * math.sin(math.radians(22.5)), 0.3), (0, 0, h - 0.15), k * math.pi / 4)
    return Z.build(22, 9)


def bivouac():
    """le bivouac, dans le pré que le circuit entoure : une tente, un feu de camp entre deux troncs, une
    bouilloire sur son trépied, le tas de bois et une guirlande de fanions. Un point chaud dans la nuit bleue."""
    V = LAYOUT["bivouac"]
    Z = Zone("bivouac", V["x"], V["z"])
    dur, deco = [], []

    # ---- le feu : cercle de pierres, braises, bûches en faisceau, flammes
    for k in range(9):
        a = k * math.tau / 9
        dur.append(sphere("pierre", 0.19 + 0.03 * (k % 3), (math.cos(a) * 0.62, math.sin(a) * 0.62, 0.1), ["roche", "rocheClaire", "rocheFoncee"][k % 3],
                          subdiv=1, scale=(1.15, 0.9, 0.75), smooth=False))
    deco.append(cyl("braises", 0.5, 0.1, (0, 0, 0.03), "nuit", verts=10))
    deco.append(cyl("rougeoiement", 0.34, 0.06, (0, 0, 0.07), mat="emissiveRedRadialGradient", verts=8))
    for k in range(4):
        a = k * math.tau / 4 + 0.4
        deco.append(cyl("buche", 0.07, 0.75, (math.cos(a) * 0.2, math.sin(a) * 0.2, 0.3), "ecorce", verts=7,
                        rot=(math.sin(a) * 0.62, -math.cos(a) * 0.62, 0)))
    for (r, hh, dx, dy, mat) in ((0.27, 0.8, 0, 0, "emissiveOrangeRadialGradient"), (0.16, 0.56, 0.1, 0.06, LUMINEUX["or"]),
                                 (0.13, 0.48, -0.1, -0.05, "emissiveOrangeRadialGradient"), (0.08, 0.36, 0.0, -0.1, LUMINEUX["blanc"])):
        deco.append(cyl("flamme", r, hh, (dx, dy, 0.16 + hh / 2), mat=mat, verts=7, r2=0.0))
    Z.tubes.append((0.75, 0.5, (0, 0, 0.25)))
    Z.lum(0, 0, "chaud", 8.5, 1.15)

    # ---- trépied et bouilloire au-dessus des flammes
    for k in range(3):
        a = k * math.tau / 3 + 1.0
        deco.append(cyl("perche", 0.03, 2.1, (math.cos(a) * 0.5, math.sin(a) * 0.5, 0.95), "boisFonce", verts=6,
                        rot=(math.sin(a) * 0.5, -math.cos(a) * 0.5, 0)))
    deco += [box("chaine", (0.025, 0.025, 0.55), (0, 0, 1.5), "noir"),
             sphere("bouilloire", 0.19, (0, 0, 1.12), "ardoise", subdiv=2, scale=(1, 1, 0.82)),
             cyl("bec", 0.035, 0.2, (0.2, 0, 1.17), "ardoise", verts=6, rot=(0, 1.0, 0)),
             torus("anse", 0.13, 0.018, (0, 0, 1.26), "noir", rot=(math.pi / 2, 0, 0), major=12, minor=5)]

    # ---- deux troncs pour s'asseoir, côté opposé à la caméra : le feu reste dégagé
    for (a_deg, col) in ((152, "ecorce"), (298, "ecorce")):
        a = math.radians(a_deg)
        x, y = math.cos(a) * 1.95, math.sin(a) * 1.95
        rz = a + math.pi / 2
        tr = [cyl("tronc", 0.27, 1.9, (0, 0, 0.27), col, axis="X", verts=10),
              cyl("coupe", 0.24, 1.92, (0, 0, 0.27), "boisClair", axis="X", verts=10)]
        put(tr, (x, y, 0), rz)
        dur += tr
        Z.solide((1.9, 0.5, 0.5), (x, y, 0.27), rz)
    # souche et tasse, glacière, sac à dos
    sx_, sy_ = math.cos(math.radians(25)) * 2.0, math.sin(math.radians(25)) * 2.0
    dur.append(cyl("souche", 0.27, 0.42, (sx_, sy_, 0.21), "ecorce", verts=10))
    deco += [cyl("soucheCoupe", 0.25, 0.02, (sx_, sy_, 0.425), "boisClair", verts=10),
             cyl("tasse", 0.055, 0.1, (sx_ + 0.05, sy_ - 0.04, 0.48), "rouge", verts=8)]
    Z.tubes.append((0.3, 0.45, (sx_, sy_, 0.22)))
    a = math.radians(152)
    bx_, by_ = math.cos(a) * 2.45 - 0.5, math.sin(a) * 2.45 + 0.75
    sac_ = [box("sac", (0.42, 0.26, 0.52), (0, 0, 0.26), "sac", bevel=0.06, seg=3),
            box("poche", (0.3, 0.1, 0.22), (0, -0.16, 0.2), "boisFonce", bevel=0.03),
            box("rabat", (0.44, 0.28, 0.1), (0, 0, 0.5), "vertFonce", bevel=0.03),
            cyl("tapisRoule", 0.09, 0.5, (0, 0, 0.64), "bleu", axis="X", verts=10)]
    put(sac_, (bx_, by_, 0), a + 0.4)
    deco += sac_
    Z.mobiles.append(("glaciere", [box("caisse", (0.62, 0.4, 0.36), (0, 0, 0.18), "bleu", bevel=0.03),
                                   box("couvercle", (0.64, 0.42, 0.08), (0, 0, 0.4), "blanc", bevel=0.02),
                                   box("poignee", (0.3, 0.04, 0.04), (0, -0.22, 0.34), "blanc")],
                      (math.cos(math.radians(298)) * 2.2 + 1.25, math.sin(math.radians(298)) * 2.2 - 0.1, 0.02),
                      [("cuboid", (0.64, 0.42, 0.44), (0, 0, 0.22))], 0.4))

    # ---- la tente : toile crème, faîtière de bois, porte ouverte sur une lueur chaude
    tw, tl, th = 2.7, 3.1, 1.95
    tente = [gable("toile", tw, tl, th, (0, 0, 0), "creme"),
             box("faitiere", (0.07, tl + 0.5, 0.07), (0, 0, th + 0.01), "boisFonce"),
             box("tapisSol", (tw + 0.3, tl + 0.2, 0.04), (0, 0, 0.02), "bleuNuit")]
    for sy in (-1, 1):
        tente.append(cyl("mat", 0.045, th + 0.25, (0, sy * (tl / 2 + 0.2), (th + 0.25) / 2), "boisFonce", verts=6))
        for sx in (-1, 1):
            # haubans et piquets
            tente.append(box("hauban", (0.02, 0.02, 2.3), (sx * 0.9, sy * (tl / 2 + 0.2), 1.02), "sable", rot=(0, sx * 0.9, 0)))
            tente.append(cyl("piquet", 0.035, 0.3, (sx * 1.85, sy * (tl / 2 + 0.2), 0.1), "boisFonce", verts=5))
    # l'ouverture : un triangle sombre, la lueur d'une lampe, deux pans de toile relevés
    hp = 1.35
    bm_pts = [(-0.62, -tl / 2 - 0.012, 0.04), (0.62, -tl / 2 - 0.012, 0.04), (0, -tl / 2 - 0.012, hp)]
    porte = _maillage("ouverture", bm_pts, [(0, 1, 2)], "nuit")
    tente.append(porte)
    tente.append(glow("lueur", (0.5, 0.03, 0.5), (0, -tl / 2 - 0.03, 0.42), "emissiveOrangeRadialGradient"))
    for sx in (-1, 1):
        tente.append(box("pan", (0.05, 0.36, 1.25), (sx * 0.5, -tl / 2 - 0.16, 0.62), "sable", rot=(0, sx * -0.44, sx * 0.5)))
    tente.append(box("bandeau", (tw * 0.5, 0.03, 0.14), (0, -tl / 2 - 0.02, hp + 0.22), "rouge"))
    tx, ty, trz = -3.3, -3.1, math.pi - 0.82
    put(tente, (tx, ty, 0), trz)
    dur += tente
    Z.solide((tw * 0.8, tl, th * 0.75), (tx, ty, th * 0.37), trz)
    Z.lum(tx + math.sin(trz) * 2.0, ty - math.cos(trz) * 2.0, "or", 3.4, 0.7)

    # ---- tas de bois sous un petit toit, et sa hache plantée dans un billot
    bx, by = -5.0, 1.4
    bois_ = []
    for row in range(3):
        for k in range(4 - row):
            bois_.append(cyl("rondin", 0.13, 1.0, ((k - (3 - row) / 2) * 0.27, 0, 0.14 + row * 0.23), "ecorce", axis="Y", verts=8))
            bois_.append(cyl("coupe", 0.11, 1.02, ((k - (3 - row) / 2) * 0.27, 0, 0.14 + row * 0.23), "boisClair", axis="Y", verts=8))
    bois_ += [cyl("billot", 0.26, 0.4, (1.15, 0.1, 0.2), "ecorce", verts=10),
              cyl("billotCoupe", 0.24, 0.02, (1.15, 0.1, 0.405), "boisClair", verts=10),
              box("manche", (0.04, 0.04, 0.7), (1.2, 0.1, 0.72), "bois", rot=(0, 0.5, 0)),
              box("fer", (0.2, 0.03, 0.14), (1.1, 0.1, 0.46), "metal", rot=(0, 0.5, 0))]
    put(bois_, (bx, by, 0), 0.5)
    dur += bois_
    Z.solide((1.2, 1.0, 0.75), (bx, by, 0.37), 0.5)

    # ---- lanterne sur sa perche et guirlande de fanions derrière le camp
    px_, py_ = 3.1, -2.4
    deco += lanterne(px_, py_, 0.0, 2.1)
    Z.tubes.append((0.18, 2.4, (px_, py_, 1.2)))
    Z.lum(px_, py_, "chaud", 4.6, 0.85)
    fa, fb = (0.2, -4.6), (px_ + 0.9, -0.9)
    deco += fanions(fa, fb, 2.5, n=11)
    for q in (fa, fb):
        Z.tubes.append((0.12, 2.6, (q[0], q[1], 1.3)))

    Z.dur += dur
    Z.deco += deco
    return Z.build(16, 8)


def fleche(nom, txt, col, z, sens=1, larg=2.3):
    """planche de direction pointue d'un côté, écrite des deux côtés (lettres lumineuses)"""
    p = [box(nom, (larg, 0.09, 0.5), (0, 0, z), col, bevel=0.02),
         box("pointe", (0.355, 0.09, 0.355), (sens * larg / 2, 0, z), col, rot=(0, math.pi / 4, 0))]
    for sy, rot in ((-1, (math.pi / 2, 0, 0)), (1, (math.pi / 2, 0, math.pi))):
        p.append(texte(nom + "T", txt, 0.3, (0, sy * 0.06, z), rot=rot, mat=LUMINEUX["blanc"], depth=0.04))
    return p


def panneaux_routiers():
    """poteaux indicateurs aux carrefours : le bowling et le circuit sont signalés depuis la route"""
    zones = []
    for k, pn in enumerate(LAYOUT.get("panneaux", [])):
        Z = Zone(f"panneau{k}", pn["x"], pn["z"])
        parts = [cyl("poteau", 0.08, 3.3, (0, 0, 1.65), "ardoise", verts=8),
                 box("pied", (0.5, 0.5, 0.22), (0, 0, 0.11), "pierre", bevel=0.04),
                 sphere("pomme", 0.13, (0, 0, 3.36), "or", subdiv=1)]
        for i, (txt, col, sens) in enumerate(pn["fleches"]):
            parts += fleche("fleche", txt, col, 2.85 - i * 0.62, sens)
        put(parts, (0, 0, 0), VERS_CAMERA)
        Z.dur += parts
        Z.tubes.append((0.25, 3.3, (0, 0, 1.65)))
        zones.append(Z.build(6))
    return zones


def put_image(nom, w, h, loc, rz):
    o = image_plane(nom, w, h, (0, 0, 0))
    put([o], loc, rz)
    return o


def main():
    reset()
    roots = [fontaine(), portail(), sport(), routes(), circuit(), *ponts(), rochers(), bowling(), *affiches(), peche(),
             *panneaux_routiers(), observatoire(), bivouac()]
    export(os.path.join(ROOT, "static", "yani", "decor.glb"), roots)
    ecrire_lumieres("decor")


main()
