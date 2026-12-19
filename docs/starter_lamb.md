# Starter Fauna — Meadow Lamb

[Hero still](../art/starter_fauna/lamb_hero.png) ·
[Face close-up](../art/starter_fauna/lamb_face.png) ·
[Side view](../art/starter_fauna/lamb_side.png) ·
[Animation contact sheet](../art/starter_fauna/lamb_actions.png) ·
[Motion preview](../art/starter_fauna/lamb_preview.gif) ·
[Source blend](../art/starter_fauna/lamb.blend) ·
[Game GLB](../assets/models/monsters/lamb.glb)

The meadow lamb is the fourth asset in the starter-zone fauna set, following
the [meadow mole](starter_fauna.md), the [meadow duck](starter_duck.md) and the
[meadow bee](starter_bee.md). It is a small, fluffy, floppy-eared lamb meant
for the spring meadows around the starter city. This pass is **modelling, rig
and animation only**. It does not add starter-town spawns, roster entries, AI,
combat values, collision, navigation, server content or city population. Those
belong to the later population pass.

See also: [Meadow Mole](starter_fauna.md), [Meadow Duck](starter_duck.md),
[Meadow Bee](starter_bee.md), [Meadow Piglet](starter_pig.md), the fifth
starter-fauna asset, [Meadow Deer](starter_deer.md), the sixth,
[Meadow Peacock](starter_peacock.md), the seventh,
[Meadow Wolf](starter_wolf.md), the eighth, and the
[Meadow Bear family](starter_bears.md), the ninth entry (three linked assets),
and the [Meadow Elephant family](starter_elephants.md), the tenth entry
(three linked assets).

![Meadow lamb hero still](../art/starter_fauna/lamb_hero.png)

## Design and scale

- Fluffy cream-and-ivory lamb with a cloud-like wool coat, warm tan face and
  legs, large glossy eyes, long floppy pink-lined ears, a white wool cap and
  forelock, a small pink nose and cheeks, dark rounded hooves and a compact
  white pom tail.
- Deliberately non-threatening: no horns, fangs, glow, armour or menacing
  features. Attack is a playful wind-up headbutt with the woolly forehead, not
  a monster lunge.
- **It is a ground quadruped.** Idle, Walk and Run keep at least one hoof on the
  floor; there is no hover and no separate `Fly` role. Walk is a grounded
  diagonal-pair trot and Run is a bouncier, larger-stride grounded bound.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value.
- Rest hooves touch the ground plane; object origin is at the feet; scale is
  `1.0`.
- Size: **0.785 m high × 0.993 m long × 0.587 m wide**.
- Source mesh `lamb shell`: **2,287 vertices**, **4,426 triangles**, no n-gons.
- Rig `Lamb`: **16 bones**. Six flat-colour material slots, no textures.
- Exported game file: [`assets/models/monsters/lamb.glb`](../assets/models/monsters/lamb.glb)
  (358,608 bytes).

## Rig and materials

The skeleton is:

```text
Root
  Body
    Neck → Head
      EarL, EarR
    Tail1 → Tail2
  LegFL → HoofFL
  LegFR → HoofFR
  LegBL → HoofBL
  LegBR → HoofBR
```

The legs sit on their own root branches, and each leg has a separate hoof bone
so Walk and Run can counter-rotate the hooves while the leg swings. The top
ring of each leg is partly blended to Body so the limbs emerge from the fleece,
not from a hard socket. Head, neck, ear and tail bones carry the look-around,
ear-flop and pom sway. The tail pom itself is weighted to `Tail2`, with `Tail1`
as its parent.

Weights were assigned manually. The final QA pass reports no unweighted
vertices, no vertices above four influences, no n-gons, no non-manifold edges,
no loose geometry and no degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Eyes, nostril dots and the mouth line |
| `Basalt` | Dark rounded hooves |
| `Glaze` | Main wool fleece and wool cap |
| `Inlay` | Warm tan face, forelegs, hindlegs and outer ears |
| `Moonstone` | Bright cream wool puffs, forelock, muzzle, eye glints and tail pom |
| `Soul` | Pink nose, cheeks and inner ears |

UVs exist but are intentionally unused because the asset is untextured. The
QA report's accepted warning is the ~99.59% UV overlap from those unused UVs;
no bake is planned.

## Animation clips

All clips are in-place at 30 fps. Idle, Walk and Run loop; Attack, Hit and Death
are one-shots. Attack and Hit return to the rest stance, while Death settles to
the floor and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Calm breathing, gentle head and neck look-around, alternating ear sway and tail pom movement. All four hooves stay on the ground. |
| `Walk` | 0–36 | 1.2 s | Loop | Grounded diagonal-pair trot. The diagonally opposite leg pair lifts while the other pair stays planted; body bob and tail follow-through. |
| `Run` | 0–24 | 0.8 s | Loop | Faster, bouncier grounded bound: front and hind pairs alternate, with a larger body bob, stronger ear flop and more tail swing. |
| `Attack` | 0–30 | 1.0 s | One-shot | Playful defensive headbutt: wind-up with the head raised and weight rocked back, then the root lunges forward as the neck and head drop so the woolly forehead meets the target. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Short knocked-back flinch with head/neck recoil, ear flop and tail lag; returns to the rest stance. |
| `Death` | 0–50 | 1.67 s | One-shot | Staggers, tucks the legs, topples onto its side with a small bounce, folds the down-side ear clear of the floor, settles and holds. |

