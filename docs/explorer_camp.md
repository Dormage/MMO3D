# Stefan "Croc" Hartley — Young Field Naturalist & Explorer Camp

**Status:** standalone asset set, delivered 19 December 2026. These models are **not wired into the game**: no spawns, roster/species entries, AI, combat, collision, navigation, server, city, player or scene code were added or edited.

![All five explorer-camp assets arranged together for a preview](../art/explorer_camp/review/camp_overview.png)

The overview render is a preview-only composition of the five GLBs. It is not a game scene.

## 1. Intent and identity

The brief was a younger, Steve-Irwin-like explorer and animal lover who studies the animals around a field camp. The set is designed to communicate that story through what is visible in the models, not through game integration:

- **Stefan "Croc" Hartley** — the field naturalist himself. *Stefan* is a close-but-different first name, *Croc* nods to the public "Crocodile Hunter" nickname, and *Hartley* is an original surname. The initials, spelling and character are not Steve Irwin. He is an **original stylized design in the project's chibi proportions**, not a likeness of Steve Irwin and not an Australia Zoo asset.
- **Field tent** — his base of operations and study shelter.
- **Supply, specimen and tools crates** — the practical evidence that a study camp has been set up: food and stores, temporary live-observation jars, field glasses, an illustrated journal, tools, rope and equipment.
- **Animal-lover framing** — the specimen jars are temporary observation vessels rather than trophies; a live tree frog is perched on the specimen crate; the illustrated journal records a specimen being released after sketching. The set is meant to read as catch-and-release field study.

Nothing here is a game system. If the set is later used in the game, these are static props and a static posed character that a level designer would place manually.

## 2. Asset inventory

| Key | Deliverable | Type | Main purpose |
|---|---|---|---|
| `stefan_hartley` | [`stefan_hartley.glb`](../assets/models/explorer_camp/stefan_hartley.glb) · [`stefan_hartley.blend`](../art/explorer_camp/stefan_hartley.blend) | Static posed character | Young field naturalist with rope and magnifying glass |
| `camp_tent` | [`camp_tent.glb`](../assets/models/explorer_camp/camp_tent.glb) · [`camp_tent.blend`](../art/explorer_camp/camp_tent.blend) | Static environment prop | Wall tent, banner and equipped field-study interior |
| `camp_crate_supply` | [`camp_crate_supply.glb`](../assets/models/explorer_camp/camp_crate_supply.glb) · [`camp_crate_supply.blend`](../art/explorer_camp/camp_crate_supply.blend) | Static prop | Closed camp stores crate |
| `camp_crate_specimens` | [`camp_crate_specimens.glb`](../assets/models/explorer_camp/camp_crate_specimens.glb) · [`camp_crate_specimens.blend`](../art/explorer_camp/camp_crate_specimens.blend) | Static prop | Open field-study crate with observation jars, frog, glasses and journal |
| `camp_crate_tools` | [`camp_crate_tools.glb`](../assets/models/explorer_camp/camp_crate_tools.glb) · [`camp_crate_tools.blend`](../art/explorer_camp/camp_crate_tools.blend) | Static prop | Smaller closed tools/equipment crate |

All five are in [`assets/models/explorer_camp/`](../assets/models/explorer_camp/). Source `.blend` files, texture source PNGs and previews are in [`art/explorer_camp/`](../art/explorer_camp/).

## 3. Stefan "Croc" Hartley

![Stefan "Croc" Hartley, hero view](../art/explorer_camp/review/stefan_preview_hero.png)

![Stefan face and equipment detail](../art/explorer_camp/review/stefan_preview_face.png)

**Character read:** a young, friendly field naturalist in a khaki short-sleeve shirt, cargo shorts, belt and pouch, socks and sturdy lace-up field boots. He has a soft freckled face, green eyes and an original, wavy, close-fitting cap of short hair; the chibi proportions follow the project's existing townsfolk style.

**Requested equipment:**

- **Rope** — a coiled rope at his left hip, built as a continuous spiral with a leather belt keeper and brass stud. The rope texture is a real packed albedo + normal map, not a flat colour.
- **Magnifying glass** — a brass-rimmed, glass-lensed, wooden-handled magnifier with a brass ferrule and end cap, held in his right hand. The lens uses the shared translucent `Hartley_Glass` material.

