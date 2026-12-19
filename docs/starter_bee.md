# Starter Fauna — Meadow Bee

[Hero still](../art/starter_fauna/bee_hero.png) ·
[Face close-up](../art/starter_fauna/bee_face.png) ·
[Side view](../art/starter_fauna/bee_side.png) ·
[Animation contact sheet](../art/starter_fauna/bee_actions.png) ·
[Motion preview](../art/starter_fauna/bee_preview.gif) ·
[Source blend](../art/starter_fauna/bee.blend) ·
[Game GLB](../assets/models/monsters/bee.glb)

The meadow bee is the third asset in the starter-zone fauna set, following the
[meadow mole](starter_fauna.md) and the [meadow duck](starter_duck.md). It is a
small, round bumblebee meant for the flowers and meadows around the starter
city. This pass is **modelling, rig and animation only**. It does not add
starter-town spawns, roster entries, AI, combat values, collision, navigation
or server content. Those belong to the later population pass.

See also: [Meadow Lamb](starter_lamb.md), the fourth starter-fauna asset,
[Meadow Piglet](starter_pig.md), the fifth, [Meadow Deer](starter_deer.md), the
sixth, [Meadow Peacock](starter_peacock.md), the seventh,
[Meadow Wolf](starter_wolf.md), the eighth, and the
[Meadow Bear family](starter_bears.md), the ninth entry (three linked assets),
and the [Meadow Elephant family](starter_elephants.md), the tenth entry
(three linked assets).

![Meadow bee hero still](../art/starter_fauna/bee_hero.png)

## Design and scale

- Chubby, round-bodied bumblebee with warm golden fuzz, chestnut bands across
  the waist and abdomen, pale cream wings with honey-gold rims, large glossy
  eyes, rosy cheek blobs, dark antennae with cream ball tips, six banded legs
  and a long tapered stinger.
- Deliberately non-threatening: Idle is calm, and Attack is a short defensive
  startle-sting rather than a monster lunge.
- **It is a flyer.** Idle is a stationary wing-buzz hover, Walk and Run are
  slow and fast forward hover flight, and Death drops to the ground. The generic
  actor has no separate `Fly` role, so these standard locomotion clips carry the
  hover themselves. There is no ground-walk clip in this pass.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value.
- Rest legs touch the ground plane; object origin is at the feet; scale is
  `1.0`. The hover is baked into the armature root in Idle, Walk and Run.
- Size: **0.457 m high × 0.898 m long × 0.890 m wide** including the spread
  wings.
- Source mesh `bee shell`: **1,098 vertices**, **2,096 triangles**, no n-gons.
- Rig `Bee`: **17 bones**. Six flat-colour material slots, no textures.
- Exported game file: [`assets/models/monsters/bee.glb`](../assets/models/monsters/bee.glb)
  (283,504 bytes).

## Rig and materials

The skeleton is:

```text
Root
  Body
    Head
      AntennaL
      AntennaR
    Abdomen → Stinger
    WingL, WingR, HindL, HindR
    LegFL, LegFR, LegML, LegMR, LegBL, LegBR
```

The four wing bones are independent, and the six legs are single-bone limbs
under Body. The separate `Abdomen` and `Stinger` bones let Attack curl the tail
under the body and drive the stinger forward. All weights were assigned by
hand. The final QA pass reports no unweighted vertices, no vertices above four
influences, no n-gons, no non-manifold edges, no loose geometry and no
degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Eyes and the pointed stinger tip |
| `Basalt` | Chestnut abdomen/waist bands, antenna stalk and leg segments |
| `Glaze` | Golden fuzz on the thorax and abdomen |
| `Inlay` | Pale golden face, wing rims, antenna ball tips, leg bands, stinger base |
| `Moonstone` | Wing membranes and eye glints |
| `Soul` | Rosy cheek blush |

UVs exist but are intentionally unused because the asset is untextured. The
QA report's accepted warning is ~99.59% UV overlap; no bake is planned.

## Animation clips

All clips are in-place at 30 fps; only the root's vertical hover channel moves.
Attack, Hit and Death are one-shots. Attack and Hit return to the hover pose,
while Death settles to the floor and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Stationary wing-buzz hover with a gentle vertical bob, head look, antenna and abdomen sway. |
| `Walk` | 0–36 | 1.2 s | Loop | Slow forward hover flight; slight forward lean, wing buzz and trailing legs. This is aerial, not a ground waddle. |
| `Run` | 0–24 | 0.8 s | Loop | Faster, more forward-leaning hover flight with a quicker wingbeat and tucked legs. |
| `Attack` | 0–30 | 1.0 s | One-shot | Startle/rear-up with the abdomen raised, then the abdomen curls under and snaps the stinger forward and down. The root lifts during the strike so the stinger sweeps clear of the floor. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Short knocked-back flinch with kicking legs and splayed/buzzing wings; ends at hover. |
| `Death` | 0–50 | 1.67 s | One-shot | Wings stop, the bee drops and rolls onto its side, tucks the down-side wing, curls its legs, bounces once and holds. |

