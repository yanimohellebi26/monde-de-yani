"""
Meubles et objets d'intérieur. Chaque fonction construit autour de l'origine, posée au sol (z = 0),
la face avant tournée vers -y, et renvoie (pièces, collisions) où collisions = [(taille, centre)].
"""
import math
import random

from lib import LUMINEUX, box, cyl, sphere, torus, glow, texte, texte2, image_plane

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


def plante(h=1.1, pot="brique", feuille="vert", r=0.42, genre=None):
    """plante d'intérieur en pot, dessinée pour les salles : ce n'est pas un buisson du dehors.
    genre : "lames" (sansevière aux feuilles dressées), "palmes" (monstera aux larges feuilles sur tiges)
    ou "ficus" (tronc fin, bouquets de petites feuilles). Par défaut, le genre dépend de la taille."""
    genre = genre or ("lames" if h < 1.25 else "palmes" if h < 1.45 else "ficus")
    rp = 0.2 * r / 0.42 + 0.05
    p = [cyl("pot", rp, 0.34, (0, 0, 0.19), pot, r2=rp + 0.07, verts=12, bevel=0.02),
         cyl("col", rp + 0.09, 0.06, (0, 0, 0.37), pot, verts=12, bevel=0.015),
         cyl("soucoupe", rp + 0.1, 0.03, (0, 0, 0.015), "creme", verts=12),
         cyl("terre", rp + 0.04, 0.03, (0, 0, 0.385), "ecorce", verts=12)]
    clair = "vertClair" if feuille != "vertClair" else "vert"
    if genre == "lames":
        for k in range(7):
            a = k / 7 * 2 * PI + 0.3
            hh = (h - 0.4) * (0.65 + 0.35 * ((k * 3) % 7) / 6)
            d = 0.09 + 0.03 * (k % 2)
            o = box("lame", (0.13, 0.03, hh), (math.cos(a) * d, math.sin(a) * d, 0.4 + hh / 2), feuille if k % 2 else clair)
            o.rotation_euler = (0.16 * math.sin(a), -0.16 * math.cos(a), a + PI / 2)
            p.append(o)
    elif genre == "palmes":
        for k in range(6):
            a = k / 6 * 2 * PI + 0.5
            hh = (h - 0.45) * (0.6 + 0.4 * ((k * 5) % 6) / 5)
            port = r * (0.5 + 0.35 * (k % 3) / 2)
            tige = cyl("tige", 0.018, hh, (math.cos(a) * port * 0.5, math.sin(a) * port * 0.5, 0.4 + hh / 2), "vertFonce", verts=5)
            tige.rotation_euler = (0.3 * math.sin(a), -0.3 * math.cos(a), 0)
            p.append(tige)
            f = sphere("feuille", 0.24 + 0.05 * (k % 2), (math.cos(a) * port, math.sin(a) * port, 0.42 + hh), feuille if k % 2 else clair, subdiv=1, scale=(1.0, 0.72, 0.1), smooth=False)
            f.rotation_euler = (0.5 * math.sin(a), -0.5 * math.cos(a), a)
            p.append(f)
    else:
        p.append(cyl("tronc", 0.035, h - 0.55, (0, 0, 0.4 + (h - 0.55) / 2), "ecorce", verts=6))
        for k in range(7):
            a = k / 7 * 2 * PI
            zz = h - 0.35 + 0.22 * ((k * 3) % 7) / 6
            rr = r * (0.5 if k else 0.0)
            f = sphere("bouquet", r * 0.42, (math.cos(a) * rr, math.sin(a) * rr, zz + (0.25 if k == 0 else 0)), feuille if k % 2 else clair, subdiv=1, scale=(1, 1, 0.62), smooth=False)
            p.append(f)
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


# =================================================================== lumières d'intérieur

def applique(col="emissiveOrangeRadialGradient"):
    """applique murale : une coupe de laiton qui éclaire vers le haut (dos au mur, face -y)"""
    return [box("platine", (0.16, 0.04, 0.3), (0, 0.02, 0), "or", bevel=0.01),
            box("bras", (0.05, 0.16, 0.05), (0, -0.08, -0.05), "or"),
            cyl("coupe", 0.07, 0.16, (0, -0.17, 0.02), "or", r2=0.16, verts=10),
            glow("flamme", (0.2, 0.2, 0.05), (0, -0.17, 0.12), col)]