**Other detail:** the green enamel crocodile-head badge on his chest, shirt placket and buttons, chest pocket, stitched belt, hip pouch, boot laces, rolled cuffs, freckles, eyebrows, smile line, ear interiors and the woven/khaki material breakup. There is no headgear: the face and hair are visible for readability.

**Technical:** 12,223 vertices / 23,882 triangles, 18 materials, 14 embedded images. One mesh object, `stefan_hartley shell`; no skins, armature or animations. Dimensions are **0.849 × 0.694 × 1.850 m** including the raised magnifier and rope. The character faces Blender **−Y** (Godot **+Z**).

The simplified shoulder line, childlike proportions and large expressive eyes are deliberate stylization. He is intended to read as a *younger* naturalist, not as a realistic adult.

## 4. The field tent

![Camp tent, hero view](../art/explorer_camp/review/camp_tent_hero.png)

![Tent interior, with cot, table and lantern](../art/explorer_camp/review/camp_tent_inside.png)

**Purpose:** the camp's shelter and study base. It is also the place where the study theme is stated permanently: a canvas banner over the door reads **HARTLEY** on the upper line and **FIELD STUDIES** below it, with a green crocodile-head emblem.

**Construction:** a wall tent with a sagging canvas body and roof, dark canvas skirt, front gables, a 1.10 × 1.55 m open doorway, rolled-back canvas door flaps with rope ties, canvas seams, a wooden eave-post/purlin frame, front and rear A-frames, ridge pole, **eight guy lines with wooden pegs**, and a raised banner tied to the front gable. The canvas weave is present in both albedo and normal maps.

**Interior:**

- wooden campaign cot on four legs, canvas bed, woven pillow and a dark bedroll held by leather straps;
- wooden campaign table on four splayed legs;
- brass/glass hurricane lantern with an emissive core and a connected brass handle;
- glass specimen jar with a brass lid and paper band;
- a **closed leather field journal** with a "FIELD NOTES" cover label, page block, spine, leather strap, brass buckle and brass corner protectors;
- a loose camp map labelled **HARTLEY CAMP**, with a hand-drawn trail and brass pin;
- a wooden pencil.

The open illustrated journal spread is **not** duplicated here: it belongs to the specimen crate. This tent desk uses the separate closed journal and map instead.

**Technical:** 5,682 vertices / 8,165 triangles, 12 materials, 14 embedded images, one `camp_tent shell` mesh. No skins or animations. The full footprint including guy ropes and pegs is **5.332 × 5.732 × 2.386 m**; the canvas body itself is about 2.8 × 3.6 m with a 2.30 m ridge. The door faces Blender **−Y** (Godot **+Z**). The lantern is the only emissive material and uses the glTF `KHR_materials_emissive_strength` extension.

![Tent desk detail](../art/explorer_camp/review/camp_tent_desk.png)

## 5. Supply crate

![Supply crate, hero view](../art/explorer_camp/review/camp_crate_supply_hero.png)

**Purpose:** a closed stores crate for food, dry goods and camp consumables — the ordinary logistics of a camp that has been occupied for a while.

**Construction:** 0.82 × 0.60 m slatted wooden body on two skids; recessed horizontal planks between corner posts; overhanging lid with two top battens; brass corner protectors, brass latches at the front, brass hinges at the back and brass studs along the posts; rope carry handles threaded through brass grommets at both ends; stencilled **SUPPLIES** and **HARTLEY** text; a small green crocodile stamp. The body is hollow in silhouette but closed by its lid, so no interior is modelled.

**Technical:** 3,432 vertices / 4,728 triangles, 5 materials, 4 embedded images. Overall dimensions including the rope handles are **0.8937 × 0.680 × 0.5475 m**. One `camp_crate_supply shell` mesh; no skins or animations.

## 6. Specimen crate

![Specimen crate, contents visible from above](../art/explorer_camp/review/camp_crate_specimens_top.png)

**Purpose:** this is the crate that most directly tells the "studying the animals around" story. It is the one open crate in the set, so its contents can be read from above and from the front.

