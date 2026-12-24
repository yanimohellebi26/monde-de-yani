"""
Le personnage, à l'image de Yani, modelé d'après ses deux planches face / profil / dos
(revues-monde-de-yani/correctifs/captures-perso-8/ref, mesures : outils/mesure.py). Style low-poly à facettes.
Deux tenues sur le même squelette : le sweat bleu roi (tenue 1, par défaut) et le polo crème (tenue 2).
Chaque maillage de vêtement porte la propriété « tenue » ; le jeu montre ceux de la tenue choisie
(sources/yani/Pieton.js).

    blender -b --factory-startup --python blender/perso.py

Échelle des planches : 1 pixel = K mètres (1276 px pour 1,36 m), sol à la ligne 1376, axe du corps à x = 573 sur
la face et x = 1283 sur le profil. Les sections des volumes (fonction « corps ») sont ces mesures.

Écrit static/yani/perso.glb. Chaque articulation est un pivot (nœud vide) placé au niveau
de l'articulation ; le jeu anime leurs rotations (pas d'os ni de poids). Bras modelés le long du corps, alors
que les planches les montrent écartés de 41°.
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

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import palette_perso  # noqa: E402,F401
from formes import lisser, tour, tuyau  # noqa: E402
from lib import IDX, ROOT, box, cyl, empty, export, material, merge, new_object, reset, sphere, tris, write_palette  # noqa: E402

R = random.Random(4)
PI = math.pi

K = 1.36 / 1276            # mètres par pixel de planche

# articulations (m) : hauteurs, puis écarts à l'axe
Z_CHEVILLE, Z_GENOU, Z_HANCHE, Z_BASSIN = 0.135, 0.3, 0.5, 0.5
Z_TORSE, Z_EPAULE, Z_COU = 0.56, 0.832, 0.95
Z_COUDE, Z_MAIN = Z_EPAULE - 0.150, Z_EPAULE - 0.296
X_HANCHE, X_GENOU, X_CHEVILLE, Y_CHEVILLE, X_EPAULE = 0.09, 0.103, 0.11, 0.035, 0.15
OUVERTURE = math.radians(16)        # pieds ouverts vers l'extérieur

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

# ------------------------------------------------------------------ outils de modelage


def maille(nom, sommets, faces, couleurs):
    """maillage direct : une couleur de palette par face"""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in sommets]
    uvl = bm.loops.layers.uv.new("UVMap")
    for f, c in zip(faces, couleurs):
        if len(set(f)) < 3:
            continue
        i = IDX[c]
        fa = bm.faces.new([vs[k] for k in f])
        for lo in fa.loops:
            lo[uvl].uv = (((i % 128) + 0.5) / 128, 0.125 if i >= 128 else 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(nom, bm)
    ob.data.materials.append(material("yani"))
    return ob


def sec(z, w, yf, yb, n=2.4, yc=None, cx=0.0):
    """une section horizontale : demi-largeur w, avant yf, arrière yb, n = 2 rond, plus grand = plus carré"""
    return dict(z=z, w=w, yf=yf, yb=yb, n=n, yc=(yf + yb) / 2 if yc is None else yc, cx=cx)


def point(s, a):
    """point de la section à l'angle a (0 = devant, π/2 = +x, π = derrière)"""
    sx, cy = math.sin(a), math.cos(a)
    p = 2 / s["n"]
    x = s["cx"] + s["w"] * math.copysign(abs(sx) ** p, sx)
    y = s["yc"] + (s["yf"] - s["yc"] if cy > 0 else s["yb"] - s["yc"]) * abs(cy) ** p
    return x, y


def corps(nom, sections, col, seg=16, bouts=(True, True), bruit=0.0, angles=None, garder=None):
    """volume tendu entre des sections, du bas vers le haut, en triangles dont les diagonales alternent : les
    facettes irrégulières des planches. col = couleur, ou fonction (anneau, angle, centre) -> couleur.
    garder = fonction (centre) -> bool pour ne garder qu'une partie des faces."""
    A = angles or [k * math.tau / seg for k in range(seg)]
    n = len(A)
    S, F, C = [], [], []
    for i, s in enumerate(sections):
        for a in A:
            x, y = point(s, a)
            b = bruit if 0 < i < len(sections) - 1 else 0
            S.append(Vector((x + R.uniform(-b, b), y + R.uniform(-b, b), s["z"] + R.uniform(-b, b))))

    def pose(f, i, a):
        m = sum((S[k] for k in f), Vector()) / len(f)
        if garder and not garder(m):
            return
        F.append(f)
        C.append(col(i, a, m) if callable(col) else col)

    for i in range(len(sections) - 1):
        for k in range(n):
            j = (k + 1) % n
            a, b, c, d = i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k
            am = (A[k] + (A[j] if j else math.tau + A[0])) / 2
            if (i + k) % 2:
                pose((a, b, c), i, am), pose((a, c, d), i, am)
            else:
                pose((a, b, d), i, am), pose((b, c, d), i, am)
    if bouts[0]:
        pose(tuple(range(n))[::-1], -1, 0)
    if bouts[1]:
        pose(tuple(range((len(sections) - 1) * n, len(sections) * n)), len(sections), 0)
    return maille(nom, S, F, C)


def cotes(n):
    """angles d'un bord côtelé : larges plats et fines rainures alternés"""
    a = []
    for k in range(n):
        a += [k * math.tau / n, (k + 0.74) * math.tau / n]
    return a


def bande(nom, sections, clair, fonce, n=10):
    return corps(nom, sections, lambda i, a, m: fonce if (a / math.tau * n) % 1 > 0.74 and 0 < i < len(sections) - 2 else clair,
                 angles=cotes(n))


