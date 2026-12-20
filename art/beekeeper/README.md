# Beekeeper Jernej and the painted bee yard

A new beekeeper based on **Dr. Jernej Vičilč**: long dark hair, black rectangular
glasses, a thick moustache, a pointed goatee and sideburns, dressed for work in a
white smock with gold piping, a brown tool belt and pouch, leather gloves and
strapped boots. A wide cream hat, gold band and open-front white veil sit over
the familiar face. He holds a honey frame in his right hand and a lit smoker in
his left.

Beside him are three classic colorful European (Slovenian AŽ-style) painted
beehive stacks, each with its own colony of six stylized bees. Everything uses
the existing Famnit/Townsfolk chibi look: one opaque vertex-painted material, no
textures, no UVs, and rigid object-level parts rather than an armature.

![Beekeeper Jernej and the three painted hive stacks](beekeeper_hero.png)

## Deliverables

| File | What it is | Stats |
| --- | --- | --- |
| `assets/models/beekeeper/beekeeper_jernej.glb` | Beekeeper Jernej, with separate head, honey frame and smoker nodes | 4 meshes, 5 nodes, 18,972 tris, 1 material, 2 clips |
| `assets/models/beekeeper/beehive_stack.glb` | The red A stack with its six-bee family, at the origin | 2 meshes, 3 nodes, 12,762 tris, 1 material |
| `assets/models/beekeeper/beehive_trio.glb` | All three stacks and families, arranged in a row | 6 meshes, 10 nodes, 38,286 tris, 1 material |
| `assets/models/beekeeper/beeyard.glb` | Hero arrangement: beekeeper + the three families | 10 meshes, 16 nodes, 57,258 tris, 1 material, 2 clips |
| `assets/models/beekeeper/beekeeper_import.gd` | Optional Godot `EditorScenePostImport` helper for vertex colours | 536 bytes |
| `art/beekeeper/Beekeeper.blend` | Source scene: character, hives, studio, hero camera, muted clips | Blender 5.3.1; rest pose, frame 0 |
| `art/beekeeper/build.py` | Self-contained generator for every deliverable above | Blender 5.3.1 headless |
| `art/beekeeper/*.png` | Presentation renders and QA review sheets | see below |

The new character is separate from the existing `assets/models/famnit/jernej.glb`;
that file, the game scripts, scenes, rosters and spawns were not changed.

All GLBs use `COLOR_0`, `NORMAL` and `POSITION` only, one material named
`BeekeeperPaint`, no images, no textures and no skins. The beekeeper has no
armature: like the Famnit/Townsfolk characters, it is a node hierarchy of rigid
parts.

## Renders

| Image | Purpose |
| --- | --- |
| `beekeeper_hero.png` | 1600×1050 hero: the beeyard, with `Inspect` at frame 90 |
| `beekeeper_preview.png` | 900×1100 full-body rest-pose preview from his left |
| `beekeeper_face.png` | 900×900 face, glasses, moustache, goatee, hat and veil close-up |
| `beekeeper_inspect.png` | 900×1100 full-body `Inspect` at frame 90 |
| `beehive_trio.png` | 1300×950 beauty render of the three hives and their bee families alone |
| `qa_beekeeper_random.png`, `qa_beekeeper_wire.png` | Four-view beekeeper visual QA sheets (1024×1024) |
| `qa_hives_random.png`, `qa_hives_wire.png` | Four-view hive/family visual QA sheets (1024×1024) |

The hero is shot from the front-right, with Jernej on the left and the three
stacks stepping back into a shallow arc on his right. The frame, the raised
smoker, the veil and the three painted fronts are all readable in that shot.

## Character spec

- **Height / bounds:** 1.842 m tall; bounds about X −0.547 to 0.613 m,
  Y −0.467 to 0.340 m (frame and smoker included), Z 0.000 to 1.842 m. Origin at
  the feet, feet on Z = 0.
- **Facing:** authored facing −Y in Blender. After the glTF Y-up conversion the
  character faces +Z. If the quest root uses Godot's usual −Z forward convention,
  rotate the parent that contains the character and hives by 180° about Y.
