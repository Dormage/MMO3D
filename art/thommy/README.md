# Thommy — quest NPC and study corner

Thommy is the confused 18-year-old student for the quest where the player helps
him find something he actually likes doing. He is a clever-but-lazy, indecisive
kid: oversized teal hoodie, worn jeans, cream high-tops, round student glasses,
a slouchy mustard beanie and a canvas backpack with a water bottle. He fits the
existing Famnit/Townsfolk look: chibi proportions, one opaque vertex-painted
material, no textures or UVs.

![Thommy and his study corner](thommy_hero.png)

## Deliverables

| File | What it is | Stats |
| --- | --- | --- |
| `assets/models/thommy/thommy.glb` | Thommy, modular hat and backpack, three clips | 13 meshes, 15 nodes, 13,930 tris, 1 material, 3 clips, no UVs/textures |
| `assets/models/thommy/study_table.glb` | Small round wooden table with six colourful books | 4,880 tris, 8 nodes, 1 material |
| `assets/models/thommy/stool.glb` | One stool (the A stool from the corner) | 1,404 tris, 2 nodes, 1 material |
| `assets/models/thommy/study_corner.glb` | Table + books + both stools, already arranged for the hero shot | 6,284 tris, 12 nodes, 8 meshes (stool mesh is shared) |
| `assets/models/thommy/thommy_import.gd` | Optional Godot `EditorScenePostImport` helper for vertex colours | 515 bytes |
| `art/thommy/Thommy.blend` | Clean source scene: character, studio, furniture, clips | Blender 5.3.1; character at rest, clips muted |
| `art/thommy/build.py` | Self-contained generator for every deliverable above | Blender 5.3.1 headless |
| `art/thommy/*.png` | Presentation renders and QA review sheets | see below |

All GLBs use `COLOR_0`, `NORMAL` and `POSITION` only, one material named
`ThommyPaint`, no images, no textures and no skins. The character has no armature:
it uses the same object-level rigid rig as the Famnit/Townsfolk characters.

## Renders

| Image | Purpose |
| --- | --- |
| `thommy_hero.png` | Quest-corner hero: Thommy pondering at the table, 1400×1000, Ponder frame 50 |
| `thommy_preview.png` | Full-body rest-pose preview from his left, showing the backpack, hat and outfit |
| `thommy_face.png` | Face/glasses/beanie close-up |
| `thommy_ponder_test.png` | Ponder frame 50, left hand in pocket, right hand scratching head |
| `thommy_walk_test.png` | CircleWalk frame 45, looking up while pacing |
| `study_corner.png` | Furniture-only beauty render of the table, books and two stools |
| `qa_character_random.png`, `qa_character_wire.png` | Four-view character visual QA sheets |
| `qa_props_random.png`, `qa_props_wire.png` | Four-view furniture visual QA sheets |

The backpack is easiest to see in `thommy_preview.png`, `thommy_ponder_test.png`
and `thommy_walk_test.png`; the hero is shot from his right so the bag sits behind
his shoulder.

## Character spec

- **Height / bounds:** 1.798 m tall; bounds about X −0.338 to 0.328 m,
  Y −0.211 to 0.372 m (backpack included), Z 0.0008 to 1.798 m. Feet sit on
  z = 0.0008 m; origin at the feet.
- **Facing:** authored facing −Y in Blender. After the glTF Y-up conversion the
  character faces +Z. If the quest root uses Godot's usual −Z forward convention,
  rotate the parent that contains both Thommy and his furniture by 180° about Y.
- **Hierarchy:** `Thommy` → `Thommy_Hips` → `Thommy_Pelvis`, `Thommy_Torso`,
  left/right leg chains. `Thommy_Torso` → `Thommy_Head` → `Thommy_Hat`,
  `Thommy_Backpack`, and left/right arm chains.
- **Rig:** object-level; 12 animated nodes (`Thommy`, hips, torso, head, four arm
  segments, four leg segments). Hat, backpack and pelvis are rigid children.
- **Modular pieces:** `Thommy_Hat` and `Thommy_Backpack` are separate objects and
  GLB nodes. Hide them in Blender or set their Godot `visible` to `false` for a
  bare-headed/backpack-free variant; the head has hair beneath the beanie and the
  torso is complete under the bag. The backpack includes the bottle and side
  pouch.
- **Style details:** teal hoodie with kangaroo pocket and drawstrings, cream tee
  collar, worn/faded patches on the jeans at the knees and upper thighs, cream
  canvas high-tops with laces, a gold bracelet on his right wrist, freckles and
  one raised eyebrow. The glasses have no lens geometry; the eyes are visible
  through the frames.

