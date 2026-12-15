# Floating Island rendering

[Original landing](images/island-before.png) · [Balanced landing](images/island-balanced.png)

Press **F9** in player view to cycle Balanced, Performance and Native. The setting lasts for this session across region changes. Balanced targets a maximum long edge of 2560 pixels for the 3D scene, Performance targets 1920, and Native uses full resolution. The scale stays between 50% and 100%. The UI stays at full resolution. Use `--native-3d` after the user argument separator to start in Native.

## What changed

The active file is `assets/worlds/island/island_godot_moved.glb`. Its seven meshes include a single island-wide vegetation mesh with 1,187,756 triangles. The two grass surfaces account for 696,192 and ferns add 110,348. The raw asset stays intact. The island bake retains these triangles, groups them into 64 patches on a 13 m grid and generates LODs afterwards. The initial split cost about 2.4 seconds here. Subsequent loads reuse the region cache. Bounds include displacement near the northwest bridges.

Grass and ferns receive shadows without casting them. Trees and structures retain shadows. Balanced and Performance use a single sun shadow projection over 46 m and 40 m respectively. Native retains two cascades over 58 m for the 18–26 m gameplay camera. Distant shots in free camera can show the shadow cutoff. Use `--long-shadows` to restore the previous sun range and split count. Foliage shading now compensates for very dark vertex-painted canopies.

## Monster and scenery pass

Island monsters now reuse stationary contacts. Roaming checks walkable ground below the next step, rejects steep slopes, water and ledges, and checks a capsule against solid objects. The 18 cm margin lets the actor reuse a clear result over short steps. Moving combatants, falling actors and displaced actors still use engine collision. Offscreen wanderers pause model processing and ambient movement while grounded. The body stays selectable and combat or a camera change wakes the model. The player movement controller is unchanged.

Distant ground cover uses coarser LODs in Balanced and Performance and stops drawing beyond 50 m and 42 m respectively. Free camera removes the distance cutoff. These two modes sample the screen once for lens grading, dropping chromatic aberration. The sky shader skips opposite-hemisphere cloud noise outside the horizon blend.

## Verification

Godot 4.7.2, GL Compatibility, Intel Arc B390, 3456 × 2160 window. At the landing the original 100-frame sample averaged 10.9 FPS with 1,702 draw calls and 7.59 million primitives on its final frame. Two Balanced samples averaged 31.8 and 14.5 FPS with about 1,108 calls and 2.46 million primitives. Live creatures move between runs. FPS varied substantially, including a separate original benchmark above 50 FPS. Frame counts demonstrate reduced work more consistently than a single FPS ratio.

The first pass warm-cache benchmark averaged 27.0 FPS idle and 24.6 walking. Walking frame time was 37 ms median and 71 ms at the 95th percentile. The game still has occasional slow frames. The existing navigation synchronization warning about three edges remains. Ground, solid and bridge collision counts were unchanged.

With the monster pass, a 24-second Balanced walk covered 83.25 m over 11 turnarounds. The 2,146 frames averaged 89.4 FPS with a 14.35 ms 95th percentile and one frame over 33.33 ms. The final walking frame submitted 695 draws and 1.58 million primitives. Six seconds idle averaged 87 FPS with two frames above budget, including a 201 ms spike. These are measurements of the landing route on this machine. Jobs running on the laptop, monster placement and camera position affect results.

The combat benchmark temporarily moves each boss to the same patch of ground and checks for damage over eight seconds of auto-attacks after a one-second warm-up. It requires a temporary inventory.

| Boss | Average FPS | 95th percentile | Frames over 33.33 ms |
| --- | ---: | ---: | ---: |
| Prismarch | 89.4 | 13.08 ms | 0 of 715 |
| Azure Dragon | 77.3 | 20.00 ms | 2 of 619 |
| Eclipse Seraph | 62.8 | 17.70 ms | 0 of 503 |

Run the graphical benchmark from the project directory with no other game instance running.

