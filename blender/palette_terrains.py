"""
Couleurs du chantier terrains (sprint 3, Car-Foot et circuit v2) : cases 160 à 191 de la palette.

Importé par blender/terrains.py, et par lib.write_palette (charger_palettes) pour que palette.png contienne ces
cases quel que soit le script qui l'écrit. Ajouter à la fin de la liste, sans changer l'ordre.
"""
from lib import ajouter_couleurs

ajouter_couleurs(160, [
    ("gazon", "#58a84c"), ("gazonClair", "#66b757"), ("asphalteStand", "#525b72"), ("betonStand", "#e4e7ec"),
    ("betonStandOmbre", "#c3c9d4"), ("solStand", "#8b93a6"), ("orTrophee", "#e9b93f"),
])
