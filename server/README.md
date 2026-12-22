# MMO3D2 backend

The Rust server in `backend_v2` is the default backend for normal play and the client scripts. Run it with `./backend_v2/run.sh` from the project root. This directory holds the Java 21 reference server for parity checks; launch it explicitly with `./server/run-java.sh`. `./server/run.sh` delegates to the Rust backend.

The Java reference server verifies the regional navigation cache before starting the game loop. It supports a local multiplayer mode and a standalone console. The legacy project stays independent. Its build reuses Java-WebSocket 1.5.7, SQLite JDBC 3.46.1.0, Gson 2.11.0 and SLF4J 2.0.16 from the local Gradle cache or retrieves them from Maven Central using curl.

## First launch

Install Git LFS and Godot 4.7.2. Git LFS stores the original models, textures and audio. A clone without LFS can contain tiny text files starting with `version https://git-lfs.github.com/spec/v1` in place of these assets. Godot then reports a glTF parsing error near `version` and missing textures.

For an existing checkout on Ubuntu, run the following from the project root. Close Godot first.

```sh
sudo apt install git-lfs
git lfs install
git lfs pull --include='assets/**' --exclude=''
./run_game.sh --online
```

The game, server and editor launchers check for LFS pointers before starting Godot. When needed they initialize missing filters for this repository and download only runtime assets (about 1.6 GB for a fresh checkout). A complete working tree can start offline. If the download fails, check the LFS error and repository access. Re-cloning without LFS will leave the same placeholders.

The launchers use the downloaded Linux binary in `~/Downloads`, then `godot` on PATH. Set `GODOT` to an absolute executable path to override this. Both launchers run the headless Godot import on first use and after asset or script updates. Allow a few minutes on a fresh checkout. The generated `.godot/` directory stays local. Run `godot --headless --path . --import` manually when using Godot directly after cloning.

## Online play

Run `./backend_v2/run.sh --online` from the MMO3D2 root. Wait for the WebSocket startup message, then launch one or more game windows in separate terminals.

The server also starts a loopback-only dashboard and prints its URL in the server log. Open the reported `http://localhost:9090/admin` link to review event performance, online players, character records, saved inventory, equipment, quest states and live monster locations. The dashboard can create test accounts, grant items, adjust gold and edit item-tier names and stats in `data/equipment.json`. Inventory changes are persisted and appear in the action log and gold ledger. Item catalog edits take effect on the server immediately. Restart game clients to reload item names and stat text from their local data file. If port 9090 is already in use, the dashboard chooses the next available port through 9100. Set `--dashboard-port 9090` to choose another starting port.

```sh
./run_game.sh --online
./run_game.sh --online --region=wetlands
```

Choose **Create account** on first use. Account and character names accept 3–24 ASCII letters, numbers or underscores. Use a separate test password for local play. New accounts start with a character named after the account in First City. Select a character and press **Enter world**, or create another in First City or Living Wetlands. There are eight slots per account. A character can have only one active session. Use **Sign out** to return to login.

The selected character determines the region and saved position. The launch flag only selects the initial scene and preferred region for creation. Selecting a character in another region transfers the open connection across the scene reload. For multiplayer testing, enter with two different characters in the same region. Click to move, use WASD for short directional requests or Escape to stop. Launch without flags for local gameplay.

The standard `./backend_v2/run.sh --online` command selects the private IPv4 address of the default route on Linux. Enter the printed address in the Server field on both computers. For loopback only use `./backend_v2/run.sh --online --bind 127.0.0.1`. A port alone keeps test servers on loopback, for example `./backend_v2/run.sh --online 9090` and `./run_game.sh --server=ws://127.0.0.1:9090`. Local WebSocket traffic is unencrypted. Players in the same region see equipment changes. The server resolves online combat. Online sessions never load or upload the offline inventory file.

### LAN playtests

To override automatic selection, use the private IPv4 address assigned to its Wi-Fi or Ethernet interface. Replace the example address with the actual address from `hostname -I`.

```sh
./backend_v2/run.sh --online --bind 192.168.1.42
```

Wait for the WebSocket startup message. On both computers run `./run_game.sh --online`, type `192.168.1.42` into **Server**, then sign in or create a test account. The host also uses that LAN address because the listener binds only to the selected interface. **Connect** checks the address without submitting credentials. Sign out to change servers. The address stays selected while the game is open.

For a custom port use `./backend_v2/run.sh --online 9090 --bind 192.168.1.42` and enter `192.168.1.42:9090`. The client also accepts `./run_game.sh --server=192.168.1.42:9090`. Allow inbound TCP on the chosen port from the trusted LAN if required. LAN traffic including login credentials is unencrypted. Use disposable test passwords. Public endpoints require `wss://` with TLS termination.

### Persistence

The server creates `server/data/mmo3d.sqlite` separately from the legacy database. Existing 2D accounts and characters are not imported. Passwords use the legacy salted PBKDF2 format. The server checkpoints changed positions every 200 ticks in one transaction, on disconnect and on orderly shutdown. It saves the character's region and both endpoints of the current navigation edge with millimetre progress. Login validates the saved edge against the refreshed map and restores a stationary character. A missing edge falls back to its valid start, or the region spawn if the start is gone. An abrupt shutdown can lose movement since the last checkpoint.

