"""
La place centrale, dans l'esprit de la place Bellecour à Lyon : une esplanade ocre, plate, sans rien au
milieu, bordée d'une promenade de pavés gris ; au nord, de l'autre côté de la route, le grand panneau du CV
sur son socle de pierre dorée, coiffé d'un lion ; au sud-est, les quatre places du paddock.

Appelé par blender/decor.py (qui fournit sa classe Zone et les tronçons de route de genere.json) :

    racines = place.zones(Zone, GEN)

Deux racines : « place » (le sol, les marquages, les lampadaires) et « cv » (le panneau, avec ses plans
d'image et ses points d'interaction, comme l'ancien panneau).

Tout le sol est au même niveau (2 cm), bord à bord : rien ne se superpose, donc rien ne scintille. Le goudron
des routes passe au-dessus (3,5 cm et plus). La place n'a ni marche ni bordure haute : on y entre en voiture,
à pied ou en patins sans rien sentir.

Sprint 3 : la place était trop vide. Le milieu et la sortie du paddock restent libres pour conduire ; le reste
est garni (fonction garniture) : une rosace et une ligne de pavés dans le sol, un kiosque de fleuriste et sa
charrette fleurie à l'ouest, des caisses à oranger sur la ligne de pavés, un panneau par biome aux quatre coins.
Les objets qu'on dégomme (caisses, cônes, dominos) sont dans sources/yani/degommables/placelabo.json.
"""
import math
import random

import bmesh
import bpy

from formes import tour, tuyau
from lib import (LAYOUT, LUMINEUX, VERS_CAMERA, box, colorize, cyl, glow, image_plane, materiau_repli, put, sphere, texte, texte2, torus)
import palette_placelabo  # noqa: F401 — couleurs des cases 128 à 159
import enseignes as EN  # enseignes modélisées (sprint 4)

P = LAYOUT["place"]
PADDOCK = LAYOUT["paddock"]
H_SOL = 0.02       # niveau du sol de la place
H_PEINT = 0.03     # marquages du paddock, par-dessus
FER = "sombre"     # ferronnerie anthracite
LAMPE = "emissiveLanterne"  # éteinte le jour, allumée la nuit (sources/yani/Vitres.js)


# ------------------------------------------------------------------ sols

class Sol:
    """des rectangles posés à plat, rangés par couleur : un maillage par couleur à la fin"""

    def __init__(self, Z, routes):
        self.Z, self.quads = Z, {}
        # axes des routes (points serrés, ~1 m) : on ne pave pas sous le goudron
        self.routes = [((x, z), t["w"]) for t in routes for x, z in t["pts"]]

    def sous_route(self, x, z, marge=0.0):
        return any((x - rx) ** 2 + (z - rz) ** 2 < (w / 2 + marge) ** 2 for (rx, rz), w in self.routes)

    def rect(self, x0, z0, x1, z1, col, h=H_SOL, hors_route=False):
        """rectangle du jeu (x0, z0) → (x1, z1)"""
        # seule la route du nord longe la place ; au sud, la traverse s'arrête net au bord des pavés
        if hors_route and (z0 + z1) / 2 < P["z"] and self.sous_route((x0 + x1) / 2, (z0 + z1) / 2, -0.25):
            return
        self.quads.setdefault((col, h), []).append([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])

    def poly(self, pts, col, h=H_PEINT):
        """polygone convexe posé à plat ; pts = [(x, z)] du jeu"""
        self.quads.setdefault((col, h), []).append(list(pts))

    def objets(self, nom):
        sortie = []
        for (col, h), quads in self.quads.items():
            bm = bmesh.new()
            for q in quads:
                bm.faces.new([bm.verts.new(self.Z.loc(x, z, h)) for x, z in q])
            bm.normal_update()
            for f in bm.faces:
                if f.normal.z < 0:
                    f.normal_flip()
            me = bpy.data.meshes.new(nom)
            bm.to_mesh(me)
            bm.free()
            ob = bpy.data.objects.new(nom, me)
            bpy.context.scene.collection.objects.link(ob)
            sortie.append(colorize(ob, col))
        return sortie


def esplanade(S):
    """le sol ocre, d'un seul ton : pas de quadrillage (il faisait parking géant). Seules les places du paddock
    sont marquées, par-dessus (marquage_paddock)."""
    x0, x1 = P["x"] - P["demiX"] + P["bordure"], P["x"] + P["demiX"] - P["bordure"]
    z_sud = P["z"] + P["demiZ"] - P["bordure"]
    z_nord = P["z"] - P["demiZ"] - 2.5          # jusque sous le goudron de la route du nord
    S.rect(x0, z_nord, x1, z_sud, "ocre")
    return x0, x1, z_sud, z_nord


def promenade(S, x0, x1, z_sud, z_nord):
    """la bordure pavée, à l'ouest, au sud et à l'est : un rang de pierre claire côté esplanade, des pavés
    gris en quinconce, un rang plus sombre côté herbe. Elle s'arrête au goudron de la route du nord."""
    rnd = random.Random(12)
    b = P["bordure"]
    X0, X1, Z1 = x0 - b, x1 + b, z_sud + b
    rive = 0.22
    long_, rangs = 0.74, 4
    larg = (b - 2 * rive) / rangs
    gris = ["pave", "pave", "pave2", "pave3"]

    def bande(le_long, a0, a1, t0, vers_dehors, col_fixe=None, ep=larg, decale=False):
        """pavés entre les abscisses a0 et a1 ; t0 = bord côté esplanade ; le_long = "x" (bande est-ouest)
        ou "z" (bande nord-sud)"""
        n = max(1, int(round((a1 - a0) / long_)))
        pas = (a1 - a0) / n
        k0 = -0.5 if decale else 0.0
        k = k0
        while k < n:
            u0, u1 = a0 + max(k, 0) * pas, a0 + min(k + 1, n) * pas
            k += 1
            if u1 - u0 < 1e-4:
                continue
            t1 = t0 + vers_dehors * ep
            col = col_fixe or rnd.choice(gris)
            if le_long == "x":
                S.rect(u0, min(t0, t1), u1, max(t0, t1), col, hors_route=True)
            else:
                S.rect(min(t0, t1), u0, max(t0, t1), u1, col, hors_route=True)

    # côté sud : toute la largeur ; côtés ouest et est : du nord jusqu'à la bande du sud
    for le_long, a0, a1, t_int, sens in (("x", X0, X1, z_sud, 1), ("z", z_nord, z_sud, x0, -1), ("z", z_nord, z_sud, x1, 1)):
        bande(le_long, a0, a1, t_int, sens, "pierre", rive)
        for r in range(rangs):
            bande(le_long, a0, a1, t_int + sens * (rive + r * larg), sens, None, larg, decale=bool(r % 2))
        bande(le_long, a0, a1, t_int + sens * (b - rive), sens, "pierreFonce", rive)
    return X0, X1, Z1


