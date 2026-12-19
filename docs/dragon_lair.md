# Black Dragon Lair

[In-game arrival](images/dragon-lair-player.png) · [In-game hero](images/dragon-lair-ingame-hero.png) · [In-game portal](images/dragon-lair-ingame-portal.png) · [In-game arena (review)](images/dragon-lair-ingame-side.png) · [Review: v2 + brood](images/dragon-lair-review.png) · [Fossil before/after](../art/dragon_lair/fossil_before_after.png) · [Fossil review](../art/dragon_lair/preview_fossil_final.png) · [Fossil in-game](../art/dragon_lair/ingame_fossil_full.png) · [Fossil skull](../art/dragon_lair/ingame_fossil_skull.png) · [Skill FX showcase](../art/dragon_lair/skill_fx_showcase.png) · [Lighting before/after](../art/dragon_lair/ingame_lighting_before_after.png) · [Brood lighting](../art/dragon_lair/ingame_brood_lighting.png) · [Performance mode](images/dragon-lair-performance.png) · [Hero render](images/dragon-lair-hero.png) · [Portal render](images/dragon-lair-portal.png) · [Layout](images/dragon-lair-layout.png) · [Minimap](images/dragon-lair-minimap.png)

The lair is the offline final-boss trial: an irregular, fully enclosed cave about 70 × 69 m, with a 10 m black dragon near the centre and an obsidian return portal set into the south wall. A 14 × 9 m, 11.5 m-high preparation vestibule sits inside the portal, separated from the fighting floor by a 4.9 × 6.8 m doorway. The town Teleporter lists **Black Dragon Lair (Final Boss)**. The player arrives in the vestibule facing north; the portal behind the arrival point returns them to Walled Town.

## Player experience

- Town → Teleporter → **Black Dragon Lair (Final Boss)**. No server is involved and the route is unavailable to remote clients while the region is `online: false`.
- Arrival: the scene spawn is `(0, 0, 38)` on the flat vestibule floor, facing north. The vestibule is 14 m wide, 9 m deep and 11.5 m tall; its north wall is at Godot `z = 34.936` and its south wall at `z = 43.936`. The follow camera starts at `z = 42.2`, inside the room and north of the portal; it uses a 3.5 m look-up in the vestibule so the player is visible and blends back to the 5.7 m boss framing as the player enters the south arena (complete by `z = 31`).
- Return: the obsidian portal at the south wall, centred 4 m above the floor at `z = 43.036`, with its trigger at `z = 41.34` just in front of the threshold. The prompt reads **Obsidian Portal**, not Fairy Brenda. The generic return-gate ornament is suppressed because the lair has its own portal mesh.
- The dragon Idle animation loops. Walk, Fly, Attack, Breath, Roar, Hit and Death are present in the GLB and can be previewed with `--dragon-clip=<name>`, but boss AI, damage, attacks, AI state and win/lose handling are not part of this pass. The production map still loads v1 only; the v2 adult and three whelps are review-map content.
- The safe-room arrival view is deliberately legible. The arena floor now carries real flagstone seams, fractures, mineral flecks and damp/dry roughness variation; its uniform base emission was reduced from 0.28–0.40 to 0.14–0.19 so those maps stay visible instead of washing out. A 1,008-triangle visual-only `SM_SafeFloor` mesh, 12 mm above the walk plane and with no collision/navigation role, gives the vestibule the `Lair_FloorRoom` material and a slightly stronger local base. The west door plaque + full-width lintel carry the rune read. The east door plaque was removed because the cave shell occluded most of it and left only a broken bronze frame; the portal lintel and wall crystals balance the room.

## Layout and scale

The walkable cave is an irregular superellipse about **70.4 × 69.0 m**, with a 33.5 m base inradius and exponent 2.8 (deliberately not circular). The floor mesh spans 80 m in X and 83.5 m in Z, including the south vestibule. The wall rises to 18.5 m, the closed vault peaks at 35 m, and the overall bounding box is 36.41 m high. The lair is **75,085 triangles** (GLB 15,683,216 bytes), including the 1,008-triangle vestibule floor overlay and the 14,472-triangle north-wall fossil. There are no tunnels; the vestibule is the only attached room.