The five clips beyond Idle map to the standard `PopulationActor` roles
`walk`, `run`, `attack`, `hit` and `die`; Idle is `idle`. No separate ground or
flight role is needed. The `Loop`/`One-shot` column is the intended role
playback policy; glTF itself has no loop flag, and the existing actor sets its
Idle/Walk/Run tracks to loop when it binds a model. No spawner or actor code has
been pointed at the lamb yet.

The source actions key all 16 bones. glTF export optimizes constant channels, so
the Godot clips contain only the changing tracks. Idle, Walk and Run loop
cleanly with no pop. The loop checker's seam notes on Attack and Hit are
expected for one-shots: both clips begin and end at rest.

The per-frame floor check keeps Idle, Walk, Run, Attack and Hit on the floor in
every frame; the worst residual is about **-0.00002 m** on Attack frame 24,
effectively zero. Death is airborne during the topple (the lowest vertex is
0.253 m above the floor at frame 22) and then settles with the body side about
0.002 m above the floor. No clip falls measurably through the floor. Walk and Run
have no hover frames: their root carries a small counter-bob keyed from the leg
arc so the planted pair remains on the floor while the other pair swings.

## Verification

- Final static asset QA: **pass**, no errors. The only warning is the unused-UV
  overlap noted above. The source keeps Idle unmuted at frame 0 and is grounded,
  so the QA `ground_z` is **0.0**.
- Random-angle and wire review sheets were inspected: no detached/floating
  parts, z-fighting, inverted normals or topology errors. The wool puffs, ears,
  eyes, mouth line, legs and tail pom are all attached.
- Fresh-Blender GLB reimport: **6 clips**, **16 bones**, 4,426 triangles and six
  material slots. The GLB JSON contains one mesh with six primitives, one skin
  and the six clips, with only the Lamb armature hierarchy and the `lamb shell`
  node.
- Godot runtime check through [`scripts/glb_util.gd`](../scripts/glb_util.gd)
  reports one `AnimationPlayer` with `Attack`, `Death`, `Hit`, `Idle`, `Run` and
  `Walk`; lengths **1.0 s, 1.667 s, 0.5 s, 3.6 s, 0.8 s and 1.2 s**; one
  `Skeleton3D` with 16 bones; and one mesh with six surfaces and an AABB of
  `0.587 × 0.785 × 0.993 m`. The rig faces Godot **+Z**; in the skeleton test
  Root is at `(0, 0.339, -0.04)`, Head at `(0, 0.589, 0.30)`, HoofFL at
  `(0.10, 0.059, 0.12)` and Tail2 at `(0, 0.459, -0.35)`.
- The final `.glb` loads through the project's raw-GLB fallback without a
  committed `.glb.import` sidecar. Opening the project in the editor can still
  generate that sidecar normally.
- The approved meadow mole, meadow duck and meadow bee were left frozen. Isolated
  rebuilds from the current generator reproduced all three approved GLBs
  byte-for-byte, and the lamb rebuilt to the delivered GLB byte-for-byte.

## Deliberately not in this pass

- No starter-town spawn points or population map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the `Attack` clip is ready, but nothing triggers it.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No separate flyer/hover role or additional ground-crawl clips.
- No town/city population changes.

For a later combat pass, likely starting values are `foot_offset = 0`,
`model_height = 0.78`, `body_radius ≈ 0.32`, `yaw_offset = 0`,
`attack_duration = 1.0` and `impact_delay ≈ 0.62`. A short reach and low damage
would fit this starter mob; those numbers are not wired yet. Do not add a hover
or root-height offset on top of the clips: all ground clips already contain their
own floor compensation.

## Build and regenerate

The asset is generated by [`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py)
on top of the shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- lamb
```

The build writes `art/starter_fauna/lamb.blend` and
`assets/models/monsters/lamb.glb`. The source blend keeps all six actions as NLA
tracks (Idle unmuted), so mute the tracks before inspecting an individual
action. The hero, face and side stills in this document are rendered at Idle
frame 27.

The same generator still builds the existing meadow mole, meadow duck and meadow
bee with `-- mole`, `-- duck` and `-- bee`; isolated rebuilds were checked to
produce their approved GLBs byte-for-byte.

## Review images

![Meadow lamb face close-up](../art/starter_fauna/lamb_face.png)

![Meadow lamb side view](../art/starter_fauna/lamb_side.png)

![Meadow lamb animation contact sheet](../art/starter_fauna/lamb_actions.png)

The motion preview below is a Workbench render of all six clips, sampled at
half rate for fast review; the authored clips are 30 fps. The hero, face and
side stills and the contact-sheet key frames are EEVEE renders.

![Meadow lamb motion preview](../art/starter_fauna/lamb_preview.gif)
