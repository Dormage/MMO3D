# Ashkari Bazaar

[Flyover with sound](images/bazaar.mp4) · [Before](images/bazaar-before.png) · [After](images/bazaar-after.png)

## Market square and caravan road

Godot keeps the original town and navigation GLBs intact. On the first load after a cache change, the scene bake splits desert flora into 89 spatial tiles and creates shadow meshes for 43 buildings, the rampart, gate stair and southern landmark. It also packs one visible surface per building with material indices in UV2. The original surfaces still drive collision and navigation. Individual buildings can fade independently, and the gate, pavilion and temple carry their ornaments with them when the camera cuts away.

The market uses an atlas of 72 materials with wrapped borders. The ground combines baked contact shade, procedural stone and sand, and mosaic inlays. The fountain jets, silk, foliage and lanterns animate on the GPU. F9 cycles Balanced, Performance and Native. Performance reduces plant range and ground shading cost, and hides drifting dust, spray and lantern halos. The fountain jets and major landmarks remain visible.

The generated assets under `assets/worlds/desert_town/ashkari_*` ship with the game. If the town changes, check the landmark coordinates in the Blender generator and regenerate the assets from the project root. The field bake uses Python with NumPy, Pillow and SciPy. Run `python3 tools/bazaar_sound.py` with NumPy and GStreamer to regenerate the wind and chime loop separately.

```sh
python3 tools/ashkari_fields.py
blender -b --factory-startup -P tools/build_ashkari.py
godot --headless --import
godot --disable-vsync --script tests/test_bazaar_quality.gd -- --region=desert --temporary-bag
```

### Scenery measurements

Godot 4.7.2 Compatibility, Intel Arc B390, 3456 × 1944, Balanced, VSync off, local population enabled. The comparison sampled 12 fixed player positions in the city and along the caravan road, with 24 settling frames followed by 52 measured frames at each position. The figures below are medians across the 12 views.

| Metric | Before scenery pass | After scenery pass |
| --- | ---: | ---: |
| Median frame time | 18.05 ms | 11.39 ms |
| Draw calls | 1,335 | 456 |
| Primitives | 2,590,125 | 1,480,393 |

The separate quality test checks the four locations at each preset, gate cutaway, free camera and environment cleanup. The slowest 95th percentile across those samples was 21.50 ms at the gate on Native. These timings exclude region loading and multiplayer combat.

## Earlier walking benchmark

Godot 4.7.2 Compatibility, Intel Arc B390, 3456 × 2160 at 74.1% scale. Each 12-second walk covered about 42 m near spawn with population enabled.

| Walking metric | Original | Updated |
| --- | ---: | ---: |
| Average FPS | 45.2 | 71.9 |
| 95th percentile frame time | 30.25 ms | 18.91 ms |
| Last frame draw calls | 3,777 | 1,248 |
| Last frame primitives | 4,017,605 | 1,774,364 |

Three of 863 frames exceeded 33 ms in the final walk, with a maximum of 45.12 ms. An earlier optimized run averaged 70.3 FPS with a 91.84 ms maximum. This test covers a short market walk only.

## Navigation

The top-down survey missed the pavilion doorway and the arch under the gate. The marker bake filters roofs, restores the passages and stair slope, and extends the caravan road beyond the export boundary. Low cloth cushions in the pavilion are decorative. Recheck these world-space corrections if the source meshes move.

All ten destinations passed outbound and return walks with the player controller, both without population and with 45 actors. The original mesh failed five destinations and reported 119 synchronization edge errors. The new bake reported no synchronization errors. Two narrow components remain unreached by the stitcher. The tests do not guarantee every point along the walls is accessible.

```sh
godot --headless --fixed-fps 60 --script tests/test_bazaar_routes.gd -- --region=desert --temporary-bag
godot --windowed --resolution 1600x900 --disable-vsync --script tools/perf_benchmark.gd -- --region=desert --temporary-bag --bench-warmup=2 --bench-idle=3 --bench-walk=12
```
