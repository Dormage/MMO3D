# Starter Fauna — Meadow Bear Family

[Family portrait](../art/starter_fauna/bears_family.png) ·
[Meadow Bear](#meadow-bear) ·
[Meadow Mama Bear](#meadow-mama-bear) ·
[Meadow Bear Cub](#meadow-bear-cub)

The Meadow Bear family is the ninth entry in the starter-zone fauna set,
following the [meadow mole](starter_fauna.md), the
[meadow duck](starter_duck.md), the [meadow bee](starter_bee.md), the
[meadow lamb](starter_lamb.md), the [meadow piglet](starter_pig.md), the
[meadow deer](starter_deer.md), the [meadow peacock](starter_peacock.md) and
the [meadow wolf](starter_wolf.md). It is one linked family delivered as three
GLBs: the chocolate-brown **Meadow Bear**, the larger cinnamon
**Meadow Mama Bear**, and the honey-brown **Meadow Bear Cub**. They share one
primitive-built barrel-and-round-ear body, one 17-bone quadruped rig and one set
of six clips. The cub is a standalone asset intended to be instanced for a
litter; the family portrait shows two instances.

This pass is **modelling, rig and animation only**. It does not add
starter-town spawns, roster entries, AI, combat values, collision, navigation,
server content or city population. Those belong to the later population pass.
The [Meadow Elephant family](starter_elephants.md) follows as the tenth entry,
adding the meadow bull, cow and calf.

See also: [Meadow Mole](starter_fauna.md), [Meadow Duck](starter_duck.md),
[Meadow Bee](starter_bee.md), [Meadow Lamb](starter_lamb.md),
[Meadow Piglet](starter_pig.md), [Meadow Deer](starter_deer.md),
[Meadow Peacock](starter_peacock.md), [Meadow Wolf](starter_wolf.md) and the
[Meadow Elephant family](starter_elephants.md).

![Meadow Bear family portrait](../art/starter_fauna/bears_family.png)

## Design and scale

- The three bears share a heavy round barrel, a short thick neck roll, an
  oversized round head, round ears with rosy inner discs, large glossy black
  eyes with pale glints, a broad charcoal nose, a brown muzzle with a cream
  lower jaw and chin, dark socks and paw pads, cream claws, and a short
  dark-tipped bobtail.
- **Meadow Bear** (`bear`) is the chocolate-brown adult. **Meadow Mama Bear**
  (`mama_bear`) is the same silhouette at **1.10×**, in a warmer cinnamon coat;
  she is the largest of the family and is marked by scale and colour rather
  than an added prop. **Meadow Bear Cub** (`bear_cub`) is the same shape at
  **0.46×**, in honey brown. The adult and Mama share one adult-scale base
  mesh; the cub is a pre-scaled copy of it.
- The cub is deliberately reusable. Import or instance `bear_cub.glb` multiple
  times for a litter; there is no separate cub variant or family group asset.
- No fangs, glow, armour, horns or other menacing features. Attack is a heavy
  double-paw slam with a soft open-mouth roar, not a bite. Death is a roll onto
  the left flank with tucked legs, a small bounce and a settled hold.
- **They are ground quadrupeds.** Idle, Walk and Run keep planted paws on the
  floor; there is no hover and no separate `Fly` role. Walk is a heavy diagonal
  trot and Run is a bouncier, larger-stride bound. The cub uses a slightly
  livelier head and tail, and larger walk/run amplitudes.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value. All three rest soles touch the ground plane; object
  origin is at the paws; object scale is `1.0`.
- Source meshes are named `bear shell`, `mama_bear shell` and `bear_cub shell`;
  the armatures are `Bear`, `Mama_Bear` and `Bear_Cub`.

| Asset | Godot AABB (width × height × length) | Source mesh | Triangles | GLB |
| --- | --- | --- | --- | --- |
| Meadow Bear | **0.750 × 1.314 × 1.580 m** | `bear shell` | 8,432 | [bear.glb](../assets/models/monsters/bear.glb), 492,420 bytes |
| Meadow Mama Bear | **0.825 × 1.445 × 1.738 m** | `mama_bear shell` | 8,432 | [mama_bear.glb](../assets/models/monsters/mama_bear.glb), 492,536 bytes |
| Meadow Bear Cub | **0.345 × 0.604 × 0.727 m** | `bear_cub shell` | 8,432 | [bear_cub.glb](../assets/models/monsters/bear_cub.glb), 491,996 bytes |

All three source meshes have **4,294 vertices**, **4,670 faces**, **8,432
triangles**, **39 islands**, no n-gons, six flat-colour material slots and
**17 bones**. Source blends: [bear.blend](../art/starter_fauna/bear.blend),
[mama_bear.blend](../art/starter_fauna/mama_bear.blend) and
[bear_cub.blend](../art/starter_fauna/bear_cub.blend).

## Rig and materials

The three assets use the same skeleton:

```text
Root
  Body
    Neck → Head
      Jaw
      EarL, EarR
    Tail1 → Tail2
  LegFL → PawFL
  LegFR → PawFR
  LegBL → PawBL
  LegBR → PawBR
```

The legs are on their own root branches and each has a separate paw bone, so
Walk and Run can counter-rotate the paws while the leg swings. The top rings of
the legs and the neck are partly blended to Body and Neck, respectively, so the
limbs and head emerge from the barrel. Neck and Head carry the breathing, look,
flinch and death droop; Jaw opens the mouth for the soft roar; EarL/EarR add
ear swivels and flop; Tail1/Tail2 carry the short tail follow-through. There is
no separate snout bone.

Weights were assigned manually. Final QA reports no unweighted vertices, no
vertices above four influences, no n-gons, no non-manifold edges, no loose
geometry and no degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Glossy eyes, nose and dark mouth interior |
| `Basalt` | Dark socks, paw pads and the bobtail tip |
| `Glaze` | Main fur on body, neck, head, brown muzzle, outer ears, legs and tail base |
| `Inlay` | Cream lower jaw, chin and claws |
| `Moonstone` | Pale eye glints |
| `Soul` | Rosy inner-ear discs |

UVs exist but are intentionally unused because the assets are untextured. The
QA report's accepted unused-UV overlap warnings are **99.14%** for the adult,
**98.94%** for Mama Bear and **99.59%** for the cub; no bake is planned.

## Animation clips

All clips are in-place at **30 fps** and key all 17 bones in the source. Idle,
Walk and Run loop; Attack, Hit and Death are one-shots. Attack and Hit return to
the rest stance, while Death settles to the floor and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Slow breathing, curious head look, a small jaw movement, ear flicks and a happy tail swish. Paws stay planted. |
| `Walk` | 0–36 | 1.2 s | Loop | Heavy diagonal-pair trot with flat, counter-rotated paws, a little body roll and tail bounce. |
| `Run` | 0–24 | 0.8 s | Loop | Bouncy bounding bound: front and hind pairs alternate, with more lift, a forward lean and a streaming tail. |
| `Attack` | 0–30 | 1.0 s | One-shot | Rears up on the hind legs, raises both front paws, drops the jaw into a soft roar, then drops forward and swats the front paws down. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Heavy, quick flinch with head/neck recoil, ear flick and tail lag; returns to rest. |
| `Death` | 0–50 | 1.67 s | One-shot | Jolts, topples onto the left flank with tucked legs, bounces, twitches, settles and holds. |

The six clips map to the standard `PopulationActor` roles `idle`, `walk`, `run`,
`attack`, `hit` and `die`. The `Loop`/`One-shot` column is the intended role
playback policy; glTF itself has no loop flag, and the existing actor sets its
Idle/Walk/Run tracks to loop when it binds a model. Raw Godot import reports
`loop=0` for all six clips, exactly as it does for the earlier fauna. Nothing
in the population or spawner code points at the bears yet.

Idle, Walk and Run loop cleanly with no pop or hitch for all three. Attack and
Hit show the expected seam kinks of one-shots; both begin and end at rest.
Death is not a loop. The per-frame floor check keeps all four paws and the body
out of the floor:

| Asset | Attack max lift | Hit max lift | Death airborne apex (lowest vertex, frame 17) | Death end clearance |
| --- | --- | --- | --- | --- |
| Meadow Bear | 0.030054 m at frame 8 | 0.008893 m at frame 5 | 0.415828 m | 0.001312 m |
| Meadow Mama Bear | 0.033059 m at frame 8 | 0.009783 m at frame 5 | 0.457411 m | 0.001444 m |
| Meadow Bear Cub | 0.013825 m at frame 8 | 0.004091 m at frame 5 | 0.191281 m | 0.000604 m |

Idle, Walk and Run reach exactly **0.000 m** on every frame. Death is briefly
airborne during the fast roll and lands with a few millimetres of clearance;
no clip falls measurably through the floor.

## Verification

- Final static asset QA: **pass**, no errors. The only warnings are the unused
  UV overlaps above. The source blends keep Idle unmuted at frame 0 and are
  grounded, so QA `ground_z` is **0.0** for all three.
- Material stills plus random-colour and wire review sheets were inspected for
  the three assets: no detached/floating parts, z-fighting, inverted normals,
  non-manifold edges or topology errors. The eyes, glints, nose, ears, jaw,
  legs, paws and bobtail are attached.
- Fresh-Blender GLB reimport: **6 actions**, **17 bones**, **8,432 triangles**
  and six material slots per asset; no unweighted vertices and no vertices over
  four influences.
- Each GLB JSON contains one scene with 19 nodes, **one mesh with six
  primitives**, **one skin with 17 joints**, and the six clips
  `Idle`, `Walk`, `Run`, `Attack`, `Hit` and `Death`. Clip durations are 3.6 s,
  1.2 s, 0.8 s, 1.0 s, 0.5 s and 1.667 s. There are no images, textures,
  cameras or lights.
- Godot runtime checks through
  [`scripts/glb_util.gd`](../scripts/glb_util.gd) report one `AnimationPlayer`
  with `Attack`, `Death`, `Hit`, `Idle`, `Run` and `Walk`; one `Skeleton3D`
  with 17 bones; and one mesh with six surfaces. The meshes report AABBs of
  **0.750 × 1.313931 × 1.580 m** (adult), **0.825 × 1.445324 × 1.738 m** (Mama)
  and **0.345 × 0.604408 × 0.7268 m** (cub).
- The bears face Godot **+Z**. In the adult skeleton test, Root is at
  `(0, 0.720, -0.060)`, Head at `(0, 1.000, 0.470)`, PawFL at
  `(0.210, 0.095, 0.240)`, PawBL at `(0.230, 0.095, -0.370)` and Tail1 at
  `(0, 0.740, -0.510)`. Mama and the cub use the same bone layout uniformly
  scaled by 1.10 and 0.46.
- Each `.glb` loads through the project's raw-GLB fallback without a committed
  `.glb.import` sidecar. Opening the project in the editor can still generate
  that sidecar normally.
- Isolated rebuilds from the current generator reproduced all eight earlier
  approved GLBs byte-for-byte (`mole`, `duck`, `bee`, `lamb`, `pig`, `deer`,
  `peacock`, `wolf`), and all three bear GLBs rebuilt to their pre-rebuild
  hashes. The generator keys are `bear`, `mama_bear` and `bear_cub`; the earlier
  eight keys are unchanged.

## Deliberately not in this pass

- No starter-town spawn points or population-map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the Attack clip is ready, but nothing triggers it.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No separate family group GLB, no separate cub variant and no extra accessory
  prop for Mama Bear.
- No town or city population changes.

The cub is a reusable instance asset, not a group or herd definition. A later
population pass can place one or more `bear_cub` instances around one
`mama_bear`; those placements are not wired yet.

## Build and regenerate

The assets are generated by
[`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py) on top of the
shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- bear
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- mama_bear
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- bear_cub
```

The builds write the three source blends and the three GLBs listed above. Each
source blend keeps all six actions as NLA tracks (Idle unmuted), so mute the
tracks before inspecting an individual action. The hero, face and side stills
in this document are rendered at Idle frame 27. The family portrait is staged
from the final game GLBs, with two instances of the cub.

The same generator still builds the earlier eight with `-- mole`, `-- duck`,
`-- bee`, `-- lamb`, `-- pig`, `-- deer`, `-- peacock` and `-- wolf`; isolated
rebuilds were checked to reproduce their approved GLBs byte-for-byte.

## Review images

### Meadow Bear

[Face close-up](../art/starter_fauna/bear_face.png) ·
[Side view](../art/starter_fauna/bear_side.png) ·
[Animation contact sheet](../art/starter_fauna/bear_actions.png) ·
[Motion preview](../art/starter_fauna/bear_preview.gif) ·
[Source blend](../art/starter_fauna/bear.blend) ·
[Game GLB](../assets/models/monsters/bear.glb)

![Meadow Bear hero still](../art/starter_fauna/bear_hero.png)

### Meadow Mama Bear

[Face close-up](../art/starter_fauna/mama_bear_face.png) ·
[Side view](../art/starter_fauna/mama_bear_side.png) ·
[Animation contact sheet](../art/starter_fauna/mama_bear_actions.png) ·
[Motion preview](../art/starter_fauna/mama_bear_preview.gif) ·
[Source blend](../art/starter_fauna/mama_bear.blend) ·
[Game GLB](../assets/models/monsters/mama_bear.glb)

![Meadow Mama Bear hero still](../art/starter_fauna/mama_bear_hero.png)

### Meadow Bear Cub

[Face close-up](../art/starter_fauna/bear_cub_face.png) ·
[Side view](../art/starter_fauna/bear_cub_side.png) ·
[Animation contact sheet](../art/starter_fauna/bear_cub_actions.png) ·
[Motion preview](../art/starter_fauna/bear_cub_preview.gif) ·
[Source blend](../art/starter_fauna/bear_cub.blend) ·
[Game GLB](../assets/models/monsters/bear_cub.glb)

![Meadow Bear Cub hero still](../art/starter_fauna/bear_cub_hero.png)

The motion previews are Workbench renders of all six clips, sampled at half
rate for fast review; the authored clips are 30 fps. The hero and face stills
and the contact-sheet key frames are EEVEE renders.
