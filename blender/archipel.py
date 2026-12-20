"""
L'îlot du phare (îlot nord-ouest de l'archipel) : le phare, le pavillon « labo IA » et le décor de l'îlot.

    python3 scripts/terrain.py          # écrit d'abord blender/genere.json
    blender -b --factory-startup --python blender/archipel.py
    ./scripts/compresser-yani.sh

Écrit deux modèles, chargés par sources/yani/Archipel.js :
- static/yani/ilot-no-silhouette.glb : la silhouette légère (phare et labo en quelques volumes, sans collision),
  affichée dès le démarrage ;
- static/yani/ilot-no.glb : le modèle complet (zones phare, labo, esplanade), chargé à l'approche du pont.

Les positions viennent de blender/layout.json, clé archipel (îlot « no »). Le phare et l'esplanade sont des
zones de la même forme que celles de blender/decor.py : un maillage physique fixe avec ses boîtes de collision,
un maillage visuel, des repères. Le labo est un bâtiment comme les neuf autres : même classe (Bat, de
blender/batiments.py), même racine (bas, haut, porte, dimensions), donc même entrée par la porte et même
vue de salle dans le jeu.

Le labo ne montre que des sujets du CV public : quatre postes qui ouvrent la fiche d'un projet publié
(graphes et explicabilité, agents LLM d'Hémicycle 12, nuages de points 3D, RAG).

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
from mathutils import Matrix, Vector  # noqa: E402

from formes import lisser, tour, tuyau  # noqa: E402
from lib import (LUMINEUX, ROOT, IDX, PALETTE, PALETTE_SALLES, PALETTE_PERSO, PALETTE_ARCHIPEL, PALETTE_SUITE, box, ceinture, collider, cyl,  # noqa: E402
                 ecrire_lumieres, empty, export, gable, glow, langues, lumiere, material, merge, put, reset, sphere,
                 texte2, torus, tris, tube, write_palette)
import batiments as BT  # noqa: E402 — le labo est bâti avec la classe Bat des neuf bâtiments
import mobilier as M  # noqa: E402
import palette_placelabo  # noqa: E402,F401 — couleurs des cases 128 à 159
import enseignes as EN  # noqa: E402 — enseignes modélisées (sprint 4)

F, T, CUT, FACE = BT.F, BT.T, BT.CUT, BT.FACE

LAYOUT = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
ILOT = next(i for i in LAYOUT["archipel"]["ilots"] if i["id"] == "no")
R = random.Random(19)


class Zone:
    """une racine du modèle (même forme que dans blender/decor.py), avec en plus les pièces hautes"""

    def __init__(self, nom, gx, gz):
        self.nom, self.gx, self.gz = nom, gx, gz
        self.dur, self.deco, self.haut, self.cols, self.tubes, self.points = [], [], [], [], [], []
        self.separes = []    # maillages gardés à part (déjà nommés), par exemple la porte du phare qui s'ouvre

    def solide(self, size, loc, rz=0.0):
        self.cols.append((size, loc, rz))

    def lum(self, x, y, couleur="chaud", rayon=5.0, force=1.0):
        """source de lumière en coordonnées locales (Blender) de la zone : un halo au sol la nuit"""
        lumiere(self.gx + x, self.gz - y, couleur, rayon, force)

    def build(self, rayon_vue):
        root = empty(self.nom, (self.gx, -self.gz, 0))
        tops = []
        bas = langues([self.dur, self.deco])
        hauts = langues([self.haut])
        for k, o in enumerate(bas):
            o.name = f"langue{o['langue']}{k}__{self.nom}"
            tops.append(o)
        for k, o in enumerate(hauts):
            o.name = f"langue{o['langue']}Haut{k}__{self.nom}"
            tops.append(o)
        dur = merge(f"{self.nom}PhysicalFixed__{self.nom}", self.dur)
        for size, loc, rz in self.cols:
            collider(dur, size, loc, (0, 0, rz))
        for r, h, loc in self.tubes:
            tube(dur, r, h, loc)
        tops.append(dur)
        if self.deco:
            tops.append(merge(f"{self.nom}Deco__{self.nom}", self.deco))
        if self.haut:
            tops.append(merge(f"refHaut__{self.nom}", self.haut))
        tops.append(empty(f"refZoneFrustum__{self.nom}", (0, 0, 0), (rayon_vue,) * 3))
        for nom, loc in self.points:
            tops.append(empty(f"ref{nom}__{self.nom}", loc))
        tops += self.separes
        for o in tops:
            o.parent = root
            o.matrix_parent_inverse.identity()
        print(f"{self.nom:10s} {sum(tris(o) for o in tops if o.type == 'MESH'):6d} triangles, collisions {len(self.cols) + len(self.tubes)}")
        if os.environ.get("DETAIL"):
            for o in tops:
                if o.type == "MESH":
                    print(f"    {o.name:36s} {tris(o):6d}")
        return root


def tourne(x, y, rz):
    return (math.cos(rz) * x - math.sin(rz) * y, math.sin(rz) * x + math.cos(rz) * y)


def lanterne_or(x, y, z=0.0, h=2.3):
    """lanterne noire coiffée d'or (celles des ponts de l'archipel) : allumée la nuit (emissiveLanterne)"""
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


def _rocher(nom, taille, loc, col, rnd):
    """rocher de bord de mer. Sprint 5 : plus de facettes (icosphère subdivisée deux fois), quelques grandes faces
    taillées par des plans au hasard, une assise aplatie qui se pose dans l'eau ; l'ancien polyèdre à 80 faces
    faisait caillou brut (audit, § 2.5)."""
    from mathutils import Vector as _V
    o = sphere(nom, 1.0, (0, 0, 0), col, subdiv=2, smooth=False)
    me = o.data
    # grandes cassures : chaque plan rabat les sommets qui le dépassent
    plans = []
    for _ in range(4):
        n = _V((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.2, 1))).normalized()
        plans.append((n, rnd.uniform(0.72, 0.9)))
    for v in me.vertices:
        c = v.co
        for n, d in plans:
            e = c.dot(n) - d
            if e > 0:
                c -= n * e
        c.x *= rnd.uniform(0.94, 1.06)
        c.y *= rnd.uniform(0.94, 1.06)
        if c.z < -0.38:
            c.z = -0.38 + (c.z + 0.38) * 0.2
    sx, sy, sz = taille * rnd.uniform(1.0, 1.45), taille * rnd.uniform(0.85, 1.2), taille * rnd.uniform(0.55, 0.8)
    for v in me.vertices:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    o.location = loc
    o.rotation_euler = (rnd.uniform(-0.1, 0.1), rnd.uniform(-0.1, 0.1), rnd.uniform(0, math.tau))
    return o


def rocher(nom, taille, loc, col):
    """les rochers de l'îlot : même taille qu'avant, même forme taillée que ceux du bord de mer (decor.py).
    On tire de R autant de nombres qu'avant (132) : la suite du tirage, donc le reste de l'îlot, ne bouge pas."""
    graine = sum(R.random() for _ in range(132))
    return _rocher(nom, taille, loc, col, random.Random(graine))


# ------------------------------------------------------------------ le phare

H_FUT = 11.0      # hauteur de la galerie
R_BAS, R_HAUT = 2.3, 1.55
R_GALERIE, R_LISSE = 2.75, 2.62   # plancher de la galerie, garde-corps


def rayon_fut(z):
    return R_BAS + (R_HAUT - R_BAS) * (z - 0.5) / (H_FUT - 0.5)


def phare():
    P, E = ILOT["phare"], ILOT["esplanade"]
    Z = Zone("phare", P["x"], P["z"])
    # la porte (-y avant rotation) regarde l'esplanade
    dx, dy = E["x"] - P["x"], -(E["z"] - P["z"])
    rz = math.atan2(dx, -dy)
    dur, deco = [], []

    # parvis de pierre et soubassement
    dur.append(cyl("parvis", 3.5, 0.14, (0, 0, 0.05), "pierre", verts=18))
    dur.append(tour("soubassement", [(2.62, 0.1), (2.62, 0.42), (R_BAS, 0.5)], col="pierreFonce", seg=18, lisse=40))
    # fût : cinq bandes, blanc et bleu
    n = 5
    for k in range(n):
        z0 = 0.5 + (H_FUT - 0.9 - 0.5) * k / n
        z1 = 0.5 + (H_FUT - 0.9 - 0.5) * (k + 1) / n
        dur.append(tour("fut", [(rayon_fut(z0), z0), (rayon_fut(z1), z1)], col="phareBleu" if k % 2 else "blanc",
                        seg=18, bouts=(False, False), lisse=40))
    # encorbellement sous la galerie, galerie, garde-corps. Sprint 6 : la galerie s'élargit (2,75 m au lieu de 2,34)
    # pour qu'on y marche : à dix tampons du passeport, la porte s'ouvre et on monte (sources/yani/Phare.js)
    zg = H_FUT
    dur.append(tour("encorbellement", [(rayon_fut(zg - 0.9), zg - 0.9), (1.95, zg - 0.5), (2.7, zg - 0.12), (2.7, zg)],
                    col="blanc", seg=18, bouts=(False, True), lisse=40))
    deco.append(cyl("galerie", R_GALERIE, 0.1, (0, 0, zg + 0.05), "pierreFonce", verts=24))
    for zz, rr in ((zg + 1.0, 0.045), (zg + 0.55, 0.03)):
        deco.append(torus("lisse", R_LISSE, rr, (0, 0, zz), "noir", major=24, minor=5))
    for k in range(16):
        a = k * math.tau / 16
        deco.append(cyl("barreau", 0.035, 0.95, (math.cos(a) * R_LISSE, math.sin(a) * R_LISSE, zg + 0.52), "noir", verts=5))
    # lanterne : socle, verre allumé la nuit, montants, toit rouge, boule dorée
    deco.append(cyl("socleLanterne", 1.42, 0.5, (0, 0, zg + 0.35), "blanc", verts=14))
    deco.append(cyl("verre", 1.22, 1.75, (0, 0, zg + 1.45), mat="emissiveLanterne", verts=14))
    for k in range(7):
        a = k * math.tau / 7
        deco.append(box("montant", (0.09, 0.09, 1.75), (math.cos(a) * 1.25, math.sin(a) * 1.25, zg + 1.45), "noir", rot=(0, 0, a)))
    deco.append(cyl("bandeau", 1.5, 0.16, (0, 0, zg + 2.4), "noir", verts=14))
    deco.append(tour("toit", [(1.62, zg + 2.46), (1.05, zg + 3.1), (0.0, zg + 4.0)], col="phareRouge", seg=14, bouts=(True, False)))
    deco.append(sphere("boule", 0.2, (0, 0, zg + 4.1), "or", subdiv=1))
    deco.append(cyl("fleche", 0.03, 0.7, (0, 0, zg + 4.5), "or", verts=5))

    # porte, marche, lampe, petites fenêtres dans l'axe de la porte et sur le côté
    yp = -rayon_fut(1.4) + 0.06
    deco.append(box("encadrement", (1.42, 0.3, 2.3), (0, yp - 0.05, 1.5), "pierre", bevel=0.04))
    # le battant est un maillage à part, pivot sur la charnière : le jeu l'ouvre à dix tampons (sources/yani/Phare.js).
    # Derrière, une embrasure sombre, cachée dans l'épaisseur du battant tant qu'il est fermé.
    battant = [box("porte", (1.0, 0.12, 1.95), (0, yp - 0.2, 1.42), "boisFonce", bevel=0.02),
               box("poignee", (0.06, 0.06, 0.16), (0.32, yp - 0.28, 1.4), "or")]
    for zz in (0.95, 1.9):
        battant.append(box("penture", (0.62, 0.02, 0.06), (-0.17, yp - 0.265, zz), "noir"))
    deco.append(box("embrasure", (0.94, 0.04, 1.9), (0, yp - 0.21, 1.42), "noir"))
    dur.append(box("marche", (1.7, 0.7, 0.2), (0, yp - 0.55, 0.3), "pierreFonce", bevel=0.03))
    deco.append(glow("lampePorte", (0.3, 0.12, 0.22), (0, yp - 0.26, 2.9), "emissiveLanterne"))
    for zf in (4.3, 7.0, 9.3):
        for a in (-math.pi / 2, 0.25):      # face à la porte, et sur le flanc
            r = rayon_fut(zf) - 0.03
            x, y = math.cos(a) * r, math.sin(a) * r
            deco.append(box("fenetreCadre", (0.62, 0.2, 0.92), (x, y, zf), "pierre", rot=(0, 0, a + math.pi / 2)))
            deco.append(box("fenetre", (0.42, 0.24, 0.7), (x, y, zf), mat="emissiveVitre", rot=(0, 0, a + math.pi / 2)))
    # sprint 5 : un balcon de fer sous la fenêtre du milieu, côté porte (dalle, consoles, garde-corps) : vu de la
    # caméra du jeu, le fût n'était qu'un cylindre à bandes, la galerie du haut restant hors du cadre
    zb = 6.25
    rb = rayon_fut(zb)
    yb = -rb - 0.42
    deco.append(box("balcon", (1.7, 0.95, 0.1), (0, yb + 0.12, zb), "pierreFonce", bevel=0.02))
    for sx in (-0.6, 0.6):
        deco.append(box("console", (0.1, 0.7, 0.1), (sx, yb + 0.25, zb - 0.28), "noir", rot=(-0.7, 0, 0)))
    for k in range(7):
        x = -0.78 + k * 0.26
        deco.append(cyl("barreauBalcon", 0.022, 0.62, (x, yb - 0.3, zb + 0.36), "noir", verts=5))
    deco.append(box("lisseBalcon", (1.66, 0.05, 0.05), (0, yb - 0.3, zb + 0.68), "noir"))
    for sx in (-1, 1):
        deco.append(box("lisseBalcon", (0.05, 0.62, 0.05), (sx * 0.81, yb + 0.0, zb + 0.68), "noir"))
        for k in range(3):
            deco.append(cyl("barreauBalcon", 0.022, 0.62, (sx * 0.81, yb - 0.2 + k * 0.22, zb + 0.36), "noir", verts=5))

    # maison du gardien, accolée au flanc droit : mur blanc, toit rouge, une fenêtre
    mx, my = 3.25, 0.4
    dur.append(box("maison", (3.0, 2.6, 2.1), (mx, my, 1.15), "blanc", bevel=0.03))
    dur.append(box("maisonSocle", (3.1, 2.7, 0.3), (mx, my, 0.2), "pierreFonce"))
    deco.append(gable("maisonToit", 2.6, 3.0, 1.0, (mx, my, 2.2), "phareRouge", overhang=0.18, rot=(0, 0, math.pi / 2)))
    deco.append(box("maisonFenetreCadre", (0.86, 0.12, 0.86), (mx + 0.2, my - 1.3, 1.35), "pierre"))
    deco.append(box("maisonFenetre", (0.66, 0.16, 0.66), (mx + 0.2, my - 1.3, 1.35), mat="emissiveVitre"))
    deco.append(box("cheminee", (0.4, 0.4, 0.9), (mx + 0.8, my + 0.5, 2.9), "brique"))

    put(dur + deco + battant, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    porte = merge("refPorteBattant__phare", battant)
    charniere = Vector((*tourne(-0.5, yp - 0.2, rz), 0.0))
    porte.data.transform(Matrix.Translation(-charniere))
    porte.location = charniere
    Z.separes.append(porte)
    # collisions : le fût jusqu'au plancher de la galerie (11,1 m), le plancher, la lanterne, et un garde-corps
    # invisible plus haut que la rambarde (1,8 m) pour qu'on ne tombe pas en sautant
    sol_g = H_FUT + 0.1
    Z.tubes.append((R_BAS + 0.12, sol_g, (0, 0, sol_g / 2)))
    Z.tubes.append((R_GALERIE, 0.4, (0, 0, sol_g - 0.2)))
    Z.tubes.append((1.45, 0.5, (0, 0, sol_g + 0.25)))
    Z.tubes.append((1.3, 3.4, (0, 0, sol_g + 0.5 + 1.7)))
    for k in range(16):
        a = k * math.tau / 16
        r = R_LISSE + 0.04
        Z.solide((1.1, 0.12, 1.8), (math.cos(a) * r, math.sin(a) * r, sol_g + 0.9), a + math.pi / 2)
    # repères : devant la porte (point « Monter au phare », retour au sol) et sur la galerie, côté porte (arrivée)
    Z.points.append(("PortePhare", (*tourne(0, yp - 1.25, rz), 0.3)))
    Z.points.append(("SommetPhare", (*tourne(0, -2.05, rz), sol_g + 0.3)))
    Z.solide((3.0, 2.6, 2.6), (*tourne(mx, my, rz), 1.3), rz)

    # rochers côté mer (derrière le phare, vu de l'esplanade)
    for k in range(7):
        a = rz + math.pi / 2 + R.uniform(-1.5, 1.5)
        d = R.uniform(4.2, 6.4)
        t = R.uniform(0.7, 1.35)
        x, y = math.cos(a) * d, math.sin(a) * d
        Z.dur.append(rocher("rocher", t, (x, y, t * 0.22), R.choice(["rocheIlot", "roche", "rocheFoncee"])))
        Z.solide((t * 2.0, t * 1.7, t * 1.3), (x, y, t * 0.3), R.uniform(0, math.pi))
    Z.lum(*tourne(0, yp - 1.6, rz), "chaud", 6.5, 1.0)
    Z.lum(*tourne(mx + 0.2, my - 2.4, rz), "or", 4.5, 0.8)
    Z.points.append(("Feu", (0, 0, zg + 1.45)))
    return Z.build(22)


# ------------------------------------------------------------------ le labo IA

def graphe_holo(c):
    """hologramme : un petit graphe de neuf nœuds, dont un chemin doré (l'explication d'une prédiction)"""
    cx, cy = c
    noeuds = [(0.0, 0.0, 1.55), (0.5, 0.15, 1.95), (-0.45, 0.25, 1.9), (0.3, -0.45, 1.25), (-0.4, -0.35, 1.2),
              (0.62, 0.35, 1.35), (-0.62, 0.0, 1.5), (0.05, 0.5, 1.2), (0.0, -0.1, 2.25)]
    aretes = [(0, 1), (0, 2), (0, 3), (0, 4), (1, 5), (2, 6), (3, 5), (4, 6), (0, 7), (1, 8), (2, 8), (7, 5), (7, 6)]
    chemin = [(4, 0), (0, 1), (1, 8)]
    sur_chemin = {i for a in chemin for i in a}
    p = []
    for i, (x, y, z) in enumerate(noeuds):
        p.append(sphere("noeud", 0.115 if i in sur_chemin else 0.085, (cx + x, cy + y, z),
                        mat=LUMINEUX["or"] if i in sur_chemin else LUMINEUX["cyan"], subdiv=1))
    for a, b in aretes:
        dore = (a, b) in chemin or (b, a) in chemin
        pa, pb = noeuds[a], noeuds[b]
        p.append(tuyau("arete", [(cx + pa[0], cy + pa[1], pa[2]), (cx + pb[0], cy + pb[1], pb[2])], 0.022 if dore else 0.012,
                       mat=LUMINEUX["or"] if dore else LUMINEUX["cyan"], seg=4))
    return p


def maison_points(c, z0):
    """nuage de points d'une petite maison, une couleur par classe (murs, toit, porte, fenêtres)"""
    cx, cy = c
    p = []

    def pt(x, y, z, mat):
        p.append(box("point", (0.045, 0.045, 0.045), (cx + x + R.uniform(-0.012, 0.012), cy + y + R.uniform(-0.012, 0.012), z0 + z), mat=mat))

    a, b, h = 0.36, 0.3, 0.5
    for i in range(7):                      # murs : quatre faces, trois rangs
        f = -1 + 2 * i / 6
        for k in range(3):
            z = 0.08 + k * 0.2
            for sx in (-1, 1):
                pt(sx * a, f * b, z, LUMINEUX["cyan"])
            fen = k == 1 and i in (1, 5)
            porte = k < 2 and i == 3
            pt(f * a, -b, z, LUMINEUX["or"] if porte else LUMINEUX["vert"] if fen else LUMINEUX["cyan"])
            pt(f * a, b, z, LUMINEUX["vert"] if fen else LUMINEUX["cyan"])
    for i in range(7):                      # toit à deux pans
        f = -1 + 2 * i / 6
        for k in range(4):
            g = k / 3
            for s in (-1, 1):
                pt(f * (a + 0.05), s * (b + 0.05) * (1 - g), h + 0.1 + g * 0.3, LUMINEUX["rose"])
    return p


