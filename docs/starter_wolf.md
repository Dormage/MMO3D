# Starter Fauna — Meadow Wolf

[Hero still](../art/starter_fauna/wolf_hero.png) ·
[Face close-up](../art/starter_fauna/wolf_face.png) ·
[Side view](../art/starter_fauna/wolf_side.png) ·
[Animation contact sheet](../art/starter_fauna/wolf_actions.png) ·
[Motion preview](../art/starter_fauna/wolf_preview.gif) ·
[Source blend](../art/starter_fauna/wolf.blend) ·
[Game GLB](../assets/models/monsters/wolf.glb)

The meadow wolf is the eighth asset in the starter-zone fauna set, following
the [meadow mole](starter_fauna.md), the [meadow duck](starter_duck.md), the
[meadow bee](starter_bee.md), the [meadow lamb](starter_lamb.md), the
[meadow piglet](starter_pig.md), the [meadow deer](starter_deer.md) and the
[meadow peacock](starter_peacock.md). It is a young, friendly ash-grey wolf pup
meant for the spring meadows around the starter city. This pass is **modelling,
rig and animation only**. It does not add starter-town spawns, roster entries,
AI, combat values, collision, navigation, server content or city population.
Those belong to the later population pass. The
[Meadow Bear family](starter_bears.md) follows as the ninth entry, adding three
linked assets. The [Meadow Elephant family](starter_elephants.md) follows as the tenth
entry, adding the meadow bull, cow and calf.

See also: [Meadow Mole](starter_fauna.md), [Meadow Duck](starter_duck.md),
[Meadow Bee](starter_bee.md), [Meadow Lamb](starter_lamb.md),
[Meadow Piglet](starter_pig.md), [Meadow Deer](starter_deer.md),
[Meadow Peacock](starter_peacock.md), the
[Meadow Bear family](starter_bears.md) and the
[Meadow Elephant family](starter_elephants.md).

![Meadow wolf hero still](../art/starter_fauna/wolf_hero.png)

## Design and scale

- Young wolf pup with a broad ash-grey barrel, a large round head, a tapering
  grey muzzle, a cream lower jaw and chin, and a broad charcoal nose. The large
  glossy black eyes sit under tall pointed ears with grey bases, charcoal tips
  and narrow rosy inner strips; small pale glints keep the eyes friendly.
- A fluffy cream chest bib, cream belly underside, charcoal socks and dark
  oversized three-toed paws give the silhouette its starter-zone character. The
  bushy tail is swept back and carries a charcoal tip. There are no fangs, glow,
  armour, horns or other menacing features.
- Attack is a playful pounce: the pup crouches, drops its jaw, springs forward
  on the front legs and snaps the mouth shut just before the forward peak. It is
  not a monster lunge or a bite with visible fangs.
- **It is a ground quadruped.** Idle, Walk and Run keep the planted paws on the
  floor; there is no hover and no separate `Fly` role. Walk is a grounded
  diagonal-pair trot and Run is a bouncier, larger-stride bound.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value.
- Rest paws touch the ground plane; object origin is at the paws; scale is
  `1.0`.
- Size: **0.802 m high × 1.136 m long × 0.386 m wide** (Godot AABB).
- Source mesh `wolf shell`: **2,552 vertices**, **5,008 triangles**, no n-gons.
- Rig `Wolf`: **17 bones**. Six flat-colour material slots, no textures.
- Exported game file:
  [`assets/models/monsters/wolf.glb`](../assets/models/monsters/wolf.glb)
  (351,220 bytes).

## Rig and materials

The skeleton is:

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

The legs sit on their own root branches, and each leg has a separate paw bone so
Walk and Run can counter-rotate the paws while the leg swings. The top ring of
each leg is partly blended to Body so the limbs emerge from the barrel. Neck and
Head carry the curious look, pounce, flinch and death droop; Jaw opens the
mouth for Attack; EarL/EarR add the ear swivels and flop; Tail1/Tail2 carry the
bushy tail follow-through. There is no separate snout bone.

Weights were assigned manually. The final QA pass reports no unweighted
vertices, no vertices above four influences, no n-gons, no non-manifold edges,
no loose geometry and no degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Glossy eyes, nose and dark mouth interior |
| `Basalt` | Charcoal ear tips, socks, paws and tail tip |
| `Glaze` | Ash-grey body, neck, head, muzzle, legs, tail base and outer ears |
| `Inlay` | Cream lower jaw, chin, chest bib and belly underside |
| `Moonstone` | Pale eye glints |
| `Soul` | Narrow rosy inner-ear strips |

UVs exist but are intentionally unused because the asset is untextured. The
QA report's accepted warning is the ~95.7% UV overlap from those unused UVs; no
bake is planned.

## Animation clips

All clips are in-place at 30 fps. Idle, Walk and Run loop; Attack, Hit and Death
are one-shots. Attack and Hit return to the rest stance, while Death settles to
the floor and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Gentle breathing, curious head look, ear swivels, a small jaw movement and a happy tail swish. Paws stay planted. |
| `Walk` | 0–36 | 1.2 s | Loop | Grounded diagonal-pair trot with flat, counter-rotated paws, a little body roll and tail bounce. |
| `Run` | 0–24 | 0.8 s | Loop | Faster bounding bound: front and hind pairs alternate, with more lift, a forward lean and a streaming tail. |
| `Attack` | 0–30 | 1.0 s | One-shot | Playful pounce: crouch, gape, forward root lunge, front paws lifting and a snap shut before the forward peak. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Short knocked-back flinch with head/neck recoil, ear flick and tail lag; returns to rest. |
| `Death` | 0–50 | 1.67 s | One-shot | Jolts, topples onto the left flank with tucked legs, bounces, twitches, settles and holds. |

