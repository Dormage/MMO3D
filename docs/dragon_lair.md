# Black Dragon Lair

[In-game arrival](images/dragon-lair-player.png) · [In-game hero](images/dragon-lair-ingame-hero.png) · [In-game portal](images/dragon-lair-ingame-portal.png) · [In-game side](images/dragon-lair-ingame-side.png) · [Hero render](images/dragon-lair-hero.png) · [Portal render](images/dragon-lair-portal.png) · [Layout](images/dragon-lair-layout.png) · [Minimap](images/dragon-lair-minimap.png)

The lair is the offline final-boss trial: a fully enclosed cave, roughly 40 metres across, with a 10 m black dragon in the centre and an obsidian return portal set into the south wall. The town Teleporter lists **Black Dragon Lair (Final Boss)**. The player arrives just inside the south wall facing the dragon; the portal behind the arrival point returns them to Walled Town.

## Player experience

- Town → Teleporter → **Black Dragon Lair (Final Boss)**. No server is involved and the route is unavailable to remote clients while the region is `online: false`.
- Arrival: `(0, 0, 12.5)` on the cave floor, facing north. The observed camera sits over the portal arch at `(0, 11.5, 18.6)`.
- Return: the obsidian portal at the south wall, trigger at `(0, 0, 17)`. The prompt reads **Obsidian Portal**, not Fairy Brenda. The generic return-gate ornament is suppressed because the lair has its own portal mesh.
- The dragon Idle animation loops. Walk, Fly, Attack, Breath, Roar, Hit and Death are present in the GLB and can be previewed with `--dragon-clip=<name>`, but boss AI, damage, attacks, AI state and win/lose handling are not part of this pass.

## Layout and scale

The floor footprint is a 50 × 50 m square, with a superellipse cave wall of 20 m inradius (about 40 m across at the centre). The wall rises to 14.8 m and the closed vault peaks at 29.7 m. There are no tunnels. The floor mesh extends 25 m each way; the cave wall sits on it at 20 m inradius, so the visible room is about 40 m across.

- A rune circle occupies the middle: inner rings at 2.2–3.2 m and an outer ring/ticks at 8.7–14.45 m.
- Six crystal clusters ring the room at Godot angles 0° (east), 45°, 135°, 180° (west), 225° and 315°.
- Two gold hoards sit north-west and north-east at 17 m radius; coins now spill on the floor around them instead of the pile tops. The gold piles themselves are faceted meshes with no scripted physics.
- 34 stalactites hang from the vault; they cast no shadows in the region, which keeps the floor readable.
- The portal is a 4.35 m outer / 3.1 m inner archive ring, centred 4 m above the floor on the south wall at Godot `z = +18.7`. The threshold is at `z ≈ 18.15–18.75`. The return trigger sits at `z = +17`, just in front of the threshold.

## Black dragon

The dragon is a quadruped western dragon with large membrane bat wings, a spiked back, armoured legs, a long barbed tail and a fanged head. It faces the portal (Godot +Z). At rest it is **9.96 m tall**, **25.75 m from head to tail**, and about **20.1 m across the wings**.

| Quantity | Value |
| --- | --- |
| Mesh / rig | `Black Dragon Mesh` / `Black Dragon Rig` |
| Vertices / triangles | 12,810 / 24,454 |
| Bones | 31 |
| Materials | 13 |
| GLB | 2,032,964 bytes |
| Clips at 30 fps | Idle 120f, Walk 60f, Fly 48f, Attack 60f, Breath 90f, Roar 75f, Hit 18f, Death 120f |

Runtime placement is `(x 0, y -0.10, z -3.0)`: the dragon stands 3 m north of the rune-circle centre so the arrival portal and player have room. Its four collision boxes (`Solid_DragonBody`) are on layer 2 and the navigation carve treats them as solids. In the game the head collision edge is about 2.4 m from the arrival point.

Source: [BlackDragon.blend](../art/black_dragon/BlackDragon.blend) and [build_black_dragon.py](../tools/build_black_dragon.py). The GLB is [black_dragon.glb](../assets/models/monsters/black_dragon.glb).

## In-game integration

- Registry: [data/regions.json](../data/regions.json) adds `dragon_lair`, index 9, name **Black Dragon Lair**, flags `boss: true` and `online: false`.
- Scene: [scenes/region_dragon_lair.tscn](../scenes/region_dragon_lair.tscn) uses `region_map.gd` with `raw_glb = true`, `spawn_ignore_roof = true`, `spawn_center = (0, 12.5)`, and the ground/solid/decor mesh roles.
- Living dressing: [scripts/dragon_lair.gd](../scripts/dragon_lair.gd) loads the dragon raw, starts the Idle clip, builds `Solid_DragonBody`, applies the swirling portal shader to the `Lair_PortalSurface` material, adds eight point lights and three spot lights with a small flicker, turns scenery shadows off, and owns the environment override. The override is installed and restored on scene exit (switch test logs `DRAGON_LAIR_ENV restored`).
- Environment: deep blue-violet ambient and fog, no sky reflection, strong exposure compensation (`REGION_EXPOSURE.dragon_lair = 1.55`), a shadowed key spot, a rim spot and a low front fill. The HUD keeps its normal panels; the minimap uses the new `dragon_lair` chart.
- Portal: [shaders/dragon_lair_portal.gdshader](../shaders/dragon_lair_portal.gdshader) spins and pulses a generated texture; the region script applies it at mount.
- Minimap: [data/minimaps.json](../data/minimaps.json) has a 200 × 200 lair chart at `step: 250` plus the new optional `zoom: 2.0` (50 m across). The optional per-chart zoom is in [scripts/minimap.gd](../scripts/minimap.gd); charts without `zoom` keep the previous scale. Town was re-rendered at the default zoom as a regression check.
- Source art: [DragonLair.blend](../art/dragon_lair/DragonLair.blend), [dragon_lair.glb](../assets/worlds/dragon_lair/dragon_lair.glb), [build_dragon_lair.py](../tools/build_dragon_lair.py), [build_dragon_lair_minimap.py](../tools/build_dragon_lair_minimap.py).
- Showcase: [DragonLair_Showcase.blend](../art/dragon_lair/DragonLair_Showcase.blend) is the lair plus the appended dragon at the circle centre, Idle frame 30, the preview lights and the hero camera. It is for inspection/rendering only; the game uses the separate lair and dragon GLBs and the runtime 3 m offset.

