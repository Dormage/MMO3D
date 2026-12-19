# Climber — Grip Training

**Status:** standalone static asset, delivered 19 December 2026. It is **not wired into the game**: no spawns, roster/species entries, AI, combat, collision, navigation, server, city, player, scene or configuration code were added or edited. No personal name is assigned to the character.

![Climber dead-hanging from the compact wall-mounted hangboard, room-side hero view](../art/climber/review/climber_grip_preview_hero.png)

## 1. Intent and identity

The brief was a **strong man in the project's chibi style**, with **short bright-brown hair**, a **t-shirt**, **some rope around his neck** and **climbing equipment**. He is intended to be placed next to a wall so that he reads as training his grip against a hanging board.

The design therefore makes the grip the action of the model: he is in a two-handed dead hang from the bottom rail of a **compact wooden hangboard**, with the board included in the same asset. The board's rear face is the wall plane, and there is no wall geometry in the asset.

The character reads as a mature, powerful adult rendered in chibi proportions:

- broad shoulders, thick neck, large forearms and a square jaw;
- a friendly but determined face with thick brows, brown eyes, a small nose, freckles and a closed-mouth smile;
- a short bright-brown crop with a soft side-swept fringe, matching the project's existing stylised chibi hair language;
- a deep-teal short-sleeve t-shirt with a chest pocket and rolled sleeve hems;
- charcoal climbing trousers;
- dark rubber climbing shoes with small teal tongue accents;
- a dark climbing harness with orange bar-tacks, belay loop, ATC/belay device and carabiners;
- a cream chalk bag with a brush at the rear-right hip;
- bright orange climbing rope, coiled once around the neck with a hanging front bight and a small carabiner at the collar;
- plain off-white athletic-tape wrist wraps.

No personal name, backstory or game role has been invented.

The large head, oversized expressive eyes and smooth cap-like short hair deliberately follow the established **Stefan "Croc" Hartley / explorer-camp** chibi language; the climber remains a separate asset family (`climber`) rather than part of the explorer set.

## 2. Asset inventory

| Key | Deliverable | Type | Purpose |
|---|---|---|---|
| `climber_grip` | [`climber_grip.glb`](../assets/models/climber/climber_grip.glb) · [`climber_grip.blend`](../art/climber/climber_grip.blend) | Static posed character + wall-mounted compact hangboard | Grip-training climber to hang on a wall |

Supporting files:

- texture generator: [`tools/generate_climber_textures.py`](../tools/generate_climber_textures.py)
- asset builder: [`tools/build_climber.py`](../tools/build_climber.py)
- shared climber material/texture configuration: [`tools/climber_common.py`](../tools/climber_common.py)
- source textures: [`art/climber/textures/`](../art/climber/textures/), including [`texture_sheet.png`](../art/climber/textures/texture_sheet.png)
- preview renders: [`art/climber/review/`](../art/climber/review/)
- QA review sheets: material, random and wire contact sheets in the same review folder
- preview-only renderer: [`_runtime/render_climber_preview.py`](../_runtime/render_climber_preview.py)
- Godot raw-load check: [`_runtime/climber_godot_check.gd`](../_runtime/climber_godot_check.gd)

## 3. Pose and equipment

The character hangs from the lower rounded **grip rail** of the hangboard with both hands. Four fingers hook over the rail and the thumbs wrap underneath. The left leg is nearly straight and the right knee is bent forward, giving the hanging pose a natural asymmetry.

The compact board is built into the asset:

- plywood backplate and lighter front lip;
- rounded horizontal grip rail, with two brackets and four mounting screws;
- four round wooden finger pockets with dark mouths;
- no top sloper and no wall panel.

The rope, harness, belay gear, carabiners, chalk bag, brush, wrist tape and shoes are present as readable climbing equipment without adding game logic.

## 4. Origin and wall-mount convention

**The root origin is on the wall plane, at the centre of the hangboard.** The board's rear/backplate face lies on that plane, and the character and board extend out of the wall into the room.

- **Blender:** wall plane `Y = 0`; the asset extends toward **+Y** (room side); the character faces **−Y** (the wall).
- **Godot / glTF:** wall plane `Z = 0`; the asset extends toward **−Z** (room side); the character faces **+Z** (the wall).

The GLB's Godot AABB is `P = (-0.43833, -2.175, -0.705463)`, `S = (0.87666, 2.285, 0.705463)`: the geometry runs from the wall plane `Z = 0` to `Z = -0.705`, and the feet hang down to `Y = -2.175`. Place the root with the **room-facing wall surface at the root plane** and at hangboard-centre height. Do not place the root at ground level: the origin intentionally represents the wall mount, not the feet.

There is **no wall geometry in the asset**. The preview wall is presentation only (see section 8). The QA ground warning is expected for a suspended, wall-mounted asset and is accepted.

## 5. Materials and textures

The character uses the new `Climber_` material prefix. The GLB contains **20 materials**:

`Climber_Wood`, `Climber_BoardRecess`, `Climber_Aluminum`, `Climber_Pants`, `Climber_Rubber`, `Climber_ShoeAccent`, `Climber_WebbingDark`, `Climber_Webbing`, `Climber_SlingOrange`, `Climber_Tee`, `Climber_Skin`, `Climber_Chalk`, `Climber_EarInner`, `Climber_EyeWhite`, `Climber_Iris`, `Climber_Ink`, `Climber_Hair`, `Climber_Mouth`, `Climber_Canvas`, `Climber_Rope`.

Eight texture sets are packed into the GLB as **16 embedded images** (one sRGB albedo and one Non-Color normal per set):

