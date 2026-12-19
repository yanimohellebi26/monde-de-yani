#!/usr/bin/env bash
# Lance des scripts Blender sur une RTX 4090 RunPod (cloud community) et rapatrie le résultat.
#
#   scripts/blender-runpod.sh 'blender -b --factory-startup -P blender/decor.py'
#   scripts/blender-runpod.sh 'blender -b -P blender/batiments.py && blender -b -P blender/perso.py'
#
# La commande s'exécute à la racine d'une copie du dépôt sur la machine distante, avec Blender 5.3.1
# dans le PATH. Au retour, blender/, static/yani/ et rendus/ (s'il existe) remplacent les fichiers locaux
# modifiés. La compression Draco reste locale : scripts/compresser-yani.sh.
#
# Pas de SSH (les machines community n'ont pas toujours d'IP publique) : les fichiers passent par
# `runpodctl send/receive`, et le code de retour est lu dans les journaux du pod.
# La machine est supprimée à la fin, en cas d'erreur, et d'elle-même au bout de MAX_MIN minutes.
# Prix lu le 2026-12-19 : 0,34 $/h (RTX 4090, community).
set -euo pipefail
cd "$(dirname "$0")/.."

COMMANDE=${1:?usage : scripts/blender-runpod.sh '<commande blender>'}
MAX_MIN=${MAX_MIN:-40}
IMAGE=${IMAGE:-runpod/base:3.1.0-ubuntu2404}
BLENDER_URL=https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz
command -v runpodctl >/dev/null || { echo "runpodctl absent (~/.local/bin)"; exit 1; }

tmp=$(mktemp -d)
pod=""
envoi=""
fin() {
    [ -n "$envoi" ] && kill "$envoi" 2>/dev/null || true
    if [ -n "$pod" ]; then
        runpodctl pod delete "$pod" >/dev/null 2>&1 && echo "machine $pod supprimée" || echo "ATTENTION : supprime la machine $pod à la main (runpodctl pod delete $pod)"
    fi
    rm -rf "$tmp"
}
trap fin EXIT

# 1. Ce que Blender lit : scripts, layout, police des enseignes.
git ls-files blender scripts > "$tmp/liste"
echo static/fonts/Pally-Bold.ttf >> "$tmp/liste"
ls static/yani/palette.png >> "$tmp/liste" 2>/dev/null || true
tar czf "$tmp/entree.tgz" -T "$tmp/liste"
( cd "$tmp" && runpodctl send entree.tgz > envoi.log 2>&1 ) &
envoi=$!
for _ in $(seq 60); do grep -qo 'runpodctl receive [^ ]*' "$tmp/envoi.log" 2>/dev/null && break; sleep 1; done
code_entree=$(grep -o 'runpodctl receive [^ ]*' "$tmp/envoi.log" | head -1 | cut -d' ' -f3)
[ -n "$code_entree" ] || { cat "$tmp/envoi.log"; exit 1; }

# 2. Le programme de la machine : installer, recevoir, exécuter, renvoyer, puis se supprimer.
distant=$(cat <<EOF
set -e
( sleep $((MAX_MIN * 60)); runpodctl pod delete "\$RUNPOD_POD_ID" || runpodctl remove pod "\$RUNPOD_POD_ID" ) &
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq && apt-get install -y -qq libxi6 libxrender1 libxkbcommon0 libsm6 libgl1 libegl1 libxxf86vm1 libxfixes3 xz-utils curl >/dev/null
command -v runpodctl >/dev/null || { curl -sL -o /usr/local/bin/runpodctl https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64; chmod +x /usr/local/bin/runpodctl; }
mkdir -p /opt/blender && curl -sL $BLENDER_URL | tar xJ -C /opt/blender --strip-components 1
export PATH=/opt/blender:\$PATH
blender --version | head -1
mkdir -p /travail && cd /travail && runpodctl receive $code_entree >/dev/null && tar xzf entree.tgz && rm entree.tgz
touch /tmp/repere
echo "=== DEBUT COMMANDE"
set +e
bash -c "\$COMMANDE"
echo "=== FIN COMMANDE \$?"
find blender static/yani rendus -type f -newer /tmp/repere -not -path '*__pycache__*' 2>/dev/null > /tmp/sortie.liste
tar czf /tmp/sortie.tgz -T /tmp/sortie.liste
cd /tmp && runpodctl send sortie.tgz 2>&1 | sed -u 's/^/ENVOI /'
sleep infinity
EOF
)

echo "création de la machine (RTX 4090 community, 0,34 \$/h, suppression auto après $MAX_MIN min)…"
cree=$(runpodctl pod create --cloud-type COMMUNITY --gpu-id "NVIDIA GeForce RTX 4090" --min-cuda-version 12.8 \
    --image "$IMAGE" --container-disk-in-gb 20 --name blender-monde-yani --ssh=false \
    --env "$(python3 -c 'import json,sys,base64; print(json.dumps({"COMMANDE": sys.argv[1], "PROG": base64.b64encode(sys.argv[2].encode()).decode()}))' "$COMMANDE" "$distant")" \
    --docker-args 'bash -c echo${IFS}$PROG|base64${IFS}-d|bash'  --wait-for running 2>"$tmp/cree.err") || true
pod=$(printf '%s' "$cree" | grep -o '"id": *"[a-z0-9]*"' | head -1 | grep -o '[a-z0-9]*"$' | tr -d '"' || true)
[ -z "$pod" ] && pod=$(grep -o '"id": *"[a-z0-9]*"' "$tmp/cree.err" | head -1 | grep -o '[a-z0-9]*"$' | tr -d '"' || true)
[ -n "$pod" ] || { echo "$cree"; tail -5 "$tmp/cree.err"; exit 1; }
echo "machine $pod démarrée"

# 3. Suivre les journaux jusqu'au code de retour.
code_sortie=""
for _ in $(seq $((MAX_MIN * 6))); do
    runpodctl pod logs "$pod" 2>/dev/null | python3 -c '
import sys, json
for l in sys.stdin:
    try: print(json.loads(l).get("line", l.strip()))
    except Exception: print(l.rstrip())' > "$tmp/journal" || true
    code_sortie=$(grep -o 'runpodctl receive [^ ]*' "$tmp/journal" | head -1 | cut -d' ' -f3 || true)
    [ -n "$code_sortie" ] && break
    sleep 10
done
sed -n '/=== DEBUT COMMANDE/,/=== FIN COMMANDE/p' "$tmp/journal" | tail -40 || true
[ -n "$code_sortie" ] || { echo "pas de résultat dans les journaux :"; tail -30 "$tmp/journal"; exit 1; }

# 4. Rapatrier.
( cd "$tmp" && runpodctl receive "$code_sortie" >/dev/null )
tar xzf "$tmp/sortie.tgz" -C .
echo "fichiers rapatriés :"; tar tzf "$tmp/sortie.tgz" | sed 's/^/  /'
statut=$(grep -o '=== FIN COMMANDE [0-9]*' "$tmp/journal" | tail -1 | awk '{print $4}')
exit "${statut:-1}"