**Construction:** an open-topped 0.78 × 0.58 m slatted crate with three wide-spaced slats per side, corner posts, a raised top rim, skids, rope carry handles, brass studs and stencilled **SPECIMENS** / **HARTLEY** text. The **SPECIMENS** stencil sits on the top front slat; the open rim gives the frog a perch.

**Contents:**

- a straw bed with loose straw stalks;
- three **temporary observation jars** with brass-rimmed glass lids and brass base rings. The glass jars are intentionally open to view from above, and each has a paper label: **LEAF**, **BEETLE**, **TADPOLE**. Inside are, respectively, a leafy cutting with stem, a bronze ground beetle on a twig with visible legs, and a tadpole alongside a waterweed stem and leaf;
- a **live green tree frog** perched on the front rim, with golden eyes, dark pupils, nostrils, folded limbs and broad climbing pads;
- compact **field glasses** lying on the straw, with dark rubber barrels, brass objective/eyepiece rings, glass lenses, a bridge and a brass focusing wheel;
- an **open illustrated field journal** with a leather cover, an illustrated spread and a pencil;
- the **unique NotebookPage** texture, used only by this crate.

**Narrative note:** the journal spread includes a green tree-frog study, a camp map and the annotation **"Specimen 04 — released after sketch"**. The live frog and temporary jars are deliberately framed as observational, catch-and-release fieldwork.

**Technical:** 7,554 vertices / 12,079 triangles, 14 materials, 11 embedded images. Overall dimensions including the frog, handles and journal are **0.8938 × 0.6769 × 0.444 m** (the crate rim is 0.365 m). One `camp_crate_specimens shell` mesh; no skins or animations.

![Specimen crate, three-quarter hero](../art/explorer_camp/review/camp_crate_specimens_hero.png)

## 7. Tools crate

![Tools crate, hero view](../art/explorer_camp/review/camp_crate_tools_hero.png)

**Purpose:** a smaller, tougher crate for hand tools, spare stakes, repair kit and survey/field equipment. The leather handles and heavier hardware distinguish it from the rope-handled supply crate.

**Construction:** 0.64 × 0.48 m slatted wooden body on two skids; overhanging lid with two battens; brass corner protectors, latches, back hinges and studs; **leather carry handles** with brass rivets at both ends; stencilled **TOOLS** and **HARTLEY** text; small green crocodile stamp.

**Technical:** 2,912 vertices / 4,052 triangles, 5 materials, 4 embedded images. Overall dimensions including the leather handles are **0.7514 × 0.560 × 0.443 m**. One `camp_crate_tools shell` mesh; no skins or animations.

## 8. Texture and material set

All textures are procedurally generated by [`tools/generate_explorer_textures.py`](../tools/generate_explorer_textures.py). They are deterministic and are packed into the GLBs. The 24 PNGs in [`art/explorer_camp/textures/`](../art/explorer_camp/textures/) consist of:

- **11 PBR albedo/normal pairs (22 files):** Banner, Canvas, CanvasDark, FrogSkin, Hair, Khaki, Leather, Paper, Rope, Skin, Wood.
- **One unique illustrated page:** `notebook_spread.png`, mapped through `Hartley_NotebookPage` with custom UVs.
- **One reference sheet:** `texture_sheet.png` (not packed into the GLBs).

Albedo images are sRGB; normal maps are Non-Color and use the **OpenGL/glTF tangent convention**. The normal maps are packed as real tangent-space normal textures with per-material normal strength. Most UVs are projected per material with per-material tile scale; the notebook page is the only custom-laid-out UV surface.

The **`Hartley_`** material prefix is used throughout. Materials combine the texture sets with a small flat-colour palette for small props and character details: brass, enamel green, ink, rubber, glass, paper, straw, eye/frog colours, hair/light, mouth, skin flush and freckles. `Hartley_Glass` is blended at 0.30 alpha; the tent's `Hartley_LanternGlow` is an emissive material with strength 3.0. All materials are exported double-sided.

Texture reference sheet:

![Procedural texture reference sheet](../art/explorer_camp/textures/texture_sheet.png)

## 9. Technical data and verified load results

All five GLBs are **static, single-shell assets** in metres at scale 1.0, with the root at ground level (z = 0 in Blender) and the front facing Blender **−Y** / Godot **+Z**. Every GLB embeds its textures (no external image URIs), carries tangents, and has **zero skins and zero animations**. The `stefan_hartley`, `camp_crate_supply` and `camp_crate_tools` GLBs use four or more material primitives; each still has only one mesh node.

