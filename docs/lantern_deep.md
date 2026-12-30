# The Lantern Deep

The region ID is `cave2`. Its north gate at (0, −115) connects to southern Graveyard. Its west gate at (−115, 0) connects to eastern Living Wetlands. Both roads use the shared portal scene. The shared scene now scales the model's original offset along with the mesh so its vortex stays inside the click target. East and west gates turn slightly toward the camera. The Wetlands landing sits on the bridge deck.

## Layout

The floor spans 250 × 250 m. A compass marks the central chamber. Two southern routes end at shrines. The 23 room centres and 34 connecting routes are in `tools/build_lantern_deep.py`. Change `rooms` and `paths` for geometry, and `bends` for trail paint. The generator checks that the tracks stay on land and the rooms remain connected after allowing for clearance. The rim follows the floor, pillar bases and eight pools. Plants and loose stones have no collision.

## Client and server

Godot and Rust use region code 10. Existing online codes are unchanged. The region has a spawn anchor for the server handshake. The Greenmarch teleporter also leads here, and Fairy Brenda beside the arrival spot leads back. The population is nine each of Cinderclasp, Gloamstalker and Veilbloom, plus one Orivane. The live Rust server loads placements and active counts from `backend_v2/world-edits/cave2.json`. Edit them in **Map editor → The Lantern Deep → Monsters**. Select a species from **Browse portraits**, choose **Add spawn point**, click clear ground, adjust the active count if required and save. Adding a possible spawn point alone leaves the active count unchanged.

The offline roster uses `data/cave2_monsters.json` and the `cave2/<species>` entries in `data/monster_sites.json`. The Rust monster catalog in `backend_v2/data/monsters.json` supplies native species and defaults.

## Cave creatures

Cinderclasp closes both pincers with Amber Vice. Gloamstalker sweeps his tail with Undertow. Veilbloom coils, whirls once around and flings eight pollen comets from the tips of its raised tentacles. The target is hit on the same tick as before. The ring around the caster is decoration, not an area attack. The combat kits and spawn sites retain the original encounter balance. All three have idle, walk, run, attack, hit and death clips. Godot samples attacks against the impact tick in `scripts/monster_strike.gd`.

Veilbloom's spin is one curve, `WHIRL` in `tools/build_deep_fauna.py`. Tentacle lift and lag are computed from its speed, so change the curve rather than individual joints. `scripts/veilbloom_whirl.gd` places the light trails on the animated tips. Preview it with `godot --path . res://tests/veilbloom_stage.tscn`.

The editable rigs are in `art/lantern_deep`. To regenerate the Blender files and GLBs from scratch, run the following from the repository root with Blender 5. This overwrites manual edits to these three rigs. Import the models in Godot before rendering portraits.

```sh
for species in cinderclasp gloamstalker veilbloom; do
    blender --background --factory-startup --python tools/build_deep_fauna.py -- "$species"
done
godot --headless --import
godot --script tools/monster_portraits.gd -- cinderclasp gloamstalker veilbloom
godot --headless --import
godot --headless --fixed-fps 60 --script tests/test_deep_fauna.gd
```

## Orivane, the Lantern Sovereign

The tunnel south of the vault leads to the southeast shrine. One Orivane guards the shrine, with alternate spawn sites at (99.25, 103.25) and (99.25, 98.25). The two former sites for ordinary creatures in this room are retired. The rest of the map retains its active counts. The initial tuning is 1,850 HP, 9 m aggro range and a 90 second respawn. Rewards use the existing boss prize system, 155 gold and Solar Thread.

| Move | Cue | Impact |
| --- | --- | --- |
| Gilded Shear | The ivory jaws open and close on one player. | 1.0 s |
| Lantern Corona | The wing covers spread and the lantern rises. Leave the gold circle before the blast. | 2.2 s |
| Dusk Reap | At half health or lower a twisting violet sweep replaces Gilded Shear. | 0.8 s |

The server alternates a targeted attack with Lantern Corona. At half health, the interval drops from 3.4 to 2.95 seconds. The area warning retains its full duration. The Rust combat catalog, private monster heart, ability handler and population configuration are checked in with the client. The client uses the existing cast key, duration and reach on the wire. The roster and placement editor include the same portrait. Restart the Rust server with the updated catalogs and world edits and use a matching client.

Rebuild the rig with Blender 5 and refresh the portraits in a graphical Godot session.

```sh
blender -b --factory-startup --python-exit-code 1 -P tools/build_deep_fauna.py -- orivane
godot --headless --import
godot --script tools/monster_portraits.gd -- orivane
godot --headless --import
godot --headless --script tests/test_deep_fauna.gd -- --temporary-bag
```

## Rebuilding and checking

Run from the repository root with Shapely 2.1 or later, NumPy and Pillow. After rebuilding the art, let the Rust server regenerate stale navigation with Godot before rebuilding the minimaps. Deploy the new client and server together.

```sh
python3 tools/build_lantern_deep.py
# After navigation export
python3 tools/build_minimaps.py
python3 tools/build_minimaps.py --check
godot --headless --fixed-fps 60 --script tests/test_lantern_deep.gd -- --region=cave2 --temporary-bag
(cd backend_v2 && cargo test --locked --release --lib --tests -- --include-ignored)
```

The Godot test checks 506 directed paths, gate alignment and four scene transitions. Rust checks all room pairs step by step, the eight pool centres, both roads and monster population.


## Live encounter check

Build the release server and import the client before running the two-player test from the project root. Set `GODOT` to the Godot executable if it is outside your PATH.

```sh
cargo build --manifest-path backend_v2/Cargo.toml --release --locked
python3 tests/compare_deep_live.py
python3 tests/compare_deep_live.py --boss
```

The test copies the cave layout into a temporary server root, checks all 28 spawns and the four admin portraits, then saves a small encounter through the dashboard API. After restarting the test server, two independent Godot clients log in with disposable characters, attack all three monsters and wait for fresh spawns. The test compares movement snapshots, attack timing, damage, HP, death and respawn records across clients capped at 30 and 90 FPS. The separate `--boss` run moves Orivane to the central test chamber. It checks both clients against the same melee and area casts, including damage to both heroes. Logs stay in the printed temporary directory.
