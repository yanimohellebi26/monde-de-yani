"""
Teintes du personnage relevées sur les planches de Yani (cases 240 à 255 de la palette) : cheveux, visage,
baskets. Importé par blender/perso.py, et par lib.write_palette (charger_palettes) pour que palette.png
contienne ces cases quel que soit le script qui l'écrit. Ajouter à la fin de la liste.
"""
from lib import ajouter_couleurs

ajouter_couleurs(240, [
    ("boucles", "#4d3529"), ("bouclesClair", "#583e30"), ("cheveuxRas", "#2f2019"), ("poil", "#38251d"),
    ("joue", "#dd9f7a"), ("nezRose", "#dd9478"), ("oreilleCreux", "#c0785c"), ("levreHaut", "#ab5b44"),
    ("levreBas", "#cc7b62"), ("iris", "#2b1812"), ("bouclesOmbre", "#432d23"), ("grisBleu", "#8ea5bd"),
    ("capucheOmbre", "#29448f"), ("semelleOmbre", "#66758a"), ("laineOmbre", "#ddd2bd"), ("daimClair", "#94603f"),
])