- **Hierarchy:** `BeekeeperJernej` → `BeekeeperJernej_Body`,
  `BeekeeperJernej_Head`, `BeekeeperJernej_HoneyFrame`,
  `BeekeeperJernej_Smoker`. The Head pivot is at the neck; the frame and smoker
  pivots are at the hands. The Body mesh contains the legs, smock, arms, belt,
  pouch, gloves and boots; the Head mesh contains the face, hair, glasses, facial
  hair, hat and veil.
- **Rig:** object-level. Four animated nodes (`BeekeeperJernej`, head, frame,
  smoker); the body is rigid. No `Skeleton3D` and no skinning.
- **Style details:** long dark wavy hair, rectangular black glasses, thick
  moustache, pointed goatee and sideburns; a cream-white smock with gold piping
  at the collar, cuffs and hem; brown leather belt with a gold oval buckle and a
  side pouch; tan leather gloves; brown strapped boots with gold diamond
  buckles. The hat has a wide brim, a rounded crown and a thin gold band; the
  white veil hangs from the brim with a geometric net grid, open at the front so
  the face stays visible.
- **Props:** the honey frame has a wooden rim, corner knobs and a raised
  honeycomb/comb-cell pattern with one bee on it. The smoker has a steel
  canister with brass bands, a conical spout, a side grip, a brown bellows behind
  it and a small pale puff of smoke above the spout.

## Animations

Clips are at 30 fps, exported by sampling and with animation optimisation
disabled. Each clip has 12 channels covering translation, rotation and scale for
all four animated nodes, so switching clips cannot leave the head, frame or
smoker in a previous pose.

| Clip | Length | Root motion | Acting |
| --- | --- | --- | --- |
| `Idle` | 120 frames / 4 s | none; root stays in place | subtle breathing via root scale; small head drift and gentle frame/smoker sway |
| `Inspect` | 180 frames / 6 s | none; root stays in place | head turns and nods toward the honey frame while the frame lifts/tilts toward him; breathing and a little smoker motion |

Both clips start and end in the compatible rest/holding pose, so they can be
blended or cross-faded. `Inspect` is not an attack or interaction loop; it is an
idle variation for looking over the comb. The hero and `beekeeper_inspect.png`
show `Inspect` at frame 90. The `.blend` opens at frame 0 in the rest pose with
both NLA tracks muted; the GLB contains both clips.

## Hives and bee families

Each family root (`BeeFamily_A`, `BeeFamily_B`, `BeeFamily_C`) has two children:
a painted hive stack mesh and one bee-family mesh.

- **Dimensions:** each stack is a three-box AŽ-style tower, 0.42 m wide and
  0.48 m deep at the boxes, with 0.27 m tall boxes. The stand top is at 0.30 m,
  the eave at 1.11 m and the ridge at 1.355 m; the stack is about 1.39 m tall
  including the roof details. The stand, landing board, roof overhang and bee
  cloud make the family bounds about X ±0.286 m, Y −0.54 to 0.312 m, Z 0 to
  1.39 m.
- **Structure:** four continuous corner posts, three painted boxes with raised
  front panels and gold borders, rails/ledges at the box seams, a four-legged
  stand with crossbars, a dark entrance in the bottom box, a wooden rim and a
  landing board, a gabled roof with battens and fascia, a ridge rod, a sun gable
  decoration, and a pale diamond on each side of each box.
- **Paint:** folk motifs in six-colour palettes: hearts, flowers and suns, each
  with a small highlight and dots. The surrounds, side diamonds, roof, battens,
  stand and entrance use the family's complementary wood/paint colours.
- **Bees:** six per family, one `BeeFamily_x_Bees` mesh; yellow/gold-and-black
  striped bodies, dark heads, white wings, antennae and legs. They are static,
  deliberately hover around the painted boxes and are not skinned. Hide or
  replace that node if you want a hive without bees.

| Family | Body | Front panels | Roof | Front motifs, bottom → top |
| --- | --- | --- | --- | --- |
| A | red `#b43a2e` | cream `#f3e3c2` | green `#3d6848` | flower, heart, sun |
| B | blue `#2f4f8a` | warm cream `#f4df9f` | teal `#2e5c63` | sun, flower, heart |
| C | honey gold `#c08b2f` | pale green `#d4e5d8` | terracotta `#8e3b31` | heart, sun, flower |