def borne(nom, fr, en, ratio, larg=1.25):
    """borne d'un poste : un écran sur pied qui montre l'image du projet et son cartel dans les deux langues.
    Le plan d'image s'appelle image<nom> : le jeu y pose l'image du projet de ce nom (sources/yani/Affiches.js).
    Face avant vers -y. Renvoie (pièces, collisions, images) comme les présentoirs de blender/mobilier.py."""
    # basse (le haut de l'écran sous 1,5 m) : vue de la caméra de la salle, elle ne cache pas le poste derrière elle
    h = larg / ratio
    zc = 0.72 + h / 2
    lc = max(len(fr), len(en)) * 0.082 + 0.3
    p = [box("bornePied", (0.56, 0.36, 0.06), (0, 0.05, 0.03), "bleuLabo", bevel=0.015),
         box("borneMat", (0.09, 0.07, 0.66), (0, 0.08, 0.36), "metal"),
         box("borneCadre", (larg + 0.1, 0.06, h + 0.1), (0, 0.035, zc), "sombre", bevel=0.015),
         box("borneCartel", (lc, 0.04, 0.34), (0, -0.03, 0.52), "emailBleu", bevel=0.012, rot=(math.radians(-24), 0, 0))]
    # cartel émaillé bleu de Prusse, lettres crème (sprint 5 : le bleu sur crème, petit et à l'ombre, ne se lisait
    # pas depuis la caméra de la salle ; lettres de 10,5 à 13,5 cm)
    p += EN.mots("borneTexte", fr, en, 0.135, (0, -0.058, 0.512), "enseigneCreme", fonte="pally", rot=(math.radians(66), 0, 0), depth=0.004)
    return p, [((max(larg, lc), 0.3, 0.68 + h), (0, 0.03, (0.68 + h) / 2))], [(nom, larg, h, (0, -0.002, zc), (0, 0, 0))]


