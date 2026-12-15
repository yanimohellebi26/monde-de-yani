"""
Meubles et objets d'intérieur. Chaque fonction construit autour de l'origine, posée au sol (z = 0),
la face avant tournée vers -y, et renvoie (pièces, collisions) où collisions = [(taille, centre)].
"""
import math
import random

from lib import box, cyl, sphere, torus, glow, texte, image_plane

R = random.Random(5)
PI = math.pi

LIVRES = ["rouge", "bleu", "vert", "jaune", "orange", "violet", "bleuNuit", "vertFonce", "brique", "creme", "turquoise",
          "rose", "boisFonce", "saumon", "or", "ardoise"]
MANGAS = ["rouge", "jaune", "bleu", "blanc", "noir", "rose", "orange", "turquoise", "violet", "vertClair"]


def rangee_livres(x0, x1, y, z, prof, hmax, couleurs):
    p = []
    x = x0
    while True:
        bw = R.uniform(0.045, 0.1)
        if x + bw > x1:
            break
        bh = R.uniform(0.62, 0.98) * hmax
        bd = prof * R.uniform(0.75, 0.95)
        if R.random() < 0.06 and x + 0.3 < x1:
            # petite pile couchée
            for k in range(R.randint(2, 4)):
                p.append(box("livre", (0.26, bd, 0.05), (x + 0.15, y - (prof - bd) / 2, z + 0.025 + k * 0.05), R.choice(couleurs)))
            x += 0.32
            continue
        p.append(box("livre", (bw * 0.9, bd, bh), (x + bw / 2, y - (prof - bd) / 2, z + bh / 2), R.choice(couleurs)))
        x += bw
    return p


def etagere(w=2.4, h=2.5, prof=0.45, niveaux=5, couleurs=LIVRES, bois="boisFonce", remplir=0.92):
    p = []
    p.append(box("cote", (0.08, prof, h), (-w / 2 + 0.04, 0, h / 2), bois))
    p.append(box("cote", (0.08, prof, h), (w / 2 - 0.04, 0, h / 2), bois))
    p.append(box("dos", (w, 0.04, h), (0, prof / 2 - 0.02, h / 2), bois))
    p.append(box("chapeau", (w + 0.12, prof + 0.06, 0.08), (0, 0, h + 0.04), bois, bevel=0.02))
    p.append(box("plinthe", (w, prof, 0.1), (0, 0, 0.05), bois))
    pas = (h - 0.1) / niveaux
    for i in range(niveaux):
        z = 0.1 + i * pas
        p.append(box("tablette", (w - 0.1, prof - 0.04, 0.04), (0, 0, z), bois))
        if R.random() < remplir:
            fin = w / 2 - 0.08 - (R.uniform(0.2, 0.7) if R.random() < 0.35 else 0)
            p += rangee_livres(-w / 2 + 0.08, fin, 0.0, z + 0.02, prof * 0.85, pas - 0.1, couleurs)
    return p, [((w, prof, h), (0, 0, h / 2))]


def table(w=1.8, d=0.9, h=0.78, bois="bois", pieds="boisFonce"):
    p = [box("plateau", (w, d, 0.07), (0, 0, h - 0.035), bois, bevel=0.025)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("pied", (0.08, 0.08, h - 0.07), (sx * (w / 2 - 0.1), sy * (d / 2 - 0.1), (h - 0.07) / 2), pieds))
    return p, [((w, d, h), (0, 0, h / 2))]


def chaise(col="boisFonce", assise="rouge"):
    p = [box("assise", (0.46, 0.46, 0.07), (0, 0, 0.46), assise, bevel=0.02),
         box("dossier", (0.46, 0.06, 0.5), (0, 0.2, 0.75), col, bevel=0.02)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("pied", (0.05, 0.05, 0.43), (sx * 0.19, sy * 0.19, 0.215), col))
    return p, [((0.46, 0.46, 0.9), (0, 0, 0.45))]


def fauteuil(col="cuir", coussin="rouge"):
    p = [box("base", (0.95, 0.85, 0.4), (0, 0, 0.25), col, bevel=0.08, seg=3),
         box("dossier", (0.95, 0.25, 0.65), (0, 0.32, 0.6), col, bevel=0.09, seg=3),
         box("bras", (0.2, 0.85, 0.32), (-0.42, 0, 0.55), col, bevel=0.08, seg=3),
         box("bras", (0.2, 0.85, 0.32), (0.42, 0, 0.55), col, bevel=0.08, seg=3),
         box("coussin", (0.62, 0.6, 0.12), (0, -0.05, 0.5), coussin, bevel=0.05, seg=3)]
    return p, [((0.95, 0.85, 0.9), (0, 0, 0.45))]


