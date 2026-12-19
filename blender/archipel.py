"""
L'îlot du phare (îlot nord-ouest de l'archipel) : le phare, le pavillon « labo IA » et le décor de l'îlot.

    python3 scripts/terrain.py          # écrit d'abord blender/genere.json
    blender -b --factory-startup --python blender/archipel.py
    ./scripts/compresser-yani.sh

Écrit deux modèles, chargés par sources/yani/Archipel.js :
- static/yani/ilot-no-silhouette.glb : la silhouette légère (phare et labo en quelques volumes, sans collision),
  affichée dès le démarrage ;
- static/yani/ilot-no.glb : le modèle complet (zones phare, labo, esplanade), chargé à l'approche du pont.

Les positions viennent de blender/layout.json, clé archipel (îlot « no »). Les zones ont la même forme que
celles de blender/decor.py : un maillage physique fixe avec ses boîtes de collision, un maillage visuel, des
repères. En plus : « haut » (murs au-dessus de 1,2 m, toit, coupole), que le jeu efface quand on est dans le
labo, comme le toit des autres bâtiments.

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
from mathutils import Vector  # noqa: E402

from formes import lisser, tour, tuyau  # noqa: E402
from lib import (LUMINEUX, ROOT, IDX, PALETTE, PALETTE_SALLES, PALETTE_PERSO, PALETTE_ARCHIPEL, box, collider, cyl,  # noqa: E402
                 ecrire_lumieres, empty, export, gable, glow, langues, lumiere, material, merge, put, reset, sphere,
                 texte2, torus, tris, tube, write_palette)

LAYOUT = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
ILOT = next(i for i in LAYOUT["archipel"]["ilots"] if i["id"] == "no")
R = random.Random(19)
CUT = 1.2     # hauteur des murs bas du labo (ce qui reste quand le toit s'efface), comme dans blender/batiments.py


class Zone:
    """une racine du modèle (même forme que dans blender/decor.py), avec en plus les pièces hautes"""

    def __init__(self, nom, gx, gz):
        self.nom, self.gx, self.gz = nom, gx, gz
        self.dur, self.deco, self.haut, self.cols, self.tubes, self.points = [], [], [], [], [], []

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


def rocher(nom, taille, loc, col):
    o = sphere(nom, 1.0, (0, 0, 0), col, subdiv=1, smooth=False,
               scale=(taille * R.uniform(1.0, 1.5), taille * R.uniform(0.8, 1.2), taille * R.uniform(0.55, 0.85)))
    for v in o.data.vertices:
        v.co.x *= R.uniform(0.82, 1.12)
        v.co.y *= R.uniform(0.82, 1.12)
        v.co.z *= R.uniform(0.85, 1.1)
    o.location = loc
    o.rotation_euler = (R.uniform(-0.15, 0.15), R.uniform(-0.15, 0.15), R.uniform(0, math.tau))
    return o


def plaque(nom, fr, en, loc, rz=0.0, larg=1.7):
    """cartel incliné au pied d'un poste : plaque bleu nuit, texte clair dans les deux langues"""
    p = [box(nom + "Pied", (0.08, 0.08, 0.62), (0, 0.06, 0.31), "metal"),
         box(nom, (larg, 0.05, 0.3), (0, 0, 0.72), "bleuNuit", bevel=0.01, rot=(math.radians(-28), 0, 0))]
    p += texte2(nom + "Texte", fr, en, 0.125, (0, -0.045, 0.705), rot=(math.radians(62), 0, 0), mat=LUMINEUX["blanc"], depth=0.0)
    return put(p, loc, rz)


# ------------------------------------------------------------------ le phare

