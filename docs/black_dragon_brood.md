# Black Dragon brood — Frost, Fire and Thunder

**Status:** review-only. The production lair still loads the v1 adult and no
whelps; the separate `dragon_lair_review` map now mounts all three whelps beside
the v2 adult so their walk loops can be inspected in the enlarged lair. The
`--dragon-skills` review showcase adds elemental breath and nova presentation
plus the shared Wingstorm takeoff/flight/landing sequence, but no
summon/cooldown logic, collision, aggro, hitboxes or combat state exists yet. The active Blender review scene is **Elemental Brood Review**, imported
into the running Blender session without saving the live file.

![Black Dragon brood group](../art/black_dragon/brood/renders/Brood_review_group.png)

## At a glance

| | |
|---|---|
| Purpose | Three whelps for the adult's rare summon skill |
| Variants | **Frost** (ice), **Fire**, **Thunder** |
| Base mesh | `Shadow Dragon` by vinish.dev, CC BY 4.0 |
| Geometry | Exact adult-v2 copies; no remodel |
| Per whelp | 89,142 tris / 56,630 verts; 55 deform bones; 9 materials |
| Review dimensions | 3.79 m wingspan × 4.23 m nose-to-tail × 2.14 m tall |
| Scale | Uniform 0.5× source; armature at unit scale, half scale on parent empty |
| Textures | 27 packed PBR maps, 1K–2K, plus 6 optional emission maps on disk |
| Renders | EEVEE, AgX – Medium High Contrast, exposure +0.3 |
| Blend | 82 MB; includes the adult-v2 reference scene |

The brief's 4 m width is read as **wingspan** and 2 m as **height**. Uniform half
scale gives 3.79 m width and 2.14 m height. Exact 2 m height would need about
0.468× (3.55 m wingspan); exact 4 m width would need about 0.527× (2.25 m tall).
The uniform scale keeps the "exactly the adult, only smaller" requirement without
stretching the proportions. The three names are treated as the requested three
powers: frost/ice, fire and thunder.

## What the brood shares with the adult

Each whelp is a separate copy of the adult-v2 mesh and armature with eight clips —
not an instanced/linked duplicate. The silhouette, UVs, weights, rig and
topology are the adult's; no anatomy was changed to make them look young. Only
the texture sets, material values and emissive-strip colours differ.

- **Display scale:** `BroodFrost_DisplayScale_0.5x`,
  `BroodFire_DisplayScale_0.5x` and `BroodThunder_DisplayScale_0.5x` parent each
  armature. The armatures themselves are at scale 1.
- **Collections:** `Black Dragon Brood` contains `Brood_Frost`, `Brood_Fire` and
  `Brood_Thunder`.
- **Rig:** the adult 55-bone FK deform rig, its seven bone collections and its
  weights are retained. `rig_check.py` (game profile) reports **pass** for all
  three; the only warnings are the inherited root-height offset and one sampled
  left/right weight asymmetry.
- **Actions:** eight copies per variant, named `Baby<Element>_Attack`,
  `_Roar`, `_Fly`, `_Walk`, `_Idle`, `_Breath`, `_Takeoff` and `_Land`. The first
  five are the source demo clips; `_Breath` is the 2.2 s / 52.8-frame adult-v2
  Breath derivation, and `_Takeoff` / `_Land` are the 43- / 53-frame flight
  transitions authored by `tools/author_dragon_skill_clips.py`. The named NLA
  tracks are muted and the active action is `Baby<Element>_Idle` at frame 0;
  24 fps, range 0–96. These are still demo clips, **not** a final baby animation
  set.
- **Final animation, IK/control bones, facial controls and a folded-wing idle:**
  not authored here. The source rig has no IK, toe/claw, tongue or separate eye
  bones. The review showcase uses `Attack` for `rend`, `Roar` for `nova`, and
  the `Takeoff` → `Fly` → `Land` sequence for `wingstorm`. The landing settles
  into the existing raised-wing Idle; a folded-wing idle is still absent.

## Elemental treatment

The body keeps the adult's black-obsidian read. The finish is a material pass,
not new elemental geometry:

| Variant | Body / scale highlight | Glow strips and eyes |
|---|---|---|
| Frost | Icy blue/cyan scale and membrane ridges over black | Cyan-white strips; cool eyes |
| Fire | Ember red/orange scale ridges over black; sooty roughness | Orange strips; ember eyes |
| Thunder | Gold/yellow-white lightning flecks over black | Gold-white strips; yellow eyes |