def canape(w=1.9, col="bleuNuit", coussin="bleu"):
    p = [box("base", (w, 0.9, 0.42), (0, 0, 0.26), col, bevel=0.08, seg=3),
         box("dossier", (w, 0.25, 0.6), (0, 0.33, 0.6), col, bevel=0.09, seg=3)]
    for sx in (-1, 1):
        p.append(box("bras", (0.22, 0.9, 0.3), (sx * (w / 2 - 0.11), 0, 0.55), col, bevel=0.08, seg=3))
    n = 2 if w < 2.2 else 3
    cw = (w - 0.5) / n
    for i in range(n):
        p.append(box("coussin", (cw - 0.04, 0.62, 0.12), (-w / 2 + 0.25 + cw * (i + 0.5), -0.05, 0.52), coussin, bevel=0.05, seg=3))
    return p, [((w, 0.9, 0.9), (0, 0, 0.45))]


def tapis(w, d, col="rouge", bord="or"):
    return [box("tapis", (w, d, 0.02), (0, 0, 0.01), bord),
            box("tapis", (w - 0.2, d - 0.2, 0.025), (0, 0, 0.0125), col)], []


def plante(h=1.1, pot="brique", feuille="vert", r=0.42):
    p = [cyl("pot", 0.2 * r / 0.42 + 0.06, 0.36, (0, 0, 0.18), pot, r2=0.26 * r / 0.42 + 0.06, verts=12, bevel=0.02)]
    p.append(cyl("terre", 0.2 * r / 0.42 + 0.03, 0.03, (0, 0, 0.35), "boisFonce", verts=12))
    p.append(cyl("tige", 0.03, h - 0.4, (0, 0, 0.2 + (h - 0.4) / 2), "ecorce", verts=6))
    for k in range(5):
        a = k / 5 * 2 * PI + R.random()
        rr = r * R.uniform(0.55, 0.8)
        p.append(sphere("feuilles", rr, (math.cos(a) * r * 0.45, math.sin(a) * r * 0.45, h - 0.15 + R.uniform(-0.15, 0.15)), feuille, subdiv=1, smooth=False))
    p.append(sphere("feuilles", r * 0.75, (0, 0, h + 0.1), feuille, subdiv=1, smooth=False))
    return p, [((0.5, 0.5, h), (0, 0, h / 2))]


def lampe_bureau(abat="vertFonce"):
    return [cyl("pied", 0.1, 0.03, (0, 0, 0.015), "or", verts=12),
            cyl("tige", 0.015, 0.38, (0, 0, 0.2), "or", verts=6),
            cyl("abat", 0.16, 0.16, (0, 0, 0.42), abat, r2=0.08, verts=14),
            sphere("ampoule", 0.06, (0, 0, 0.36), mat="emissiveOrangeRadialGradient", subdiv=1)], []


def podium():
    """podium 1-2-3 avec trois gros livres debout"""
    p = []
    cols = [("or", 0.9, 0), ("metal", 0.6, -1.05), ("orange", 0.4, 1.05)]
    for i, (c, h, x) in enumerate(cols):
        p.append(box("marche", (1.0, 1.0, h), (x, 0, h / 2), c, bevel=0.05))
        p.append(texte("num", str(i + 1), 0.42, (x, -0.52, h / 2), col="blanc", depth=0.05))
        lc = ["rouge", "bleu", "vertFonce"][i]
        p.append(box("livreGeant", (0.6, 0.2, 0.8), (x, 0, h + 0.4), lc, bevel=0.03))
        p.append(box("pages", (0.56, 0.16, 0.76), (x, 0.03, h + 0.4), "papier"))
        p.append(box("titre", (0.4, 0.02, 0.08), (x, -0.105, h + 0.55), "or"))
    return p, [((3.1, 1.0, 1.7), (0, 0, 0.85))]


def echelle(h=2.6):
    p = []
    for sx in (-1, 1):
        p.append(box("montant", (0.05, 0.05, h), (sx * 0.22, 0, h / 2), "bois"))
    for k in range(int(h / 0.3)):
        p.append(cyl("barreau", 0.02, 0.44, (0, 0, 0.25 + k * 0.3), "bois", axis="X", verts=6))
    return p, []


def globe():
    return [cyl("pied", 0.15, 0.05, (0, 0, 0.025), "boisFonce", verts=12),
            cyl("tige", 0.025, 0.7, (0, 0, 0.4), "or", verts=6),
            sphere("globe", 0.26, (0, 0, 0.95), "bleu", subdiv=2),
            sphere("continent", 0.12, (0.13, -0.12, 1.0), "vert", subdiv=1, scale=(1, 0.6, 1.3)),
            sphere("continent", 0.1, (-0.16, -0.05, 0.9), "vert", subdiv=1, scale=(1, 0.8, 1.2)),
            torus("meridien", 0.3, 0.015, (0, 0, 0.95), "or", rot=(PI / 2, 0, 0.4), major=24, minor=4)], [((0.6, 0.6, 1.2), (0, 0, 0.6))]


# ---------------------------------------------------------------- cinéma

def siege(col="rouge"):
    p = [box("assise", (0.56, 0.55, 0.16), (0, -0.04, 0.42), col, bevel=0.05, seg=2),
         box("dossier", (0.56, 0.14, 0.72), (0, 0.24, 0.72), col, bevel=0.06, seg=2),
         box("socle", (0.3, 0.4, 0.34), (0, 0.05, 0.17), "sombre")]
    for sx in (-1, 1):
        p.append(box("accoudoir", (0.08, 0.55, 0.08), (sx * 0.31, 0, 0.62), "sombre", bevel=0.02))
    return p