def marquage_paddock(Z, S):
    """quatre places côte à côte : des traits clairs au sol et un numéro à l'entrée de chaque place"""
    l, L_ = PADDOCK["largeur"], PADDOCK["longueur"]
    places = PADDOCK["places"]
    trait = 0.14
    x_ouest = min(p["x"] for p in places) - l / 2
    xs = [x_ouest + k * l for k in range(len(places) + 1)]
    z0, z1 = places[0]["z"] - L_ / 2, places[0]["z"] + L_ / 2      # z0 = l'entrée (nord), z1 = le fond (sud)
    for x in xs:
        S.rect(x - trait / 2, z0, x + trait / 2, z1, "ligne", H_PEINT)
        S.rect(x - 0.42, z0 - trait, x + 0.42, z0, "ligne", H_PEINT)          # petit T à l'entrée
    for a, b_ in zip(xs, xs[1:]):
        S.rect(a + trait / 2, z1 - trait, b_ - trait / 2, z1, "ligne", H_PEINT)   # trait du fond
    for k, p in enumerate(places):
        Z.plat.append(texte("numero", str(k + 1), 0.62, Z.loc(p["x"], z0 + 0.62, H_PEINT), rot=(0, 0, 0), col="ligne", depth=0.004))


# ------------------------------------------------------------------ lampadaires noir et or

def lampadaire(Z, x, z):
    """lampadaire de ville, noir et or : socle à pans, fût, lanterne carrée sous un chapeau"""
    lx, ly, _ = Z.loc(x, z)
    h = 3.5
    p = [cyl("socle", 0.2, 0.5, (0, 0, 0.25), "noir", verts=8, r2=0.15),
         cyl("bagueSocle", 0.17, 0.07, (0, 0, 0.53), "or", verts=8),
         cyl("fut", 0.085, h - 0.5, (0, 0, 0.5 + (h - 0.5) / 2), "noir", verts=8, r2=0.06),
         cyl("bague", 0.1, 0.07, (0, 0, 1.35), "or", verts=8),
         cyl("col", 0.11, 0.1, (0, 0, h), "or", verts=8, r2=0.16),
         box("fond", (0.36, 0.36, 0.05), (0, 0, h + 0.07), "noir"),
         glow("feu", (0.27, 0.27, 0.4), (0, 0, h + 0.3), LAMPE),
         box("ciel", (0.42, 0.42, 0.05), (0, 0, h + 0.52), "noir"),
         cyl("chapeau", 0.3, 0.2, (0, 0, h + 0.64), "noir", verts=4, r2=0.06, rot=(0, 0, math.pi / 4)),
         sphere("fleuron", 0.07, (0, 0, h + 0.8), "or", subdiv=1)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("montant", (0.035, 0.035, 0.42), (sx * 0.16, sy * 0.16, h + 0.3), "noir"))
    put(p, (lx, ly, 0))
    Z.dur += p
    Z.tubes.append((0.2, h + 0.8, (lx, ly, (h + 0.8) / 2)))
    Z.lum(lx, ly, "chaud", 8.0, 1.0)


# ------------------------------------------------------------------ garniture (sprint 3)

# Où sont les choses (coordonnées du jeu). Le couloir de l'arche (x de 0 à 8) et la sortie du paddock (au nord des
# quatre places) restent vides. scripts/placements.py pose les bancs et les platanes de la promenade ;
# sources/yani/degommables/placelabo.json pose les cônes, les dominos et les caisses dans la moitié ouest.
ROSACE = (4.0, 8.6, 3.6)                    # centre x, z et rayon : dans l'axe de l'arche
LIGNE_X, LIGNE_Z = -11.35, 13.1             # la ligne de pavés longe la promenade à l'ouest et au sud
KIOSQUE = (-9.4, 8.2)
CHARRETTE = (-7.4, 11.5, 0.42)              # x, z, rotation
ORANGERS = [(LIGNE_X, 5.0), (-6.0, LIGNE_Z), (0.6, LIGNE_Z), (7.4, LIGNE_Z)]
# un panneau par biome, au coin de la place qui regarde ce biome. sens = direction de la flèche vue par la caméra
# du jeu, qui regarde vers le sud-ouest (View.js : theta = 0,82 π) : le nord-ouest est à droite de l'écran, le
# sud-est à gauche, le sud-ouest au fond, le nord-est vers soi. À l'est, les panneaux sont placés pour que, vus de
# cette caméra, ni le lampadaire du coin ni le platane de la promenade ne passent devant eux. lueur = couleur du
# liseré et de la flèche, lisible de nuit et quand la face du panneau est à l'ombre.
BIOMES = [
    # sprint 5 : pinède reculée au coin nord-est de la promenade (elle était collée à la place 1 du paddock,
    # son petit sapin juste devant le 4×4 du départ)
    # sprint 6 : 2,3 m plus au sud. À z = 1,4, son poteau était sur la chaussée de la route sud, qui coupe ce coin
    {"id": "pinede", "x": 21.3, "z": 3.7, "fr": "PINÈDE & ÉTOILES", "en": "PINES & STARS", "col": "biomePinede", "lueur": "vert", "sens": "bas"},
    {"id": "sakura", "x": 15.3, "z": 15.2, "fr": "SAKURA & CULTURE", "en": "SAKURA & CULTURE", "col": "biomeSakura", "lueur": "rose", "sens": "gauche"},
    {"id": "automne", "x": LIGNE_X, "z": 1.9, "fr": "CAMPUS D'AUTOMNE", "en": "AUTUMN CAMPUS", "col": "biomeAutomne", "lueur": "or", "sens": "droite"},
    {"id": "crique", "x": LIGNE_X, "z": LIGNE_Z, "fr": "CRIQUE & SPORT", "en": "COVE & SPORT", "col": "biomeCrique", "lueur": "cyan", "sens": "haut"},
]


def rosace(S, cx, cz, r):
    """rosace à plat, ton sur ton : un anneau clair, douze grands pétales plus sombres, douze petits clairs entre
    eux, un cœur. Rien ne se recouvre (même niveau, pas de scintillement)."""
    def pt(rr, a):
        return (cx + rr * math.cos(a), cz + rr * math.sin(a))

    n = 48
    for k in range(n):
        a0, a1 = k * math.tau / n, (k + 1) * math.tau / n
        S.poly([pt(r - 0.3, a0), pt(r, a0), pt(r, a1), pt(r - 0.3, a1)], "ocrePale")
    r0, rm, r1 = 0.95, r * 0.56, r - 0.6
    for k in range(12):
        a = k * math.tau / 12
        da, db = math.radians(10), math.radians(6)
        S.poly([pt(r0, a), pt(rm, a + da), pt(r1, a), pt(rm, a - da)], "ocreRosace")
        b_ = a + math.tau / 24
        S.poly([pt(rm, b_), pt((rm + r1) / 2, b_ + db), pt(r1, b_), pt((rm + r1) / 2, b_ - db)], "ocrePale")
    S.poly([pt(0.7, k * math.tau / 16) for k in range(16)], "ocreRosace")


