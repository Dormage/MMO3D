#!/bin/bash
# Usage: boss-clip.sh <id> <recording> <from-to>...   (seconds, for the loop)
# Set END to stop the full clip early, for example END=36 to leave out a death.
# Needs ffmpeg with libx264 and libwebp. Set FFMPEG to use a specific one.
set -euo pipefail
[ $# -ge 3 ] || { sed -n 2,4p "$0"; exit 1; }
ffmpeg=${FFMPEG:-ffmpeg}
id=$1 src=$(realpath "$2"); shift 2
cd "$(dirname "$0")/public/assets"
cuts= parts= n=0
for range in "$@"; do
  cuts+="[0:v]trim=${range%-*}:${range#*-},setpts=PTS-STARTPTS[v$n];" parts+="[v$n]" n=$((n+1))
done
x264=(-c:v libx264 -preset slow -pix_fmt yuv420p -movflags +faststart)
"$ffmpeg" -v error -y -i "$src" -filter_complex "$cuts${parts}concat=n=$n:v=1,scale=1280:720,setsar=1,fps=30[o]" \
  -map "[o]" -an "${x264[@]}" -crf 27 "boss-$id-loop.mp4"
"$ffmpeg" -v error -y -i "$src" ${END:+-t "$END"} -vf scale=1280:720,setsar=1 "${x264[@]}" -crf 26 -c:a aac -b:a 128k "boss-$id-full.mp4"
"$ffmpeg" -v error -y -i "boss-$id-loop.mp4" -frames:v 1 -c:v libwebp -quality 82 "boss-$id.webp"