def rangee_sieges(n, col="rouge"):
    p = []
    for i in range(n):
        x = (i - (n - 1) / 2) * 0.64
        for o in siege(col):
            o.location.x += x
            p.append(o)
    return p, [((n * 0.64, 0.7, 1.1), (0, 0.04, 0.55))]


def stand_popcorn():
    p = [box("comptoir", (1.8, 0.7, 1.0), (0, 0, 0.5), "rouge", bevel=0.04),
         box("plateau", (1.9, 0.8, 0.06), (0, 0, 1.03), "blanc", bevel=0.02)]
    for k in range(4):
        p.append(box("rayure", (0.12, 0.02, 0.9), (-0.6 + k * 0.4, -0.36, 0.5), "blanc"))
    p.append(box("machine", (0.6, 0.45, 0.06), (0.4, 0, 1.1), "rouge"))
    p.append(box("vitrine", (0.56, 0.41, 0.55), (0.4, 0, 1.4), "ciel"))
    p.append(box("toit", (0.64, 0.49, 0.1), (0.4, 0, 1.72), "rouge", bevel=0.02))
    for k in range(14):
        p.append(sphere("popcorn", 0.05, (0.4 + R.uniform(-0.2, 0.2), R.uniform(-0.15, 0.15), 1.2 + R.uniform(0, 0.18)), "jaune", subdiv=1, smooth=False))
    for k in range(3):
        p.append(cyl("cornet", 0.07, 0.2, (-0.5 + k * 0.22, 0.1, 1.16), "rouge", r2=0.09, verts=10))
    return p, [((1.9, 0.8, 1.2), (0, 0, 0.6))]


def rideaux(h=3.4):
    p = []
    for k in range(5):
        p.append(cyl("pli", 0.13, h, (k * 0.2, 0, h / 2), "rouge", verts=8))
    return p, []


# ---------------------------------------------------------------- disquaire

def bac_disques(n=9):
    p = [box("bac", (0.9, 0.5, 0.32), (0, 0, 0.16), "boisClair", bevel=0.02)]
    for k in range(n):
        c = R.choice(LIVRES)
        o = box("pochette", (0.8, 0.02, 0.32), (0, -0.2 + k * 0.045, 0.36), c)
        o.rotation_euler.x = -0.35
        p.append(o)
    return p


def table_bacs():
    p, c = table(2.0, 0.9, 0.75, "boisClair", "boisFonce")
    for x in (-0.48, 0.48):
        for o in bac_disques():
            o.location.x += x
            o.location.z += 0.78
            p.append(o)
    return p, c


def platine(scale=1.0, plinthe="boisClair"):
    s = scale
    return [box("plinthe", (0.9 * s, 0.7 * s, 0.14 * s), (0, 0, 0.07 * s), plinthe, bevel=0.02 * s),
            cyl("plateau", 0.3 * s, 0.03 * s, (-0.1 * s, 0, 0.155 * s), "metal", verts=20),
            cyl("vinyle", 0.29 * s, 0.02 * s, (-0.1 * s, 0, 0.18 * s), "noir", verts=24),
            cyl("etiquette", 0.09 * s, 0.022 * s, (-0.1 * s, 0, 0.182 * s), "rouge", verts=12),
            cyl("axeBras", 0.04 * s, 0.12 * s, (0.3 * s, 0.22 * s, 0.2 * s), "chrome", verts=8),
            box("bras", (0.04 * s, 0.42 * s, 0.03 * s), (0.25 * s, 0.03 * s, 0.25 * s), "chrome", rot=(0, 0, 0.35)),
            box("tete", (0.07 * s, 0.09 * s, 0.03 * s), (0.18 * s, -0.17 * s, 0.24 * s), "noir", rot=(0, 0, 0.35))], []


def enceinte(h=1.1):
    return [box("caisse", (0.5, 0.45, h), (0, 0, h / 2), "noir", bevel=0.03),
            cyl("hp", 0.17, 0.04, (0, -0.23, h * 0.35), "ardoise", axis="Y", verts=16),
            cyl("hp", 0.09, 0.04, (0, -0.23, h * 0.75), "ardoise", axis="Y", verts=12),
            cyl("cache", 0.06, 0.05, (0, -0.24, h * 0.35), "gris", axis="Y", verts=10)], [((0.5, 0.45, h), (0, 0, h / 2))]


def jukebox():
    return [box("corps", (1.0, 0.6, 1.2), (0, 0, 0.6), "rouge", bevel=0.05),
            cyl("dome", 0.5, 0.6, (0, 0, 1.2), "rouge", axis="Y", verts=20),
            cyl("vitre", 0.38, 0.62, (0, 0, 1.2), mat="emissiveOrangeRadialGradient", axis="Y", verts=20),
            glow("bande", (0.08, 0.62, 1.1), (-0.42, 0, 0.6), "emissivePurpleRadialGradient"),
            glow("bande", (0.08, 0.62, 1.1), (0.42, 0, 0.6), "emissivePurpleRadialGradient"),
            box("grille", (0.6, 0.02, 0.5), (0, -0.31, 0.45), "or")], [((1.0, 0.6, 1.7), (0, 0, 0.85))]