```sh
godot --disable-vsync --script tools/perf_benchmark.gd -- --region=island --temporary-bag --bench-warmup=2 --bench-idle=6 --bench-walk=24
godot --disable-vsync --script tools/island_combat_benchmark.gd -- --region=island --temporary-bag
godot --headless --fixed-fps 60 --script tests/test_monster_visibility.gd
godot --headless --script tests/test_island_ground_cover.gd
godot --headless --script tests/test_region_render_lods.gd
godot --headless --script tests/test_region_switch.gd
godot --headless --script tests/test_perf_metrics.gd
```

Check the reported window dimensions and 3D scale. Only the graphical run measures rendering throughput.

## Landscape pass

[Original crossing](images/island-stream-before.png) · [Restored crossing](images/island-stream.png) · [Northwest bridge](images/island-moonspan.png) · [Meadow](images/island-meadow.png) · [Falls](images/island-falls.png)

The original GLB is preserved. On a cold load, `island_landscape.gd` replaces buried props, foam strips and road meshes before the client generates render LODs. Terrain height stays unchanged. Worn paving, dirt, grass, shale and sandy banks blend on the terrain. The three bridges use the same span definitions for planks, rails and collision. The rim and waterfalls are decorative. Distant outcrops have no collision.

After editing trail routes, rebuild the packed trail, shoreline and noise texture with `python3 tools/island_meadow.py` using NumPy, Pillow and SciPy. Reimport it in Godot. This step is offline. The client loads the texture directly. Check the source mesh and material indices in the generator and shrub cleanup if re-exporting the GLB.

Run the crossing test on fresh and cached loads. It asks navigation for both directions on each span and follows each path with the player controller. Check arrival, minimum height and crest height.

```sh
godot --headless --fixed-fps 60 --script tests/test_island_crossings.gd -- --region=island --temporary-bag --nopop
```


## Boss territories

The eastern amethyst court, southwest river shrine and northwest eclipse temple use the home positions in `scripts/island_sanctums.gd`. These positions assume flat ground at 0, 0 and 4 metres respectively. Recheck the elevation and nearby paths if the island is re-exported. Ambient scatter excludes the first nine metres around each home. Roaming is still allowed.

Each site has one opaque mesh and one MultiMesh of 96 animated quads. Their shader animates the particles on the GPU. The motes fade between 24 and 35 metres. The court mesh has a 52 metre visibility range. Only the pillar bases block movement. The collision body is included in the navigation bake.

Use the following command to test each fight at its own location. The benchmark reports route point counts from the landing, then teleports the player to the boss to measure combat. Omit `--territories` for the older comparison on common ground.

```sh
godot --disable-vsync --script tools/island_combat_benchmark.gd -- --region=island --temporary-bag --territories
```


## Island atmosphere

The region owns the sounds, drifting leaves, moving cloud deck and six low mist patches. The cloud deck sits 14 metres below the island. Mist uses shallow animated surfaces around the bridge channels and arenas, so it has no volumetric lighting cost. Each grove is a batch of 45 leaves animated in the vertex shader.

The sound mix follows the player, including in free camera mode. Wind fades down as the nearest theme rises between 23 and 7 metres. At full strength the three sites feature glass harmonics, bubbling water with a low call, and a synthesized choir. Tracks stop after fading out. Leaving the region frees all players.

To regenerate the four 20-second loops and the packed cloud texture, run `python3 tools/island_soundscape.py` with NumPy, Pillow, SciPy and GStreamer (including Vorbis encoding) installed. Keep the loop flags in the Godot import sidecars. Reimport and run `godot --headless --script tests/test_island_atmosphere.gd` to check mixing and cleanup.


## Navigation checks

The island navigation bake uses terrain plus centered strips over the three decks. The strips continue past the posts to keep diagonal routes off the rails. The northwest trail climbs four metres over 8.5 metres. The ramp is part of the visible ground and collision. The solid footprint grid ignores buried masonry along the graded center. The court pillars still contribute blockers.

The route test walks a continuous round trip from the landing to each boss using the player controller. With population enabled it samples the boss position at departure. With `--nopop` it targets the home coordinates. It checks arrival distance, elapsed physics ticks and minimum height. It does not initiate combat.

```sh
godot --headless --fixed-fps 60 --script tests/test_island_routes.gd -- --region=island --temporary-bag --nopop --no-nav-cache
godot --headless --fixed-fps 60 --script tests/test_island_routes.gd -- --region=island --temporary-bag
```