### Inventory and equipment

The first online entry seeds a separate 28-slot bag for each character, including a main hand, starter equipment and crafting materials. Open the inventory with **I**. Drag items to move, swap, merge or equip them. Right-click for quick actions. Split stacks through the inventory and recover nearby drops with **L**. A main hand must remain equipped. Two-handed replacements return the shield to the bag or fail if there is no space.

The server checks the authenticated character, revision, item instance, compatible slot and capacity before committing. A single conditional SQLite update to `character_inventory` covers the bag, worn gear, vault, balances and private drops. Quest states live in `character_quests`; turn-in updates the inventory and quest row in one transaction. Changes are acknowledged after commit. Drops remain recoverable for 90 seconds across reconnects and require proximity on the same navigable surface. Server-side station checks use exported service positions.

The bank, blacksmith, Black Market, crafting, refining and Hunter turn-in use the same transaction boundary. Monster rewards use private, persistent ground drops with a 90-second expiry. The server reads `../data/equipment.json`, `../data/crafting.json` and `inventory.json` at startup. Run `python3 tools/export_inventory.py` from the project root after changing starter items, materials or offers.

The existing binary WebSocket envelope carries UTF-8 JSON inventory commands (0x020F), with an empty body for resync. Only the owner receives full inventory (0x8201) and nearby drop IDs (0x8214). Equipment updates (0x8203) share worn slots with regional peers. To verify the Java/Godot boundary, run `./server/test.sh` then `godot --headless --path . --script tests/test_inventory_protocol.gd -- --nopop` from the project root.

### Quests

The dashboard **Quests** tab edits `data/quests.json` through a fixed form: pick givers, turn-ins, items, monsters and resources from the server lists, order objectives, set prerequisites and rewards, and write one static dialogue line per stage. The tab also builds an LLM prompt, imports returned quest JSON into the form and downloads a recording sheet. It never stores an LLM key or uploads audio.

Quest types are collect, kill, craft, gather, talk, deliver and complete-another-quest. Objectives can be ordered or combined. Turn-in derives readiness from the bag and completion state, consumes collect and item-delivery objectives, pays rewards and marks the quest completed atomically. Active quests block structural edits; text and archive changes remain allowed. Online player choices are requested with OPEN_NPC_REQUEST, QUEST_ACCEPT_REQUEST and QUEST_COMPLETE_REQUEST, and the session pushes QUEST_UPDATE and the changed inventory. The legacy online Hunter action path is gone; only the offline fixture still uses `quest_accept` and `quest_complete`. The client only presents server stage views and plays optional `assets/audio/quests/<quest>/<slot>.ogg` recordings.

Run `./server/test.sh` for quest event, atomicity, migration, admin save and stale-revision coverage. Run `godot --headless --path . --script tests/test_quest_client.gd` for the client stage and request mapping.

### Shared auction house

Visit the First City auctioneer to place bids or sales, fill listings and cancel your own orders. Online characters share one SQLite order book. The standalone offline game keeps its sample listings. Online startup automatically moves backed player orders out of previous MMO3D2 inventory snapshots and discards synthetic offers. The migration runs inside one transaction and can be repeated without duplicating orders.

A sale reserves the selected item quantity. A bid reserves the full limit price times the quantity from carried gold. Orders match the same item and tier at the best resting price, then oldest order ID. The buyer receives any price improvement immediately. Characters cannot fill their own orders. Up to 96 open orders are allowed per character. Orders remain open until filled or cancelled. A cancellation returns only remaining escrow. A full buyer cannot receive a fill and a full seller may need to free a slot to cancel.

Each trade updates all participating character inventories, `auction_orders` and `auction_fills` in one SQLite transaction. Offline characters see settlement on their next login. Online owners receive updated inventories immediately. The server sends the initial book and subsequent changes using AUCTION_LISTINGS (0x820F), in batches of at most 128 rows. A zero remaining count removes a listing. Each viewer gets a personal ownership flag without other players' character or item-instance IDs.

To test two real clients, start a dedicated server with an empty database using `./backend_v2/run.sh --online --db build/auction-test.sqlite`. Run these commands in separate terminals at about the same time from the project root.

```sh
godot --headless --path . --script tests/test_shared_auction.gd -- --online --seller
godot --headless --path . --script tests/test_shared_auction.gd -- --online
```

### Account protocol

LOGIN_REQUEST retains the 2D username and password encoding (two UTF-8 strings with unsigned 16-bit byte lengths). REGISTER_REQUEST (0x0005) uses the same payload. LOGIN_RESPONSE retains the success byte, message and server tick. Success also sends CHARACTER_LIST (0x8002) with a message, u8 count and entries containing i32 character ID, name and u8 region. CREATE_CHARACTER (0x0006) carries a name and region (1 town, 2 wetlands). ENTER_WORLD_REQUEST takes only an i32 character ID. The server resolves ownership and location from SQLite.