def poste_graphe():
    """l'hologramme de graphe sur son socle rond"""
    p = [cyl("holoSocle", 0.95, 0.34, (0, 0, 0.17), "betonLaboOmbre", verts=16, r2=0.86),
         torus("holoAnneau", 0.88, 0.05, (0, 0, 0.35), "bleuLabo", major=16, minor=5),
         cyl("holoPlateau", 0.74, 0.03, (0, 0, 0.36), mat=LUMINEUX["cyan"], verts=16)]
    p += graphe_holo((0.0, 0.0))
    return p, [((1.75, 1.75, 1.1), (0, 0, 0.55))]


def poste_hemicycle():
    """le petit hémicycle : deux rangs de gradins en chêne, douze agents de sept couleurs, un pupitre au centre"""
    p = []
    couleurs = [LUMINEUX[c] for c in ("cyan", "or", "rose", "vert", "blanc", "rouge", "ecran")]
    k_agent = 0
    for rang, (r0, r1, hh, nb) in enumerate(((0.95, 1.4, 0.34, 5), (1.5, 1.95, 0.6, 7))):
        seg = 9
        for i in range(seg):
            a0 = math.radians(-20 + 220 * i / seg)
            a1 = math.radians(-20 + 220 * (i + 1) / seg)
            am, rm = (a0 + a1) / 2, (r0 + r1) / 2
            p.append(box("gradin", (r1 - r0, 2 * rm * math.tan((a1 - a0) / 2) + 0.02, hh), (math.cos(am) * rm, math.sin(am) * rm, hh / 2),
                         "chene" if rang else "cheneFonce", rot=(0, 0, am)))
        for i in range(nb):
            a = math.radians(-8 + 196 * i / (nb - 1))
            rm = (r0 + r1) / 2
            x, y = math.cos(a) * rm, math.sin(a) * rm
            p.append(cyl("tige", 0.02, 0.26, (x, y, hh + 0.13), "metal", verts=5))
            p.append(sphere("agent", 0.1, (x, y, hh + 0.33), mat=couleurs[k_agent % 7], subdiv=1))
            k_agent += 1
    p.append(cyl("pupitre", 0.22, 0.75, (0.1, 0.25, 0.375), "bleuLabo", verts=8, r2=0.16))
    p.append(box("pupitreTablette", (0.5, 0.36, 0.04), (0.1, 0.25, 0.77), "betonLabo"))
    return p, [((3.9, 2.3, 0.9), (0, 0.7, 0.45)), ((0.5, 0.5, 0.8), (0.1, 0.25, 0.4))]