def lampadaire_salon(abat="creme", h=1.75):
    """lampe sur pied à abat-jour, lumière chaude"""
    p = [cyl("pied", 0.18, 0.04, (0, 0, 0.02), "or", verts=12),
         cyl("tige", 0.02, h - 0.3, (0, 0, (h - 0.3) / 2 + 0.03), "or", verts=6),
         cyl("abat", 0.2, 0.34, (0, 0, h - 0.17), abat, r2=0.32, verts=14),
         glow("ampoule", (0.34, 0.34, 0.05), (0, 0, h - 0.345), "emissiveOrangeRadialGradient"),
         glow("ampouleHaut", (0.18, 0.18, 0.04), (0, 0, h + 0.005), "emissiveOrangeRadialGradient")]
    return p, [((0.4, 0.4, h), (0, 0, h / 2))]


def bougie(h=0.22):
    return [cyl("bougeoir", 0.07, 0.03, (0, 0, 0.015), "or", verts=10),
            cyl("cire", 0.03, h, (0, 0, 0.03 + h / 2), "papier", verts=8),
            sphere("flamme", 0.035, (0, 0, 0.07 + h), mat="emissiveOrangeRadialGradient", subdiv=1, scale=(1, 1, 1.6))]


def neon(forme, mat, taille=1.0):
    """tube néon accroché au mur (face -y) : "etoile", "eclair", "coeur", "cercle", "manette" """
    p = []
    e = 0.05 * taille

    def trait(x0, z0, x1, z1):
        L = math.hypot(x1 - x0, z1 - z0)
        a = math.atan2(z1 - z0, x1 - x0)
        p.append(box("tube", (L + e, e, e), ((x0 + x1) / 2 * taille, 0, (z0 + z1) / 2 * taille), mat=mat, rot=(0, -a, 0)))

    if forme == "etoile":
        pts = [(math.cos(PI / 2 + k * PI / 5) * (0.5 if k % 2 == 0 else 0.21), math.sin(PI / 2 + k * PI / 5) * (0.5 if k % 2 == 0 else 0.21)) for k in range(10)]
    elif forme == "eclair":
        pts = [(0.12, 0.55), (-0.22, 0.02), (0.02, 0.02), (-0.14, -0.55), (0.26, 0.1), (0.02, 0.1)]
    elif forme == "coeur":
        pts = [(0, -0.45), (-0.42, 0.02), (-0.42, 0.3), (-0.22, 0.45), (0, 0.28), (0.22, 0.45), (0.42, 0.3), (0.42, 0.02)]
    elif forme == "manette":
        pts = [(-0.6, 0.22), (0.6, 0.22), (0.72, -0.25), (0.42, -0.3), (0.26, -0.08), (-0.26, -0.08), (-0.42, -0.3), (-0.72, -0.25)]
    else:
        pts = [(math.cos(k * PI / 6) * 0.42, math.sin(k * PI / 6) * 0.42) for k in range(12)]
    for k in range(len(pts)):
        trait(*pts[k], *pts[(k + 1) % len(pts)])
    return p


# =================================================================== présentoirs
# Un présentoir par salle, posé au point d'interaction : on reconnaît ce qu'il présente sans lire son
# étiquette, et il montre le vrai contenu (plans « image… » remplis par sources/yani/Affiches.js).
# Chaque fonction renvoie (pièces, collisions, images) ; images = [(nom, largeur, hauteur, position, rotation)].

def ampoules(x0, x1, y, z, n, r=0.04):
    return [sphere("ampoule", r, (x0 + (x1 - x0) * k / (n - 1), y, z), mat="emissiveOrangeRadialGradient", subdiv=1) for k in range(n)]