def ligne_paves(S, x0, z0, x1, z1, larg=0.3, pas=0.45, k=0):
    """rang de pavés clairs, deux tons en alternance, le long d'un segment est-ouest ou nord-sud"""
    long_ = abs(x1 - x0) + abs(z1 - z0)
    n = max(1, int(round(long_ / pas)))
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n
        col = ("pierre", "pave3")[(k + i) % 2]
        if abs(x1 - x0) > abs(z1 - z0):
            S.rect(x0 + (x1 - x0) * f0, z0 - larg / 2, x0 + (x1 - x0) * f1, z0 + larg / 2, col, H_PEINT)
        else:
            S.rect(x0 - larg / 2, z0 + (z1 - z0) * f0, x0 + larg / 2, z0 + (z1 - z0) * f1, col, H_PEINT)
    return k + n


def motif_sol(S):
    """le dessin du sol : la rosace dans l'axe de l'arche, et une ligne de pavés qui longe la promenade à
    l'ouest et au sud, contourne le paddock et rejoint la promenade de l'est. Pas de quadrillage."""
    rosace(S, *ROSACE)
    x_est = P["x"] + P["demiX"] - P["bordure"]
    x_pad = min(p["x"] for p in PADDOCK["places"]) - PADDOCK["largeur"] / 2 - 0.8      # juste à l'ouest du paddock
    z_pad = PADDOCK["places"][0]["z"] - PADDOCK["longueur"] / 2 - 0.6                # juste au nord de ses entrées
    k = ligne_paves(S, LIGNE_X, 1.6, LIGNE_X, LIGNE_Z + 0.15)
    k = ligne_paves(S, LIGNE_X + 0.15, LIGNE_Z, x_pad - 0.15, LIGNE_Z, k=k)
    k = ligne_paves(S, x_pad, LIGNE_Z + 0.15, x_pad, z_pad - 0.15, k=k)
    ligne_paves(S, x_pad + 0.15, z_pad, x_est, z_pad, k=k)


def bouquet(x, y, z, col, r=0.13, graine=0):
    """bouquet rond : un coussin de feuilles et trois fleurs de la même teinte"""
    p = [sphere("feuillage", r * 1.05, (x, y, z + r * 0.5), "vert" if graine % 2 else "vertFonce", subdiv=1, scale=(1, 1, 0.75), smooth=False)]
    for k in range(3):
        a = graine * 1.3 + k * math.tau / 3
        p.append(sphere("fleur", r * 0.55, (x + math.cos(a) * r * 0.5, y + math.sin(a) * r * 0.5, z + r * 1.05), col, subdiv=1, smooth=False))
    return p


FLEURS = ["rose", "jaune", "lavande", "rouge", "blanc", "orange", "violet", "saumon"]


def seau_fleuri(x, y, z, col, graine=0, pot="zinc"):
    """seau de zinc (ou pot de terre cuite) et son bouquet"""
    p = [cyl("seau", 0.11, 0.24, (x, y, z + 0.12), pot, verts=8, r2=0.14)]
    return p + bouquet(x, y, z + 0.22, col, 0.15, graine)


def kiosque_fleurs():
    """kiosque de fleuriste à six pans, en fonte vert bouteille : soubassement plein, colonnettes, toit de zinc
    à lanterneau, enseigne au-dessus du comptoir, seaux de fleurs sur un gradin devant. Face avant vers -y.
    Renvoie (pièces, lumière) ; la lampe sous le toit s'allume la nuit."""
    p = []
    r = 1.38                                  # rayon des colonnettes (les pans regardent ±y, ±30°…)
    ap = r * math.cos(math.pi / 6)            # distance du centre au milieu d'un pan
    p.append(tour("dalle", [(r + 0.3, 0.0), (r + 0.3, 0.1), (r + 0.18, 0.14)], col="pierre", seg=6))
    for k in range(6):
        a = k * math.tau / 6
        x, y = math.cos(a) * r, math.sin(a) * r
        p.append(cyl("colonnette", 0.055, 2.3, (x, y, 0.14 + 1.15), "vertFonte", verts=6))
        p.append(cyl("base", 0.1, 0.16, (x, y, 0.22), "vertFonte", verts=6))
        for zz in (1.02, 2.3):
            p.append(cyl("bague", 0.075, 0.06, (x, y, zz), "or", verts=6))
        # les pans : milieu à l'angle a + 30°
        am = a + math.pi / 6
        mx, my = math.cos(am) * ap, math.sin(am) * ap
        rz = am - math.pi / 2                  # la boîte s'étire le long de x : on la tourne le long du pan
        devant = abs(am % math.tau - 1.5 * math.pi) < 0.01
        if not devant:
            p.append(box("soubassement", (r - 0.08, 0.07, 0.86), (mx, my, 0.14 + 0.43), "vertFonte", rot=(0, 0, rz)))
            p.append(box("panneau", (r - 0.36, 0.09, 0.5), (mx, my, 0.14 + 0.45), "vertFonteClair", rot=(0, 0, rz)))
        p.append(box("tablette", (r + 0.02, 0.2, 0.05), (mx, my, 1.02), "boisClair", rot=(0, 0, rz)))
        # frise sous le toit, liseré d'or
        p.append(box("frise", (r + 0.04, 0.08, 0.34), (mx, my, 2.5), "vertFonte", rot=(0, 0, rz)))
        p.append(box("lisere", (r + 0.06, 0.1, 0.04), (mx, my, 2.35), "or", rot=(0, 0, rz)))
        # deux pots fleuris sur la tablette des pans du fond et des côtés
        if not devant:
            for j, u in enumerate((-0.32, 0.32)):
                px, py = mx + math.cos(rz) * u, my + math.sin(rz) * u
                p += seau_fleuri(px, py, 1.045, FLEURS[(k * 2 + j) % len(FLEURS)], k + j, "terreCuite")
    # toit de zinc à six pans, arêtiers, lanterneau, épi doré
    p.append(tour("toit", [(r + 0.52, 2.62), (r - 0.2, 3.12), (0.46, 3.5), (0.4, 3.56)], col="zinc", seg=6, bouts=(True, False)))
    for k in range(6):
        a = k * math.tau / 6
        pts = [(math.cos(a) * rr, math.sin(a) * rr, zz) for rr, zz in ((r + 0.54, 2.63), (r - 0.2, 3.14), (0.46, 3.52))]
        p.append(tuyau("aretier", pts, 0.035, col="zincOmbre", seg=4))
    p.append(tour("lanterneau", [(0.36, 3.5), (0.36, 3.78)], col="vertFonte", seg=6, bouts=(False, False)))
    p.append(tour("coiffe", [(0.5, 3.78), (0.3, 3.98), (0.0, 4.1)], col="zinc", seg=6, bouts=(True, False)))
    p.append(sphere("epi", 0.09, (0, 0, 4.16), "or", subdiv=1))
    p.append(cyl("pointe", 0.02, 0.34, (0, 0, 4.38), "or", verts=5))
    # enseigne dressée sur le bord du toit, au-dessus du comptoir (sous l'avancée, la caméra ne la voyait pas),
    # lettres dorées
    ye = -(ap + 0.26)
    p.append(box("enseigne", (1.62, 0.07, 0.42), (0, ye, 3.02), "vertFonte", bevel=0.015))
    p.append(box("enseigneFond", (1.5, 0.03, 0.3), (0, ye - 0.035, 3.02), "vertFonteClair"))
    for sx in (-0.6, 0.6):
        p.append(box("enseignePatte", (0.05, 0.05, 0.2), (sx, ye + 0.02, 2.78), "vertFonte"))
    # lettres dorées à la feuille, peintes sur le fond vert (sprint 4 : plus de lettres lumineuses)
    p += EN.mots("enseigneTexte", "FLEURS", "FLOWERS", 0.21, (0, ye - 0.056, 3.02), "enseigneCreme", depth=0.012)  # crème sur vert : le laiton y manquait de contraste
    # lampe sous le toit
    p.append(cyl("suspension", 0.012, 0.3, (0, 0, 2.45), "noir", verts=4))
    p.append(glow("lampe", (0.26, 0.26, 0.22), (0, 0, 2.2), LAMPE))
    # dedans : un établi et de grands vases
    p.append(box("etabli", (1.1, 0.5, 0.7), (0, 0.45, 0.14 + 0.35), "boisClair", bevel=0.02))
    for j, u in enumerate((-0.36, 0, 0.36)):
        p += seau_fleuri(u, 0.45, 0.84, FLEURS[(j * 3 + 1) % len(FLEURS)], j + 2)
    # devant : gradin de bois à deux marches, seaux de fleurs
    p.append(box("gradin", (2.0, 0.42, 0.2), (0, -ap - 0.72, 0.1), "boisFonce", bevel=0.015))
    p.append(box("gradin", (2.0, 0.42, 0.44), (0, -ap - 0.3, 0.22), "boisFonce", bevel=0.015))
    for j in range(6):
        u = -0.82 + j * 0.33
        p += seau_fleuri(u, -ap - 0.72, 0.2, FLEURS[j % len(FLEURS)], j)
        p += seau_fleuri(u + 0.08, -ap - 0.3, 0.44, FLEURS[(j + 3) % len(FLEURS)], j + 1)
    return p