def relief(nom, contour, surface, col, ep=0.006, bord=0.002, retrait=0.18, sens=(0, 1, 0), fond=0.012, plan=None, dessous=None, eventail=False):
    """pièce plate posée sur une surface (sourcil, bouche, sideburn) : le contour (a, b) est projeté sur la
    surface le long de « sens », épaissi de ep, le bord chanfreiné de « bord » et rentré de « retrait » vers le centre (0 pour les formes en
    croissant). plan(a, b) = départ du rayon."""
    sens = Vector(sens)
    plan = plan or (lambda a, b: Vector((a, -0.6, b)))

    def proj(a, b):
        o = plan(a, b)
        loc, _, _, _ = surface.ray_cast(o, sens)
        if loc is None:
            loc = surface.find_nearest(o + sens * 0.45)[0]
        return loc

    n = len(contour)
    ca, cb = sum(p[0] for p in contour) / n, sum(p[1] for p in contour) / n
    S, F, C = [], [], []
    for a, b in contour:
        S.append(proj(a, b) + sens * fond)
    for a, b in contour:
        S.append(proj(a, b) - sens * (ep - bord))
    for a, b in contour:
        a2, b2 = a + (ca - a) * retrait * 0.8, b + (cb - b) * retrait
        S.append(proj(a2, b2) - sens * ep)
    # la face avant est une bande triangulée entre le haut et le bas du contour : elle suit les formes minces
    for k in range(n):
        j = (k + 1) % n
        F += [(k, j, n + j, n + k), (n + k, n + j, 2 * n + j, 2 * n + k)]
        C += [dessous or col, col]
    ob = maille(nom, S, F, C)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    from mathutils.geometry import tessellate_polygon
    pts = [Vector((a, b, 0)) for a, b in contour]
    uv = (((IDX[col] % 128) + 0.5) / 128, 0.125 if IDX[col] >= 128 else 0.5)
    triangles = [[bm.verts[2 * n + k] for k in t] for t in tessellate_polygon([pts])]
    if eventail:
        c = bm.verts.new(proj(ca, cb) - sens * ep)
        bm.verts.ensure_lookup_table()
        triangles = [(bm.verts[2 * n + k], bm.verts[2 * n + (k + 1) % n], c) for k in range(n)]
    for t in triangles:
        try:
            f = bm.faces.new(t)
        except ValueError:
            continue
        for lo in f.loops:
            lo[uvl].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def arbre(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return BVHTree.FromObject(ob, dg)


def miroir(contour):
    return [(-a, b) for a, b in contour][::-1]


def poser(M, parts):
    for o in parts:
        o.matrix_basis = M @ o.matrix_basis
    return parts


# ------------------------------------------------------------------ tête (commune aux deux tenues)

E = 0.000462        # mètres par pixel des agrandissements de la tête (captures-perso-8/ref, zoom 2,3)


def F2(X, Y):
    """agrandissement de face -> (x, z)"""
    return (X - 449) * E, 1.3708 - Y * E


def P2(X, Y):
    """agrandissement de profil -> (y, z)"""
    return 0.2057 - (X - 1000) * E, 1.3708 - Y * E


def tete():
    h = []
    # ---- crâne et visage
    visage = [
        sec(0.948, 0.036, -0.128, -0.072, 2.2), sec(0.956, 0.056, -0.142, -0.058, 2.2),
        sec(0.972, 0.082, -0.150, -0.045, 2.2, -0.07), sec(0.990, 0.103, -0.153, -0.03, 2.2, -0.055),
        sec(1.014, 0.119, -0.160, 0.02, 2.25, -0.04), sec(1.042, 0.1275, -0.167, 0.07, 2.35, -0.03),
        sec(1.075, 0.131, -0.167, 0.09, 2.45, -0.03), sec(1.110, 0.1325, -0.160, 0.10, 2.5, -0.03),
        sec(1.135, 0.1325, -0.163, 0.11, 2.5, -0.03), sec(1.160, 0.132, -0.168, 0.12, 2.5, -0.03),
        sec(1.195, 0.130, -0.166, 0.12, 2.4, -0.02), sec(1.245, 0.115, -0.145, 0.11, 2.3, -0.01),
        sec(1.290, 0.07, -0.09, 0.07, 2.2, -0.01),
    ]

    def teint(i, a, m):
        if m.z > 1.19:
            return "bouclesOmbre"                             # sous la frange : jamais de peau entre deux boucles
        # pommettes rosies, comme sur les planches
        if ((m.z - 1.064) / 0.024) ** 2 + ((abs(m.x) - 0.090) / 0.030) ** 2 < 1 and m.y < -0.075:
            return "joue"
        return PEAU

    crane = corps("crane", visage, teint, seg=22, bruit=0.0016)
    peau = arbre(crane)
    h.append(crane)
    h.append(corps("cou", [sec(0.875, 0.07, -0.062, 0.078, 2.2), sec(0.93, 0.066, -0.06, 0.074, 2.2), sec(1.03, 0.064, -0.05, 0.072, 2.2)],
                   PEAU, seg=12, bouts=(False, False)))

    # ---- nez : arête droite, bout un peu relevé, ailes
    zc = lambda Y: 1.3708 - Y * E  # noqa: E731
    nez = [(-0.0125, -0.155, zc(520)), (0.0125, -0.155, zc(520)),
           (-0.0135, -0.1745, zc(585)), (0.0135, -0.1745, zc(585)),
           (-0.0165, -0.1915, zc(640)), (0.0165, -0.1915, zc(640)),
           (-0.017, -0.1945, zc(668)), (0.017, -0.1945, zc(668)),
           (-0.0315, -0.171, zc(672)), (0.0315, -0.171, zc(672)),
           (-0.0205, -0.1775, zc(700)), (0.0205, -0.1775, zc(700)),
           (-0.034, -0.148, zc(690)), (0.034, -0.148, zc(690)),
           (-0.026, -0.150, zc(560)), (0.026, -0.150, zc(560)), (0, -0.15, zc(706))]
    ff = [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6), (6, 7, 11, 10), (10, 11, 16),
          (0, 2, 14), (2, 4, 8), (2, 8, 14), (4, 6, 8), (6, 10, 8), (8, 10, 12), (14, 8, 12), (10, 16, 12),
          (1, 15, 3), (3, 9, 5), (3, 15, 9), (5, 9, 7), (7, 9, 11), (9, 13, 11), (15, 13, 9), (11, 13, 16)]
    h.append(maille("nez", nez, ff, [PEAU, PEAU, "joue", "nezRose", "nezRose"] + [PEAU, PEAU, PEAU, "joue", "nezRose", "nezRose", PEAU, "nezRose"] * 2))

    # ---- yeux en amande : contour sombre de la paupière, blanc, iris brun coupé par la paupière, reflet
    for s in (-1, 1):
        def cote(pts, s=s):
            c = [F2(X, Y) for X, Y in pts]
            return c if s < 0 else miroir(c)
        amande = [(243, 575), (258, 551), (283, 536), (318, 531), (346, 541), (362, 566), (360, 590), (344, 607), (310, 614), (272, 606), (250, 592)]
        cil = [(234, 575), (250, 547), (280, 529), (319, 524), (350, 534), (368, 562), (362, 566), (346, 543), (318, 533), (283, 538), (258, 553), (243, 577)]
        iris = [(275, 572), (278, 549), (292, 536), (316, 532), (337, 538), (350, 556), (350, 584), (338, 605), (316, 612), (294, 608), (279, 594)]
        h.append(relief("oeilBlanc", cote(amande), peau, "blanc", ep=0.0048, bord=0.0008, retrait=0.03))
        h.append(relief("iris", cote(iris), peau, "iris", ep=0.0062, bord=0.0008, retrait=0.03))
        reflet = [(X + (12 if s < 0 else -30), Y) for X, Y in [(312, 556), (316, 548), (324, 546), (331, 551), (331, 560), (324, 566), (316, 564)]]
        h.append(relief("reflet", cote(reflet), peau, "blanc", ep=0.0078, bord=0.0006))
        h.append(relief("cil", cote(cil), peau, "cheveuxRas", ep=0.0082, bord=0.0010, retrait=0))
        pli = [(262, 531), (290, 515), (322, 511), (322, 515), (291, 520), (266, 535)]
        h.append(relief("pli", cote(pli), peau, "oreilleCreux", ep=0.0016, bord=0.0006, retrait=0))
        # sourcils épais, pointe extérieure tombante
        sourcil = [(205, 511), (222, 478), (240, 457), (268, 459), (330, 473), (385, 485), (381, 521), (330, 508), (268, 494), (246, 499)]
        h.append(relief("sourcil", cote(sourcil), peau, "poil", ep=0.0105, bord=0.0035))
        # moustache fine, qui descend au coin de la bouche
        moust = [(437, 716), (424, 706), (400, 707), (362, 718), (330, 733), (312, 750), (311, 765), (324, 769), (346, 757), (385, 750), (420, 744), (436, 731)]
        h.append(relief("moustache", cote(moust), peau, "poil", ep=0.0095, bord=0.003))
        # pattes devant l'oreille
        patte = [(-0.069, P2(0, 340)[1]), (-0.069, P2(0, 462)[1]), (-0.043, P2(0, 497)[1]), (-0.0365, P2(0, 603)[1]), (-0.012, P2(0, 603)[1]),
                 (-0.004, P2(0, 560)[1]), (0.03, P2(0, 540)[1]), (0.03, P2(0, 340)[1])]
        h.append(relief("patte", patte if s < 0 else patte[::-1], peau, "cheveuxRas", ep=0.009, bord=0.002, sens=(-s, 0, 0),
                        plan=lambda a, b, s=s: Vector((s * 0.6, a, b))))

    # ---- bouche et barbiche
    levreH = [F2(X, Y) for X, Y in [(338, 767), (372, 759), (404, 750), (430, 744), (450, 749), (470, 744), (496, 750), (528, 759), (560, 767), (500, 775), (450, 780), (400, 775)]]
    levreB = [F2(X, Y) for X, Y in [(344, 769), (400, 775), (450, 780), (500, 775), (556, 769), (534, 796), (500, 818), (450, 826), (400, 818), (366, 796)]]
    h.append(relief("levreBas", levreB, peau, "levreBas", ep=0.0110, bord=0.0065, retrait=0.3))
    h.append(relief("levreHaut", levreH, peau, "levreHaut", ep=0.0095, bord=0.002, retrait=0.02))
    mouche = [F2(X, Y) for X, Y in [(412, 826), (450, 823), (488, 826), (472, 841), (450, 849), (430, 841)]]
    h.append(relief("mouche", mouche, peau, "poil", ep=0.006, bord=0.002))
    # barbiche : un vrai volume qui enveloppe la pointe du menton, bord supérieur irrégulier
    haut = [(340, 884), (366, 880), (386, 892), (406, 876), (426, 884), (446, 860), (466, 870), (490, 886), (512, 874), (532, 888), (559, 882)]
    ligne = []
    for X, Y in haut:
        x, z = F2(X, Y)
        ligne.append((x, z))
    S, Fa = [], []
    for x, z in ligne:                                        # ligne haute, posée sur le menton
        loc = peau.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)))[0] or Vector((x, -0.12, z))
        S.append(loc - Vector((0, 0.004, 0)))
    for (x, z) in ligne:                                      # ventre, en avant
        t = x / 0.052
        S.append(Vector((x * 1.02, -0.160 + 0.034 * t * t, 0.956 + 0.008 * t * t)))
    for (x, z) in ligne:                                      # dessous
        t = x / 0.052
        S.append(Vector((x * 0.72, -0.137 + 0.018 * t * t, 0.932 + 0.010 * t * t)))
    for (x, z) in ligne:                                      # retour sous le menton
        S.append(Vector((x * 0.7, -0.115, 0.951)))
    n = len(ligne)
    for r in range(3):
        for k in range(n - 1):
            a, b, c, d = r * n + k, r * n + k + 1, (r + 1) * n + k + 1, (r + 1) * n + k
            Fa += [(a, b, c), (a, c, d)] if (r + k) % 2 else [(a, b, d), (b, c, d)]
    h.append(maille("bouc", S, Fa, ["poil"] * len(Fa)))

    # ---- oreilles décollées : pavillon à pans, creux plus sombre
    for s in (-1, 1):
        rim = [(1463, 560), (1432, 521), (1385, 512), (1343, 526), (1322, 562), (1324, 618), (1358, 686), (1408, 718), (1452, 712), (1462, 660)]
        ctr = P2(1405, 610)
        S, Fa, Co = [], [], []
        nr = len(rim)

        def ox(X):
            return 0.126 + (1465 - X) * E * 0.72
        for X, Y in rim:                                      # bord extérieur
            y, z = P2(X, Y)
            S.append((s * ox(X), y, z))
        for X, Y in rim:                                      # dos du pavillon, collé au crâne
            y, z = P2(X, Y)
            S.append((s * (ox(X) - 0.02), y + 0.012 + (ctr[0] - y) * 0.2, z + (ctr[1] - z) * 0.12))
        for X, Y in rim:                                      # lèvre intérieure
            y, z = P2(X, Y)
            S.append((s * (ox(X) - 0.001), y + (ctr[0] - y) * 0.27, z + (ctr[1] - z) * 0.24))
        for X, Y in rim:                                      # fond du creux
            y, z = P2(X, Y)
            S.append((s * (ox(X) - 0.014), y + (ctr[0] - y) * 0.42, z + (ctr[1] - z) * 0.38))
        S.append((s * 0.138, ctr[0], ctr[1]))
        for k in range(nr):
            j = (k + 1) % nr
            Fa += [(k, j, nr + j, nr + k), (k, j, 2 * nr + j, 2 * nr + k), (2 * nr + k, 2 * nr + j, 3 * nr + j, 3 * nr + k), (3 * nr + k, 3 * nr + j, 4 * nr)]
            Co += [PEAU, PEAU, "oreilleCreux", "oreilleCreux" if k > 4 else "joue"]
        Fa.append(tuple(nr + k for k in range(nr)))
        Co.append(PEAU)
        h.append(maille("oreille", S, Fa, Co))

    # ---- cheveux ras : calotte qui descend en pointe sur la nuque
    bords = [(0.985, 0.075), (1.0, 0.060), (1.03, 0.050), (1.06, 0.036), (1.09, 0.012), (1.13, -0.010), (1.16, -0.050), (1.3, -0.09)]

    def limite(z):
        for (z0, y0), (z1, y1) in zip(bords, bords[1:]):
            if z <= z1:
                return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
        return bords[-1][1]
    ras = [sec(0.990, 0.062, -0.03, 0.074, 2.2), sec(1.006, 0.090, -0.04, 0.088, 2.2), sec(1.03, 0.113, -0.05, 0.105, 2.3), sec(1.06, 0.128, -0.06, 0.126, 2.3),
           sec(1.09, 0.136, -0.06, 0.146, 2.3), sec(1.12, 0.139, -0.06, 0.158, 2.3), sec(1.16, 0.141, -0.06, 0.168, 2.3), sec(1.2, 0.142, -0.08, 0.17, 2.3),
           sec(1.25, 0.135, -0.13, 0.15, 2.3), sec(1.295, 0.10, -0.11, 0.11, 2.2), sec(1.315, 0.05, -0.06, 0.05, 2.2)]
    h.append(corps("ras", ras, "cheveuxRas", seg=24, bruit=0.001, bouts=(False, True), garder=lambda m: m.y > limite(m.z) - 0.004))

    # ---- boucles : gros grains à facettes, en rangées serrées. Enveloppe mesurée : ±0,191 de large,
    # de -0,204 (frange) à 0,192 (arrière), sommet à 1,36
    def boucle(x, y, z, r, aplat=0.86):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        rot = Matrix.Rotation(R.uniform(0, math.tau), 3, Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))).normalized())
        dehors = Vector((x, y + 0.006, max(0.0, z - 1.17) * 1.3)).normalized()
        for v in bm.verts:
            v.co = rot @ v.co
            v.co *= R.uniform(0.90, 1.10)
            v.co -= dehors * (v.co.dot(dehors) * (1 - aplat))
        ob = new_object("boucle", bm)
        ob.location = (x, y, z)
        from lib import colorize
        colorize(ob, R.choice(("boucles", "boucles", "bouclesClair", "bouclesOmbre")))
        return ob

    rangees = [  # z, demi-largeur, avant, arrière, nombre, décalage, rayon, angle libre devant (radians)
        (1.140, 0.149, -0.10, 0.159, 16, 0.5, 0.036, 1.60),
        (1.197, 0.156, -0.163, 0.160, 21, 0.0, 0.0375, 0),
        (1.247, 0.150, -0.162, 0.152, 20, 0.5, 0.038, 0),
        (1.290, 0.120, -0.128, 0.120, 15, 0.2, 0.0385, 0),
        (1.317, 0.070, -0.076, 0.070, 8, 0.0, 0.0375, 0),
        (1.323, 0.018, -0.020, 0.018, 2, 0.0, 0.038, 0),
    ]
    for z, w, yf, yb, nb, dec, r, libre in rangees:
        sct = sec(z, w, yf, yb, 2.25, -0.006)
        for k in range(nb):
            a = (k + dec) / nb * math.tau
            if libre:
                a = libre + (k + 0.5) / nb * (math.tau - 2 * libre)
            x, y = point(sct, a + R.uniform(-0.07, 0.07))
            # la frange garde sa ligne ; ailleurs les rangées se mélangent
            dz = 0.005 if z < 1.21 and y < -0.1 else 0.009
            h.append(boucle(x, y, z + R.uniform(-dz, dz), r * R.uniform(0.90, 1.14)))
    segment("teteMesh", "tete", h)