def poste_nuage():
    """le cylindre de verre et son nuage de points (une petite maison, une couleur par classe)"""
    p = [cyl("nuageSocle", 0.82, 0.5, (0, 0, 0.25), "betonLaboOmbre", verts=14),
         cyl("nuageAnneau", 0.86, 0.08, (0, 0, 0.52), "bleuLabo", verts=14),
         cyl("nuagePlateau", 0.7, 0.03, (0, 0, 0.56), mat=LUMINEUX["ecran"], verts=14)]
    p += maison_points((0.0, 0.0), 0.62)
    p.append(cyl("nuageVerre", 0.74, 1.5, (0, 0, 1.32), mat="verreLabo", verts=14, caps=False))
    p.append(cyl("nuageChapeau", 0.84, 0.16, (0, 0, 2.15), "betonLaboOmbre", verts=14))
    return p, [((1.6, 1.6, 2.2), (0, 0, 1.1))]


def baies_serveurs(n=2):
    """baies de serveurs, face avant vers -y : tiroirs sombres, voyants verts, cyan et or"""
    p, c = [], []
    for k in range(n):
        x = (k - (n - 1) / 2) * 0.85
        p.append(box("baie", (0.78, 0.7, 2.0), (x, 0, 1.0), "serveur", bevel=0.03))
        for j in range(7):
            z = 0.22 + j * 0.26
            p.append(box("tiroir", (0.66, 0.03, 0.2), (x, -0.365, z), "sombre"))
            p.append(box("voyant", (0.05, 0.03, 0.05), (x - 0.24, -0.385, z), mat=LUMINEUX["vert" if (j + k) % 3 else "cyan"]))
            p.append(box("voyant", (0.05, 0.03, 0.05), (x - 0.14, -0.385, z), mat=LUMINEUX["cyan" if (j + k) % 2 else "or"]))
    c.append(((0.85 * n, 0.75, 2.0), (0, 0, 1.0)))
    return p, c


