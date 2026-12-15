# Monde de Yani v2 — plan de travail

Base : le code de [folio-2025](https://github.com/brunosimon/folio-2025) de Bruno Simon (licence MIT,
voir `license.md`). On garde son moteur (rendu WebGPU/TSL, physique Rapier, herbe, eau, vent, météo,
cycle jour/nuit, objets instanciés, véhicule). On remplace tout ce qui est à lui : modèles, carte,
sons, textes, zones (« areas »), succès. Le contenu vient de la v1 (`../monde-yani/src/content`).

Tant qu'un dossier de `static/` vient encore de lui, il reste dans `.gitignore` : rien de son art ne
part sur GitHub ni en ligne. On ne déploie pas avant que tout soit remplacé.

## Formats attendus par le moteur (relevés dans son code et son .blend)

- **Terrain** : `static/terrain/terrain.png` 512×512 RGBA couvre 192 m (u = x/192+0.5, v = z/192+0.5,
  flipY false, ligne 0 = z = −96). R = dalles, G = herbe, B = profondeur d'eau (sol à −1.5·B).
  `terrain.glb` : grille 129×129 (y = −1.5·B) lue pour le heightfield physique.
- **Instances** : fichiers `…References.glb` = des objets positionnés (position, rotation, échelle).
- **Physique dans les modèles** : nom contenant `PhysicalFixed`/`PhysicalDynamic`/`PhysicalKinematicPositionBased`,
  enfants vides `cuboid*` (échelle = taille), `tube*`, `ball*`, `hull*`, `trimesh*`. Extras : `mass`,
  `friction`, `restitution`, `preventAutoAdd`, `preventFrustum`.
- **Zones (areas)** : un objet racine par zone dans `areas.glb`, avec des vides `refZoneBounding`,
  `refZoneFrustum` (échelle x = rayon), `refInteractivePoint`, etc.
- **Matériaux** : `palette` = texture 128×4 lue par UV ; tout autre matériau Principled devient
  son matériau stylisé avec la couleur de base. `emissive…` = matériaux lumineux nommés.

## Étapes

1. [ ] Base qui tourne : enlever ses zones, ses succès, les chuchotements, le serveur, ses textes.
2. [ ] Notre île dans Blender (scripts dans `blender/`) : terrain, place, chemins, plage, piste + piscine.
3. [ ] Nos arbres, buissons, fleurs, lampadaires, bancs, barrières (modèles Blender + références).
4. [ ] Les 9 bâtiments (concepts Nano Banana dans `concepts/`) + portes interactives.
5. [ ] Notre voiture au format de son véhicule.
6. [ ] Le personnage : modèle Blender riggé + animations (repos, marche, course, saut, rollers),
       contrôleur Rapier (accélération, saut avec tolérance, pentes, rollers avec glisse).
7. [ ] Intérieurs modélisés dans Blender + panneaux de contenu (livres, films, musique, etc.).
8. [ ] Interface en français, carte, sons à nous, succès de Yani.
9. [ ] Nettoyage final : plus aucun fichier de Bruno dans `static/`, crédits dans le README.

## Disposition de l'île (mètres, nord = −z)

- Côte ~78 m (ondulée), plage ~5 m, mer jusqu'au bord (B → 1).
- Place centrale r = 12 avec fontaine et quatre jardins ; anneau de terre r = 26, largeur 6.
- 9 bâtiments à r = 44, angles −140° à +140° par pas de 35°, portes vers le centre.
- Sud : piste ovale autour de la piscine, centre (0, 58) ; piste cyclable côtière r = 68.
- Portail vers le portfolio pro au sud de la place.
