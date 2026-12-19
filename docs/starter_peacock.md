# Starter Fauna — Meadow Peacock

[Hero still](../art/starter_fauna/peacock_hero.png) ·
[Face close-up](../art/starter_fauna/peacock_face.png) ·
[Side view](../art/starter_fauna/peacock_side.png) ·
[Animation contact sheet](../art/starter_fauna/peacock_actions.png) ·
[Motion preview](../art/starter_fauna/peacock_preview.gif) ·
[Source blend](../art/starter_fauna/peacock.blend) ·
[Game GLB](../assets/models/monsters/peacock.glb)

The meadow peacock is the seventh asset in the starter-zone fauna set, following
the [meadow mole](starter_fauna.md), the [meadow duck](starter_duck.md), the
[meadow bee](starter_bee.md), the [meadow lamb](starter_lamb.md), the
[meadow piglet](starter_pig.md) and the [meadow deer](starter_deer.md). It is a
proud, friendly display bird meant for the spring meadows around the starter
city. This pass is **modelling, rig and animation only**. It does not add
starter-town spawns, roster entries, AI, combat values, collision, navigation,
server content or city population. Those belong to the later population pass.

The [meadow wolf](starter_wolf.md) follows it as the eighth asset. The
[Meadow Bear family](starter_bears.md) follows as the ninth entry, adding three
linked assets. The [Meadow Elephant family](starter_elephants.md) follows as the tenth
entry, adding the meadow bull, cow and calf.

See also: [Meadow Mole](starter_fauna.md), [Meadow Duck](starter_duck.md),
[Meadow Bee](starter_bee.md), [Meadow Lamb](starter_lamb.md),
[Meadow Piglet](starter_pig.md), [Meadow Deer](starter_deer.md),
[Meadow Wolf](starter_wolf.md), the [Meadow Bear family](starter_bears.md) and the
[Meadow Elephant family](starter_elephants.md).

![Meadow peacock hero still](../art/starter_fauna/peacock_hero.png)

## Design and scale

- Proud, round-bodied peacock with a deep jewel-blue body, neck and head,
  butter-cream eye patches and cheeks, large glossy black eyes with gold
  glints, a short gold horn beak, and a five-stalk crest of gold rods tipped
  with little emerald fan leaves.
- Folded emerald wings with one cream bar each, grey legs and splayed
  three-toed feet with a short rear toe. The display train is seven emerald
  feathers fanned to either side, each carrying a concentric gold, blue and
  black eyespot.
- Deliberately non-threatening: no fangs, glow, armour or extra horns. Attack
  is a proud wing-and-train flare followed by a quick forward peck.
- **It is a ground biped.** Idle, Walk and Run keep at least one foot on the
  floor; there is no hover and no separate `Fly` role. The train is the bird's
  identity, so it stays raised in Idle and Attack, folds partway for Walk and
  Run, and closes before the Death roll.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value.
- Rest feet touch the ground plane; object origin is at the feet; scale is
  `1.0`.
- Size: **0.857 m high × 0.823 m long × 0.802 m wide** (Godot AABB).
- Source mesh `peacock shell`: **2,702 vertices**, **5,200 triangles**, no n-gons.
- Rig `Peacock`: **16 bones**. Six flat-colour material slots, no textures.
- Exported game file:
  [`assets/models/monsters/peacock.glb`](../assets/models/monsters/peacock.glb)
  (436,528 bytes).

## Rig and materials

The skeleton is:

```text
Root
  Body
    Neck → Head
      Beak
      Crest
    WingL, WingR
    TailBase
      TrainL, TrainC, TrainR
  LegL → FootL
  LegR → FootR
```

The legs sit on their own root branches, and each foot has a separate bone so
Walk and Run can keep the toes flat while the leg swings. The top ring of each
leg is partly blended to Body so the limbs emerge from the barrel. Neck, head,
beak and crest carry the look, peck, crest lag and death droop. TailBase carries
the whole train, while the split TrainL/TrainC/TrainR bones fold the fan into
left, centre and right panels and flare it during Attack. The folded wings each
have their own `Wing*` bone for balance and display. The train eyespots move with
the feather panels they sit on.

Weights were assigned manually. The final QA pass reports no unweighted
vertices, no vertices above four influences, no n-gons, no non-manifold edges,
no loose geometry and no degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Glossy eyes and the black centres of the train eyespots |
| `Basalt` | Grey legs and three-toed feet |
| `Glaze` | Blue body, neck and head, and the blue band in each eyespot |
| `Inlay` | Cream eye patches and cheeks, plus the folded-wing bars |
| `Moonstone` | Gold beak, crest stalks, eye glints and eyespot rims |
| `Soul` | Emerald wings, rump, train vanes, crest leaves and eyespot bands |

UVs exist but are intentionally unused because the asset is untextured. The
QA report's accepted warning is the ~99.3% UV overlap from those unused UVs; no
bake is planned.

## Animation clips