def classeurs():
    """étagère basse de chêne chargée de classeurs (les documents que le RAG consulte), face avant vers -y"""
    p = [box("etagere", (1.3, 0.4, 0.8), (0, 0, 0.4), "chene", bevel=0.02),
         box("etagereNiche", (1.18, 0.05, 0.3), (0, -0.19, 0.42), "cheneFonce")]
    for k in range(7):
        p.append(box("classeur", (0.14, 0.28, 0.32 + 0.05 * (k % 3)), (-0.5 + k * 0.165, 0, 0.96 + 0.025 * (k % 3)),
                     ("bleuLabo", "betonLaboOmbre", "phareBleu", "or", "menthe")[k % 5]))
    return p, [((1.3, 0.4, 1.2), (0, 0, 0.6))]


def bac_lavande(long_=1.7):
    """bac de chêne garni de lavande, posé sur le sol du dehors (z = 0)"""
    p = [box("bac", (long_, 0.58, 0.42), (0, 0, 0.21), "cheneFonce", bevel=0.02),
         box("bacRebord", (long_ + 0.06, 0.64, 0.05), (0, 0, 0.42), "chene", bevel=0.015),
         box("terre", (long_ - 0.14, 0.44, 0.03), (0, 0, 0.445), "ecorce")]
    n = int(long_ / 0.24)
    for k in range(n):
        x = (k + 0.5) / n * (long_ - 0.2) - (long_ - 0.2) / 2
        p.append(sphere("touffe", 0.13, (x, R.uniform(-0.05, 0.05), 0.5), "olive", subdiv=1, scale=(1, 1, 0.7), smooth=False))
        for j in range(2):
            p.append(cyl("lavande", 0.055, R.uniform(0.3, 0.42), (x + R.uniform(-0.05, 0.05), -0.1 + 0.2 * j + R.uniform(-0.03, 0.03), 0.72),
                         "lavandeIlot" if (k + j) % 2 else "lavande", verts=5, r2=0.015))
    return p, [((long_, 0.58, 0.8), (0, 0, 0.4))]