### Region travel

Use the First City teleporter to reach Living Wetlands, Floating Island, Graveyard, Ashkari Bazaar or Second City. Fairy Brenda at each return gate takes you back to town. Each gate has a fixed position in the exported map. Edit regional anchors in `scripts/town_services.gd` and town placement in `scripts/town_furniture.gd`. Only the approach point is calculated from walkable surfaces.

TELEPORT_REQUEST (0x0305) carries two u8 region codes for origin and destination. Codes 1 through 6 correspond to town, wetlands, island, graveyard, desert and ruins2. The game loop checks the current region, route and distance to service 108, then saves the destination region and stationary spawn together in SQLite before changing the live player. Sign back in to resume in the saved region.

ZONE_UPDATE (0x8501) sends the region code and three positions in signed i32 millimetres (X, height, Z) for arrival, gate and approach. A zero code carries a rejection message. The client keeps its socket through the scene change. After a successful transfer the server waits for ZONE_READY (0x0308, u8 region) before accepting movement. Online play disables local region shortcuts.

### Online monsters

The server reads [monsters.json](monsters.json) at startup. Floating Island has 45 slots, Graveyard 38, Living Wetlands 61, Second City 47 and the Ashkari Bazaar outskirts 41. Online NPCs use the regional NPC layout. The borrowed ambient crowds have been retired.

Each group sets its live count, wander distance, aggro radius, leash and respawn delay. Zero aggro means passive. [Authored sites](../data/monster_sites.json) are [X, Z] pairs in metres shared with offline Godot. The server resolves height on the exported reachable floor and reserves distinct homes before placing procedural groups. Unlisted groups use a [X, height, Z] center or a deterministic reachable area. Restart the server after changing the rosters or sites. Each pool needs more sites than live slots.

Reavers live southeast of the Bazaar south gate. Kharoz guards the east dunes. The Bazaar ramparts and gate approaches exclude monster routes, targets and knockback. All three golem variants live on Floating Island. Ice Queens occupy the southern island, Aetherlings the north. The Graveyard has Rimefang to the northwest, vampires west, serpents northeast and crocodiles south.

The simulation picks a random free home per life. Monsters wander on navigation edges, follow nearby players in their region and return home when the target leaves or breaks leash. A lethal server hit retires the life ID before rolling rewards. The slot stays empty through cooldown and the next life gets a new ID. Restarting the process repopulates the maps. Clients cannot submit damage, death or reward rolls.

MONSTER_SNAPSHOT (0x8108) sends a shared regional roster at 10 Hz and on entry. Each frame has an i64 tick, u16 count and records of i32 monster ID, target character ID (0 for none), X, height and Z in millimetres, then a length-prefixed UTF-8 species key. Godot interpolates these actors separately from offline combat actors.

### Online combat

[Monster builds](monster_builds.json) follow the 2D convention. Each species has a named `build`. Its `items` array supplies passive stats and the weapon basic attack. Use tiered keys from [equipment](../data/equipment.json), such as `katana_t3`. List equipped items in `items_usable_in_combat` in priority order to enable their active skills. The server checks range, silence and cooldowns before falling back to the basic attack. The active list supports combat weapons, Aspis shield slam and [monster-only hearts](monster_items.json). Other equipment contributes stats. Changing a tier requires updating both lists for an active item. Restart the server after editing.

Hearts occupy the weapon slot. They define the creature's own attack, base power, reach, windup and interval, with optional area events, enrage timings and on-hit status stacks. They live outside the player item catalog and cannot enter player inventories, recipes or loot. Normal builds may override windup and interval in milliseconds to match their authored animation. Species keep their own visual effects and base HP.

Click a monster or use **1** to choose a nearby target. Auto attacks continue while the server has a valid target. Use **2–7** for the equipped weapon, off-hand, helmet, chest, leg and boot abilities. **Esc** disengages. Manual movement cancels combat pursuit and casting. Use **L** near defeated enemies to collect loot. The killing character receives the private drops, including Hunter quest materials. Three seconds after a PvE defeat, the character returns to the current region landing.

Press **J** near another character to challenge the nearest player. **F6** accepts an incoming challenge and **F7** declines. Requests expire after 15 seconds. Accepted duels target the opponent automatically. Press **J** to retarget after moving. Leaving the region, disconnecting or moving more than 30 metres from the starting point ends the duel. A decisive duel restores both players and clears their cooldowns. PvP requires a mutually accepted duel on these maps.

The simulation uses 10 ms ticks and evaluates combat every five ticks. ATTACK_TARGET_REQUEST (0x0401) carries a signed i32 monster ID, zero to disengage or a negative character ID for a hostile player. USE_GEAR_SKILL_REQUEST (0x0405) carries a u8 slot and two signed i16 facing components for directional movement. Targeted skills append the signed i32 ID selected at key-down. The server rejects zero or a mismatch with its current selection. Untargeted skills and older clients use the original five-byte payload. DUEL_REQUEST (0x0407) carries an i32 opponent ID. DUEL_RESPONSE (0x0408) adds a u8 acceptance flag. Only the server selects the ability from the authenticated inventory, checks range and navigation, resolves hits, advances effects, awards drops and starts respawns.