- The base-colour maps start from the **finished adult-v2 obsidian maps** and
  receive a narrow elemental highlight grade. Shadows remain close to black;
  the scale/membrane/plate ridges and horns carry the element hue. Roughness is
  trimmed per variant (Frost slightly smoother, Fire slightly rougher).
- The existing solid **Glow** strips and eyes are recoloured per element. These
  are the main readable "power" effects at game distance.
- **Scale/membrane emission maps are authored but deliberately not wired** into
  the review materials. They are generated from the sculpted normal map's ridge
  mask and kept in the texture folder as optional extras for a stronger VFX pass.
  In the earlier tests, wiring them in coloured the wings too strongly and lost
  the black-dragon read; with them disconnected the group and individual renders
  keep the adult's black body while Frost/Fire/Thunder still read.
- Shared normal maps are reused across variants; scale and membrane base/roughness
  maps differ per variant. Plates, horns and eyes have per-variant base colours.
- **No polys or UVs were rebuilt.** This is a texture/material variation of the
  same source shell.

## Review renders

- Group: [Brood_review_group.png](../art/black_dragon/brood/renders/Brood_review_group.png)
- Frost: [Brood_review_frost.png](../art/black_dragon/brood/renders/Brood_review_frost.png)
- Fire: [Brood_review_fire.png](../art/black_dragon/brood/renders/Brood_review_fire.png)
- Thunder: [Brood_review_thunder.png](../art/black_dragon/brood/renders/Brood_review_thunder.png)
- Texture contact sheet (base vs optional emission):
  [brood_texture_contact_sheet.jpg](../art/black_dragon/brood/renders/brood_texture_contact_sheet.jpg)

The three whelps are arranged as a small triad: Fire in front, Frost back-left and
Thunder back-right. The reviewer should use the individual cameras for
proportion/detail judgments because the front Fire appears larger by perspective
in the group camera.

## QA

Automated checks were run against the final blend:

- **Rig/skin:** `rig_check.py`, game profile → **pass** for Frost, Fire and
  Thunder. 55 bones, 55 deform bones, 0 unweighted vertices, 0 vertices with more
  than four influences, normalized weights. Logs:
  `_dragon_lair/rig_check_brood_Frost.log`,
  `_dragon_lair/rig_check_brood_Fire.log`,
  `_dragon_lair/rig_check_brood_Thunder.log`.
- **Mesh/asset:** `qa_check.py` → `pass: false` because the source shell carries
  the same accepted exceptions as adult v2. Exact results for each of the three:
  - 6,984 zero-area UV faces (mostly on untextured solid-colour material faces)
  - 35 edges with inconsistent winding
  - 19 coplanar overlapping triangle pairs (z-fighting) at the 0.5× review scale
  - 7 non-manifold edges; 0 wire edges; 0 loose vertices
  - 8,790 duplicate vertices; 810 UV islands
  - 95.03% UV overlap; 65.47% of UV samples out of 0–1 (the source maps are
    tiled, not a bake-ready atlas)
  - 6 hidden back-to-back face pairs
  - `floating: []` in this run (the source still has separate hard-surface shells
    such as the tooth, documented in the adult-v2 review)
  - no degenerate faces, zero-length edges or inside-out islands
  - 0 unweighted vertices and 0 vertices over four influences
  - Log: `_dragon_lair/qa_check_brood.log`.
- **Post-animation re-run:** `_runtime/qa_flight_brood.log` reproduces exactly
  these exceptions after the Breath, Takeoff and Land clips were authored; mesh
  data was not modified. Repeated rig checks are **pass** for all three
  (`_runtime/rig_flight_brood_{Frost,Fire,Thunder}.log`).
- **Multi-angle solid QA sheets:** [Frost](../art/black_dragon/brood/renders/qa_frost_solid.png),
  [Fire](../art/black_dragon/brood/renders/qa_fire_solid.png),
  [Thunder](../art/black_dragon/brood/renders/qa_thunder_solid.png).
  These are Workbench front/right/back/left/top/three-quarter sheets.
- **Beauty stills:** the four links above.

The mesh is therefore **not** being presented as a production-clean game asset.
The inherited UV/winding/z-fighting cleanup would be a separate retopology/UV
pass; it was not attempted in order to keep the exact source shape, UVs and rig.
The z-fighting pair count is higher than the adult-v2 log because the 0.5× scale
places more coplanar geometry inside the checker's tolerance.