| Asset | Dimensions X × Y × Z (m) | Verts | Tris | Materials | Embedded images | Normal-mapped materials | Skins | Animations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `stefan_hartley` | 0.849 × 0.694 × 1.850 | 12,223 | 23,882 | 18 | 14 | 7 | 0 | 0 |
| `camp_tent` | 5.332 × 5.732 × 2.386 | 5,682 | 8,165 | 12 | 14 | 7 | 0 | 0 |
| `camp_crate_supply` | 0.894 × 0.680 × 0.548 | 3,432 | 4,728 | 5 | 4 | 2 | 0 | 0 |
| `camp_crate_specimens` | 0.894 × 0.677 × 0.444 | 7,554 | 12,079 | 14 | 11 | 5 | 0 | 0 |
| `camp_crate_tools` | 0.751 × 0.560 × 0.443 | 2,912 | 4,052 | 5 | 4 | 2 | 0 | 0 |

Tent dimensions include the guy ropes and pegs; crate dimensions include handles, frog or pencil where applicable. Character dimensions include the raised magnifier and rope.

**GLB files:**

| Asset | GLB size |
|---|---:|
| `stefan_hartley.glb` | 7,008,708 bytes |
| `camp_tent.glb` | 6,225,024 bytes |
| `camp_crate_supply.glb` | 1,560,820 bytes |
| `camp_crate_specimens.glb` | 3,523,696 bytes |
| `camp_crate_tools.glb` | 1,845,956 bytes |

**Headless Godot raw-load check** (v4.7.2, using `scripts/glb_util.gd` and `instantiate_raw`, so no import-cache sidecars are required):

- every GLB resolves to one `Node3D` with one `MeshInstance3D` named `<key> shell`;
- surface/material counts match the table above;
- `players=0` and `skeletons=0` for all five;
- zero `.glb.import` sidecars were created under `assets/models/explorer_camp/`;
- no file in `scripts/`, `scenes/` or `data/` references these assets.

The verified Godot AABBs cover the same dimensions reported in the table. The tent's emissive lantern uses `KHR_materials_emissive_strength`; it is the only extension used by the set.

## 10. QA results

All five assets passed the mandatory game-profile mesh QA gate against their saved `.blend` files. Final random-colour and wireframe multi-angle sheets were also reviewed for detached parts and topology. No detached geometry was found; the stencil text's wireframe overlay is visually dense because it is built from thin extruded font triangles.

| Asset | QA result | Errors | Z-fighting | Floating | Enclosed | Remaining warnings |
|---|---|---|---|---|---|---|
| `stefan_hartley` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~95.71%; duplicate verts 2 |
| `camp_tent` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~100%; duplicate verts 1,063; hidden back-to-back 20 pairs |
| `camp_crate_supply` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~100%; duplicate verts 942; hidden back-to-back 12 pairs |
| `camp_crate_specimens` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~24.14%; duplicate verts 1,107; hidden back-to-back 129 pairs |
| `camp_crate_tools` | **pass** | 0 | 0 | 0 | 0 | UV overlap ~96.63%; duplicate verts 766 |

The warnings are known and accepted for this construction style:

- **UV overlap** comes from repeated box-projected UVs used by the tileable material approach, not from malformed UVs. It is reported so that anyone attempting to bake these props to a unique atlas knows to unwrap first.
- **Duplicate vertices** are expected when a shell is assembled from separate primitives, text meshes and intersecting closed pieces.
- **Hidden back-to-back faces** are internal closed-volume faces from the separate parts. They are not visible; the assets were kept as multi-piece hard-surface geometry rather than destructively booleaned.

There are **no unresolved QA errors**. The final GLBs were separately loaded and checked in headless Godot as listed above. The models did not touch the 14 previously delivered starter-fauna GLBs in `assets/models/monsters/`; those files retain their earlier timestamps and were not edited by this explorer-camp task.

## 11. Preview renders

Final previews are in [`art/explorer_camp/review/`](../art/explorer_camp/review/):