# ---------------------------------------------------------------- musée

def cadre_dore(w, h, ep=0.1):
    return [box("cadre", (w + 0.24, ep, 0.12), (0, 0, h / 2 + 0.06), "or", bevel=0.02),
            box("cadre", (w + 0.24, ep, 0.12), (0, 0, -h / 2 - 0.06), "or", bevel=0.02),
            box("cadre", (0.12, ep, h), (-w / 2 - 0.06, 0, 0), "or", bevel=0.02),
            box("cadre", (0.12, ep, h), (w / 2 + 0.06, 0, 0), "or", bevel=0.02)]


def cimaise(w=3.4, h=2.4, col="blanc"):
    p = [box("panneau", (w, 0.22, h), (0, 0, h / 2), col, bevel=0.03),
         box("socle", (w + 0.1, 0.3, 0.12), (0, 0, 0.06), "pierreFonce")]
    return p, [((w, 0.3, h), (0, 0, h / 2))]


def socle_sculpture(kind, col):
    p = [box("socle", (0.6, 0.6, 1.0), (0, 0, 0.5), "blanc", bevel=0.03),
         box("chapeau", (0.7, 0.7, 0.06), (0, 0, 1.03), "pierre", bevel=0.02)]
    if kind == "boule":
        p.append(sphere("sculpture", 0.28, (0, 0, 1.34), col, subdiv=3))
    elif kind == "anneau":
        p.append(torus("sculpture", 0.26, 0.08, (0, 0, 1.4), col, rot=(PI / 2, 0, 0.3)))
    else:
        for k in range(4):
            o = box("sculpture", (0.34 - k * 0.06, 0.34 - k * 0.06, 0.16), (0, 0, 1.14 + k * 0.16), col, bevel=0.02)
            o.rotation_euler.z = k * 0.35
            p.append(o)
    return p, [((0.7, 0.7, 1.6), (0, 0, 0.8))]


def chevalet():
    p = []
    for a, x in ((0.12, -0.35), (-0.12, 0.35)):
        o = box("pied", (0.05, 0.05, 1.9), (x, 0, 0.95), "bois")
        o.rotation_euler.y = a
        p.append(o)
    o = box("pied", (0.05, 0.05, 1.8), (0, 0.35, 0.88), "bois")
    o.rotation_euler.x = -0.2
    p.append(o)
    p.append(box("rebord", (0.9, 0.12, 0.05), (0, -0.02, 0.62), "bois"))
    return p, [((0.9, 0.6, 1.9), (0, 0.1, 0.95))]


def potelets(n=3, ecart=1.3):
    p = []
    for i in range(n):
        x = (i - (n - 1) / 2) * ecart
        p.append(cyl("pied", 0.14, 0.04, (x, 0, 0.02), "or", verts=12))
        p.append(cyl("poteau", 0.03, 0.9, (x, 0, 0.47), "or", verts=8))
        p.append(sphere("tete", 0.05, (x, 0, 0.95), "or", subdiv=1))
        if i < n - 1:
            for k in range(6):
                t = (k + 0.5) / 6
                z = 0.88 - math.sin(t * PI) * 0.16
                p.append(cyl("corde", 0.025, ecart / 6 + 0.02, (x + t * ecart, 0, z), "rouge", axis="X", verts=6))
    return p, []


def banc_musee(w=2.0):
    return [box("assise", (w, 0.55, 0.1), (0, 0, 0.45), "boisFonce", bevel=0.03),
            box("pied", (0.1, 0.5, 0.4), (-w / 2 + 0.2, 0, 0.2), "ardoise"),
            box("pied", (0.1, 0.5, 0.4), (w / 2 - 0.2, 0, 0.2), "ardoise")], [((w, 0.55, 0.5), (0, 0, 0.25))]


# ---------------------------------------------------------------- salle de sport

def barre(longueur=1.9, disque=0.23, col="noir", n=2):
    p = [cyl("barre", 0.022, longueur, (0, 0, 0), "chrome", axis="X", verts=8)]
    for s in (-1, 1):
        for k in range(n):
            r = disque * (1 - k * 0.22)
            p.append(cyl("disque", r, 0.05, (s * (longueur / 2 - 0.28 + k * 0.055), 0, 0), col if k == 0 else "rouge", axis="X", verts=18))
        p.append(cyl("collier", 0.04, 0.05, (s * (longueur / 2 - 0.36), 0, 0), "metal", axis="X", verts=8))
    return p


def banc_developpe():
    p = [box("banc", (0.32, 1.25, 0.1), (0, 0.15, 0.46), "cuir", bevel=0.04),
         box("pied", (0.08, 0.08, 0.42), (0, 0.6, 0.21), "noir"),
         box("pied", (0.08, 0.08, 0.42), (0, -0.3, 0.21), "noir"),
         box("semelle", (0.5, 0.08, 0.05), (0, 0.6, 0.025), "noir"),
         box("semelle", (0.5, 0.08, 0.05), (0, -0.3, 0.025), "noir")]
    for sx in (-1, 1):
        p.append(box("montant", (0.07, 0.07, 1.15), (sx * 0.55, -0.45, 0.575), "noir"))
        p.append(box("crochet", (0.06, 0.14, 0.06), (sx * 0.55, -0.5, 1.08), "metal"))
        p.append(box("semelle", (0.07, 0.5, 0.05), (sx * 0.55, -0.45, 0.025), "noir"))
    for o in barre():
        o.location.y += -0.5
        o.location.z += 1.13
        p.append(o)
    return p, [((1.3, 1.5, 1.2), (0, 0.05, 0.6))]


