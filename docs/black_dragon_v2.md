# Black Dragon v2 — review asset

**Status:** review-only. The production boss map still loads the v1 dragon
(`assets/models/monsters/black_dragon.glb`); `black_dragon_v2.glb` and the three
whelps are loaded only by the separate `dragon_lair_review` map. That map uses
the enlarged ~70 m lair with its safe vestibule. This revision is also in the
user's running Blender instance as the scene **Black Dragon v2 Review**.

![Black Dragon v2, full body](../art/black_dragon/v2/renders/BD2_review_full.png)

## At a glance

| | |
|---|---|
| Base mesh | `Shadow Dragon` by vinish.dev, CC BY 4.0 |
| Triangles / vertices | 89,142 / 56,630 |
| Armature | 55 deform bones, 7 named bone collections |
| Materials | 9 (5 textured, 4 solid-colour/emissive) |
| Textures | 13 packed PBR maps, 1K–2K |
| Review dimensions | ~21.2 m long × 19.0 m wingspan × 10.7 m tall |
| Natural (1×) height | 4.274 m |
| Render look | EEVEE, AgX, AgX – Medium High Contrast, exposure +0.3 |

The review scale is 2.5× the source model. It is carried by a parent empty,
`BD2_DisplayScale_2.5x`, so the rig itself is at unit scale:
`BD2_DisplayScale_2.5x` → `Black Dragon v2 Rig` → `Black Dragon v2`.

## What changed from v1

- Replaced the earlier blockout with the CC BY 4.0 **Shadow Dragon** base, which
  is a genuinely four-legged, winged western dragon.
- Removed the source exporter helper `Icosphere`.
- Upscaled the source colour and normal maps 4× with Real-ESRGAN and rebuilt every
  material as a PBR set (base colour, normal, roughness, tuned emission).
- Remapped scales, plates, horns and membrane to an obsidian / blue-violet
  palette while keeping the source scale and membrane patterns.
- Set per-material UV tiling density: Scales 0.30, Plates 0.25, Horn 0.30,
  Membrane 0.70. The eye UV density is unchanged.
- Named the asset and rig, added 7 bone collections, prefixed the source demo
  actions `BD2_`, and removed the loose helper. The 55-bone source rig and all
  its weights are kept.
- Added a self-contained review studio (emissive gradient backdrop, lit floor,
  four area lights, full-body and head cameras) and the parent display-scale empty.
- Added attribution/provenance metadata and packed the final textures into the blend.

No visible geometry was remodeled. The topology is the source asset's apart from
the helper deletion; the source UV islands are density-rescaled per material.

## Rig

- **55 deform bones.** One root (`Root`) → `Hips` → `Spine` → `Chest` → neck →
  `Head` → `Jaw`; `Fore_*` and `Hind_*` legs; the full `Wing_Arm*`, `Wing_Fore*`,
  `Wing_Hand*`, `Wing_Finger*` chains; and `Tail1..7`.
- **Bone collections:** `BD2_Root` (1), `BD2_Body` (3), `BD2_Head` (6),
  `BD2_Forelegs` (8), `BD2_Hindlegs` (8), `BD2_Wings` (22), `BD2_Tail` (7).
- **Skinning:** every vertex is weighted, with at most four influences and
  normalized weights. `rig_check.py` (game profile) reports **pass**; the only
  warnings are a ~5 mm root-height offset inherited from the source and one
  sampled left/right weight asymmetry.
- **Constraints:** none. This is a plain FK deform rig.
- **Not present:** IK controls, toes/claw controls, tongue, separate eye bones,
  facial controls. The source rig has no such bones.

### Demo and skill actions

Eight clips are present. The first five come from the source asset; `BD2_Breath`,
`BD2_Takeoff` and `BD2_Land` are local derivations authored for the skill pass.
They are preview/demo material, not the final boss animation set. They live in
the Action Editor and on (muted) NLA tracks; the active action is `BD2_Idle` at
frame 0. Scene fps is 24, and the review scene range is 0–96.

