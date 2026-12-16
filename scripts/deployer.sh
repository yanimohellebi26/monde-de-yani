#!/usr/bin/env bash
# Construit le jeu, retire ce qui ne doit pas partir en ligne, puis déploie sur Vercel.
#   ./scripts/deployer.sh            -> construit et prépare deploiement/monde-de-yani
#   ./scripts/deployer.sh --prod     -> idem, puis déploie en production
set -euo pipefail
cd "$(dirname "$0")/.."

npm run build

d=dist
# zones, réseaux, carrière, polices, voitures, bruitages… de folio-2025 : rien de tout ça n'est utilisé
for x in achievements areas blackFriday career christmas easter favicons fonts jukebox lab playground \
         projects respawns scenery social timeMachine whispers vehicle resources \
         ui/previews ui/map ui/whispers ui/achievements/rewards; do
    rm -rf "${d:?}/$x"
done
find "$d/ui/flags" -type f ! -name 'fr.webp' -delete
find "$d/behindTheScene" -type f ! -name 'stars.png' -delete
find "$d/intro" -type f ! -name 'sound.png' -delete
# sons : seules les musiques de Kounine (CC0) sont publiées, en mp3
find "$d/sounds" -mindepth 1 -maxdepth 1 ! -name musics -exec rm -rf {} +
find "$d/sounds/musics" -type f ! -name '*.mp3' ! -name 'license.md' -delete
# formats compressés inutilisés (VITE_COMPRESSED vide) et modèles bruts (le jeu charge les -draco)
find "$d" \( -name '*.ktx' -o -name '*-compressed.glb' -o -name '*.wav' \) -delete
find "$d/yani" -maxdepth 1 -name '*.glb' ! -name '*-draco.glb' -delete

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