COMBAT_UPDATE (0x8401) carries UTF-8 JSON with regional HP, targets, casts, timed effects and presentation events plus personal cooldown and invitation state. Large updates use ordered COMBAT_FRAGMENT (0x840F) prefixes. The client uses its movement clock for playback. HP and remaining restart-safe cooldown and revival deadlines are saved with movement in SQLite. Current targets, casts and temporary effects do not persist across logout.

### Ossivar, the Hollow King

One Ossivar guards the Rib Court in Living Wetlands. His T6 Hollow Heart in [monster items](monster_items.json) controls Marrow Requiem, its faster second phase and Bone Prison. At two-thirds HP, one-third HP and the final point of HP, he traps the attacker. The ribs take half a second to form. Before seven seconds elapse a different living player must land a direct damaging hit on Ossivar. Periodic damage cannot release the prisoner. Failure restores the boss to full health. He respawns after 90 seconds at one of three positions beneath the arches. Standard private loot goes to the finisher.

Run `sh server/test.sh` for spawn coverage and a simulated solo attempt followed by a T6 pair fight. To check the visuals over loopback, run the compiled RoadEncounter test fixture from server/ with `--court`. Launch two Godot instances with `--script tests/test_ossivar_live.gd -- --region=wetlands --server=127.0.0.1:18764` and add `--observer` to the second. Compare the three CAGE lines and COURT_OK attack ticks.

### Mining and woodcutting

Equip a pickaxe or woodcutting axe and click a marked resource. Esc cancels. Use **L** near the drop to collect. Each of Floating Island, Living Wetlands and Graveyard has 10 live nodes per kind drawn from 18 sites per kind. Edit [gathering](../data/gathering.json) to adjust counts, cooldown and sites. Coordinates are [x, height, z] in millimetres. Keep at least one spare reachable site per kind.

GATHER_RESOURCE_REQUEST (0x0403) carries one signed i32 resource handle. The server paths to the node, checks line of sight and reserves it on arrival. COMBAT_UPDATE includes the active resource handles, site indices, health, worker and swing ticks. Each valid contact removes one of ten HP. The final hit saves a private ground drop for the finisher. After 25 seconds a fresh handle appears at another free site. Node progress resets on server restart.

In the equipment catalog, `gather_speed_ms` is the swing interval and `gather_power` increases the maximum stack to 2 + power. The crafting bench makes T1–T6 tools from refined wood, metal and knowledge. Run `sh server/test.sh` from the project root for simulation coverage. For multiplayer use the RoadEncounter fixture with `--gather` and two Godot instances running `tests/test_gather_live.gd` with `-- --region=island --server=127.0.0.1:18764 --gather`, adding `--observer` to the second.

### Movement protocol

The legacy WebSocket transport, registry, binary packet codec and checksum are reused. The 3D session and snapshot payloads are specific to MMO3D2. All numbers are big endian. MOVE_TO_REQUEST retains two signed int32 millimetre coordinates. STOP_REQUEST (0x0102) has no payload. The connection determines character identity. Commands enter the game queue before touching the world.

Every five ticks the server sends ENTER_WORLD_SNAPSHOT with the last processed request sequence in the header. Payload fields are tick (i64), recipient ID (i32), last request rejected (u8), count (u16), then one record per same-region character containing ID, X, height and Z (four i32 values) and moving (u8). Full snapshots also convey departures. Godot interpolates both local and remote actors with an approximately 80 ms buffer and holds the last sample during stalls.

Run `./server/test.sh` for Java tests using disposable SQLite storage. Run `godot --headless --path . --script tests/test_account_window.gd` for an offline UI and packet check. The live integration tests below register new test accounts. Start a dedicated server from the project root using `./backend_v2/run.sh --online --db build/login-test.sqlite` to isolate those accounts.

```sh
godot --headless --path . --script tests/test_online_inventory.gd -- --online
godot --headless --path . --script tests/test_online_travel.gd -- --online
godot --headless --path . --script tests/test_online_monsters.gd -- --online --region=wetlands
godot --headless --path . --script tests/test_online_combat.gd -- --online --region=wetlands
godot --headless --path . --script tests/test_online_duel.gd -- --online
godot --headless --path . --script tests/test_network_movement.gd -- --online
godot --headless --path . --script tests/test_network_movement.gd -- --online --region=wetlands --nopop
```

### First City outskirts multiplayer check

First City keeps the region ID `town`. Its walkable bounds are approximately 250 × 250 m. Run `python3 tools/town_outskirts.py` from the project root to regenerate the meadow, trail mask and scenery. The walled streets are a separate mesh. After terrain edits, check the exact gathering heights in `data/gathering.json` against the new navigation export.

Start a dedicated loopback server from the project root with a disposable database and the test quest catalog.

```sh
test_data=$(mktemp -d)
./backend_v2/run.sh --online --db "$test_data/mmo3d.sqlite" --quests tests/fixtures/greenmarch_quests.json --dashboard-port 19312 19311
```