def roue_charrette(x, y, r=0.6):
    """roue de bois à huit rayons, cerclée de fer, dans le plan xz"""
    p = [torus("jante", r - 0.05, 0.05, (x, y, r), "boisFonce", rot=(math.pi / 2, 0, 0), major=16, minor=5),
         torus("cercle", r, 0.022, (x, y, r), "sombre", rot=(math.pi / 2, 0, 0), major=16, minor=4),
         cyl("moyeu", 0.1, 0.18, (x, y, r), "boisFonce", axis="Y", verts=8)]
    for k in range(4):
        p.append(box("rayon", (2 * r - 0.14, 0.05, 0.05), (x, y, r), "bois", rot=(0, k * math.pi / 4, 0)))
    return p


def charrette_fleurie():
    """charrette de marché : plateau à ridelles sur deux grandes roues, brancards posés sur une béquille, dais
    rayé, et des fleurs plein le plateau. Le timon pointe vers +x."""
    p = []
    L_, l, zp = 2.2, 1.1, 0.82
    p.append(box("plateau", (L_, l, 0.08), (0, 0, zp), "bois", bevel=0.02))
    for sy in (-1, 1):
        p += roue_charrette(-0.1, sy * (l / 2 + 0.12))
        for zz in (zp + 0.17, zp + 0.36):
            p.append(box("ridelle", (L_, 0.04, 0.12), (0, sy * (l / 2 - 0.02), zz), "boisClair"))
        for k in range(4):
            p.append(box("montant", (0.06, 0.06, 0.46), (-L_ / 2 + 0.06 + k * (L_ - 0.12) / 3, sy * (l / 2 - 0.02), zp + 0.25), "boisFonce"))
        # brancards
        p.append(tuyau("brancard", [(L_ / 2 - 0.2, sy * 0.4, zp - 0.06), (L_ / 2 + 0.7, sy * 0.36, zp - 0.1), (L_ / 2 + 1.25, sy * 0.3, zp - 0.02)], 0.04, col="boisFonce", seg=5))
    p.append(cyl("essieu", 0.04, l + 0.3, (-0.1, 0, 0.6), "sombre", axis="Y", verts=6))
    p.append(box("hayon", (0.04, l, 0.3), (-L_ / 2 + 0.02, 0, zp + 0.22), "boisClair"))
    p.append(box("traverse", (0.06, 0.74, 0.06), (L_ / 2 + 1.2, 0, zp - 0.03), "boisFonce"))
    for x in (L_ / 2 - 0.25, -L_ / 2 + 0.3):
        p.append(box("bequille", (0.07, 0.07, zp - 0.04), (x, 0, (zp - 0.04) / 2), "boisFonce"))
    # dais rayé sur quatre perches
    zt = zp + 1.5
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(cyl("perche", 0.025, 1.5, (sx * (L_ / 2 - 0.08), sy * (l / 2 - 0.04), zp + 0.75), "boisFonce", verts=5))
    bandes = 6
    for k in range(bandes):
        x = -L_ / 2 - 0.1 + (k + 0.5) * (L_ + 0.2) / bandes
        for sy in (-1, 1):
            p.append(box("toile", ((L_ + 0.2) / bandes, 0.78, 0.03), (x, sy * 0.36, zt + 0.1), "creme" if k % 2 else "rouge", rot=(sy * -0.3, 0, 0)))
            p.append(box("lambrequin", ((L_ + 0.2) / bandes, 0.02, 0.13), (x, sy * 0.735, zt - 0.07), "rouge" if k % 2 else "creme"))
    # le chargement : un gradin au fond, des seaux, des pots, une caisse de plants
    p.append(box("etagere", (L_ - 0.3, 0.4, 0.26), (0, 0.28, zp + 0.17), "plancheClaire"))
    for j in range(6):
        x = -0.8 + j * 0.32
        p += seau_fleuri(x, 0.28, zp + 0.3, FLEURS[(j + 2) % len(FLEURS)], j)
        p += seau_fleuri(x + 0.06, -0.22, zp + 0.04, FLEURS[(j + 5) % len(FLEURS)], j + 3, "terreCuite" if j % 2 else "zinc")
    # au pied : une caisse et deux pots
    p.append(box("caissette", (0.5, 0.36, 0.22), (-0.2, -1.05, 0.11), "planche", bevel=0.01))
    for j, u in enumerate((-0.33, -0.07)):
        p += bouquet(u, -1.05, 0.2, FLEURS[(j * 4) % len(FLEURS)], 0.14, j)
    p += seau_fleuri(0.45, -1.0, 0.0, "jaune", 1)
    p += seau_fleuri(0.8, -1.12, 0.0, "rose", 2, "terreCuite")
    return p