The bee's core beats — flying, stinging and dying — map to Idle/Walk/Run,
Attack and Death. Hit is included because `PopulationActor` looks for the six
case-insensitive roles `idle`, `walk`, `run`, `attack`, `hit` and `die`. The
`Loop`/`One-shot` column is the intended role playback policy; glTF itself has
no loop flag, and the existing actor sets its Idle/Walk/Run tracks to loop when
it binds a model. No spawner or actor code has been pointed at the bee yet.

The source actions key all 17 bones. glTF export optimizes constant channels,
so the Godot clips contain only the changing tracks. Idle, Walk and Run loop
cleanly with no pop. The loop checker's seam notes on Attack and Hit are
expected for one-shots: both clips begin and end at the hover pose.

All six clips pass the per-frame ground check with nothing below the floor. The
lowest points are Idle 0.095 m, Walk 0.079 m, Run 0.082 m, Attack 0.005 m, Hit
0.115 m and Death 0.0003 m. The loops are intentionally airborne; the Attack
stinger and Death's settled side reach nearly to the floor without penetrating
it.

## Verification

- Final static asset QA: **pass**, no errors. The warnings are the unused-UV
  overlap noted above and a source `ground_z` of **0.1225 m**. The latter is the
  intended Idle frame-0 hover: the source blend keeps Idle active when it is
  saved, and the rest mesh is grounded. The Death clip settles to the floor.
- Random-angle and wire review sheets were inspected: no detached/floating
  parts or topology errors. The tapered stinger, wing roots, antennae and all
  six legs are attached.
- Fresh-Blender GLB reimport: **6 clips**, **17 bones**, 2,096 triangles and six
  material slots. The exported glTF contains only the Bee armature hierarchy
  and the `bee shell` mesh; nothing extra is in the scene.
- Godot runtime check through [`scripts/glb_util.gd`](../scripts/glb_util.gd)
  reports one `AnimationPlayer` with `Attack`, `Death`, `Hit`, `Idle`, `Run` and
  `Walk`; lengths **1.0 s, 1.667 s, 0.5 s, 3.6 s, 0.8 s and 1.2 s**; one
  `Skeleton3D` with 17 bones; one mesh with six surfaces and an AABB of
  `0.890 × 0.457 × 0.898 m`. The rig faces Godot **+Z**; Head is at +0.155 Z
  and Stinger at -0.385 Z in the skeleton test.
- The final `.glb` loads through the project's raw-GLB fallback without a
  committed `.glb.import` sidecar. Opening the project in the editor can still
  generate that sidecar normally.
- The approved meadow mole and meadow duck were left frozen. Isolated rebuilds
  from this generator reproduced both approved GLBs byte-for-byte.

## Deliberately not in this pass

- No starter-town spawn points or population map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the `Attack` clip is a ready defensive sting, but
  nothing triggers it yet.
- No flying controller, altitude state, takeoff/landing clips, or separate
  `Fly` role. A future flyer pass can decide whether the hover belongs in the
  actor or in the clips; the hover is currently baked into Idle/Walk/Run.
- No ground-walk animation. If the bee needs to rest or crawl on the ground in
  town, that is new animation work.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No town/city population changes.

For a later combat pass, likely starting values are `foot_offset = 0`,
`model_height = 0.46`, `body_radius ≈ 0.20` (the body, not the 0.89 m wing
span), `yaw_offset = 0`, `attack_duration = 1.0` and `impact_delay ≈ 0.62`. Do
not add a second hover offset on top of Idle/Walk/Run: the roughly 0.1–0.16 m
hover is already in those clips. A wing-sized selection radius, if the game
uses one, is closer to 0.45 m. These numbers are not wired yet.

## Build and regenerate

The asset is generated by [`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py)
on top of the shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- bee
```

The build writes `art/starter_fauna/bee.blend` and
`assets/models/monsters/bee.glb`. The source blend keeps all six actions as NLA
tracks (Idle unmuted), so mute the tracks before inspecting an individual
action. The source opens at Idle frame 0, which is the 0.1225 m hover position;
the hero, face and side stills in this document are rendered at Idle frame 27.

The same generator still builds the existing meadow mole and meadow duck with
`-- mole` and `-- duck`; isolated rebuilds were checked to produce their
approved GLBs byte-for-byte.

## Review images

![Meadow bee face close-up](../art/starter_fauna/bee_face.png)

![Meadow bee side view](../art/starter_fauna/bee_side.png)

![Meadow bee animation contact sheet](../art/starter_fauna/bee_actions.png)

The motion preview below is a Workbench render of all six clips, sampled at
half rate for fast review; the authored clips are 30 fps. The hero, face and
side stills and the contact-sheet key frames are EEVEE renders.

![Meadow bee motion preview](../art/starter_fauna/bee_preview.gif)