Once the server is ready, run both clients together from another terminal at the project root. Keep the server exclusive to these two clients.

```sh
godot --headless --max-fps 60 --script tests/test_online_outskirts.gd -- --server=127.0.0.1:19311 --temporary-bag --rounds &
rounds_pid=$!
godot --headless --max-fps 60 --script tests/test_online_outskirts.gd -- --server=127.0.0.1:19311 --temporary-bag --guest
wait "$rounds_pid"
```

Both clients should print `GREENMARCH_OK` after visiting six NPCs. The quest player checks distance enforcement, completes the ordered conversations and earns seven gold. The guest checks each ordinary greeting and earns nothing. Both clients check the other player's position at each stop.

## Offline commands from the MMO3D2 root

```sh
./server/run-java.sh --demo
./server/run-java.sh
./server/test.sh
./server/test.sh --replay
```

All server modes require an imported Godot project. Use the same Godot 4.7.2 executable as the game or set GODOT to its absolute path. On a fresh checkout run Godot with `--headless --import` in the project root once. The Java-only tests use the published maps. The optional replay also runs Godot.

## Movement

The demo walks a player to Eye Flower in Living Wetlands and exits on arrival. For interactive use, run `./server/run-java.sh` and enter these commands one at a time. Wait between status checks to watch the position change.

```text
spawn 1 wetlands
move 1 -11.25 -4.75
status 1
stop 1
status 1
quit
```

Use `spawn 2 town` for First City. Players live in memory for one session. The console queues commands on the Java game loop. The console has no listener.

A MoveRequestedEvent carries a player ID and destination X/Z in metres. The server uses the player's region and current surface, resolves the destination to a unique half-metre cell centre and plans a legal route. Invalid, ambiguous and unreachable destinations leave the current plan intact. Snapshot height is in millimetres.

The legacy event queue and processor handle timed events and child events. Each MovementTickEvent schedules an advance for each moving player. The simulation runs at 100 ticks per second with a horizontal budget of 40 mm per tick (4 m/s). Elevation follows the current edge. Stops preserve partial progress and redirects can reverse along the edge. Movement ownership controls replacement priority and the sequence tracks plan changes.

## Startup and cache

Both server modes call `NavigationBootstrap.start` under an export lock. Each region has a `maps/<region>.nav` and a two-line `.sha256` file. The first line fingerprints the scene, GLBs and listed dependencies. The second hashes the exported navigation bytes. Keep `sourceDigest` up to date when adding geometry dependencies.

* Matching hashes and a valid map with a reachable gate let the server load the grid directly. No Godot navigation export runs for that region. The launcher still checks asset imports separately.
* Missing files, old single-line fingerprints, changed inputs or damaged output trigger a full rebake for the affected region. Shared script changes can invalidate several regions. Delete one fingerprint to force a refresh.
* New files are staged under `build`. Every region must validate before publication. Identical files retain their timestamps. Each replacement is atomic. An interrupted pair update will fail the next integrity check.
* Startup stops on export or validation failure. See `build/<region>.log`. The standalone arena grid is built separately.

The client ships a compact 2D chart for each region and the arena. After changing walkable geometry, regenerate the navigation grids first, then run `python3 tools/build_minimaps.py` from the project root with Pillow installed. Include `data/minimaps.json` in the client update. Live markers and coordinates come from gameplay state.

## Coordinates and geometry

One gameplay unit currently equals one metre. WorldPosition X/Y map to Godot X/Z. Heights are Godot Y. All three are signed millimetres. Origin is Godot (0,0,0). A navigation cell is 500 mm, independent of WorldCoord.TILE_SCALE. Never substitute a legacy tile index for a grid coordinate.

The exporter slices convex navigation polygons along both axes. It follows shared indexed edges, projects the resulting cell centres onto nearby floor collision and tests capsule clearance against solid obstacles. The Wetlands also exclude submerged points and keep clearance on both sides of the surveyed rails. The same horizontal cell can have multiple heights. The map loader verifies reciprocal cardinal edges, unit steps and a maximum 500 mm rise. Diagonal movement needs both orthogonal routes to reach the same floor. The pathfinder penalizes edges next to obstacles. It searches only the sampled graph. Godot gap links are recorded for diagnostics and never grant movement by themselves.

NAV1 is big endian. It contains magic, a length-prefixed ASCII region id, cell size, spawn, service count and id/point pairs, surface count and surface records, then link count and link records. Integers are signed 32-bit. Points are X, horizontal Y, height. Each surface has grid X, grid Y, elevation and four zero-based neighbour ids (+X, -X, +Y, -Y). Missing edges are -1. Each link has two points and a one-byte bidirectional flag.

Use surface for a specific cell and height tolerance. Ambiguous results return -1. Use nearest for bounded projection of known anchors. Never accept a client-supplied surface or height as authoritative. Keep the current surface on the server and verify reachability from it. IDs are local to one export. Use one MovementPathfinder per single-threaded game loop. findPath returns both endpoints or an empty list for invalid, disconnected or over-budget queries. Returned samples are discrete waypoints. No smoothing, user input, timing, combat range or network decisions are made here.