def rack_squat():
    p = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("poteau", (0.08, 0.08, 2.3), (sx * 0.6, sy * 0.55, 1.15), "noir"))
        p.append(box("traverse", (0.08, 1.18, 0.08), (sx * 0.6, 0, 2.26), "noir"))
        p.append(box("traverse", (0.08, 1.18, 0.08), (sx * 0.6, 0, 0.05), "noir"))
        p.append(box("crochet", (0.12, 0.12, 0.06), (sx * 0.6, -0.6, 1.4), "jaune"))
    p.append(box("traverse", (1.28, 0.08, 0.08), (0, 0.55, 2.26), "noir"))
    p.append(cyl("traction", 0.025, 1.3, (0, -0.55, 2.26), "chrome", axis="X", verts=8))
    for o in barre(2.0, 0.26, "noir", 3):
        o.location.y -= 0.62
        o.location.z += 1.46
        p.append(o)
    return p, [((1.4, 1.3, 2.3), (0, 0, 1.15))]


def haltere(r=0.08, col="noir"):
    return [cyl("poignee", 0.02, 0.22, (0, 0, 0), "chrome", axis="X", verts=6),
            cyl("tete", r, 0.09, (-0.15, 0, 0), col, axis="X", verts=6),
            cyl("tete", r, 0.09, (0.15, 0, 0), col, axis="X", verts=6)]


def rack_halteres():
    p = [box("cadre", (2.2, 0.06, 0.06), (0, -0.2, 0.45), "noir"),
         box("cadre", (2.2, 0.06, 0.06), (0, 0.15, 0.8), "noir"),
         box("cadre", (2.2, 0.06, 0.06), (0, 0.2, 0.45), "noir"),
         box("cadre", (2.2, 0.06, 0.06), (0, 0.25, 0.8), "noir")]
    for sx in (-1, 1):
        p.append(box("pied", (0.06, 0.6, 0.06), (sx * 1.05, 0, 0.03), "noir"))
        p.append(box("pied", (0.06, 0.06, 0.85), (sx * 1.05, 0.2, 0.43), "noir"))
        p.append(box("pied", (0.06, 0.06, 0.5), (sx * 1.05, -0.2, 0.25), "noir"))
    for k in range(5):
        for o in haltere(0.07 + k * 0.012, "noir" if k % 2 else "rouge"):
            o.location.x += -0.85 + k * 0.42
            o.location.z += 0.52
            p.append(o)
        for o in haltere(0.06 + k * 0.01, "ardoise"):
            o.location.x += -0.85 + k * 0.42
            o.location.y += 0.2
            o.location.z += 0.87
            p.append(o)
    return p, [((2.2, 0.6, 0.9), (0, 0, 0.45))]


def tapis_course():
    p = [box("base", (0.85, 1.9, 0.22), (0, 0.1, 0.11), "noir", bevel=0.04),
         box("bande", (0.62, 1.7, 0.03), (0, 0.15, 0.235), "ardoise")]
    for sx in (-1, 1):
        o = box("montant", (0.06, 0.06, 1.25), (sx * 0.38, -0.72, 0.75), "metal")
        o.rotation_euler.x = 0.18
        p.append(o)
    p.append(box("console", (0.85, 0.3, 0.18), (0, -0.85, 1.34), "noir", bevel=0.03, rot=(0.6, 0, 0)))
    p.append(glow("ecran", (0.4, 0.05, 0.12), (0, -0.8, 1.42), "emissiveBlueRadialGradient", rot=(0.6, 0, 0)))
    return p, [((0.9, 2.0, 1.4), (0, 0, 0.7))]


def tableau_noir(w=1.6, h=1.1, col="sombre"):
    p = [box("tableau", (w, 0.08, h), (0, 0, 0.75 + h / 2), col, bevel=0.02),
         box("cadre", (w + 0.1, 0.1, 0.06), (0, 0, 0.75 + h + 0.03), "bois"),
         box("cadre", (w + 0.1, 0.1, 0.06), (0, 0, 0.75 - 0.03), "bois")]
    for sx in (-1, 1):
        p.append(box("pied", (0.06, 0.06, 0.75 + h), (sx * (w / 2 - 0.1), 0.06, (0.75 + h) / 2), "metal"))
        p.append(box("semelle", (0.06, 0.6, 0.04), (sx * (w / 2 - 0.1), 0.06, 0.02), "metal"))
    return p, [((w, 0.6, 0.75 + h), (0, 0.06, (0.75 + h) / 2))]


