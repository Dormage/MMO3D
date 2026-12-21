#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p build/classes
. ./deps.sh
find src -type f -name '*.java' | sort > build/sources
javac -cp "$CP" --release 21 -d build/classes @build/sources
java -cp "$CP" com.example.mmo.server.ListenerTest
java -cp "$CP" com.example.mmo.game.navigation.CacheTest
java -cp "$CP" com.example.mmo.game.navigation.NavigationTest maps
java -cp "$CP" com.example.mmo.game.MovementTest
java -cp "$CP" com.example.mmo.game.AccountTest
java -cp "$CP" com.example.mmo.game.InventoryTest
java -cp "$CP" com.example.mmo.application.CraftingTest
java -cp "$CP" com.example.mmo.application.QuestTest
java -cp "$CP" com.example.mmo.persistence.QuestMigrationTest
java -cp "$CP" com.example.mmo.server.AdminQuestTest
java -cp "$CP" com.example.mmo.game.AuctionTest
java -cp "$CP" com.example.mmo.game.TravelTest
java -cp "$CP" com.example.mmo.game.MonsterTest
java -cp "$CP" com.example.mmo.application.BattleTest
java -cp "$CP" com.example.mmo.application.PvpTest
java -cp "$CP" com.example.mmo.application.GatheringTest
java -cp "$CP" com.example.mmo.application.SawmillTest
java -cp "$CP" com.example.mmo.application.BossTest
java -cp "$CP" com.example.mmo.application.OssivarTest
java -cp "$CP" com.example.mmo.application.KharozTest
java -cp "$CP" com.example.mmo.application.DragonRaidTest
if [ "${1:-}" = --replay ]; then
    cd ..
    if [ -z "${GODOT:-}" ] && [ ! -x "$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64" ]; then GODOT=godot; fi
    for region in town wetlands island graveyard desert ruins2 pines sobioor dragon_lair; do
        set -- --temporary-bag
        # Town is the project's initial region.
        if [ "$region" != town ]; then set -- "$@" --region="$region"; fi
        scan="server/build/connectivity-$region.log"
        if ! "${GODOT:-$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64}" --headless --fixed-fps 60 \
            --script tests/test_world_connectivity.gd -- --temporary-bag "--region=$region" >"$scan" 2>&1 ||
            grep -Eq 'ERROR:|WARNING: Navigation' "$scan" || ! grep '^WORLD_POLYGONS .* unreachable=0$' "$scan"; then
            tail -30 "$scan"
            exit 1
        fi
        log="server/build/replay-$region.log"
        if ! "${GODOT:-$HOME/Downloads/Godot_v4.7.2-stable_linux.x86_64}" --headless --fixed-fps 60 \
            --script tests/test_server_routes.gd -- "$@" >"$log" 2>&1 ||
            grep -q 'ERROR:' "$log" || ! grep "^REPLAY $region .* failures=0" "$log"; then
            tail -30 "$log"
            exit 1
        fi
    done
fi
