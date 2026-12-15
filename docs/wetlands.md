# Living Wetlands

[Flyover with sound](images/wetlands.mp4) · [Original eastern crossing](images/wetlands-before.png) · [Updated crossing](images/wetlands-after.png)

The original 228 MiB GLB stays editable. Godot builds the optimized scene on first entry and caches it. Expect a longer first visit after invalidating the cache. The bake splits vegetation and Rib Court into 151 spatial batches, removes the redundant water sheet and replaces the raised road ribbon with a terrain mask. The source file and its download size are unchanged.

Run `python3 tools/wetland_fields.py` with NumPy, Pillow and SciPy after editing the terrain. The script assumes the current mesh order and vertex layout. Recheck the deck samples in `scripts/wetland_spans.gd` if bridges move. The optional sound bake uses `python3 tools/wetland_sound.py` with NumPy and GStreamer.

## Verification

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