## Verification

Movement tests cover event ordering, duplicate ticks, rejected requests, stops, redirects and travel to the route endpoints on both maps. The fixture tests exercise stacked surfaces, blocked corners, unreachable floors, malformed staging files and unchanged or changed cache entries. Real-map tests check repeatable legal paths, rejected invalid queries and mid-bridge heights. Replay loads the Java waypoints into the actual Godot player controller and rejects local replanning, stalls or missed endpoints. The player is repositioned only to initialize each independent route. Ambient crowd processing is paused during replay. Town service colliders stay active.

The 24 town walks cover eight services and four outer destinations in both directions. The 22 Wetlands walks cover four bridge crossings, four spawn-to-bank routes and three landmarks in both directions. These are sample routes, not exhaustive collision proof. Very narrow passages and automatic gap links can be unavailable on this conservative grid. The other four regions have gate-route coverage. Dynamic obstacles are outside these tests.

### Multiplayer combat checks

Run these commands from the 3D project root. The Java suite runs two-player T3 and T6 encounters on the island navigation map. The fixture command creates a separate disposable database with predictable test logins. Use an isolated development server only.

```sh
./server/test.sh
cd server
. ./deps.sh
fixtures=$(java -cp "$CP" com.example.mmo.application.BossTest --fixtures) || exit 1
JAVA_TOOL_OPTIONS="-Dmmo.data=$fixtures" ./run-java.sh --online 18246
```

In a second terminal at the project root, run one headless Godot scene with two independent WebSocket sessions per encounter.

```sh
godot --headless --path . --script tests/test_online_boss.gd -- --server=ws://127.0.0.1:18246 --fight=controls
godot --headless --path . --script tests/test_online_boss.gd -- --server=ws://127.0.0.1:18246 --region=graveyard --fight=rimefang
for boss in prismarch azure_dragon eclipse_seraph; do
    godot --headless --path . --script tests/test_online_boss.gd -- --server=ws://127.0.0.1:18246 --region=island --fight="$boss"
done
```

Check for FIGHT_OK and any script errors. The duel checks movement cancellation, enemy interruption, stun and a three-metre push. Rimefang’s Frost Eruption checks the same windup and release tick on both connections. During the one-second windup, leave the 3.35 m circle or interrupt the cast. At release, each living player in range with clear line of sight takes one mitigated hit. The island boss runs exercise longsword and great bow combinations. Start with fresh fixtures for repeatable starting positions and cooldowns.

### Flying Islands multiplayer regression

After running `sh server/test.sh`, start the isolated loopback fixture from the server directory with
`. ./deps.sh && java -cp "$CP" com.example.mmo.server.RoadEncounter --sky`.
Run two Godot instances from the project root using
`--headless --script tests/test_sky_live.gd -- --region=island --server=127.0.0.1:18764`.
Append `--observer` to the second instance. Capture stdout separately in player.log and observer.log.
Both clients should print SKY_OK after the final 60-second wave. Run
`python3 tests/compare_sky_live.py player.log observer.log` to compare the logs.
The fixture moves two test characters between encounters and triggers all 45 deaths together
through the server event hook. Only the first client initiates combat with the passive Cloudhart.

For the Bazaar encounter use the same commands with RoadEncounter `--desert`
and Godot `-- --region=desert --desert --server=127.0.0.1:18764` on both clients.
Sun Scarabs retaliate when attacked. The other four new species engage on approach.
Both witnesses retreat into town after the last pack. The clients check the walls and dropped targets before the fixture clears all 41 monsters. Expect DESERT_OK after the 40 regular monsters and Kharoz return. The boss respawns last at 90 seconds.

### Kharoz duo encounter

Start the same fixture with `--king` instead of `--desert`. From the project root launch
`godot --headless --script tests/test_kharoz_live.gd -- --region=desert --server=127.0.0.1:18764`
in two terminals, appending `--observer` to the second command. Both characters fight.
Capture both stdout and stderr separately for each client, including shutdown, then run
`python3 tests/compare_sky_live.py --king player.log observer.log` to check seals, contacts and resource cleanup.
The solo lock and timeout recovery are covered separately by KharozTest in server/test.sh.

### Veyl, the Debt Collector

Veyl respawns 90 seconds after death at one of three sites southwest of Second City's south gate, by the shrine. Usurer’s Chain restores half the damage dealt outside a contract. Shared Tithe splits 224 base power evenly among living players in the circle before individual mitigation. Leave the circle or share the hit. At two-thirds health, one-third and 1 HP a second living player must hit Veyl directly within 6.5 seconds. Losing the contract holder or letting the timer expire restores Veyl to full health.

Use the Kharoz duo procedure with RoadEncounter `--debt` and client arguments `-- --region=ruins2 --debt --server=127.0.0.1:18764`. Keep `--observer` on the second client. The same `--king` log check handles both encounters.

### World editor