- The rune circle is scaled 1.65× from the earlier 40 m build: inner rings are about 3.6–5.3 m and the outer tick ring reaches about 23.8 m from the centre.
- Six crystal clusters follow the irregular wall at roughly 0.88 of the local radius.
- Two gold hoards sit north-west and north-east at roughly 0.82 of the local radius; coins spill on the floor around them instead of the pile tops. The gold piles are faceted meshes with no scripted physics.
- Stalactites hang from the vault; they cast no shadows in the region, which keeps the floor readable.
- The portal is a 4.35 m outer / 3.10 m inner archive ring, 1.10 m deep, centred 4 m above the floor on the south wall at Godot `z = 43.036`. The return trigger sits at `z = 41.34`, just in front of the threshold.
- The vestibule and arena share the `SM_Ground` navigation floor and cave shell. A 4.9 × 6.8 m doorway joins the 14 × 9 m room to the arena; overhead cave faces are not allowed to block the navigation floor, so auto-walk can pass from the vestibule into the south arena. `SM_SafeFloor` is a visual-only 12 mm lift over the vestibule portion, kept inside the QA contact tolerance and excluded from terrain/navigation lookups.
- Wall decoration: the west door plaque has six glyphs, the door lintel five and the portal lintel six. Plaque glyphs select from eight rune families (angular spiral, lozenge, crown/zigzag, gate, hourglass, diagonal star, rooted tree, stepped L) instead of reusing arrows. The portal's front ring has six denser multi-stroke glyphs.
- Materials (15): `Lair_Rock`, `Lair_Floor`, `Lair_FloorRoom`, `Lair_Obsidian`, `Lair_Slate`, `Lair_Bronze`, `Lair_GlyphViolet`, `Lair_GlyphCyan`, `Lair_Gold`, `Lair_Bone`, `Lair_BoneCavity`, `Lair_ShardViolet`, `Lair_ShardBlue`, `Lair_ShardPale`, `Lair_PortalSurface`. `Lair_FloorRoom` is the local vestibule-floor variant; `Lair_Slate` is the matte plaque backing; `Lair_BoneCavity` is the near-black socket/foramen surface; `Lair_Bronze` is the frame.

## North-wall fossil

The north wall carries a rebuilt dragon-skeleton relief, high above the
walkable floor and outside collision/navigation. It is decoration only. The
previous version was a small cluster of simple flat-white bone shapes; the
current version is a full articulated axial skeleton: 15 hourglass trunk
vertebrae with neural spines and transverse processes, nine curved ribs of
varying length (two broken with splintered ends), an eleven-vertebra caudal
chain leaving the right/tail end, and a lofted 15-section skull with a separate
mandible.

- **Skull:** orbital and temporal dishes with matte near-black cavities, brow,
  cheek and lip ridges, a low sagittal nasal ridge, two swept horns with
  growth-ring ridging, cheek horns, a five-spine dorsal crest, and uneven
  upper/lower teeth including fangs and gaps. The two mandible rami have
  coronoid processes and share a single chin bridge.
- **Ribs:** broad, bowed, flattened blades with continuous swept geometry,
  broken stubs and rough splinter caps. Their costal ends terminate bluntly
  rather than at tusk points. The original rock seam and crystal heart remain
  in place, so the fossil stays embedded in the wall matrix.
- **Materials/UVs:** `Lair_Bone` samples a 1024 px tileable PBR set
  (`lair_bone.png`, `lair_bone_n.png`, `lair_bone_r.png`) of aged ivory with
  longitudinal grain, Haversian pores, pits, mineral stains and fractures.
  Each swept element has explicit UVs (U along its length, V wrapped an integer
  number of times around the section), so there are no cube-projection seams
  and the tiles repeat without a seam. The normal and roughness maps are
  Non-Color; `Lair_BoneCavity` is the near-black matte material for sockets and
  foramina. `Lair_Slate` remains only on wall plaques.
- **QA/size:** the extracted bone+cavity subset checks as `QA_Fossil_Review` at
  7,486 vertices / 14,472 triangles. Final `qa_check.py --profile game` result:
  **pass true, 0 errors**; accepted warnings are the intentionally tiled UVs
  (95.94% overlap), unused material slots on the QA extraction object, and the
  wall-mounted lowest point (z = 8.264). The whole-lair gate also passes with 0
  errors (see QA and rendering).
- **Review images:** [before/after](../art/dragon_lair/fossil_before_after.png),
  [final preview](../art/dragon_lair/preview_fossil_final.png), and in-game
  [full](../art/dragon_lair/ingame_fossil_full.png),
  [skull](../art/dragon_lair/ingame_fossil_skull.png),
  [ribs](../art/dragon_lair/ingame_fossil_ribs.png) and
  [tail](../art/dragon_lair/ingame_fossil_tail.png).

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