| Action | Frame range |
|---|---|
| `BD2_Idle` | 0–96.0 |
| `BD2_Walk` | 0–38.4 |
| `BD2_Roar` | 0–62.4 |
| `BD2_Attack` | 0–33.6 |
| `BD2_Fly` | 0–28.8 |
| `BD2_Breath` | 0–52.8 |
| `BD2_Takeoff` | 0–43.0 |
| `BD2_Land` | 0–53.0 |

`BD2_Breath` is a 2.2 s (52.8 frame at 24 fps) derivation of `BD2_Attack` made by
`tools/author_dragon_skill_clips.py`: the attack is time-stretched, the jaw is
held open from 0.08 to 0.24 of the take and released over 0.73–0.91. It is the
animation behind the review-map adult `breath` skill.

`BD2_Takeoff` (43 frames / 1.792 s) and `BD2_Land` (53 frames / 2.208 s) are also
local, built by `tools/author_dragon_skill_clips.py` from the Idle and Fly poses.
Takeoff starts on Idle frame 0, spreads and beats the wings, and lifts the Root
bone from ground level to the Fly-loop altitude. Land starts on Fly frame 0,
flaps while lowering the Root bone, touches down and settles into the existing
raised-wing Idle. `BD2_Fly` itself was not edited. Both transitions key every
bone rotation, so they are deterministic across the source clips' slightly
different channel coverage.