def miroir(w=3.0, h=2.0):
    return [box("cadre", (w + 0.1, 0.08, h + 0.1), (0, 0, 0.3 + h / 2), "metal"),
            box("glace", (w, 0.04, h), (0, -0.03, 0.3 + h / 2), "ciel")], [((w, 0.15, h + 0.3), (0, 0, (h + 0.3) / 2))]


def kettlebell(col="noir"):
    return [sphere("boule", 0.13, (0, 0, 0.13), col, subdiv=2),
            torus("anse", 0.08, 0.022, (0, 0, 0.27), col, rot=(PI / 2, 0, 0), major=12, minor=5)]


# ---------------------------------------------------------------- écrivain

def machine_a_ecrire():
    p = [box("corps", (0.5, 0.36, 0.12), (0, 0, 0.06), "vertFonce", bevel=0.03),
         box("haut", (0.42, 0.18, 0.1), (0, 0.08, 0.15), "vertFonce", bevel=0.03),
         cyl("rouleau", 0.04, 0.56, (0, 0.12, 0.22), "noir", axis="X", verts=10),
         box("feuille", (0.3, 0.01, 0.3), (0, 0.15, 0.33), "papier", rot=(-0.25, 0, 0))]
    for row in range(3):
        for k in range(8):
            p.append(cyl("touche", 0.018, 0.02, (-0.17 + k * 0.048, -0.13 + row * 0.045, 0.13 + row * 0.01), "creme", verts=6))
    return p, []


def cheminee():
    p = [box("corps", (1.8, 0.6, 1.3), (0, 0, 0.65), "pierreFonce", bevel=0.04),
         box("foyer", (1.0, 0.4, 0.75), (0, -0.15, 0.45), "nuit"),
         box("manteau", (2.0, 0.7, 0.12), (0, -0.05, 1.32), "boisFonce", bevel=0.03),
         glow("feu", (0.6, 0.2, 0.35), (0, -0.2, 0.3), "emissiveOrangeRadialGradient"),
         cyl("buche", 0.06, 0.6, (0, -0.2, 0.14), "ecorce", axis="X", verts=8),
         cyl("buche", 0.05, 0.5, (0.05, -0.12, 0.2), "ecorce", axis="X", verts=8, rot=(0, 0, 0.3))]
    for k in range(3):
        p.append(cyl("bougie", 0.035, 0.18, (-0.6 + k * 0.15, 0.05, 1.47), "creme", verts=8))
        p.append(sphere("flamme", 0.025, (-0.6 + k * 0.15, 0.05, 1.58), mat="emissiveOrangeRadialGradient", subdiv=1, scale=(1, 1, 1.6)))
    return p, [((1.8, 0.6, 1.4), (0, 0, 0.7))]


def boule_papier():
    return [sphere("papier", 0.09, (0, 0, 0.09), "papier", subdiv=1, smooth=False)]


# ---------------------------------------------------------------- anime

def tatami(w=1.8, d=0.9):
    return [box("tatami", (w - 0.02, d - 0.02, 0.04), (0, 0, 0.02), "olive"),
            box("bord", (w, 0.06, 0.05), (0, -d / 2 + 0.03, 0.025), "vertFonce"),
            box("bord", (w, 0.06, 0.05), (0, d / 2 - 0.03, 0.025), "vertFonce")], []


def vitrine_figurines():
    p = [box("socle", (1.6, 0.5, 0.5), (0, 0, 0.25), "boisFonce", bevel=0.02),
         box("haut", (1.6, 0.5, 0.08), (0, 0, 1.96), "boisFonce", bevel=0.02),
         box("dos", (1.6, 0.04, 1.4), (0, 0.23, 1.22), "bleuNuit")]
    for sx in (-1, 1):
        p.append(box("montant", (0.05, 0.5, 1.4), (sx * 0.78, 0, 1.22), "boisFonce"))
    for k in range(3):
        z = 0.52 + k * 0.47
        p.append(box("tablette", (1.5, 0.44, 0.03), (0, 0, z), "ciel"))
        for i in range(3):
            c = R.choice(["rouge", "jaune", "bleu", "rose", "orange", "turquoise", "violet"])
            x = -0.48 + i * 0.48
            p.append(cyl("corps", 0.07, 0.18, (x, 0, z + 0.11), c, verts=10))
            p.append(sphere("tete", 0.08, (x, 0, z + 0.27), "peau", subdiv=1))
            p.append(sphere("cheveux", 0.085, (x, 0.02, z + 0.3), R.choice(["noir", "jaune", "rose", "bleu", "orange"]), subdiv=1, scale=(1, 1, 0.8)))
    return p, [((1.6, 0.5, 2.0), (0, 0, 1.0))]


def table_basse_ronde():
    return [cyl("plateau", 0.62, 0.07, (0, 0, 0.36), "boisClair", verts=24, bevel=0.02),
            cyl("pied", 0.05, 0.33, (0.35, 0, 0.165), "boisFonce", verts=8),
            cyl("pied", 0.05, 0.33, (-0.35, 0, 0.165), "boisFonce", verts=8),
            cyl("pied", 0.05, 0.33, (0, 0.35, 0.165), "boisFonce", verts=8),
            cyl("pied", 0.05, 0.33, (0, -0.35, 0.165), "boisFonce", verts=8),
            cyl("the", 0.06, 0.1, (0.15, 0.1, 0.45), "creme", verts=10),
            cyl("the", 0.06, 0.1, (-0.2, -0.05, 0.45), "creme", verts=10)], [((1.24, 1.24, 0.4), (0, 0, 0.2))]