- **Camp composition:** `camp_overview.png`
- **Stefan:** `stefan_preview_hero.png`, `stefan_preview_face.png`, `stefan_preview_threequarter.png`
- **Tent:** `camp_tent_hero.png`, `camp_tent_front.png`, `camp_tent_interior.png`, `camp_tent_inside.png`, `camp_tent_desk.png`
- **Supply crate:** `camp_crate_supply_hero.png`, `camp_crate_supply_detail.png`
- **Specimen crate:** `camp_crate_specimens_hero.png`, `camp_crate_specimens_top.png`, `camp_crate_specimens_detail.png`
- **Tools crate:** `camp_crate_tools_hero.png`, `camp_crate_tools_detail.png`
- **Final visual QA sheets:** `<key>_random.png` and `<key>_wire.png` for each of the five keys.

The older files ending in `_review.png` (multi-angle QA sheets) are working review sheets from earlier passes; the previews listed above are the final, re-rendered presentation images. The random-colour and wireframe sheets are final topology/detachment checks; they show no detached parts. The wireframe overlay draws dense edge clusters around the extruded stencil text; the material renders and QA geometry checks show those stencils as normal glyphs, with no detached pieces. Preview rendering uses EEVEE with a preview-only ground plane, lights and, for the camp overview, imported copies of the five GLBs. None of that preview setup is saved into the delivered assets or the game project.

## 12. Rebuild and verification

**Generate textures:**

```bash
python3 tools/generate_explorer_textures.py
```

**Rebuild any asset** (the script saves the `.blend` and exports the `.glb`):

```bash
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_explorer_camp.py -- stefan_hartley
```

Replace `stefan_hartley` with `camp_tent`, `camp_crate_supply`, `camp_crate_specimens` or `camp_crate_tools`.

**Mesh QA gate** (game profile, on the saved `.blend`):

```bash
/snap/blender/7998/blender -b art/explorer_camp/<key>.blend \
  -P /home/dormage/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --objects "<key> shell" --profile game
```

**Godot raw-load check:**

```bash
/home/dormage/Downloads/Godot_v4.7.2-stable_linux.x86_64 --headless --path . \
  -s _runtime/explorer_godot_check.gd
```

Preview scripts are also in `_runtime/` (`render_hartley_preview.py`, `render_tent_preview.py`, `render_crate_preview.py`, `render_camp_overview.py`). They are presentation helpers only and are not required to rebuild or load the models.

## 13. Usage notes and boundaries

- **Standalone asset delivery only.** The character and props can be imported into any scene later as static content, but this task intentionally added no game integration.
- **No rig and no animation.** The character is a fixed pose. Do not expect walk, idle, look-at or bone attachments without a future rigging pass.
- **No collision, navigation, LOD, gameplay scripts or spawn configuration** are included.
- **No game configuration was changed.** In particular there are no edits to scripts, scenes, data, roster/species tables or server/world files, and no `.glb.import` sidecars were created.
- **Original, non-infringing identity.** The name and crocodile motif are a light tribute to the public "Crocodile Hunter" archetype, but the character model, face, clothes, badges and branding are original. Do not present the set as Steve Irwin, Australia Zoo, or an official Crocodile Hunter product.
- **Animal-welfare framing.** If the jars and frog are used in further material, keep the catch-and-release reading: the jars are temporary observation vessels, not a display of dead specimens.

## 14. File map

| Path | Contents |
|---|---|
| [`tools/build_explorer_camp.py`](../tools/build_explorer_camp.py) | Blender builder for all five `explorer_camp` keys |
| [`tools/explorer_common.py`](../tools/explorer_common.py) | Shared geometry/material/export helpers |
| [`tools/generate_explorer_textures.py`](../tools/generate_explorer_textures.py) | Deterministic procedural texture generator |
| [`art/explorer_camp/*.blend`](../art/explorer_camp/) | Source scenes |
| [`art/explorer_camp/textures/`](../art/explorer_camp/textures/) | Albedo/normal sources, illustrated page and reference sheet |
| [`art/explorer_camp/review/`](../art/explorer_camp/review/) | Final preview renders and QA review sheets |
| [`assets/models/explorer_camp/`](../assets/models/explorer_camp/) | Final GLBs |
| [`docs/explorer_camp.md`](explorer_camp.md) | This document |
