"""
Le personnage, à l'image de Yani (revues-monde-de-yani/correctifs/PERSONNAGE-YANI.md) : figurine articulée
à facettes, tête à peu près au quart de la hauteur, cheveux courts sur les côtés et bouclés dessus, fine
moustache et bouc. Deux tenues sur le même squelette : le sweat bleu roi (tenue 1, par défaut) et le polo
crème (tenue 2). Chaque maillage de vêtement porte la propriété « tenue » ; le jeu montre ceux de la tenue
choisie (sources/yani/Pieton.js).

    blender -b --factory-startup --python blender/perso.py

Écrit static/yani/perso.glb. Chaque articulation est un pivot (nœud vide) placé au niveau
de l'articulation ; le jeu anime leurs rotations (pas d'os ni de poids).
Le personnage regarde -y dans Blender, donc +z dans le jeu. Hauteur ≈ 1,36 m.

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

from formes import balle, lisser, tour, tuyau  # noqa: E402
from lib import ROOT, box, cyl, empty, export, merge, reset, sphere, torus, tris, write_palette  # noqa: E402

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


def segment(nom, piv, parts, angle=0, tenue=None):
    """fusionne des pièces construites en coordonnées monde et les accroche au pivot. angle = 0 : facettes
    franches (le style du personnage) ; sinon ombrage lisse, arêtes vives au-delà de « angle » degrés.
    tenue : numéro de la tenue à laquelle appartient ce maillage (propriété lue par le jeu)"""
    ob = merge(nom, parts)
    w = Vector(pivots[piv]["monde"])
    ob.data.transform(Matrix.Translation(-w))
    ob.parent = pivots[piv]
    ob.matrix_parent_inverse.identity()
    ob.location = (0, 0, 0)
    if angle:
        lisser(ob, angle)
    else:
        for p in ob.data.polygons:
            p.use_smooth = False
    if tenue:
        ob["tenue"] = tenue
    return ob


def arche(x, y, demi, bas, haut, rayon, n=3):
    """ligne en U renversé dans le plan y : monte d'un côté, passe par-dessus, redescend (bride de patin)"""
    pts = [(x - demi, y, bas)]
    for k in range(n + 1):
        a = math.pi - k * (math.pi / 2) / n
        pts.append((x - demi + rayon + math.cos(a) * rayon, y, haut - rayon + math.sin(a) * rayon))
    for k in range(n + 1):
        a = math.pi / 2 - k * (math.pi / 2) / n
        pts.append((x + demi - rayon + math.cos(a) * rayon, y, haut - rayon + math.sin(a) * rayon))
    pts.append((x + demi, y, bas))
    return pts


PEAU = "peauYani"
SEG = 8          # côtés des membres : des facettes nettes

# ------------------------------------------------------------------ tête (commune aux deux tenues)

HZ = Z_COU + 0.178          # centre du crâne
RT = 0.128                  # rayon du crâne


def visage(x, dz):
    """y de la surface du crâne en (x, HZ + dz)"""
    return -0.95 * math.sqrt(max(RT * RT - x * x - (dz / 1.08) ** 2, 0.0))


