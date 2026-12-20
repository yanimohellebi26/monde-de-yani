#!/usr/bin/env python3
"""Motifs des projections de la Fête des Lumières (sources/yani/FeteLumieres.js).

Une image RGB de 1024 × 512 : deux carrés de 512, un motif en niveaux de gris par canal.
Carré de gauche (motifs qui se répètent) :
  R  soierie : un treillis de rosaces entrelacées, comme un damas de canut lyonnais ;
  G  vitrail : des cellules de verre de clartés inégales, cernées de plomb ;
  B  rubans : des bandes de lumière ondulées, très douces.
Carré de droite :
  R  lucioles : des points flous de tailles variées, qui se répètent (ils montent lentement dans le jeu) ;
  G  grain : un bruit doux qui se répète, pour que la lumière ne soit jamais unie (lampe, poussière, pierre) ;
  B  rosace : une grande rose de douze pétales, une seule, centrée, noire au bord (projetée au sol de la place).
Pas de canal alpha : le navigateur prémultiplie parfois l'alpha au décodage, ce qui abîmerait les motifs.

Tout est flouté : un projecteur posé à 15 m ne fait pas de bord net sur la pierre. Le jeu donne la couleur,
l'animation et l'intensité ; ici, seulement la forme.

    python3 scripts/fete_motifs.py   →   static/yani/fete/motifs.webp
"""
import os
import numpy as np
from PIL import Image

N = 512
RNG = np.random.default_rng(8122026)  # 8 décembre
ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "..", "static", "yani", "fete", "motifs.webp")

y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N  # [0, 1[


def flou(a, sigma):
    """flou gaussien périodique (le motif reste raccordable), par FFT"""
    f = np.fft.fftfreq(N)
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g)).astype(np.float32)


def norm(a, bas=0.0, haut=1.0):
    a = (a - a.min()) / (a.max() - a.min() + 1e-6)
    return bas + (haut - bas) * a


def dist_tore(px, py, cx, cy):
    dx = np.abs(px - cx)
    dy = np.abs(py - cy)
    dx = np.minimum(dx, 1 - dx)
    dy = np.minimum(dy, 1 - dy)
    return np.sqrt(dx * dx + dy * dy)


# ---------------------------------------------------------------- R : soierie (rosaces entrelacées)
def soierie():
    # réseau carré de 4 × 4 centres, plus les centres décalés : chaque anneau croise ses voisins et dessine
    # des pétales en amande (la « fleur de vie » couchée sur un damas)
    k = 4
    r = 0.5 / k * 1.42
    v = np.zeros((N, N), np.float32)
    centres = [((i + 0.5) / k, (j + 0.5) / k) for i in range(k) for j in range(k)]
    centres += [(i / k, j / k) for i in range(k) for j in range(k)]
    largeur = 0.010
    for cx, cy in centres:
        d = dist_tore(x, y, cx, cy)
        v += np.exp(-((d - r) / largeur) ** 2)
        # un petit cœur au centre de chaque rosace
        v += 0.55 * np.exp(-(d / 0.022) ** 2)
    v = np.minimum(v, 1.6)
    # un trait plus fin à mi-rayon, comme un fil d'or tissé
    for cx, cy in centres[: k * k]:
        d = dist_tore(x, y, cx, cy)
        v += 0.35 * np.exp(-((d - r * 0.48) / 0.006) ** 2)
    return norm(flou(v, 3.4))


# ---------------------------------------------------------------- G : vitrail
def vitrail():
    n = 26
    pts = RNG.random((n, 2)).astype(np.float32)
    clarte = (RNG.uniform(0.2, 1.0, n) ** 1.6).astype(np.float32)  # des verres sombres, quelques clairs
    d1 = np.full((N, N), 9.0, np.float32)
    d2 = np.full((N, N), 9.0, np.float32)
    idx = np.zeros((N, N), np.int32)
    for i, (cx, cy) in enumerate(pts):
        d = dist_tore(x, y, cx, cy)
        plus_proche = d < d1
        d2 = np.where(plus_proche, d1, np.minimum(d2, d))
        idx = np.where(plus_proche, i, idx)
        d1 = np.where(plus_proche, d, d1)
    bord = d2 - d1  # 0 sur le plomb
    plomb = np.clip(bord / 0.018, 0, 1) ** 0.8
    # le verre n'est pas uni : plus clair vers le centre de la cellule
    verre = clarte[idx] * (1 - 0.35 * np.clip(d1 / 0.12, 0, 1))
    return norm(flou(verre * plomb, 1.6))


# ---------------------------------------------------------------- B : rubans ondulés
def rubans():
    t = 2 * np.pi
    phase = 3 * x + 0.22 * np.sin(t * y) + 0.06 * np.sin(t * (2 * y + x))
    v = 0.5 + 0.5 * np.sin(t * phase)
    v = v ** 2.2
    # un second train, plus large et en biais, qui fait respirer le premier
    w = 0.5 + 0.5 * np.sin(t * (x + 2 * y) + 0.8 * np.sin(t * x))
    return norm(flou(v * (0.55 + 0.45 * w), 3.0))


# ---------------------------------------------------------------- lucioles
def lucioles():
    v = np.zeros((N, N), np.float32)
    for _ in range(70):
        cx, cy = RNG.random(2)
        r = RNG.uniform(0.006, 0.02)
        v += RNG.uniform(0.5, 1.0) * np.exp(-(dist_tore(x, y, cx, cy) / r) ** 2)
    return norm(np.minimum(flou(v, 1.2), 1.0))


# ---------------------------------------------------------------- grain
def grain():
    v = np.zeros((N, N), np.float32)
    for sigma, poids in ((24, 1.0), (10, 0.6), (4, 0.35), (1.5, 0.2)):
        v += poids * norm(flou(RNG.standard_normal((N, N)).astype(np.float32), sigma), -1, 1)
    return norm(v)


# ---------------------------------------------------------------- rosace (une seule, centrée)
def rosace():
    cx, cy = x - 0.5, y - 0.5
    r = np.sqrt(cx * cx + cy * cy) * 2  # 1 au bord du carré
    a = np.arctan2(cy, cx)
    petale = np.clip(np.cos(12 * a) * 0.5 + 0.5, 0, 1) ** 1.5
    petale_int = np.clip(np.cos(12 * a + np.pi) * 0.5 + 0.5, 0, 1) ** 3
    v = petale * np.exp(-((r - 0.62) / 0.22) ** 2)            # grands pétales
    v += 0.7 * petale_int * np.exp(-((r - 0.36) / 0.1) ** 2)    # petits pétales entre eux
    v += 0.8 * np.exp(-((r - 0.86) / 0.025) ** 2)               # anneau extérieur
    v += 0.6 * np.exp(-((r - 0.2) / 0.03) ** 2)                 # anneau du cœur
    v += 0.5 * np.exp(-(r / 0.08) ** 2)
    v *= np.clip((0.97 - r) / 0.06, 0, 1)
    return norm(flou(v, 1.8))


def main():
    gauche = np.stack([soierie(), vitrail(), rubans()], axis=-1)
    droite = np.stack([lucioles(), grain(), rosace()], axis=-1)
    image = np.clip(np.concatenate([gauche, droite], axis=1), 0, 1)
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    Image.fromarray((image * 255 + 0.5).astype(np.uint8), "RGB").save(SORTIE, "WEBP", quality=90, method=6)
    print(SORTIE, os.path.getsize(SORTIE) // 1024, "ko")


if __name__ == "__main__":
    main()