H_FUT = 11.0      # hauteur de la galerie
R_BAS, R_HAUT = 2.3, 1.55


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
    # encorbellement sous la galerie, galerie, garde-corps
    zg = H_FUT
    dur.append(tour("encorbellement", [(rayon_fut(zg - 0.9), zg - 0.9), (1.75, zg - 0.45), (2.3, zg - 0.12), (2.3, zg)],
                    col="blanc", seg=18, bouts=(False, True), lisse=40))
    deco.append(cyl("galerie", 2.34, 0.1, (0, 0, zg + 0.05), "pierreFonce", verts=18))
    for zz, rr in ((zg + 1.0, 0.045), (zg + 0.55, 0.03)):
        deco.append(torus("lisse", 2.2, rr, (0, 0, zz), "noir", major=18, minor=5))
    for k in range(12):
        a = k * math.tau / 12
        deco.append(cyl("barreau", 0.035, 0.95, (math.cos(a) * 2.2, math.sin(a) * 2.2, zg + 0.52), "noir", verts=5))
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
    deco.append(box("porte", (1.0, 0.12, 1.95), (0, yp - 0.2, 1.42), "boisFonce", bevel=0.02))
    deco.append(box("poignee", (0.06, 0.06, 0.16), (0.32, yp - 0.28, 1.4), "or"))
    dur.append(box("marche", (1.7, 0.7, 0.2), (0, yp - 0.55, 0.3), "pierreFonce", bevel=0.03))
    deco.append(glow("lampePorte", (0.3, 0.12, 0.22), (0, yp - 0.26, 2.9), "emissiveLanterne"))
    for zf in (4.3, 7.0, 9.3):
        for a in (-math.pi / 2, 0.25):      # face à la porte, et sur le flanc
            r = rayon_fut(zf) - 0.03
            x, y = math.cos(a) * r, math.sin(a) * r
            deco.append(box("fenetreCadre", (0.62, 0.2, 0.92), (x, y, zf), "pierre", rot=(0, 0, a + math.pi / 2)))
            deco.append(box("fenetre", (0.42, 0.24, 0.7), (x, y, zf), mat="emissiveVitre", rot=(0, 0, a + math.pi / 2)))

    # maison du gardien, accolée au flanc droit : mur blanc, toit rouge, une fenêtre
    mx, my = 3.25, 0.4
    dur.append(box("maison", (3.0, 2.6, 2.1), (mx, my, 1.15), "blanc", bevel=0.03))
    dur.append(box("maisonSocle", (3.1, 2.7, 0.3), (mx, my, 0.2), "pierreFonce"))
    deco.append(gable("maisonToit", 2.6, 3.0, 1.0, (mx, my, 2.2), "phareRouge", overhang=0.18, rot=(0, 0, math.pi / 2)))
    deco.append(box("maisonFenetreCadre", (0.86, 0.12, 0.86), (mx + 0.2, my - 1.3, 1.35), "pierre"))
    deco.append(box("maisonFenetre", (0.66, 0.16, 0.66), (mx + 0.2, my - 1.3, 1.35), mat="emissiveVitre"))
    deco.append(box("cheminee", (0.4, 0.4, 0.9), (mx + 0.8, my + 0.5, 2.9), "brique"))

    put(dur + deco, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    Z.tubes.append((R_BAS + 0.12, H_FUT + 4, (0, 0, (H_FUT + 4) / 2)))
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


def labo():
    B = ILOT["labo"]
    Z = Zone("labo", B["x"], B["z"])
    W, D, ep, H = B["w"], B["d"], 0.3, 3.3
    rz = -math.radians(B["angle"])          # la porte (-y avant rotation) regarde à l'opposé de « angle »
    dur, deco, haut = [], [], []
    hx, hy = W / 2, D / 2
    porte = 2.0                             # largeur du passage

    # ---- sol : dalle claire, parquet en lames de trois teintes
    dur.append(box("dalle", (W + 0.5, D + 0.5, 0.16), (0, 0, 0.04), "betonLaboOmbre", bevel=0.03))
    lames = 10
    for k in range(lames):
        y = -hy + ep + (k + 0.5) * (D - 2 * ep) / lames
        dur.append(box("lame", (W - 2 * ep, (D - 2 * ep) / lames - 0.02, 0.03), (0, y, 0.125), ("parquetMiel", "parquetMiel2", "parquetMiel3")[k % 3]))

    # ---- murs bas (ce qui reste quand le haut s'efface) : béton blanc, angles arrondis
    def mur(liste, x, y, lx, ly, z0, z1, col="betonLabo"):
        liste.append(box("mur", (lx, ly, z1 - z0), (x, y, (z0 + z1) / 2), col))

    cote = (W - porte) / 2 - 0.35
    for z0, z1, liste in ((0.1, CUT, dur), (CUT, H, haut)):
        for sx in (-1, 1):
            mur(liste, sx * (porte / 2 + cote / 2), -hy + ep / 2, cote, ep, z0, z1)       # façade, de part et d'autre de la porte
            mur(liste, sx * (hx - ep / 2), 0, ep, D - 1.0, z0, z1)                        # pignons
            for sy in (-1, 1):                                                            # angles arrondis
                liste.append(cyl("angle", 0.5, z1 - z0, (sx * (hx - 0.5), sy * (hy - 0.5), (z0 + z1) / 2), "betonLabo", verts=12))
        mur(liste, 0, hy - ep / 2, W - 1.0, ep, z0, z1)                                   # fond
    # le dessus des murs bas, coupé net : une lisse bleue
    for sx in (-1, 1):
        dur.append(box("lisse", (cote, ep + 0.04, 0.05), (sx * (porte / 2 + cote / 2), -hy + ep / 2, CUT + 0.02), "bleuLabo"))
        dur.append(box("lisse", (ep + 0.04, D - 1.0, 0.05), (sx * (hx - ep / 2), 0, CUT + 0.02), "bleuLabo"))
    dur.append(box("lisse", (W - 1.0, ep + 0.04, 0.05), (0, hy - ep / 2, CUT + 0.02), "bleuLabo"))
    # tasseaux de chêne sur la façade et les pignons, en deux hauteurs (bas, haut)
    for z0, z1, liste in ((0.3, CUT - 0.06, deco), (CUT + 0.06, H - 0.45, haut)):
        for sx in (-1, 1):
            for k in range(6):
                x = sx * (porte / 2 + 0.55 + k * 0.42)
                if k in (2, 3) and z0 > CUT:
                    continue                     # la place de la fenêtre, à l'étage
                liste.append(box("tasseau", (0.16, 0.07, z1 - z0), (x, -hy - 0.035, (z0 + z1) / 2), "chene" if k % 2 else "cheneFonce"))
            for k in range(7):
                y = -hy + 1.2 + k * 0.42
                liste.append(box("tasseau", (0.07, 0.16, z1 - z0), (sx * (hx + 0.035), y, (z0 + z1) / 2), "chene" if k % 2 else "cheneFonce"))
    # montants de la porte, avec une lampe chacun
    for sx in (-1, 1):
        dur.append(box("jambage", (0.34, ep + 0.1, CUT + 0.25), (sx * (porte / 2 + 0.17), -hy + ep / 2, (CUT + 0.35) / 2), "bleuLabo", bevel=0.02))
        deco.append(glow("lampe", (0.2, 0.14, 0.3), (sx * (porte / 2 + 0.17), -hy - 0.1, 1.05), "emissiveLanterne"))
    dur.append(box("seuil", (porte + 0.9, 0.9, 0.1), (0, -hy - 0.3, 0.07), "pierre", bevel=0.02))

    # ---- haut : linteau et auvent de la porte, fenêtres, bandeau bleu, toit, coupole, antenne, enseigne
    haut.append(box("linteau", (porte + 0.7, ep + 0.06, H - 2.35), (0, -hy + ep / 2, (H + 2.35) / 2), "betonLabo"))
    haut.append(box("auvent", (porte + 1.3, 1.0, 0.12), (0, -hy - 0.45, 2.4), "bleuLabo", bevel=0.03))
    for sx in (-1, 1):
        x = sx * (porte / 2 + 0.55 + 2.5 * 0.42)
        haut.append(box("fenetreCadre", (0.96, 0.1, 1.3), (x, -hy - 0.03, 2.1), "bleuLabo"))
        haut.append(box("fenetre", (0.8, 0.06, 1.14), (x, -hy + 0.06, 2.1), mat="emissiveVitreBleue"))
        haut.append(box("fenetreCadre", (0.1, 2.3, 1.2), (sx * (hx + 0.02), 1.6, 2.2), "bleuLabo"))
        haut.append(box("fenetre", (0.06, 2.1, 1.02), (sx * (hx - 0.07), 1.6, 2.2), mat="emissiveVitreBleue" if sx > 0 else "emissiveVitreBleueB"))
    haut.append(box("bandeau", (W + 0.1, D + 0.1, 0.3), (0, 0, H - 0.12), "bleuLabo", bevel=0.04))
    haut.append(box("toit", (W + 0.36, D + 0.36, 0.22), (0, 0, H + 0.12), "betonLabo", bevel=0.05))
    zt = H + 0.23
    # coupole vitrée : un dôme à facettes, ses arcs bleus
    haut.append(cyl("coupoleSocle", 2.0, 0.22, (0, 0.3, zt + 0.1), "bleuLabo", verts=12))
    haut.append(tour("coupole", [(1.82, zt + 0.2), (1.62, zt + 0.82), (1.1, zt + 1.36), (0.0, zt + 1.62)], (0, 0.3, 0),
                     mat="emissiveVitreBleue", seg=12, bouts=(False, False)))
    for k in range(6):
        a = k * math.tau / 6
        pts = [(math.cos(a) * r, 0.3 + math.sin(a) * r, z) for r, z in ((1.84, zt + 0.2), (1.64, zt + 0.83), (1.11, zt + 1.38), (0.0, zt + 1.65))]
        haut.append(tuyau("arc", pts, 0.035, col="bleuLabo", seg=4))
    # blocs techniques et antenne parabolique
    haut.append(box("bloc", (1.5, 1.0, 0.5), (-3.2, -2.3, zt + 0.25), "bleuPierre", bevel=0.04))
    haut.append(box("grille", (1.1, 0.7, 0.05), (-3.2, -2.3, zt + 0.52), "gris"))
    haut.append(box("bloc", (1.2, 0.9, 0.42), (-3.4, 2.5, zt + 0.21), "bleuLabo", bevel=0.04))
    ax, ay = 3.5, 2.4
    haut.append(cyl("antennePied", 0.3, 0.35, (ax, ay, zt + 0.17), "gris", verts=8, r2=0.2))
    haut.append(cyl("antenneMat", 0.07, 0.9, (ax, ay, zt + 0.75), "metal", verts=6))
    parabole = tour("parabole", [(0.0, 0.0), (0.5, 0.07), (0.95, 0.3)], (ax, ay, zt + 1.3), col="blanc", seg=12, bouts=(False, False), lisse=50)
    parabole.rotation_euler = (math.radians(52), 0, math.radians(-35))
    solid = parabole.modifiers.new("ep", "SOLIDIFY")
    solid.thickness = 0.04
    haut.append(parabole)
    # enseigne au-dessus de la porte
    haut.append(box("enseigne", (2.9, 0.1, 0.72), (0, -hy - 0.98, 2.86), "bleuNuit", bevel=0.03))
    haut += texte2("enseigneTexte", "LABO IA", "AI LAB", 0.46, (0, -hy - 1.05, 2.86), mat=LUMINEUX["cyan"], depth=0.05)
    haut.append(box("enseignePatte", (0.1, 0.5, 0.1), (-1.2, -hy - 0.7, 2.5), "bleuLabo"))
    haut.append(box("enseignePatte", (0.1, 0.5, 0.1), (1.2, -hy - 0.7, 2.5), "bleuLabo"))

    # ---- poste 1, au centre : l'hologramme de graphe (graphes et explicabilité)
    g = (0.0, 0.5)
    dur.append(cyl("holoSocle", 0.95, 0.34, (*g, 0.3), "betonLaboOmbre", verts=16, r2=0.86))
    dur.append(torus("holoAnneau", 0.88, 0.05, (*g, 0.48), "bleuLabo", major=16, minor=5))
    deco.append(cyl("holoPlateau", 0.74, 0.03, (*g, 0.49), mat=LUMINEUX["cyan"], verts=16))
    deco += graphe_holo(g)
    Z.tubes.append((0.95, 1.1, (*tourne(*g, rz), 0.55)))
    deco += plaque("cartelGraphe", "Graphes · explicabilité", "Graphs · explainability", (g[0], g[1] - 1.25, 0))
    Z.points.append(("ExpoGraphe", (*tourne(g[0], g[1] - 1.7, rz), 1.0)))

    # ---- poste 2, au fond à gauche : le petit hémicycle, douze agents de sept couleurs
    hc = (-2.55, 2.1)
    couleurs = [LUMINEUX[c] for c in ("cyan", "or", "rose", "vert", "blanc", "rouge", "ecran")]
    k_agent = 0
    for rang, (r0, r1, hh, nb) in enumerate(((0.95, 1.4, 0.34, 5), (1.5, 1.95, 0.6, 7))):
        seg = 9
        for i in range(seg):
            a0 = math.radians(-20 + 220 * i / seg)
            a1 = math.radians(-20 + 220 * (i + 1) / seg)
            am = (a0 + a1) / 2
            rm = (r0 + r1) / 2
            dur.append(box("gradin", (r1 - r0, 2 * rm * math.tan((a1 - a0) / 2) + 0.02, hh), (hc[0] + math.cos(am) * rm, hc[1] + math.sin(am) * rm, 0.14 + hh / 2),
                           "chene" if rang else "cheneFonce", rot=(0, 0, am)))
        for i in range(nb):
            a = math.radians(-8 + 196 * i / (nb - 1))
            rm = (r0 + r1) / 2
            x, y = hc[0] + math.cos(a) * rm, hc[1] + math.sin(a) * rm
            deco.append(cyl("tige", 0.02, 0.26, (x, y, 0.14 + hh + 0.13), "metal", verts=5))
            deco.append(sphere("agent", 0.1, (x, y, 0.14 + hh + 0.33), mat=couleurs[k_agent % 7], subdiv=1))
            k_agent += 1
    dur.append(cyl("pupitre", 0.22, 0.75, (hc[0] + 0.1, hc[1] + 0.25, 0.5), "bleuLabo", verts=8, r2=0.16))
    deco.append(box("pupitreTablette", (0.5, 0.36, 0.04), (hc[0] + 0.1, hc[1] + 0.25, 0.9), "betonLabo"))
    Z.solide((3.9, 2.3, 0.9), (*tourne(hc[0], hc[1] + 0.7, rz), 0.5), rz)
    deco += plaque("cartelHemicycle", "Agents LLM · Hémicycle 12", "LLM agents · Hémicycle 12", (hc[0] - 0.2, hc[1] - 1.75, 0), larg=1.9)
    Z.points.append(("ExpoHemicycle", (*tourne(hc[0] - 0.2, hc[1] - 2.2, rz), 1.0)))

    # ---- poste 3, au fond à droite : le cylindre du nuage de points (segmentation de nuages 3D)
    n_ = (3.25, 2.25)
    dur.append(cyl("nuageSocle", 0.82, 0.5, (*n_, 0.38), "betonLaboOmbre", verts=14))
    dur.append(cyl("nuageAnneau", 0.86, 0.08, (*n_, 0.65), "bleuLabo", verts=14))
    deco.append(cyl("nuagePlateau", 0.7, 0.03, (*n_, 0.69), mat=LUMINEUX["ecran"], verts=14))
    deco += maison_points(n_, 0.75)
    deco.append(cyl("nuageVerre", 0.74, 1.5, (*n_, 1.45), mat="verreLabo", verts=14, caps=False))
    deco.append(cyl("nuageChapeau", 0.84, 0.16, (*n_, 2.28), "betonLaboOmbre", verts=14))
    Z.tubes.append((0.86, 2.3, (*tourne(*n_, rz), 1.2)))
    deco += plaque("cartelNuage", "Nuages de points 3D · PointNet++", "3D point clouds · PointNet++", (n_[0] - 0.35, n_[1] - 1.35, 0), larg=2.3)
    Z.points.append(("ExpoNuage", (*tourne(n_[0] - 0.35, n_[1] - 1.8, rz), 1.0)))

    # ---- poste 4, à droite de l'entrée : le bureau, ses écrans, les baies de serveurs et les classeurs (RAG)
    b = (3.3, -1.75)
    dur.append(box("bureau", (0.9, 2.2, 0.07), (b[0] + 0.55, b[1], 0.86), "betonLabo", bevel=0.02))
    for sy in (-1, 1):
        dur.append(box("bureauPied", (0.8, 0.07, 0.74), (b[0] + 0.55, b[1] + sy * 1.0, 0.5), "bleuLabo"))
    for sy in (-0.5, 0.5):
        deco.append(box("ecranPied", (0.08, 0.08, 0.22), (b[0] + 0.78, b[1] + sy, 1.0), "sombre"))
        deco.append(box("ecran", (0.05, 0.82, 0.5), (b[0] + 0.76, b[1] + sy, 1.33), "sombre", rot=(0, 0, -sy * 0.2)))
        deco.append(box("ecranImage", (0.02, 0.74, 0.42), (b[0] + 0.725, b[1] + sy - 0.007 * sy, 1.33), mat=LUMINEUX["ecran"], rot=(0, 0, -sy * 0.2)))
    deco.append(box("clavier", (0.2, 0.6, 0.03), (b[0] + 0.38, b[1], 0.91), "gris"))
    deco.append(box("siege", (0.55, 0.55, 0.12), (b[0] - 0.25, b[1], 0.55), "bleuLabo", bevel=0.04))
    deco.append(box("siegeDos", (0.1, 0.55, 0.6), (b[0] - 0.52, b[1], 0.9), "bleuLabo", bevel=0.04))
    deco.append(cyl("siegePied", 0.05, 0.4, (b[0] - 0.25, b[1], 0.32), "metal", verts=6))
    Z.solide((1.0, 2.3, 1.0), (*tourne(b[0] + 0.55, b[1], rz), 0.55), rz)
    # deux baies de serveurs contre le fond, entre l'hémicycle et le cylindre
    for k in range(2):
        x = 0.35 + k * 0.85
        dur.append(box("baie", (0.78, 0.7, 2.0), (x, hy - ep - 0.38, 1.14), "serveur", bevel=0.03))
        for j in range(7):
            deco.append(box("tiroir", (0.66, 0.03, 0.2), (x, hy - ep - 0.745, 0.36 + j * 0.26), "sombre"))
            deco.append(box("voyant", (0.05, 0.03, 0.05), (x - 0.24, hy - ep - 0.765, 0.36 + j * 0.26), mat=LUMINEUX["vert" if (j + k) % 3 else "cyan"]))
            deco.append(box("voyant", (0.05, 0.03, 0.05), (x - 0.14, hy - ep - 0.765, 0.36 + j * 0.26), mat=LUMINEUX["cyan" if (j + k) % 2 else "or"]))
    Z.solide((1.7, 0.8, 2.1), (*tourne(0.78, hy - ep - 0.38, rz), 1.15), rz)
    # classeurs de documents sur une étagère basse, à gauche de l'entrée
    e = (-3.6, -2.9)
    dur.append(box("etagere", (1.9, 0.45, 0.85), (e[0], e[1], 0.55), "chene", bevel=0.02))
    for k in range(9):
        deco.append(box("classeur", (0.15, 0.3, 0.34 + 0.05 * (k % 3)), (e[0] - 0.72 + k * 0.18, e[1], 1.14 + 0.025 * (k % 3)),
                        ("bleuLabo", "betonLaboOmbre", "phareBleu", "or", "menthe")[k % 5]))
    Z.solide((1.9, 0.5, 1.2), (*tourne(e[0], e[1], rz), 0.6), rz)
    deco += plaque("cartelRag", "RAG · assistant de cours", "RAG · course assistant", (b[0] - 1.25, b[1] + 0.2, 0), rz=-math.pi / 2, larg=1.8)
    Z.points.append(("ExpoRag", (*tourne(b[0] - 1.7, b[1] + 0.2, rz), 1.0)))
    # une plante dans l'angle
    pl = (-4.1, -0.6)
    deco.append(cyl("pot", 0.26, 0.42, (*pl, 0.35), "betonLaboOmbre", verts=8, r2=0.32))
    for k in range(5):
        a = k * math.tau / 5
        deco.append(cyl("feuille", 0.14, 0.75, (pl[0] + math.cos(a) * 0.14, pl[1] + math.sin(a) * 0.14, 0.92), "feuille", verts=5, r2=0.0,
                        rot=(math.cos(a) * 0.35, math.sin(a) * 0.35, 0)))

    put(dur + deco + haut, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    Z.haut += haut
    # collisions des murs : toute la hauteur, de part et d'autre de la porte
    for sx in (-1, 1):
        Z.solide((cote + 0.9, ep, H), (*tourne(sx * (porte / 2 + (cote + 0.9) / 2), -hy + ep / 2, rz), H / 2), rz)
        Z.solide((ep, D, H), (*tourne(sx * (hx - ep / 2), 0, rz), H / 2), rz)
    Z.solide((W, ep, H), (*tourne(0, hy - ep / 2, rz), H / 2), rz)
    Z.solide((W + 0.5, D + 0.5, 0.2), (0, 0, 0.02), rz)
    for x, y, c, r_, f in ((g[0], g[1], "cyan", 4.2, 0.9), (hc[0], hc[1], "or", 3.4, 0.6), (n_[0], n_[1], "ecran", 3.2, 0.7),
                           (b[0], b[1], "ecran", 3.0, 0.6), (0, -hy - 1.2, "chaud", 4.5, 0.9)):
        Z.lum(*tourne(x, y, rz), c, r_, f)
    Z.points.append(("Centre", (0, 0, 0)))
    return Z.build(13)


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
    # quatre lanternes dorées sur le pourtour
    for deg in (40, 140, 220, 320):
        a = math.radians(deg)
        x, y = math.cos(a) * (r - 0.75), math.sin(a) * (r - 0.75)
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
        planche = [box("planche", (1.75, 0.07, 0.34), (0, 0, 0), col, bevel=0.02)]
        planche += texte2("plancheTexte", fr, en, 0.2, (0, -0.045, 0), mat=LUMINEUX["blanc"], depth=0.0)
        put(planche, (px, py, z), rz)
        Z.dur += planche
    # bacs de lavande de part et d'autre du chemin du labo
    for s in (-1, 1):
        d = r + 1.9
        x, y = math.cos(al) * d - math.sin(al) * s * 1.9, math.sin(al) * d + math.cos(al) * s * 1.9
        bac = [box("bac", (1.5, 0.6, 0.42), (0, 0, 0.21), "cheneFonce", bevel=0.02), box("terre", (1.36, 0.46, 0.05), (0, 0, 0.43), "ecorce")]
        for k in range(5):
            bac.append(cyl("lavande", 0.12, 0.5, (-0.52 + k * 0.26, R.uniform(-0.08, 0.08), 0.66), "lavandeIlot" if k % 2 else "lavande", verts=5, r2=0.03))
        put(bac, (x, y, 0), al)
        Z.dur += bac
        Z.solide((1.5, 0.6, 0.6), (x, y, 0.3), al)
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
    parts.append(cyl("galerie", 2.3, 0.2, (px, py, H_FUT + 0.05), "pierreFonce", verts=8))
    parts.append(cyl("verre", 1.25, 2.2, (px, py, H_FUT + 1.25), mat="emissiveLanterne", verts=8, caps=False))
    parts.append(cyl("toit", 1.62, 1.55, (px, py, H_FUT + 3.2), "phareRouge", verts=8, r2=0.0, caps=False))
    bx, by = B["x"], -B["z"]
    rz = -math.radians(B["angle"])
    labo_ = [box("labo", (B["w"], B["d"], 3.3), (0, 0, 1.7), "betonLabo"),
             box("laboBandeau", (B["w"] + 0.3, B["d"] + 0.3, 0.4), (0, 0, 3.4), "bleuLabo"),
             tour("coupole", [(1.82, 3.6), (1.3, 4.7), (0.0, 5.2)], (0, 0.3, 0), mat="emissiveVitreBleue", seg=6, bouts=(False, False))]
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
