# Graveyard

[Flyover with ambience](images/graveyard.mp4) · [Bridge before](images/graveyard-bridge-before.png) · [Bridge after](images/graveyard-bridge.png) · [Chapel](images/graveyard-chapel.png) · [Crowned skull](images/graveyard-skull.png)

## Asset audit

The 348 MiB GLB combines nearly the entire 250 m map into five meshes. The cleaned input previously sent 5,403,447 triangles to LOD generation, including over 1.4 million hidden dry grass triangles. The conditioned version discards hidden surfaces and tiles 3.42 million triangles of trees and props into 29 m cells before generating LODs. This leaves 3,989,847 base triangles. Ground and architecture keep their collision. Small props no longer cast shadows. Tree branches stay attached to the trees instead of being snapped down as loose bone fragments.

The one-time conversion runs when the region cache is invalid. The source GLB and navigation GLB remain unchanged. The shader blends stone and dirt paths into the ground. Sedge is instanced from ground vertices outside the paths. Water, mist, moving lights and lanterns share resources with the island where practical. The dusk bell and wind loop is owned by the region.

The first twelve-second walking run with monsters on the Intel Arc B390 at 3456 × 2160 and 0.741 rendering scale averaged 47.6 FPS before and 81.1 after. The 95th percentile dropped from 31.3 to 20.3 ms. Last-frame primitives across render passes dropped from 27.5 to 2.68 million. Those counters include shadows and other passes. The test traverses an 8 m route near spawn. Monster positions vary. The final run included a 337 ms hitch. A warm load took 5.2 s. A cold load includes GLB decoding, spatial splitting, mesh simplification and cache writes.

## Reproduction

Run the scripts from the project directory. Regenerating the texture requires NumPy, Pillow and SciPy. Audio generation uses NumPy and GStreamer with Vorbis encoding. Keep mipmaps enabled on moor.png and looping enabled on vespers.ogg.

```sh
python3 tools/graveyard_fields.py
python3 tools/graveyard_sound.py
godot --headless --import
godot --headless --fixed-fps 60 --script tests/test_graveyard_routes.gd -- --region=graveyard --temporary-bag --nopop
godot --disable-vsync --script tools/perf_benchmark.gd -- --region=graveyard --temporary-bag --bench-warmup=2 --bench-idle=3 --bench-walk=12
```

The navigation bake omits roof fragments and supplements the missing chapel steps, eastern bridge and northern approach. Recheck the geometry-specific coordinates if the source changes. The test visits seven outdoor destinations and walks back after each one. The crypt target is the exterior entrance, the north gate target stops before the gate, and the crowned skull target is at the front of the monument.