def mains():
    """mains à quatre doigts et un pouce, modelées bras le long du corps : paume vers la cuisse, pouce devant"""
    for s, c in ((-1, "G"), (1, "D")):
        x = -s
        zm = Z_MAIN
        X = x * X_EPAULE
        # dessus de la main vers l'extérieur ; les doigts se referment un peu vers la cuisse
        m = [corps("paume", [sec(zm - 0.088, 0.0165, -0.049, 0.047, 3, cx=X + x * 0.004), sec(zm - 0.062, 0.022, -0.052, 0.048, 3, cx=X + x * 0.006),
                             sec(zm - 0.03, 0.026, -0.044, 0.042, 2.8, cx=X + x * 0.004), sec(zm + 0.012, 0.029, -0.033, 0.034, 2.4, cx=X)], PEAU, seg=10)]
        for k in range(4):
            lg = (0.070, 0.080, 0.076, 0.062)[k]
            y0 = -0.0365 + k * 0.0243
            ev = (k - 1.5) * 0.0035
            z0 = zm - 0.080
            m.append(tuyau("doigt", [(X + x * 0.005, y0, z0), (X + x * 0.004, y0 + ev, z0 - lg * 0.5), (X - x * 0.010, y0 + ev * 1.4, z0 - lg)],
                           [0.0148, 0.0138, 0.0112], PEAU, seg=6, phase=0.5))
        m.append(tuyau("pouce", [(X - x * 0.004, -0.028, zm - 0.018), (X - x * 0.022, -0.052, zm - 0.056), (X - x * 0.030, -0.056, zm - 0.096)],
                       [0.021, 0.0175, 0.0125], PEAU, seg=6, phase=0.4))
        segment(f"main{c}Mesh", f"main{c}", m)


