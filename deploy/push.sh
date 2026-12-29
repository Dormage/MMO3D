#!/bin/sh
# Build the game server here and upload it with the website and the clients:  deploy/push.sh [user@host]
# CLIENTS=no deploy/push.sh leaves the clients out, when only the server or website changed.
# CLIENTS=update uploads only the updates for installed games, not the two big downloads.
# Then finish on the server with:  ssh -t user@host sudo bash mmobpg-deploy/deploy/setup.sh
set -eu
cd "$(dirname "$0")/.."
host=${1:-klavdio@153.5.165.55}
stage=${XDG_CACHE_HOME:-$HOME/.cache}/mmobpg-stage
[ "${CLIENTS:-yes}" != yes ] || for f in build/windows/MMOBPG-Windows.zip build/linux/MMOBPG-Linux.tar.gz; do
    [ -s "$f" ] || { echo "Missing $f. Run tools/build_windows.sh and tools/build_linux.sh first." >&2; exit 1; }
done
"${CARGO:-$HOME/.cargo/bin/cargo}" build --release --manifest-path backend_v2/Cargo.toml
RUSTFLAGS="-C target-feature=+crt-static" "${CARGO:-$HOME/.cargo/bin/cargo}" build --release --target x86_64-unknown-linux-gnu --manifest-path bots/Cargo.toml
rm -rf "$stage"
python3 deploy/stage.py "$stage/game"
install -m 755 bots/target/x86_64-unknown-linux-gnu/release/bots "$stage/game/bin/mmobpg-bots"
echo "$(sed -n 's/^version = "\(.*\)"/\1/p' backend_v2/Cargo.toml | head -1) ($(git rev-parse --short HEAD), client $(python3 -c 'import json; print(json.load(open("data/client_version.json"))["build"])'))" > "$stage/game/VERSION"
# Without Godot, like on the server: map data that does not fit the game files stops here.
GODOT=/nonexistent python3 deploy/check_start.py "$stage/game"
# setup.sh refuses to install while this file is there.
ssh "$host" "mkdir -p mmobpg-deploy && touch mmobpg-deploy/uploading"
rsync -a --delete --info=stats1 "$stage/game" deploy "$host:mmobpg-deploy/"
rsync -a --delete --exclude='*.import' --info=stats1 website/public/ "$host:mmobpg-deploy/web/"
ssh "$host" rm mmobpg-deploy/uploading
[ "${CLIENTS:-yes}" = no ] && exit
if [ -d build/releases/updates ]; then
    rsync -a --delete --partial-dir=.partial --info=progress2 build/releases/updates "$host:mmobpg-deploy/downloads/"
fi
[ "${CLIENTS:-yes}" = update ] && exit
# setup.sh moves these into place, so they never take the space twice.
rsync -a --partial-dir=.partial --info=progress2 build/windows/MMOBPG-Windows.zip build/linux/MMOBPG-Linux.tar.gz "$host:mmobpg-deploy/downloads/"