Runtime placement is `(x 0, y -0.10, z -3.0)`: the v1 dragon stands 3 m north of the rune-circle centre so the arrival portal and player have room. Its four collision boxes (`Solid_DragonBody`) are on layer 2 and the navigation carve treats them as solids. In the production map the head collision edge is no longer at the arrival point because the spawn is now 38 m south of the origin.

Source: [BlackDragon.blend](../art/black_dragon/BlackDragon.blend) and [build_black_dragon.py](../tools/build_black_dragon.py). The GLB is [black_dragon.glb](../assets/models/monsters/black_dragon.glb).

## In-game integration

- Registry: [data/regions.json](../data/regions.json) adds `dragon_lair`, index 9, name **Black Dragon Lair**, flags `boss: true` and `online: false`.
- Scene: [scenes/region_dragon_lair.tscn](../scenes/region_dragon_lair.tscn) uses `region_map.gd` with `raw_glb = true`, `spawn_ignore_roof = true`, `spawn_center = (0, 38)` and the ground/solid/decor mesh roles.
- Living dressing: [scripts/dragon_lair.gd](../scripts/dragon_lair.gd) loads the dragon raw, starts the Idle clip, builds `Solid_DragonBody`, applies the swirling portal shader to the `Lair_PortalSurface` material, adds **eight point lights and three arena spot lights**, turns scenery shadows off, and owns the environment override. The lights now use per-light two-harmonic pulses: the portal and crystals breathe by roughly 10–12%, the hoards by 16–17% at firelight speeds, and the room fill stays almost steady (2.5%). The review-only brood fill is steady. The environment override is installed and restored on scene exit (switch test logs `DRAGON_LAIR_ENV restored`).
- Which eight omnis: Portal, Blue_01, Blue_04, Violet_02, Hoard_01, Hoard_02, WallHeart and RoomFill. Blue_01/04 now carry 24 energy over a 32 m range; Violet_02 is 18/32, WallHeart 18/42, RoomFill 11/22, and the Portal stays 9/27. Hoard_01/02 are 6.5 energy, range 18, so they stay warm pools rather than colouring the whole arena. The three arena spots are Key, Rim and Front; only Key casts a shadow. Key is 42° (72 energy), Rim 39° (60), and Front 58° at 56 energy with its target lowered to `(0, 2, 4)` and a 0.8 edge attenuation. The flatter, lower Front cone reads the front of the dragons without flooding the whole chamber.
- Environmental animation: [shaders/lair_crystal.gdshader](../shaders/lair_crystal.gdshader) now pulses with two harmonics (`shimmer` 0.14 / speed 0.52) and a slow travelling facet highlight (`sweep_strength` 0.22). [shaders/lair_fireflies.gdshader](../shaders/lair_fireflies.gdshader) powers **110 GPU-only fireflies** (56 loose arena, 36 clustered at the crystal lights, 18 in the vestibule) in three MultiMeshes; they follow independent Lissajous paths and blink slowly with no CPU update and no engine light. The existing portal spin, rune wave, mist and mote fields remain. Fireflies are in the hidden Performance VFX layer.
- Brood visibility (review): the three whelps sit on visual layer 2 and a dedicated shadowless `BroodFill` SpotLight3D at `(0, 12, 16)` aims at `(0, 2, 5)` with **90 energy**, 55 m range, a 72° cone, 0.20 angle attenuation, colour `(0.66, 0.68, 0.88)` and `light_cull_mask = 2`. Key, Rim, Blue_01, Blue_04 and WallHeart are linked to the same layer, so each whelp receives six light sources while the floor, cave, adult and vestibule ignore the fill. Key still casts the whelps' floor shadows. The fill is not built in production; the whelps remain review-only. The QA logs are `DRAGON_LAIR_BROOD count=3 meshes_layer2=3`, `DRAGON_LAIR_BROOD_FILL energy=90.0 angle=72.0` and `DRAGON_LAIR_BROOD_LINKS lights=5`.
- Compatibility light budget: the renderer keeps its default `max_lights_per_object` cap of 8 (no project override is set). An earlier 12-light pass silently dropped RoomFill/CaveFill on large meshes and left the safe room dark depending on which lights were active. The general 8-omni + 3-spot setup is deliberate. The review-only `BroodFill` above is the one exception: it is layer-culled to the three whelps, which therefore see only six lights in total, and it is never evaluated by the floor, cave, adult or vestibule. Do not add general-purpose omnis; any future character fill should use the same layer pattern and be checked against the floor, cave and room at once.
- Environment override: exposure **1.27**, ambient colour `(0.24, 0.24, 0.36)` at **0.66**, depth fog `(0.072, 0.063, 0.140)` density **0.56** from 8 to 90 m, glow strength 1.0 / intensity 0.38 / bloom 0.035 / HDR threshold 0.82, and adjustment brightness 1.0 / contrast 1.08 / saturation 0.95. The visibility pass raises the ambient floor from the earlier `(0.19, 0.18, 0.30)`/0.44/exposure 1.25/density 0.62 baseline while keeping the cave walls dark and moody. The local `LensPost` `shadow_tint` is captured on entry, set to **0.11** in the lair and restored on exit; this is a local grade, not a global change.
- Portal: [shaders/dragon_lair_portal.gdshader](../shaders/dragon_lair_portal.gdshader) spins and pulses a generated texture; the region script applies it at mount.
- Atmosphere: three mist sheets, three shaft cards, ten MultiMesh particle fields (seven dust/glint/mote fields plus the three firefly swarms) and ten contact-shadow decals are runtime-only. They are in group `lair_extra` and are hidden in Performance mode. The fireflies are 56 arena, 36 crystal and 18 room instances; `DRAGON_LAIR_ATMOSPHERE` logs `fireflies=110`.
- Quality modes: `game_controller` exposes Balanced (0), Performance (1) and Native (2), cycled with F9. Balanced uses the simplified lens and keeps all the lair lights, key shadow and atmosphere, including fireflies. Performance also hides the transparent VFX layer (mist, shafts, motes, fireflies), the two hoard omnis and the key shadow map; the layer-culled review brood fill stays on so the whelps remain legible. Native uses the full LensPost and is the closest match to the review captures. Screenshots labelled review use the review region, which bypasses the production adaptive lens and therefore keeps the full post.
- Minimap: [data/minimaps.json](../data/minimaps.json) has a 200 × 200 lair chart at `step: 500` (0.5 m per pixel; the chart covers 100 m) with `x: -100, y: -100`. The generator rewrites both `dragon_lair` and `dragon_lair_review`. The HUD chart is player-centred, so the 100 m window cannot show the whole 70 m arena and the room simultaneously from every position.
- Review map: `dragon_lair_review` uses the same lair scene and registry pipeline, but mounts the exported v2 adult (`assets/models/monsters/black_dragon_v2.glb`) at the arena centre. Its eight `BD2_*` clips (five source clips plus the derived `BD2_Breath`, `BD2_Takeoff` and `BD2_Land`) are loaded raw; by default it starts at `BD2_Idle` and switches to `BD2_Walk` while patrolling a 9 m circle at 0.9 m/s. It has no aggro, collision body or attack state. The same map also mounts the three whelps from `black_dragon_brood_{frost,fire,thunder}.glb`; each plays its `Baby<Element>_Walk` loop while moving around its own centre:
  - Frost: centre `(-18.5, 0, 5)`, radius 5.5 m, 0.95 m/s, direction +1, start angle 0.
  - Fire: centre `(18.5, 0, 5)`, radius 5.5 m, 0.90 m/s, direction -1, start angle π.
  - Thunder: centre `(0, 0, 10)`, radius 5.0 m, 1.05 m/s, direction +1, start angle 0.
  The whelps have no collision, aggro or combat logic yet; this is a movement/animation/FX inspection. The review map is hidden from the teleporter and region cycle and launches with `./run_game.sh --region=dragon_lair_review --free-camera`; the production `dragon_lair` map still mounts only v1 and no whelps. Capture: [ingame_review_v2.png](../art/dragon_lair/ingame_review_v2.png).