def tele(console=True):
    p = [box("meuble", (1.6, 0.5, 0.5), (0, 0, 0.25), "boisFonce", bevel=0.02),
         box("ecranCadre", (1.3, 0.08, 0.78), (0, 0.05, 0.95), "noir", bevel=0.02),
         glow("ecran", (1.2, 0.04, 0.68), (0, 0.02, 0.95), "emissiveBlueRadialGradient"),
         box("pied", (0.3, 0.2, 0.06), (0, 0.05, 0.53), "noir")]
    if console:
        p.append(box("console", (0.4, 0.3, 0.1), (0.5, -0.05, 0.55), "blanc", bevel=0.02))
        p.append(glow("led", (0.06, 0.02, 0.02), (0.5, -0.2, 0.56), "emissiveBlueRadialGradient"))
    return p, [((1.6, 0.5, 1.4), (0, 0, 0.7))]


def gachapon(col="rouge"):
    p = [box("base", (0.5, 0.45, 0.8), (0, 0, 0.4), col, bevel=0.04),
         box("fente", (0.16, 0.02, 0.1), (0, -0.23, 0.45), "noir"),
         cyl("molette", 0.08, 0.05, (0, -0.24, 0.62), "metal", axis="Y", verts=10),
         sphere("dome", 0.27, (0, 0, 1.0), "ciel", subdiv=2)]
    for k in range(5):
        a = k * 1.3
        p.append(sphere("capsule", 0.07, (math.cos(a) * 0.17, math.sin(a) * 0.17 - 0.08, 0.92 + (k % 2) * 0.12), R.choice(MANGAS), subdiv=1))
    return p, [((0.5, 0.45, 1.27), (0, 0, 0.64))]


def lanterne_papier(col="emissiveOrangeRadialGradient", r=0.28):
    return [sphere("lanterne", r, (0, 0, 0), mat=col, subdiv=2, scale=(1, 1, 1.25)),
            cyl("bague", r * 0.5, 0.06, (0, 0, r * 1.22), "noir", verts=10),
            cyl("bague", r * 0.5, 0.06, (0, 0, -r * 1.22), "noir", verts=10)]


def toro():
    """lanterne de pierre"""
    return [box("base", (0.5, 0.5, 0.15), (0, 0, 0.075), "pierreFonce", bevel=0.03),
            cyl("fut", 0.1, 0.6, (0, 0, 0.45), "pierre", verts=8),
            box("foyer", (0.4, 0.4, 0.32), (0, 0, 0.9), "pierre", bevel=0.03),
            glow("lumiere", (0.26, 0.42, 0.2), (0, 0, 0.9), "emissiveOrangeRadialGradient"),
            frustum_toit()], [((0.5, 0.5, 1.3), (0, 0, 0.65))]


def frustum_toit():
    from lib import frustum
    return frustum("toit", 0.7, 0.7, 0.12, 0.12, 0.25, (0, 0, 1.06), "pierreFonce")


# ---------------------------------------------------------------- bureau

def bureau_double():
    p, c = table(1.9, 0.85, 0.76, "blanc", "metal")
    for x in (-0.42, 0.42):
        p.append(box("pied", (0.22, 0.16, 0.02), (x, 0.2, 0.77), "noir"))
        p.append(box("tige", (0.05, 0.05, 0.25), (x, 0.24, 0.9), "noir"))
        p.append(box("moniteur", (0.72, 0.05, 0.42), (x, 0.22, 1.18), "noir", bevel=0.015, rot=(0, 0, -0.18 if x > 0 else 0.18)))
        p.append(glow("ecran", (0.66, 0.02, 0.36), (x * 0.99, 0.19, 1.18), "emissiveBlueRadialGradient", rot=(0, 0, -0.18 if x > 0 else 0.18)))
    p.append(box("clavier", (0.5, 0.17, 0.025), (0, -0.15, 0.775), "ardoise", bevel=0.008))
    p.append(box("souris", (0.07, 0.11, 0.03), (0.38, -0.15, 0.775), "ardoise", bevel=0.01))
    p.append(cyl("tasse", 0.045, 0.1, (-0.7, -0.15, 0.81), "rouge", verts=10))
    p.append(sphere("statut", 0.07, (0.85, 0.25, 0.83), mat="emissiveGreenRadialGradient", subdiv=2))
    return p, c


def chaise_bureau(col="bleuNuit"):
    p = [cyl("pied", 0.3, 0.05, (0, 0, 0.06), "noir", verts=5),
         cyl("verin", 0.035, 0.38, (0, 0, 0.27), "chrome", verts=8),
         box("assise", (0.52, 0.5, 0.1), (0, 0, 0.5), col, bevel=0.04),
         box("dossier", (0.48, 0.08, 0.62), (0, 0.24, 0.88), col, bevel=0.05)]
    for k in range(5):
        a = k / 5 * 2 * PI
        p.append(sphere("roulette", 0.04, (math.cos(a) * 0.28, math.sin(a) * 0.28, 0.04), "noir", subdiv=1))
    return p, [((0.6, 0.6, 1.2), (0, 0, 0.6))]


