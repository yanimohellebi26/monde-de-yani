"""
Dessine la carte de l'île (jour et nuit) à partir du terrain et des positions.

    python3 scripts/carte.py

Écrit static/yani/carte/carte-jour.webp et carte-nuit.webp (1024 × 1024).
La carte couvre tout le terrain (192 m) : ligne 0 = z = −96, colonne 0 = x = −96,
comme Map.worldToMap dans le jeu.
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import reseau

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
P = json.load(open(os.path.join(ROOT, "sources", "yani", "placements.json")))
SIZE = L["worldSize"]
N = 2048  # dessin en 2048, réduit à 1024 pour lisser les bords
OUT = os.path.join(ROOT, "static", "yani", "carte")

TOITS = {
    "biblio": "#b4473a", "cine": "#d9475a", "disques": "#2fb5ad", "musee": "#ece4d4", "gym": "#ef7d32",
    "bureau": "#8a94a6", "ecrits": "#c9a66b", "anime": "#a8323e", "arcade": "#8a4bd6",
}

PALETTES = {
    "jour": {"mer": (64, 150, 214), "merProfonde": (28, 82, 160), "sable": (226, 205, 160), "herbe": (112, 176, 84),
             "herbeSombre": (74, 140, 70), "dalle": (232, 222, 204), "arbre": (52, 112, 60), "ombre": (0, 0, 0, 60), "lumiere": 1.0},
    "nuit": {"mer": (22, 48, 120), "merProfonde": (10, 22, 70), "sable": (120, 116, 150), "herbe": (44, 76, 96),
             "herbeSombre": (32, 58, 84), "dalle": (130, 134, 170), "arbre": (24, 48, 70), "ombre": (0, 0, 0, 90), "lumiere": 0.62},
}


def monde_vers_px(x, z):
    return ((x / SIZE + 0.5) * N, (z / SIZE + 0.5) * N)


def polar(angle, r):
    a = math.radians(angle)
    return r * math.sin(a), -r * math.cos(a)


def rectangle(cx, cz, w, d, angle):
    """coins d'un bâtiment : w le long de la tangente, d vers l'extérieur"""
    a = math.radians(angle)
    t = (math.cos(a), math.sin(a))      # tangente (x, z)
    n = (math.sin(a), -math.cos(a))     # direction radiale
    pts = []
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x = cx + t[0] * su * w / 2 + n[0] * sv * d / 2
        z = cz + t[1] * su * w / 2 + n[1] * sv * d / 2
        pts.append(monde_vers_px(x, z))
    return pts


def teinte(hexa, k):
    h = hexa.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (int(r * k), int(g * k), int(b * k))


def dessiner(nom):
    pal = PALETTES[nom]
    terrain = np.asarray(Image.open(os.path.join(ROOT, "static", "terrain", "terrain.png")).convert("RGB").resize((N, N), Image.BILINEAR)).astype(np.float32) / 255
    dalles, herbe, eau = terrain[..., 0:1], terrain[..., 1:2], terrain[..., 2:3]

    def c(nom_couleur):
        return np.array(pal[nom_couleur], np.float32).reshape(1, 1, 3)

    sol = c("sable") * (1 - herbe) + (c("herbe") * 0.65 + c("herbeSombre") * 0.35) * herbe
    sol = sol * (1 - dalles) + c("dalle") * dalles
    k = np.clip((eau - 0.18) / 0.5, 0, 1)
    mer = c("mer") * (1 - k) + c("merProfonde") * k
    rivage = np.clip((eau - 0.12) / 0.08, 0, 1)
    img = sol * (1 - rivage) + mer * rivage
    img = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # écume le long du rivage
    bord = Image.fromarray((np.clip(1 - np.abs(eau[..., 0] - 0.2) / 0.035, 0, 1) * 150).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(2))
    img.paste(Image.new("RGBA", (N, N), (255, 255, 255, 255)), (0, 0), bord)

    calque = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(calque)

    # arbres et buissons : des pastilles
    for genre, rayon in (("oak", 2.6), ("birch", 2.0), ("cherry", 2.2)):
        for x, y, z, *_ in P.get(genre, []):
            px, pz = monde_vers_px(x, z)
            r = rayon / SIZE * N
            d.ellipse((px - r + 6, pz - r + 8, px + r + 6, pz + r + 8), fill=pal["ombre"])
            couleur = {"oak": pal["arbre"], "birch": teinte("#d99a3a", pal["lumiere"]), "cherry": teinte("#e98fb6", pal["lumiere"])}[genre]
            d.ellipse((px - r, pz - r, px + r, pz + r), fill=couleur)
    for x, y, z, *_ in P.get("bushes", []):
        px, pz = monde_vers_px(x, z)
        r = 0.9 / SIZE * N
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=pal["arbre"])

    # fontaine et piste
    fx, fz = monde_vers_px(0, 0)
    fr = L["plaza"]["fountainR"] / SIZE * N
    d.ellipse((fx - fr, fz - fr, fx + fr, fz + fr), fill=teinte("#e8e2d4", pal["lumiere"]))
    d.ellipse((fx - fr * 0.72, fz - fr * 0.72, fx + fr * 0.72, fz + fr * 0.72), fill=pal["mer"])

    # bâtiments : ombre portée, toit, liseré
    for b in reseau.batiments():
        cx, cz = b["cx"], b["cz"]
        pts = rectangle(cx, cz, b["w"], b["d"], b["angle"])
        d.polygon([(x + 10, z + 14) for x, z in pts], fill=pal["ombre"])
        toit = teinte(TOITS[b["id"]], pal["lumiere"])
        d.polygon(pts, fill=toit, outline=teinte(TOITS[b["id"]], pal["lumiere"] * 0.7), width=5)
        # faîtage
        inner = rectangle(cx, cz, b["w"] * 0.8, b["d"] * 0.6, b["angle"])
        d.polygon(inner, fill=teinte(TOITS[b["id"]], pal["lumiere"] * 1.08 if nom == "jour" else pal["lumiere"] * 1.15))
        if nom == "nuit":
            # fenêtres allumées
            for su in (-0.3, 0, 0.3):
                a = math.radians(b["angle"])
                x = cx + math.cos(a) * su * b["w"]
                z = cz + math.sin(a) * su * b["w"]
                x -= math.sin(a) * (b["d"] / 2 + 0.2)
                z += math.cos(a) * (b["d"] / 2 + 0.2)
                px, pz = monde_vers_px(x, z)
                d.ellipse((px - 9, pz - 9, px + 9, pz + 9), fill=(255, 205, 110, 235))

    img = Image.alpha_composite(img, calque)
    if nom == "nuit":
        # halos des lampadaires
        halo = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        dh = ImageDraw.Draw(halo)
        for x, y, z, *_ in P.get("poleLights", []) + P.get("lanterns", []):
            px, pz = monde_vers_px(x, z)
            dh.ellipse((px - 30, pz - 30, px + 30, pz + 30), fill=(255, 190, 110, 110))
        img = Image.alpha_composite(img, halo.filter(ImageFilter.GaussianBlur(14)))
    os.makedirs(OUT, exist_ok=True)
    chemin = os.path.join(OUT, f"carte-{nom}.webp")
    img.convert("RGB").resize((1024, 1024), Image.LANCZOS).save(chemin, quality=86)
    print(chemin)


for n in ("jour", "nuit"):
    dessiner(n)
