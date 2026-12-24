#!/usr/bin/env bash
# Construit le jeu dans dist/ et retire ce qui ne doit pas partir en ligne.
# Lancé par Vercel à chaque push (vercel.json) et par scripts/deployer.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
# clone neuf : les variables publiques du jeu viennent du modèle versionné
if [ ! -f .env ]; then
    cp .env.example .env
    echo "deployer : .env absent, copié depuis .env.example"
fi

# fichiers indispensables au jeu : sans eux, le chargement échoue en ligne
manque=0
for f in static/behindTheScene/stars.png static/intro/sound.png \
         static/musique/sudo.mp3 static/musique/boy.mp3 static/musique/baguira.mp3 static/musique/LICENCE.txt \
         static/licences.txt static/yani/polices/polices.css \
         static/yani/batiments-draco.glb static/yani/decor-draco.glb static/yani/perso-draco.glb static/yani/voiture-draco.glb \
         static/yani/bellecour-draco.glb static/yani/ilot-no-draco.glb static/yani/ilot-no-silhouette-draco.glb static/yani/biomes-draco.glb \
         static/yani/effets-draco.glb static/yani/passants-draco.glb static/yani/effets/halo.webp static/yani/effets/fumee.webp \
         static/yani/effets/onde.webp static/yani/effets/etincelle.webp static/yani/effets/lidar.webp; do
    if [ ! -f "$f" ]; then
        echo "deployer : fichier manquant : $f" >&2
        manque=1
    fi
done
[ "$manque" = 0 ] || exit 1

npm run build

d=dist
# zones, réseaux, carrière, polices, voitures, bruitages… de folio-2025 : rien de tout ça n'est utilisé
for x in achievements areas blackFriday career christmas easter favicons fonts jukebox lab playground \
         projects respawns scenery social timeMachine whispers vehicle resources \
         ui/previews ui/map ui/whispers ui/achievements/rewards; do
    rm -rf "${d:?}/$x"
done
[ -d "$d/ui/flags" ] && find "$d/ui/flags" -type f ! -name 'fr.webp' -delete
[ -d "$d/behindTheScene" ] && find "$d/behindTheScene" -type f ! -name 'stars.png' -delete
[ -d "$d/intro" ] && find "$d/intro" -type f ! -name 'sound.png' -delete
# sons : rien de static/sounds/ ne part (bruitages de folio-2025, originaux WAV). Les musiques de
# Kounine (CC0) sont dans musique/, normalisées par scripts/musiques.sh
rm -rf "${d:?}/sounds"
# formats compressés inutilisés (VITE_COMPRESSED vide), modèles bruts (le jeu charge les -draco),
# encodeur Draco et modèles d'exemple de three.js (seul le décodeur sert)
find "$d" \( -name '*.ktx' -o -name '*-compressed.glb' -o -name '*.wav' \) -delete
find "$d/yani" -maxdepth 1 -name '*.glb' ! -name '*-draco.glb' -delete
# rendus bruts de blender/effets.py : le jeu lit les webp (scripts/effets_webp.py)
rm -f "$d"/yani/effets/*.png
rm -rf "${d:?}/draco/gltf" "${d:?}/draco/draco_encoder.js"

