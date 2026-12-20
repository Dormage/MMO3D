# Second City

## Compact outskirts

Second City keeps its `ruins2` ID. The 250 × 250 m navigation grid is centred near (0.5, −22.5) because the keep sits north of the old map centre. The market, guard posts and four stair runs retain their original coordinates. The cemetery entrance keeps extra width for the player capsule.

The three compact GLBs are ready to use. To repeat the conversion, pass a directory containing the **original** 410 m terrain, landmarks and flora files to `python3 tools/compact_second_city.py DIRECTORY`, then run `python3 tools/city_fields.py` and reimport in Godot. Never compact the output a second time. If changing the mapping, update the atmospheric anchors, road furniture, cemetery clearance, route tests and monster sites together.

## The burned quarter

The black market is the brightest spot in the keep. Follow the braziers past the broken toll barriers and the chained eye banners. Six burned halls have exposed rafters, broken slate roofs and smoking flues. Contact shadows, moss and wet paving anchor the ruins under a moving moonlit sky.

The fires, light spill, smoke and embers use four MultiMesh batches for the entire region. The firelight shader uses the camera depth buffer to light nearby surfaces without adding a light node for every flame. F9 cycles the graphics presets. Performance keeps the flames and light, drops smoke, embers, mist and motes, shortens foliage range and simplifies the wet stone.

The region cache retains the original named meshes for physics and map export. It also stores single-surface versions of 254 structures and 42 terrain sections for camera culling. All 408,254 dry ground triangles are preserved. The water apron is separate. Roof frames and gate details follow the parent wall when it fades for the player.

The new scenery and textures ship with the game. To rebuild them after editing the keep, run the following from the project root with NumPy, Pillow, SciPy and Blender installed.

```sh
python3 tools/cinder_fields.py
blender -b --factory-startup --python-exit-code 1 -P tools/build_cinder.py
godot --headless --import
```

### Rendering checks before compaction

Godot 4.7.2 Compatibility on Intel Arc B390, 3456 × 1944, Balanced, VSync off. These are medians across the same 16 offline player views with the population enabled. Each view settled for 24 frames, then sampled 52 frame times and recorded the final draw and primitive counters.

| Metric | Before | Burned quarter |
| --- | ---: | ---: |
| Draw calls | 901.5 | 445 |
| Submitted primitives | 1,962,613 | 987,108 |
| Median frame time | 12.36 ms | 8.89 ms |

These runs were in different sessions on the same laptop. Another run before the last roof adjustments measured 11.60 ms and 446 draws. Frame times depend on system load. The tests cover the map and its population, without multiplayer combat.

The quality test checks terrain coverage headlessly. In a window it also tests gate fading, free camera, graphics presets and environment cleanup. The route and camp tests cover 26 walks, access to the smugglers and a sale to their chief.

The last preset test sampled 120 frames per view at the market, west ruins, south road and gate. The highest 95th percentile frame times were 18.19 ms on Performance, 22.41 ms on Balanced and 26.44 ms on Native. A separate round trip to Graveyard on Performance cleared all 34 optional scenery nodes and restored them on return.

```sh
godot --disable-vsync --script tests/test_ruins_quality.gd -- --region=ruins2 --temporary-bag
godot --headless --fixed-fps 60 --script tests/test_smuggler_camp.gd -- --region=ruins2 --temporary-bag
```

## Earlier city pass

[Original flyover with sound](images/second-city.mp4) · [Hidden shrine before](images/second-city-before.png) · [After](images/second-city-after.png)

The keep GLB is unchanged. Godot builds render LODs, spatial batches for the dense forests and ground cover, and a shorter shadow range. The first visit after a cache change has an extra bake cost. Subsequent visits load the conditioned scene. Keep generated foliage names under the Flora_ prefix so cached batches remain decorative.

The terrain shader blends road, meadow and plaza masks across the original mesh boundaries. Rebuild the masks after terrain edits with `python3 tools/city_fields.py` using NumPy, Pillow and SciPy. The optional sound bake uses `python3 tools/city_sound.py` with NumPy and GStreamer.

### Earlier performance measurements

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

The controller checks 26 walks to and from all four gates, three outer towers, both shrines, the cemetery approach and interior, the rift overlook and the northwest summit. A graded saddle near X −61 connects the high ridge to the northern slope. The compact map bake reports zero unreached components. The server navigation test also checks the route from spawn to the summit and back.

Run `GODOT=/path/to/godot bash server/test_cities.sh` after importing the game and rebuilding the server maps. This starts an isolated loopback server and four headless clients, two per city. It installs the 13-species First City wildlife fixture in a temporary directory, keeps Second City's default population, and clears both populations once to exercise respawn. The clients compare monster IDs and species before and after the clear, meet at gate waypoints, and open sample NPC dialogues. The test uses port 19381 unless `PORT` is set.

```sh
godot --headless --fixed-fps 60 --script tests/test_ruins_routes.gd -- --region=ruins2 --temporary-bag --nopop
godot --windowed --resolution 1600x900 --disable-vsync --script tools/perf_benchmark.gd -- --region=ruins2 --temporary-bag --bench-warmup=2 --bench-idle=3 --bench-walk=12
```
