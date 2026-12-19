"""
Couleurs du chantier place-labo (sprint 3) : cases 128 à 159 de la palette.

Importé par blender/place.py et blender/archipel.py, et par lib.write_palette (charger_palettes) pour que
palette.png contienne ces cases quel que soit le script qui l'écrit. Ajouter à la fin de la liste.
"""
from lib import ajouter_couleurs

ajouter_couleurs(128, [
    # mobilier de la place : fonte vert bouteille du kiosque et des caisses à oranger, zinc du toit
    ("vertFonte", "#24523f"), ("vertFonteClair", "#357359"), ("zinc", "#94a1ae"), ("zincOmbre", "#737f8e"),
    # motif du sol : deux ocres proches de celui de l'esplanade (#cf8c5c), ton sur ton
    ("ocreRosace", "#bf7a4b"), ("ocrePale", "#dea77d"),
    # panneaux des biomes : pinède, sakura, campus d'automne, crique
    ("biomePinede", "#2e6650"), ("biomeSakura", "#e684aa"), ("biomeAutomne", "#d9772b"), ("biomeCrique", "#2aa39b"),
    # labo : sièges et tapis
    ("tissuLabo", "#5b86d6"), ("tapisLabo", "#dfe6ee"),
])