def presentoir_cine():
    """totem « à l'affiche » : trois affiches rétroéclairées sous un fronton à ampoules, bobine et clap"""
    p = [box("socle", (2.7, 0.55, 0.3), (0, 0, 0.15), "rouge", bevel=0.04),
         box("plinthe", (2.8, 0.62, 0.08), (0, 0, 0.04), "or", bevel=0.02),
         box("fond", (2.5, 0.14, 1.36), (0, 0.06, 1.0), "nuit", bevel=0.02),
         box("fronton", (2.8, 0.32, 0.42), (0, 0.02, 1.92), "nuit", bevel=0.04),
         box("liseré", (2.86, 0.36, 0.06), (0, 0.02, 1.7), "or"),
         box("liseré", (2.86, 0.36, 0.06), (0, 0.02, 2.14), "or")]
    for sx in (-1, 1):
        p.append(box("colonne", (0.14, 0.2, 1.4), (sx * 1.3, 0.03, 1.0), "or", bevel=0.02))
    p += texte2("affiche", "À L'AFFICHE", "NOW SHOWING", 0.24, (0, -0.16, 1.92), mat=LUMINEUX["or"], depth=0.04)
    p += ampoules(-1.3, 1.3, -0.17, 1.7, 12)
    # bobine de film et clap posés sur le fronton
    p.append(torus("bobine", 0.25, 0.05, (-0.85, 0.02, 2.44), "ardoise", rot=(PI / 2, 0, 0), major=18, minor=6))
    p.append(cyl("moyeu", 0.07, 0.1, (-0.85, 0.02, 2.44), "metal", axis="Y", verts=10))
    for k in range(3):
        p.append(box("rayon", (0.46, 0.05, 0.05), (-0.85, 0.02, 2.44), "ardoise", rot=(0, k * PI / 3, 0)))
    p.append(box("clap", (0.5, 0.08, 0.34), (0.85, 0.02, 2.34), "noir", bevel=0.02))
    p.append(box("clapHaut", (0.52, 0.09, 0.09), (0.83, 0.02, 2.58), "noir", rot=(0, -0.22, 0)))
    for k in range(4):
        p.append(box("rayure", (0.06, 0.1, 0.09), (0.66 + k * 0.125, 0.02, 2.545 + k * 0.027), "blanc", rot=(0, -0.22, 0)))
    images = [(f"Film{k}", 0.68, 1.02, ((k - 1) * 0.79, -0.02, 1.0), (0, 0, 0)) for k in range(3)]
    return p, [((2.8, 0.6, 2.2), (0, 0, 1.1))], images