# ------------------------------------------------------------------ vêtements

def capuche(haut, ombre):
    """capuche rabattue : un bourrelet autour du cou, en V devant, et la poche qui pend dans le dos.
    Pour chaque angle autour du cou : cinq points (intérieur bas, bord, arête haute, ventre, bas)."""
    # angle (0 devant, π derrière) : (rayon, z) de chaque point, mesurés sur la face (0, 90°) et le profil (0, 180°)
    cles = [
        (0.00, [(0.066, 0.868), (0.088, 0.864), (0.098, 0.861), (0.112, 0.845), (0.108, 0.830)]),
        (0.45, [(0.074, 0.880), (0.088, 0.900), (0.104, 0.898), (0.133, 0.868), (0.122, 0.838)]),
        (0.95, [(0.074, 0.895), (0.096, 0.945), (0.116, 0.945), (0.157, 0.905), (0.146, 0.850)]),
        (1.57, [(0.076, 0.905), (0.108, 0.976), (0.126, 0.977), (0.164, 0.912), (0.150, 0.855)]),
        (2.20, [(0.078, 0.905), (0.128, 0.982), (0.150, 0.984), (0.184, 0.900), (0.158, 0.830)]),
        (2.70, [(0.080, 0.905), (0.140, 0.978), (0.160, 0.984), (0.180, 0.888), (0.142, 0.805)]),
        (3.1416, [(0.082, 0.905), (0.146, 0.976), (0.166, 0.984), (0.180, 0.880), (0.132, 0.790)]),
    ]
    A = [0.0, 0.3, 0.62, 0.95, 1.3, 1.65, 2.0, 2.35, 2.75, 3.1416]
    A += [-a for a in A[1:-1]][::-1]

    def interp(a):
        a = abs(a)
        for (a0, p0), (a1, p1) in zip(cles, cles[1:]):
            if a <= a1 + 1e-6:
                t = (a - a0) / (a1 - a0)
                return [(r0 + (r1 - r0) * t, z0 + (z1 - z0) * t) for (r0, z0), (r1, z1) in zip(p0, p1)]
        return cles[-1][1]
    S, F, C = [], [], []
    m = 7
    for a in A:
        p0, p1, p2, p3, p4 = interp(a)
        # deux points de plus pour arrondir le dessus et le dessous du bourrelet
        g = 0.006 + 0.006 * abs(a) / math.pi
        haut2 = (p2[0] * 0.5 + p3[0] * 0.5 + g, p2[1] * 0.5 + p3[1] * 0.5 + g * 0.6)
        bas2 = (p3[0] * 0.5 + p4[0] * 0.5 + g * 0.8, p3[1] * 0.5 + p4[1] * 0.5 - g * 0.8)
        p2 = (p2[0] - 0.006, p2[1])
        for i, (r, z) in enumerate((p0, p1, p2, haut2, p3, bas2, p4)):
            b = 0.003 if 2 < i < 6 else 0
            S.append((math.sin(a) * r + R.uniform(-b, b), -math.cos(a) * r + 0.004, z + R.uniform(-b, b)))
    n = len(A)
    for k in range(n):
        j = (k + 1) % n
        for i in range(m - 1):
            a, b, c, d = k * m + i, j * m + i, j * m + i + 1, k * m + i + 1
            F += [(a, b, c), (a, c, d)] if (i + k) % 2 else [(a, b, d), (b, c, d)]
            C += [ombre if i == 0 else haut] * 2
    return maille("capuche", S, F, C)


