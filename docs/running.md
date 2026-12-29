# Running MMO3D

## Online backend

Normal online play uses the Rust backend by default. Start it from the project root before launching online clients:

```bash
./backend_v2/run.sh --online --bind 127.0.0.1
```

The Java server under `server/` is kept as the reference implementation. Launch it explicitly with `./server/run-java.sh` for parity checks. `./server/run.sh` delegates to the Rust backend. The fixture harnesses under `server/test_*.sh` still start the Java reference for parity checks.

## Clients for players

`tools/build_windows.sh` and `tools/build_linux.sh` make `build/windows/MMOBPG-Windows.zip` and
`build/linux/MMOBPG-Linux.tar.gz`. A built client connects to `wss://mmobpg.invoid.si:4242`. Only `--dev` shows the server field and remembers the last test server. For example, use
`-- --dev --server=192.168.1.10:8088` for a LAN test or `-- --offline` to walk around alone. Server and clients must be updated together.

## The game

```bash
./run_game.sh                     # offline town, Compatibility renderer
./run_game.sh --online            # public sign-in
./run_game.sh --dev               # sign-in with editable test server
./run_game.sh --region=ruins2     # jump straight to a map
./run_game.sh --region=dragon_lair # Black Dragon Lair (offline final boss)
./run_game.sh --region=dragon_lair_review --free-camera # v2 adult + 3 walking whelps, 70 m lair
PERF_LOG=1 ./run_game.sh          # per-2s perf line (fps/proc/phys/draws/prims/objs)
```

The project defaults to the **Compatibility (GLES3)** renderer because the
integrated Intel GPU is roughly twice as fast on it.

`dragon_lair_review` is an inspection-only map on the enlarged ~70 m lair with
its safe vestibule. It mounts the 2.5× v2 adult (starts on `BD2_Idle`, patrols a
9 m circle at 0.9 m/s on `BD2_Walk`, no collision) and all three half-scale
whelps, each playing its `Baby<Element>_Walk` loop while moving around its own
centre. There is no aggro, combat state or whelp collision/attack logic yet. The
production `dragon_lair` map still loads the v1 adult and no whelps.

With `--free-camera`, the review map opens on the high arena overview showing the
adult and all three whelps; **WASD/arrows** move, **drag LMB** looks, **Q/E**
rise/fall, **Shift** boosts, the wheel changes speed, and **F** leaves the free
camera for the follow camera. The map is hidden from the town teleporter and the
region cycle.

## The editor — must use Forward+

```bash
./run_editor.sh
```

**Opening the project with the editor on Compatibility segfaults.** Godot's own
`SceneShaderGLES3` vertex shader fails to compile on this Mesa/Intel driver and
the GL backend then crashes during teardown:

```
ERROR: SceneShaderGLES3: Vertex shader compilation failed
ERROR: Method/function failed.
handle_crash: Program crashed with signal 11
```

It is not caused by project content: the editor runs 2+ minutes with
`--rendering-method forward_plus` and never crashes, while the *game* runs fine
on Compatibility. The launcher overrides the renderer for the editor session
only, leaving `project.godot` on Compatibility so the Play button still uses the
fast path.

## Diagnostics

| flag | effect |
|---|---|
| `--region=<id>` | start in a region (town, island, graveyard, wetlands, desert, ruins2, dragon_lair, dragon_lair_review) |
| `--gm` | offline only: allow the free camera (F) and walking with keys, as game master accounts have online. `--free-camera` implies it |
| `--free-camera` | enter the free camera after the map loads (the review map opens on its high arena overview) |
| `--naptest` | walk a navmesh route automatically |
| `--switchtest` | switch region 90 frames after start (reproduces reload bugs) |
| `--lum` | print mean screen luminance, then quit |
| `SHOT=/path.png` | with `--lum`, save the frame |
| `--overview` | wide camera for screenshots |
| `--meshdiag` | report visible/hidden mesh counts |
| `PERF_LOG=1` | perf line every 2 s |
| `--noshadow --norefl --unshaded --noveg --nodecor --nopop --minphys` | strip features to isolate cost |

## Multiplayer responsiveness

The desktop client starts the local walk on the navigation mesh and blends
back to the server position as the matching snapshots play. A newer click
supersedes the previous one. The preview has a 1.2 m limit. On an approved
route the client can keep walking through a delivery gap for up to 200 ms
after the playback buffer runs out. Longer gaps can still cause a pause.

A gold border marks a pending skill. An in-range weapon attack can begin
its wind-up immediately. The server decides the target, hit, damage and
cooldown. Other players see the confirmed movement and combat timeline.
Student clients can keep using the same WebSocket commands and packet layout.

In the admin dashboard, **Online players** shows WebSocket round-trip time
including client polling, smoothed jitter and whether the WebSocket library
had data queued at sampling time. A clear queue can still mean bytes are
waiting in TCP. **Event performance** measures server handler execution time.

Run these from the project root with Godot on PATH or set GODOT to the
executable. The multiplayer tests create a disposable server. LINK_PORT
enables a local relay with jitter and ordered retransmission delays.

```bash
godot --headless --script tests/test_local_motion.gd
LINK_PORT=19382 bash server/test_cities.sh redirects
for attack in basic peer mob; do
    TAB_SKILL=$attack LINK_PORT=19382 bash server/test_cities.sh graveyard
done
LINK_PORT=19382 bash server/test_cities.sh combat
```

## World map

**M** opens the world map. Its pictures (`assets/world_map/`) are taken from the
real maps by `tools/build_world_map.py`. The game, server and build scripts run it
first, so a map whose scene, models, textures or shaders changed gets a new
picture. Without a display the old pictures stay, with a warning. Run it with
`--check` to list what is out of date, or with region names to force them. Boss
lairs and mazes are left out: `TILES` in `scripts/world_chart.gd` and `DRESSING`
in the build script list what is shown.
