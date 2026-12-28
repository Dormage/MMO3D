# Legacy client sound

The music, footsteps, combat and UI sounds come from MMO revision `4bd077e`, under `client/assets/audio`. The two six-track sets called `starter_forest` and `memento_mori` copy the original three `starter_town` songs, so the 3D client shares one copy. Both versions of each song are distinct recordings. The First City playlist also includes `The Town's Brisk Loop`, a newer pair of recordings stored in `starter_town`. The Ashkari Bazaar playlist adds `Caravan Rhythm` and `Drifting Caravans`, two newer pairs stored in `desert`, plus the single recording `Shifting Tonal Centers`. The Flying Islands playlist adds the single recording `The Dorian Descent` and the `High-Altitude Majesty` pair, both stored in `flying_islands`. The Lantern Deep playlist adds `Cavern Pulse` and `Deep Cavern Drones`, two newer pairs stored in `cave2`. Map assignments and the mix are in `scripts/game_audio.gd`.

The fifteen attack sounds in `weapons` come from the separate procedural weapon prototype set (44.1 kHz mono PCM). Replace a clip with the same weapon ID and suffix `_attack.wav` to update it. Skill status sounds use the original shared buff and debuff cues. The single-f spelling of `player_debuf.wav` matches the source.

Run `godot --headless --script tests/legacy_audio.gd -- --temporary-bag` after import to check the mixer and playlist mappings.
