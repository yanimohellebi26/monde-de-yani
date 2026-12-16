#!/usr/bin/env bash
# Construit le jeu, retire ce qui ne doit pas partir en ligne, puis déploie sur Vercel.
#   ./scripts/deployer.sh            -> construit et prépare deploiement/monde-de-yani
#   ./scripts/deployer.sh --prod     -> idem, puis déploie en production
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
         static/yani/batiments-draco.glb static/yani/decor-draco.glb static/yani/perso-draco.glb static/yani/voiture-draco.glb; do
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
rm -rf "${d:?}/draco/gltf" "${d:?}/draco/draco_encoder.js"

cible=deploiement/monde-de-yani
mkdir -p "$cible"
find "$cible" -mindepth 1 -maxdepth 1 ! -name .vercel -exec rm -rf {} +
cp -r "$d"/. "$cible"/
cat > "$cible/vercel.json" <<'EOF'
{
  "headers": [
    {
      "source": "/(.*)",
      "headers": [
        { "key": "X-Content-Type-Options", "value": "nosniff" },
        { "key": "Referrer-Policy", "value": "strict-origin-when-cross-origin" },
        { "key": "Permissions-Policy", "value": "camera=(), microphone=(), geolocation=(), payment=()" }
      ]
    },
    {
      "source": "/(.*)\\.(glb|png|webp|ktx|wasm|mp3|svg)",
      "headers": [{ "key": "Cache-Control", "value": "public, max-age=604800" }]
    },
    {
      "source": "/assets/(.*)",
      "headers": [{ "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }]
    }
  ]
}
EOF
du -sh "$cible"

if [ "${1:-}" = "--prod" ]; then
    (cd "$cible" && npx vercel deploy --prod --yes)
fi
