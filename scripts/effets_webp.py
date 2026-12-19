"""Passe les rendus Cycles de blender/effets.py (static/yani/effets/*.png) en webp prêts pour le jeu.

La brume volumique de Cycles laisse un voile de fond (gris de 17 à 80 selon le rendu) : on le retire par un
réglage de niveaux, puis une fenêtre douce ramène les bords à zéro (sinon le carré du sprite se voit).
- halo, etincelle, lidar : masques en niveaux de gris (le jeu lit le canal rouge) ;
- fumee, onde : planches 4×4 en RGBA, gardées telles quelles (fond déjà transparent).
Usage : python3 scripts/effets_webp.py   (depuis la racine du dépôt)
"""
import os

import numpy as np
from PIL import Image

DOSSIER = "static/yani/effets"


def niveaux(a, bas):
    return np.clip((a - bas) / max(1.0, 255.0 - bas), 0, 1)


def fenetre(h, w, forme="rond"):
    y, x = np.mgrid[0:h, 0:w]
    u = (x + 0.5) / w * 2 - 1
    v = (y + 0.5) / h * 2 - 1
    if forme == "rond":
        r = np.sqrt(u * u + v * v)
        return np.clip(1 - r, 0, 1) ** 0.6
    # bords seulement (lidar : u = rayon, v = distance) : fondu sur 6 % de chaque côté
    bord = np.minimum(np.minimum(1 + u, 1 - u), np.minimum(1 + v, 1 - v)) / 0.12
    return np.clip(bord, 0, 1)


def masque(nom, forme, gamma=1.0):
    im = Image.open(os.path.join(DOSSIER, nom + ".png")).convert("L")
    a = np.asarray(im, dtype=np.float32)
    bas = np.percentile(a, 8)
    m = niveaux(a, bas) ** gamma * fenetre(*a.shape, forme)
    sortie = Image.fromarray((m * 255 + 0.5).astype(np.uint8), "L").convert("RGB")
    sortie.save(os.path.join(DOSSIER, nom + ".webp"), lossless=True)
    print(nom, "fond retiré", round(float(bas)), "max", round(float(m.max()), 3))


def planche(nom):
    im = Image.open(os.path.join(DOSSIER, nom + ".png")).convert("RGBA")
    im.save(os.path.join(DOSSIER, nom + ".webp"), quality=90, alpha_quality=95, method=6)
    print(nom, "planche", im.size)


masque("halo", "rond", 0.9)
masque("etincelle", "rond", 1.2)
masque("lidar", "bords", 1.0)
planche("fumee")
planche("onde")