- Source art: [DragonLair.blend](../art/dragon_lair/DragonLair.blend), [dragon_lair.glb](../assets/worlds/dragon_lair/dragon_lair.glb), [build_dragon_lair.py](../tools/build_dragon_lair.py), [build_dragon_lair_minimap.py](../tools/build_dragon_lair_minimap.py).
- Showcase: [DragonLair_Showcase.blend](../art/dragon_lair/DragonLair_Showcase.blend) is the lair plus the appended v1 dragon at the circle centre, Idle frame 30, the preview lights and the hero camera. It was rebuilt after the final geometry pass; it is for inspection/rendering only. The game uses the separate lair and dragon GLBs and the runtime 3 m offset.

## Dragon skill showcase (review map)

The v2 adult and all three whelps have a **presentation-only** skill layer. It
is enabled only by dedicated review flags, so the normal walking inspection in
`dragon_lair_review` is unchanged and the production `dragon_lair` map still
mounts only v1 with no skill playback.

```sh
# full looping showcase: adult + all three whelps
./run_game.sh --region=dragon_lair_review --dragon-skills --free-camera

# isolate one actor/skill (actor labels: adult, Frost, Fire, Thunder)
./run_game.sh --region=dragon_lair_review --dragon-skill=adult:cataclysm --free-camera
./run_game.sh --region=dragon_lair_review --dragon-skill=Thunder:nova --free-camera
```

