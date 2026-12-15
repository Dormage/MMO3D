# Second City

[Flyover with sound](images/second-city.mp4) · [Hidden shrine before](images/second-city-before.png) · [After](images/second-city-after.png)

The four source GLBs are unchanged. Godot builds render LODs, spatial batches for the dense forests and ground cover, and a shorter shadow range. The first visit after a cache change has an extra bake cost. Subsequent visits load the conditioned scene. Keep generated foliage names under the Flora_ prefix so cached batches remain decorative.

The terrain shader blends road, meadow and plaza masks across the original mesh boundaries. Rebuild the masks after terrain edits with `python3 tools/city_fields.py` using NumPy, Pillow and SciPy. The optional sound bake uses `python3 tools/city_sound.py` with NumPy and GStreamer.

## Performance

Godot 4.7.2 Compatibility on Intel Arc B390. The game used 3456 × 2160 at 74.1% scale. VSync was disabled. Counts are from the last frame of each phase.

| Fixed spawn view, 3 seconds | Original | Updated |
| --- | ---: | ---: |
| Average FPS | 92.0 | 142.3 |
| Draw calls | 2,028 | 827 |
| Primitives | 9,765,689 | 2,354,475 |
| 95th percentile frame time | 11.61 ms | 7.62 ms |

The 12-second walks averaged 97.8 and 103.8 FPS. The original route started 5.9 m away from spawn because paving was missing from navigation. The new route starts at spawn. These walks sample different views. One updated frame took 43.8 ms. The benchmark covers the city centre only.

## Navigation

The terrain bake now reads all terrain materials and excludes water. The city uses a 0.5 m navigation grid and vertical obstacle faces across the larger map. The original 163 m grid omitted the outer regions. Recheck the stair profiles in `scripts/city_gates.gd` if gate geometry changes. The controller preserves the capsule's supported height on city slopes.

The controller completed 24 walks to and from all four gates, three outer towers, both shrines, the cemetery approach and interior, and the rift overlook. One disconnected component remains in the stitch report. Free traversal of every patch of terrain is unverified.

```sh
godot --headless --fixed-fps 60 --script tests/test_ruins_routes.gd -- --region=ruins2 --temporary-bag --nopop
godot --windowed --resolution 1600x900 --disable-vsync --script tools/perf_benchmark.gd -- --region=ruins2 --temporary-bag --bench-warmup=2 --bench-idle=3 --bench-walk=12
```