def bras_sections(x, z0, z1, pts):
    """sections d'un membre vertical : pts = [(t, rayon x, rayon y)] de z0 (t = 0) à z1 (t = 1)"""
    return [sec(z0 + (z1 - z0) * t, rx, -ry, ry, 2.3, cx=x) for t, rx, ry in pts]


def habiller(n):
    """les vêtements d'une tenue : bassin, torse, bras, jambes et chaussures"""
    sweat = n == 1
    haut, cote = ("sweatRoi", "sweatCote") if sweat else ("laine", "bleuNuit")
    bas, ombre = ("jeanClair", "jeanOmbre") if sweat else ("lin", "linOmbre")
    suf = "" if sweat else f"T{n}"

    def seg_(nom, piv, parts):
        return segment(nom + suf, piv, parts, tenue=n)

    # ---------------- bassin : le haut du pantalon et l'entrejambe
    b = [corps("taille", [sec(0.418, 0.030, -0.06, 0.06, 2.2), sec(0.436, 0.10, -0.092, 0.095, 2.6), sec(0.475, 0.146, -0.103, 0.108, 2.9),
                          sec(0.52, 0.152, -0.109, 0.112, 2.9), sec(0.565, 0.148, -0.108, 0.110, 2.8)], bas, seg=18, bruit=0.002)]
    devant = arbre(b[0])
    # braguette et poches : de fins reliefs
    b.append(relief("braguette", [(0.0, 0.535), (0.024, 0.535), (0.022, 0.478), (0.0, 0.462)], devant, ombre, ep=0.0025, bord=0.001))
    if sweat:
        for s in (-1, 1):
            c = [(s * 0.138, 0.505), (s * 0.118, 0.535), (s * 0.110, 0.535), (s * 0.132, 0.500)]
            b.append(relief("poche", c, devant, ombre, ep=0.0025, bord=0.001))
        for s in (-1, 1):
            c = [(s * 0.035, 0.528), (s * 0.105, 0.528), (s * 0.103, 0.482), (s * 0.070, 0.470), (s * 0.037, 0.482)]
            b.append(relief("pocheDos", c, devant, ombre, ep=0.002, bord=0.001, sens=(0, -1, 0), plan=lambda a, z: Vector((a, 0.6, z))))
    else:
        b.append(corps("ceinture", [sec(z, w, -d, d + 0.002, 2.8) for z, w, d in ((0.555, 0.150, 0.110), (0.558, 0.156, 0.116), (0.594, 0.156, 0.116), (0.597, 0.150, 0.110))],
                       lambda i, a, m: "cuir" if int(a / math.tau * 36) % 2 else "daimClair", seg=36))
        b.append(box("boucle", (0.048, 0.012, 0.044), (-0.002, -0.119, 0.576), "or", bevel=0.006, seg=1))
        b.append(box("boucleFond", (0.028, 0.014, 0.024), (-0.002, -0.120, 0.576), "cuir"))
        for x in (-0.085, 0.088):
            b.append(box("passant", (0.012, 0.012, 0.052), (x, -0.106, 0.576), bas))
        for x in (-0.06, 0.06):
            b.append(relief("pince", [(x - 0.003, 0.55), (x + 0.003, 0.55), (x * 1.12 + 0.002, 0.465), (x * 1.12 - 0.002, 0.465)], devant, ombre, ep=0.003, bord=0.001))
        for s in (-1, 1):
            b.append(relief("pocheDos", [(s * 0.045, 0.527), (s * 0.108, 0.527), (s * 0.108, 0.518), (s * 0.045, 0.518)], devant, ombre, ep=0.002, bord=0.001,
                            sens=(0, -1, 0), plan=lambda a, z: Vector((a, 0.6, z))))
    seg_("bassinMesh", "bassin", b)

    # ---------------- torse
    if sweat:
        T = [sec(0.566, 0.160, -0.120, 0.121, 2.7), sec(0.578, 0.172, -0.132, 0.130, 2.7), sec(0.608, 0.178, -0.143, 0.137, 2.7), sec(0.642, 0.175, -0.140, 0.132, 2.6),
             sec(0.690, 0.166, -0.130, 0.124, 2.5), sec(0.740, 0.158, -0.119, 0.122, 2.5), sec(0.790, 0.156, -0.106, 0.118, 2.5),
             sec(0.835, 0.150, -0.094, 0.108, 2.4), sec(0.868, 0.120, -0.078, 0.092, 2.3), sec(0.888, 0.085, -0.062, 0.08, 2.2)]
        t = [corps("sweat", T, haut, seg=20, bruit=0.0035)]
        devant = arbre(t[0])
        t.append(bande("ourlet", [sec(0.530, 0.158, -0.115, 0.113, 2.7), sec(0.534, 0.163, -0.119, 0.117, 2.7), sec(0.570, 0.170, -0.126, 0.125, 2.7),
                                  sec(0.576, 0.163, -0.120, 0.119, 2.7)], haut, cote, n=26))
        # poche kangourou en trapèze, ouvertures en biais surpiquées
        px = lambda X, Y: ((X - 573) * K, (1376 - Y) * K)  # noqa: E731
        t.append(relief("poche", [px(*q) for q in ((497, 726), (573, 726), (650, 726), (667, 760), (694, 800), (688, 822), (573, 830), (458, 822), (452, 800), (479, 760))],
                        devant, haut, ep=0.010, bord=0.004, retrait=0.06, dessous=cote, eventail=True))
        for s in (-1, 1):
            c = [px(573 + s * q[0], q[1]) for q in ((71, 730), (77, 730), (92, 762), (116, 801), (110, 803), (87, 764))]
            t.append(relief("couture", c, devant, cote, ep=0.0125, bord=0.001, retrait=0))
        t.append(capuche(haut, "capucheOmbre"))
        # t-shirt blanc dans l'encolure
        t.append(corps("tshirt", [sec(0.835, 0.074, -0.090, 0.07, 2.2), sec(0.872, 0.069, -0.080, 0.075, 2.2)], "blanc", seg=12, bouts=(False, False)))
        # cordons : œillet, brin qui suit la poitrine, embout
        for s, bout in ((-1, 648), (1, 648)):
            xo = s * 0.047
            pts = []
            for Y in (553, 590, 620, bout):
                x, z = xo + s * (Y - 553) * 0.00002, (1376 - Y) * K
                loc = devant.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)))[0]
                y = -0.112 if Y == 553 else loc.y - 0.010
                pts.append((x, min(y, -0.112), z))
            t.append(tuyau("cordon", pts, 0.0068, "blanc", seg=6))
            x, y, z = pts[-1]
            t.append(cyl("embout", 0.0052, 0.022, (x, y, z - 0.010), "blanc", verts=6))
            t.append(cyl("oeillet", 0.012, 0.010, (xo, -0.111, (1376 - 552) * K), "metal", axis="Y", verts=8))
    else:
        T = [sec(0.585, 0.150, -0.112, 0.112, 2.7), sec(0.602, 0.157, -0.124, 0.120, 2.7), sec(0.630, 0.160, -0.130, 0.122, 2.6), sec(0.690, 0.157, -0.126, 0.120, 2.5),
             sec(0.740, 0.156, -0.118, 0.119, 2.5), sec(0.790, 0.155, -0.106, 0.115, 2.5), sec(0.835, 0.150, -0.092, 0.106, 2.4), sec(0.868, 0.138, -0.080, 0.096, 2.3), sec(0.893, 0.108, -0.068, 0.090, 2.2),
             sec(0.915, 0.080, -0.058, 0.084, 2.2)]
        t = [corps("polo", T, lambda i, a, m: haut if int(a / math.tau * 40) % 2 else "laineOmbre", seg=40, bruit=0.0012)]
        devant = arbre(t[0])
        # encolure ouverte : un V de peau, le col rabattu bordé de marine
        t.append(relief("encolure", [(-0.044, 0.905), (0.044, 0.905), (0.022, 0.860), (0.002, 0.822), (-0.018, 0.860)], devant, PEAU, ep=0.004, bord=0.001))
        for s in (-1, 1):
            Sc = [Vector((s * a, y, z)) for a, y, z in ((0.056, -0.050, 0.952), (0.030, -0.098, 0.872), (0.070, -0.106, 0.842), (0.108, -0.072, 0.880), (0.094, 0.010, 0.925), (0.066, 0.010, 0.968))]
            Li = [Vector((s * a, y, z)) for a, y, z in ((0.071, -0.109, 0.835), (0.114, -0.073, 0.876), (0.100, 0.011, 0.920))]
            t.append(maille("col", Sc + [v + Vector((0, 0.006, -0.01)) for v in Sc], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5), (6, 7, 8, 9), (6, 9, 10, 11), (1, 2, 8, 7), (0, 1, 7, 6)], [haut] * 8))
            t.append(maille("lisereCol", [Sc[2], Sc[3], Sc[4], *Li], [(0, 1, 4, 3), (1, 2, 5, 4)], [cote] * 2))
        dos = [(0.094, 0.010, 0.925), (0.080, 0.075, 0.920), (0.045, 0.105, 0.914), (0, 0.112, 0.912)]
        dh = [(0.066, 0.010, 0.968), (0.058, 0.058, 0.966), (0.034, 0.080, 0.964), (0, 0.086, 0.963)]
        dl = [(a * 1.05, y * 1.05, z - 0.007) for a, y, z in dos]
        for s in (-1, 1):
            g = lambda L, s=s: [(s * a, y, z) for a, y, z in L]  # noqa: E731
            t.append(maille("colDos", g(dh) + g(dos) + g(dl), [f for k in range(3) for f in ((k, k + 1, 5 + k, 4 + k), (4 + k, 5 + k, 9 + k, 8 + k))], [haut, cote] * 3))
        # patte et lunettes écaille accrochées par une branche, l'une sous l'autre
        for k, z in enumerate((0.790, 0.706)):
            x = -0.006 + k * 0.010
            loc = devant.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)))[0]
            for nom, r, e, col in (("monture", 0.031, 0.010, "ecaille"), ("verre", 0.024, 0.013, "nuit")):
                o = cyl(nom, r, e, (x, loc.y - 0.012, z), col, axis="Y", verts=9)
                o.scale = (0.9, 1, 1.05)
                o.rotation_euler = (0.10, 0.12, 0)
                t.append(o)
        t.append(box("pont", (0.010, 0.008, 0.030), (0.008, -0.139, 0.748), "ecaille"))
        t.append(tuyau("branche", [(-0.030, -0.120, 0.815), (0.0, -0.121, 0.822), (0.020, -0.119, 0.812)], 0.005, "ecaille", seg=4))
    seg_("torseMesh", "torse", t)

    # ---------------- bras (le long du corps)
    for s, c in ((-1, "G"), (1, "D")):
        x = -s
        X = x * X_EPAULE
        if sweat:
            # épaule tombante, manche qui se resserre au coude puis bouffe avant le poignet côtelé
            seg_(f"bras{c}Mesh", f"epaule{c}", [corps("manche", [
                sec(Z_COUDE - 0.03, 0.030, -0.036, 0.036, 2.2, cx=X), sec(Z_COUDE - 0.012, 0.047, -0.052, 0.052, 2.3, cx=X), sec(Z_COUDE + 0.03, 0.0535, -0.0595, 0.0595, 2.4, cx=X),
                sec(Z_COUDE + 0.08, 0.058, -0.064, 0.064, 2.4, cx=X), sec(Z_EPAULE - 0.01, 0.062, -0.068, 0.070, 2.3, cx=X - x * 0.004),
                sec(Z_EPAULE + 0.030, 0.059, -0.058, 0.064, 2.2, cx=X - x * 0.018), sec(Z_EPAULE + 0.052, 0.034, -0.036, 0.040, 2.1, cx=X - x * 0.036)], haut, seg=12, bruit=0.0028)])
            Z = Z_MAIN
            seg_(f"avantBras{c}Mesh", f"coude{c}", [
                corps("manche", [sec(Z + 0.030, 0.043, -0.045, 0.045, 2.3, cx=X), sec(Z + 0.040, 0.055, -0.058, 0.058, 2.4, cx=X), sec(Z + 0.072, 0.0565, -0.061, 0.061, 2.4, cx=X),
                                 sec(Z_COUDE - 0.02, 0.0525, -0.0585, 0.0585, 2.4, cx=X), sec(Z_COUDE + 0.014, 0.048, -0.053, 0.053, 2.3, cx=X), sec(Z_COUDE + 0.034, 0.030, -0.036, 0.036, 2.2, cx=X)],
                      haut, seg=12, bruit=0.0028),
                bande("poignet", [sec(Z - 0.006, 0.036, -0.041, 0.041, 2.3, cx=X), sec(Z - 0.004, 0.043, -0.049, 0.049, 2.3, cx=X), sec(Z + 0.033, 0.0455, -0.051, 0.051, 2.3, cx=X),
                                  sec(Z + 0.037, 0.039, -0.045, 0.045, 2.3, cx=X)], haut, cote, n=11)])
        else:
            zb = Z_EPAULE - 0.112
            seg_(f"bras{c}Mesh", f"epaule{c}", [
                corps("manche", [sec(zb, 0.040, -0.045, 0.045, 2.3, cx=X), sec(zb + 0.001, 0.058, -0.064, 0.064, 2.3, cx=X), sec(zb + 0.008, 0.060, -0.066, 0.066, 2.3, cx=X), sec(zb + 0.05, 0.061, -0.067, 0.067, 2.3, cx=X),
                                 sec(Z_EPAULE - 0.01, 0.062, -0.068, 0.070, 2.3, cx=X - x * 0.004), sec(Z_EPAULE + 0.030, 0.059, -0.058, 0.064, 2.2, cx=X - x * 0.018),
                                 sec(Z_EPAULE + 0.052, 0.034, -0.036, 0.040, 2.1, cx=X - x * 0.036)],
                      lambda i, a, m: cote if i in (-1, 0, 1) else (haut if int(a / math.tau * 16) % 2 else "laineOmbre"), seg=16, bruit=0.001),
                corps("biceps", bras_sections(X, Z_COUDE - 0.018, zb + 0.02, [(0, 0.030, 0.032), (0.25, 0.041, 0.043), (1, 0.047, 0.050)]), PEAU, seg=10, bruit=0.001)])
            Z = Z_MAIN
            av = [corps("avantBras", bras_sections(X, Z - 0.004, Z_COUDE + 0.02, [(0, 0.029, 0.033), (0.3, 0.033, 0.036), (0.7, 0.042, 0.045), (0.88, 0.040, 0.042), (1, 0.028, 0.030)]), PEAU, seg=10, bruit=0.0015)]
            if c == "G":
                av += [corps("bracelet", bras_sections(X, Z + 0.012, Z + 0.036, [(0, 0.034, 0.038), (0.02, 0.037, 0.041), (0.98, 0.037, 0.041), (1, 0.034, 0.038)]), "cuir", seg=10),
                       cyl("cadran", 0.024, 0.012, (X + x * 0.040, 0, Z + 0.024), "or", axis="X", verts=10),
                       cyl("verreMontre", 0.019, 0.014, (X + x * 0.040, 0, Z + 0.024), "blanc", axis="X", verts=10)]
            seg_(f"avantBras{c}Mesh", f"coude{c}", av)

    # ---------------- jambes
    for s, c in ((-1, "G"), (1, "D")):
        x = -s
        xh, xg, xc = x * X_HANCHE, x * X_GENOU, x * X_CHEVILLE
        f, j = (1.0, 0.0) if sweat else (0.93, 0.003)        # le lin tombe plus droit que le jogging
        seg_(f"cuisse{c}Mesh", f"hanche{c}", [corps("cuisse", [
            sec(Z_GENOU - 0.030, 0.045, -0.045, 0.055, 2.2, cx=xg), sec(Z_GENOU - 0.012, 0.064 * f, -0.064, 0.078, 2.4, cx=xg), sec(Z_GENOU + 0.03, 0.0765 * f, -0.074, 0.084, 2.5, cx=xg),
            sec(0.40, 0.083 * f, -0.086, 0.090, 2.7, cx=x * (0.0935 - j)), sec(0.445, 0.084 * f, -0.095, 0.100, 2.7, cx=x * (0.0905 - j)), sec(0.490, 0.076 * f, -0.098, 0.102, 2.5, cx=x * 0.086),
            sec(0.525, 0.060, -0.080, 0.085, 2.3, cx=x * 0.080)], bas, seg=12, bruit=0.003)])
        if sweat:
            # le jogging bouffe sous le genou, puis se serre dans un bord côtelé
            m = [corps("mollet", [sec(0.186, 0.050, -0.036, 0.084, 2.3, cx=xc), sec(0.198, 0.068, -0.050, 0.096, 2.5, cx=xc), sec(0.232, 0.0765, -0.056, 0.099, 2.5, cx=x * 0.1075),
                                  sec(0.262, 0.0735, -0.062, 0.095, 2.5, cx=x * 0.105), sec(Z_GENOU - 0.004, 0.070, -0.071, 0.085, 2.4, cx=xg),
                                  sec(Z_GENOU + 0.016, 0.062, -0.063, 0.076, 2.3, cx=xg), sec(Z_GENOU + 0.036, 0.042, -0.045, 0.055, 2.2, cx=xg)], bas, seg=12, bruit=0.0035),
                 bande("revers", [sec(0.156, 0.045, -0.018, 0.076, 2.4, cx=xc), sec(0.158, 0.051, -0.024, 0.082, 2.4, cx=xc), sec(0.189, 0.0535, -0.032, 0.083, 2.4, cx=xc),
                                  sec(0.194, 0.046, -0.026, 0.076, 2.4, cx=xc)], bas, ombre, n=11)]
        else:
            m = [corps("mollet", [sec(0.170, 0.056, -0.045, 0.090, 2.6, cx=xc), sec(0.24, 0.063, -0.052, 0.092, 2.6, cx=x * 0.1075),
                                  sec(Z_GENOU - 0.004, 0.066, -0.066, 0.084, 2.5, cx=xg), sec(Z_GENOU + 0.016, 0.060, -0.061, 0.076, 2.3, cx=xg), sec(Z_GENOU + 0.036, 0.042, -0.045, 0.055, 2.2, cx=xg)],
                       bas, seg=12, bruit=0.002),
                 corps("revers", [sec(0.142, 0.050, -0.040, 0.088, 2.6, cx=xc), sec(0.143, 0.0605, -0.050, 0.097, 2.6, cx=xc), sec(0.178, 0.0615, -0.052, 0.098, 2.6, cx=xc),
                                  sec(0.180, 0.052, -0.044, 0.090, 2.6, cx=xc)], lambda i, a, q: bas if i == 1 else ombre, seg=14)]
        seg_(f"mollet{c}Mesh", f"genou{c}", m)
        seg_(f"pied{c}Mesh", f"cheville{c}", poser(repere_pied(x), chaussure(sweat, x)))


