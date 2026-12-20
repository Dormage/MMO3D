# Sawmill Yard — Skinny & Fat Woodcutters

**Status:** standalone asset set, delivered 20 December 2026. These models are **not wired into the game**: no spawns, NPCs, AI, collision, navigation, server, city, player or scene code were added or edited. No reference to the new `assets/models/sawmill/*.glb` paths exists in `scripts/`, `scenes/` or `data/`.

The requested outcome was an open sawmill yard with a simple timber shed in the background, one skinny and one fat woodcutter working the log, decorative raw logs in the back, wood chips, a heap of offcut leftovers, and the cut logs in front. The selected delivery was the **assembled yard plus reusable parts**, with **animation on the sawmill mechanism only**; both workers remain in static working poses.

![Sawmill yard, three-quarter hero view](../art/sawmill/review/sawmill_yard_left.png)

This is a preview-only composition of the delivered yard GLB. It is not a game scene.

## 1. Asset inventory

| Key | Deliverable | Type | Main purpose |
|---|---|---|---|
| `sawmill` | [`sawmill.glb`](../assets/models/sawmill/sawmill.glb) · [`sawmill.blend`](../art/sawmill/sawmill.blend) | Animated multi-part structure | Open timber sawmill shed, saw table, rail carriage and rotating blade/flywheel; no ground base |
| `woodcutter_skinny` | [`woodcutter_skinny.glb`](../assets/models/sawmill/woodcutter_skinny.glb) · [`woodcutter_skinny.blend`](../art/sawmill/woodcutter_skinny.blend) | Static posed character | Tall, thin woodcutter in plaid, suspenders and flat cap |
| `woodcutter_fat` | [`woodcutter_fat.glb`](../assets/models/sawmill/woodcutter_fat.glb) · [`woodcutter_fat.blend`](../art/sawmill/woodcutter_fat.blend) | Static posed character | Short, heavyset woodcutter in plaid, apron and handlebar moustache |
| `sawmill_logs_raw` | [`sawmill_logs_raw.glb`](../assets/models/sawmill/sawmill_logs_raw.glb) · [`sawmill_logs_raw.blend`](../art/sawmill/sawmill_logs_raw.blend) | Static prop | Five decorative bark-on logs, stacked on two timber skids |
| `sawmill_logs_cut` | [`sawmill_logs_cut.glb`](../assets/models/sawmill/sawmill_logs_cut.glb) · [`sawmill_logs_cut.blend`](../art/sawmill/sawmill_logs_cut.blend) | Static prop | Seven sawn timbers and two short round offcuts on skids |
| `sawmill_wood_chips` | [`sawmill_wood_chips.glb`](../assets/models/sawmill/sawmill_wood_chips.glb) · [`sawmill_wood_chips.blend`](../art/sawmill/sawmill_wood_chips.blend) | Static prop | Soft-edged sawdust/soil patch with 51 individual irregular wood flakes |
| `sawmill_leftovers` | [`sawmill_leftovers.glb`](../assets/models/sawmill/sawmill_leftovers.glb) · [`sawmill_leftovers.blend`](../art/sawmill/sawmill_leftovers.blend) | Static prop | Compact heap of bark-sided slabs, a short log offcut and a loose board |
| `sawmill_yard` | [`sawmill_yard.glb`](../assets/models/sawmill/sawmill_yard.glb) · [`sawmill_yard.blend`](../art/sawmill/sawmill_yard.blend) | Assembled animated set | Complete preview yard: sawmill, both workers, raw logs, cut logs, leftovers, loose chips and earth base |

All assets are in [`assets/models/sawmill/`](../assets/models/sawmill/); source `.blend` files, textures and previews are in [`art/sawmill/`](../art/sawmill/). The yard uses the same sawmill, worker, raw-log, cut-log and leftover geometry as the standalone keys, plus a yard-specific loose-chip scatter. The standalone `sawmill_wood_chips` prop additionally has a raised sawdust/soil patch; the yard carries its flakes directly on the base.

## 2. Sawmill structure

![Sawmill, front view](../art/sawmill/review/sawmill_front.png)