def labo():
    """Le labo IA : un bâtiment comme les neuf autres (classe Bat de blender/batiments.py). On y entre par la porte,
    le jeu efface son toit et ses murs hauts, et la pièce s'affiche seule (sources/yani/Salle.js). Dedans : quatre
    postes, chacun avec sa borne (image et nom du projet), plus un coin salon. Repère local : la porte est en -y."""
    spec = dict(ILOT["labo"], id="labo")
    B = BT.Bat("labo", 3.6, spec)
    w, d, H = B.w, B.d, B.H
    hw, hd = w / 2, d / 2
    DW, DH = BT.DW, BT.DH
    B.shell("betonLabo", "parquetJoint", socle="betonLaboOmbre", porte="bleuLabo", plinthe="bleuLabo", mur_haut="betonLabo")
    B.sol_parquet(("parquetMiel", "parquetMiel2", "parquetMiel3"), larg=0.3)

    # ---- dehors : fenêtres bleutées, tasseaux de chêne, bandeau bleu, auvent, lampes
    for sx in (-1, 1):
        B.window("front", sx * 3.6, 2.45, 1.5, 1.3, cadre="bleuLabo", teinte="cyan")
    for f in ("left", "right"):
        B.window(f, 0, 2.45, 3.0, 1.3, cadre="bleuLabo", teinte="cyan")
    for sx in (-1, 1):
        B.window("back", sx * 2.7, 2.5, 1.8, 1.1, cadre="bleuLabo", teinte="cyan", appui=False)
    for z0, z1, liste in ((F + 0.34, CUT - 0.04, B.bas), (CUT + 0.04, H - 0.42, B.haut)):
        for sx in (-1, 1):
            for k in range(4):
                liste.append(box("tasseau", (0.16, 0.07, z1 - z0), (sx * (1.55 + k * 0.36), -hd - 0.035, (z0 + z1) / 2), "chene" if k % 2 else "cheneFonce"))
            for sy in (-1, 1):
                for k in range(5):
                    liste.append(box("tasseau", (0.07, 0.16, z1 - z0), (sx * (hw + 0.035), sy * (2.05 + k * 0.36), (z0 + z1) / 2), "chene" if k % 2 else "cheneFonce"))
    B.haut += ceinture("bandeau", w + 0.12, d + 0.12, 0.3, (0, 0, H - 0.2), "bleuLabo", ep=0.4, bevel=0.03)
    B.haut.append(box("auvent", (DW + 1.5, 1.1, 0.12), (0, -hd - 0.5, F + DH + 0.2), "bleuLabo", bevel=0.03))
    for sx in (-1, 1):
        B.haut.append(tuyau("tirant", [(sx * (DW / 2 + 0.6), -hd - 0.95, F + DH + 0.24), (sx * (DW / 2 + 0.6), -hd - 0.02, F + DH + 0.62)], 0.02, col="metal", seg=5))
        BT.wall_lamp(B, "front", sx * 1.22, 2.62)
    top = B.roof_flat("betonLabo", "bleuLabo", h=0.22, parapet=0.3)

    # ---- toit : coupole vitrée, blocs techniques, parabole, enseigne
    cy = 0.3
    B.haut.append(cyl("coupoleSocle", 2.0, 0.22, (0, cy, top + 0.1), "bleuLabo", verts=12))
    B.haut.append(tour("coupole", [(1.82, top + 0.2), (1.62, top + 0.82), (1.1, top + 1.36), (0.0, top + 1.62)], (0, cy, 0),
                       mat="emissiveVitreBleue", seg=12, bouts=(False, False)))
    for k in range(6):
        a = k * math.tau / 6
        pts = [(math.cos(a) * r, cy + math.sin(a) * r, z) for r, z in ((1.84, top + 0.2), (1.64, top + 0.83), (1.11, top + 1.38), (0.0, top + 1.65))]
        B.haut.append(tuyau("arc", pts, 0.035, col="bleuLabo", seg=4))
    B.haut.append(box("bloc", (1.5, 1.0, 0.5), (-3.2, -2.2, top + 0.25), "bleuPierre", bevel=0.04))
    B.haut.append(box("grille", (1.1, 0.7, 0.05), (-3.2, -2.2, top + 0.52), "gris"))
    B.haut.append(box("bloc", (1.2, 0.9, 0.42), (-3.4, 2.4, top + 0.21), "bleuLabo", bevel=0.04))
    ax, ay = 3.5, 2.3
    B.haut.append(cyl("antennePied", 0.3, 0.35, (ax, ay, top + 0.17), "gris", verts=8, r2=0.2))
    B.haut.append(cyl("antenneMat", 0.07, 0.9, (ax, ay, top + 0.75), "metal", verts=6))
    parabole = tour("parabole", [(0.0, 0.0), (0.5, 0.07), (0.95, 0.3)], (ax, ay, top + 1.3), col="blanc", seg=12, bouts=(False, False), lisse=50)
    parabole.rotation_euler = (math.radians(52), 0, math.radians(-35))
    parabole.modifiers.new("ep", "SOLIDIFY").thickness = 0.04
    B.haut.append(parabole)
    # lettres de métal clair découpées sur un caisson bleu nuit, lueur blanc bleuté la nuit (avant : cyan lumineux)
    B.sign(("LABO IA", "AI LAB"), 0.46, top + 0.86, style="relief", col="betonLabo", fond="serveur", froid=True, y=-hd + 0.12, lampes=0, lumiere_=False)
    for sx in (-1, 1):
        B.haut.append(box("enseignePied", (0.1, 0.1, 0.5), (sx * 1.2, -hd + 0.12, top + 0.42), "bleuLabo"))

    # ---- parvis : deux bacs de lavande contre la façade, de part et d'autre de la porte
    for sx in (-1, 1):
        pieces, cols = bac_lavande()
        P = (sx * 3.0, -hd - 0.82, 0.0)
        put(pieces, P, 0)
        B.dehors += pieces
        for size, c in cols:
            B.solid(size, (P[0] + c[0], P[1] + c[1], c[2]))

    # ---- poste 1, au centre : l'hologramme de graphe (graphes et explicabilité)
    G = (0.8, 1.2)
    B.add(poste_graphe(), G)
    B.lum(*G, "cyan", 4.2, 0.9)
    # ---- poste 2, au fond à gauche : l'hémicycle des agents
    HC = (-2.6, 1.7)
    B.add(poste_hemicycle(), HC)
    B.lum(HC[0], HC[1], "or", 3.6, 0.6)
    # ---- poste 3, au fond à droite : le nuage de points dans son cylindre
    N = (3.4, 2.3)
    B.add(poste_nuage(), N)
    B.lum(*N, "ecran", 3.4, 0.8)
    # ---- poste 4, contre le mur gauche : le bureau à deux écrans et les classeurs de documents (RAG)
    Bu = (-hw + T + 0.5, -2.15)
    B.add(M.bureau_double(), Bu, BT.GAUCHE)
    B.add(M.chaise_bureau("tissuLabo"), (Bu[0] + 0.95, Bu[1]), BT.DROITE)
    B.add(classeurs(), (-hw + T + 0.22, -0.3), BT.GAUCHE)
    B.lum(Bu[0] + 0.8, Bu[1], "ecran", 3.2, 0.8)
    # baies de serveurs contre le fond, une plante à côté
    B.add(baies_serveurs(2), (1.35, hd - T - 0.37))
    B.lum(1.35, hd - T - 1.2, "vert", 2.6, 0.5)
    B.add(M.plante(1.15, "betonLaboOmbre", "feuille", 0.42), (-0.45, hd - T - 0.4))
    B.add(M.plante(1.2, "betonLaboOmbre", "vertFonce", 0.4, genre="lames"), (hw - T - 0.4, hd - T - 0.4))

    # les quatre bornes : image du projet et cartel, tournées vers la caméra de la salle
    for nom, fr, en, ratio, larg, P in (
            ("Graphe", "Graphes · explicabilité", "Graphs · explainability", 2.553, 1.6, (-0.8, -0.3)),
            ("Hemicycle", "Agents LLM · Hémicycle 12", "LLM agents · Hémicycle 12", 1.5, 1.15, (-3.3, 0.15)),
            ("Nuage", "Nuages de points 3D · PointNet++", "3D point clouds · PointNet++", 1.6, 1.15, (2.3, 0.6)),
            ("Rag", "RAG · assistant de cours", "RAG · course assistant", 1.6, 1.15, (-2.3, -2.75))):
        B.presentoir(borne(nom, fr, en, ratio, larg), P, FACE)
        # sprint 5 : le point d'interaction (et son étiquette) au-dessus de l'écran, plus devant lui : l'étiquette
        # cachait le cartel et l'image du poste (audit, bug 11). Le rayon d'interaction part de là.
        B.repere("Expo" + nom, *BT.devant(P, FACE, 0.25), F + 1.55)
        B.lum(*BT.devant(P, FACE, 0.3), "ecran", 2.2, 0.5)

    # ---- coin salon, à droite de l'entrée : canapé, table basse, lampe, plante, un pouf qu'on peut pousser
    S = (hw - T - 0.5, -1.9)
    B.add(M.tapis(2.3, 2.6, "tapisLabo", "bleuLabo", "tissuLabo"), (S[0] - 0.75, S[1]))
    B.add(M.canape(1.9, "bleuLabo", "tissuLabo"), S, BT.DROITE)
    B.add(M.table(0.6, 1.0, 0.36, "betonLabo", "metal"), (S[0] - 1.2, S[1]))
    B.bas += [box("portable", (0.26, 0.36, 0.02), (S[0] - 1.2, S[1] + 0.1, F + 0.375), "ardoise", bevel=0.005),
              cyl("tasse", 0.045, 0.09, (S[0] - 1.22, S[1] - 0.32, F + 0.405), "bleuLabo", verts=10),
              box("carnet", (0.16, 0.22, 0.02), (S[0] - 1.1, S[1] - 0.3, F + 0.375), "or", rot=(0, 0, 0.4))]
    BT.lampe(B, hw - T - 0.4, -0.55, "tapisLabo", "or", 3.4, 0.9)
    B.add(M.plante(1.5, "betonLaboOmbre", "feuille", 0.45), (hw - T - 0.42, -3.28))
    B.dynamic("pouf", M.pouf("tissuLabo"), (0.8, 0.8, 0.55), (2.1, -3.0), 0, mass=0.3)
    return B.build()


