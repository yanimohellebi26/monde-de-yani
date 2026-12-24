#!/usr/bin/env bash
# Compresse en Draco les modèles exportés par blender/*.py (static/yani/*.glb -> *-draco.glb).
# Les UV gardent 12 bits : la palette fait 128 px de large, il faut tomber pile dans chaque case.
set -euo pipefail
cd "$(dirname "$0")/.."
for f in static/yani/*.glb; do
    case "$f" in *-draco.glb) continue ;; esac
    out="${f%.glb}-draco.glb"
    npx gltf-transform draco "$f" "$out" \
        --method edgebreaker \
        --quantize-position 14 --quantize-normal 10 --quantize-texcoord 12 --quantize-generic 12 >/dev/null
    printf '%-32s %8s -> %8s\n' "$f" "$(du -h "$f" | cut -f1)" "$(du -h "$out" | cut -f1)"
done
# puis on retire les triangles qui ne se voient pas (simplificateur de meshoptimizer, voir l'en-tête du script)
node scripts/alleger.mjs
