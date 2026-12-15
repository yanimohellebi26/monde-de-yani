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


def lagunes():
    """contours lissés des lagunes"""
    return [reseau.lisser(g["pts"], True, 0.8) for g in L.get("lagunes", [])]


def canaux():
    return [(reseau.lisser(c["pts"], False, 0.8), c["w"]) for c in L.get("canaux", [])]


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
    pres_mer = mer[ri, ci] | (loin_mer[ri, ci] < 2)
    lp = np.where(pres_mer, plage, plage_int)

    B = np.zeros_like(R)
    sur_plage = terre & (d > -lp)
    B = np.where(sur_plage, smooth(d, -lp, 0) * 0.2, B)
    prof_mer = 0.2 + 0.8 * smooth(d, 0, 22)
    prof_int = 0.2 + 0.72 * smooth(d, 0, 6.5)
    B = np.where(~terre, np.where(mer, prof_mer, np.maximum(prof_int, prof_mer * (1 - smooth(loin_mer, 0, 10)))), B)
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
    taches = smooth(champ, seuil, seuil + 0.35)
    # moins d'herbe près de l'eau : la plage reste du sable
    taches *= 1 - smooth(d, -lp - 3.5, -lp + 0.5)
    taches *= terre

    return {"X": X, "Z": Z, "terre": terre, "mer": mer, "d": d, "B": B, "herbe": taches, "m": m_par_px,
            "plage": lp, "routes": tout, "ponts": ponts(terre, tout)}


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
