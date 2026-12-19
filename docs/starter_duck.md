# Starter Fauna — Meadow Duck

[Hero still](../art/starter_fauna/duck_hero.png) ·
[Face close-up](../art/starter_fauna/duck_face.png) ·
[Side view](../art/starter_fauna/duck_side.png) ·
[Animation contact sheet](../art/starter_fauna/duck_actions.png) ·
[Motion preview](../art/starter_fauna/duck_preview.gif) ·
[Source blend](../art/starter_fauna/duck.blend) ·
[Game GLB](../assets/models/monsters/duck.glb)

The meadow duck is the second asset in the starter-zone fauna set, following
the [meadow mole](starter_fauna.md). It is a small, round, friendly duckling
meant for the meadows and pond edges around the starter city. This pass is
**modelling, rig and animation only**. It does not add starter-town spawns,
roster entries, AI, combat values, collision, navigation or server content.
Those belong to the later population pass.

See also: [Meadow Bee](starter_bee.md), the third starter-fauna asset,
[Meadow Lamb](starter_lamb.md), the fourth, [Meadow Piglet](starter_pig.md),
the fifth, [Meadow Deer](starter_deer.md), the sixth,
[Meadow Peacock](starter_peacock.md), the seventh,
[Meadow Wolf](starter_wolf.md), the eighth, and the
[Meadow Bear family](starter_bears.md), the ninth entry (three linked assets),
and the [Meadow Elephant family](starter_elephants.md), the tenth entry
(three linked assets).

![Meadow duck hero still](../art/starter_fauna/duck_hero.png)

## Design and scale

- Chubby, round-bodied duckling with warm golden-cream down, a pale cream
  bib and cheeks, chestnut folded wings and tail feathers, a broad flat orange
  bill, large glossy eyes and a small swept-back three-feather head tuft.
- Deliberately non-threatening: no fangs, glow, armour or menacing features.
  The bite is a startled bill-open warning followed by a short forward nip,
  not a monster lunge.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value.
- Feet sit on the ground plane; object origin is at the feet; scale is `1.0`.
- Size: **0.608 m high × 1.071 m long × 0.453 m wide**.
- Source mesh `duck shell`: **1,386 vertices**, **2,656 triangles**, no n-gons.
- Rig `Duck`: **14 bones**. Six flat-colour material slots, no textures.
- Exported game file: [`assets/models/monsters/duck.glb`](../assets/models/monsters/duck.glb)
  (269,544 bytes).

## Rig and materials

The skeleton is:

```text
Root
  Body
    Neck → Head → (Bill, Jaw)
    WingL, WingR
    Tail1 → Tail2
  LegL → FootL
  LegR → FootR
```

The `Bill` and `Jaw` bones are separate so Attack can open the bill and snap it
shut; the short `Neck` → `Head` chain carries the forward nip. Wings and tail
are children of the body, while the legs and webbed feet sit on their own root
branches. Walk and Run counter-rotate the feet against the leg pitch, and
Attack/Hit counter the root and leg so the broad webbed feet stay flat rather
than hinging through the floor.

Weights were assigned manually. The final QA pass reports no unweighted
vertices, no vertices above four influences, no n-gons, no non-manifold edges,
no loose geometry and no degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Eyes, nostrils, mouth interior |
| `Basalt` | Chestnut wing covers, head tuft, central tail feathers |
| `Glaze` | Golden down on body, neck and head |
| `Inlay` | Orange upper and lower bill, legs and webbed feet |
| `Moonstone` | Eye glints, cream bib, cheeks, wing tips, pale side tail feathers |
| `Soul` | Pink tongue |

UVs exist but are intentionally unused because the asset is untextured. The
QA report's accepted warning is ~98.18% UV overlap; no bake is planned.

## Animation clips

