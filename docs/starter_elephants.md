# Starter Fauna — Meadow Elephant Family

[Family portrait](../art/starter_fauna/elephants_family.png) ·
[Meadow Papa Elephant](#meadow-papa-elephant) ·
[Meadow Mama Elephant](#meadow-mama-elephant) ·
[Meadow Baby Elephant](#meadow-baby-elephant)

The Meadow Elephant family is the tenth entry in the starter-zone fauna set,
following the [meadow mole](starter_fauna.md), the
[meadow duck](starter_duck.md), the [meadow bee](starter_bee.md), the
[meadow lamb](starter_lamb.md), the [meadow piglet](starter_pig.md), the
[meadow deer](starter_deer.md), the [meadow peacock](starter_peacock.md), the
[meadow wolf](starter_wolf.md) and the [Meadow Bear family](starter_bears.md).
It is one linked African-bush-elephant family delivered as three GLBs: the
largest **Meadow Papa Elephant**, the somewhat smaller **Meadow Mama Elephant**
and the compact **Meadow Baby Elephant**. All three use the same 22-bone rig,
the same six clips and the same authored hide material set. The portrait shows
one bull, one cow and one calf; the calf is a standalone asset and can be
instanced more than once later.

This pass is **modelling, rig, texture and animation only**. It does not add
starter-town spawns, roster entries, AI, combat values, collision, navigation,
server content or city population. Those belong to the later population pass.

The [Meadow Bear family](starter_bears.md) was the ninth entry. See also:
[Meadow Mole](starter_fauna.md), [Meadow Duck](starter_duck.md),
[Meadow Bee](starter_bee.md), [Meadow Lamb](starter_lamb.md),
[Meadow Piglet](starter_pig.md), [Meadow Deer](starter_deer.md),
[Meadow Peacock](starter_peacock.md), [Meadow Wolf](starter_wolf.md) and the
[Meadow Bear family](starter_bears.md).

![Meadow Elephant family portrait](../art/starter_fauna/elephants_family.png)

## Design and scale

- The three elephants share a heavy barrel with a sloping back, a high
  shoulder, a short thick neck, a domed head, cheek and tusk-root masses, small
  glossy black eyes with pale glints, broad fan ears with a recessed warm
  inner field, a long four-segment trunk, an open mouth and lower lip, ivory
  tusks, four columnar legs with dark soles and horn nails, and a long dark-
  tipped tail. Every ear, tusk and trunk section is part of the same skinned
  shell; there are no separate accessories or props.
- **Meadow Papa Elephant** (`papa_elephant`) is the unscaled base: the bull,
  with full-length tusks, the largest ears and the longest trunk. **Meadow Mama
  Elephant** (`mama_elephant`) is the same animal at **0.86×**, with tusks at
  **0.78×**, ears at **0.93×** and trunk at **0.96×**; she is the cow and is
  deliberately a little shorter and slighter. **Meadow Baby Elephant**
  (`elephant_calf`) is at **0.35×**, with milk tusks at **0.28×**, relatively
  larger ears at **1.06×** and a shorter trunk at **0.72×**.
- The face and trunk point toward Blender **-Y**, which becomes Godot **+Z**.
  That matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0`
  is the natural starting value. All three rest with their feet on z = 0, their
  origin at the feet and object scale `1.0`.
- Deliberately non-menacing: there is no glow, armour, saddle cloth, harness or
  other prop. Attack is a tusk-first charge with the ears flared and the trunk
  tucked under the head, not a bite. Death is a heavy stagger and roll onto the
  left flank, with the left ear folded clear of the ground.
- The model uses the African bush elephant silhouette: large fan ears, a high
  domed forehead, a long trunk with a two-lobed tip, both adults carrying
  visible tusks, and the calf carrying short milk tusks. It is a stylised,
  low-poly production asset, not a photogrammetry scan.

| Asset | Godot AABB (width × height × length) | Source mesh | Triangles | GLB |
| --- | --- | --- | --- | --- |
| Meadow Papa Elephant | **3.338 × 3.400 × 6.589 m** | `papa_elephant shell` | 13,316 | [papa_elephant.glb](../assets/models/monsters/papa_elephant.glb), 4,070,020 bytes |
| Meadow Mama Elephant | **2.743 × 2.871 × 5.419 m** | `mama_elephant shell` | 13,316 | [mama_elephant.glb](../assets/models/monsters/mama_elephant.glb), 4,113,744 bytes |
| Meadow Baby Elephant | **1.213 × 1.208 × 2.109 m** | `elephant_calf shell` | 13,316 | [elephant_calf.glb](../assets/models/monsters/elephant_calf.glb), 4,142,780 bytes |

All three source shells have **6,746 vertices**, **7,360 faces**, **13,316
triangles**, **44 islands**, no n-gons, six material slots and **22 bones**.
Source blends: [papa_elephant.blend](../art/starter_fauna/papa_elephant.blend),
[mama_elephant.blend](../art/starter_fauna/mama_elephant.blend) and
[elephant_calf.blend](../art/starter_fauna/elephant_calf.blend). The armatures
are named `Papa_Elephant`, `Mama_Elephant` and `Elephant_Calf`.

## Rig and materials

The three assets use one elephant skeleton with four trunk segments and three
tail segments:

```text
Root
  Body
    Neck → Head
      Jaw
      EarL, EarR
      Trunk1 → Trunk2 → Trunk3 → Trunk4
    Tail1 → Tail2 → Tail3
  LegFL → PawFL
  LegFR → PawFR
  LegBL → PawBL
  LegBR → PawBR
```

The legs sit on their own root branches, each with a separate paw bone, so
Walk and Run can counter-rotate the feet while the leg swings. The top rings
of each leg are blended into Body and the lowest rings into the paw; the short
thick neck is blended through Body, Neck and Head. The four trunk bones let
Idle and the gaits carry a travelling curl from the face to the tip. EarL and
EarR swing independently for ear flicks, flare and the death fold. Tail1–Tail3
carry the long tail and tuft.

Weights were assigned manually. Final QA reports no unweighted vertices, no
vertices above four influences, no non-manifold edges, no boundary edges, no
degenerate faces, no loose geometry and no inside-out islands.

The six materials keep the inherited slot names and order. For the elephants
the names no longer mean literal stone or ivory; the mapping is:

| Material | Used for |
| --- | --- |
| `Obsidian` | Glossy black eyes, nostrils and mouth interior |
| `Basalt` | Dark sole pads |
| `Glaze` | Main hide body, head, outer ears, neck, legs, trunk and tail; carries the hide albedo and normal maps |
| `Inlay` | Horn-coloured toenails |
| `Moonstone` | Ivory tusks and the tiny eye glints |
| `Soul` | Recessed warm inner-ear field; carries its own albedo and shares the hide normal map |

The **tusks therefore use `Moonstone`**, not `Inlay`; `Inlay` is the horn nail
material. This differs from the earlier flat-colour fauna and is intentional.

The hide is genuinely textured, not flat colour:

- Three packed **1024 × 1024** PNG images are embedded in every GLB:
  `<key> hide` (albedo), `<key> hide normal` (tangent-space normal) and
  `<key> inner ear` (inner-ear albedo). The GLB has four texture records
  because the shared normal map is referenced by both `Glaze` and `Soul`.
- The hide is built from layered noise and two inverted Worley cell scales
  (16 and 46 cells) for broad plates, narrow crease networks and pebbled
  grain. The height field is normalised and converted to an OpenGL-style
  tangent normal at strength **3.8**; the material normal-map strength is
  **0.82** on `Glaze` and **0.55** on `Soul`. Both normal images are tagged
  Non-Color; the albedo maps are sRGB.
- Albedo is pulled toward a darker warm crease colour, with a little dusty
  earth, sparse pale grit and dark pores on the raised plates. The inner-ear
  albedo is a darker, slightly rosier hide with deeper crease accents.
- UVs use the pipeline's per-face dominant-axis box projection at scale 0.35.
  The maps are tileable, so UVs intentionally run outside 0–1; the accepted QA
  warning is the high UV overlap from that projection (97.81% Papa, 97.17%
  Mama, 97.09% calf). No bake is planned.

## Animation clips

All clips are in-place at **30 fps** and key all **22 bones**. Idle, Walk and
Run loop; Attack, Hit and Death are one-shots. Attack and Hit return to the rest
stance, while Death settles to the floor and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–144 | 4.8 s | Loop | Slow breathing; head look, ear flicks, a drifting trunk curl and tail sway. All four feet stay planted. |
| `Walk` | 0–48 | 1.6 s | Loop | Heavy four-beat lateral walk: left hind, left fore, right hind, right fore, with counter-rotated paws and a small body roll. |
| `Run` | 0–32 | 1.067 s | Loop | The same four-beat sequence with a longer stride, more lift, a forward lean and larger ear/trunk follow-through. |
| `Attack` | 0–40 | 1.333 s | One-shot | Tusk-first charge: braces, flares the ears, lifts the trunk, drops the head, tucks the trunk under, and recoils. Peak forward drive is near **0.73 s** / frame 22. |
| `Hit` | 0–18 | 0.6 s | One-shot | Short head/trunk recoil, ear flare and braced step; returns to rest. |
| `Death` | 0–72 | 2.4 s | One-shot | Staggers, topples onto the left flank, folds the left ear clear of the floor, bounces, twitches and holds. |

The six clips map to the standard `PopulationActor` roles `idle`, `walk`, `run`,
`attack`, `hit` and `die`. The `Loop`/One-shot column is the intended role
playback policy; glTF itself has no loop flag and raw Godot import reports
`loop=0` for all six clips. Nothing in the population or spawner code points at
the elephants yet.

Idle, Walk and Run loop cleanly for all three with no pop or hitch. Attack and
Hit show only the expected one-shot seam notes; both begin and end at rest.
Death is not a loop. The per-frame floor check keeps every part out of the
floor apart from a sub-millimetre Death settle residual:

| Asset | Attack max lift | Hit max lift | Death airborne apex (lowest vertex, frame 40) | Death end clearance |
| --- | --- | --- | --- | --- |
| Meadow Papa Elephant | 0.021272 m at frame 10 | 0.012069 m at frame 6 | 0.980397 m | −0.000099 m |
| Meadow Mama Elephant | 0.018294 m at frame 10 | 0.010380 m at frame 6 | 0.859695 m | 0.000035 m |
| Meadow Baby Elephant | 0.007445 m at frame 10 | 0.004224 m at frame 6 | 0.337365 m | 0.000003 m |

Idle, Walk and Run reach exactly **0.000 m** on every frame. The largest
non-final Death penetration is the Papa residual of 0.1 mm; no clip falls
measurably through the floor. The folded left ear, a per-variant settle trim
and the lowered root together give the final holds their near-zero contact.

## Verification

- Final static asset QA: **pass**, no errors. The only warning is the accepted
  tiled-UV overlap described above; there are no z-fighting, floating,
  back-to-back, enclosed, boundary, non-manifold or weight errors.
- Random, wire and material review sheets plus the final hero, face, side and
  action renders were inspected. No detached or floating parts, no z-fighting
  or inverted normals, and no topology breaks were found.
- A fresh-Blender GLB reimport gives **6 actions**, **22 bones**, **13,316
  triangles** and six material slots per asset. The source shells carry
  6,746 vertices; Blender's importer splits vertices at material seams and also
  creates its usual non-exported bone-shape icosphere. There are no unweighted
  vertices and no vertices above four influences.
- Each GLB JSON contains one scene, 24 nodes, **one mesh with six primitives**,
  **one skin with 22 joints**, and the six clips `Idle`, `Walk`, `Run`,
  `Attack`, `Hit` and `Death`. Durations are 4.8 s, 1.6 s, 1.067 s, 1.333 s,
  0.6 s and 2.4 s. There are no cameras or lights. Every primitive carries
  `POSITION`, `NORMAL`, `TEXCOORD_0`, `TANGENT`, `JOINTS_0` and `WEIGHTS_0`.
- The GLB has **3 images and 4 textures**: hide albedo, hide normal and
  inner-ear albedo; the hide normal is referenced by both textured materials.
- Godot runtime checks through
  [`scripts/glb_util.gd`](../scripts/glb_util.gd) report one `AnimationPlayer`
  with `Attack`, `Death`, `Hit`, `Idle`, `Run` and `Walk`; one `Skeleton3D`
  with 22 bones; and one mesh with six surfaces. The meshes report AABBs of
  **3.338328 × 3.400000 × 6.589229 m** (Papa), **2.742761 × 2.871024 ×
  5.418890 m** (Mama) and **1.213136 × 1.208480 × 2.109071 m** (calf).
- The elephants face Godot **+Z**. In the adult skeleton test, Root is at
  `(0, 2.080, -0.250)`, Head at `(0, 2.350, 1.950)`, PawFL at
  `(0.580, 0.240, 1.050)`, PawBL at `(0.550, 0.240, -1.200)` and Tail1 at
  `(0, 2.020, -1.860)`. Mama and the calf use the same bone layout uniformly
  scaled by 0.86 and 0.35.
- Each `.glb` loads through the project's raw-GLB fallback without a committed
  `.glb.import` sidecar. Opening the project in the editor can still generate
  that sidecar normally. The initial headless raw load emits the expected
  "No loader found" error before the fallback handles it.
- Isolated rebuilds of all fourteen starter-fauna keys are recorded below.

### Isolated rebuild record

The generator was run again in fresh Blender 5.3 processes for all fourteen
keys: first the eleven earlier assets and then the three elephants. Every GLB
reproduced its pre-rebuild SHA-256. Checking
`_runtime/elephant_fauna_hashes_before.sha256` returned fourteen `OK` lines:
`mole`, `duck`, `bee`, `lamb`, `pig`, `deer`, `peacock`, `wolf`, `bear`,
`mama_bear`, `bear_cub`, `papa_elephant`, `mama_elephant` and `elephant_calf`.
The known bear hashes were retained exactly:
`bear.glb` `688fd10b2d93eb5a96598632665233928894d733cdb8f2c5f52bb6b944411ec8`,
`mama_bear.glb` `2942d8966adb24a00ac6068072c0225f2429e71ceda048a5edb3871c3f2b4def`,
and `bear_cub.glb` `3248e91803ee583c673765b67dbb1c2f0cdd974aa516f80aaf5af6d1d5a20fae`.

## Deliberately not in this pass

- No starter-town spawn points or population-map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the Attack clip is ready, but nothing triggers it.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No separate family group GLB and no added prop or accessory.
- No town or city population changes.

The calf is a reusable instance asset, not a herd or group definition. A later
population pass can place one or more `elephant_calf` instances around a
`mama_elephant` and a `papa_elephant`; those placements are not wired yet.

## Build and regenerate

The assets are generated by
[`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py) on top of the
shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- papa_elephant
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- mama_elephant
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- elephant_calf
```

Each build writes the source blend and the GLB listed above. Each source blend
keeps all six actions as NLA tracks (Idle unmuted), so mute the tracks before
inspecting an individual action. The hero, face and side stills are rendered at
Idle frame 36. The family portrait is staged from the final game GLBs with one
instance of each asset.

The same generator still builds the earlier eleven with `-- mole`, `-- duck`,
`-- bee`, `-- lamb`, `-- pig`, `-- deer`, `-- peacock`, `-- wolf`, `-- bear`,
`-- mama_bear` and `-- bear_cub`. Isolated rebuilds were checked to reproduce
their approved GLBs byte-for-byte.

## Review images

### Meadow Papa Elephant

[Face close-up](../art/starter_fauna/papa_elephant_face.png) ·
[Side view](../art/starter_fauna/papa_elephant_side.png) ·
[Animation contact sheet](../art/starter_fauna/papa_elephant_actions.png) ·
[Motion preview](../art/starter_fauna/papa_elephant_preview.gif) ·
[Source blend](../art/starter_fauna/papa_elephant.blend) ·
[Game GLB](../assets/models/monsters/papa_elephant.glb)

![Meadow Papa Elephant hero still](../art/starter_fauna/papa_elephant_hero.png)

### Meadow Mama Elephant

[Face close-up](../art/starter_fauna/mama_elephant_face.png) ·
[Side view](../art/starter_fauna/mama_elephant_side.png) ·
[Animation contact sheet](../art/starter_fauna/mama_elephant_actions.png) ·
[Motion preview](../art/starter_fauna/mama_elephant_preview.gif) ·
[Source blend](../art/starter_fauna/mama_elephant.blend) ·
[Game GLB](../assets/models/monsters/mama_elephant.glb)

![Meadow Mama Elephant hero still](../art/starter_fauna/mama_elephant_hero.png)

### Meadow Baby Elephant

[Face close-up](../art/starter_fauna/elephant_calf_face.png) ·
[Side view](../art/starter_fauna/elephant_calf_side.png) ·
[Animation contact sheet](../art/starter_fauna/elephant_calf_actions.png) ·
[Motion preview](../art/starter_fauna/elephant_calf_preview.gif) ·
[Source blend](../art/starter_fauna/elephant_calf.blend) ·
[Game GLB](../assets/models/monsters/elephant_calf.glb)

![Meadow Baby Elephant hero still](../art/starter_fauna/elephant_calf_hero.png)

The motion previews are EEVEE renders of all six clips, sampled for review; the
authored clips are 30 fps. The hero, face, side and contact-sheet key frames are
also EEVEE renders, so the hide albedo and tangent normal maps are visible in
the stills and in the motion preview.

The family is modelled, rigged, textured and animated only. The existing
PopulationActor pipeline can bind these GLBs later, but no spawn, roster, AI,
collision, navigation or server change is included.
