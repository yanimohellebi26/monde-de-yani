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
from rangees import MAISONS, PASSAGE  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
L = json.load(open(os.path.join(ROOT, "blender", "layout.json")))
P = json.load(open(os.path.join(ROOT, "sources", "yani", "placements.json")))
GEN = json.load(open(os.path.join(ROOT, "blender", "genere.json")))
SIZE = L["worldSize"]
N = 2048  # dessin en 2048, réduit à 1024 pour lisser les bords
OUT = os.path.join(ROOT, "static", "yani", "carte")

TOITS = {
    "biblio": "#b4473a", "cine": "#d9475a", "disques": "#2fb5ad", "musee": "#ece4d4", "gym": "#ef7d32",
    "bureau": "#8a94a6", "ecrits": "#c9a66b", "anime": "#a8323e", "arcade": "#8a4bd6",
}

PALETTES = {
    "jour": {"mer": (64, 150, 214), "merProfonde": (28, 82, 160), "sable": (226, 205, 160), "herbe": (112, 176, 84),
             "herbeSombre": (74, 140, 70), "dalle": (232, 222, 204), "arbre": (52, 112, 60), "ombre": (0, 0, 0, 60), "lumiere": 1.0,
             "goudron": (70, 76, 96), "ligne": (226, 220, 204), "bois": (168, 112, 63), "roche": (150, 146, 160)},
    "nuit": {"mer": (22, 48, 120), "merProfonde": (10, 22, 70), "sable": (120, 116, 150), "herbe": (44, 76, 96),
             "herbeSombre": (32, 58, 84), "dalle": (130, 134, 170), "arbre": (24, 48, 70), "ombre": (0, 0, 0, 90), "lumiere": 0.62,
             "goudron": (38, 42, 62), "ligne": (150, 150, 170), "bois": (104, 72, 60), "roche": (92, 92, 116)},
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

    # sprint 4 : chaque biome a sa couleur de terre et d'herbe (static/terrain/biomes.png, moitié gauche = herbe,
    # moitié droite = terre), assombrie la nuit ; le relief est ombré (lumière du nord-ouest)
    bio = Image.open(os.path.join(ROOT, "static", "terrain", "biomes.png")).convert("RGB")
    hb, hs = bio.width // 2, bio.height
    b_herbe = np.asarray(bio.crop((0, 0, hb, hs)).resize((N, N), Image.BILINEAR)).astype(np.float32)
    b_sol = np.asarray(bio.crop((hb, 0, 2 * hb, hs)).resize((N, N), Image.BILINEAR)).astype(np.float32)
    if nom == "nuit":
        nuit = np.array([0.42, 0.48, 0.78], np.float32).reshape(1, 1, 3)
        b_herbe, b_sol = b_herbe * nuit, b_sol * nuit
    sable = c("sable") * 0.35 + b_sol * 0.65
    sol = sable * (1 - herbe) + b_herbe * 0.9 * herbe
    rel = np.asarray(Image.open(os.path.join(ROOT, "static", "terrain", "relief.png")).convert("RGB").resize((N, N), Image.BILINEAR)).astype(np.float32)
    gx, gz = (rel[..., 1] - 128) / 127, (rel[..., 2] - 128) / 127
    ombre_rel = np.clip(1 - (gx + gz) * 0.55, 0.55, 1.35)[..., None]
    sol = sol * ombre_rel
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

    # routes goudronnées, circuit et vibreurs, ponts
    for t in GEN["routes"]:
        p = [monde_vers_px(x, z) for x, z in t["pts"]]
        if t.get("ferme"):
            p.append(p[0])
        larg = int(t["w"] / SIZE * N)
        d.line(p, fill=pal["goudron"], width=larg, joint="curve")
        for x, z in p:
            d.ellipse((x - larg / 2, z - larg / 2, x + larg / 2, z + larg / 2), fill=pal["goudron"])
    ci = GEN["circuit"]
    p = [monde_vers_px(x, z) for x, z in ci["pts"]]
    p.append(p[0])
    larg = int(ci["w"] / SIZE * N)
    d.line(p, fill=pal["goudron"], width=larg, joint="curve")
    for x, z in p:
        d.ellipse((x - larg / 2, z - larg / 2, x + larg / 2, z + larg / 2), fill=pal["goudron"])
    n = len(ci["pts"])
    virage = [abs(k) > 1 / 36 for k in ci["courb"]]
    zone = [any(virage[(i + q) % n] for q in range(-5, 6)) for i in range(n)]
    for i, ((x, z), (nx, nz)) in enumerate(zip(ci["pts"], ci["norm"])):
        if not zone[i]:
            continue
        rouge = int(ci["s"][i] / 1.6) % 2 == 0
        for s_ in (-1, 1):
            ex, ez = monde_vers_px(x + nx * s_ * (ci["w"] / 2 + 0.55), z + nz * s_ * (ci["w"] / 2 + 0.55))
            r = 0.75 / SIZE * N
            d.ellipse((ex - r, ez - r, ex + r, ez + r), fill=teinte("#e0483f", pal["lumiere"]) if rouge else pal["ligne"])
    i0 = ci["depart"]
    (x, z), (nx, nz) = ci["pts"][i0], ci["norm"][i0]
    a_ = monde_vers_px(x - nx * ci["w"] / 2, z - nz * ci["w"] / 2)
    b_ = monde_vers_px(x + nx * ci["w"] / 2, z + nz * ci["w"] / 2)
    d.line([a_, b_], fill=pal["ligne"], width=10)
    # circuit v2 : voie des stands, emplacement de l'arrêt, toit du bâtiment des stands (blender/terrains.py)
    st = ci.get("stands")
    if st:
        d.line([monde_vers_px(x, z) for x, z in st["pts"]], fill=teinte("#5a6380", pal["lumiere"]), width=int(st["w"] / SIZE * N), joint="curve")
        bx_ = st["box"]
        d.polygon(rectangle(bx_["x"], bx_["z"], bx_["longueur"], bx_["largeur"], 0), outline=teinte("#f2c230", pal["lumiere"]), width=3)
        g_ = st["garages"]
        gm = g_[len(g_) // 2]
        lg = math.dist((g_[0]["x"], g_[0]["z"]), (g_[-1]["x"], g_[-1]["z"])) + st["garage"]["largeur"]
        toit = rectangle(gm["x"], gm["z"], lg + 0.5, st["garage"]["profondeur"] + 0.5, 0)
        d.polygon([(x + 6, z + 8) for x, z in toit], fill=pal["ombre"])
        d.polygon(toit, fill=teinte("#c3c9d4", pal["lumiere"]), outline=teinte("#2a3f7a", pal["lumiere"]), width=4)
    # Car-Foot : pelouse en bandes, parois, cages (bleue au nord, rouge au sud), rond central
    cf = L.get("carfoot")
    if cf:
        dx_, dz_, k_ = cf["demiX"], cf["demiZ"], cf["coin"]
        contour = [(-dx_ + k_, -dz_), (dx_ - k_, -dz_), (dx_, -dz_ + k_), (dx_, dz_ - k_), (dx_ - k_, dz_), (-dx_ + k_, dz_), (-dx_, dz_ - k_), (-dx_, -dz_ + k_)]
        px_ = [monde_vers_px(cf["x"] + x, cf["z"] + z) for x, z in contour]
        d.polygon([(x + 6, z + 8) for x, z in px_], fill=pal["ombre"])
        d.polygon(px_, fill=teinte("#58a84c", pal["lumiere"]))
        for b_ in range(-dz_ + 4, dz_, 8):
            demi = dx_ - 0.3
            (ax, az), (bx, bz) = monde_vers_px(cf["x"] - demi, cf["z"] + b_), monde_vers_px(cf["x"] + demi, cf["z"] + min(b_ + 4, dz_ - k_))
            d.rectangle((ax, az, bx, bz), fill=teinte("#66b757", pal["lumiere"]))
        d.line(px_ + px_[:1], fill=pal["ligne"], width=5, joint="curve")
        (ax, az), (bx, bz) = monde_vers_px(cf["x"] - dx_, cf["z"]), monde_vers_px(cf["x"] + dx_, cf["z"])
        d.line([(ax, az), (bx, bz)], fill=pal["ligne"], width=3)
        cx_, cz_ = monde_vers_px(cf["x"], cf["z"])
        r = 3.0 / SIZE * N
        d.ellipse((cx_ - r, cz_ - r, cx_ + r, cz_ + r), outline=pal["ligne"], width=3)
        bu = cf["but"]
        for s_, hexa in ((-1, "#35c8ec"), (1, "#e0483f")):
            z0_, z1_ = sorted((cf["z"] + s_ * dz_, cf["z"] + s_ * (dz_ + bu["profondeur"])))
            (ax, az), (bx, bz) = monde_vers_px(cf["x"] - bu["largeur"] / 2, z0_), monde_vers_px(cf["x"] + bu["largeur"] / 2, z1_)
            d.rectangle((ax, az, bx, bz), fill=teinte("#f4f1ea", pal["lumiere"]), outline=teinte(hexa, 1.0 if nom == "nuit" else pal["lumiere"]), width=4)
    for pt in GEN["ponts"]:
        d.line([monde_vers_px(*pt["a"]), monde_vers_px(*pt["b"])], fill=pal["bois"], width=int(pt["w"] / SIZE * N))
    # ponton de pêche : l'allée puis la plateforme du bout (4 m de large)
    pe = L["peche"]
    xp = pe["x1"] + 3.0
    d.line([monde_vers_px(pe["x0"], pe["z"]), monde_vers_px(xp, pe["z"])], fill=pal["bois"], width=int(pe["w"] / SIZE * N))
    (ax, az), (bx, bz) = monde_vers_px(pe["x1"], pe["z"] - 2.0), monde_vers_px(xp, pe["z"] + 2.0)
    d.rectangle((min(ax, bx), min(az, bz), max(ax, bx), max(az, bz)), fill=pal["bois"])
    for x, z, t_, y in GEN["rochers"]:
        px, pz = monde_vers_px(x, z)
        r = t_ * 1.1 / SIZE * N
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=pal["roche"])

    # rochers des falaises et affleurements (scripts/terrain.py, genere.json clé falaises)
    for o in GEN.get("falaises", []):
        px, pz = monde_vers_px(o[1], o[2])
        r = max(o[5], o[6]) / 2 / SIZE * N
        d.ellipse((px - r + 4, pz - r + 5, px + r + 4, pz + r + 5), fill=pal["ombre"])
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=pal["roche"])
    # spots du sprint 3 (blender/biomes.py) : leur emprise en clair, dessinée sous les arbres
    for id_, sp in L.get("spots", {}).items():
        for f_ in sp.get("emprise", []) or []:
            if len(f_) == 3:
                px, pz = monde_vers_px(f_[0], f_[1])
                r = f_[2] / SIZE * N
                d.ellipse((px - r, pz - r, px + r, pz + r), fill=teinte("#e6d3a8", pal["lumiere"]) + (110,))
            else:
                (ax, az), (bx, bz) = monde_vers_px(f_[0], f_[1]), monde_vers_px(f_[2], f_[3])
                d.rounded_rectangle((ax, az, bx, bz), radius=10, fill=teinte("#e6d3a8", pal["lumiere"]) + (110,))
    # arbres et buissons : des pastilles
    for genre, rayon in (("oak", 2.6), ("birch", 2.0), ("cherry", 2.2)):
        for x, y, z, *_ in P.get(genre, []):
            px, pz = monde_vers_px(x, z)
            r = rayon / SIZE * N
            d.ellipse((px - r + 6, pz - r + 8, px + r + 6, pz + r + 8), fill=pal["ombre"])
            couleur = {"oak": pal["arbre"], "birch": teinte("#d99a3a", pal["lumiere"]), "cherry": teinte("#e98fb6", pal["lumiere"])}[genre]
            d.ellipse((px - r, pz - r, px + r, pz + r), fill=couleur)
    # essences des biomes (scripts/placements.py) : sapins, chênes roux ; palmiers et cyprès posés par Blender
    for genre, rayon, hexa in (("pine", 1.9, "#2f6b4a"), ("oakAutumn", 2.5, "#c8642a")):
        for x, y, z, *_ in P.get(genre, []):
            px, pz = monde_vers_px(x, z)
            r = rayon / SIZE * N
            d.ellipse((px - r + 6, pz - r + 8, px + r + 6, pz + r + 8), fill=pal["ombre"])
            d.ellipse((px - r, pz - r, px + r, pz + r), fill=teinte(hexa, pal["lumiere"]))
    for genre, rayon, hexa in (("palmiers", 2.0, "#4f9a3c"), ("cypres", 0.9, "#2c5a3a")):
        for x, z, *_ in GEN.get("vegetation", {}).get(genre, []):
            px, pz = monde_vers_px(x, z)
            r = rayon / SIZE * N
            d.ellipse((px - r, pz - r, px + r, pz + r), fill=teinte(hexa, pal["lumiere"]))
    for x, y, z, *_ in P.get("bushes", []):
        px, pz = monde_vers_px(x, z)
        r = 0.9 / SIZE * N
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=pal["arbre"])

    # la place centrale : sol ocre, promenade pavée sur trois côtés, places du paddock, livre du CV
    # (dessinée après le goudron : la traverse s'arrête à son bord ; la route du nord la longe)
    pl = L["place"]
    (ax, az), (bx, bz) = monde_vers_px(pl["x"] - pl["demiX"], pl["z"] - pl["demiZ"]), monde_vers_px(pl["x"] + pl["demiX"], pl["z"] + pl["demiZ"])
    bo_ = pl["bordure"] / SIZE * N
    d.rectangle((ax, az, bx, bz), fill=teinte("#9d9fa9", pal["lumiere"]))
    d.rectangle((ax + bo_, az, bx - bo_, bz - bo_), fill=teinte("#cf8c5c", pal["lumiere"]))
    pk = L["paddock"]
    for q in pk["places"]:
        (cx0, cz0), (cx1, cz1) = (monde_vers_px(q["x"] - pk["largeur"] / 2, q["z"] - pk["longueur"] / 2),
                                  monde_vers_px(q["x"] + pk["largeur"] / 2, q["z"] + pk["longueur"] / 2))
        d.line([(cx0, cz0), (cx0, cz1), (cx1, cz1), (cx1, cz0)], fill=pal["ligne"], width=4)
    cv = L["affiches"]["cv"]
    d.rounded_rectangle((*monde_vers_px(cv["x"] - 3.26, cv["z"] - 1.36), *monde_vers_px(cv["x"] + 3.26, cv["z"] + 1.36)), 1.36 / SIZE * N,
                        fill=teinte("#ece4d4", pal["lumiere"]))
    d.rectangle((*monde_vers_px(cv["x"] - 2.95, cv["z"] - 0.95), *monde_vers_px(cv["x"] + 2.95, cv["z"] + 0.95)), fill=teinte("#2a3f7a", pal["lumiere"]))
    for s in (0, 1):
        d.rectangle((*monde_vers_px(cv["x"] - 2.7 + 2.75 * s, cv["z"] - 0.72), *monde_vers_px(cv["x"] - 0.05 + 2.75 * s, cv["z"] + 0.72)),
                    fill=teinte("#f6eedb", pal["lumiere"]))
    # le goudron de la route du nord repasse par-dessus le bord de la place
    for t in GEN["routes"]:
        if t["route"] in ("boucle-ouest", "route-sud", "acces-circuit"):
            p = [monde_vers_px(x, z) for x, z in t["pts"] if abs(x - pl["x"]) < pl["demiX"] + 8 and abs(z - pl["z"]) < pl["demiZ"] + 8]
            if len(p) > 1:
                d.line(p, fill=pal["goudron"], width=int(t["w"] / SIZE * N), joint="curve")
    for x, y, z, *_ in P.get("platane", []):
        px, pz = monde_vers_px(x, z)
        r = 2.6 / SIZE * N
        d.ellipse((px - r + 6, pz - r + 8, px + r + 6, pz + r + 8), fill=pal["ombre"])
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=teinte("#7ba43c", pal["lumiere"]))

    # rangées de maisons autour de la place (blender/bellecour.py) : quatre toits de zinc chacune, et la statue
    for x0, z0, x1, z1 in MAISONS:
        long_x = x1 - x0 > z1 - z0
        (rx0, rz0), (rx1, rz1) = monde_vers_px(x0, z0), monde_vers_px(x1, z1)
        d.rectangle((rx0 + 10, rz0 + 14, rx1 + 10, rz1 + 14), fill=pal["ombre"])
        for k in range(4):
            q = ((rx0 + (rx1 - rx0) * k / 4, rz0, rx0 + (rx1 - rx0) * (k + 1) / 4, rz1) if long_x
                 else (rx0, rz0 + (rz1 - rz0) * k / 4, rx1, rz0 + (rz1 - rz0) * (k + 1) / 4))
            d.rectangle(q, fill=teinte("#6f7c94" if k % 2 else "#7f8ca4", pal["lumiere"]), outline=teinte("#566078", pal["lumiere"]), width=4)
    # le passage voûté, à cheval sur la traverse : un seul toit, son étoile dorée au milieu
    (rx0, rz0), (rx1, rz1) = monde_vers_px(*PASSAGE[:2]), monde_vers_px(*PASSAGE[2:])
    d.rectangle((rx0 + 10, rz0 + 14, rx1 + 10, rz1 + 14), fill=pal["ombre"])
    d.rectangle((rx0, rz0, rx1, rz1), fill=teinte("#64718a", pal["lumiere"]), outline=teinte("#d9a63a", pal["lumiere"]), width=6)
    ex, ez, er = (rx0 + rx1) / 2, (rz0 + rz1) / 2, 1.7 / SIZE * N
    d.polygon([(ex + er * (1 if k % 2 == 0 else 0.42) * math.sin(math.pi * k / 5), ez - er * (1 if k % 2 == 0 else 0.42) * math.cos(math.pi * k / 5)) for k in range(10)],
              fill=teinte("#f0c04a", pal["lumiere"]))
    d.rectangle((*monde_vers_px(-6.4, 9.2), *monde_vers_px(-3.8, 12.8)), fill=teinte("#ece4d4", pal["lumiere"]), outline=teinte("#6d7a60", pal["lumiere"]), width=5)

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

    # îlot du phare : esplanade, labo (toit bleu) et phare (pastille blanche cerclée de bleu)
    for ilot in L.get("archipel", {}).get("ilots", []):
        if "labo" not in ilot:
            continue
        e, la, ph = ilot["esplanade"], ilot["labo"], ilot["phare"]
        px, pz = monde_vers_px(e["x"], e["z"])
        r = e["r"] / SIZE * N
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=teinte("#e8e2d4", pal["lumiere"]))
        pts = rectangle(la["x"], la["z"], la["w"], la["d"], la["angle"])
        d.polygon([(x + 10, z + 14) for x, z in pts], fill=pal["ombre"])
        d.polygon(pts, fill=teinte("#eceff2", pal["lumiere"]), outline=teinte("#3d6fd0", pal["lumiere"]), width=6)
        cx_, cz_ = monde_vers_px(la["x"], la["z"])
        rc = 2.0 / SIZE * N
        d.ellipse((cx_ - rc, cz_ - rc, cx_ + rc, cz_ + rc), fill=teinte("#7fb4ff", 1.0 if nom == "nuit" else pal["lumiere"]))
        px, pz = monde_vers_px(ph["x"], ph["z"])
        r = 2.6 / SIZE * N
        d.ellipse((px - r + 10, pz - r + 14, px + r + 10, pz + r + 14), fill=pal["ombre"])
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=teinte("#f4f1ea", pal["lumiere"]), outline=teinte("#2f5fc0", pal["lumiere"]), width=7)
        r *= 0.45
        d.ellipse((px - r, pz - r, px + r, pz + r), fill=(255, 205, 110, 255) if nom == "nuit" else teinte("#c8463a", pal["lumiere"]))

    # la route musicale en dalles de couleur, une étoile dorée sur chaque spot
    rm = GEN.get("dalles")
    if rm:
        couleurs = ["#e0483f", "#ef7d32", "#f2c230", "#7cc243", "#35c8ec", "#5b6cf0", "#b05be0"]
        for k_, (x, z, *_) in enumerate(rm["pts"]):
            px, pz = monde_vers_px(x, z)
            r = 0.75 / SIZE * N * 1.4
            d.rectangle((px - r, pz - r, px + r, pz + r), fill=teinte(couleurs[k_ % len(couleurs)], 1.0 if nom == "nuit" else pal["lumiere"]))
    for id_, sp in L.get("spots", {}).items():
        px, pz = monde_vers_px(sp["x"], sp["z"])
        r1, r2 = 17, 7
        etoile = [(px + (r1 if q % 2 == 0 else r2) * math.sin(q * math.pi / 5), pz - (r1 if q % 2 == 0 else r2) * math.cos(q * math.pi / 5)) for q in range(10)]
        d.polygon([(x + 4, z + 5) for x, z in etoile], fill=pal["ombre"])
        d.polygon(etoile, fill=(242, 200, 74, 255), outline=teinte("#7a5a12", 1.0), width=2)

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