## Performance note

The three whelps are independent mesh/armature copies: **267,426 triangles and
169,890 vertices in total** when all three spawn, plus the adult. That is heavy
for three simultaneous summons. If all three use the same animation clips and
the spawn cannot be instanced, a later optimization pass should consider a shared
whelp source mesh, LODs, decimation and/or texture atlas/material consolidation.
This is deferred until the look and animation direction are approved.

## Elemental skill showcase

The review map can play the same three-skill set for each whelp without
production combat: `--dragon-skills` cycles the adult and all three whelps, or
`--dragon-skill=<actor>:<skill>` isolates one presentation. The whelp entry is
`Frost`, `Fire` or `Thunder`; the default cycle uses `nova`, `breath` and `rend`
(aliases such as `frost_nova`, `flame_breath`, etc. are accepted by the FX
controller). The explicit override also accepts `wingstorm`, which now plays the
shared `Takeoff` → `Fly` → `Land` sequence.

- **Frost nova** raises a ring of shards and a cyan rune seal, with frost breath
  using the faceted ice style; **Fire nova** grows flame plumes and an orange
  seal; **Thunder nova** adds sky-to-ground ribbon lightning and an electric
  seal, and Thunder breath carries its own lightning arcs.
- Each whelp's spell palette is driven by its elemental origin in
  `scripts/dragon_skill_fx.gd`; the shaders are
  `dragon_skill_breath.gdshader`, `dragon_skill_orb.gdshader`,
  `dragon_skill_mote.gdshader`, `dragon_skill_seal.gdshader` and
  `dragon_skill_slash.gdshader`.
- This is presentation-only: no damage, target selection, cooldown, summon or
  hitbox logic is attached. Performance mode hides the effect root through
  `set_quality`; no new engine lights are created.

Contact sheet: [skill FX showcase](../art/dragon_lair/skill_fx_showcase.png).
Per-skill close-ups: [Frost nova](../art/dragon_lair/ingame_skill_frost_nova.png),
[Fire nova](../art/dragon_lair/ingame_skill_fire_nova.png),
[Thunder nova](../art/dragon_lair/ingame_skill_thunder_nova.png),
[Frost breath](../art/dragon_lair/ingame_skill_frost_breath.png),
[Fire breath](../art/dragon_lair/ingame_skill_fire_breath.png) and
[Thunder breath](../art/dragon_lair/ingame_skill_thunder_breath.png).

## In-game review

The three exported game GLBs are
`assets/models/monsters/black_dragon_brood_frost.glb`,
`..._fire.glb` and `..._thunder.glb` (31.58–31.67 MB each; 89,142 triangles,
eight clips each). They are loaded only by `dragon_lair_review`; the production
`dragon_lair` map still mounts the v1 adult and no whelps. Add
`--dragon-skills` to the review launch to swap the walk loops for the
elemental skill showcase; `--free-camera` remains the normal inspection mode.

- Frost: centre `(-18.5, 0, 5)`, radius 5.5 m, 0.95 m/s, direction +1, start
  angle 0.
- Fire: centre `(18.5, 0, 5)`, radius 5.5 m, 0.90 m/s, direction -1, start angle
  π.
- Thunder: centre `(0, 0, 10)`, radius 5.0 m, 1.05 m/s, direction +1, start
  angle 0.

Each whelp plays `Baby<Element>_Walk` as an in-place loop while the lair script
moves its root around the listed centre. They have no collision body, aggro,
targeting, attack, hitbox, despawn or loot logic. The map opens on a high arena
overview with the v2 adult and all three whelps in frame; it is hidden from the
teleporter and region cycle:

```sh
./run_game.sh --region=dragon_lair_review --free-camera
```

Capture: [ingame_review_v2.png](../art/dragon_lair/ingame_review_v2.png). The
review run logs one `DRAGON_LAIR_WHELP name=... clip=Baby<Element>_Walk` line per
element and `DRAGON_LAIR_BROOD count=3`. No host-GPU frame-rate check has been
made with all four dragons present; the sandbox only has software OpenGL.

## How to review in Blender

1. The imported scene is active in the running Blender session:
   **Elemental Brood Review**. The unsaved live file contains the original
   `Scene`, `Dragon Review` and `Black Dragon v2 Review` scenes unchanged. The
   live file was **not saved**; save a copy if you want to keep it.