The mill is an open-front, open-sided timber shed with a raised plank floor, four timber posts on pale stone footings, wall boards and girts on the back and half-height sides, diagonal knee braces, a two-slope shingled roof and a simple ridge. The front is left open so the saw table and mechanism can be read from both the front and the yard angles.

Inside and around the shed:

- a heavy saw table on four legs, with a wide front board, back board, side aprons, lower shelf and axially aligned rails;
- static rails, end stops, a bearing pillow block and a raised floor;
- the moving **carriage**: deck frame, crossbeams, wheel blocks, flanged wheels, upright log dogs and the large bark-on log being sawn;
- the moving **rotor**: a toothed steel blade on an arbor with hub, spokes and a cast flywheel behind it;
- short billets tucked under the table shelf;
- a banded barrel, two slatted crates of different sizes, and a long wooden cant hook leaning on the front-left post;
- low field stones around the footing line.

There are no hanging axes or sacks in the final set. The standalone sawmill has no ground slab; the table legs and footings reach z = 0. The front of the mill faces Blender **−Y** / Godot **+Z**. In the yard, the sawmill root sits at z = 0.137 on the earth base.

**Technical:** 3 mesh shells (`sawmill shell`, `sawmill rotor shell`, `sawmill carriage shell`), 3,464 vertices / 6,128 triangles, 9 materials, 10 embedded images. Bounds are **5.720 × 4.360 × 3.680 m** (X × Y × Z). Origin is at ground level on the mill centreline (x = 0, z = 0); the shed extends toward +Y and the open front is at −Y. The GLB root is an Empty named `sawmill` with three mesh children. One animation clip named `Mechanism`. No skins or armatures.

## 3. The two woodcutters

![Skinny woodcutter, front view](../art/sawmill/review/woodcutter_skinny_front.png)

![Fat woodcutter, front view](../art/sawmill/review/woodcutter_fat_front.png)

Both are original stylized chibi characters in the project's established proportions: large heads, compact torsos, short legs, oversized noses and hands, and simple, readable faces. They are statically posed, unrigged, and built for the same working tableau.

- **`woodcutter_skinny`** — tall and narrow (1.967 m). He wears an olive flat cap, a red plaid shirt with rolled sleeves, dark suspenders, blue work trousers and scuffed leather boots. His face is long and angular with a prominent nose, heavy brows and a determined expression. He stands on the left in the yard, facing the log.
- **`woodcutter_fat`** — shorter and heavier-set (1.862 m), with a broad belly and round jowls. He is clean-shaven with a large ginger handlebar moustache, and wears a blue plaid shirt, dark leather apron, blue trousers and heavy boots. He stands on the right in the yard, facing the log.

Both have bare forearms and compact gripping hands reaching forward to the log; each is a single **`<key> shell`** mesh. They face Blender **−Y** / Godot **+Z** in their standalone files, with the origin between the feet at z = 0. For the yard they are rotated to face the log. Neither has a rig, skin weights, shape keys or animation; their working poses are static, as selected.

| Asset | Dimensions (m) | Verts | Tris | Materials | Images | Normal-mapped |
|---|---:|---:|---:|---:|---:|---:|
| `woodcutter_skinny` | 0.772 × 0.876 × 1.967 | 7,697 | 15,130 | 15 | 10 | 5 |
| `woodcutter_fat` | 1.116 × 0.934 × 1.862 | 7,548 | 14,836 | 11 | 10 | 5 |

The shared `Sawmill_Skin` texture was deliberately softened (lower colour variation and normal strength) so the faces read as smooth painted chibi skin rather than coarse pores at close range.

## 4. Logs, chips and leftovers

![Raw log stack](../art/sawmill/review/sawmill_logs_raw_left.png)

**Raw logs (`sawmill_logs_raw`).** Five decorative bark-on logs on two square timber skids: three in the bottom row and two nestled in the valley above. The end caps show cut end-grain discs proud of the bark. The three bottom logs start at slightly staggered x positions, which keeps the overlapping bark end caps from sharing a plane. The prop is 2.328 × 1.350 × 0.855 m, 586 vertices / 1,104 triangles, three materials (pine, bark, cut end-grain), six embedded images. Its origin is on the ground.

