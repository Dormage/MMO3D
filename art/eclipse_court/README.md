# Eclipse Court

Varric manages ranked 1v1 fights from First City. Only the server assigns a match. Every match has its own battle and replication group. The shared court mesh and navigation grid are independent of normal teleport destinations.

## Regenerating the art

Run export.py as a file in Blender 5.3 with a window open. It creates separate Blender scenes and exports assets/worlds/eclipse_court.glb and assets/models/varric.glb. Run python3 art/eclipse_court/navigation.py from the project root after geometry changes. Keep the footprints in navigation.py aligned with arena.py when editing walls. Commit the generated server/maps/arena.nav with the GLBs and import settings.

## Match rules

Both contestants start at full health with their current equipment. The server keeps town positions and prior combat state separate from match state. Invites expire after 30 seconds. The challenger must remain near Varric. Participants must have distinct accounts. Countdown lasts three seconds and the combat clock runs for five minutes. Timeout or simultaneous death is a draw. Signing out or exhausting the session reconnect window forfeits. Spectators can leave without affecting the outcome.

Ratings start at 1000 per character with K = 32. Varric shows the top 50 from the arena_rank table.

## Verification

Run sh server/test.sh for navigation, instance isolation, server combat, expiry and ratings. Run tests/test_arena.gd from Godot with --server=ws://127.0.0.1:19142 and --temporary-bag against a disposable CombatEncounter server. The test creates four test accounts and exercises the menus and camera.

`textures.py` paints the tileable stone in `assets/worlds/arena`. In the game `scripts/court_setting.gd` dresses the one model in one of three settings (moonlit, overgrown, sunken in sand), picked from the match start and fighters so everyone in a match sees the same one.
