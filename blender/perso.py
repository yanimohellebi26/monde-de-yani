"""
Le personnage (d'après concepts/02-perso.png) : figurine articulée, low-poly à facettes.

    blender -b --factory-startup --python blender/perso.py

Écrit static/yani/perso.glb. Chaque articulation est un pivot (nœud vide) placé au niveau
de l'articulation ; le jeu anime leurs rotations (pas d'os ni de poids).
Le personnage regarde -y dans Blender, donc +z dans le jeu. Hauteur ≈ 1,38 m.

perso
└ bassin
  ├ torse ─ tete, sac, epauleG ─ coudeG ─ mainG, epauleD ─ coudeD ─ mainD
  ├ hancheG ─ genouG ─ chevilleG (pied, patinG)
  └ hancheD ─ genouD ─ chevilleD (pied, patinD)
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib import ROOT, box, cyl, empty, export, merge, reset, sphere, torus, tris  # noqa: E402

R = random.Random(4)
PI = math.pi

# hauteurs des articulations (m)
Z_CHEVILLE, Z_GENOU, Z_HANCHE, Z_BASSIN = 0.09, 0.33, 0.57, 0.58
Z_TORSE, Z_EPAULE, Z_COU = 0.62, 0.92, 0.98
X_HANCHE, X_EPAULE = 0.085, 0.215

pivots = {}


def pivot(nom, parent, monde):
    """pivot à la position monde donnée, parenté sans inverse"""
    p = empty(nom, monde)
    if parent:
        pp = pivots[parent]
        p.parent = pp
        p.matrix_parent_inverse.identity()
        p.location = Vector(monde) - Vector(pp["monde"])
    p["monde"] = monde
    pivots[nom] = p
    return p


def segment(nom, piv, parts):
    """fusionne des pièces construites en coordonnées monde et les accroche au pivot"""
    ob = merge(nom, parts)
    w = Vector(pivots[piv]["monde"])
    ob.data.transform(Matrix.Translation(-w))
    ob.parent = pivots[piv]
    ob.matrix_parent_inverse.identity()
    ob.location = (0, 0, 0)
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


def main():
    reset()
    root = pivot("perso", None, (0, 0, 0))
    pivot("bassin", "perso", (0, 0, Z_BASSIN))
    pivot("torse", "bassin", (0, 0, Z_TORSE))
    pivot("tete", "torse", (0, 0, Z_COU))
    for s, c in ((-1, "G"), (1, "D")):
        # G = gauche du personnage. Il regarde -y : sa gauche est en +x
        x = -s
        pivot(f"epaule{c}", "torse", (x * X_EPAULE, 0, Z_EPAULE))
        pivot(f"coude{c}", f"epaule{c}", (x * (X_EPAULE + 0.02), 0, Z_EPAULE - 0.2))
        pivot(f"main{c}", f"coude{c}", (x * (X_EPAULE + 0.03), 0, Z_EPAULE - 0.38))
        pivot(f"hanche{c}", "bassin", (x * X_HANCHE, 0, Z_HANCHE))
        pivot(f"genou{c}", f"hanche{c}", (x * X_HANCHE, 0, Z_GENOU))
        pivot(f"cheville{c}", f"genou{c}", (x * X_HANCHE, 0, Z_CHEVILLE))

    # ---------------- bassin (taille du jogging)
    segment("bassinMesh", "bassin", [
        box("taille", (0.3, 0.2, 0.12), (0, 0, Z_BASSIN + 0.02), "jogging", bevel=0.03),
        box("ceinture", (0.31, 0.21, 0.04), (0, 0, Z_BASSIN + 0.07), "jogging", bevel=0.01),
        cyl("cordon", 0.008, 0.08, (-0.025, -0.11, Z_BASSIN + 0.02), "blanc", verts=4),
        cyl("cordon", 0.008, 0.07, (0.025, -0.11, Z_BASSIN + 0.025), "blanc", verts=4),
    ])

    # ---------------- torse (sweat à capuche)
    t = []
    t.append(box("sweat", (0.37, 0.24, 0.3), (0, 0, Z_TORSE + 0.17), "hoodie", bevel=0.06, seg=2))
    t.append(box("epaules", (0.42, 0.22, 0.1), (0, 0, Z_TORSE + 0.28), "hoodie", bevel=0.045, seg=2))
    t.append(box("ourlet", (0.36, 0.23, 0.06), (0, 0, Z_TORSE + 0.01), "bleuNuit", bevel=0.025))
    t.append(box("poche", (0.22, 0.03, 0.1), (0, -0.115, Z_TORSE + 0.08), "bleuNuit", bevel=0.015))
    t.append(sphere("capuche", 0.15, (0, 0.07, Z_COU - 0.02), "hoodie", subdiv=1, scale=(1.05, 0.75, 0.6), smooth=False))
    t.append(torus("col", 0.085, 0.03, (0, -0.01, Z_COU - 0.02), "hoodie", major=12, minor=5))
    for x in (-0.04, 0.04):
        t.append(cyl("cordon", 0.008, 0.12, (x, -0.125, Z_COU - 0.1), "blanc", verts=4))
        t.append(sphere("embout", 0.012, (x, -0.125, Z_COU - 0.165), "blanc", subdiv=1))
    t.append(cyl("cou", 0.05, 0.06, (0, 0, Z_COU - 0.01), "peau", verts=8))
    segment("torseMesh", "torse", t)

    # sac à dos (pivot torse, séparé pour pouvoir le balancer)
    pivot("sac", "torse", (0, 0.17, Z_TORSE + 0.2))
    segment("sacMesh", "sac", [
        box("sac", (0.25, 0.12, 0.29), (0, 0.18, Z_TORSE + 0.18), "hoodie", bevel=0.04, seg=2),
        box("pocheSac", (0.2, 0.05, 0.12), (0, 0.245, Z_TORSE + 0.1), "sac", bevel=0.02),
        box("rabat", (0.24, 0.13, 0.05), (0, 0.18, Z_TORSE + 0.33), "bleuNuit", bevel=0.02),
        box("sangle", (0.035, 0.03, 0.3), (-0.09, -0.12, Z_TORSE + 0.18), "bleuNuit"),
        box("sangle", (0.035, 0.03, 0.3), (0.09, -0.12, Z_TORSE + 0.18), "bleuNuit"),
        box("sangle", (0.035, 0.26, 0.03), (-0.09, 0.02, Z_TORSE + 0.33), "bleuNuit"),
        box("sangle", (0.035, 0.26, 0.03), (0.09, 0.02, Z_TORSE + 0.33), "bleuNuit"),
    ])

    # ---------------- tête
    hz = Z_COU + 0.215
    K = 1.16  # tête plus grosse, façon figurine
    h = []
    h.append(sphere("crane", 0.185 * K, (0, 0, hz), "peau", subdiv=2, scale=(1.0, 0.95, 1.05), smooth=False))
    h.append(sphere("machoire", 0.14 * K, (0, -0.03, hz - 0.085), "peau", subdiv=1, scale=(1.05, 0.9, 0.7), smooth=False))
    for s in (-1, 1):
        h.append(sphere("oreille", 0.05, (s * 0.212, 0.01, hz - 0.01), "peau", subdiv=1, scale=(0.6, 1, 1.2), smooth=False))
        h.append(sphere("oeil", 0.03, (s * 0.078, -0.192, hz + 0.0), "noir", subdiv=1, scale=(0.9, 0.5, 1.35)))
        h.append(sphere("reflet", 0.009, (s * 0.078 + 0.009, -0.207, hz + 0.016), "blanc", subdiv=1))
        h.append(box("sourcil", (0.068, 0.022, 0.018), (s * 0.082, -0.192, hz + 0.07), "cheveux", rot=(0, s * 0.12, 0)))
        h.append(sphere("joue", 0.034, (s * 0.125, -0.172, hz - 0.06), "saumon", subdiv=1, scale=(1, 0.4, 0.7)))
    h.append(sphere("nez", 0.025, (0, -0.217, hz - 0.035), "peau", subdiv=1, scale=(0.9, 0.8, 1.1)))
    # sourire : petits segments sur un arc
    for k in range(5):
        a = (k - 2) * 0.28
        h.append(box("bouche", (0.025, 0.012, 0.012), (math.sin(a) * 0.05, -0.197, hz - 0.095 + (1 - math.cos(a)) * 0.045), "brique", rot=(0, -a * 0.9, 0)))
    # cheveux bouclés : amas d'icosphères à facettes
    # répartition régulière (spirale de Fibonacci) sur le haut et l'arrière du crâne
    rr = 0.2
    n = 90
    for k in range(n):
        zf = 1 - (k + 0.5) / n * 1.6          # de 1 (sommet) à -0.6
        if zf < -0.6:
            continue
        ring = math.sqrt(max(0.0, 1 - zf * zf))
        u = k * 2.39996
        x, y, z = math.cos(u) * ring, math.sin(u) * ring, zf
        devant = y < 0
        if devant and z < 0.42:
            continue  # visage dégagé
        if abs(x) > 0.82 and z < 0.05 and y < 0.25:
            continue  # oreilles dégagées
        if z < -0.15 and y < 0.5:
            continue
        h.append(sphere("boucle", R.uniform(0.052, 0.07), (x * rr * 1.05, y * rr * 1.0 + 0.012, hz + 0.03 + z * rr * 1.02), "cheveux", subdiv=1, smooth=False))
    for k in range(7):
        h.append(sphere("frange", 0.052, (-0.12 + k * 0.04, -0.158, hz + 0.13 + (0.014 if k % 2 else 0)), "cheveux", subdiv=1, smooth=False))
    segment("teteMesh", "tete", h)

    # ---------------- bras
    for s, c in ((-1, "G"), (1, "D")):
        x = -s
        segment(f"bras{c}Mesh", f"epaule{c}", [
            sphere("epaule", 0.075, (x * X_EPAULE, 0, Z_EPAULE), "hoodie", subdiv=1, smooth=False),
            cyl("manche", 0.066, 0.21, (x * (X_EPAULE + 0.01), 0, Z_EPAULE - 0.1), "hoodie", r2=0.062, verts=8),
            # bande blanche sur l'extérieur de la manche : le balancement des bras se lit de loin
            box("bande", (0.012, 0.03, 0.2), (x * (X_EPAULE + 0.075), 0, Z_EPAULE - 0.1), "blanc"),
        ])
        segment(f"avantBras{c}Mesh", f"coude{c}", [
            sphere("coude", 0.062, (x * (X_EPAULE + 0.02), 0, Z_EPAULE - 0.2), "hoodie", subdiv=1, smooth=False),
            cyl("manche", 0.06, 0.15, (x * (X_EPAULE + 0.025), 0, Z_EPAULE - 0.27), "hoodie", r2=0.058, verts=8),
            box("bande", (0.012, 0.03, 0.15), (x * (X_EPAULE + 0.083), 0, Z_EPAULE - 0.27), "blanc"),
            cyl("poignet", 0.06, 0.04, (x * (X_EPAULE + 0.03), 0, Z_EPAULE - 0.35), "bleuNuit", verts=8),
        ])
        segment(f"main{c}Mesh", f"main{c}", [
            sphere("paume", 0.056, (x * (X_EPAULE + 0.03), 0, Z_EPAULE - 0.425), "peau", subdiv=2, scale=(0.8, 1.0, 1.1), smooth=False),
            sphere("pouce", 0.022, (x * (X_EPAULE + 0.01), -0.04, Z_EPAULE - 0.405), "peau", subdiv=1, scale=(1, 1, 1.5)),
        ])

    # ---------------- jambes, pieds, patins
    for s, c in ((-1, "G"), (1, "D")):
        x = -s * X_HANCHE
        segment(f"cuisse{c}Mesh", f"hanche{c}", [
            cyl("cuisse", 0.085, 0.25, (x, 0, (Z_HANCHE + Z_GENOU) / 2), "jogging", r2=0.074, verts=8),
            sphere("fesse", 0.085, (x, 0.01, Z_HANCHE - 0.01), "jogging", subdiv=1, smooth=False),
        ])
        segment(f"mollet{c}Mesh", f"genou{c}", [
            sphere("genou", 0.073, (x, 0, Z_GENOU), "jogging", subdiv=1, smooth=False),
            cyl("mollet", 0.072, 0.2, (x, 0, Z_GENOU - 0.11), "jogging", r2=0.062, verts=8),
            cyl("revers", 0.066, 0.05, (x, 0, Z_CHEVILLE + 0.03), "jogging", r2=0.062, verts=8),
            box("pli", (0.13, 0.13, 0.015), (x, 0, Z_CHEVILLE + 0.065), "gris", bevel=0.005),
        ])
        segment(f"pied{c}Mesh", f"cheville{c}", [
            box("basket", (0.125, 0.23, 0.08), (x, -0.035, 0.055), "baskets", bevel=0.035, seg=2),
            box("semelle", (0.135, 0.245, 0.03), (x, -0.035, 0.015), "pierre", bevel=0.01),
            box("languette", (0.07, 0.06, 0.05), (x, -0.075, 0.1), "baskets", bevel=0.015),
            box("lacet", (0.07, 0.012, 0.01), (x, -0.07, 0.096), "gris"),
            box("lacet", (0.07, 0.012, 0.01), (x, -0.1, 0.09), "gris"),
            box("talon", (0.12, 0.03, 0.04), (x, 0.075, 0.06), "bleuNuit", bevel=0.01),
        ])
        # patins à roulettes (cachés hors mode patins)
        pv = pivot(f"patin{c}", f"cheville{c}", (x, -0.035, 0.0))
        parts = [box("platine", (0.1, 0.25, 0.025), (x, -0.035, -0.012), "metal", bevel=0.008)]
        for y in (-0.13, -0.045, 0.03, 0.105):
            parts.append(cyl("roue", 0.032, 0.05, (x, y, -0.045), "jaune" if c == "G" else "rose", axis="X", verts=10))
        parts.append(box("frein", (0.05, 0.05, 0.04), (x, -0.165, -0.035), "rouge", bevel=0.01))
        segment(f"patin{c}Mesh", f"patin{c}", parts)
        # le personnage se soulève de 7,7 cm en patins : le jeu le gère

    total = sum(tris(o) for o in bpy.data.objects if o.type == "MESH")
    print("personnage", total, "triangles")
    for o in bpy.data.objects:
        if "monde" in o.keys():
            del o["monde"]
    export(os.path.join(ROOT, "static", "yani", "perso.glb"), [root])


main()