def machine_cafe():
    p, c = table(1.4, 0.6, 0.9, "boisClair", "blanc")
    p += [box("machine", (0.34, 0.36, 0.45), (-0.3, 0.05, 1.13), "noir", bevel=0.03),
          box("bec", (0.12, 0.1, 0.05), (-0.3, -0.13, 1.05), "chrome"),
          cyl("tasse", 0.045, 0.08, (-0.3, -0.13, 0.94), "blanc", verts=10),
          cyl("tasse", 0.045, 0.08, (0.2, -0.05, 0.94), "jaune", verts=10),
          cyl("tasse", 0.045, 0.08, (0.32, 0.05, 0.94), "turquoise", verts=10)]
    return p, c


def pouf(col="orange"):
    return [sphere("pouf", 0.45, (0, 0, 0.3), col, subdiv=2, scale=(1, 1, 0.65))]


# ---------------------------------------------------------------- arcade

def borne(col="violet", ecran="emissiveBlueRadialGradient", marquee="emissivePurpleRadialGradient"):
    p = [box("corps", (0.78, 0.8, 1.15), (0, 0.05, 0.575), col, bevel=0.03),
         box("dos", (0.78, 0.5, 0.75), (0, 0.2, 1.5), col, bevel=0.03),
         box("cote", (0.06, 0.95, 1.95), (-0.42, 0.05, 0.975), "noir"),
         box("cote", (0.06, 0.95, 1.95), (0.42, 0.05, 0.975), "noir"),
         glow("fronton", (0.78, 0.3, 0.26), (0, 0.05, 1.98), marquee),
         box("ecranCadre", (0.7, 0.08, 0.55), (0, -0.07, 1.45), "noir", rot=(-0.3, 0, 0)),
         glow("ecran", (0.6, 0.04, 0.46), (0, -0.1, 1.45), ecran, rot=(-0.3, 0, 0)),
         box("pupitre", (0.78, 0.4, 0.1), (0, -0.4, 1.05), "noir", rot=(0.25, 0, 0)),
         cyl("stick", 0.015, 0.12, (-0.18, -0.42, 1.15), "chrome", verts=6),
         sphere("boule", 0.04, (-0.18, -0.42, 1.22), "rouge", subdiv=1)]
    for k in range(3):
        p.append(cyl("bouton", 0.03, 0.03, (0.05 + k * 0.1, -0.42, 1.12), ["jaune", "bleu", "rouge"][k], verts=8))
    return p, [((0.85, 1.0, 2.1), (0, 0.0, 1.05))]


def pince():
    p = [box("base", (1.1, 1.1, 0.9), (0, 0, 0.45), "rose", bevel=0.04),
         box("toit", (1.15, 1.15, 0.25), (0, 0, 2.15), "rose", bevel=0.04),
         glow("enseigne", (1.0, 0.06, 0.18), (0, -0.56, 2.15), "emissivePurpleRadialGradient")]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(box("montant", (0.05, 0.05, 1.15), (sx * 0.53, sy * 0.53, 1.47), "rose"))
    for k in range(14):
        p.append(sphere("peluche", 0.12, (R.uniform(-0.38, 0.38), R.uniform(-0.38, 0.38), 0.98 + R.uniform(0, 0.15)),
                        R.choice(["jaune", "rose", "bleu", "vertClair", "orange", "lavande"]), subdiv=1))
    p.append(cyl("cable", 0.01, 0.6, (0.1, 0.05, 1.75), "metal", verts=4))
    for a in range(3):
        o = box("griffe", (0.03, 0.03, 0.16), (0.1 + math.cos(a * 2.1) * 0.06, 0.05 + math.sin(a * 2.1) * 0.06, 1.38), "chrome")
        o.rotation_euler = (math.sin(a * 2.1) * 0.5, -math.cos(a * 2.1) * 0.5, 0)
        p.append(o)
    return p, [((1.15, 1.15, 2.3), (0, 0, 1.15))]


def tapis_danse():
    p = [box("plateforme", (1.5, 1.5, 0.1), (0, 0, 0.05), "argent" if False else "metal", bevel=0.02)]
    for (x, y, c) in ((0, 0.45, "emissiveBlueRadialGradient"), (0, -0.45, "emissivePurpleRadialGradient"),
                      (-0.45, 0, "emissiveGreenRadialGradient"), (0.45, 0, "emissiveOrangeRadialGradient")):
        p.append(glow("fleche", (0.38, 0.38, 0.03), (x, y, 0.11), c))
    p += [box("barre", (0.05, 0.05, 1.0), (-0.7, 0.7, 0.6), "noir"), box("barre", (0.05, 0.05, 1.0), (0.7, 0.7, 0.6), "noir"),
          box("barre", (1.45, 0.05, 0.05), (0, 0.7, 1.1), "noir")]
    return p, [((1.5, 1.5, 0.12), (0, 0, 0.06))]
