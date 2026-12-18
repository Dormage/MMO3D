# Living Wetlands

[Flyover with sound](images/wetlands.mp4) · [Original eastern crossing](images/wetlands-before.png) · [Updated crossing](images/wetlands-after.png)

The original 228 MiB GLB stays editable. Godot builds the optimized scene on first entry and caches it. Expect a longer first visit after invalidating the cache. The bake splits vegetation and Rib Court into 151 spatial batches, removes the redundant water sheet and replaces the raised road ribbon with a terrain mask. The source file and its download size are unchanged.

Run `python3 tools/wetland_fields.py` with NumPy, Pillow and SciPy after editing the terrain. The script assumes the current mesh order and vertex layout. Recheck the deck samples in `scripts/wetland_spans.gd` if bridges move. The optional sound bake uses `python3 tools/wetland_sound.py` with NumPy and GStreamer.

## Reedwater scenery

The client adds the Reedwater scenery after loading the cached landscape. The Blender layer replaces the visible bridge decks at the surveyed heights. Physics and server paths still use `scripts/wetland_spans.gd`. The bridge lanterns and shrine flames use two batches of light projected onto nearby surfaces. The river wheel, flower eye, leaf movement and insects animate on the GPU.

After editing the ground or foliage, run the original terrain bake above and then rebuild the three `reedwater_*` assets. Keep the two PNG files and GLB with their Godot import settings. The placement data in `art/wetlands/banks.npz` is temporary.

```sh
python3 tools/reedwater_fields.py
blender --background --factory-startup --python-exit-code 1 --python tools/build_reedwater.py
```

F9 cycles the visual presets. Performance shortens the vegetation view distance and skips the damselflies, small mist patches, motes, lantern halos and fine water ripples. Native keeps distant plants visible and uses longer shadows. All three use a baked foliage shadow mask.

```sh
godot --disable-vsync --script tests/test_wetlands_quality.gd -- --region=wetlands --temporary-bag
```

### Gameplay camera comparison

Godot 4.7.2 Compatibility, Intel Arc B390, Balanced, local population enabled. The comparison uses the same 12 positions, including all four crossings, the Eye Flower and Ossivar's court. Each position had 24 settling frames followed by 52 measured frames. The table gives medians across positions. Startup, cache generation and multiplayer combat are outside this sample.

| Metric | Previous Wetlands | Reedwater |
| --- | ---: | ---: |
| Frame time | 20.41 ms | 11.02 ms |
| Draw calls | 579 | 317 |
| Rendered primitives | 6.15 million | 1.97 million |

## Original landscape bake measurements

Godot 4.7.2 Compatibility on Intel Arc B390, 3456 × 2160 at 74.1% 3D scale. The 12-second walking sample covered about 41 m in each run. Counts are from the last frame.

| Metric | Original | Updated |
| --- | ---: | ---: |
| Mean FPS | 54.8 | 111.4 |
| 95th percentile frame time | 19.73 ms | 11.74 ms |
| Worst frame | 27.54 ms | 41.89 ms |
| Draw calls | 242 | 224 |
| Primitives | 26,416,072 | 4,176,237 |

One of 1,337 updated frames exceeded 33 ms. The benchmark covers the spawn walk, not every viewpoint or combat situation.

All four bridges passed both directions with a player height check at midspan. All seven destinations passed outbound and return walks from spawn, including the Eye Flower, Sluice and Rib Court. The navigation stitcher still reports 16 unreached components outside the verified routes.

```sh
godot --headless --fixed-fps 60 --script tests/test_wetland_bridges.gd -- --region=wetlands --temporary-bag --nopop
godot --headless --fixed-fps 60 --script tests/test_wetland_routes.gd -- --region=wetlands --temporary-bag --nopop
godot --windowed --resolution 1600x900 --disable-vsync --script tools/perf_benchmark.gd -- --region=wetlands --temporary-bag --bench-warmup=2 --bench-idle=3 --bench-walk=12
```
