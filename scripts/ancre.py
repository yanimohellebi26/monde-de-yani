"""Ancre du décor tiré au sort (sprint 6, bords).

Les arbres, buissons, fleurs, lampadaires, briques, caisses, le petit décor des biomes (scripts/placements.py) et
les rochers, blocs et palmiers de scripts/terrain.py viennent d'un tirage au sort. Retoucher une route changeait
ce tirage sur toute l'île, et défaisait des corrections vérifiées à la main (sommets des buttes dégagés,
cerisiers replantés, trajets du pilote auto, visibilité des biomes).

scripts/ancre-decor.json garde le décor de master 7d547bb et les routes d'alors. Hors des zones retouchées, on
reprend ce décor tel quel ; dans une zone retouchée, on prend le nouveau tirage. Une zone retouchée, c'est :
- là où la distance à la route a changé de plus de 15 cm, jusqu'à 16 m du goudron (ancien ou nouveau) ;
- les tabliers des ponts (élargis dans blender/decor.py) et 3 m au-delà de leurs bouts ;
- les disques de DISQUES (sortie d'un virage dégagée…) ;
- un objet dont le sol a bougé de plus de 5 cm (talus d'une route déplacée, dune rabotée).
Dans une zone retouchée, un objet de master reste s'il respecte encore les règles de pose ; sinon il est retiré
et remplacé, un pour un au plus, par l'objet le plus proche du nouveau tirage (voir fusionner).

Pour changer volontairement une règle de tirage sur toute l'île, lancer avec YANI_SANS_ANCRE=1, vérifier, puis
reconstruire l'ancre à partir du nouveau résultat.
"""
import json
import math
import os

import numpy as np
from scipy import ndimage

import ile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FICHIER = os.path.join(ROOT, "scripts", "ancre-decor.json")
ECART_DISTANCE = 0.15      # m : la route n'a pas bougé en dessous
PORTEE = 16.0              # m : au-delà, une route déplacée ne change rien au tirage voisin (talus : 14 m)
# sortie du virage serré au sud du pont de la boucle ouest : rien de solide (scripts/placements.py, terrain.py)
DISQUES = [(-55.0, 3.5, 4.5)]


def charger():
    if os.environ.get("YANI_SANS_ANCRE") or not os.path.exists(FICHIER):
        return None
    return json.load(open(FICHIER))


class Zone:
    def __init__(self, ancre, routes, ponts, size, px, disques=DISQUES):
        self.size = size
        m_av = ile.masque_routes(px, ancre["routes"]) > 0.5
        m_ap = ile.masque_routes(px, routes) > 0.5
        pas = size / px
        d_av = ndimage.distance_transform_edt(~m_av) * pas
        d_ap = ndimage.distance_transform_edt(~m_ap) * pas
        z = (np.abs(d_av - d_ap) > ECART_DISTANCE) & (np.minimum(d_av, d_ap) < PORTEE)
        g = (np.arange(px) + 0.5) / px * size - size / 2
        X, Z = np.meshgrid(g, g)
        dur = np.zeros_like(z)
        for p in ponts:
            (ax, az), (bx, bz) = p["a"], p["b"]
            lg = math.hypot(bx - ax, bz - az) or 1
            ux, uz = (bx - ax) / lg, (bz - az) / lg
            le = (X - ax) * ux + (Z - az) * uz
            tr = np.abs(-(X - ax) * uz + (Z - az) * ux)
            dur |= (le > -3) & (le < lg + 3) & (tr < p["w"] / 2 + 4.75)
        for x, zz, r in disques:
            dur |= (X - x) ** 2 + (Z - zz) ** 2 < r * r
        self.dur = dur              # là, rien de la base ne reste, même valide
        self.champ = z | dur

    def dedans(self, x, z):
        return bool(ile.echantillon(self.champ, x, z))

    def interdit(self, x, z):
        return bool(ile.echantillon(self.dur, x, z))


def _groupes(objs, xz, rayon):
    """objets proches (piles de caisses, murets de briques) : ils restent ou partent ensemble"""
    gr = []
    for o in objs:
        for g in gr:
            if any(math.dist(xz(o), xz(q)) < rayon for q in g):
                g.append(o)
                break
        else:
            gr.append([o])
    return gr


def fusionner(base, sols, neufs, zone, xz, ecart, haut=None, groupe=0.0, valide=None):
    """Décor final : la base (master), moins ce qui gêne, plus du nouveau tirage pour combler.

    - Un objet de la base hors de la zone, sur un sol qui n'a pas bougé (haut(x, z) contre sols[i], 5 cm), reste.
    - Dans la zone (ou si son sol a bougé), il reste s'il passe valide(o) (les règles de pose avec les nouvelles
      routes) et n'est pas dans une partie « dure » de la zone (tablier élargi, sortie de virage dégagée).
    - Les objets retirés sont remplacés, un pour un au plus, par les objets du nouveau tirage les plus proches
      d'eux, dans la zone ou à moins de 6 m d'un retiré, à `ecart` m au moins de tout objet gardé.
    Avec `groupe`, les objets à moins de `groupe` m les uns des autres (une pile, un muret) vont ensemble."""
    bouge = set()
    if haut is not None:
        bouge = {id(o) for o, s in zip(base, sols) if abs(haut(*xz(o)) - s) > 0.05}

    def reste(o):
        x, z = xz(o)
        if not zone.dedans(x, z) and id(o) not in bouge:
            return True
        return valide is not None and not zone.interdit(x, z) and valide(o)

    if groupe:
        gb, gn = _groupes(base, xz, groupe), _groupes(neufs, xz, groupe)
    else:
        gb, gn = [[o] for o in base], [[o] for o in neufs]
    gardes = [o for g in gb if all(reste(o) for o in g) for o in g]
    ids = {id(o) for o in gardes}
    retires = [o for o in base if id(o) not in ids]

    def proche(g):
        return min((math.dist(xz(o), xz(r)) for o in g for r in retires), default=1e9)

    cands = [g for g in gn if (any(zone.dedans(*xz(o)) for o in g) or proche(g) < 6)
             and all(math.dist(xz(o), xz(q)) >= ecart for o in g for q in gardes)]
    cands.sort(key=proche)
    ajouts = []
    for g in cands:
        if len(ajouts) + len(g) > len(retires):
            break
        ajouts += g
    return gardes + ajouts, len(retires), len(ajouts)
