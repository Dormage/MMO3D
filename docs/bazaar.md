# Ashkari Bazaar

[Flyover with sound](images/bazaar.mp4) · [Before](images/bazaar-before.png) · [After](images/bazaar-after.png)

Godot keeps the original town and navigation GLBs intact. On the first load after a cache change, the scene bake splits desert flora into 89 spatial tiles and creates position-only shadow meshes for 43 buildings, the rampart, gate stair and southern landmark. The original surfaces still drive visible materials and collision. This trades cache space for fewer shadow draws. The sand shader, garden batches and dust use no frame-by-frame CPU updates. Run `python3 tools/bazaar_sound.py` with NumPy and GStreamer to regenerate the wind and chime loop.

## Measurement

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