![Dragon skill FX showcase: adult Cataclysm, Nullfire Breath, Wingstorm and Rend, plus whelp nova and breath close-ups](../art/dragon_lair/skill_fx_showcase.png)

Close-ups: [adult Cataclysm](../art/dragon_lair/ingame_skill_cataclysm.png),
[adult Nullfire Breath](../art/dragon_lair/ingame_skill_void_breath.png),
[adult Wingstorm](../art/dragon_lair/ingame_skill_wingstorm.png),
[adult Wingstorm landing dust](../art/dragon_lair/ingame_skill_wingstorm_landing.png),
[Wingstorm landing dust detail](../art/dragon_lair/ingame_skill_wingstorm_landing_dust.png),
[Wingstorm takeoff → flight → landing storyboard](../art/dragon_lair/skill_wingstorm_cycle.png),
[adult Rend](../art/dragon_lair/ingame_skill_rend.png).

### Clips and timing

- The adult `breath` skill uses the new `BD2_Breath` clip: 2.2 s / 52.8 frames
  at 24 fps, derived from `BD2_Attack` by `tools/author_dragon_skill_clips.py`,
  with the jaw held open for the middle of the take. The same derivation is
  exported per whelp as `Baby<Element>_Breath`.
- `rend` reuses Attack and `nova`/`cataclysm` reuses Roar. `wingstorm` uses the
  authored `Takeoff` → unchanged `Fly` loop → `Land` sequence described below.
  These are source takes with skill-timed FX rather than separately authored
  boss actions.
- The adult has eight clips: the five source takes plus `BD2_Breath`,
  `BD2_Takeoff` and `BD2_Land`. The two flight-transition clips were authored
  with `tools/author_dragon_skill_clips.py` (see
  [adult v2 notes](black_dragon_v2.md)); `Fly` was not edited.
- `BD2_Takeoff` (43 frames / 1.792 s) starts on Idle frame 0, opens and beats
  the wings, then lifts the Root bone from ground level to the Fly-loop
  altitude (3.8 m). `BD2_Land` (53 frames / 2.208 s) starts on Fly frame 0,
  flaps while descending, touches down on the legs and settles into Idle.
  The Wingstorm controller plays the three clips as one 5.2 s timeline (contact
  at 47.38%) and hides the flight-only wing arcs outside the Fly segment. The
  landing resolves to the existing raised-wing Idle; no folded-wing idle was
  added. `Land` reaches the floor at its local 1.63 s, which is 4.59 s into the
  5.2 s timeline (about 88.3%); that authored touchdown pose triggers the
  landing dust and tremor, not the mid-air contact at 47.38%.
- Each whelp has the same eight exported clips:
  `Baby<Element>_{Attack,Breath,Fly,Idle,Land,Roar,Takeoff,Walk}`. Wingstorm is
  available to a whelp through the explicit
  `--dragon-skill=<actor>:wingstorm` override, although the looping whelp
  showcase still uses `nova`, `breath` and `rend`.
- The adult cycle is `cataclysm`, `breath`, `wingstorm`, `rend`; each whelp
  cycles `nova`, `breath`, `rend`. Alias names such as `nullfire`, `frost_nova`
  and `thunder_breath` resolve inside the FX controller.

### Effects and motion

`scripts/dragon_skill_fx.gd` is one reusable controller per actor. It drives a
wind-up, a timed contact and a follow-through, calls `impact_tremor` for generic
impact feedback, uses a wider-radius `landing_tremor` for Wingstorm's touchdown,
and emits a `finished` signal. It is presentation-only and self-contained: there
is no target lookup, damage, cooldown, summon, collision or combat state.