In `beehive_trio.glb` the family roots sit at X −0.68, 0 and +0.68 m, root
`BeehiveTrio` at the origin. `beehive_stack.glb` is the A stack with its bees at
the origin, root `BeeFamily_A`.

## Beeyard layout

`beeyard.glb` is a pre-arranged hero set piece. Root `Beeyard` has children
`BeekeeperJernej` and `BeehiveTrio`. Positions below are Blender coordinates; for
the Y-up glTF/Godot frame use (X, Z, −Y). The roots sit at ground level.

| Piece | Blender position | Z rotation |
| --- | --- | --- |
| `BeekeeperJernej` | (−1.65, 0.10, 0) | +5° |
| `BeeFamily_A` | (−0.35, 0.40, 0) | +4° |
| `BeeFamily_B` | (0.37, 0.60, 0) | 0° |
| `BeeFamily_C` | (1.09, 0.40, 0) | −4° |

The A/C hives turn slightly inward to make the shallow arc; the beekeeper is
turned 5° toward the bees. The whole set-piece bounds are about X −2.172 to
1.397 m, Y −0.406 to 0.912 m, Z 0 to 1.842 m. The hero camera and studio are in
`art/beekeeper/Beekeeper.blend`, not in the GLB. For a gameplay placement, the
separate `beekeeper_jernej.glb` and `beehive_trio.glb` are easier to move and
rearrange; use `beeyard.glb` when you want the authored composition.

## Godot integration

1. Copy the four GLBs and `beekeeper_import.gd` into the project. They are
   self-contained; there are no external `.bin` files or textures.
2. Vertex colours are stored in `COLOR_0`, but the scene importer can create the
   `BeekeeperPaint` material without enabling them as albedo. For each GLB, open
   the **Import** dock, set **Import Script** to
   `res://assets/models/beekeeper/beekeeper_import.gd`, and reimport. This is
   the same pattern as `assets/models/famnit/scholar_import.gd`: it sets
   `vertex_color_use_as_albedo = true` on the imported `StandardMaterial3D`.
   The project's `shaders/townsfolk.gdshader` is an alternative if you prefer
   its vertex-colour material.
3. `beekeeper_jernej.glb` and `beeyard.glb` import with an `AnimationPlayer` and
   clips named `Idle` and `Inspect`. Use `AnimationPlayer.get_animation("Idle")`
   or play them by name. Because the rig is object-level, there is no
   `Skeleton3D`; the player animates the named `Node3D`s directly.
4. For the beekeeper alone, find the root `BeekeeperJernej`. Its children
   `..._HoneyFrame` and `..._Smoker` can be hidden independently. The head/hat/
   veil are one mesh, so removing just the hat or veil is an edit, not a toggle.
5. The hives and bees are static. `BeeFamily_x_Bees` can be hidden to show only
   the painted stack; the hive and bees are separate meshes under each family
   root. There is no per-bee node hierarchy in these files.
6. The beekeeper is authored facing −Y in Blender, which becomes +Z after the
   glTF conversion. If the game's forward is −Z, rotate the parent 180° about Y.

## Rebuild

The generator is deterministic. From the project root:

```bash
/snap/blender/current/blender -b --factory-startup --python-exit-code 1 \
  -P art/beekeeper/build.py -- --no-render
```

- `--no-render` — build all meshes, export the four GLBs, save
  `art/beekeeper/Beekeeper.blend`; renders are skipped.
- With no flags — additionally render `beekeeper_preview.png`,
  `beekeeper_face.png`, `beekeeper_inspect.png`, `beehive_trio.png` and
  `beekeeper_hero.png`.

Rendering is Cycles on CPU (32–40 samples, AgX view transform) because EEVEE is
not usable in this headless snap. The saved `.blend` is the final staged hero
scene, reset to frame 0, with all NLA tracks muted. GLB exports are
selection-scoped, so they contain only the asset geometry and, for the beekeeper,
the two clips: no lights, floor or backdrop. The beekeeper GLB is written before
the studio is added; `beehive_stack.glb` and `beehive_trio.glb` are written before
the hero staging; `beeyard.glb` is written from the staged set.

