#!/usr/bin/env bash
# Déploiement à la main, sans passer par GitHub (un push sur master déploie déjà tout seul).
#   ./scripts/deployer.sh            -> construit et prépare deploiement/monde-de-yani
#   ./scripts/deployer.sh --prod     -> idem, puis déploie en production
set -euo pipefail
cd "$(dirname "$0")/.."

./scripts/construire.sh
d=dist

cible=deploiement/monde-de-yani
mkdir -p "$cible"
find "$cible" -mindepth 1 -maxdepth 1 ! -name .vercel -exec rm -rf {} +
cp -r "$d"/. "$cible"/
# dist/ est déjà construit : on n'envoie que les en-têtes de vercel.json, pas la commande de build
node -e "const v = require('./vercel.json'); require('fs').writeFileSync('$cible/vercel.json', JSON.stringify({ headers: v.headers }, null, 2))"
du -sh "$cible"

if [ "${1:-}" = "--prod" ]; then
    (cd "$cible" && npx vercel deploy --prod --yes)
fi