| Skill | Readable effect |
|---|---|
| `rend` | Three camera-facing crescent claw arcs that follow quadratic paths from the shoulders to the bite line, with sparks and a short camera impulse |
| `breath` | A mouth-anchored crossed-plane jet, spiral motes, an impact orb and a timed ground seal; the shader switches between Void filaments, Fire tongues, Frost facets and Thunder ribbons |
| `nova` / `cataclysm` | A charging ground seal and singularity core, orbiting bodies, a rising elemental ring, spiral motes and two delayed ground shocks |
| `wingstorm` | Takeoff → Fly → Land sequence with paired crescent wind gusts on Bezier paths, wing-tip motes, a ground shock at flight contact, wingbeats through the descent and a landing dust burst with a dedicated camera tremor when the feet touch down |

The three whelps share the controller but use their own elemental palettes:
Frost raises a shard ring, Fire grows a plume ring, and Thunder draws sky
strikes around the seal and a second set of lightning ribbons in its breath.
The adult uses the Void palette. New shaders in this pass:
`dragon_skill_breath.gdshader`, `dragon_skill_orb.gdshader`,
`dragon_skill_mote.gdshader`, `dragon_skill_seal.gdshader`,
`dragon_skill_slash.gdshader`, `dragon_skill_dust.gdshader` and
`dragon_skill_dust_ring.gdshader`; Fire plumes reuse `spell_flame.gdshader`.

The Wingstorm landing beat evaluates the four foot bones at the authored
touchdown pose, spawns a low dust cloud and two alpha-blended ground dust rings
from the foot points, and calls `landing_tremor` once. Unlike the additive spell
layers, the two dust shaders use alpha blending so the result reads as kicked-up
cave dust rather than spell light. The cloud continues to fade after the 5.2 s
skill ends. Normal play and the free-camera inspection view both receive the
touchdown tremor; QA stills deliberately suppress it so the captures stay stable.
The effect root itself creates **no new engine lights**. The lair's general rig
remains eight omnis plus three spots; the separate lighting pass's layer-culled
`BroodFill` (review-only, described above) is not part of the skill FX, and the
per-object budget used by non-brood geometry is unchanged. The approved Fly loop,
Takeoff/Land clips, dust burst and landing tremor are untouched by that pass.

### Quality, QA and limits

- Performance mode hides each skill controller's effect root through
  `set_quality` while leaving the dragon animation running. Balanced and Native
  keep the effects. The showcase adds no persistent idle FX; the default review
  walk and the production map look and perf profile are unchanged.
- Full headless cycle check: `_runtime/skill_demo_full.log` (adult and all three
  whelps fired Cataclysm/Nova, Breath, Wingstorm/Rend; adult Wingstorm now runs
  the full Takeoff → Fly → Land sequence, and all actors returned to Idle with
  no script errors). Rendered close-ups: the `_runtime/skill_*` capture logs had
  no script or shader errors. The six-panel storyboard is
  [skill_wingstorm_cycle.png](../art/dragon_lair/skill_wingstorm_cycle.png); it
  records the approved flight/landing pose sequence, while the new touchdown
  dust is shown in the separate landing stills above.
- Landing-dust check: `_runtime/skill_ws_dust_097d.log` (adult, phase 0.97) and
  `_runtime/skill_ws_dust_fire.log` (Fire whelp, phase 0.97) both spawned the
  dust with no script or shader errors. The landing still is
  [ingame_skill_wingstorm_landing.png](../art/dragon_lair/ingame_skill_wingstorm_landing.png),
  with a tighter view in
  [ingame_skill_wingstorm_landing_dust.png](../art/dragon_lair/ingame_skill_wingstorm_landing_dust.png).
- Asset QA was re-run after the takeoff/landing authoring and matched the
  accepted source exceptions: `_runtime/qa_flight_adult.log` and
  `_runtime/qa_flight_brood.log`. Repeated rig checks are **pass** for the adult
  and all three whelps (`_runtime/rig_flight_adult.log`,
  `_runtime/rig_flight_brood_*.log`). The mesh, UVs and weights were not edited.