def repere_pied(x):
    """repère du pied : origine au sol sous la cheville, pointe ouverte vers l'extérieur"""
    return Matrix.Translation((x * X_CHEVILLE, Y_CHEVILLE, 0)) @ Matrix.Rotation(x * OUVERTURE, 4, "Z")


def plan_pied(t, large, avant, arriere, dehors):
    """contour de semelle vu de dessus : t = angle (0 devant) ; un peu plus de volume côté extérieur devant"""
    sx, cy = math.sin(t), math.cos(t)
    y = -avant * abs(cy) ** 0.8 if cy > 0 else arriere * abs(cy) ** 0.7
    l_ = large * (1.0 if cy > 0 else 0.86)
    xx = l_ * math.copysign(abs(sx) ** 0.72, sx)
    if cy > 0.3 and sx * dehors < 0:
        xx *= 0.94
    return xx, y


def chaussure(sweat, x):
    """basket (tenue 1) ou mocassin (tenue 2) dans le repère du pied : talon en +y, pointe en -y"""
    n = 20
    A = [k * math.tau / n for k in range(n)]
    parts = [corps("chevilleNue", [sec(0.045, 0.036, -0.034, 0.038, 2.2), sec(0.17, 0.036, -0.036, 0.036, 2.2)], PEAU, seg=10, bouts=(False, False))]

    def pile(nom, niveaux, col, bouts=(True, True)):
        """niveaux : (z arrière, z avant, large, avant, arriere)"""
        S, F, C = [], [], []
        for zb, zf, l_, av, ar in niveaux:
            for a in A:
                xx, y = plan_pied(a, l_, av, ar, x)
                t = (ar - y) / (av + ar)
                S.append(Vector((xx, y, zb + (zf - zb) * t)))
        for i in range(len(niveaux) - 1):
            for k in range(n):
                j = (k + 1) % n
                f = (i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k)
                F.append(f)
                C.append(col(i, sum((S[q] for q in f), Vector()) / 4) if callable(col) else col)
        if bouts[0]:
            F.append(tuple(range(n))[::-1])
            C.append(col if isinstance(col, str) else col(-1, Vector()))
        if bouts[1]:
            F.append(tuple(range((len(niveaux) - 1) * n, len(niveaux) * n)))
            C.append(col if isinstance(col, str) else col(len(niveaux), Vector()))
        return maille(nom, S, F, C)

    if sweat:
        parts.append(pile("semelle", [(0.0, 0.010, 0.058, 0.192, 0.066), (0.006, 0.016, 0.063, 0.203, 0.071), (0.046, 0.050, 0.064, 0.206, 0.072), (0.048, 0.052, 0.058, 0.198, 0.067)],
                          lambda i, m: "semelleOmbre" if i <= 0 else ("grisBleu" if i == 1 and m.y < -0.165 else "blanc")))

        def tige(i, m):
            if i == 4:
                return "grisBleu"                             # col matelassé
            if m.y > 0.022 and i <= 1:
                return "sweatRoi"                             # contrefort du talon
            if -0.115 < m.y < -0.060 and i <= 1 and abs(m.x) > 0.03:
                return "grisBleu"                             # empiècement du côté
            if m.y < -0.165 and i == 0:
                return "grisBleu"                             # bout de la semelle qui remonte
            return "baskets"
        parts.append(pile("tige", [(0.046, 0.050, 0.059, 0.198, 0.066), (0.072, 0.066, 0.0595, 0.193, 0.066), (0.096, 0.076, 0.056, 0.172, 0.063),
                                   (0.116, 0.092, 0.049, 0.122, 0.059), (0.120, 0.100, 0.047, 0.066, 0.057), (0.138, 0.112, 0.046, 0.050, 0.055), (0.130, 0.106, 0.036, 0.040, 0.044)], tige, bouts=(False, True)))
        # languette et trois lacets plats
        lang = box("languette", (0.060, 0.020, 0.082), (0, -0.066, 0.122), "baskets", bevel=0.007, seg=1, rot=(-0.62, 0, 0))
        parts.append(lang)
        for k in range(3):
            y, z = -0.082 - k * 0.022, 0.1185 - k * 0.0115
            l_ = 0.040 + k * 0.001
            parts.append(tuyau("lacet", [(-l_, y + 0.010, z - 0.020), (-l_ * 0.68, y, z + 0.001), (l_ * 0.68, y, z + 0.001), (l_, y + 0.010, z - 0.020)], 0.0062, "blanc", seg=4, phase=math.pi / 4))
    else:
        parts.append(pile("semelle", [(0.0, 0.006, 0.058, 0.214, 0.066), (0.016, 0.018, 0.062, 0.222, 0.070), (0.026, 0.026, 0.062, 0.222, 0.070)], "boisFonce"))
        parts.append(pile("tige", [(0.026, 0.026, 0.059, 0.217, 0.067), (0.058, 0.050, 0.061, 0.218, 0.068), (0.086, 0.072, 0.054, 0.188, 0.064), (0.106, 0.104, 0.046, 0.090, 0.058), (0.098, 0.094, 0.036, 0.050, 0.046)],
                          lambda i, m: "daim" if i != 2 else "daimClair", bouts=(False, True)))
        parts.append(tuyau("bride", [(-0.054, -0.084, 0.066), (-0.036, -0.098, 0.101), (0.036, -0.098, 0.101), (0.054, -0.084, 0.066)], 0.012, "daim", seg=4, phase=math.pi / 4))
    return parts