![Cut log stack](../art/sawmill/review/sawmill_logs_cut_left.png)

**Cut logs (`sawmill_logs_cut`).** Seven rectangular sawn timbers in a 4-3-2 stack on two skids, with two short round log offcuts laid in front. End grain is modelled as proud cut caps. The prop is 2.210 × 1.955 × 0.600 m, 436 vertices / 732 triangles, three materials and six embedded images. One skid sits fully enclosed inside the stacked timber volume; it is a hidden support, not a floating part.

![Wood-chip pile](../art/sawmill/review/sawmill_wood_chips_left.png)

**Wood chips (`sawmill_wood_chips`).** A low, irregular sawdust-topped/soil-sided patch (1.233 × 0.991 m) carrying 51 individual irregular, tilted wood flakes. Flake positions are rejected against bounding circles so no two flakes overlap, and each flake is slightly embedded into the pad; this eliminates coplanar chip-on-chip faces while keeping every chip touching the patch. 652 vertices / 1,096 triangles, five materials and eight embedded images.

![Leftover offcut heap](../art/sawmill/review/sawmill_leftovers_left.png)

**Leftovers (`sawmill_leftovers`).** A compact offcut heap of three bark-sided slabs at different angles, a short round log offcut, and a thin board thrown across the top. 1.249 × 0.921 × 0.404 m, 150 vertices / 264 triangles, three materials and six embedded images. The heap is intentionally compact and dark-edged so it reads as waste material, separate from the neat cut-log stack.

## 5. Assembled yard

![Assembled yard, front view](../art/sawmill/review/sawmill_yard_front.png)

The yard sits on a rounded rectangular earth plinth with a dark soil-sided edge. Its finished footprint is **9.200 × 7.600 m**; the slab is 0.14 m thick, with small pale field stones around the perimeter and a few larger "button" stones on top. The sawmill is at the back-centre, both cutters stand at the log ends, raw logs are back-left, cut logs are front-centre, the leftover heap is front-right, and loose chips are scattered in two clusters. The layout by object:

- sawmill root at `(0, 0, 0.137)`; no root rotation;
- skinny cutter at `(-1.80, -0.20, 0.137)`, facing the log;
- fat cutter at `(1.84, -0.20, 0.137)`, facing the log;
- raw log stack at `(-3.02, 1.88, 0.137)`, yawed 12°;
- cut log stack at `(0.05, -2.36, 0.137)`;
- leftover heap at `(3.30, -1.22, 0.137)`, yawed −20°;
- chips clustered on the open base to the left of the mill and in front of the saw table.

The base top is z = 0.14 m; most yard contents are placed at z = 0.137 m so they bed 3 mm into the top rather than sitting on a coplanar plane. Loose chips are scattered on the actual base-top height with a small per-chip embed. The yard's 10 mesh objects total **21,493 vertices / 40,978 triangles**, 29 materials, 26 embedded images, one animation clip and no skeletons. The GLB root is an Empty named `sawmill_yard`, with a nested `sawmill` Empty plus the base, chip, log, leftover and worker mesh children. Its origin is at the bottom of the base, front facing Blender −Y.

## 6. Mechanism animation

The sawmill mechanism is a single baked clip named **`Mechanism`** in both `sawmill.glb` and `sawmill_yard.glb`:

- **Length:** 2.0 seconds, Blender frames 0–60 at 30 fps, sampled at 30 fps.
- **Channels:** one object slot/GLTF channel for the rotor (`rotation`) and one for the carriage (`translation`); two tracks total.
- **Rotor:** the blade/arbor/flywheel shell turns **720° about its local Y axis** over the 2 s (2π rad/s), with linear interpolation. The final orientation equals the first.
- **Carriage:** the carriage shell translates **+0.20 m along local X** from its rest position, reaching the maximum at frame 30 (1.0 s) and returning to zero at frame 60, with Bezier interpolation. Endpoints match, so the clip loops without a pop.
- **Workers:** no channels; they remain in their static gripping poses for the entire clip. This follows the selected "sawmill mechanism only" scope.
- **No root motion:** the clip moves only the carriage and rotor children. The sawmill root and yard root stay fixed.