2. Switch the 3D viewport to **Rendered** or **Material Preview** to see the packed
   textures and studio lights.
3. The `Black Dragon Brood` collection contains the three meshes, their armatures
   and display-scale empties. The `Brood Review Studio` collection contains the
   floor, backdrop, four area lights and four cameras.
4. `Brood_Group_Camera` is active; `Brood_Frost_Camera`, `Brood_Fire_Camera` and
   `Brood_Thunder_Camera` are the individual review cameras. The render script
   hides the other whelps for individual stills.
5. Active actions are `BabyFrost_Idle`, `BabyFire_Idle` and `BabyThunder_Idle` at
   frame 0. To audition a source demo, pick one of the `Baby<Element>_*` actions
   in the Action Editor; all NLA tracks are muted.

Importing the blend into another file: append only the scene
`Elemental Brood Review` from
`art/black_dragon/brood/BlackDragonBrood.blend`. The blend also retains the adult
v2 scene as a size/shape reference; that scene is not needed for the brood and is
not appended when importing the brood scene.

## Attribution and licence

**Required credit:** **"Shadow Dragon" by vinish.dev
(https://vinish.dev/free-3d-models/), CC BY 4.0**.

Modifications are indicated in
[art/black_dragon/brood/CREDITS.txt](../art/black_dragon/brood/CREDITS.txt):
half-scale whelp copies for the brood, elemental base/roughness/eye/glow
palettes, optional scale/membrane emission maps, and the review studio/cameras.
The brood is a derivative of the adult v2 asset, which is itself a modified
version of the same source.

## Files

- Blend: `art/black_dragon/brood/BlackDragonBrood.blend` (textures packed; adult
  v2 reference scene included)
- Textures: `art/black_dragon/brood/textures/` (+ `manifest.json`; the six
  `*_Emission.png` files are the optional VFX maps)
- Attribution: `art/black_dragon/brood/CREDITS.txt`
- Review stills and QA sheets: `art/black_dragon/brood/renders/`
- Texture preparation: `tools/prepare_black_dragon_brood_textures.py`
- Blend builder: `tools/build_black_dragon_brood.py`
- Skill clip authoring: `tools/author_dragon_skill_clips.py`; log
  `_runtime/author_dragon_skill_clips.log`
- Review render script: `tools/render_black_dragon_brood_review.py`
- Final logs: `_dragon_lair/qa_check_brood.log`,
  `_dragon_lair/rig_check_brood_{Frost,Fire,Thunder}.log`,
  `_dragon_lair/build_brood_final3.log`,
  `_dragon_lair/render_brood_final.log`,
  `_dragon_lair/render_brood_group_final.log`,
  `_dragon_lair/live_brood_check.png`, and the skill-pass QA log
  `_runtime/qa_skill_brood.log`

## Reproduction

With the textures already generated:

1. `python3 tools/prepare_black_dragon_brood_textures.py` regenerates the brood
   maps from the adult-v2 maps and refreshes the labelled texture sheet.
2. Build the review blend:
   `blender -b --factory-startup -P tools/build_black_dragon_brood.py`
3. Render the final stills (64 samples, 1600×900 group / 1600×1200 individuals):
   `blender -b --factory-startup -P tools/render_black_dragon_brood_review.py`
   Add `-- --preview` for quick 16-sample versions or `-- --only group` for one
   shot. The previous session used the local Blender 5.3.0 binary at
   `/snap/blender/7998/blender` with the user config/scripts/resources under
   `_dragon_lair/`.

## Out of scope / next actions after approval

- Final baby animation set (idle, flight, attacks, death/despawn) beyond the
  derived Breath, Takeoff and Land takes and the presentation FX; the
  per-element breath/nova effects are review-only and not wired to combat or
  damage.
- Wiring the optional scale/membrane emission maps more strongly, if requested.
- Production lair integration and the actual **30-minute cooldown /
  once-per-fight** summon skill logic. The review-map placement is implemented;
  the summon/cooldown, hitboxes, collision, aggro, spawn/despawn and combat
  state are not.
- Optimization for three simultaneous whelps; see the performance note.
- Optional production cleanup of the inherited UV/topology exceptions.
- Add baby hitboxes, collision, AI/aggro, spawn/despawn, loot and any boss-phase
  behavior after the models are approved; none of those are in `dragon_lair_review`.
