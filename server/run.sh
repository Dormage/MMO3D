#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -z "${GODOT:-}" ] && [ -x "$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64" ]; then
    export GODOT="$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64"
fi
mkdir -p build/classes
. ./deps.sh
find src/main -name '*.java' | sort > build/main-sources
javac -cp "$CP" --release 21 -d build/classes @build/main-sources
if [ "${1:-}" = --online ]; then
    shift
    exec java -cp "$CP" com.example.mmo.server.NetworkServer "$@"
fi
exec java -cp "$CP" com.example.mmo.server.OfflineServer "$@"
