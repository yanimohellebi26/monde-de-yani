"""
La place centrale, dans l'esprit de la place Bellecour à Lyon : une esplanade ocre, plate, sans rien au
milieu, bordée d'une promenade de pavés gris ; au bord nord, le grand panneau du CV sur son socle de pierre
dorée, coiffé d'un lion ; au sud-est, les quatre places du paddock.

Appelé par blender/decor.py (qui fournit sa classe Zone et les tronçons de route de genere.json) :

    racines = place.zones(Zone, GEN)

Deux racines : « place » (le sol, les marquages, les lampadaires) et « cv » (le panneau, avec ses plans
d'image et ses points d'interaction, comme l'ancien panneau).

Tout le sol est au même niveau (2 cm), bord à bord : rien ne se superpose, donc rien ne scintille. Le goudron
des routes passe au-dessus (3,5 cm et plus). La place n'a ni marche ni bordure haute : on y entre en voiture,
à pied ou en patins sans rien sentir.
"""
import math
import random

import bmesh
import bpy

from formes import tuyau
from lib import (LAYOUT, box, colorize, cyl, glow, image_plane, materiau_repli, put, sphere, texte)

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


def emprise_paddock():
    """rectangle du jeu (x0, z0, x1, z1) occupé par les places de parking, avec un peu de marge à l'entrée"""
    l, L_ = PADDOCK["largeur"], PADDOCK["longueur"]
    xs = [p["x"] for p in PADDOCK["places"]]
    zs = [p["z"] for p in PADDOCK["places"]]
    return min(xs) - l / 2 - 0.45, min(zs) - L_ / 2 - 0.6, max(xs) + l / 2, max(zs) + L_ / 2


def esplanade(S):
    """le sol ocre : de grands champs de 4 m séparés par des bandes claires, deux tons d'ocre en damier discret.
    Le paddock est d'un seul ton, sans bandes : seuls ses traits blancs s'y lisent."""
    x0, x1 = P["x"] - P["demiX"] + P["bordure"], P["x"] + P["demiX"] - P["bordure"]
    z_sud = P["z"] + P["demiZ"] - P["bordure"]
    z_nord = P["z"] - P["demiZ"] - 2.5          # jusque sous le goudron de la route du nord
    pas, bande = 4.0, 0.26
    gx = [x0 + k * pas for k in range(1, int(round((x1 - x0) / pas)))]       # axes des bandes nord-sud
    gz = []
    while z_sud - (len(gz) + 1) * pas > z_nord + 0.5:
        gz.append(z_sud - (len(gz) + 1) * pas)                                # axes des bandes est-ouest
    px0, pz0, px1, pz1 = emprise_paddock()
    px1, pz1 = max(px1, x1), max(pz1, z_sud)
    # le ton uni va jusqu'aux bandes claires qui encadrent le paddock : pas de demi-champ plus sombre à côté
    px0 = max([g for g in gx if g <= px0], default=x0 - bande / 2) + bande / 2
    pz0 = max([g for g in gz if g <= pz0], default=z_nord - bande / 2) + bande / 2

    def coupes(a, b, axes, extra):
        c = {a, b} | {v for v in extra if a < v < b}
        for g in axes:
            c |= {g - bande / 2, g + bande / 2}
        return sorted(c)

    cx, cz = coupes(x0, x1, gx, (px0,)), coupes(z_nord, z_sud, gz, (pz0,))
    for a, b in zip(cx, cx[1:]):
        for c, d in zip(cz, cz[1:]):
            mx, mz = (a + b) / 2, (c + d) / 2
            if px0 < mx < px1 and pz0 < mz < pz1:
                col = "ocre"
            elif any(abs(mx - g) < bande / 2 for g in gx) or any(abs(mz - g) < bande / 2 for g in gz):
                col = "ocreLigne"
            else:
                col = "ocre" if (sum(g < mx for g in gx) + sum(g < mz for g in gz)) % 2 else "ocre2"
            S.rect(a, c, b, d, col)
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


# ------------------------------------------------------------------ la place

