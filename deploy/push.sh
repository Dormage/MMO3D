#!/bin/sh
# Build the game server here and upload it with the website:  deploy/push.sh [user@host]
# Then finish on the server with:  ssh -t user@host sudo bash mmobpg-deploy/deploy/setup.sh
set -eu
cd "$(dirname "$0")/.."
host=${1:-klavdio@153.5.165.55}
stage=${XDG_CACHE_HOME:-$HOME/.cache}/mmobpg-stage
for f in build/windows/MMOBPG-Windows.zip build/linux/MMOBPG-Linux.tar.gz; do
    [ -s "$f" ] || { echo "Missing $f. Run tools/build_windows.sh and tools/build_linux.sh first." >&2; exit 1; }
done
"${CARGO:-$HOME/.cargo/bin/cargo}" build --release --manifest-path backend_v2/Cargo.toml
rm -rf "$stage"
python3 deploy/stage.py "$stage/game"
git rev-parse --short HEAD > "$stage/game/VERSION"
ssh "$host" mkdir -p mmobpg-deploy
rsync -a --delete --info=stats1 "$stage/game" deploy "$host:mmobpg-deploy/"
rsync -a --delete --exclude='*.import' --info=stats1 website/public/ "$host:mmobpg-deploy/web/"
# setup.sh moves these into place, so they never take the space twice.
rsync -a --partial --info=progress2 build/windows/MMOBPG-Windows.zip build/linux/MMOBPG-Linux.tar.gz "$host:mmobpg-deploy/downloads/"