- `skin`
- `hair_bright`
- `tee`
- `pants`
- `webbing`
- `rope_climb`
- `wood`
- `canvas`

The source PNGs are 512–1024 px, generated deterministically. Albedo maps are sRGB; normal maps are Non-Color tangent-space **OpenGL / glTF Y+** maps. The GLB has **tangents enabled**.

UVs are **box-projected repeats**, not a packed bake atlas. The material look does not depend on unique UV islands or lightmaps; the high UV-overlap and out-of-bounds percentages reported by game QA are expected for this projection and are accepted. This asset is not intended as a bake source or a lightmap asset.

## 6. Technical summary

- **Mesh count:** one mesh, `climber_grip shell`.
- **Node count:** one glTF node (`climber_grip`); Godot loads it as a `Node3D` root with one `MeshInstance3D` child.
- **Geometry:** 13,953 vertices, 15,354 faces, 27,442 triangles, 141 islands.
- **Topology:** 0 boundary edges, 0 non-manifold edges, 0 n-gons, 0 degenerate faces, 0 loose vertices, 0 inconsistent-normal edges, 0 inside-out islands; 2 duplicate vertices are reported and accepted.
- **Scale:** 1.0; metres.
- **Skins / armature / animations:** none.
- **Rig:** none; static pose.
- **Dimensions:** Blender dimensions (X × Y × Z) `0.8767 × 0.7055 × 2.285 m` (2.285 m vertical).
- **GLB:** `1` mesh, `1` node, `20` materials, `20` primitives, `16` images, `16` textures, tangents `true`, `0` skins, `0` animations, no extensions used; byte size `11,122,044`.
- **Root orientation:** faces Blender `−Y` / Godot `+Z`; root at the wall plane as described above.

## 7. QA

The final saved `.blend` was run through the `blender-asset-qa` game profile. The result is **pass: true, errors: []**.

Command:

```bash
/snap/blender/7998/blender -b art/climber/climber_grip.blend \
  -P /home/dormage/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --objects "climber_grip shell" --profile game
```

Result (latest run: `_runtime/climber_qa30.log`):

- pass: `true`
- errors: none
- z-fighting: none
- floating/detached parts: none
- back-to-back faces: none
- enclosed geometry: none
- UV overlap: `~98.75%` — accepted for box-projected materials; not a bake atlas
- UV out-of-bounds: `~87.19%` — expected for repeated box projection
- UV coverage: `100%`
- duplicate verts: `2` — accepted
- lowest point: `Z = -2.175` — accepted because this is a wall-mounted hanging character; the root is not a ground plane

Review gates:

- preview hero, front, back, face, hands and three-quarter renders;
- Workbench material, random and wire multi-angle contact sheets;
- Godot raw GLB load check.

Review files:

- [`climber_grip_material.png`](../art/climber/review/climber_grip_material.png)
- [`climber_grip_random.png`](../art/climber/review/climber_grip_random.png)
- [`climber_grip_wire.png`](../art/climber/review/climber_grip_wire.png)
- [`climber_grip_preview_hero.png`](../art/climber/review/climber_grip_preview_hero.png)
- [`climber_grip_preview_front.png`](../art/climber/review/climber_grip_preview_front.png)
- [`climber_grip_preview_back.png`](../art/climber/review/climber_grip_preview_back.png)
- [`climber_grip_preview_face.png`](../art/climber/review/climber_grip_preview_face.png)
- [`climber_grip_preview_hands.png`](../art/climber/review/climber_grip_preview_hands.png)
- [`climber_grip_preview_threequarter.png`](../art/climber/review/climber_grip_preview_threequarter.png)

## 8. Preview boundary

The preview renders are EEVEE presentation images made with a **preview-only wall plane, studio lights and cameras** in `_runtime/render_climber_preview.py`. The EEVEE raytracing option is disabled because it crashed the headless renderer. The wall/lights are **not** part of the saved asset and are **not** in the GLB: the GLB contains one character/board mesh only.

The wall-side and face cameras hide the preview wall so the front of the character, the teal t-shirt and the rope can be seen. The room-side hero/back cameras show the preview wall and the board face. The wall is never exported.

## 9. Rebuild

```bash
# 1. Deterministic texture set
python3 tools/generate_climber_textures.py

# 2. Build and export the asset
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_climber.py -- climber_grip

# 3. Game-profile QA
/snap/blender/7998/blender -b art/climber/climber_grip.blend \
  -P /home/dormage/.dsh/skills/blender-asset-qa/scripts/qa_check.py -- \
  --objects "climber_grip shell" --profile game

# 4. Preview renders (preview wall/lights are not saved)
/snap/blender/7998/blender -b -P _runtime/render_climber_preview.py

# 5. Godot raw-load check
/home/dormage/Downloads/Godot_v4.7.2-stable_linux.x86_64 --headless --path . \
  --script res://_runtime/climber_godot_check.gd
```

The Godot check loads the GLB with `scripts/glb_util.gd`'s `instantiate_raw` (GLTFDocument/GLTFState) rather than the editor importer. It reports:

```text
GODOT_NODE ... class=Node3D name=climber_grip children=1 meshes=1 players=0 skeletons=0
GODOT_MESH name=climber_grip shell surfaces=20 ...
GODOT_CHECK PASS meshes=1 players=0 skeletons=0
```

No `.glb.import` sidecars were generated. The model was not added to a scene, roster, prefab or gameplay file.

## 10. Scope boundary

This is a **static textured character/prop deliverable** only. There is no game integration: no spawns, roster entries, AI, combat, collision, navigation, server logic, city logic, player code, scene changes or configuration changes.