The showcase uses `Attack` for `rend`, `Roar` for `cataclysm`/`nova`, and the
`Takeoff` → `Fly` → `Land` sequence for `wingstorm`; the elemental VFX layer
lives in `scripts/dragon_skill_fx.gd` and the `--dragon-skills` review mode. See
[the lair skill notes](dragon_lair.md#dragon-skill-showcase-review-map).

To inspect one clip, pick it in the Action Editor. All NLA tracks are muted;
unmute one only if you want to audition it through the NLA.

> **Design note / open pose question.** The imported `Idle` and `Walk` poses keep
> the wings raised; the original reference described a folded bat-wing idle.
> A folded-wing pose is not authored yet. It is a pose/animation task rather than
> a texture/rig blocker, and can be done on this rig. The base is also a leaner,
> longer-necked western dragon than the earlier heavy-chested concept; a bulk-up
> proportion pass was not part of this revision.

## Textures and materials

The source GLB shipped 256–512 px maps and no roughness maps. The final set:

| Map set | Size | Source / treatment |
|---|---:|---|
| `BD2_Scales_*` | 2048 | 4× Real-ESRGAN colour + normal; obsidian/blue-violet ramp; authored roughness |
| `BD2_Membrane_*` | 2048 | 4× Real-ESRGAN; dark violet membrane; authored roughness |
| `BD2_Plates_*` | 1024 | 4× Real-ESRGAN; dark plate ramp; authored roughness |
| `BD2_Horn_*` | 1024 | 4× Real-ESRGAN; dark horn ramp; authored roughness |
| `BD2_Eye_BaseColor` | 1024 | 4× Real-ESRGAN; contrast adjustment; emission at low strength |
| Claw, Tooth, Tongue | solid colour | source colours, no image maps |
| `BD2_Glow` | solid emissive | violet emission tuned down for the review look |

- **Roughness** is authored from the remapped base luminance and normal-map
  curvature (plus wrap-safe noise); the source had no roughness maps. There is
  no metallic map; these materials are non-metal.
- **UVs are deliberately tiled.** The scale, plate, horn and membrane textures
  repeat across the source UVs, so UV overlap is expected and this set is not a
  bake-ready atlas. For a future bake/export, re-tile or atlas the UVs.
- **Seams:** the upscale uses wrap padding for tileable maps; inherent source
  seams remain in the horn column and are documented in
  `art/black_dragon/v2/textures/manifest.json`.
- **Packed:** all final textures are packed into `BlackDragon_v2.blend`; the
  loose PNGs remain in `art/black_dragon/v2/textures/` for editing.
- **Attribution / licensing:** see [CREDITS.txt](../art/black_dragon/v2/CREDITS.txt).
  Required credit: **“Shadow Dragon” by vinish.dev (https://vinish.dev/free-3d-models/), CC BY 4.0**.
  The modifications above must be indicated when redistributing.

## QA

Automated checks were run against the final blend:

- **Rig/skin:** `rig_check.py`, game profile → **pass**. 55 bones, all vertices
  weighted, ≤ 4 influences, normalized.
- **Mesh/asset:** `qa_check.py` logs are in `_dragon_lair/qa_v2_game.log` (game
  profile) and `_dragon_lair/qa_v2_render.log` (render profile). The source
  geometry has a number of known, accepted source-level exceptions:
  - **Floating island:** one 56-vertex tooth inside the open mouth. Teeth, eyes
    and similar hard-surface pieces are separate source islands; it is not a
    stray body part.
  - **Z-fighting:** three tiny coplanar overlapping plate/scale triangle pairs
    (around jaw, belly plates and tail). Not visible in the review renders; a
    later game-cleanup pass can offset or remove them.
  - **Zero-area UV faces:** `qa_check.py` samples 6,984 such faces; nearly all
    are on untextured solid-colour faces (Claw, Tooth, Tongue, Glow), plus small
    subsets of Scales/Horn. They have no effect on the textured look.
  - **Winding / non-manifold:** 35 inconsistent-winding edges and 7 non-manifold
    edges come from the layered source shells. No visible artifact in the solid
    or beauty renders; left untouched to avoid disrupting the source rig.
  - **UV overlap ≈95%**, 65% of UV samples outside 0–1: expected for tiled maps,
    not a bake-ready layout.
  - **8,790 duplicate vertices:** hard-edge/UV-seam splits from the glTF source;
    not merged, to preserve split normals and UVs.
- **Post-animation re-run:** the same gate on the saved blend
  (`_runtime/qa_skill_adult.log`) reproduced exactly these mesh exceptions; no
  geometry or rig data changed when the Breath, Takeoff and Land clips were
  authored. A repeated rig check (`_runtime/rig_skill_adult.log`) is **pass**
  with the same two inherited warnings.
- **Multi-angle QA review sheet:** [qa_solid.png](../art/black_dragon/v2/renders/qa_solid.png).
- **Beauty stills:** [full body](../art/black_dragon/v2/renders/BD2_review_full.png),
  [head and neck](../art/black_dragon/v2/renders/BD2_review_head.png).

The review asset is therefore **not** being presented as a final game-ready
export. The source topology exceptions above should be cleaned before the game
integration pass if a higher QA gate is required.

## How to review

1. In the running Blender window, the active scene is already
   `Black Dragon v2 Review`. Switch the 3D viewport to **Rendered** (or Material
   Preview) to see the packed textures and studio lighting.
2. The `Black Dragon v2` collection contains the mesh, rig and
   `BD2_DisplayScale_2.5x` empty. The `BD2 Review Studio` collection contains the
   floor, backdrop, four area lights and the two cameras.
3. `BD2_Review_Camera` is the full-body beauty camera; `BD2_Review_Head_Camera`
   is the 85 mm head close-up. Both are in the review scene.
4. The active action is `BD2_Idle` at frame 0. To view a source demo, pick it in
   the Action Editor (all NLA tracks are muted).
5. To inspect the deformation rig, select `Black Dragon v2 Rig` and enter Pose
   Mode. The bone collections are those listed above.

The running Blender file was **not saved**. The new scene was appended into the
unsaved session; save a copy if you want to keep it. The previous `Dragon Review`
scene (v1) and the original `Scene` were preserved.

## Out of scope / next actions after approval

- Final boss animation set (the user asked to defer this until the model and rig
  are reviewed). The five source clips remain demos; the local `BD2_Breath`,
  `BD2_Takeoff`, `BD2_Land` and the skill FX showcase are presentation material,
  not a combat animation set.
- Adding IK/control bones, toes, tongue/eye bones or facial rigging, if wanted.
- Folded-wing reference idle / heavier proportion pass, if wanted.
- Production game integration: replace `assets/models/monsters/black_dragon.glb`,
  rebuild the lair, update screenshots/docs and rerun Godot graphical tests only
  after approval. The shipped `dragon_lair` map currently remains on v1.
- Review integration is in place: `assets/models/monsters/black_dragon_v2.glb`
  is exported and the separate `dragon_lair_review` map loads it at 2.5x. By
  default it starts on `BD2_Idle`, then patrols a 9 m circle at 0.9 m/s on
  `BD2_Walk`, with no aggro, collision body or attack state. The same map mounts
  the three walking whelps; see [the brood review](../art/dragon_lair/ingame_review_v2.png)
  and `docs/black_dragon_brood.md`. Run
  `./run_game.sh --region=dragon_lair_review --free-camera`. Adding
  `--dragon-skills` (or one `--dragon-skill=adult:<skill>`) swaps the walking
  inspection for the presentation-only skill showcase; it is still not combat.
  This does not promote the model to the production boss map.

## Files

- Blend: `art/black_dragon/v2/BlackDragon_v2.blend` (textures packed)
- Textures: `art/black_dragon/v2/textures/` (plus `manifest.json`)
- Source GLB and original maps: `art/black_dragon/v2/source/`
- Attribution: `art/black_dragon/v2/CREDITS.txt`
- Renders: `art/black_dragon/v2/renders/` (final stills + QA solid sheet)
- Game export: `assets/models/monsters/black_dragon_v2.glb` (89,142 tris; 8
  `BD2_*` clips; 31,703,040 bytes / 30,960 KB; armature root carries the 2.5x
  review scale).
- Review map: `scenes/region_dragon_lair_review.tscn`, registered as
  `dragon_lair_review` in `data/regions.json`.
- Build script: `tools/build_black_dragon_v2.py`
- Skill clip authoring: `tools/author_dragon_skill_clips.py` (shares
  `tools/dragon_skill_clips.py`); log `_runtime/author_dragon_skill_clips.log`
- Texture preparation: `tools/prepare_black_dragon_v2_textures.py`
- Review render script: `tools/render_black_dragon_v2_review.py`
- QA/rig logs: `_dragon_lair/` (`qa_v2_game.log`, `qa_v2_render.log`,
  `rig_check_v2.log`); flight-pass mesh QA `_runtime/qa_flight_adult.log`; the
  exported seam check is described in the
  [lair skill notes](dragon_lair.md#dragon-skill-showcase-review-map)
- The source upscaler used for provenance: `_dragon_lair/upscale_textures.py`

## Reproduction

The final textures in `art/black_dragon/v2/textures/` are already generated and
packed. The working pipeline was:

1. Import the source GLB, remove the helper, and build the review blend:
   `blender -b --factory-startup -P tools/build_black_dragon_v2.py`
2. Rebuild the 4× maps (the Real-ESRGAN ONNX model is in
   `_dragon_lair/models/realesrgan-x4.onnx`; the upscaled intermediate maps are in
   `_dragon_lair/shadow_dragon/extracted/`):
   `python3 _dragon_lair/upscale_textures.py scales scales_normal membrane membrane_normal plate plate_normal horn horn_normal eyeViolet`
3. Remap colours and author roughness:
   `python3 tools/prepare_black_dragon_v2_textures.py`
4. Render the two stills:
   `blender -b --factory-startup -P tools/render_black_dragon_v2_review.py`