# ------------------------------------------------------------------ l'esplanade et le décor de l'îlot

def esplanade():
    E, P, B = ILOT["esplanade"], ILOT["phare"], ILOT["labo"]
    Z = Zone("esplanade", E["x"], E["z"])
    r = E["r"]
    # bordure de pierre, rose des vents au centre
    Z.dur.append(tour("bordure", [(r - 0.28, 0.0), (r - 0.28, 0.07), (r + 0.04, 0.07), (r + 0.04, 0.0)], col="pierreFonce", seg=30, bouts=(False, False)))
    Z.deco.append(cyl("medaillon", 1.5, 0.05, (0, 0, 0.035), "pierre", verts=20))
    Z.deco.append(torus("medaillonCercle", 1.5, 0.045, (0, 0, 0.06), "or", major=20, minor=4))
    for k in range(8):
        a = k * math.tau / 8
        long_ = 1.3 if k % 2 == 0 else 0.8
        pointe = cyl("branche", 0.24 if k % 2 == 0 else 0.17, long_, (math.cos(a) * long_ / 2, math.sin(a) * long_ / 2, 0.068),
                     "bleuLabo" if k % 2 == 0 else "phareBleu", verts=3, r2=0.0, axis="X", rot=(0, 0, a))
        pointe.scale = (1, 1, 0.08)
        Z.deco.append(pointe)
    # quatre lanternes dorées sur le pourtour. Sprint 6 (bords) : posées dehors, juste après la bordure, et hors
    # des passages (angles vus de dessus, 0 = est, sens trigonométrique) : la route arrive vers 347° (sa chaussée
    # et 1 m de chaque côté couvrent 305° à 29° à ce rayon), une voiture lancée traverse l'esplanade vers 167°
    # (jusqu'à 220° en louvoyant), le chemin du phare part vers 256° et le poteau est vers 215°. Trois au nord, une
    # entre le phare et la route. Avant (40, 140, 220 et 320° à r − 0,75), celle de 320° était sur la chaussée et
    # celle de 220° sur la trajectoire d'une voiture qui louvoie
    for deg in (45, 75, 105, 284):
        a = math.radians(deg)
        x, y = math.cos(a) * (r + 0.45), math.sin(a) * (r + 0.45)
        Z.dur += lanterne_or(x, y)
        Z.tubes.append((0.2, 2.6, (x, y, 1.3)))
        Z.lum(x, y, "chaud", 6.0, 1.0)

    # poteau indicateur entre le chemin du phare et celui du labo
    def vers(cible):
        return math.atan2(-(cible["z"] - E["z"]), cible["x"] - E["x"])

    ap, al = vers(P), vers(B)
    am = math.atan2(math.sin(ap) + math.sin(al), math.cos(ap) + math.cos(al))
    px, py = math.cos(am) * (r + 0.9), math.sin(am) * (r + 0.9)
    Z.dur.append(cyl("poteau", 0.07, 2.5, (px, py, 1.25), "noir", verts=8))
    Z.dur.append(cyl("poteauPied", 0.2, 0.22, (px, py, 0.11), "pierreFonce", verts=8))
    Z.dur.append(sphere("poteauBoule", 0.11, (px, py, 2.55), "or", subdiv=1))
    Z.tubes.append((0.2, 2.5, (px, py, 1.25)))
    for z, fr, en, col, a in ((2.15, "PHARE", "LIGHTHOUSE", "phareBleu", ap), (1.72, "LABO IA", "AI LAB", "bleuNuit", al)):
        # la planche se lit depuis l'esplanade : sa face avant (-y) regarde le centre
        face = math.atan2(-py, -px)
        rz = face + math.pi / 2
        # planche peinte, lettres crème (avant : lettres blanches lumineuses)
        planche = [box("planche", (1.75, 0.07, 0.34), (0, 0, 0), col, bevel=0.02)]
        planche += EN.mots("plancheTexte", fr, en, 0.19, (0, -0.041, 0), "enseigneCreme", depth=0.008)
        put(planche, (px, py, z), rz)
        Z.dur += planche
    # (les bacs de lavande sont maintenant contre la façade du labo : ils tombaient derrière son mur)
    return Z.build(16)