def caisse_oranger(fruits="orange"):
    """caisse à oranger : bac carré vert bouteille aux angles coiffés d'une boule d'or, un arbuste taillé en
    boule, piqué de fruits (ou de fleurs)"""
    c, h = 0.86, 0.72
    p = [box("bac", (c, c, h), (0, 0, 0.08 + h / 2), "vertFonte", bevel=0.015),
         box("terre", (c - 0.1, c - 0.1, 0.03), (0, 0, 0.08 + h), "ecorce"),
         cyl("tronc", 0.045, 0.8, (0, 0, 0.08 + h + 0.4), "ecorce", verts=6),
         sphere("boule", 0.56, (0, 0, 0.08 + h + 1.12), "vertFonce", subdiv=2, smooth=False),
         sphere("bouleClaire", 0.36, (0.2, -0.22, 0.08 + h + 1.36), "vert", subdiv=1, smooth=False)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("pied", (0.1, 0.1, 0.08 + h + 0.06), (sx * (c / 2 - 0.02), sy * (c / 2 - 0.02), (0.08 + h + 0.06) / 2), "vertFonte"))
            p.append(sphere("pomme", 0.06, (sx * (c / 2 - 0.02), sy * (c / 2 - 0.02), 0.08 + h + 0.11), "or", subdiv=1))
        p.append(box("panneau", (c - 0.26, c + 0.02, h - 0.26), (0, 0, 0.08 + h / 2), "vertFonteClair"))
        p.append(box("panneau", (c + 0.02, c - 0.26, h - 0.26), (0, 0, 0.08 + h / 2), "vertFonteClair"))
    rnd = random.Random(31 if fruits == "orange" else 47)
    for k in range(9):
        a, b_ = rnd.uniform(0, math.tau), rnd.uniform(-0.5, 1.1)
        rr = 0.56
        p.append(sphere("fruit", 0.06, (math.cos(a) * math.cos(b_) * rr, math.sin(a) * math.cos(b_) * rr, 0.08 + h + 1.12 + math.sin(b_) * rr), fruits, subdiv=1))
    return p


def emblemes(nom):
    """petit arbre au sommet d'un panneau de biome (autour de l'origine, pied en z = 0)"""
    if nom == "pinede":
        return [cyl("tronc", 0.04, 0.2, (0, 0, 0.1), "ecorce", verts=5),
                cyl("sapin", 0.3, 0.42, (0, 0, 0.38), "biomePinede", verts=7, r2=0.1),
                cyl("sapin", 0.22, 0.38, (0, 0, 0.66), "vertFonce", verts=7, r2=0.0),
                sphere("etoile", 0.06, (0.26, 0, 0.9), "jaune", subdiv=1, smooth=False)]
    if nom == "sakura":
        return [tuyau("tronc", [(0, 0, 0), (0.04, 0, 0.2), (-0.03, 0, 0.42)], 0.035, col="ecorce", seg=5),
                sphere("fleurs", 0.27, (-0.05, 0, 0.62), "biomeSakura", subdiv=1, smooth=False),
                sphere("fleurs", 0.19, (0.2, 0.04, 0.5), "rose", subdiv=1, smooth=False),
                sphere("fleurs", 0.16, (-0.24, -0.04, 0.46), "rose", subdiv=1, smooth=False)]
    if nom == "automne":
        return [cyl("tronc", 0.045, 0.4, (0, 0, 0.2), "ecorce", verts=5),
                sphere("houppier", 0.28, (0, 0, 0.62), "biomeAutomne", subdiv=1, smooth=False),
                sphere("houppier", 0.2, (0.22, 0.05, 0.5), "jaune", subdiv=1, smooth=False),
                sphere("houppier", 0.18, (-0.22, -0.05, 0.52), "orange", subdiv=1, smooth=False)]
    p = [tuyau("stipe", [(0, 0, 0), (0.05, 0, 0.25), (0.14, 0, 0.5), (0.18, 0, 0.7)], [0.05, 0.045, 0.04, 0.035], col="sable", seg=5)]
    for k in range(6):
        a = k * math.tau / 6
        pts = [(0.18, 0, 0.7), (0.18 + math.cos(a) * 0.2, math.sin(a) * 0.2, 0.78), (0.18 + math.cos(a) * 0.4, math.sin(a) * 0.4, 0.64)]
        p.append(tuyau("palme", pts, [0.03, 0.05, 0.012], col="vert" if k % 2 else "biomeCrique", seg=4))
    return p


def fleche_plate(sens, taille, mat):
    """flèche à plat dans le plan xz (face -y), pointe vers la droite, la gauche, le haut ou le bas"""
    bm = bmesh.new()
    t = taille
    pts = [(-t * 0.5, -t * 0.14), (0.0, -t * 0.14), (0.0, -t * 0.36), (t * 0.5, 0.0), (0.0, t * 0.36), (0.0, t * 0.14), (-t * 0.5, t * 0.14)]
    f = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in pts])
    bm.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    me = bpy.data.meshes.new("fleche")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("fleche", me)
    bpy.context.scene.collection.objects.link(ob)
    colorize(ob, mat=mat)
    ob.rotation_euler = (0, {"droite": 0.0, "haut": -math.pi / 2, "gauche": math.pi, "bas": math.pi / 2}[sens], 0)
    return ob


