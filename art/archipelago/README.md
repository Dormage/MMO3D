# Flying Islands

The Godot region ID is `island`. The base scene in `assets/worlds/island/sky_gardens.glb` supplies the floor, terrain, dragon statues and bridge decks. The additional scenery in `aerie_detail.glb` loads after map classification and has no collision. The server and navigation exporter use the original walkable surface.

Use F9 to cycle Balanced, Performance and Native. Performance keeps the baked crystal glow, water, animated trees and cloud deck. It skips dynamic crystal lamps, butterflies, waterfall spray and local mist. Use `./run_game.sh --performance-3d` to start in this mode or `./run_game.sh --native-3d` for full resolution. The HUD stays at native resolution in every mode.

## Rebuild the scenery

Run these commands from the project root with Python, NumPy, Pillow, SciPy, Shapely 2.1 or later and Blender 5. The first step regenerates the ignored intermediate batches **and** rewrites the base map's path mask and placement JSON. Skip that step when the matching batches are already present.

```sh
python3 tools/sky_archipelago.py
python3 tools/aerie_textures.py
blender --background --factory-startup --python-exit-code 1 --python tools/build_aerie_detail.py
godot --headless --import
```

Rebuild the base scene using `tools/build_archipelago.py` as well if changing the original layout. Keep the three court centers in sync with `HOMES` in `scripts/sky_gardens.gd`. The glTF names `Gorget_0` through `Gorget_7` pair the carved pieces with each moving dragon. Other detail batches use a material name and grid coordinates for frustum culling.

## Material maps

These are data textures. Keep them linear with mipmaps enabled.

| File | Red | Green | Blue | Alpha |
| --- | --- | --- | --- | --- |
| aerie_field | Contact shading | Signed shoreline distance | Crystal bounce | Waterfall crest and plaza masks |
| aerie_grain | Grass strokes | Beveled paving | Caustics | Painted leaves |
| aerie_cloud | Cloud height | Horizontal slope | Vertical slope | Unused |

## Checks

```sh
godot --headless --script tests/test_island_atmosphere.gd
for test in crossings grass routes; do
    godot --headless --fixed-fps 60 --script "tests/test_island_${test}.gd" -- --region=island --temporary-bag --nopop
done
godot -- --region=island --temporary-bag
```

Check the spawn compass, the western bridge, the pool south of spawn and the three boss courts in the graphical client. Headless navigation checks intentionally skip the decorative scene.