Open **Map editor** at `/admin#maps` and select a world region. The instanced PvP arena is separate. The connected terrain includes bridges
and narrow paths. Hover for heights, scroll to zoom, drag to pan and click
overlapping markers repeatedly to inspect them. Live actors update every
half second while the tab is visible and Auto refresh is enabled.

* Choose a monster by name or use **Browse portraits**. Native species appear
  first. Other species start with zero active monsters and no points. The
  portraits are generated from the game models with Godot using
  `--script res://tools/monster_portraits.gd` from the project root.
* Choose **Delete** and click a gold marker, or select it and use the inspector
  delete button or Delete key. Undo restores the point and its previous maximum.
  Deleting below the maximum lowers it to the remaining number of points.
* Choose **Move** and drag a gold ring. Sites snap to clear server cells.
  Avoid entrances, narrow paths, ambiguous surfaces and other sites (over 2 m).
* Select one species and **Paint territory**. Drag to add overlapping circles.
  **Distribute** previews a new randomized placement in that area, preserving
  the species' site count. Pink rings need attention. Clear territory removes
  the boundary and keeps the points. Territory constrains spawns only.
* Undo a stroke or move, discard the draft, or **Save map**. The server validates
  all sites and atomically writes `server/world-edits/<region>.json`. A saved
  region overrides its defaults from `server/monsters.json` and
  `data/monster_sites.json`, including any earlier Wetlands edits. Back up
  the override files with your server. To restore defaults, stop the server
  and move the relevant override out of the directory.
* Select a species to add or remove gold rings and edit active count, aggro
  and wander distances in metres, and respawn in whole seconds. A count of
  zero disables a group. Each active slot needs a point. Spare points allow the
  server to randomize respawns within each group or den. Radii cannot exceed the species leash. The limits are
  128 per species, 512 active per map and 1024 points. Unique encounters
  allow at most one active monster. Dragon brood are summon-only in the lair. Elsewhere, whelps spawn independently and the adult does not summon them.
* First City starts empty. To introduce a species select it, add
  sites and raise its count. The simulation applies the saved roster next
  tick. Survivors keep their homes and existing respawn timers finish on
  their original schedule. A reduction can despawn monsters immediately.

### Polygon spawn areas

In Monsters or Resources, choose **Draw polygon**, click the corners and
click the gold starting vertex to close. Backspace removes a corner and
Escape cancels. Concave outlines are fine. Edges cannot cross.

Choose a type, point count and maximum active in the right panel. **Generate**
samples clear cells inside the polygon, with over 2 m separation from other
points on the same layer. **Apply** keeps existing points where possible.
**Re-roll** generates a new distribution. Failed attempts leave the draft
unchanged. Save the layer with **Save map**.

Click inside a polygon to edit it. Repeated clicks cycle through overlapping
areas, or use the numbered selector. Dashed polygons show the other layer.
Each polygon and the manual points have separate active limits. Respawns
stay in their own pool. Cooldown and monster behavior settings apply across
the type on this map. The combined limits still apply, including unique bosses.
Removing an area removes its points. Undo restores both.

### Resource placement

In **Map editor**, select **Resources**, then **Heartwood** or **Iron ore**.
Use Add spawn point, Delete or Move on the gold rings. Live trees
are green and ore is orange. Select a marker to inspect its remaining health.
Set the active count (0–128) and respawn delay (1–86400 whole seconds) for
each type. Keep at least one point per active resource and over 2 m between
resource points. Empty regions start with both counts at zero.

**Save map** saves the selected layer only. Online resource overrides live in
`server/world-edits/<region>-resources.json`. Changes apply during simulation.
Removing an occupied site cancels its harvesting. Surviving nodes keep their
health, and already scheduled respawns keep their deadlines. The new delay
applies on the next depletion. Offline play uses the bundled gathering file.

### NPC placement

Open **Map editor → NPCs**. Choose a character or service, switch to **Place NPC**
and click walkable ground. Drag gold markers in **Move**, or select one
and change the facing angle in degrees. The arrow shows the facing direction.
Use **Delete** to delete a placement. Click **Save map** to publish the
current region to connected players and persist it in
`server/world-edits/<region>-npcs.json`. NPC edits are independent of monster
and gathering edits. Restart both server and client after installing this update.

Each service has one protocol ID per region. Its position determines the server
interaction range. Named townsfolk can appear more than once and speak their
authored lines. Service 101 is the Black Market in Second City and the trader
elsewhere. Travel gates remain fixed. Other service furniture can be moved.
The editor checks connected ground and NPC spacing, not full building footprints.
The navigation export retains its baked obstacles. Offline play uses the original
placements. Back up the override file to keep edits, or move it aside with the
server stopped to restore the map's original layout.

### Crafted gear history

Every successful bench craft records a server-generated UUID in `item_instances`.
The inventory snapshot carries this as `instanceId` alongside `craftedBy`, the account
username at craft time. The existing `uid` is local to one bag and can change on sale.
Legacy gear, rewards and purchased stock have no inferred creator. Refined resources
remain stackable.