def place_centrale(Zone, GEN):
    Z = Zone("place", P["x"], P["z"])
    S = Sol(Z, GEN["routes"])
    x0, x1, z_sud, z_nord = esplanade(S)
    X0, X1, Z1 = promenade(S, x0, x1, z_sud, z_nord)
    marquage_paddock(Z, S)
    Z.plat += S.objets("solPlace")

    # lampadaires sur la promenade : aux angles, de part et d'autre de l'entrée sud, derrière le paddock
    b = P["bordure"]
    entree = LAYOUT["portal"]["x"]
    zn = P["z"] - P["demiZ"]
    # (scripts/placements.py pose les bancs et les platanes entre eux)
    for x, z in ((X0 + 0.9, zn + 1.3), (X0 + 0.9, Z1 - 0.9), (entree - 3.4, Z1 - b / 2), (entree + 3.4, Z1 - b / 2),
                 ((PADDOCK["places"][1]["x"] + PADDOCK["places"][2]["x"]) / 2, Z1 - b / 2), (X1 - 0.9, Z1 - 0.9),
                 (X1 - 0.9, zn + 3.4)):
        lampadaire(Z, x, z)
    return Z.build(24)


# ------------------------------------------------------------------ le lion

def lion(sens=-1):
    """lion stylisé, debout, de profil le long du panneau (sens = −1 : il regarde vers −x). Posé sur z = 0."""
    s = sens
    p = [
        # corps et arrière-train
        box("corps", (1.1, 0.44, 0.5), (s * -0.05, 0, 0.84), "or", bevel=0.12),
        box("croupe", (0.5, 0.42, 0.5), (s * -0.5, 0, 0.82), "or", bevel=0.14),
        # crinière : un bloc à facettes autour du cou, plus sombre
        sphere("criniere", 0.44, (s * 0.5, 0, 1.0), "orFonce", subdiv=1, scale=(0.92, 0.9, 1.12), smooth=False),
        box("nuque", (0.34, 0.42, 0.3), (s * 0.58, 0, 1.36), "orFonce", bevel=0.09),
        # tête, museau, truffe, oreilles
        box("tete", (0.36, 0.34, 0.34), (s * 0.84, 0, 1.2), "or", bevel=0.08),
        box("museau", (0.22, 0.22, 0.18), (s * 1.02, 0, 1.11), "or", bevel=0.05),
        box("truffe", (0.06, 0.1, 0.06), (s * 1.13, 0, 1.17), "orFonce"),
        # queue relevée et son toupet
        tuyau("queue", [(s * -0.7, 0, 0.92), (s * -0.95, 0, 0.98), (s * -1.12, 0, 1.2), (s * -1.1, 0, 1.46), (s * -0.95, 0, 1.6)],
              [0.055, 0.05, 0.045, 0.04, 0.04], "or", seg=6),
        sphere("toupet", 0.11, (s * -0.9, 0, 1.64), "orFonce", subdiv=1, smooth=False),
    ]
    for sy in (-1, 1):
        p.append(box("oreille", (0.08, 0.1, 0.11), (s * 0.74, sy * 0.15, 1.4), "or", bevel=0.02))
        # pattes avant (l'une avancée : il marche), cuisses, jarrets, pieds
        ax = 0.5 if sy > 0 else 0.34
        p.append(box("patteAvant", (0.16, 0.15, 0.62), (s * ax, sy * 0.14, 0.38), "or", bevel=0.04))
        p.append(box("piedAvant", (0.25, 0.17, 0.1), (s * (ax + 0.05), sy * 0.14, 0.05), "or", bevel=0.03))
        bx = -0.5 if sy > 0 else -0.66
        p.append(box("cuisse", (0.32, 0.15, 0.42), (s * bx, sy * 0.16, 0.6), "or", bevel=0.06, rot=(0, s * 0.25, 0)))
        p.append(box("jarret", (0.14, 0.13, 0.42), (s * (bx - 0.04), sy * 0.16, 0.26), "or", bevel=0.03))
        p.append(box("piedArriere", (0.24, 0.16, 0.1), (s * (bx + 0.02), sy * 0.16, 0.05), "or", bevel=0.03))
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
    """le CV en grand, lisible depuis la voiture, des deux côtés : face sud vers l'esplanade, face nord vers
    la route. L'image garde le format de l'affiche d'origine (3:2) ; avec les montants, l'ensemble fait 9 m."""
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