- Exported-seam check on all four GLBs: `Takeoff`'s last frame matches `Fly`'s
  first, and `Land`'s last frame matches `Idle`'s first. Root translation is
  identical at each seam; the worst bone rotation delta is 0.041°. The sequence
  was checked visually at the six storyboard phases and in the running review
  map. The numeric check is logged in `_runtime/flight_seam_check.log`.
- QA-only capture helpers: `--dragon-skill-freeze` holds the selected take just
  after contact, `--dragon-skill-freeze-at=<0..0.97>` holds an arbitrary
  normalized phase (0.10 takeoff, 0.50 flight, 0.90 touchdown, 0.97 landing
  dust for Wingstorm), and `--dragon-skill-focus` adds a tight actor close-up to
  the normal screenshot set. The screenshot harness now waits until the requested
  phase is actually reached before taking stills, so a frozen frame is no longer
  easy to miss. None of these flags is part of normal play.
- The Wingstorm climb and descent are in-place Root-bone motion: the actor's
  scene transform does not leave the arena floor, and v2/brood still have no
  collision body. Any combat pass must decide how airborne hit volumes and
  collision follow the skeleton.
- Still not wired: aggro, attack selection, damage, hitboxes, phases, cooldowns,
  summon/despawn logic or victory/defeat handling. The skill FX are a showcase
  for direction approval, not a boss combat implementation. A host-GPU 60 fps
  measurement is still required before promoting v2 or the brood.

## QA and rendering

Numeric QA used the repository's `blender-asset-qa` gate in headless Blender 5.3.0.

```sh
BLENDER_USER_CONFIG="$PWD/_dragon_lair/bcfg" \
BLENDER_USER_SCRIPTS="$PWD/_dragon_lair/bscripts" \
BLENDER_USER_RESOURCES="$PWD/_dragon_lair/bres" \
/snap/blender/7998/blender -b --factory-startup art/dragon_lair/DragonLair.blend \
  -P /home/dormage/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --objects SM_Cave SM_Glyphs SM_Ground SM_Portal SM_PortalProps \
            SM_PortalSurface SM_Props SM_Rocks SM_SafeFloor \
  --profile game --eps 0.005 --tol 0.04
```

Final result: **`pass: true`, 0 errors**, 75,085 triangles and 12 warnings. Accepted warnings are the intentionally tiled UVs on `SM_Cave` (100%), `SM_Portal` (100%), `SM_Props` (95.94%, the tileable bone/gold/shard sets) and `SM_Rocks` (87.3%); duplicate verts on flat/inlaid faces (`SM_Glyphs` 2,512, `SM_PortalSurface` 128); hidden back-to-back faces where inlays and the fossil/rock dressing meet their backing (`SM_Glyphs` 172 pairs, `SM_Ground`/`SM_Props` 22, `SM_Portal` 22, `SM_Rocks` 2); four intentionally enclosed rock islands; and the asset's lowest point at `z = -1.1148` because the floor has thickness below the walking plane. Earlier passes fixed the south-wall plaque tangent, reduced glyph inlays to thin separated bars to stop coplanar side-face z-fighting, and removed the occluded east door plaque; the bone pass removed zero-area UV caps and a duplicated chin bridge. The final accepted whole-lair gate run is `_runtime/qa_dragon_lair_final11.log`; the isolated fossil gate is `_runtime/bone_task/qa_fossil_final.log`.

