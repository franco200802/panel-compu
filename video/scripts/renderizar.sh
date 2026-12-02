#!/usr/bin/env bash
# Renderiza uno o más reels y deja el sonido a -14 LUFS (lo que piden Instagram y TikTok).
#   bash scripts/renderizar.sh reel-ram reel-agenda ...      (desde video/)
set -e
cd "$(dirname "$0")/.."
for r in "$@"; do
  echo "== $r"
  (cd "$r" && npx hyperframes render -o "../$r.tmp.mp4" -q delivery --skill hyperframes --quiet)
  ffmpeg -hide_banner -loglevel error -y -i "$r.tmp.mp4" -c:v copy -af loudnorm=I=-14:TP=-1.5:LRA=11 -ar 48000 -c:a aac -b:a 192k "$r.mp4"
  rm -f "$r.tmp.mp4"
  ffmpeg -hide_banner -i "$r.mp4" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|Peak):" | tr -s ' ' | tr '\n' ' '
  echo
done