def tete():
    hz = HZ
    h = [sphere("crane", RT, (0, 0, hz), PEAU, subdiv=2, scale=(1.0, 0.95, 1.08), smooth=False),
         sphere("machoire", RT * 0.8, (0, -0.018, hz - 0.062), PEAU, subdiv=2, scale=(1.02, 0.9, 0.78), smooth=False),
         cyl("cou", 0.045, 0.1, (0, 0.004, Z_COU), PEAU, verts=8)]
    for s in (-1, 1):
        # oreilles visibles, un peu décollées
        o = sphere("oreille", 0.031, (s * (RT + 0.003), 0.008, hz - 0.012), PEAU, subdiv=1, scale=(0.45, 0.85, 1.15), smooth=False)
        o.rotation_euler = (0, 0, -s * 0.4)
        h.append(o)
        # yeux marron foncé, un point de lumière
        ye = visage(0.047, 0.004)
        # un peu de blanc autour de l'iris : le regard se lit de loin
        h.append(sphere("blancOeil", 0.024, (s * 0.047, ye + 0.003, hz + 0.004), "blanc", subdiv=2, scale=(1.0, 0.4, 1.15)))
        h.append(sphere("oeil", 0.0175, (s * 0.047, ye - 0.001, hz + 0.004), "oeilBrun", subdiv=2, scale=(0.92, 0.5, 1.3)))
        h.append(sphere("reflet", 0.006, (s * 0.047 + 0.006, ye - 0.011, hz + 0.014), "blanc", subdiv=1))
        # sourcils épais et foncés
        h.append(box("sourcil", (0.052, 0.016, 0.017), (s * 0.05, visage(0.05, 0.047) - 0.004, hz + 0.047), "cheveux", rot=(0, s * 0.14, s * -0.3)))
        # fine moustache : deux traits qui descendent vers les coins de la bouche
        h.append(box("moustache", (0.034, 0.011, 0.011), (s * 0.018, visage(0.018, -0.052) - 0.006, hz - 0.052), "cheveux", rot=(0, s * 0.3, s * -0.2)))
    # nez droit : une arête qui s'avance vers le bas
    nez = tour("nez", [(0.018, -0.03), (0.007, 0.03)], (0, visage(0, -0.018) - 0.004, hz - 0.018), PEAU, seg=4, phase=math.pi / 4)
    nez.rotation_euler = (0.32, 0, 0)
    h.append(nez)
    # léger sourire
    bouche = []
    for k in range(7):
        a = (k - 3) * 0.2
        xb = math.sin(a) * 0.04
        bouche.append((xb, visage(xb, -0.072) - 0.002, hz - 0.074 + (1 - math.cos(a)) * 0.035))
    h.append(tuyau("bouche", bouche, [0.003] + [0.0055] * 5 + [0.003], "levre", seg=4))
    # petit bouc sur le menton, relié à la lèvre par une mouche ; pas de barbe sur les joues
    h.append(sphere("bouc", 0.026, (0, -0.094, hz - 0.118), "cheveux", subdiv=1, scale=(1.15, 0.62, 0.9), smooth=False))
    h.append(box("mouche", (0.014, 0.01, 0.022), (0, -0.108, hz - 0.092), "cheveux"))
    # cheveux : courts sur les côtés et la nuque (une calotte près du crâne), volumineux et bouclés dessus
    h.append(sphere("calotte", RT * 1.05, (0, 0.022, hz + 0.02), "cheveux", subdiv=2, scale=(1.03, 0.98, 1.02), smooth=False))
    n = 78
    cx, cy, cz, rr = 0.0, 0.01, hz + 0.03, RT * 1.04
    for k in range(n):
        zf = 1 - (k + 0.5) / n * 0.95            # du sommet (1) jusqu'au-dessus des oreilles
        ring = math.sqrt(max(0.0, 1 - zf * zf))
        u = k * 2.39996
        x, y, z = math.cos(u) * ring, math.sin(u) * ring, zf
        if y < -0.25 and z < 0.62:
            continue                              # front dégagé
        if abs(x) > 0.7 and z < 0.42:
            continue                              # côtés courts
        if z < 0.2:
            continue
        haut = 1.0 + 0.16 * max(0.0, z - 0.3)     # plus de volume vers le sommet
        h.append(sphere("boucle", R.uniform(0.03, 0.041), (cx + x * rr, cy + y * rr * 0.98, cz + z * rr * haut), "cheveux", subdiv=1, smooth=False))
    for k in range(6):
        # mèches bouclées qui avancent sur le haut du front
        xf = -0.075 + k * 0.03
        h.append(sphere("meche", 0.03, (xf, -0.092 + abs(xf) * 0.35, hz + 0.108 + (0.008 if k % 2 else 0)), "cheveux", subdiv=1, smooth=False))
    segment("teteMesh", "tete", h)