glTF does not store a loop flag. The Godot `AnimationPlayer` reads the clip with `loop=0` by default; enable linear looping on the `Mechanism` animation if the mechanism should cycle continuously. The carriage motion feeds the log along its length past the fixed blade plane; the blade and flywheel are the rotating shell. This is a baked visual mechanism, not a cutting simulation.

## 7. Materials and textures

The family uses the **`Sawmill_`** material prefix throughout. Textures are generated deterministically by [`tools/generate_sawmill_textures.py`](../tools/generate_sawmill_textures.py): **14 PBR sets**, each with a 512 px or 1024 px sRGB albedo and a Non-Color OpenGL/glTF tangent-space normal map. The 28 PNGs plus a reference sheet are in [`art/sawmill/textures/`](../art/sawmill/textures/).

The 14 sets are: `skin`, `hair_brown`, `hair_ginger`, `flannel_red`, `flannel_blue`, `pants`, `leather`, `canvas`, `wood`, `bark`, `cutwood`, `roof`, `sawdust` and `ground`. Flat-colour materials supply steel, iron, dark iron, brass, rust, rubber, eyes, ink, mouth, ear interiors, teeth, olive cap, cap band, suspenders, stone, grass, soot, buckle, engine green, charcoal and soil details.

All albedo images are tagged sRGB; all normal maps are tagged Non-Color and use the OpenGL/glTF tangent convention. UVs are the repeated box-projection UVs used by the tileable material approach, not a unique bake atlas. Every GLB embeds its images (no external image URIs), carries tangents, uses opaque materials and has no extensions.

![Procedural texture reference sheet](../art/sawmill/textures/texture_sheet.png)

## 8. Technical data and verified load results

All glTF assets are in metres at uniform scale 1.0, with no negative scales and no armatures or skins. The characters and the standalone sawmill face Blender −Y / Godot +Z. The yard front is also −Y. The `sawmill` root is an Empty named `sawmill`; the yard root is an Empty named `sawmill_yard` with the nested `sawmill` Empty.

