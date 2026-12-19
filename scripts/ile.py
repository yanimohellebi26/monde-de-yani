"""
La forme de l'île, calculée sur une grille à partir de blender/layout.json :
côte, baies, lagunes et canaux, plages, profondeur d'eau, taches d'herbe.

Partagé par terrain.py (texture du sol et grille physique), placements.py, carte.py
et apercu.py. Toutes les distances sont en mètres ; nord = −z.

    champs = ile.calculer(512)   # dictionnaire de tableaux (lignes = z, colonnes = x)
"""
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import reseau

L = reseau.L
SIZE = L["worldSize"]
HALF = SIZE / 2


def smooth(a, e0, e1):
    t = np.clip((a - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def grille(px):
    cs = (np.arange(px) + 0.5) / px * SIZE - HALF
    return np.meshgrid(cs, cs)  # X[ligne, colonne] = x, Z[ligne, colonne] = z


def rayon_cote(a):
    """rayon de la côte dans la direction a (radians, 0 = nord, sens horaire) : un carré arrondi qui ondule"""
    I = L["ile"]
    ax, az = I["demi"]
    n = I["n"]
    s, c = np.abs(np.sin(a)), np.abs(np.cos(a))
    r = 1.0 / ((s / ax) ** n + (c / az) ** n) ** (1.0 / n)
    for amp, freq, ph in I["vagues"]:
        r = r + amp * np.sin(a * freq + ph)
    return r


def _bruit(px, graine, flou_m, X, Z):
    """bruit doux, entre 0 et 1 environ : bruit blanc flouté puis normalisé"""
    rnd = np.random.default_rng(graine)
    b = rnd.standard_normal((px, px))
    b = ndimage.gaussian_filter(b, flou_m / SIZE * px, mode="wrap")
    b = (b - b.mean()) / (b.std() + 1e-9)
    return b


def _toile(px, sur=2):
    img = Image.new("L", (px * sur, px * sur), 0)
    k = px * sur / SIZE

    def vers(x, z):
        return ((x + HALF) * k, (z + HALF) * k)
    return img, ImageDraw.Draw(img), k, vers


def _rendre(img, px):
    return np.asarray(img.resize((px, px), Image.LANCZOS)).astype(float) / 255


def dessiner_traits(px, traits, sur=2):
    """traits : liste (points, largeur) ; renvoie un masque 0..1 aux bords adoucis"""
    img, d, k, vers = _toile(px, sur)
    for pts, w in traits:
        p = [vers(x, z) for x, z in pts]
        lw = w * k
        if len(p) > 1:
            d.line(p, fill=255, width=max(1, int(round(lw))))
        for x, z in p:
            d.ellipse((x - lw / 2, z - lw / 2, x + lw / 2, z + lw / 2), fill=255)
    return _rendre(img, px)


def dessiner_polygones(px, polys, sur=2):
    img, d, k, vers = _toile(px, sur)
    for pts in polys:
        d.polygon([vers(x, z) for x, z in pts], fill=255)
    return _rendre(img, px)


def lagunes(bancs=False):
    """contours lissés des lagunes ; bancs = seulement celles qui reçoivent des bancs de série"""
    return [reseau.lisser(g["pts"], True, 0.8) for g in L.get("lagunes", []) if not bancs or g.get("banc", True)]


def hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def ondulation(X, Z, s=1.0):
    """bruit doux et déterministe, entre −1 et 1 environ, identique à toutes les résolutions"""
    return (np.sin(X * 0.071 * s + np.sin(Z * 0.047 * s) * 1.9)
            + np.sin(Z * 0.063 * s - X * 0.039 * s + 1.3)
            + 0.5 * np.sin((X - Z) * 0.117 * s + 0.6)) / 2.5


def biomes(X, Z, numeros, m_par_px):
    """Les biomes (layout.json, clé biomes) : pour chacun, un poids de 0 à 1 par pixel (somme = 1), puis les
    couleurs mélangées de la terre nue et de l'herbe, et le décalage du seuil des taches d'herbe.
    numeros = numéro d'îlot de chaque pixel (0 = île principale ou mer)."""
    Bm = L.get("biomes")
    if not Bm:
        return None
    liste = Bm["liste"]
    ond = Bm.get("ondulation", 0.0)
    Xo = X + ond * ondulation(X, Z)
    Zo = Z + ond * ondulation(Z + 40.0, X - 25.0)
    T = Bm.get("fondu", 10.0) / 4.0
    autour = [b for b in liste if "rayon" not in b]
    d = np.stack([np.hypot(Xo - b["graine"][0], Zo - b["graine"][1]) for b in autour])
    w = np.exp(-(d - d.min(axis=0)) / T)
    w /= w.sum(axis=0)
    # un îlot prend en entier le biome qui le cite (et l'eau à moins de 5 m de lui)
    ids_ilots = [i["id"] for i in L.get("archipel", {}).get("ilots", [])]
    sur_ilot = np.zeros(X.shape, bool)
    for k, b in enumerate(autour):
        for nom in b.get("ilots", []):
            if nom not in ids_ilots:
                continue
            masque = numeros == ids_ilots.index(nom) + 1
            masque = ndimage.distance_transform_edt(~masque) * m_par_px < 5.0
            w[:, masque] = 0
            w[k, masque] = 1
            sur_ilot |= masque
    poids = {}
    reste = np.ones(X.shape)
    for b in liste:
        if "rayon" in b:
            e = np.hypot((Xo - b["graine"][0]) / b["rayon"][0], (Zo - b["graine"][1]) / b["rayon"][1])
            poids[b["id"]] = (1 - smooth(e, 0.8, 1.3)) * ~sur_ilot
            reste = reste - poids[b["id"]]
    for k, b in enumerate(autour):
        poids[b["id"]] = w[k] * reste
    sol = sum(poids[b["id"]][..., None] * hex_rgb(b["sol"]) for b in liste)
    herbe = sum(poids[b["id"]][..., None] * hex_rgb(b["herbe"]) for b in liste)
    seuil = sum(poids[b["id"]] * b.get("seuil", 0.0) for b in liste)
    return {"ids": [b["id"] for b in liste], "poids": poids, "sol": sol, "herbe": herbe, "seuil": seuil}


def canaux():
    return [(reseau.lisser(c["pts"], False, 0.8), c["w"]) for c in L.get("canaux", [])]


def ilots():
    """îlots de l'archipel (layout.json, clé archipel) : contour lissé, largeur du chenal, et en option
    plage (largeur de sable côté mer) et herbe (part d'herbe imposée, 0 à 1)"""
    A = L.get("archipel", {})
    return [{**i, "contour": reseau.lisser(i["contour"], True, 0.8), "chenal": i.get("chenal", A.get("chenal", 10.0))}
            for i in A.get("ilots", [])]


def calculer(px=512):
    X, Z = grille(px)
    m_par_px = SIZE / px
    R = np.hypot(X, Z)
    A = np.arctan2(X, -Z)
    I = L["ile"]

    # ---------- terre et eau ----------
    terre = R < rayon_cote(A)
    for x, z, r in I.get("baies", []):
        terre &= np.hypot(X - x, Z - z) > r
    for x, z, r in I.get("caps", []):
        terre |= np.hypot(X - x, Z - z) < r
    # ---------- archipel : chaque îlot est un contour fermé. Autour de lui, un chenal de largeur fixe est
    # creusé dans l'île principale (bras d'eau), puis l'îlot est posé. Un îlot en pleine mer ne creuse rien.
    masques, largeurs = [], []
    ILOTS = ilots()
    for il in ILOTS:
        masque = dessiner_polygones(px, [il["contour"]]) > 0.5
        masques.append(masque)
        largeurs.append(il["chenal"])
        terre &= ndimage.distance_transform_edt(~masque) * m_par_px > il["chenal"]
    principale = terre.copy()
    numeros = np.zeros(terre.shape, np.int8)      # 0 = île principale ou mer, k = k-ième îlot
    chenaux = np.zeros(terre.shape, bool)         # l'eau prise entre un îlot et l'île principale
    if masques:
        loin_principale = ndimage.distance_transform_edt(~principale) * m_par_px
        for k, (masque, chenal) in enumerate(zip(masques, largeurs)):
            terre |= masque
            numeros[masque] = k + 1
            loin_ilot = ndimage.distance_transform_edt(~masque) * m_par_px
            chenaux |= (loin_ilot < chenal + 3) & (loin_principale < chenal + 3)
        chenaux &= ~terre
    cote = terre.copy()
    eau_int = np.maximum(dessiner_polygones(px, lagunes()), dessiner_traits(px, canaux())) > 0.5
    terre &= ~eau_int

    # bords francs en distances signées : d < 0 sur terre, > 0 dans l'eau
    dans_terre = ndimage.distance_transform_edt(terre) * m_par_px
    dans_eau = ndimage.distance_transform_edt(~terre) * m_par_px
    d = np.where(terre, -dans_terre, dans_eau)

    # la mer : l'eau qui touche le bord du monde ; le reste (lagunes, canaux fermés) est intérieur
    etiquettes, _ = ndimage.label(~cote)
    bords = set(np.unique(np.concatenate([etiquettes[0], etiquettes[-1], etiquettes[:, 0], etiquettes[:, -1]]))) - {0}
    mer = np.isin(etiquettes, list(bords))
    # à l'embouchure d'un canal, on passe en douceur de la profondeur de lagune à celle de la mer
    loin_mer = ndimage.distance_transform_edt(~mer) * m_par_px

    plage = I["plage"]
    plage_int = I.get("plageLagune", 3.5)
    # largeur de plage selon l'eau la plus proche (mer ou lagune)
    _, (ri, ci) = ndimage.distance_transform_edt(terre, return_indices=True)
    pres_mer = (mer[ri, ci] | (loin_mer[ri, ci] < 2)) & ~chenaux[ri, ci]
    lp = np.where(pres_mer, plage, plage_int)      # le long d'un bras d'eau : une berge étroite, comme une lagune
    for k, il in enumerate(ILOTS):
        if "plage" in il:
            lp = np.where((numeros == k + 1) & pres_mer, il["plage"], lp)
    # une lagune peut avoir sa propre largeur de berge (le bassin koï : 1 m)
    for g in L.get("lagunes", []):
        if "plage" in g:
            dans = dessiner_polygones(px, [reseau.lisser(g["pts"], True, 0.8)]) > 0.3
            lp = np.where(dans[ri, ci], g["plage"], lp)

    B = np.zeros_like(R)
    sur_plage = terre & (d > -lp)
    B = np.where(sur_plage, smooth(d, -lp, 0) * 0.2, B)
    prof_mer = 0.2 + 0.8 * smooth(d, 0, 22)
    prof_int = 0.2 + 0.72 * smooth(d, 0, 6.5)
    # un bras d'eau est étroit : avec le profil de la mer il resterait à 15 cm d'eau et on le passerait à gué.
    # Il descend à 0,8 m au milieu (turquoise, pas bleu nuit), fondu vers le profil de la mer à ses deux bouts.
    # abri : part de l'eau voisine qui appartient à un bras (1 au milieu d'un bras, 0 au large) ; le fond remonte
    # donc en douceur sur une vingtaine de mètres à chaque embouchure, sans marche
    sigma = 9.0 / m_par_px
    abri = ndimage.gaussian_filter(chenaux.astype(float), sigma) / (ndimage.gaussian_filter((~cote).astype(float), sigma) + 1e-6)
    abri = smooth(abri, 0.15, 0.85)
    prof_bras = np.maximum(prof_mer, 0.2 + 0.34 * smooth(d, 0, 4.5) * abri)
    B = np.where(~terre, np.where(mer, prof_bras, np.maximum(prof_int, prof_mer * (1 - smooth(loin_mer, 0, 10)))), B)
    # sous les routes et le circuit, la plage est aplanie : on roule à plat jusqu'aux ponts
    tout = reseau.routes()
    sol_route = masque_routes(px, tout, reseau.circuit(), marge=2.0)
    B = np.where(terre, B * (1 - sol_route), B)
    bord = np.maximum(np.abs(X), np.abs(Z))
    B = np.maximum(B, smooth(bord, HALF - 6, HALF - 1))

    # ---------- herbe : des taches organiques ----------
    H = L.get("herbe", {})
    b1 = _bruit(px, H.get("graine", 11), H.get("taille", 7.0), X, Z)
    b2 = _bruit(px, H.get("graine", 11) + 1, H.get("taille", 7.0) * 0.45, X, Z)
    champ = b1 * 0.8 + b2 * 0.35
    seuil = H.get("seuil", -0.1)
    BIOMES = biomes(X, Z, numeros, m_par_px)
    if BIOMES:
        seuil = seuil + BIOMES["seuil"]
    taches = smooth(champ, seuil, seuil + 0.35)
    for k, il in enumerate(ILOTS):
        if "herbe" in il:
            taches = np.where(numeros == k + 1, np.maximum(taches, il["herbe"]), taches)
    # moins d'herbe près de l'eau : la plage reste du sable
    taches *= 1 - smooth(d, -lp - 3.5, -lp + 0.5)
    taches *= terre

    return {"X": X, "Z": Z, "terre": terre, "mer": mer, "d": d, "B": B, "herbe": taches, "m": m_par_px,
            "plage": lp, "routes": tout, "ponts": ponts(terre, tout), "chenaux": chenaux, "ilots": numeros,
            "biomes": BIOMES}


def echantillon(champ, x, z):
    px = champ.shape[0]
    c = int(np.clip((x / SIZE + 0.5) * px, 0, px - 1))
    r = int(np.clip((z / SIZE + 0.5) * px, 0, px - 1))
    return champ[r, c]


def masque_routes(px, routes, circuit=None, marge=0.0):
    traits = [(r["pts"], r["w"] + marge) for r in routes]
    if circuit:
        traits.append((circuit["pts"] + circuit["pts"][:1], circuit["w"] + marge))
    return dessiner_traits(px, traits)


def ponts(terre, routes, marge=1.4):
    """là où une route passe au-dessus de l'eau : un tablier droit d'une rive à l'autre"""
    out = []
    for r in routes:
        pts = reseau.lisser(r["pts"], r["ferme"], 0.5) if r["type"] == "allee" else r["pts"]
        sec = [bool(echantillon(terre, x, z)) for x, z in pts]
        i = 0
        while i < len(pts):
            if sec[i]:
                i += 1
                continue
            j = i
            while j < len(pts) and not sec[j]:
                j += 1
            if i == 0 or j >= len(pts):  # la route finit dans l'eau : pas de pont
                i = j
                continue
            (ax, az), (bx, bz) = pts[i - 1], pts[j]
            l = math.hypot(bx - ax, bz - az) or 1
            ux, uz = (bx - ax) / l, (bz - az) / l
            a = (ax - ux * marge, az - uz * marge)
            b = (bx + ux * marge, bz + uz * marge)
            out.append({"id": f"pont-{r['id']}-{len(out)}", "route": r["id"], "a": a, "b": b,
                        "w": r["w"] + 1.0, "longueur": l + 2 * marge})
            i = j
    return out
