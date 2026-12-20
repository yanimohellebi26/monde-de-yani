"""
Couleurs du chantier « place » (sprint 6) : cases 140 à 159 de la palette (la plage 128-159 est celle de la
place ; 128 à 139 sont dans palette_placelabo.py).

Importé par blender/place.py, et par lib.write_palette (charger_palettes). Ajouter à la fin de la liste.
"""
from lib import ajouter_couleurs

ajouter_couleurs(140, [
    # bordures de granit entre le stabilisé et les pavés, et leurs joints
    ("granit", "#b3afa6"), ("granitClair", "#c4c0b6"), ("granitJoint", "#77726b"),
    # plaque de rue bleue (émail), fonte des regards
    ("emailRue", "#2f5591"), ("fonteRegard", "#4b4d53"),
    # feuilles de platane tombées
    ("feuilleMorte", "#9d7b3d"), ("feuilleMorte2", "#7f6a34"), ("feuilleMorte3", "#a8642f"),
    # colonne Morris : vert sombre, affiches
    ("vertMorris", "#2e4a3c"), ("afficheBleu", "#3b5f9a"), ("afficheMoutarde", "#cf9f45"), ("afficheRouge", "#b04a3e"),
    # terrasse du café : marbre des guéridons, rotin des chaises, toile des parasols
    ("marbre", "#e6e1d6"), ("rotin", "#a87a4c"), ("toileParasol", "#3f5f8f"),
    # vélos en libre-service : cadre gris, garde-boue rouge
    ("veloGris", "#a2a8b1"), ("veloRouge", "#b2433b"),
])