def mains():
    """mains à quatre doigts visibles : la paume, le pouce devant et trois doigts"""
    for s, c in ((-1, "G"), (1, "D")):
        x = -s
        xm, zm = x * (X_EPAULE + 0.03), Z_EPAULE - 0.38
        # des mains pleines, à l'échelle du visage (une main fait les deux tiers de sa hauteur) : une vraie
        # paume, le pouce devant, trois doigts
        m = [box("paume", (0.07, 0.1, 0.092), (xm, 0, zm - 0.05), PEAU, bevel=0.02, seg=2),
             box("pouce", (0.04, 0.034, 0.07), (xm - x * 0.004, -0.062, zm - 0.058), PEAU, bevel=0.011, seg=1, rot=(0.45, 0, 0))]
        for k in range(3):
            lg = 0.064 - 0.008 * abs(k - 1) - 0.005 * k
            m.append(box("doigt", (0.054, 0.03, lg), (xm, -0.033 + k * 0.033, zm - 0.086 - lg / 2), PEAU, bevel=0.009, seg=1))
        segment(f"main{c}Mesh", f"main{c}", m)


# ------------------------------------------------------------------ vêtements

TENUES = {
    1: dict(haut="sweatRoi", cote="sweatCote", bas="jeanClair", basOmbre="jeanOmbre", sweat=True),
    2: dict(haut="creme", cote="bleuNuit", bas="lin", basOmbre="linOmbre", sweat=False),
}


