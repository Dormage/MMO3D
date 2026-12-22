#!/bin/sh
# Java reference backend. Normal play and client tests use backend_v2/run.sh.
# This launcher stays available for parity checks against the Java server.
set -eu
cd "$(dirname "$0")/.."
. ./tools/prepare_godot.sh
cd server
mkdir -p build/classes
. ./deps.sh
find src/main -name '*.java' | sort > build/main-sources
javac -cp "$CP" --release 21 -d build/classes @build/main-sources
if [ "${1:-}" = --online ]; then
    shift
    # The normal game host follows DHCP. Port-only test servers stay local.
    if [ "$#" -eq 0 ]; then
        # A local routing table lookup sends no packets. Avoid docker bridges.
        lan_ip=$(ip -4 route get 192.0.2.1 2>/dev/null |
            awk 'NR == 1 {for (i=1;i<NF;i++) if ($i=="src") print $(i+1)}')
        if [ -z "$lan_ip" ]; then
            echo "Cannot select a LAN address. Use --online --bind <private-IPv4> or --online --bind 127.0.0.1." >&2
            exit 1
        fi
        echo "Hosting on $lan_ip:8088"
        set -- --bind "$lan_ip"
    fi
    exec java -cp "$CP" com.example.mmo.server.NetworkServer "$@"
fi
exec java -cp "$CP" com.example.mmo.server.OfflineServer "$@"