Visual review: [review_random.png](../art/dragon_lair/review_random.png) and [review_wire.png](../art/dragon_lair/review_wire.png) remain the Blender geometry/wire sheets for the earlier mesh pass; they are not a substitute for the current floor-detail look. The hero, portal and layout stills were refreshed after the floor-detail pass with `preview.py` and `DragonLair_Showcase.blend` was re-saved: [preview_hero_final.png](../art/dragon_lair/preview_hero_final.png), [preview_portal_final.png](../art/dragon_lair/preview_portal_final.png) and [preview_layout_final.png](../art/dragon_lair/preview_layout_final.png). The authoritative in-game captures are now [ingame_arrival.png](../art/dragon_lair/ingame_arrival.png), [ingame_hero.png](../art/dragon_lair/ingame_hero.png), [ingame_portal.png](../art/dragon_lair/ingame_portal.png), [ingame_side.png](../art/dragon_lair/ingame_side.png) (arena floor with the review brood), [ingame_review_v2.png](../art/dragon_lair/ingame_review_v2.png), [ingame_review_room.png](../art/dragon_lair/ingame_review_room.png) and [ingame_performance_player.png](../art/dragon_lair/ingame_performance_player.png). The new skill close-ups are the `ingame_skill_*.png` set and the labeled [skill_fx_showcase.png](../art/dragon_lair/skill_fx_showcase.png). The current lighting evidence is [ingame_lighting_before_after.png](../art/dragon_lair/ingame_lighting_before_after.png), with individual [before](../art/dragon_lair/ingame_lighting_before.png) / [after](../art/dragon_lair/ingame_lighting_after.png) stills and a [brood lighting close-up](../art/dragon_lair/ingame_brood_lighting.png). They come from software OpenGL review runs that log `DRAGON_LAIR_LIGHTS omni=8 spot=3`, `DRAGON_LAIR_ATMOSPHERE mist=3 contact=10 fireflies=110`, `DRAGON_LAIR_BROOD count=3 meshes_layer2=3`, `DRAGON_LAIR_BROOD_FILL energy=90.0 angle=72.0` and `DRAGON_LAIR_BROOD_LINKS lights=5`, with no script/shader errors. The production-map smoke test logs the same lighting rig without the review-only brood fill. The review map's `DRAGON_LAIR_WHELP` walk and skill logs remain connected. No host-GPU frame-rate measurement has been made for the review map or for the quality tiers.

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

Minimap: the generator writes both `dragon_lair` and `dragon_lair_review` entries.

```sh
python3 tools/build_dragon_lair_minimap.py
```

Previews:

```sh
blender -b --factory-startup -P art/dragon_lair/preview.py -- \
  --out art/dragon_lair/preview_hero_final.png --view hero --engine eevee
# --view portal|gate|wide|fossil|layout --layout --save art/dragon_lair/DragonLair_Showcase.blend
# fossil review view (review lights are added automatically; use --no-dragon):
blender -b --factory-startup -P art/dragon_lair/preview.py -- \
  --out art/dragon_lair/preview_fossil_final.png --view fossil --engine eevee \
  --res 1600x900 --samples 32 --no-dragon
```

In-game capture (software OpenGL on Xvfb; a graphical run is required for this project's shader/resource preloads):

```sh
DISPLAY=:97 LIBGL_ALWAYS_SOFTWARE=1 \
  /home/dormage/Downloads/Godot_v4.7.2-stable_linux.x86_64 \
  --path "$PWD" --display-driver x11 --rendering-driver opengl3 \
  --resolution 1600x900 -- --region=dragon_lair --screenshot --player-shot
# add --region=dragon_lair_review for the whelp inspection map
# add --performance-3d for the Performance quality tier
# skill QA still: add --dragon-skills --dragon-skill=adult:cataclysm
#                 --dragon-skill-freeze --dragon-skill-focus --screenshot
#                 --player-shot
# wingstorm phase: replace --dragon-skill-freeze with
#                 --dragon-skill-freeze-at=0.50
#                 (0.10 takeoff, 0.50 flight, 0.90 touchdown, 0.97 landing dust)
```

## Known limits

- Boss encounter logic is intentionally not wired: no aggro, combat state, attack selection, damage, phase changes, arena sealing, loot or victory teleport. The portal currently only leads back to town.
- The region is offline-only. A remote client hides it from the Teleporter and the server-side travel guard rejects it. Enabling online play needs server-side region and boss protocol support in addition to removing `online: false`.
- The lair and dragon GLBs are loaded with `glb_util.instantiate_raw` because they were produced in this pass without Godot `.import` sidecars. `raw_glb = true` on the map is deliberate; reimporting them normally later should be accompanied by switching that flag and verifying the cache.
- `data/minimaps.json` stores the lair chart as inline base64, consistent with the existing charts. Both lair entries use `step: 500`, `x: -100`, `y: -100`; the per-chart `zoom` support remains available but the lair does not use it.
- The production `Balanced` and `Performance` tiers use the simplified LensPost; `Native` (F9) uses the full post seen in the review captures. The 60 fps target still needs a host-GPU measurement on the target machine; the software captures only verify stability and content.
- The review map has no combat AI, collision for v2/brood or spawn/despawn logic. The `--dragon-skills` skill layer is presentation-only; its effects are hidden in Performance mode. Use F9 on a host GPU to verify the quality tiers and measure frame rate. Its v2 adult and three whelps are much heavier than the production v1 dragon (about 267k whelp triangles across three large GLBs) and need a host-GPU performance pass before those assets are promoted.