def habiller(n):
    """les vêtements d'une tenue : bassin, torse, bras, jambes et chaussures"""
    T = TENUES[n]
    sweat = T["sweat"]
    haut, cote, bas, ombre = T["haut"], T["cote"], T["bas"], T["basOmbre"]
    suf = "" if n == 1 else f"T{n}"

    def seg_(nom, piv, parts):
        return segment(nom + suf, piv, parts, tenue=n)

    # ---------------- bassin
    b = [box("taille", (0.3, 0.2, 0.13), (0, 0, Z_BASSIN + 0.015), bas, bevel=0.04, seg=1)]
    if sweat:
        b += [box("ceinture", (0.306, 0.206, 0.035), (0, 0, Z_BASSIN + 0.07), ombre, bevel=0.01, seg=1),
              tuyau("cordon", [(-0.022, -0.106, Z_BASSIN + 0.06), (-0.028, -0.112, Z_BASSIN + 0.02), (-0.024, -0.108, Z_BASSIN - 0.02)], 0.007, "blanc", seg=4),
              tuyau("cordon", [(0.022, -0.106, Z_BASSIN + 0.06), (0.03, -0.112, Z_BASSIN + 0.025), (0.027, -0.108, Z_BASSIN - 0.01)], 0.007, "blanc", seg=4)]
    else:
        # ceinture tressée brune, boucle laiton ; deux pinces devant
        b += [box("ceinture", (0.31, 0.21, 0.034), (0, 0, Z_BASSIN + 0.07), "cuir", bevel=0.008, seg=1),
              box("boucle", (0.05, 0.016, 0.042), (0, -0.108, Z_BASSIN + 0.07), "or", bevel=0.006, seg=1),
              box("pince", (0.012, 0.012, 0.09), (-0.07, -0.098, Z_BASSIN + 0.0), ombre),
              box("pince", (0.012, 0.012, 0.09), (0.07, -0.098, Z_BASSIN + 0.0), ombre)]
    seg_("bassinMesh", "bassin", b)

    # ---------------- torse
    t = []
    if sweat:
        t.append(box("sweat", (0.37, 0.24, 0.3), (0, 0, Z_TORSE + 0.17), haut, bevel=0.06, seg=2))
        t.append(box("epaules", (0.42, 0.22, 0.1), (0, 0, Z_TORSE + 0.28), haut, bevel=0.045, seg=2))
        # bas côtelé, un peu plus serré que le sweat
        t.append(box("ourlet", (0.362, 0.232, 0.06), (0, 0, Z_TORSE + 0.01), cote, bevel=0.022, seg=1))
        # poche kangourou : plus large en bas, ouvertures en biais soulignées
        poche = tour("poche", [(0.128, -0.05), (0.096, 0.05)], (0, -0.113, Z_TORSE + 0.09), haut, seg=4, phase=math.pi / 4)
        poche.scale = (1, 0.17, 1)
        t.append(poche)
        for sx in (-1, 1):
            t.append(box("ouverture", (0.012, 0.012, 0.085), (sx * 0.081, -0.127, Z_TORSE + 0.09), cote, rot=(0, sx * 0.3, 0)))
        # capuche posée sur le haut du dos, bord roulé autour du cou, t-shirt blanc à l'encolure
        t.append(balle("capuche", 0.15, (0, 0.078, Z_COU - 0.03), haut, seg=8, anneaux=5, scale=(1.05, 0.76, 0.6)))
        t.append(torus("col", 0.082, 0.03, (0, -0.004, Z_COU - 0.028), haut, major=10, minor=5))
        t.append(tour("tshirt", [(0.072, Z_COU - 0.05), (0.056, Z_COU + 0.017)], (0, 0, 0), "blanc", seg=8, bouts=(False, False)))
        for x in (-0.035, 0.035):
            t.append(tuyau("cordon", [(x * 0.9, -0.09, Z_COU - 0.04), (x, -0.126, Z_COU - 0.075), (x, -0.127, Z_COU - 0.17)], 0.007, "blanc", seg=4))
            t.append(cyl("embout", 0.011, 0.03, (x, -0.127, Z_COU - 0.182), "blanc", verts=6))
    else:
        # polo en maille crème : col et bords des manches bleu marine, patte de boutonnage, lunettes de
        # soleil écaille accrochées à la patte
        t.append(box("polo", (0.36, 0.23, 0.3), (0, 0, Z_TORSE + 0.17), haut, bevel=0.055, seg=2))
        t.append(box("epaules", (0.415, 0.215, 0.1), (0, 0, Z_TORSE + 0.28), haut, bevel=0.045, seg=2))
        t.append(box("bas", (0.352, 0.224, 0.07), (0, 0, Z_TORSE + 0.015), haut, bevel=0.02, seg=1))
        t.append(box("patte", (0.03, 0.012, 0.13), (0, -0.118, Z_TORSE + 0.245), haut))
        for k in range(2):
            t.append(cyl("bouton", 0.007, 0.008, (0, -0.126, Z_TORSE + 0.21 + k * 0.05), "bleuNuit", axis="Y", verts=6))
        for sx in (-1, 1):
            # col : deux pointes rabattues, liseré marine au bord
            t.append(box("colPolo", (0.085, 0.014, 0.05), (sx * 0.05, -0.1, Z_COU - 0.035), haut, rot=(0.5, sx * -0.55, 0), bevel=0.004, seg=1))
            t.append(box("liseréCol", (0.085, 0.015, 0.01), (sx * 0.057, -0.109, Z_COU - 0.058), cote, rot=(0.5, sx * -0.55, 0)))
        t.append(torus("colTour", 0.064, 0.02, (0, 0.004, Z_COU - 0.03), haut, major=10, minor=4))
        # lunettes : deux verres sombres, monture écaille, une branche glissée dans la patte
        for sx in (-1, 1):
            t.append(box("verre", (0.036, 0.008, 0.026), (sx * 0.024, -0.129, Z_TORSE + 0.175), "noir", bevel=0.006, seg=1))
            t.append(box("monture", (0.042, 0.006, 0.032), (sx * 0.024, -0.126, Z_TORSE + 0.175), "ecaille", bevel=0.007, seg=1))
        t.append(box("pont", (0.014, 0.008, 0.008), (0, -0.127, Z_TORSE + 0.182), "ecaille"))
    seg_("torseMesh", "torse", t)

    # ---------------- bras
    for s, c in ((-1, "G"), (1, "D")):
        x = -s
        xe, xc, xm = x * X_EPAULE, x * (X_EPAULE + 0.02), x * (X_EPAULE + 0.03)
        ze, zc, zm = Z_EPAULE, Z_EPAULE - 0.2, Z_EPAULE - 0.38
        if sweat:
            seg_(f"bras{c}Mesh", f"epaule{c}", [
                balle("epaule", 0.071, (xe - x * 0.014, 0, ze - 0.012), haut, seg=SEG, anneaux=4, scale=(1, 1, 0.66)),
                tour("manche", [(0.064, zc, xc, 0), (0.07, ze - 0.02, xe, 0)], (0, 0, 0), haut, seg=SEG, bouts=(False, False))])
            seg_(f"avantBras{c}Mesh", f"coude{c}", [
                balle("coude", 0.064, (xc, 0, zc), haut, seg=SEG, anneaux=4),
                # la manche bouffe un peu avant le poignet côtelé
                tour("manche", [(0.056, zm + 0.03, xm, 0), (0.068, zm + 0.065, xm, 0), (0.064, zc, xc, 0)], (0, 0, 0), haut, seg=SEG, bouts=(True, False)),
                tour("poignet", [(0.05, zm - 0.012), (0.056, zm - 0.004), (0.056, zm + 0.03), (0.05, zm + 0.036)], (xm, 0, 0), cote, seg=SEG)])
        else:
            # manche courte bordée de marine, bras nus ; la montre au poignet gauche
            seg_(f"bras{c}Mesh", f"epaule{c}", [
                balle("epaule", 0.071, (xe - x * 0.014, 0, ze - 0.012), haut, seg=SEG, anneaux=4, scale=(1, 1, 0.66)),
                tour("manche", [(0.069, ze - 0.115, x * (X_EPAULE + 0.012), 0), (0.071, ze - 0.02, xe, 0)], (0, 0, 0), haut, seg=SEG, bouts=(True, False)),
                tour("liseré", [(0.071, ze - 0.125, x * (X_EPAULE + 0.012), 0), (0.071, ze - 0.105, x * (X_EPAULE + 0.011), 0)], (0, 0, 0), cote, seg=SEG, bouts=(True, False)),
                tour("bras", [(0.05, zc, xc, 0), (0.055, ze - 0.1, x * (X_EPAULE + 0.01), 0)], (0, 0, 0), PEAU, seg=SEG, bouts=(False, False))])
            av = [balle("coude", 0.051, (xc, 0, zc), PEAU, seg=SEG, anneaux=4),
                  tour("avantBras", [(0.04, zm - 0.005, xm, 0), (0.05, zc, xc, 0)], (0, 0, 0), PEAU, seg=SEG, bouts=(True, False))]
            if c == "G":
                av += [tour("bracelet", [(0.045, zm + 0.012), (0.045, zm + 0.038)], (xm, 0, 0), "cuir", seg=SEG),
                       cyl("cadran", 0.026, 0.012, (xm + x * 0.045, 0, zm + 0.025), "or", axis="X", verts=8),
                       cyl("verreMontre", 0.019, 0.014, (xm + x * 0.045, 0, zm + 0.025), "creme", axis="X", verts=8)]
            seg_(f"avantBras{c}Mesh", f"coude{c}", av)

    # ---------------- jambes et chaussures
    for s, c in ((-1, "G"), (1, "D")):
        x = -s * X_HANCHE
        seg_(f"cuisse{c}Mesh", f"hanche{c}", [
            tour("cuisse", [(0.078, Z_GENOU), (0.084, Z_HANCHE - 0.08), (0.084, Z_HANCHE)], (x, 0, 0), bas, seg=SEG, bouts=(False, False)),
            balle("fesse", 0.084, (x, 0.008, Z_HANCHE - 0.005), bas, seg=SEG, anneaux=4)])
        m = [balle("genou", 0.078, (x, 0, Z_GENOU), bas, seg=SEG, anneaux=4)]
        if sweat:
            # le jogger tombe large puis se resserre sur la cheville, bord côtelé
            m += [tour("mollet", [(0.06, Z_CHEVILLE + 0.058), (0.08, Z_CHEVILLE + 0.1), (0.082, Z_CHEVILLE + 0.15), (0.078, Z_GENOU)], (x, 0, 0), bas, seg=SEG, bouts=(True, False)),
                  tour("revers", [(0.055, Z_CHEVILLE + 0.014), (0.061, Z_CHEVILLE + 0.021), (0.061, Z_CHEVILLE + 0.06), (0.056, Z_CHEVILLE + 0.066)], (x, 0, 0), ombre, seg=SEG)]
        else:
            # pantalon de lin droit, revers à la cheville
            m += [tour("mollet", [(0.072, Z_CHEVILLE + 0.05), (0.078, Z_GENOU)], (x, 0, 0), bas, seg=SEG, bouts=(True, False)),
                  tour("revers", [(0.076, Z_CHEVILLE + 0.03), (0.077, Z_CHEVILLE + 0.075)], (x, 0, 0), ombre, seg=SEG)]
        seg_(f"mollet{c}Mesh", f"genou{c}", m)
        if sweat:
            # baskets blanches, empiècements bleus sur les côtés et au talon
            pied = [tour("chaussette", [(0.05, 0.07), (0.05, Z_CHEVILLE + 0.04)], (x, 0, 0), "blanc", seg=SEG, bouts=(False, False)),
                    box("semelle", (0.135, 0.25, 0.032), (x, -0.035, 0.016), "blanc", bevel=0.012, seg=1),
                    box("basket", (0.123, 0.236, 0.076), (x, -0.035, 0.066), "baskets", bevel=0.03, seg=2),
                    tour("col", [(0.057, 0.078), (0.063, 0.09), (0.057, 0.102)], (x, 0.012, 0), "baskets", seg=SEG, bouts=(False, True)),
                    box("languette", (0.07, 0.06, 0.05), (x, -0.075, 0.1), "baskets", bevel=0.015, seg=1),
                    box("empiecement", (0.129, 0.1, 0.03), (x, -0.012, 0.052), "sweatRoi", rot=(0.25, 0, 0)),
                    box("talon", (0.105, 0.03, 0.058), (x, 0.074, 0.062), "sweatRoi", bevel=0.01, seg=1),
                    box("semelleBleue", (0.137, 0.252, 0.008), (x, -0.035, 0.03), "sweatRoi")]
            for k in range(3):
                pied.append(box("lacet", (0.074, 0.012, 0.01), (x, -0.064 - k * 0.022, 0.108 - k * 0.008), "gris"))
        else:
            # mocassins en daim brun : bas, sans lacets, un plateau cousu et une bride sur le dessus
            pied = [tour("cheville", [(0.043, 0.06), (0.046, Z_CHEVILLE + 0.045)], (x, 0, 0), PEAU, seg=SEG, bouts=(False, False)),
                    box("semelle", (0.132, 0.25, 0.022), (x, -0.035, 0.011), "boisFonce", bevel=0.008, seg=1),
                    box("mocassin", (0.122, 0.238, 0.058), (x, -0.035, 0.05), "daim", bevel=0.026, seg=2),
                    box("plateau", (0.085, 0.1, 0.012), (x, -0.095, 0.08), "daim", bevel=0.004, seg=1),
                    box("bride", (0.1, 0.022, 0.014), (x, -0.05, 0.082), "cuir"),
                    tour("col", [(0.055, 0.066), (0.058, 0.08)], (x, 0.016, 0), "daim", seg=SEG, bouts=(False, True))]
        seg_(f"pied{c}Mesh", f"cheville{c}", pied)