## Animations

Clips are at 30 fps, exported with `Bake All`-style sampling and **all** channels
kept (optimisation disabled). Each clip has 36 channels covering translation,
rotation and scale for all 12 animated nodes, so switching clips cannot leave a
limb in a previous pose.

| Clip | Length | Root motion | Acting |
| --- | --- | --- | --- |
| `Idle` | 120 frames / 4 s | none (in place) | planted, left hand in pocket, small head glance |
| `Ponder` | 180 frames / 6 s | none (in place) | right hand scratches head → taps chin/looks up → returns; left hand stays in pocket |
| `CircleWalk` | 180 frames / 6 s | root moves on a circle of radius 0.46 m centred on the scene origin, four walk cycles, head tilted up, torso leaning back | pacing in a circle while looking at the sky |

`Idle` and `Ponder` start/end in a compatible pose and reset the root, hips and
legs, so they can be blended or cross-faded. `CircleWalk` is intended as a
root-motion loop: the root node's translation/rotation tracks move Thommy around
the circle. For a stationary quest marker, use `Idle` or `Ponder`; for the
"walking in circles looking at the sky" moment, play `CircleWalk` at the spot.

## Furniture

### Table and books (`study_table.glb`)

- Round wooden table, 0.72 m to the tabletop; top radius 0.392 m (0.784 m
  diameter), rim radius 0.410 m. Four splayed tapered legs, apron ring and X
  stretchers. About 0.90 m to the top of the book stack.
- Six books, four stacked and two lying flat: red, blue, gold, green, orange and
  purple. Each has cover boards, a cream page block, a rounded spine, gold spine
  bands and a cream cover label. The top stack book (green) and the two loose
  books have labels; labels on buried stack books are omitted because they are
  covered by the book above.
- The root is `StudyTable`; the wood mesh and all six books are children. Moving
  the root moves the whole set. Hiding a `Book_*` node removes that book.

### Stool (`stool.glb`) and corner (`study_corner.glb`)

- Stool height 0.45 m; seat radius 0.175 m; four splayed legs with footrest and
  apron rings. Root `StudyStool` with child `StudyStool_Wood`.
- The corner contains the table plus two stools, roots `StudyTable`,
  `StudyStool_A` and `StudyStool_B`, already in the hero arrangement relative to a
  Thommy standing at the origin:

  | Piece | Corner position (Blender, m) | Rotation about Z |
  | --- | --- | --- |
  | Table + books | (−0.86, −0.20, 0) | −25° |
  | Stool A | (−1.45, 0.05, 0) | +20° |
  | Stool B | (−1.22, −0.78, 0) | +35° |

  In the converted glTF/Godot Y-up frame, the table is at X −0.86, Z +0.20
  relative to the character's feet. The corner origin is Thommy's feet. Put the
  corner and the character under the same parent/at the same transform to keep
  the layout. The table is on his right, in the direction his Ponder/Idle head
  turn looks.

## Godot integration

1. Copy/import the four GLBs into the project. They are self-contained; no
   external `.bin` or texture files.
2. Vertex colours are in `COLOR_0`, but Godot's scene importer can create the
   `ThommyPaint` material without enabling them as albedo. For each Thommy GLB,
   open the **Import** dock and set **Import Script** to
   `res://assets/models/thommy/thommy_import.gd`, then **Reimport**. This is the
   same pattern as `assets/models/famnit/scholar_import.gd`; it sets
   `vertex_color_use_as_albedo = true` on the imported `StandardMaterial3D`.
   The existing `shaders/townsfolk.gdshader` is an alternative if you prefer the
   project's own vertex-colour material.
3. The character imports as a `Node3D` hierarchy with an `AnimationPlayer`.
   Clip names are `Idle`, `Ponder` and `CircleWalk`. Use
   `AnimationPlayer.get_animation("Ponder")` etc. Because this is an
   object-level rig there is no `Skeleton3D`; the player animates the named
   `Node3D`s directly.
4. For the modular look, find `Thommy_Hat` / `Thommy_Backpack` below the character
   root and toggle `visible`.
5. The furniture GLBs have no animations. `study_table.glb` includes its books;
   `study_corner.glb` is a ready-made dressing set. The feet of both stools and
   the table sit on Z = 0 in Blender, which becomes Y = 0 after the Y-up export.

## Rebuild

The generator is deterministic and self-contained. From the project root:

```bash
/snap/blender/current/blender -b --factory-startup --python-exit-code 1 \
  -P art/thommy/build.py -- --no-render
```

Optional presentation flags (use together or separately):