The first row of `item_ownership` records the maker. Each auction handoff records the
new character and username in the same transaction as both inventories. A sale to
an NPC or expiry of a private drop ends player ownership with a null character.
Equipping, banking, private drop recovery and cancelled listings preserve the owner.
For an individual item's history, bind its UUID to `:instance_id` in this query.

```sql
SELECT i.item_key, i.tier, i.crafted_by, h.character_id, h.username, h.reason,
       datetime(h.changed_ms / 1000, 'unixepoch') AS utc
FROM item_instances i JOIN item_ownership h ON h.instance_id = i.id
WHERE i.id = :instance_id
ORDER BY h.sequence;
```

### Second City Black Market

Marra (service 101 in ruins2) pays dynamic prices for crafted gear with a UUID.
Ordinary traders, smiths, supplies and untracked equipment still use fixed prices
and never stock the pool. Previous sales cannot reliably distinguish the Town
Trader from Marra and are not backfilled.

The server reads all 18 tier and category rules in `data/black_market.json`
on startup. These come from the 2D black_market.yml. Main-hand tools and
weapons use weapon rules, rings, necklaces and capes use accessory rules, and
remaining gear uses armor rules. Demand is global per item key and tier.

The 3D shop quotes a single unit directly. Stock consumes the configured
ladder quantities at 100%, 80%, 60% and 40%, then 10% for continuing fallback
offers. Demand scales from half to full base price. Excess sales reduce the
multiplier. Elapsed hours replenish unmet demand and ease the penalty using
the configured decay even across restarts. Prices respect the floor and cap.
The server recalculates at settlement and rolls back stale confirmations.
Offline saves simulate stock pressure locally without time-based recovery.

Each boss kill draws at most one random instance from the shared pool.
The server transfers ownership to the killer when creating their private
ground drop. Normal pickup preserves ownership. The usual 90-second expiration
ends ownership of uncollected loot. Gold, essence and boss crafting materials
are independent. A failed inventory save cannot consume a prize.

```sql
SELECT p.instance_id, p.item_key, p.tier, i.crafted_by, p.paid,
       datetime(p.sold_ms / 1000, 'unixepoch') AS sold_utc
FROM market_pool p JOIN item_instances i ON i.id=p.instance_id
ORDER BY p.sold_ms;
```

### Live pricing overrides

Open **Black Market → Configure pricing** and select an equipment group and tier.
Save changes to one rule at a time. The 18 defaults come from
`data/black_market.json`. Saved overrides live in the server's SQLite
`market_pricing` table. They survive restarts and leave offline saves unchanged.
The dashboard rejects conflicting edits from another session. Use **Reload rule**
to discard a draft and load current settings.

For each item with prior sales, hourly demand growth equals daily target times
growth multiplier divided by 24. A target of 40 and multiplier of 0.125 adds
five units per day up to the configured cap. Changing either setting first
settles elapsed time at the previous rate. Stock and ownership stay intact.
Players receive updated quotes on their next request. Confirming an outdated
price refreshes the offer without selling the item.

### Black Market charts

Market history records the first observed state for each craftable item and
tier, then saves changes at sales, boss releases and pricing edits in SQLite
(`market_series`). The server reconstructs demand and buy offers between
events using the rules saved with each state. There is no periodic sampling job.
The first three charts start at the later of the selected window and the first
record for that item. No earlier values are inferred.

The payout chart counts successful purchases in 60 equal intervals over the
selected hour, day, week or 30 days. It compares all equipment against the
selected item and tier. A release reduces stock without subtracting the original
payment. The current stock cost above the charts excludes released items.

### Bench patterns

The client and server share 324 patterns in `data/crafting.json`. To tune material
ratios or the tier curve, edit `tools/export_inventory.py`, run
`python3 tools/export_inventory.py` from the root and restart both. Pattern IDs
combine the equipment key and tier, for example `arming_sword_t6`. The client
sends the pattern ID, bench ID and inventory revision. The server verifies range
and consumes numbered bag slots across stacks before minting one tracked item.
No gold fee applies at the bench. Refining retains its existing fees.

| Tier | Factor | Arming sword wood | Metal | Knowledge |
|---|---:|---:|---:|---:|
| Common | 1 | 4 | 6 | 2 |
| Uncommon | 3 | 12 | 18 | 6 |
| Rare | 8 | 32 | 48 | 16 |
| Epic | 22 | 88 | 132 | 44 |
| Legendary | 61 | 244 | 366 | 122 |
| Primordial | 171 | 684 | 1026 | 342 |

Each row uses the corresponding refined grade. T6 combat weapons additionally
require one catalyst. Blades, maces, flails and waraxes use a Prismarch Crystal
(T4). Bows, spears, tridents and scythes use an Azure Scale (T5). Staves use
a Solar Thread (T6). Existing sources for Solar Thread include Eclipse Seraph,
Kharoz and Vorrakh. Shields, armor, accessories and gathering tools only require
the three refined materials. The largest pattern needs 26 compacted stacks.

Run `com.example.mmo.application.CraftingTest` via `server/test.sh` and
`godot --headless --path . --script tests/test_crafting.gd` for full coverage.