def patins():
    """patins à roulettes, chaussés par-dessus les chaussures (cachés hors mode patins) : les mêmes aux
    deux pieds. Platine sous la semelle, deux essieux, quatre roues jaunes, butée rouge devant, bride et
    coque sombres. Le bas des roues est à −7,7 cm : c'est la hauteur dont le jeu soulève le personnage."""
    for s, c in ((-1, "G"), (1, "D")):
        cx, x = -s, 0.0
        pivot(f"patin{c}", f"cheville{c}", (cx * X_CHEVILLE, Y_CHEVILLE - 0.065, 0.0))
        r_roue, z_roue, yp = 0.037, -0.04, -0.066
        parts = [box("platine", (0.1, 0.25, 0.02), (x, yp, -0.01), "metal", bevel=0.006, seg=1),
                 tuyau("bride", arche(x, yp - 0.075, 0.066, 0.03, 0.096, 0.034), 0.011, "bleuNuit", seg=4),
                 box("coque", (0.128, 0.05, 0.066), (x, 0.052, 0.05), "bleuNuit", bevel=0.018, seg=1),
                 box("coqueSemelle", (0.138, 0.272, 0.014), (x, yp, 0.007), "bleuNuit", bevel=0.005, seg=1)]
        for y in (yp - 0.085, yp + 0.085):
            parts.append(box("essieu", (0.05, 0.045, 0.03), (x, y, -0.03), "ardoise", bevel=0.008, seg=1))
            parts.append(cyl("axe", 0.008, 0.15, (x, y, z_roue), "chrome", axis="X", verts=6))
            for sx in (-1, 1):
                parts.append(cyl("roue", r_roue, 0.034, (x + sx * 0.057, y, z_roue), "jaune", axis="X", verts=12, bevel=0.007, seg=1))
                parts.append(cyl("moyeu", 0.016, 0.038, (x + sx * 0.057, y, z_roue), "blanc", axis="X", verts=8))
        parts.append(cyl("butee", 0.021, 0.034, (x, yp - 0.131, -0.04), "rouge", verts=10, bevel=0.006, seg=1, rot=(-0.35, 0, 0)))
        parts.append(box("porteButee", (0.03, 0.03, 0.02), (x, yp - 0.123, -0.02), "ardoise"))
        poser(repere_pied(cx), parts)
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
        pivot(f"coude{c}", f"epaule{c}", (x * X_EPAULE, 0, Z_COUDE))
        pivot(f"main{c}", f"coude{c}", (x * X_EPAULE, 0, Z_MAIN))
        pivot(f"hanche{c}", "bassin", (x * X_HANCHE, 0, Z_HANCHE))
        pivot(f"genou{c}", f"hanche{c}", (x * X_GENOU, 0, Z_GENOU))
        pivot(f"cheville{c}", f"genou{c}", (x * X_CHEVILLE, Y_CHEVILLE, Z_CHEVILLE))

    tete()
    mains()
    for n in (1, 2):
        habiller(n)
    patins()

    for n in (1, 2):
        print(f"tenue {n} :", sum(tris(o) for o in bpy.data.objects if o.type == "MESH" and o.get("tenue", n) == n), "triangles")
    for o in bpy.data.objects:
        if "monde" in o.keys():
            del o["monde"]
    write_palette(os.path.join(ROOT, "static", "yani", "palette.png"))
    export(os.path.join(ROOT, "static", "yani", "perso.glb"), [root])


main()