```bash
# everything: character preview + closeup + Ponder test + CircleWalk test +
# quest hero + furniture-only beauty render
/snap/blender/current/blender -b --factory-startup --python-exit-code 1 \
  -P art/thommy/build.py -- --closeup --test-ponder --test-walk --hero --furniture
```

- `--no-render` — build, export all GLBs, save `Thommy.blend`; renders skipped.
- `--closeup` — `thommy_face.png`.
- `--test-ponder` — `thommy_ponder_test.png`.
- `--test-walk` — `thommy_walk_test.png`.
- `--hero` — `thommy_hero.png` (Ponder frame 50, with the study corner).
- `--furniture` — `study_corner.png` (character hidden).

Rendering is Cycles on CPU (40 samples, AgX view transform) because EEVEE is not
usable in this headless snap. The build writes `thommy.glb` before the studio and
props are added, so the character GLB never contains lights, floor or furniture.
The saved `.blend` is reset to the rest pose, at frame 0, with all NLA clips
muted, so it opens as a clean editable asset.

## QA

Both the mandatory numeric QA and visual review were run on the final assets.
Numeric checks used the skill's `qa_check.py` with the `game` profile and
`--no-uv`:

| Asset | Result | Errors | Warnings | Lowest Z |
| --- | --- | --- | --- | --- |
| Thommy (13 character meshes) | pass | 0 | 23 | 0.0008 |
| `study_table` (wood + 6 books) | pass | 0 | 21 | 0.0003 |
| `stool` (wood) | pass | 0 | 1 | 0.0001 |
| `study_corner` (table + books + 2 stools) | pass | 0 | 23 | 0.0001 |

Character QA command shape:

```bash
/snap/blender/current/blender -b art/thommy/Thommy.blend -P \
  ~/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --objects Thommy_Pelvis Thommy_Torso Thommy_Head Thommy_Hat Thommy_Backpack \
            Thommy_Arm_R_Upper Thommy_Arm_R_Lower Thommy_Arm_L_Upper \
            Thommy_Arm_L_Lower Thommy_Leg_R_Upper Thommy_Leg_R_Lower \
            Thommy_Leg_L_Upper Thommy_Leg_L_Lower \
  --profile game --no-uv
```

Accepted warnings, all non-fatal in the game profile:

- **N-gons** on rounded parts (beanie, glasses, book spines, etc.). They are
  triangulated for delivery. No n-gons are loose or non-manifold.
- **Duplicate vertex groups** (small handle/tube joins) on a few character and
  table parts; they do not create visible cracks.
- **Hidden back-to-back faces** are the nested shells of the shoes, the backpack
  and the book/table contacts. They are intentional overlaps; deleting them is an
  optional draw-call/triangle saving, not a visual fix.
- **One enclosed island** is the backpack's main body, which is intentionally
  inside the strap assembly.
- **No UVs** is deliberate: this is a vertex-painted, texture-free set matching
  the existing Famnit/Townsfolk assets. That is why `--no-uv` is used rather than
  the profile's default UV error.

Visual QA sheets were rendered with the skill's `review_shots.py` (Workbench,
viewed at 512 px per view) and inspected:

- `qa_character_random.png` — front, right, back and three-quarter random-colour
  pass; no detached parts.
- `qa_character_wire.png` — same views over wireframe; topology and joint
  overlaps checked.
- `qa_props_random.png` / `qa_props_wire.png` — front, right, three-quarter and
  top views of the assembled table, books and stools.

## Notes and limitations

- Object-level rig: each limb segment is a separate rigid object rather than a
  skinned armature. This matches the game's existing Townsfolk/Famnit style and
  keeps the GLB a simple node hierarchy. If a later quest needs blend shapes,
  IK/FK controls or a skinned mesh, that would be a separate rigging pass.
- The face is vertex-painted geometry with a static confused expression; there
  are no facial shape keys.
- The hat, backpack, books and clothes are rigid meshes; no cloth simulation.
- The character has one opaque material. There are no transparency, normal or
  emission maps.
- The CircleWalk clip is authored with root motion; decide in Godot whether the
  AnimationPlayer drives the root node or whether the root track is used to move
  the quest actor. Idle and Ponder are safe in-place loops.
- The table top is small and the two loose books sit near its rim. Increase the
  table radius or move those two books inward in `build.py` if you want more
  margin.

## Credits

Built from scratch for this quest with a headless Blender 5.3.1 generator
(`art/thommy/build.py`), reusing the vertex-colour and object-rig conventions of
the project's existing Famnit/Townsfolk characters. No external meshes, textures
or images were used.
