# Graveyard scenery

The original world and navigation GLBs remain the source of terrain, walkable
surfaces and buildings. The extra ornament is a render-only Blender export.
Its coordinates use the original map's origin and scale. The crowned skull
replaces faces on the non-solid prop layer during scenery conditioning.

## Rebuild

The generated assets under `assets/worlds/graveyard` ship with the game. To
rebuild after changing the world, run these from the project root with NumPy,
SciPy, Pillow and Blender 5 available.

```sh
python3 tools/graveyard_fields.py
python3 tools/ossuary_fields.py
blender -b --factory-startup --python-exit-code 1 -P tools/build_ossuary.py
godot --headless --import
```

The first command rebuilds the road mask. The second writes two linear data
textures and a local placement cache for Blender. Keep alpha-border correction
off and mipmaps on. The field stores contact shadow, signed shore distance,
lantern light and tree shade. The repeating grain texture stores stains,
bevelled paving, fissures and fine grass. Both use all four channels.

When moving a landmark, check the hand-placed features in `build_ossuary.py`,
the light positions in `scripts/ossuary.gd` and the matching walk tests.

## Check in Godot

```sh
godot --headless --fixed-fps 60 --script tests/test_graveyard_routes.gd -- --region=graveyard --temporary-bag --nopop
godot --disable-vsync --script tests/test_graveyard_quality.gd -- --region=graveyard --temporary-bag
```

The graphical test visits five viewpoints with the local monster population,
cycles all three F9 presets and checks fog restoration on exit. Compare frame
times on the same machine and display. A frame budget of 33.3 ms corresponds
to 30 FPS.
