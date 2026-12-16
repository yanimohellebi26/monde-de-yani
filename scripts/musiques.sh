#!/usr/bin/env bash
# Prépare les trois musiques de Kounine (CC0) publiées avec le jeu, à partir des originaux WAV.
#   ./scripts/musiques.sh [dossier des originaux]   (par défaut static/sounds/musics)
#
# Les originaux (WAV 48 kHz 24 bits et MP3 320 kbit/s de folio-2025) restent hors du dépôt et ne
# sont pas publiés. Pour chaque morceau :
#   - silence de fin coupé (sous -50 dBFS, on garde 0,3 s) ;
#   - niveau ramené à -16 LUFS intégrés, crêtes limitées à -2 dBFS (Baguira dépassait 0 dBTP) ;
#   - MP3 VBR (qualité 5, environ 130 kbit/s), lu par tous les navigateurs, Safari compris.
# Il faut ffmpeg avec libmp3lame (variable FFMPEG pour un autre chemin).
set -euo pipefail
export LC_ALL=C
cd "$(dirname "$0")/.."

ffmpeg="${FFMPEG:-ffmpeg}"
source="${1:-static/sounds/musics}"
cible=static/musique
cible_lufs=-16
mkdir -p "$cible"

for nom in Sudo Boy Baguira; do
    entree="$source/$nom.wav"
    sortie="$cible/$(echo "$nom" | tr '[:upper:]' '[:lower:]').mp3"
    coupe='areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.3,areverse'

    # niveau mesuré après la coupe du silence
    mesure=$("$ffmpeg" -hide_banner -nostats -i "$entree" -af "$coupe,ebur128" -f null - 2>&1 \
        | awk '/Summary:/ { resume = 1 } resume && $1 == "I:" { print $2; exit }')
    gain=$(awk -v m="$mesure" -v c="$cible_lufs" 'BEGIN { printf "%.2f", c - m }')
    echo "$nom : $mesure LUFS, gain $gain dB"

    "$ffmpeg" -hide_banner -loglevel error -y -i "$entree" \
        -af "$coupe,volume=${gain}dB,alimiter=limit=0.794:level=false:attack=2:release=60" \
        -map_metadata -1 -metadata title="$nom" -metadata artist="Kounine" -metadata copyright="CC0 1.0" \
        -c:a libmp3lame -q:a 5 "$sortie"
done

ls -la "$cible"