def panneau_biome(b):
    """poteau noir et or, un panneau à la couleur du biome (son nom dans les deux langues, une flèche), et un
    petit arbre du biome au sommet. Face avant vers -y."""
    larg, haut, zc = 3.0, 0.68, 2.35
    p = [box("socle", (0.46, 0.46, 0.26), (0, 0, 0.13), "pierreDoree", bevel=0.03),
         box("plinthe", (0.56, 0.56, 0.1), (0, 0, 0.05), "pierreDoreeOmbre", bevel=0.02),
         cyl("fut", 0.06, 2.75, (0, 0, 0.26 + 1.375), "noir", verts=8),
         cyl("bague", 0.085, 0.07, (0, 0, 0.36), "or", verts=8),
         cyl("bague", 0.085, 0.07, (0, 0, zc - haut / 2 - 0.12), "or", verts=8),
         cyl("chapiteau", 0.13, 0.08, (0, 0, 3.03), "or", verts=8, r2=0.18),
         box("panneau", (larg, 0.07, haut), (0, -0.07, zc), b["col"], bevel=0.02),
         box("dos", (larg - 0.1, 0.03, haut - 0.1), (0, -0.02, zc), "noir")]
    # sprint 4 : filets, flèche et lettres peints en crème (avant : filets et flèche lumineux, lettres blanches)
    for zz in (zc - haut / 2 + 0.05, zc + haut / 2 - 0.05):
        p.append(box("filet", (larg - 0.12, 0.02, 0.035), (0, -0.108, zz), "enseigneCreme"))
    cote = -1 if b["sens"] in ("gauche",) else 1          # la flèche du côté où elle pointe
    p.append(EN.peindre(put([fleche_plate(b["sens"], 0.46, "enseigneLettre")], (cote * (larg / 2 - 0.36), -0.112, zc))[0], "enseigneCreme"))
    p += EN.mots("biomeTexte", b["fr"], b["en"], 0.24, (-cote * 0.24, -0.112, zc), "enseigneCreme", depth=0.008)
    arbre = emblemes(b["id"])
    put(arbre, (0, 0, 3.07))
    return p + arbre


def garniture(Z, S):
    """tout ce qui garnit la place, sauf le sol : kiosque, charrette, caisses à oranger, panneaux des biomes"""
    def poser(pieces, x, z, rz=0.0):
        lx, ly, _ = Z.loc(x, z)
        put(pieces, (lx, ly, 0), rz)
        Z.deco += pieces
        return lx, ly

    # le kiosque regarde l'esplanade (vers l'est)
    lx, ly = poser(kiosque_fleurs(), *KIOSQUE, math.pi / 2)
    Z.tubes.append((1.66, 3.6, (lx, ly, 1.8)))
    Z.solide((0.9, 2.0, 0.5), (lx + 1.7, ly, 0.25))
    Z.lum(lx, ly, "chaud", 6.5, 0.9)
    # la charrette, à côté, timon vers le nord-est
    x, z, rz = CHARRETTE
    lx, ly = poser(charrette_fleurie(), x, z, rz)
    Z.solide((2.5, 1.7, 2.3), (lx, ly, 1.15), rz)
    Z.solide((1.3, 0.5, 0.75), (lx + math.cos(rz) * 1.7, ly + math.sin(rz) * 1.7, 0.4), rz)
    # les caisses à oranger, sur la ligne de pavés
    for k, (x, z) in enumerate(ORANGERS):
        lx, ly = poser(caisse_oranger("orange" if k % 2 == 0 else "blanc"), x, z, k * 0.7)
        Z.solide((0.9, 0.9, 2.3), (lx, ly, 1.15), k * 0.7)
    # les panneaux des biomes, tournés vers la caméra
    for b in BIOMES:
        lx, ly = poser(panneau_biome(b), b["x"], b["z"], VERS_CAMERA)
        Z.tubes.append((0.3, 3.1, (lx, ly, 1.55)))


# ------------------------------------------------------------------ la place

def place_centrale(Zone, GEN):
    Z = Zone("place", P["x"], P["z"])
    S = Sol(Z, GEN["routes"])
    x0, x1, z_sud, z_nord = esplanade(S)
    X0, X1, Z1 = promenade(S, x0, x1, z_sud, z_nord)
    marquage_paddock(Z, S)
    motif_sol(S)
    Z.plat += S.objets("solPlace")
    garniture(Z, S)

    # lampadaires sur la promenade : aux angles, de part et d'autre de l'entrée sud, derrière le paddock
    b = P["bordure"]
    entree = LAYOUT["portal"]["x"]
    zn = P["z"] - P["demiZ"]
    # (scripts/placements.py pose les bancs et les platanes entre eux)
    for x, z in ((X0 + 0.9, zn + 1.3), (X0 + 0.9, Z1 - 0.9), (entree - 4.0, Z1 - b / 2), (entree + 4.0, Z1 - b / 2),
                 ((PADDOCK["places"][1]["x"] + PADDOCK["places"][2]["x"]) / 2, Z1 - b / 2), (X1 - 0.9, Z1 - 0.9),
                 (X1 - 0.9, zn + 4.6)):   # sprint 6 : celui-ci était à 0,8 m de la route sud (zn + 3,4)
        lampadaire(Z, x, z)
    return Z.build(24)


# ------------------------------------------------------------------ le lion