def patins():
    """patins à roulettes, chaussés par-dessus les chaussures (cachés hors mode patins) : les mêmes aux
    deux pieds. Platine sous la semelle, deux essieux, quatre roues jaunes, butée rouge devant, bride et
    coque sombres. Le bas des roues est à −7,7 cm : c'est la hauteur dont le jeu soulève le personnage."""
    for s, c in ((-1, "G"), (1, "D")):
        x = -s * X_HANCHE
        pivot(f"patin{c}", f"cheville{c}", (x, -0.035, 0.0))
        r_roue, z_roue = 0.037, -0.04
        parts = [box("platine", (0.1, 0.235, 0.02), (x, -0.035, -0.01), "metal", bevel=0.006, seg=1),
                 tuyau("bride", arche(x, -0.125, 0.0655, 0.035, 0.108, 0.034), 0.011, "bleuNuit", seg=4),
                 box("coque", (0.131, 0.05, 0.066), (x, 0.068, 0.06), "bleuNuit", bevel=0.018, seg=1),
                 box("coqueSemelle", (0.141, 0.256, 0.014), (x, -0.035, 0.007), "bleuNuit", bevel=0.005, seg=1)]
        for y in (-0.12, 0.05):
            parts.append(box("essieu", (0.05, 0.045, 0.03), (x, y, -0.03), "ardoise", bevel=0.008, seg=1))
            parts.append(cyl("axe", 0.008, 0.15, (x, y, z_roue), "chrome", axis="X", verts=6))
            for sx in (-1, 1):
                parts.append(cyl("roue", r_roue, 0.034, (x + sx * 0.057, y, z_roue), "jaune", axis="X", verts=12, bevel=0.007, seg=1))
                parts.append(cyl("moyeu", 0.016, 0.038, (x + sx * 0.057, y, z_roue), "blanc", axis="X", verts=8))
        parts.append(cyl("butee", 0.021, 0.034, (x, -0.166, -0.04), "rouge", verts=10, bevel=0.006, seg=1, rot=(-0.35, 0, 0)))
        parts.append(box("porteButee", (0.03, 0.03, 0.02), (x, -0.158, -0.02), "ardoise"))
        segment(f"patin{c}Mesh", f"patin{c}", parts, angle=40)