| Asset | Dimensions X × Y × Z (m) | Verts | Tris | Materials | Embedded images | Normal-mapped materials | Skins | Clips |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sawmill` | 5.720 × 4.360 × 3.680 | 3,464 | 6,128 | 9 | 10 | 5 | 0 | 1 |
| `woodcutter_skinny` | 0.772 × 0.876 × 1.967 | 7,697 | 15,130 | 15 | 10 | 5 | 0 | 0 |
| `woodcutter_fat` | 1.116 × 0.934 × 1.862 | 7,548 | 14,836 | 11 | 10 | 5 | 0 | 0 |
| `sawmill_logs_raw` | 2.328 × 1.350 × 0.855 | 586 | 1,104 | 3 | 6 | 3 | 0 | 0 |
| `sawmill_logs_cut` | 2.210 × 1.955 × 0.600 | 436 | 732 | 3 | 6 | 3 | 0 | 0 |
| `sawmill_wood_chips` | 1.233 × 0.991 × 0.038 | 652 | 1,096 | 5 | 8 | 4 | 0 | 0 |
| `sawmill_leftovers` | 1.249 × 0.921 × 0.404 | 150 | 264 | 3 | 6 | 3 | 0 | 0 |
| `sawmill_yard` | 9.200 × 7.600 × 3.817 | 21,493 | 40,978 | 29 | 26 | 13 | 0 | 1 |

Dimensions include the yard base and all object bounds; the sawmill's 3.680 m height is its roof ridge, and the yard's 3.817 m height includes the 0.14 m base. The sawmill and yard GLBs each contain **one** animation clip, `Mechanism`; the other six contain none. No GLB contains a skeleton or animation targeting a worker.

**GLB sizes:**

| Asset | Bytes |
|---|---:|
| `sawmill.glb` | 4,459,408 |
| `woodcutter_skinny.glb` | 8,673,880 |
| `woodcutter_fat.glb` | 8,613,144 |
| `sawmill_logs_raw.glb` | 2,532,388 |
| `sawmill_logs_cut.glb` | 2,523,484 |
| `sawmill_wood_chips.glb` | 3,513,720 |
| `sawmill_leftovers.glb` | 2,483,580 |
| `sawmill_yard.glb` | 19,845,524 |

**Headless Godot raw-load check** (Godot 4.7.2, using `scripts/glb_util.gd` and `instantiate_raw`, so no import-cache sidecars were needed):

- all eight GLBs parse and instantiate; zero failures;
- `sawmill` has 3 `MeshInstance3D` nodes, 9 materials, 0 skeletons, one `AnimationPlayer` with one clip `Mechanism` (2.0 s, 2 tracks); the clip paths are `sawmill/sawmill carriage shell` and `sawmill/sawmill rotor shell`;
- `sawmill_yard` has 10 `MeshInstance3D` nodes, 29 materials, 0 skeletons, one `AnimationPlayer` with the same `Mechanism` clip (2.0 s, 2 tracks); its clip paths are `sawmill_yard/sawmill/sawmill carriage shell` and `sawmill_yard/sawmill/sawmill rotor shell`;
- the other six assets have 0 animation players, 0 clips and 0 skeletons;
- mesh counts and per-mesh material counts match the table above; the Godot AABBs match the Blender dimensions in the table (Godot's Y/Z axes are the glTF Y-up representation);
- **zero `.glb.import` sidecars** were created under `assets/models/sawmill/`;
- no file in `scripts/`, `scenes/` or `data/` references the new GLB paths. The pre-existing procedural town system in `scripts/sawmill.gd` (used by `scripts/town_furniture.gd`) is unrelated, remains untouched, and builds its meshes in code.

## 9. QA results

All eight assets pass the mandatory **game-profile** mesh QA gate against their saved `.blend` files at the default 1 mm z-fight tolerance. Final random-colour, wireframe and material review sheets were generated with `review_shots.py` for every asset and reviewed visually for detached parts, silhouette, topology and material assignment.

| Asset | QA result | Errors | Z-fighting | Floating | Enclosed | Remaining accepted warnings |
|---|---|---|---:|---:|---:|---:|---|
| `sawmill` | **pass** | 0 | 0 | 0 | 0 | UV overlap; duplicate verts 1; hidden back-to-back 58 + 6 cross-object |
| `woodcutter_skinny` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~84.22%; duplicate verts 2 |
| `woodcutter_fat` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~98.49%; duplicate verts 3; hidden back-to-back 88 |
| `sawmill_logs_raw` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~100% |
| `sawmill_logs_cut` | **pass** | 0 | 0 | 0 | 1 hidden support skid | UV overlap ~100%; hidden back-to-back 16; enclosed 1 |
| `sawmill_wood_chips` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~100% |
| `sawmill_leftovers` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~92.26% |
| `sawmill_yard` | **pass** | 0 | 0 | 0 | 0 | UV overlap; duplicate verts 1–3; hidden back-to-back 88 + 58 + 16 + 6 |

No QA errors remain. The accepted warnings are inherent to the construction style:

- **UV overlap** is expected from repeated per-material box projection on intersecting primitives. These are tileable materials, not a one-off UV atlas; anyone baking them to a unique atlas should re-unwrap first.
- **Duplicate vertices** occur because separate closed primitives are not welded after assembly.
- **Hidden back-to-back faces** are internal faces where separate closed parts intersect or sit against each other. They are not visible; the assets were kept as multi-piece geometry rather than destructively booleaned. This keeps the source and the reusable parts easy to edit.
- **Enclosed support skid** in `sawmill_logs_cut` is intentional: one timber skid is completely inside the stacked timber volume. It is a hidden support, not stray geometry.

No floating/detached parts, inverted islands, inconsistent normals, non-manifold edges, open boundaries, degenerate faces, unapplied scales or negative scales were found. The final visual QA review confirmed the silhouettes and the intended material assignment; the random-colour sheets showed separate objects cleanly, and the wireframe sheets confirmed the low-poly, closed-primitive construction.

**Review sheets:** [`art/sawmill/review/qa/`](../art/sawmill/review/qa/). For each key there are `<key>_random.png`, `<key>_wire.png` and `<key>_material.png` 2×2 sheets (front, right, back, three-quarter), with per-view PNGs alongside.

## 10. Preview renders

Final EEVEE preview renders are in [`art/sawmill/review/`](../art/sawmill/review/):

- **Yard:** `sawmill_yard_left.png` (hero three-quarter), `sawmill_yard_front.png`, `sawmill_yard_right.png`
- **Sawmill:** `sawmill_front.png`, `sawmill_left.png`, `sawmill_right.png`
- **Characters:** `woodcutter_skinny_front.png`, `woodcutter_skinny_face.png`, `woodcutter_skinny_threequarter.png`; `woodcutter_fat_front.png`, `woodcutter_fat_face.png`, `woodcutter_fat_threequarter.png`
- **Props:** `sawmill_logs_raw_front/left.png`, `sawmill_logs_cut_front/left.png`, `sawmill_wood_chips_front/left.png`, `sawmill_leftovers_front/left.png`
- **Visual QA:** `art/sawmill/review/qa/<key>_random.png`, `_wire.png`, `_material.png`

The render helpers open the delivered `.blend`, create a temporary ground/world/lighting setup, disable EEVEE ray tracing for headless stability, and write PNGs. They are preview-only and change nothing in the GLBs. The renders illustrate the assets; they are not scenes added to the game.

![Sawmill yard, front view](../art/sawmill/review/sawmill_yard_front.png)

![Skinny character close-up](../art/sawmill/review/woodcutter_skinny_face.png)

![Fat character close-up](../art/sawmill/review/woodcutter_fat_face.png)

## 11. Rebuild commands

Run from the repository root. The texture step is deterministic; each Blender command builds one asset per process, saves its `.blend` under `art/sawmill/`, and exports its GLB under `assets/models/sawmill/`.

```bash
python3 tools/generate_sawmill_textures.py

