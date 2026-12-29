#!/bin/sh
# Stop when a packed client cannot start:  check_pack.sh FILE.pck
# Godot packs an empty project.binary without failing when /tmp is full.
set -eu
pack=$(realpath "$1")
home=$(mktemp -d "$(dirname "$pack")/check.XXXXXX")
trap 'rm -rf "$home"' EXIT
(cd "$home" && XDG_DATA_HOME="$home" timeout 60 "$GODOT" --headless --main-pack "$pack" --quit-after 2 -- --offline >log 2>&1) || true
if ! grep -q "Godot Engine" "$home/log" || grep -qE "project\.binary|load project data" "$home/log"; then
    grep ERROR "$home/log" >&2 || cat "$home/log" >&2
    echo "$1 does not start. Is /tmp full?" >&2
    exit 1
fi