def main():
    reset()
    root = pivot("perso", None, (0, 0, 0))
    pivot("bassin", "perso", (0, 0, Z_BASSIN))
    pivot("torse", "bassin", (0, 0, Z_TORSE))
    pivot("tete", "torse", (0, 0, Z_COU))
    # le pivot du sac reste (le jeu l'anime) ; Yani n'en porte pas sur ses planches, il est vide
    pivot("sac", "torse", (0, 0.17, Z_TORSE + 0.2))
    for s, c in ((-1, "G"), (1, "D")):
        # G = gauche du personnage. Il regarde -y : sa gauche est en +x
        x = -s
        pivot(f"epaule{c}", "torse", (x * X_EPAULE, 0, Z_EPAULE))
        pivot(f"coude{c}", f"epaule{c}", (x * (X_EPAULE + 0.02), 0, Z_EPAULE - 0.2))
        pivot(f"main{c}", f"coude{c}", (x * (X_EPAULE + 0.03), 0, Z_EPAULE - 0.38))
        pivot(f"hanche{c}", "bassin", (x * X_HANCHE, 0, Z_HANCHE))
        pivot(f"genou{c}", f"hanche{c}", (x * X_HANCHE, 0, Z_GENOU))
        pivot(f"cheville{c}", f"genou{c}", (x * X_HANCHE, 0, Z_CHEVILLE))

    tete()
    mains()
    for n in TENUES:
        habiller(n)
    patins()

    for n in TENUES:
        print(f"tenue {n} :", sum(tris(o) for o in bpy.data.objects if o.type == "MESH" and o.get("tenue", n) == n), "triangles")
    for o in bpy.data.objects:
        if "monde" in o.keys():
            del o["monde"]
    write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
    export(os.path.join(ROOT, "static", "yani", "perso.glb"), [root])


main()