B=/snap/blender/7998/blender

# Animated mill and assembled yard
$B -b --factory-startup --python-exit-code 1 -P tools/build_sawmill.py -- sawmill
$B -b --factory-startup --python-exit-code 1 -P tools/build_sawmill.py -- sawmill_yard

# Static characters
$B -b --factory-startup --python-exit-code 1 -P tools/sawmill_people.py -- woodcutter_skinny
$B -b --factory-startup --python-exit-code 1 -P tools/sawmill_people.py -- woodcutter_fat

# Reusable props
$B -b --factory-startup --python-exit-code 1 -P tools/build_sawmill.py -- sawmill_logs_raw
$B -b --factory-startup --python-exit-code 1 -P tools/build_sawmill.py -- sawmill_logs_cut
$B -b --factory-startup --python-exit-code 1 -P tools/build_sawmill.py -- sawmill_wood_chips
$B -b --factory-startup --python-exit-code 1 -P tools/build_sawmill.py -- sawmill_leftovers
```

The yard builder uses the current builder functions directly, so rebuild it after any change to the sawmill, characters or props. Because the texture-image cache is process-local, build only one asset per Blender process. The QA gate can be re-run with:

```bash
$B -b art/sawmill/<key>.blend \
  -P /home/dormage/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --profile game
```

## 12. Boundaries

This delivery is a self-contained visual asset family. It adds:

- no game scene, spawn, NPC, AI, collision, navigation, interaction or server behavior;
- no changes to the prior explorer-camp or climber assets, or to `scripts/`, `scenes/` or `data/`;
- no rig, skin weights, shape keys or worker animation;
- no cutting simulation, particle effects, destruction or LODs.

The two characters are static poses; the only authored motion is the baked `Mechanism` clip. The yard and all previews are contained in the asset directories listed above and are ready to be placed manually by a level designer if wanted.