def lion(sens=-1):
    """lion stylisé, debout, de profil le long du panneau (sens = −1 : il regarde vers −x). Posé sur z = 0.
    Sprint 5 : volumes arrondis (ellipsoïdes lissés, pattes en fuseaux, crinière en mèches) ; la version en
    blocs biseautés ressemblait de près à un chien en voxels (audit, § 2.5). Mêmes dimensions qu'avant."""
    s = sens
    p = [
        # corps, poitrail et arrière-train : trois ellipsoïdes qui se fondent
        sphere("corps", 0.5, (s * -0.05, 0, 0.86), "or", subdiv=2, scale=(1.2, 0.46, 0.52)),
        sphere("poitrail", 0.3, (s * 0.36, 0, 0.92), "or", subdiv=2, scale=(1.0, 0.75, 1.05)),
        sphere("croupe", 0.3, (s * -0.52, 0, 0.88), "or", subdiv=2, scale=(1.0, 0.74, 0.95)),
        # crinière : un volume plus sombre autour de la tête, et des mèches en couronne
        sphere("criniere", 0.4, (s * 0.62, 0, 1.12), "orFonce", subdiv=2, scale=(0.8, 0.62, 1.0)),
        # tête, museau, menton, truffe
        sphere("tete", 0.2, (s * 0.86, 0, 1.19), "or", subdiv=2, scale=(1.05, 0.85, 0.95)),
        sphere("museau", 0.11, (s * 1.03, 0, 1.11), "or", subdiv=2, scale=(1.15, 1.0, 0.8)),
        sphere("menton", 0.07, (s * 0.98, 0, 1.03), "or", subdiv=1, scale=(1.0, 0.9, 0.7)),
        sphere("truffe", 0.035, (s * 1.14, 0, 1.15), "orFonce", subdiv=1),
        # queue relevée et son toupet
        tuyau("queue", [(s * -0.72, 0, 0.92), (s * -0.95, 0, 0.98), (s * -1.12, 0, 1.2), (s * -1.1, 0, 1.46), (s * -0.95, 0, 1.6)],
              [0.05, 0.045, 0.04, 0.035, 0.035], "or", seg=8),
        sphere("toupet", 0.1, (s * -0.92, 0, 1.64), "orFonce", subdiv=2, scale=(1.0, 0.9, 1.2)),
    ]
    for k in range(9):
        a = math.radians(-70 + k * 30)
        p.append(sphere("meche", 0.12, (s * (0.62 - math.cos(a) * 0.3), 0, 1.12 + math.sin(a) * 0.38), "orFonce", subdiv=1,
                        scale=(0.9, 1.6, 1.1)))
    for sy in (-1, 1):
        p.append(sphere("oreille", 0.06, (s * 0.78, sy * 0.13, 1.37), "or", subdiv=1, scale=(0.7, 0.9, 1.0)))
        p.append(sphere("oeil", 0.022, (s * 0.98, sy * 0.1, 1.24), "orFonce", subdiv=1))
        # pattes avant (l'une avancée : il marche) en fuseaux, pieds ronds
        ax = 0.46 if sy > 0 else 0.3
        p.append(tuyau("patteAvant", [(s * ax, sy * 0.13, 0.82), (s * (ax + 0.02), sy * 0.13, 0.42), (s * (ax + 0.03), sy * 0.13, 0.1)],
                       [0.1, 0.075, 0.065], "or", seg=8))
        p.append(sphere("piedAvant", 0.09, (s * (ax + 0.07), sy * 0.13, 0.06), "or", subdiv=2, scale=(1.4, 1.0, 0.6)))
        # pattes arrière : cuisse ronde, jarret coudé, pied
        bx = -0.48 if sy > 0 else -0.64
        p.append(sphere("cuisse", 0.2, (s * bx, sy * 0.15, 0.68), "or", subdiv=2, scale=(1.0, 0.55, 1.25)))
        p.append(tuyau("jarret", [(s * bx, sy * 0.15, 0.58), (s * (bx - 0.09), sy * 0.15, 0.3), (s * (bx - 0.02), sy * 0.15, 0.1)],
                       [0.085, 0.065, 0.06], "or", seg=8))
        p.append(sphere("piedArriere", 0.085, (s * (bx + 0.03), sy * 0.15, 0.06), "or", subdiv=2, scale=(1.4, 1.0, 0.6)))
    return p


# ------------------------------------------------------------------ le panneau du CV

