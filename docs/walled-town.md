# Walled Town morning market

A new player arrives just north of the sun mosaic. The stalls and wells use the same striped cloth and flower boxes in both markets. Worn paths lead out to the workshops, farm and windmill.

## Rendering

- `scripts/town_square.gd` runs on graphical clients only. It applies the morning light, sky and materials at entry and restores the shared environment and sun at exit.
- The original `town_godot.glb` and `nav_town.glb` still supply the solid bodies and navigation. The extra scenery is decorative. All 84,932 building triangles are divided among 35 render groups. A collision hit on the merged source resolves to the local group for roof fading and mouse picking. Flower boxes, trim and mill sails follow their building.
- `hearth_paths.png` stores paving, footpaths and contact shade in RGB. `hearth_blocks.png` is a lossless, unmipped ID lookup. Both cover 110 metres from X = −55, Z = −50. If the underlying buildings move, rebake both textures and check that the House IDs in the Blender generator still match their owners.
- F9 cycles Balanced, Performance and Native. Performance turns off the three batches of swifts, smoke and petals, and simplifies the ground shading. Water, the sails, wheat, pennants and the foliage cutaway still work. Free camera shows whole trees and roofs.
- Rigid counter pieces share one colored mesh per counter. NPCs, glowing coals and interactive bodies remain separate.

## Rebuilding the scenery

The generated GLB, images and import settings are included. Only run these commands to regenerate assets from the project root. The Python bake uses NumPy, Pillow and SciPy. The scenery was built in Blender 5.3.1 and imported with Godot 4.7.2.

```sh
python3 tools/town_gardens.py
blender -b --factory-startup --python-exit-code 1 -P tools/build_hearth.py
godot --headless --import
```

## Verification

```sh
godot --headless --script tests/test_town_square.gd -- --region=town --temporary-bag
godot --disable-vsync --script tests/test_town_square.gd -- --region=town --temporary-bag
godot --fixed-fps 60 --script tests/test_town_services.gd -- --region=town --temporary-bag
```

Headless checks the routes from spawn to the 18 interaction points. The windowed test also checks the guards, geometry counts, roof and foliage behavior, quality switches and lighting restoration. It reports 90 timed frames per location after 32 settling frames. Frame times are diagnostic and vary by machine.

In a separate before-and-after run on an Intel Arc B390, Godot Compatibility, 3456 × 1944 display, Balanced at 74% scale, VSync off, the 16 matched views had the following medians. Each view used 24 settling frames and 52 measured frames, with counters read at the end. The client was offline with the town population present.

| Metric | Previous | Morning market |
| --- | ---: | ---: |
| Median frame time across views | 11.73 ms | 10.25 ms |
| Draw calls | 1,578.5 | 742.5 |
| Rendered primitives | 3.47 million | 1.67 million |

The separate four-location F9 run's highest 95th-percentile frame time was 26.66 ms across all three settings. These measurements exclude loading and multiplayer crowds.