The five clips beyond Idle map to the standard `PopulationActor` roles `walk`,
`run`, `attack`, `hit` and `die`; Idle is `idle`. No separate ground or flight
role is needed. The `Loop`/`One-shot` column is the intended role playback
policy; glTF itself has no loop flag, and the existing actor sets its
Idle/Walk/Run tracks to loop when it binds a model. No spawner or actor code has
been pointed at the wolf yet.

The source actions key all 17 bones. glTF export optimizes constant channels, so
the Godot clips contain only the changing tracks. Idle, Walk and Run loop
cleanly with no pop. The loop checker's seam notes on Attack and Hit are
expected for one-shots: both clips begin and end at rest. Death is not a loop.

The per-frame floor check keeps all four paws and the body out of the floor.
Idle, Walk and Run reach exactly **0.000 m** on every frame. Attack has no floor
penetration and lifts by at most **0.0168 m** at frame 19 as the pup springs
forward; Hit lifts by at most **0.0093 m**. Death is briefly airborne during the
fast topple (the lowest vertex is **0.298 m** above the floor at frame 18) and
settles with its lowest vertex **0.00094 m** above the floor at the end. No clip
falls measurably through the floor. Walk and Run use local leg corrections and
swing lift rather than a root bounce, so a planted paw stays on the ground while
the other steps.

## Verification

- Final static asset QA: **pass**, no errors. The only warning is the unused-UV
  overlap noted above. The source keeps Idle unmuted at frame 0 and is grounded,
  so the QA `ground_z` is **0.0**.
- Material stills plus random-colour and wire review sheets were inspected:
  no detached/floating parts, z-fighting, inverted normals or topology errors.
  The eyes, glints, nose, ears, jaw, chest bib, legs, paws and tail are
  attached.
- Fresh-Blender GLB reimport: **6 clips**, **17 bones**, 5,008 triangles and six
  material slots. No unweighted vertices or vertices over four influences.
- The GLB JSON contains one mesh with six primitives, one skin with 17 joints
  and six clips; there are no textures, images or cameras.
- Godot runtime check through [`scripts/glb_util.gd`](../scripts/glb_util.gd)
  reports one `AnimationPlayer` with `Attack`, `Death`, `Hit`, `Idle`, `Run` and
  `Walk`; lengths **1.0 s, 1.667 s, 0.5 s, 3.6 s, 0.8 s and 1.2 s**; one
  `Skeleton3D` with 17 bones; and one mesh with six surfaces and an AABB of
  `0.386 × 0.802 × 1.136 m`. The rig faces Godot **+Z**; in the skeleton test
  Root is at `(0, 0.400, -0.040)`, Head at `(0, 0.600, 0.285)`, PawFL at
  `(0.105, 0.060, 0.155)`, PawBL at `(0.115, 0.060, -0.225)` and Tail1 at
  `(0, 0.450, -0.270)`.
- The final `.glb` loads through the project's raw-GLB fallback without a
  committed `.glb.import` sidecar. Opening the project in the editor can still
  generate that sidecar normally.
- The approved meadow mole, meadow duck, meadow bee, meadow lamb, meadow
  piglet, meadow deer and meadow peacock were left frozen. Isolated rebuilds
  from the current generator reproduced all seven approved GLBs byte-for-byte,
  and the wolf rebuilt to the delivered GLB byte-for-byte.

## Deliberately not in this pass

- No starter-town spawn points or population map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the `Attack` clip is ready, but nothing triggers it.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No separate flyer/hover role or additional ground-crawl clips.
- No town/city population changes.

For a later combat pass, likely starting values are `foot_offset = 0`,
`model_height = 0.80`, `body_radius ≈ 0.24`, `yaw_offset = 0`,
`attack_duration = 1.0` and `impact_delay ≈ 0.63`. A short reach and low damage
would fit this starter mob; those numbers are not wired yet. Do not add a hover
or root-height offset on top of the clips: all ground clips already contain
their own floor compensation.

## Build and regenerate

The asset is generated by
[`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py) on top of the
shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- wolf
```

The build writes `art/starter_fauna/wolf.blend` and
`assets/models/monsters/wolf.glb`. The source blend keeps all six actions as
NLA tracks (Idle unmuted), so mute the tracks before inspecting an individual
action. The hero, face and side stills in this document are rendered at Idle
frame 27.

The same generator still builds the existing meadow mole, meadow duck, meadow
bee, meadow lamb, meadow piglet, meadow deer and meadow peacock with `-- mole`,
`-- duck`, `-- bee`, `-- lamb`, `-- pig`, `-- deer` and `-- peacock`; isolated
rebuilds were checked to produce their approved GLBs byte-for-byte.

## Review images

![Meadow wolf face close-up](../art/starter_fauna/wolf_face.png)

![Meadow wolf side view](../art/starter_fauna/wolf_side.png)

![Meadow wolf animation contact sheet](../art/starter_fauna/wolf_actions.png)

The motion preview below is a Workbench render of all six clips, sampled at
half rate for fast review; the authored clips are 30 fps. The hero, face and
side stills and the contact-sheet key frames are EEVEE renders.

![Meadow wolf motion preview](../art/starter_fauna/wolf_preview.gif)