All clips are in-place at 30 fps. Idle, Walk and Run loop; Attack, Hit and Death
are one-shots. Attack and Hit return to the rest stance, while Death settles to
the floor and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Calm breathing, curious head look, crest lag and a gentle display-train shimmer. Feet stay planted. |
| `Walk` | 0–36 | 1.2 s | Loop | Grounded alternating step with flat feet; the train is carried half-folded, with body roll and tail bounce. |
| `Run` | 0–24 | 0.8 s | Loop | Longer, faster stride with a forward body lean, wings held out for balance and a more tightly folded train. |
| `Attack` | 0–30 | 1.0 s | One-shot | Proud display flare of wings and train, a wind-up, then a short root lunge and a downward head-first peck. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Short knocked-back flinch with head/neck recoil, crest lag and a train shiver; returns to rest. |
| `Death` | 0–50 | 1.67 s | One-shot | Jolts, closes the train before rolling, topples onto the left flank, tucks the down-side wing and legs, settles and holds. |

The five clips beyond Idle map to the standard `PopulationActor` roles `walk`,
`run`, `attack`, `hit` and `die`; Idle is `idle`. No separate ground or flight
role is needed. The `Loop`/`One-shot` column is the intended role playback
policy; glTF itself has no loop flag, and the existing actor sets its
Idle/Walk/Run tracks to loop when it binds a model. No spawner or actor code has
been pointed at the peacock yet.

The source actions key all 16 bones. glTF export optimizes constant channels, so
the Godot clips contain only the changing tracks. Idle, Walk and Run loop
cleanly with no pop. The loop checker's seam notes on Attack and Hit are
expected for one-shots: both clips begin and end at rest.

The per-frame floor check keeps Idle, Walk, Run, Attack and Hit on the floor.
Idle, Walk and Run reach exactly **0.000 m** on every frame. Attack has no floor
penetration and lifts by at most **0.0068 m** at frame 19 as it springs into the
peck; Hit deviates by at most **0.0025 m**. Death is briefly airborne during the
fast topple (the lowest vertex is **0.151 m** above the floor at frame 20) and
settles with its lowest vertex **0.00002 m** above the floor at the end. No clip
falls measurably through the floor. Walk and Run do not use a root bounce:
each leg applies a small local correction from the foot's forward offset, then
adds swing lift. That keeps the planted foot on the ground while the other
steps.

## Verification

- Final static asset QA: **pass**, no errors. The only warning is the unused-UV
  overlap noted above. The source keeps Idle unmuted at frame 0 and is grounded,
  so the QA `ground_z` is **0.0**.
- Multi-angle solid, random and wire review sheets were inspected: no
  detached/floating parts, z-fighting, inverted normals or topology errors. The
  eyes, face patches, beak, crest, wings, fan, legs, toes and eyespots are all
  attached.
- Fresh-Blender GLB reimport: **6 clips**, **16 bones**, 5,200 triangles and six
  material slots. No unweighted vertices or vertices over four influences.
- The GLB JSON contains one mesh with six primitives, one skin with 16 joints
  and six clips; there are no textures, images or cameras.
- Godot runtime check through [`scripts/glb_util.gd`](../scripts/glb_util.gd)
  reports one `AnimationPlayer` with `Attack`, `Death`, `Hit`, `Idle`, `Run` and
  `Walk`; lengths **1.0 s, 1.667 s, 0.5 s, 3.6 s, 0.8 s and 1.2 s**; one
  `Skeleton3D` with 16 bones; and one mesh with six surfaces and an AABB of
  `0.802 × 0.857 × 0.823 m`. The rig faces Godot **+Z**; in the skeleton test
  Root is at `(0, 0.272, -0.03)`, Head at `(0, 0.572, 0.22)`, FootL at
  `(0.080, 0.032, -0.025)` and TailBase at `(0, 0.312, -0.22)`.
- The final `.glb` loads through the project's raw-GLB fallback without a
  committed `.glb.import` sidecar. Opening the project in the editor can still
  generate that sidecar normally.
- The approved meadow mole, meadow duck, meadow bee, meadow lamb, meadow piglet
  and meadow deer were left frozen. Isolated rebuilds from the current generator
  reproduced all six approved GLBs byte-for-byte, and the peacock rebuilt to the
  delivered GLB byte-for-byte.

## Deliberately not in this pass

- No starter-town spawn points or population map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the `Attack` clip is ready, but nothing triggers it.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No separate flyer/hover role or additional ground-crawl clips.
- No town/city population changes.

For a later combat pass, likely starting values are `foot_offset = 0`,
`model_height = 0.86`, `body_radius ≈ 0.30`, `yaw_offset = 0`,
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
  -P tools/build_starter_fauna.py -- peacock
```

The build writes `art/starter_fauna/peacock.blend` and
`assets/models/monsters/peacock.glb`. The source blend keeps all six actions as
NLA tracks (Idle unmuted), so mute the tracks before inspecting an individual
action. The hero, face and side stills in this document are rendered at Idle
frame 27.

The same generator still builds the existing meadow mole, meadow duck, meadow
bee, meadow lamb, meadow piglet and meadow deer with `-- mole`, `-- duck`,
`-- bee`, `-- lamb`, `-- pig` and `-- deer`; isolated rebuilds were checked to
produce their approved GLBs byte-for-byte.

## Review images

![Meadow peacock face close-up](../art/starter_fauna/peacock_face.png)

![Meadow peacock side view](../art/starter_fauna/peacock_side.png)

![Meadow peacock animation contact sheet](../art/starter_fauna/peacock_actions.png)

The motion preview below is a Workbench render of all six clips, sampled at
half rate for fast review; the authored clips are 30 fps. The hero, face and
side stills and the contact-sheet key frames are EEVEE renders.

![Meadow peacock motion preview](../art/starter_fauna/peacock_preview.gif)