# ------------------------------------------------------------------ silhouette légère

def silhouette():
    """phare et labo en quelques volumes (≈ 200 triangles), sans collision : ce qu'on voit avant que le modèle
    complet soit chargé, et quand il est déchargé"""
    P, B = ILOT["phare"], ILOT["labo"]
    parts = []
    px, py = P["x"], -P["z"]
    n = 5
    for k in range(n):
        z0 = 0.5 + (H_FUT - 0.5) * k / n
        z1 = 0.5 + (H_FUT - 0.5) * (k + 1) / n
        parts.append(tour("fut", [(rayon_fut(z0), z0), (rayon_fut(z1), z1)], (px, py, 0), col="phareBleu" if k % 2 else "blanc", seg=8, bouts=(k == 0, False)))
    parts.append(cyl("galerie", R_GALERIE - 0.05, 0.2, (px, py, H_FUT + 0.05), "pierreFonce", verts=8))
    parts.append(cyl("verre", 1.25, 2.2, (px, py, H_FUT + 1.25), mat="emissiveLanterne", verts=8, caps=False))
    parts.append(cyl("toit", 1.62, 1.55, (px, py, H_FUT + 3.2), "phareRouge", verts=8, r2=0.0, caps=False))
    bx, by = B["x"], -B["z"]
    rz = -math.radians(B["angle"])
    labo_ = [box("labo", (B["w"], B["d"], 3.6), (0, 0, 1.8), "betonLabo"),
             box("laboBandeau", (B["w"] + 0.5, B["d"] + 0.5, 0.5), (0, 0, 3.75), "bleuLabo"),
             tour("coupole", [(1.82, 4.0), (1.3, 5.0), (0.0, 5.45)], (0, 0.3, 0), mat="emissiveVitreBleue", seg=6, bouts=(False, False))]
    put(labo_, (bx, by, 0), rz)
    parts += labo_
    ob = merge("silhouette", parts)
    root = empty("silhouette", (0, 0, 0))
    ob.parent = root
    print(f"silhouette {tris(ob)} triangles")
    return root


# ------------------------------------------------------------------ rendus de contrôle

def apercu(dossier, vues):
    """rendu Workbench avec les couleurs de la palette (pour vérifier les volumes, pas la lumière du jeu)"""
    couleurs = dict(PALETTE)
    couleurs.update(dict(PALETTE_SALLES))
    couleurs.update(dict(PALETTE_PERSO))
    couleurs.update(dict(PALETTE_ARCHIPEL))
    inverse = {i: n for n, i in IDX.items()}
    lumineux = {"emissiveLanterne": "#ffb347", "emissiveVitre": "#ffe4ad", "emissiveVitreBleue": "#a9d4ee", "emissiveVitreBleueB": "#56688a",
                "verreLabo": "#bfe6f5", "emissiveEnseigneCyan": "#7cecff", "emissiveEnseigneOr": "#ffc861", "emissiveEnseigneRose": "#ff6fd2",
                "emissiveEnseigneVert": "#b4ff8a", "emissiveEnseigneBlanc": "#fff2d6", "emissiveEnseigneRouge": "#ff6a55", "emissiveEcran": "#cfe6ff"}

    def rgb(h):
        return tuple(((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (1, 3, 5)) + (1.0,)

    # la palette est lue par UV dans le jeu : ici, on colore chaque face (attribut de couleur)
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        me = ob.data
        if "apercu" in me.color_attributes:
            continue
        attr = me.color_attributes.new("apercu", "FLOAT_COLOR", "CORNER")
        uv = me.uv_layers.active.data if me.uv_layers.active else None
        for p in me.polygons:
            nom = me.materials[p.material_index].name if me.materials else "yani"
            if nom == "yani" and uv:
                c = rgb(couleurs.get(inverse.get(int(uv[p.loop_indices[0]].uv[0] * 128)), "#ff00ff"))
            else:
                c = rgb(lumineux.get(nom, "#ff00ff"))
            for li in p.loop_indices:
                attr.data[li].color = c
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "VERTEX"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.render.resolution_x, scene.render.resolution_y = 1100, 760
    scene.world = bpy.data.worlds.new("fond")
    scene.world.color = (0.55, 0.72, 0.85)
    cam = scene.camera
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        sol = box("sol", (90, 90, 0.02), (ILOT["centre"][0], -ILOT["centre"][1], -0.02), "vert")
        attr = sol.data.color_attributes.new("apercu", "FLOAT_COLOR", "CORNER")
        for d in attr.data:
            d.color = rgb("#7fae5a")
    for nom, pos, cible, focale in vues:
        cam.location = pos
        d = Vector(cible) - Vector(pos)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = focale
        scene.render.filepath = os.path.join(dossier, nom + ".png")
        bpy.ops.render.render(write_still=True)


def main():
    reset()
    write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
    racine = silhouette()
    export(os.path.join(ROOT, "static", "yani", "ilot-no-silhouette.glb"), [racine])
    reset()
    roots = [phare(), labo(), esplanade()]
    export(os.path.join(ROOT, "static", "yani", "ilot-no.glb"), roots)
    ecrire_lumieres("archipel")
    dossier = os.environ.get("APERCU")
    if dossier:
        P, B, E = ILOT["phare"], ILOT["labo"], ILOT["esplanade"]
        # avec le haut du labo, puis sans (ce qu'on voit quand on y entre)
        apercu(dossier, [
            ("ilot", (E["x"] + 34, -E["z"] + 30, 30), (E["x"] - 4, -E["z"], 3), 35),
            ("phare", (P["x"] + 13, -P["z"] + 20, 12), (P["x"], -P["z"], 7), 30),
            ("labo-dehors", (B["x"] + 17, -B["z"] - 8, 9), (B["x"], -B["z"], 2), 35),
        ])
        for o in bpy.data.objects:
            if o.name.startswith("haut") or "Haut" in o.name:
                o.hide_render = True
        apercu(dossier, [
            ("labo-dedans", (B["x"] + 12, -B["z"] - 7, 13), (B["x"], -B["z"], 0.8), 35),
            ("labo-dessus", (B["x"] + 0.5, -B["z"] - 0.5, 20), (B["x"], -B["z"], 0), 35),
        ])


main()