## QA and rendering

Numeric QA used the repository's `blender-asset-qa` gate in headless Blender 5.3.1.

```sh
BLENDER_USER_CONFIG="$PWD/_dragon_lair/bcfg" \
BLENDER_USER_SCRIPTS="$PWD/_dragon_lair/bscripts" \
BLENDER_USER_RESOURCES="$PWD/_dragon_lair/bres" \
/snap/blender/7998/blender -b --factory-startup art/dragon_lair/DragonLair.blend \
  -P /home/dormage/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --objects SM_Cave SM_Glyphs SM_Ground SM_Portal SM_PortalProps \
            SM_PortalSurface SM_Props SM_Rocks \
  --profile game --eps 0.005 --tol 0.04
```

Result: **`pass: true`, 0 errors** and 8 warnings. The 4 cm contact tolerance is deliberate: the flat rune glyphs are 32 mm above the floor as inlays. With the default 1 cm tolerance they are reported as detached decals; all actual loose coins, gems, bones and crystal caps were fixed instead. Accepted warnings are the intentionally tiled UVs on the cave/floor/portal surfaces, duplicated vertices in flat glyph/portal faces, two hidden ground/props back-to-back pairs, and the cave shell bottom at `z = -0.8` (the floor asset has thickness below the walking plane). The dragon's QA is also `pass: true` with 0 errors; its accepted warnings are 97.71% UV overlap, 39 duplicate verts, 422 n-gons and a rest height of 0.0967 m, which the runtime offset of -0.10 m cancels.

Visual review: `review_shots.py` random-colour and wire views for both assets are under [art/black_dragon](../art/black_dragon) and [art/dragon_lair](../art/dragon_lair). The final lair renders are [preview_hero_final.png](../art/dragon_lair/preview_hero_final.png), [preview_portal_final.png](../art/dragon_lair/preview_portal_final.png), [preview_wide_final.png](../art/dragon_lair/preview_wide_final.png) and the overhead [preview_layout_final.png](../art/dragon_lair/preview_layout_final.png) (roof and stalactites hidden). The in-game captures are [ingame_hero.png](../art/dragon_lair/ingame_hero.png), [ingame_side.png](../art/dragon_lair/ingame_side.png), [ingame_portal.png](../art/dragon_lair/ingame_portal.png) and [ingame_arrival.png](../art/dragon_lair/ingame_arrival.png), from the packaged Xvfb/OpenGL run that logs `REGION_CACHE baked` then `hit`, all eight clips, eight point and three spot lights, and the portal shader loaded with no errors.

## Reproduction

Dragon:

```sh
BLENDER_USER_CONFIG="$PWD/_dragon_lair/bcfg" \
BLENDER_USER_SCRIPTS="$PWD/_dragon_lair/bscripts" \
BLENDER_USER_RESOURCES="$PWD/_dragon_lair/bres" \
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_black_dragon.py
```

Lair (and the standalone lair `.blend`):

```sh
BLENDER_USER_CONFIG="$PWD/_dragon_lair/bcfg" \
BLENDER_USER_SCRIPTS="$PWD/_dragon_lair/bscripts" \
BLENDER_USER_RESOURCES="$PWD/_dragon_lair/bres" \
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_dragon_lair.py
```

Minimap: remove the existing `dragon_lair` key from `data/minimaps.json` first; the generator intentionally refuses to replace it.

```sh
python3 tools/build_dragon_lair_minimap.py
```

Previews:

```sh
blender -b --factory-startup -P art/dragon_lair/preview.py -- \
  --out art/dragon_lair/preview_hero_final.png --view hero --engine eevee
# --view portal|wide|layout  --layout  --save art/dragon_lair/DragonLair_Showcase.blend
```

In-game capture (software OpenGL on Xvfb; a graphical run is required for this project's shader/resource preloads):

```sh
DISPLAY=:97 LIBGL_ALWAYS_SOFTWARE=1 \
  /home/dormage/Downloads/Godot_v4.7.2-stable_linux.x86_64 \
  --path "$PWD" --display-driver x11 --rendering-driver opengl3 \
  --resolution 1280x720 -- --region=dragon_lair --screenshot --player-shot
```

## Known limits

- Boss encounter logic is intentionally not wired: no aggro, combat state, attack selection, damage, phase changes, arena sealing, loot or victory teleport. The portal currently only leads back to town.
- The region is offline-only. A remote client hides it from the Teleporter and the server-side travel guard rejects it. Enabling online play needs server-side region and boss protocol support in addition to removing `online: false`.
- The lair and dragon GLBs are loaded with `glb_util.instantiate_raw` because they were produced in this pass without Godot `.import` sidecars. `raw_glb = true` on the map is deliberate; reimporting them normally later should be accompanied by switching that flag and verifying the cache.
- `data/minimaps.json` stores the lair chart as inline base64, consistent with the existing charts. The optional `zoom` field is new but backward compatible.