def bac_fleuri(x, y, long_):
    """bac de pierre garni de feuillage et de fleurs, au pied du socle"""
    p = [box("bac", (long_, 0.5, 0.42), (0, 0, 0.21), "pierreDoreeOmbre", bevel=0.03),
         box("terre", (long_ - 0.12, 0.38, 0.04), (0, 0, 0.42), "ecorce")]
    n = max(3, int(long_ / 0.34))
    for k in range(n):
        u = ((k + 0.5) / n - 0.5) * (long_ - 0.3)
        p.append(sphere("touffe", 0.19 + 0.03 * (k % 2), (u, 0.03 * (-1) ** k, 0.54), "vert" if k % 2 else "vertFonce", subdiv=1, scale=(1, 0.9, 0.8)))
        if k % 2 == 0:
            p.append(sphere("fleur", 0.07, (u + 0.1, -0.11, 0.7), ["rose", "jaune", "lavande", "rouge"][(k // 2) % 4], subdiv=1))
        else:
            p.append(sphere("fleur", 0.06, (u - 0.06, 0.1, 0.72), ["jaune", "rose", "blanc"][(k // 2) % 3], subdiv=1))
    put(p, (x, y, 0))
    return p


def pilier_ferronnerie(x, z0, z1, cote=0.5):
    """montant ajouré en fer : quatre cornières, des ceintures, des croisillons sur les deux grandes faces
    et une rosace dorée à chaque croisement"""
    p = []
    d = cote / 2
    h = z1 - z0
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("corniere", (0.07, 0.07, h), (x + sx * d, sy * d, z0 + h / 2), FER))
    n = 5
    pas = h / n
    for k in range(n + 1):
        zz = z0 + k * pas
        for sy in (-1, 1):
            p.append(box("ceinture", (cote + 0.07, 0.05, 0.06), (x, sy * d, zz), FER))
        for sx in (-1, 1):
            p.append(box("ceinture", (0.05, cote + 0.07, 0.06), (x + sx * d, 0, zz), FER))
    diag = math.hypot(cote, pas)
    ang = math.atan2(pas, cote)
    for k in range(n):
        zz = z0 + (k + 0.5) * pas
        for sy in (-1, 1):
            for sens in (-1, 1):
                p.append(box("croisillon", (diag, 0.03, 0.035), (x, sy * d, zz), FER, rot=(0, sens * ang, 0)))
            p.append(box("rosace", (0.11, 0.05, 0.11), (x, sy * (d + 0.012), zz), "or", rot=(0, math.pi / 4, 0)))
    return p


def projecteur(x, cote, z):
    """projecteur au bout d'un bras, au-dessus de l'affiche ; cote = −1 : face sud, +1 : face nord"""
    y0, y1 = cote * 0.3, cote * 1.15
    p = [tuyau("bras", [(x, y0, z), (x, cote * 0.7, z + 0.32), (x, y1, z + 0.36)], 0.03, FER, seg=6),
         box("tete", (0.36, 0.26, 0.2), (x, y1, z + 0.26), "noir", bevel=0.03, rot=(cote * -0.5, 0, 0)),
         box("visiere", (0.4, 0.1, 0.03), (x, y1 + cote * 0.13, z + 0.39), "or", rot=(cote * -0.5, 0, 0)),
         glow("feu", (0.28, 0.05, 0.14), (x, y1 - cote * 0.1, z + 0.19), LAMPE, rot=(cote * -0.5, 0, 0))]
    return p


def panneau_cv(Zone):
    """le CV en grand, lisible depuis la voiture, des deux côtés : face sud vers la route et l'esplanade, face
    nord vers la plage. Il est au nord de la route : l'esplanade reste libre et il ne cache rien quand la
    caméra regarde vers le sud. L'image garde le format de l'affiche d'origine (3:2) ; avec les montants, l'ensemble fait 9 m."""
    a = LAYOUT["affiches"]["cv"]
    Z = Zone("cv", a["x"], a["z"])
    rz = math.radians(a["angle"])
    W, H = 7.5, 5.0
    z_marche, z_socle, z_corniche = 0.16, 0.98, 1.12
    zb = z_corniche + 0.22          # bas de l'image
    zc = zb + H / 2
    zt = zb + H                     # haut de l'image
    xp = W / 2 + 0.52               # axe des montants
    dur, deco = [], []

    # emmarchement et socle en pierre dorée : deux assises, des joints, une corniche claire
    dur.append(box("marche", (W + 2.7, 2.6, z_marche), (0, 0, z_marche / 2), "pierreDoreeOmbre", bevel=0.03))
    dur.append(box("socle", (W + 0.5, 1.2, z_socle - z_marche), (0, 0, (z_socle + z_marche) / 2), "pierreDoree", bevel=0.02))
    deco.append(box("plinthe", (W + 0.62, 1.32, 0.2), (0, 0, z_marche + 0.1), "pierreDoreeOmbre", bevel=0.02))
    deco.append(box("corniche", (W + 0.7, 1.4, z_corniche - z_socle), (0, 0, (z_socle + z_corniche) / 2), "creme", bevel=0.03))
    zj = (z_marche + 0.2 + z_socle) / 2
    deco.append(box("jointLit", (W + 0.52, 1.215, 0.025), (0, 0, zj), "pierreDoreeOmbre"))
    n = 6
    for assise, (za, zb_) in enumerate(((z_marche + 0.2, zj), (zj, z_socle))):
        for k in range(n + assise):
            u = ((k + (0.5 if not assise else 0.0)) / n - 0.5) * (W + 0.5)
            if abs(u) < (W + 0.5) / 2 - 0.2:
                deco.append(box("joint", (0.025, 1.215, zb_ - za), (u, 0, (za + zb_) / 2), "pierreDoreeOmbre"))
    # dés de pierre sous les montants, coiffés d'une tablette
    for sx in (-1, 1):
        dur.append(box("de", (1.0, 1.5, z_corniche + 0.1 - z_marche), (sx * xp, 0, (z_corniche + 0.1 + z_marche) / 2), "pierreDoree", bevel=0.04))
        deco.append(box("tablette", (1.14, 1.64, 0.1), (sx * xp, 0, z_corniche + 0.15), "creme", bevel=0.03))
        deco.append(box("baseDe", (1.1, 1.6, 0.22), (sx * xp, 0, z_marche + 0.11), "pierreDoreeOmbre", bevel=0.02))
    # bacs fleuris devant le socle, côté esplanade ; le milieu reste libre pour s'approcher
    for sx in (-1, 1):
        deco += bac_fleuri(sx * 2.25, -0.9, 2.4)

    # montants en fer forgé, boules dorées au sommet
    z_haut = zt + 0.5
    for sx in (-1, 1):
        deco += pilier_ferronnerie(sx * xp, z_corniche + 0.2, z_haut)
        deco.append(box("sabot", (0.66, 0.66, 0.12), (sx * xp, 0, z_corniche + 0.26), "or", bevel=0.02))
        deco.append(box("chapiteau", (0.7, 0.7, 0.12), (sx * xp, 0, z_haut + 0.06), FER, bevel=0.02))
        deco.append(cyl("colBoule", 0.1, 0.14, (sx * xp, 0, z_haut + 0.19), "or", verts=8))
        deco.append(sphere("boule", 0.2, (sx * xp, 0, z_haut + 0.42), "or", subdiv=2))
    # cadre de l'affiche : fond anthracite, filet doré sur les deux faces
    ep = 0.3
    deco.append(box("cadre", (W + 0.34, ep, H + 0.34), (0, 0, zc), FER, bevel=0.03))
    for sy in (-1, 1):
        y = sy * (ep / 2 + 0.005)
        for zz in (zb - 0.08, zt + 0.08):
            deco.append(box("filet", (W + 0.26, 0.04, 0.07), (0, y, zz), "or"))
        for xx in (-W / 2 - 0.08, W / 2 + 0.08):
            deco.append(box("filet", (0.07, 0.04, H + 0.26), (xx, y, zc), "or"))
    # traverse haute : une poutre, un filet d'or, des volutes simples aux angles
    z_poutre = zt + 0.36
    deco.append(box("poutre", (2 * xp + 0.9, 0.5, 0.3), (0, 0, z_poutre), FER, bevel=0.04))
    deco.append(box("filetPoutre", (2 * xp + 0.94, 0.54, 0.05), (0, 0, z_poutre + 0.02), "or"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            deco.append(cyl("volute", 0.11, 0.05, (sx * xp, sy * 0.26, z_poutre), "or", axis="Y", verts=10))
    # piédestal et lion doré
    z_ped = z_poutre + 0.15
    deco.append(box("piedestalBas", (2.9, 0.86, 0.14), (0, 0, z_ped + 0.07), "pierreDoreeOmbre", bevel=0.02))
    deco.append(box("piedestal", (2.6, 0.7, 0.3), (0, 0, z_ped + 0.29), "pierreDoree", bevel=0.03))
    deco.append(box("piedestalHaut", (2.74, 0.8, 0.08), (0, 0, z_ped + 0.48), "creme", bevel=0.02))
    bete = lion(-1)
    put(bete, (0.1, 0, z_ped + 0.52))
    deco += bete
    # trois projecteurs par face
    for cote in (-1, 1):
        for xx in (-W / 3, 0, W / 3):
            deco += projecteur(xx, cote, z_poutre + 0.1)

    images = [image_plane("imageAffiche__cv", W, H, (0, -ep / 2 - 0.012, zc)),
              image_plane("imageDos__cv", W, H, (0, ep / 2 + 0.012, zc), rot=(0, 0, math.pi))]
    put(dur + deco + images, (0, 0, 0), rz)
    Z.dur += dur
    Z.deco += deco
    Z.images += images

    def t(x, y):
        return (math.cos(rz) * x - math.sin(rz) * y, math.sin(rz) * x + math.cos(rz) * y)

    Z.solide((W + 2.7, 2.6, z_marche), (*t(0, 0), z_marche / 2), rz)
    Z.solide((2 * xp + 1.0, 1.5, z_corniche + 0.1), (*t(0, 0), (z_corniche + 0.1) / 2), rz)
    Z.solide((2 * xp + 0.7, 0.6, z_haut), (*t(0, 0), z_haut / 2), rz)
    # la lumière des projecteurs au pied du panneau, des deux côtés
    for cote in (-1, 1):
        Z.lum(*t(0, cote * 2.6), "or", 7.5, 1.0)
        for xx in (-3.2, 3.2):
            Z.lum(*t(xx, cote * 2.2), "or", 5.0, 0.7)
    # on lit le CV des deux côtés : un point devant chaque face
    Z.points.append(("Cv", (*t(0, -2.9), 0.4)))
    Z.points.append(("Cv", (*t(0, 2.3), 0.4)))
    return Z.build(15, 9)


def zones(Zone, GEN):
    materiau_repli(LAMPE)
    return [place_centrale(Zone, GEN), panneau_cv(Zone)]