def presentoir_disques():
    """bac de disquaire sur tréteaux : pochettes debout qu'on feuillette, un vinyle qui dépasse"""
    p = [box("bac", (1.5, 0.8, 0.34), (0, 0, 0.92), "bois", bevel=0.02),
         box("fondBac", (1.4, 0.7, 0.04), (0, 0, 0.78), "boisFonce"),
         box("etiquette", (0.9, 0.03, 0.2), (0, -0.41, 0.92), "nuit", bevel=0.01)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            o = box("pied", (0.07, 0.07, 0.82), (sx * 0.62, sy * 0.28, 0.4), "boisFonce")
            o.rotation_euler.y = sx * 0.08
            p.append(o)
        p.append(box("entretoise", (0.05, 0.6, 0.05), (sx * 0.6, 0, 0.3), "boisFonce"))
    p += texte2("coups", "COUPS DE CŒUR", "FAVOURITES", 0.11, (0, -0.435, 0.92), mat=LUMINEUX["or"], depth=0.02)
    # pochettes de remplissage, debout dans le bac
    for k in range(9):
        y = 0.3 - k * 0.055
        p.append(box("pochette", (0.62, 0.012, 0.5), (0.4 * (-1) ** k * 0.9, y, 1.2), LIVRES[(k * 5) % len(LIVRES)], rot=(-0.16, 0, 0)))
    # le vinyle noir qui sort de la pochette de droite
    p.append(cyl("vinyle", 0.29, 0.012, (0.42, -0.2, 1.52), "noir", axis="Y", verts=20, rot=(-0.16, 0, 0)))
    p.append(cyl("label", 0.09, 0.016, (0.42, -0.2, 1.52), "rouge", axis="Y", verts=12, rot=(-0.16, 0, 0)))
    images = [("Vedette0", 0.62, 0.62, (-0.36, -0.27, 1.27), (-0.16, 0, 0)),
              ("Vedette1", 0.62, 0.62, (0.42, -0.24, 1.25), (-0.16, 0, 0))]
    return p, [((1.5, 0.8, 1.5), (0, 0, 0.75))], images


def presentoir_musee():
    """chevalet d'atelier : la toile dans son cadre doré, la palette et le pot de pinceaux"""
    p = []
    for sx in (-1, 1):
        o = box("montant", (0.07, 0.07, 2.1), (sx * 0.46, 0.04, 1.05), "bois")
        o.rotation_euler.y = -sx * 0.06
        p.append(o)
    o = box("bequille", (0.07, 0.07, 2.0), (0, 0.48, 0.98), "bois")
    o.rotation_euler.x = -0.26
    p.append(o)
    p += [box("tablette", (1.3, 0.2, 0.06), (0, -0.06, 0.74), "boisFonce", bevel=0.01),
          box("traverse", (0.9, 0.06, 0.07), (0, 0.04, 1.95), "bois"),
          box("pince", (0.16, 0.1, 0.12), (0, -0.02, 1.86), "boisFonce")]
    for part in cadre_dore(1.1, 0.84, 0.1):
        part.location.y -= 0.05
        part.location.z += 1.3
        p.append(part)
    # palette et pinceaux
    p.append(cyl("palette", 0.2, 0.02, (0.42, -0.1, 0.785), "boisClair", verts=12))
    for k, c in enumerate(("rouge", "jaune", "bleu", "vert")):
        p.append(sphere("touche", 0.035, (0.34 + k * 0.055, -0.14 + 0.03 * (k % 2), 0.8), c, subdiv=1, scale=(1, 1, 0.5)))
    p.append(cyl("pot", 0.06, 0.14, (-0.45, -0.08, 0.84), "bleuPierre", verts=10))
    for k, c in enumerate(("rouge", "bleu", "jaune")):
        p.append(cyl("pinceau", 0.012, 0.3, (-0.47 + k * 0.025, -0.08, 0.98), c, verts=5, rot=(0.1 * (k - 1), 0.12 * (k - 1), 0)))
    images = [("Vedette", 1.1, 0.84, (0, -0.075, 1.3), (0, 0, 0))]
    return p, [((1.3, 0.7, 2.1), (0, 0.15, 1.05))], images


def presentoir_gym():
    """tableau de scores de salle de sport : cadre d'acier sur pieds, haltère en fronton, chrono"""
    p = [box("tableau", (1.9, 0.1, 1.2), (0, 0, 1.45), "nuit", bevel=0.02),
         box("cadreHaut", (2.06, 0.14, 0.09), (0, 0, 2.09), "rouge", bevel=0.015),
         box("cadreBas", (2.06, 0.14, 0.09), (0, 0, 0.81), "rouge", bevel=0.015)]
    for sx in (-1, 1):
        p += [box("montant", (0.09, 0.14, 2.14), (sx * 0.99, 0, 1.07), "rouge", bevel=0.015),
              box("semelle", (0.12, 0.8, 0.07), (sx * 0.99, 0, 0.035), "ardoise", bevel=0.01),
              cyl("disque", 0.2, 0.07, (sx * 0.62, 0, 2.34), "noir", axis="X", verts=14),
              cyl("disquePetit", 0.14, 0.06, (sx * 0.71, 0, 2.34), "rouge", axis="X", verts=12)]
    p.append(cyl("barre", 0.035, 1.7, (0, 0, 2.34), "chrome", axis="X", verts=8))
    for sx in (-0.4, 0.4):
        p.append(box("support", (0.06, 0.08, 0.22), (sx, 0, 2.22), "ardoise"))
    # chrono accroché au montant
    p.append(cyl("chrono", 0.11, 0.05, (1.2, -0.03, 1.75), "jaune", axis="Y", verts=14))
    p.append(cyl("cadran", 0.085, 0.055, (1.2, -0.035, 1.75), "blanc", axis="Y", verts=14))
    p.append(box("poussoir", (0.04, 0.04, 0.06), (1.2, -0.03, 1.88), "chrome"))
    images = [("Machines", 1.78, 1.08, (0, -0.06, 1.45), (0, 0, 0))]
    return p, [((2.1, 0.8, 2.3), (0, 0, 1.15))], images


def presentoir_biblio():
    """lutrin de bibliothèque : grand livre ouvert incliné, marque-page, lampe de lecture en laiton"""
    p = [cyl("pied", 0.3, 0.06, (0, 0, 0.03), "boisFonce", verts=14),
         cyl("fut", 0.07, 0.95, (0, 0, 0.53), "boisFonce", verts=10),
         cyl("bague", 0.1, 0.06, (0, 0, 0.3), "or", verts=10),
         box("plateau", (1.2, 0.72, 0.06), (0, 0, 1.06), "bois", bevel=0.015, rot=(0.6, 0, 0)),
         box("butee", (1.2, 0.06, 0.08), (0, -0.3, 0.88), "boisFonce", rot=(0.6, 0, 0))]
    for sx in (-1, 1):
        p.append(box("pagesBloc", (0.5, 0.6, 0.05), (sx * 0.27, -0.02, 1.11), "papier", rot=(0.6, 0, 0)))
    p.append(box("signet", (0.05, 0.5, 0.012), (0.0, -0.1, 1.105), "rouge", rot=(0.6, 0, 0)))
    # lampe de lecture
    p.append(cyl("tigeLampe", 0.015, 0.5, (0.52, 0.3, 1.5), "or", verts=6))
    p.append(cyl("abat", 0.05, 0.1, (0.44, 0.22, 1.74), "vertFonce", r2=0.12, verts=10, rot=(0.5, 0, 0.6)))
    p.append(glow("ampoule", (0.1, 0.1, 0.03), (0.42, 0.19, 1.69), "emissiveOrangeRadialGradient"))
    images = [("Lutrin", 1.02, 0.58, (0, -0.045, 1.147), (0.6 - PI / 2, 0, 0))]
    return p, [((1.2, 0.8, 1.4), (0, 0, 0.7))], images


def presentoir_ecrits():
    """pupitre d'écrivain : le manuscrit sur la tablette inclinée, l'encrier, la plume et une bougie"""
    p = [box("caisse", (1.15, 0.6, 0.86), (0, 0.05, 0.43), "boisFonce", bevel=0.02),
         box("porte", (0.46, 0.03, 0.56), (-0.26, -0.26, 0.42), "bois", bevel=0.01),
         box("porte", (0.46, 0.03, 0.56), (0.26, -0.26, 0.42), "bois", bevel=0.01),
         sphere("bouton", 0.025, (-0.06, -0.29, 0.45), "or", subdiv=1),
         sphere("bouton", 0.025, (0.06, -0.29, 0.45), "or", subdiv=1),
         box("tablette", (1.3, 0.78, 0.06), (0, 0.0, 1.03), "bois", bevel=0.015, rot=(0.5, 0, 0)),
         box("butee", (1.3, 0.05, 0.07), (0, -0.33, 0.87), "boisFonce", rot=(0.5, 0, 0)),
         box("etagereHaute", (1.3, 0.2, 0.05), (0, 0.38, 1.3), "boisFonce")]
    # encrier, plume, bougie sur l'étagère haute
    p.append(cyl("encrier", 0.06, 0.09, (-0.42, 0.38, 1.37), "bleuNuit", verts=10))
    o = cyl("plume", 0.012, 0.42, (-0.36, 0.38, 1.6), "blanc", verts=5, r2=0.03)
    o.rotation_euler = (0, 0.35, 0)
    p.append(o)
    for part in bougie(0.2):
        part.location.x += 0.42
        part.location.y += 0.38
        part.location.z += 1.325
        p.append(part)
    for k in range(3):
        p.append(box("livre", (0.24, 0.17, 0.05), (0.05, 0.38, 1.35 + k * 0.05), LIVRES[(k * 3 + 1) % len(LIVRES)], rot=(0, 0, 0.2 * (k - 1))))
    images = [("Manuscrit", 0.96, 0.66, (0, -0.045, 1.085), (0.5 - PI / 2, 0, 0))]
    return p, [((1.3, 0.8, 1.5), (0, 0.05, 0.75))], images


def presentoir_anime():
    """panneau de sanctuaire : montants rouges, petit toit d'ardoise, corde et plaquettes votives"""
    p = [box("fond", (2.2, 0.1, 1.5), (0, 0, 1.55), "boisFonce", bevel=0.02),
         box("linteau", (2.9, 0.2, 0.16), (0, 0, 2.5), "rouge", bevel=0.02),
         box("toit", (3.1, 0.7, 0.1), (0, 0, 2.66), "ardoise", bevel=0.02),
         box("faite", (2.6, 0.2, 0.1), (0, 0, 2.76), "nuit", bevel=0.02),
         box("traverseBasse", (2.5, 0.12, 0.1), (0, 0, 0.7), "rouge")]
    for sx in (-1, 1):
        p += [box("montant", (0.16, 0.16, 2.5), (sx * 1.22, 0, 1.25), "rouge", bevel=0.02),
              box("sabot", (0.26, 0.26, 0.2), (sx * 1.22, 0, 0.1), "nuit", bevel=0.02),
              box("corne", (0.5, 0.2, 0.12), (sx * 1.6, 0, 2.72), "ardoise", rot=(0, -sx * 0.4, 0))]
        lt = lanterne_papier(r=0.16)
        for part in lt:
            part.location.x += sx * 1.5
            part.location.y -= 0.05
            part.location.z += 2.05
        p += lt
    # plaquettes votives suspendues sous le panneau
    for k in range(5):
        p.append(box("ema", (0.24, 0.03, 0.18), (-0.8 + k * 0.4, -0.04, 0.58), ["boisClair", "bois"][k % 2], rot=(0, 0.1 * (k % 3 - 1), 0)))
        p.append(box("cordon", (0.015, 0.015, 0.1), (-0.8 + k * 0.4, -0.04, 0.7), "rouge"))
    images = [("Tierlist", 2.02, 1.34, (0, -0.06, 1.55), (0, 0, 0))]
    return p, [((2.6, 0.6, 2.6), (0, 0, 1.3))], images


def presentoir_bureau():
    """poste de contrôle : grand écran sur pied à roulettes, voyant « en direct », petit clavier"""
    p = [box("ecranCadre", (1.9, 0.1, 1.14), (0, 0, 1.55), "noir", bevel=0.03),
         box("menton", (1.9, 0.12, 0.1), (0, -0.01, 0.95), "ardoise", bevel=0.02),
         box("colonne", (0.14, 0.1, 1.0), (0, 0.08, 0.6), "ardoise", bevel=0.02),
         box("base", (1.2, 0.7, 0.07), (0, 0.05, 0.1), "ardoise", bevel=0.02),
         box("tablette", (0.9, 0.36, 0.04), (0, -0.2, 0.86), "blanc", bevel=0.01),
         box("clavier", (0.5, 0.17, 0.025), (-0.08, -0.22, 0.89), "ardoise", bevel=0.008),
         cyl("tasse", 0.045, 0.1, (0.32, -0.2, 0.93), "menthe", verts=10),
         sphere("voyant", 0.05, (0.86, -0.07, 0.95), mat="emissiveRedRadialGradient", subdiv=1)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.append(sphere("roulette", 0.05, (sx * 0.52, 0.05 + sy * 0.28, 0.05), "noir", subdiv=1))
    images = [("Ecran", 1.78, 1.0, (0, -0.06, 1.57), (0, 0, 0))]
    return p, [((1.9, 0.7, 2.1), (0, 0.05, 1.05))], images


def presentoir_arcade():
    """tableau des scores d'arcade : écran dans une caisse à néons, manette géante au fronton"""
    p = [box("caisse", (1.7, 0.4, 1.3), (0, 0.08, 1.5), "nuit", bevel=0.04),
         box("pied", (0.5, 0.36, 0.86), (0, 0.08, 0.43), "violet", bevel=0.03),
         box("base", (1.2, 0.7, 0.1), (0, 0.05, 0.05), "nuit", bevel=0.03),
         box("pupitre", (1.0, 0.36, 0.08), (0, -0.2, 0.84), "noir", rot=(0.2, 0, 0)),
         cyl("stick", 0.02, 0.14, (-0.25, -0.22, 0.95), "chrome", verts=6),
         sphere("boule", 0.05, (-0.25, -0.22, 1.04), "rouge", subdiv=1)]
    for k, c in enumerate(("jaune", "turquoise", "rose")):
        p.append(cyl("bouton", 0.04, 0.04, (0.08 + k * 0.14, -0.22, 0.9), c, verts=8))
    # cadre de néons
    for sx in (-1, 1):
        p.append(glow("neonCote", (0.05, 0.05, 1.3), (sx * 0.86, -0.13, 1.5), "emissivePurpleRadialGradient"))
    p.append(glow("neonHaut", (1.72, 0.05, 0.05), (0, -0.13, 2.16), "emissiveBlueRadialGradient"))
    p.append(glow("neonBas", (1.72, 0.05, 0.05), (0, -0.13, 0.84), "emissiveBlueRadialGradient"))
    for part in neon("manette", LUMINEUX["rose"], 0.6):
        part.location.y -= 0.05
        part.location.z += 2.5
        p.append(part)
    images = [("Scores", 1.5, 1.1, (0, -0.125, 1.5), (0, 0, 0))]
    return p, [((1.7, 0.7, 2.3), (0, 0.05, 1.15))], images
