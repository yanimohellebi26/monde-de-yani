"""
Peint la carte des halos de lumière lue par sources/yani/Halos.js.

    python3 scripts/lumieres.py      (après blender/decor.py, blender/batiments.py et scripts/placements.py)

Le moteur n'a qu'une lumière directionnelle : aucune lampe n'éclaire le sol. On peint donc, vue du
dessus, la lumière que chaque source devrait poser autour d'elle, et les matériaux l'ajoutent à leur
couleur. Sources : lampadaires et lanternes (sources/yani/placements.json), lanternes, enseignes,
fenêtres et lampes d'intérieur déclarées par les scripts Blender (blender/lumieres-*.json).

Écrit static/yani/lumieres/halos.webp, 2048×1024 : moitié gauche = extérieur (allumé la nuit),
moitié droite = intérieur des salles (allumé quand on est dans une salle). 192 m par moitié.
"""
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
N = 1024
MONDE = json.load(open(os.path.join(ROOT, "blender", "layout.json")))["worldSize"]

TEINTES = {
    "chaud": (1.00, 0.62, 0.30),   # flamme des lanternes
    "or": (1.00, 0.80, 0.48),      # fenêtres, lampes de bureau
    "blanc": (0.90, 0.93, 1.00),   # projecteurs
    # sprint 4 (enseignes) : plus de lueur de néon saturée au sol. Les anciennes teintes rose, cyan, violet,
    # rouge et vert gardent leur nom (les scripts Blender les citent) mais deviennent des teintes passées
    "rose": (0.96, 0.66, 0.62),    # était (1, 0.32, 0.78)
    "cyan": (0.70, 0.86, 0.86),    # était (0.35, 0.9, 1)
    "violet": (0.80, 0.72, 0.86),  # était (0.66, 0.42, 1)
    "rouge": (0.96, 0.58, 0.46),   # était (1, 0.3, 0.24)
    "vert": (0.78, 0.90, 0.66),    # était (0.55, 1, 0.45)
    "ecran": (0.70, 0.84, 1.00),
}

cs = (np.arange(N) + 0.5) / N * MONDE - MONDE / 2
X, Z = np.meshgrid(cs, cs)      # ligne 0 = z = −MONDE/2, comme le terrain


def peindre(sources):
    img = np.zeros((N, N, 3), np.float32)
    for s in sources:
        r = s["r"]
        x0, x1 = np.searchsorted(cs, s["x"] - r), np.searchsorted(cs, s["x"] + r)
        z0, z1 = np.searchsorted(cs, s["z"] - r), np.searchsorted(cs, s["z"] + r)
        if x1 <= x0 or z1 <= z0:
            continue
        d = np.hypot(X[z0:z1, x0:x1] - s["x"], Z[z0:z1, x0:x1] - s["z"]) / r
        # cœur vif puis longue traîne douce, comme une vraie flaque de lumière
        halo = np.clip(1 - d, 0, 1) ** 2 * (0.55 + 0.45 * np.exp(-(d * 3.2) ** 2))
        img[z0:z1, x0:x1] += halo[..., None] * np.array(TEINTES[s["c"]], np.float32) * s["f"]
    # les halos qui se recouvrent s'ajoutent sans saturer
    return 1 - np.exp(-img * 1.15)


dehors, salles = [], []
P = json.load(open(os.path.join(ROOT, "sources", "yani", "placements.json")))
for x, _, z, *_ in P["poleLights"]:
    dehors.append({"x": x, "z": z, "c": "chaud", "r": 7.5, "f": 1.0})
for x, _, z, *_ in P["lanterns"]:
    dehors.append({"x": x, "z": z, "c": "chaud", "r": 4.5, "f": 0.85})
for nom in ("decor", "batiments", "archipel", "bellecour"):
    chemin = os.path.join(ROOT, "blender", f"lumieres-{nom}.json")
    if os.path.exists(chemin):
        for s in json.load(open(chemin)):
            (salles if s.get("salle") else dehors).append(s)

carte = np.concatenate([peindre(dehors), peindre(salles)], axis=1)
sortie = os.path.join(ROOT, "static", "yani", "lumieres")
os.makedirs(sortie, exist_ok=True)
Image.fromarray((np.clip(carte, 0, 1) * 255).astype(np.uint8)).save(os.path.join(sortie, "halos.webp"), quality=90, method=6)
print(f"halos.webp : {len(dehors)} sources dehors, {len(salles)} en salle")
