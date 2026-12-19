"""
Couleurs des enseignes et des effets (sprint 4) : cases 167 à 191 de la palette.

Peintures mates et chaudes : bois peint, émail, laiton, papier d'affiche, toile d'auvent, et les teintes des
confettis, feuilles et pétales (blender/effets.py). Importé par blender/enseignes.py, et par lib.write_palette
(charger_palettes) pour que palette.png contienne ces cases quel que soit le script qui l'écrit.
Ajouter à la fin de la liste, sans changer l'ordre.
"""
from lib import ajouter_couleurs

ajouter_couleurs(167, [
    # lettres peintes et leur ombre
    ("enseigneCreme", "#efe2c4"), ("enseigneCremeOmbre", "#d6c49e"),
    # bois peint des planches, cadre de bois vieilli
    ("boisPeint", "#5e4130"), ("boisPeintClair", "#7f5a40"), ("boisVieilli", "#9c7a58"),
    # plaques émaillées : fond crème, bleu de Prusse, rouge brique
    ("emailFond", "#ebe1c9"), ("emailBleu", "#2c3e66"), ("emailRouge", "#a8443a"),
    # métaux mats : laiton, laiton à l'ombre, bronze, fonte noire des potences
    ("laitonMat", "#b8904f"), ("laitonOmbre", "#8d6a37"), ("bronze", "#7d5a3c"), ("fonteNoire", "#2b2a2e"),
    # peintures de façade
    ("peintureRouge", "#a94a3c"), ("peintureVert", "#3f6a52"), ("peintureMoutarde", "#c99a3e"), ("peintureBleu", "#3c5a88"),
    # affiches et auvents
    ("papierAffiche", "#f1e6cc"), ("encre", "#2a2522"), ("toileRayure", "#b8574a"), ("toileCreme", "#efe4cc"),
    # effets : confettis, pétales, feuilles
    ("sauge", "#8aa38a"), ("terracotta", "#c87650"), ("roseFane", "#d9a0a6"), ("bleuFane", "#7f9cc0"),
    ("feuilleRousse", "#b8652e"),
])
