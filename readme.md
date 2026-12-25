# Le monde de Yani

**Jouer : [monde-de-yani.vercel.app](https://monde-de-yani.vercel.app)** (ordinateur ou téléphone, en français ou en anglais)

![La place de l'île : le livre du CV, le paddock et ses voitures, les façades lyonnaises](docs/captures/place.webp)

*In English: a small 3D island you explore by car, on foot or on skates. Each building holds one of my
interests, my projects are fished out of a pond, and a self-driving buggy gives a 90-second tour. It is built
on the engine of Bruno Simon's folio-2025 (MIT); the island, buildings, characters and mini-games are mine,
modelled with Blender scripts. The game itself is available in English.*

Une petite île en 3D qu'on visite en voiture, à pied ou en patins. Chaque bâtiment correspond à une
chose que j'aime : la bibliothèque pour mes lectures, le cinéma, le disquaire, le musée de mes
dessins, la salle de sport, la salle des écrits, la salle anime et manga, l'arcade et mon bureau.
Au sud-ouest, il y a une piste d'athlétisme avec un chrono et une piscine. Au nord-est, un circuit
automobile chronométré, avec un bowling au milieu de la boucle.

Mon portfolio pro est sur [yanimohellebi.tech](https://yanimohellebi.tech). Ici, c'est le reste.

| L'îlot du phare et le labo ouvert | L'étang, où l'on pêche mes projets | Au téléphone |
| --- | --- | --- |
| ![L'îlot du phare, avec le labo vu sans son toit](docs/captures/phare.webp) | ![L'étang et son ponton, au milieu des cerisiers](docs/captures/etang.webp) | <img src="docs/captures/telephone.webp" width="180" alt="Le jeu sur téléphone, avec ses commandes tactiles"> |

Les listes de livres, films, albums, animes et jeux, et les records de sport, sont encore des exemples :
le jeu l'indique sur chaque panneau concerné.

## D'où vient le moteur

Le projet part du code de [folio-2025](https://github.com/brunosimon/folio-2025), le portfolio de
Bruno Simon, publié sous licence MIT (voir `license.md`). Son moteur est gardé tel quel : rendu
WebGPU avec TSL, physique Rapier, herbe, eau, vent, météo, cycle jour/nuit et voiture physique.
J'ai aussi gardé une partie de ses objets : arbres, buissons, fleurs, bancs, lampadaires, lanternes,
barrières, briques et caisses explosives, replacés sur mon île.

Ce qui est fait pour ce projet :

- l'île (côte, lagunes, canaux, routes, ponts, rochers, placements), la place centrale et le panneau du CV, l'arche d'entrée,
  la piste, la piscine, le circuit et le bowling ;
- les neuf bâtiments et leur intérieur, le personnage et la voiture, tous modélisés par script
  Blender dans `blender/` ;
- la marche, la course, le saut, les patins et la nage (`sources/yani/Pieton.js`) ;
- les panneaux de contenu, le chrono du tour de piste, la course sur le circuit
  (`sources/yani/Circuit.js`), le bowling (`sources/yani/Bowling.js`), la carte, les succès et les
  textes en français ;
- la résolution qui s'adapte quand les images ralentissent (`sources/yani/Fluidite.js`).

## Lancer le projet

Il faut Node.js. Copier `.env.example` en `.env`, puis :

```bash
npm ci
npm run dev       # adresse affichée par Vite (port 5173 par défaut)
npm run build     # version de production dans dist/
npm run verifier  # ouvre dist/ dans Chrome et vérifie que le jeu démarre
```

À chaque push, la CI refait ces deux dernières étapes : le bouton « Jouer » doit apparaître sans erreur, tous
les boutons doivent avoir un nom, et un navigateur sans 3D ou un fichier manquant doit donner le bon message
(`sources/yani/Panne.js`).

Dans le `.env`, laisser `VITE_COMPRESSED` vide : les textures de l'île sont en PNG.

## Touches

| Action | Clavier | Manette |
| --- | --- | --- |
| Avancer, tourner | flèches ou ZQSD | croix directionnelle, R2 |
| Tourner la caméra | clic maintenu et glisser | stick droit |
| Turbo, courir | Maj | rond |
| Sauter | Espace | triangle |
| Descendre de la voiture, y remonter | F | R3 |
| Mettre ou enlever les patins | P | L3 |
| Interagir | E ou Entrée | croix |
| Carte | M | |
| Revenir au départ | R | select |

Sur écran tactile, un doigt pour se déplacer, deux pour tourner la caméra ou zoomer. La caméra se
replace seule derrière la voiture ou le personnage quand on avance. Le bouton « ? » rouvre l'aide.

Entrer dans un bâtiment (E devant la porte, ou en passant la porte à pied) change de scène : après un
fondu, la pièce s'affiche seule, sans toit, sur un fond à sa couleur. On en sort par la porte ou le
bouton « Sortir » (`sources/yani/Salle.js`).

## Modifier le contenu

Les listes (livres, films, albums, animes, records…) sont dans `sources/yani/contenu/`. Les textes
de la salle des écrits sont des fichiers Markdown dans `sources/yani/contenu/ecrits/`. Les fiches
marquées `EXEMPLE = true` contiennent des données d'exemple à remplacer.

## Refaire les modèles

Les modèles sont générés par des scripts, sans rien faire à la main dans Blender :

```bash
python3 scripts/apercu.py         # plan de l'île (concepts/plan.png) et vérifications
python3 scripts/terrain.py        # terrain.png, terrain.glb et blender/genere.json
python3 scripts/placements.py     # arbres, buissons, bancs, lampadaires…
python3 scripts/carte.py          # carte de jour et de nuit
blender -b --factory-startup --python blender/batiments.py
blender -b --factory-startup --python blender/decor.py
blender -b --factory-startup --python blender/perso.py
blender -b --factory-startup --python blender/voiture.py
./scripts/compresser-yani.sh      # static/yani/*.glb -> *-draco.glb, chargés par le jeu
```

`blender/layout.json` fixe la forme de l'île, les lagunes et les canaux, la position et l'orientation
des bâtiments, le tracé des routes et du circuit, la place, la piste, la piscine et le bowling.
`scripts/ile.py` en tire la côte, l'eau, les plages et l'herbe ; `scripts/reseau.py` lisse les routes et
le circuit et trace une allée de chaque porte à la route la plus proche. `scripts/terrain.py` écrit
`blender/genere.json` (tronçons de route, circuit, ponts, rochers), que lisent `blender/decor.py`,
les placements et la carte. Dans le décor, les sols peints (routes, lignes, lattes) portent
`ombre = 0` : ils ne projettent pas d'ombre, ce qui allège le rendu.
Les images de référence générées avant la modélisation sont dans `concepts/`
(`scripts/concept.py`).

## Licence

Le code d'origine est sous licence MIT, © 2025 Bruno Simon (`license.md`). Les trois musiques sont de
[Kounine](https://linktr.ee/Kounine), sous licence CC0. Les bruitages de folio-2025 viennent de banques de
sons sous licence : ils ne sont pas publiés. Ceux du jeu sont synthétisés dans `sources/yani/Sons.js`.
