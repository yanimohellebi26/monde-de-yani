"""
Couleurs des biomes et des spots du sprint 3 (blender/biomes.py) : cases 192 à 239 de la palette.
Tout script qui écrit static/yani/palette.png doit importer ce module, sinon ces cases restent magenta.
Ajouter à la fin de la liste, sans changer l'ordre : les modèles exportés lisent la couleur par son numéro de case.
"""
from lib import ajouter_couleurs

ajouter_couleurs(192, [
    ("rougePont", "#c93a2e"), ("rougePontFonce", "#9e2a23"), ("bambou", "#86b356"), ("bambouFonce", "#5f8f43"),
    ("bambouFeuille", "#6aa84a"), ("pierreZen", "#b9b3a6"), ("pierreZenFonce", "#8d887d"), ("gravierZen", "#e6dfcf"),
    ("gravierZenRaie", "#cfc6b2"), ("mousseZen", "#6f9d4f"), ("koiOrange", "#f27a2a"), ("koiBlanc", "#f7f0e4"),
    ("nenuphar", "#4f9a5c"), ("portique", "#333a4c"), ("ecranToile", "#f1eee6"), ("paveDrive", "#b7a58f"),
    ("paveDriveFonce", "#a3907a"), ("rougePop", "#d63a30"), ("cremePop", "#fbefc8"), ("vertBouquin", "#2f5d47"),
    ("vertBouquinFonce", "#23483a"), ("vertKiosque", "#3f7361"), ("zinc", "#8ea3ad"), ("crepi", "#efe1c6"),
    ("pierreMoulin", "#a59c8f"), ("troncPalmier", "#a37d55"), ("palme", "#4d9a4b"), ("palmeClaire", "#6db655"),
    ("palmeFonce", "#3c7d42"), ("cypres", "#3a6a47"), ("hamacBleu", "#3d7fba"), ("barqueBleu", "#3a76ad"),
    ("boisFlotte", "#b8a78f"), ("ecorceGeant", "#7b5a41"), ("terreau", "#6a4a36"), ("ruche", "#f1d684"),
    ("rucheMiel", "#e3b247"), ("verreSerre", "#c4e6e6"), ("bleuJumelles", "#3f69a6"), ("noixCoco", "#6b4a30"),
    # sprint 4 (reliefs) : rochers des falaises, décor des biomes, panneaux d'entrée (couleurs mates)
    ("rocheChaude", "#a89580"), ("feuilleMorte", "#c4692f"), ("feuilleMorteBrune", "#8c4a28"), ("coquillage", "#efe1cf"),
    ("champignon", "#b8443a"), ("boisPanneau", "#7d5a3e"), ("peinturePanneau", "#ece2c6"), ("petale", "#f2b8c8"),
])