## QA

Numeric QA and visual review were run on the final assets. Numeric checks used
`qa_check.py` with the `game` profile and `--no-uv`:

| Asset | Result | Errors | Warnings | Lowest Z |
| --- | --- | --- | --- | --- |
| Beekeeper (4 meshes) | pass | 0 | 9 | 0.0 |
| Three hives (3 meshes) | pass | 0 | 9 | 0.0 |
| Three bee-family meshes | pass | 0 | 4 | 0.3326 |
| All 10 meshes together | pass | 0 | 21 | 0.0 |

Beekeeper QA command shape:

```bash
/snap/blender/current/blender -b art/beekeeper/Beekeeper.blend -P \
  ~/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --objects BeekeeperJernej_Body BeekeeperJernej_Head \
            BeekeeperJernej_HoneyFrame BeekeeperJernej_Smoker \
  --profile game --no-uv
```

The hives were checked separately on `BeeFamily_A_Hive`, `BeeFamily_B_Hive` and
`BeeFamily_C_Hive`; the bees on the matching `_Bees` meshes; and the combined
check included all ten meshes. No errors remained after the final z-fight,
landing-board and float fixes.

Accepted warnings, all non-fatal in the game profile:

- **N-gons** on rounded forms (84 on Body, 336 on Head, 24 on each of Frame and
  Smoker; 126 per hive; 60 per bee family). The GLBs are triangulated for
  delivery. No n-gons are loose or non-manifold.
- **Duplicate vertices** on Head (235), HoneyFrame (8) and each hive (8). They
  are overlapping construction pieces rather than visible cracks; no loose
  vertices were reported.
- **Hidden back-to-back faces** at nested shells and contacts: beekeeper Head
  (24 pairs), HoneyFrame (8), Smoker (32); hives (56 pairs each). They are
  intentional overlaps and are only an optional triangle/draw-call saving.
- **Bee family ground warning:** the bee-only check's lowest point is
  Z = 0.3326 m because the bees hover. The combined check returns to Z = 0.0.
- **No UVs** is deliberate: this is a vertex-painted, texture-free set matching
  the Famnit/Townsfolk assets, so `--no-uv` is used.

Visual QA sheets were rendered with `review_shots.py` (Workbench, front, right,
back and three-quarter views at 512 px per view) and inspected:

- `qa_beekeeper_random.png` / `qa_beekeeper_wire.png` — no detached parts; the
  cheeks, elbows, pouch, hat roll, veil bars and smoke puff are all purposeful
  overlapping pieces. The hands grip the frame and smoker; the veil surrounds
  the head without covering the face.
- `qa_hives_random.png` / `qa_hives_wire.png` — no detached hive structure or
  missing panels; the floating islands are the bees, which are meant to hover.
  The bee-family meshes pass their own check.

## Notes and limitations

- Object-level rig: the beekeeper's body is one rigid mesh, with separate head,
  frame and smoker nodes. This matches the existing Famnit/Townsfolk style and
  keeps the GLB a simple hierarchy. A skinned rig, IK/FK, facial shape keys or
  per-bee wing animation would be a separate pass.
- The veil is opaque folded fabric with a geometric net grid, not an
  alpha-textured transparent net. The front stays open so Dr. Jernej's face and
  glasses remain readable.
- The bees are static, hover in the authored positions and are grouped per
  family. They are not individually named nodes.
- The smoker's brown bellows is modeled as stacked plates/ribs behind the
  canister; read it together with the cone, side grip and smoke puff.
- The hero staging, camera, warm studio lights, floor and backdrop are in the
  `.blend`; the GLBs contain only the asset geometry and, for the beekeeper,
  the two clips.
- The beeyard stage is art-directed for the hero shot. For gameplay or
  different camera angles, use the separate beekeeper and trio files and place
  them yourself.

## Credits

Built from scratch for this task with a headless Blender 5.3.1 generator
(`art/beekeeper/build.py`), reusing the vertex-colour, chibi proportion and
object-rig conventions of the project's existing Famnit/Townsfolk characters.
No external meshes, textures or images were used.
