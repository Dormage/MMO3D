#!/bin/sh
# Build the bots and run them in a container on this machine.
#   ./bots/run.sh KEY_FILE [--server ws://127.0.0.1:8088] [--dashboard 127.0.0.1:9090]
# Stop them with: docker stop mmo-bots
set -eu
if [ "$#" -lt 1 ] || [ ! -f "$1" ]; then
    echo "usage: $0 KEY_FILE [bot options]" >&2
    echo "KEY_FILE is the file the server was started with (--bot-key-file)." >&2
    exit 1
fi
key=$(realpath "$1")
shift
name=${BOTS_CONTAINER:-mmo-bots}
cd "$(dirname "$0")"
RUSTFLAGS="-C target-feature=+crt-static" "${CARGO:-$HOME/.cargo/bin/cargo}" build \
    --release --target x86_64-unknown-linux-gnu
docker build --quiet --tag mmo-bots . >/dev/null
docker rm --force "$name" >/dev/null 2>&1 || true
# The host network lets the bots reach the server on 127.0.0.1, the only place
# it accepts them from. Everything else is locked down.
docker run --detach --name "$name" --restart unless-stopped \
    --network host --read-only --cap-drop ALL --security-opt no-new-privileges \
    --memory 256m --pids-limit 64 --log-opt max-size=5m --log-opt max-file=2 \
    --user "$(id -u):$(id -g)" \
    --volume "$key:/bot.key:ro" \
    mmo-bots --key-file /bot.key "$@" >/dev/null
echo "Bots are running in the container $name. Logs: docker logs -f $name"