All clips are in-place at 30 fps. Attack, Hit and Death are one-shots; Attack
and Hit return to the rest pose, while Death settles and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Breathing, head/neck looking around, wing and tail fidgets. |
| `Walk` | 0–36 | 1.2 s | Loop | Alternating two-leg waddle with body roll and flat, counter-rotated webbed feet. |
| `Run` | 0–24 | 0.8 s | Loop | Faster, more forward-leaning waddle-run with lifted wings for balance. |
| `Attack` | 0–30 | 1.0 s | One-shot | Startle back with bill open and wings flared, then a short head-first nip; bill snaps shut just before impact. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Short flinch; ends at rest. |
| `Death` | 0–50 | 1.67 s | One-shot | Staggers, topples onto its side with wings splayed, tucks the down-side wing under the body, settles and holds. |

The three requested beats — walking, dying and biting — map to `Walk`, `Death`
and `Attack`. `Idle`, `Run` and `Hit` are included because `PopulationActor`
looks for the six case-insensitive roles `idle`, `walk`, `run`, `attack`, `hit`
and `die`. The `Loop`/`One-shot` column is the intended role playback policy;
glTF itself has no loop flag, and the existing actor sets its Idle/Walk/Run
tracks to loop when it binds a model. No spawner or actor code has been pointed
at the duck yet.

All six clips pass the per-frame ground check with minimum Z at 0.0 and no
floor penetration. Walk and Run stay planted; the Attack hop and Hit flinch
keep the webbed feet clear of the floor, and Death's side flop is framed so
no body part clips the ground after the late wing tuck. Idle, Walk and Run loop
cleanly with no pop. The loop checker's seam notes on Attack and Hit are
expected for one-shots: both clips end at rest.

## Verification

- Final static asset QA: **pass**, no errors. The only warning is the unused-UV
  overlap noted above.
- Random-angle and wire review sheets were inspected: no detached/floating
  parts or topology errors.
- Fresh-Blender GLB reimport: **6 clips**, **14 bones**, 2,656 triangles and six
  material slots. Clip durations survive the 24 fps import conversion.
- Godot runtime check through [`scripts/glb_util.gd`](../scripts/glb_util.gd)
  reports one `AnimationPlayer` with `Attack`, `Death`, `Hit`, `Idle`, `Run` and
  `Walk`; lengths **1.0 s, 1.667 s, 0.5 s, 3.6 s, 0.8 s and 1.2 s**; one
  `Skeleton3D` with 14 bones; one mesh with six surfaces and an AABB of
  `0.453 × 0.608 × 1.071 m`. The GLB contains no extra scene content.
- The final `.glb` loads through the project's raw-GLB fallback without a
  committed `.glb.import` sidecar. Opening the project in the editor can still
  generate that sidecar normally.

## Deliberately not in this pass

- No starter-town spawn points or population map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the `Attack` clip is ready, but nothing triggers it.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No town/city population changes.

For a later combat pass, the likely starting values are `foot_offset = 0`,
`model_height = 0.61`, `body_radius ≈ 0.28`, `yaw_offset = 0`,
`attack_duration = 1.0` and `impact_delay ≈ 0.62`. A short reach and low damage
would fit this mob; those numbers are not wired yet.

## Build and regenerate

The asset is generated by [`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py)
on top of the shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- duck
```

The build writes `art/starter_fauna/duck.blend` and
`assets/models/monsters/duck.glb`. The source blend keeps all six actions as NLA
tracks (Idle unmuted), so mute the tracks before inspecting an individual
action.

The same generator still builds the existing meadow mole with `-- mole`; an
isolated rebuild was checked to produce the approved mole GLB byte-for-byte.

## Review images

![Meadow duck face close-up](../art/starter_fauna/duck_face.png)

![Meadow duck animation contact sheet](../art/starter_fauna/duck_actions.png)

The motion preview below is a Workbench render of all six clips, sampled at
half rate for fast review; the authored clips are 30 fps. The hero, face and
side stills and the contact-sheet key frames are EEVEE renders.

![Meadow duck motion preview](../art/starter_fauna/duck_preview.gif)
