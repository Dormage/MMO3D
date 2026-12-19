# Starter Fauna — Meadow Deer

[Hero still](../art/starter_fauna/deer_hero.png) ·
[Face close-up](../art/starter_fauna/deer_face.png) ·
[Side view](../art/starter_fauna/deer_side.png) ·
[Animation contact sheet](../art/starter_fauna/deer_actions.png) ·
[Motion preview](../art/starter_fauna/deer_preview.gif) ·
[Source blend](../art/starter_fauna/deer.blend) ·
[Game GLB](../assets/models/monsters/deer.glb)

The meadow deer is the sixth asset in the starter-zone fauna set, following the
[meadow mole](starter_fauna.md), the [meadow duck](starter_duck.md), the
[meadow bee](starter_bee.md), the [meadow lamb](starter_lamb.md) and the
[meadow piglet](starter_pig.md). It is a young, friendly antlered deer meant
for the spring meadows around the starter city. This pass is **modelling, rig
and animation only**. It does not add starter-town spawns, roster entries, AI,
combat values, collision, navigation, server content or city population. Those
belong to the later population pass.

See also: [Meadow Mole](starter_fauna.md), [Meadow Duck](starter_duck.md),
[Meadow Bee](starter_bee.md), [Meadow Lamb](starter_lamb.md),
[Meadow Piglet](starter_pig.md), [Meadow Peacock](starter_peacock.md),
[Meadow Wolf](starter_wolf.md), the [Meadow Bear family](starter_bears.md) and
the [Meadow Elephant family](starter_elephants.md).

![Meadow deer hero still](../art/starter_fauna/deer_hero.png)

## Design and scale

- Young meadow deer with a warm fawn-brown coat, a cream muzzle and six cream
  oval spots (three per flank), dark nose leather, large glossy eyes, tall
  leaf-shaped ears with pink inner petals, short forked bone-coloured antlers,
  long slender legs, dark cloven hooves and a raised white tail flag.
- Deliberately non-threatening: no fangs, glow, armour or extra horns. The
  short antlers are the only threat, and Attack is a snorty, springy
  antler-first headbutt rather than a bite or a brutal gore.
- **It is a ground quadruped.** Idle, Walk and Run keep at least one hoof on the
  floor; there is no hover and no separate `Fly` role. Walk is a grounded
  diagonal-pair trot and Run is a bouncier, larger-stride grounded bound in
  which the front and hind pairs alternate.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value.
- Rest hooves touch the ground plane; object origin is at the feet; scale is
  `1.0`.
- Size: **0.968 m high × 0.971 m long × 0.417 m wide**.
- Source mesh `deer shell`: **2,782 vertices**, **5,396 triangles**, no n-gons.
- Rig `Deer`: **17 bones**. Six flat-colour material slots, no textures.
- Exported game file:
  [`assets/models/monsters/deer.glb`](../assets/models/monsters/deer.glb)
  (415,176 bytes).

## Rig and materials

The skeleton is:

```text
Root
  Body
    Neck → Head
      Snout
      EarL, EarR
    Tail1 → Tail2
  LegFL → HoofFL
  LegFR → HoofFR
  LegBL → HoofBL
  LegBR → HoofBR
```

The legs sit on their own root branches, and each leg has a separate hoof bone
so Walk and Run can counter-rotate the hooves while the leg swings. The top
ring of each leg is partly blended to Body so the limbs emerge from the barrel.
Head, neck, ear, snout and tail bones carry the sniffing, ear-flop, headbutt and
tail flag. The separate `Snout` bone gives Idle its nosy sniff and gives Attack
a small snout wiggle before the lunge. The short forked antlers are rigidly
weighted to Head; there are no separate antler bones.

Weights were assigned manually. The final QA pass reports no unweighted
vertices, no vertices above four influences, no n-gons, no non-manifold edges,
no loose geometry and no degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Glossy eyes and nostril dots |
| `Basalt` | Dark nose leather and cloven hooves |
| `Glaze` | Main fawn coat over the body, neck, head, legs and outer ears |
| `Inlay` | Cream muzzle, six flank spots and raised white tail |
| `Moonstone` | Bone-coloured short antlers and eye glints |
| `Soul` | Pink inner-ear petals |

UVs exist but are intentionally unused because the asset is untextured. The
QA report's accepted warning is the ~98.2% UV overlap from those unused UVs;
no bake is planned.

## Animation clips

All clips are in-place at 30 fps. Idle, Walk and Run loop; Attack, Hit and Death
are one-shots. Attack and Hit return to the rest stance, while Death settles to
the floor and holds its final pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Calm breathing, a curious look, a nosy snout sniff, ear swivels and a slow tail flag. All four hooves stay on the ground. |
| `Walk` | 0–36 | 1.2 s | Loop | Grounded diagonal-pair trot: front-left and back-right land together while the other pair lifts; body bob, ear lag and tail follow-through. |
| `Run` | 0–24 | 0.8 s | Loop | Faster bouncier grounded bound: front and hind pairs alternate, with a larger body bob, stronger ear flop and a livelier tail flag. |
| `Attack` | 0–30 | 1.0 s | One-shot | Snorty wind-up with a body wiggle and snout sniff, then the root springs forward as the neck and head dip and the antlers lead the headbutt. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Short knocked-back flinch with head/neck recoil, ear flare, snout lag and tail lag; returns to the rest stance. |
| `Death` | 0–50 | 1.67 s | One-shot | Jolts, wheels over and topples quickly onto the left flank, folds the legs under, folds the down-side ear clear of the floor, settles and holds. |

The five clips beyond Idle map to the standard `PopulationActor` roles
`walk`, `run`, `attack`, `hit` and `die`; Idle is `idle`. No separate ground or
flight role is needed. The `Loop`/`One-shot` column is the intended role
playback policy; glTF itself has no loop flag, and the existing actor sets its
Idle/Walk/Run tracks to loop when it binds a model. No spawner or actor code has
been pointed at the deer yet.

The source actions key all 17 bones. glTF export optimizes constant channels, so
the Godot clips contain only the changing tracks. Idle, Walk and Run loop
cleanly with no pop. The loop checker's seam notes on Attack and Hit are
expected for one-shots: both clips begin and end at rest.

The per-frame floor check keeps Idle, Walk, Run, Attack and Hit on the floor.
Idle, Walk and Run reach exactly **0.000 m** on every frame. Attack has no
floor penetration and lifts by at most **0.0089 m** at frame 14 as it springs
into the lunge; Hit deviates by at most **0.0005 m**. Death is briefly airborne
during the fast topple (the lowest vertex is 0.096 m above the floor at frame
14) and settles with the body side about **0.0002 m** above the floor at the
end. No clip falls measurably through the floor. Walk and Run have no hover
frames: their root carries a small counter-bob keyed from the leg arc so the
planted pair remains on the floor while the other pair swings.

## Verification

- Final static asset QA: **pass**, no errors. The only warning is the unused-UV
  overlap noted above. The source keeps Idle unmuted at frame 0 and is grounded,
  so the QA `ground_z` is **0.0**.
- Multi-angle solid and wire review sheets were inspected: no detached/floating
  parts, z-fighting, inverted normals or topology errors. The eyes, nostrils,
  muzzle, ears, antlers, legs, hooves and tail are all attached.
- Fresh-Blender GLB reimport: **6 clips**, **17 bones**, 5,396 triangles and six
  material slots. The GLB JSON contains one mesh with six primitives, one skin
  with 17 joints and the six clips; there are no textures, images or cameras.
- Godot runtime check through [`scripts/glb_util.gd`](../scripts/glb_util.gd)
  reports one `AnimationPlayer` with `Attack`, `Death`, `Hit`, `Idle`, `Run` and
  `Walk`; lengths **1.0 s, 1.667 s, 0.5 s, 3.6 s, 0.8 s and 1.2 s**; one
  `Skeleton3D` with 17 bones; and one mesh with six surfaces and an AABB of
  `0.417 × 0.968 × 0.971 m`. The rig faces Godot **+Z**; in the skeleton test
  Root is at `(0, 0.458, -0.04)`, Head at `(0, 0.678, 0.31)`, HoofFL at
  `(0.105, 0.083, 0.13)` and Tail2 at `(0, 0.628, -0.37)`.
- The final `.glb` loads through the project's raw-GLB fallback without a
  committed `.glb.import` sidecar. Opening the project in the editor can still
  generate that sidecar normally.
- The approved meadow mole, meadow duck, meadow bee, meadow lamb and meadow
  piglet were left frozen. Isolated rebuilds from the current generator
  reproduced all five approved GLBs byte-for-byte, and the deer rebuilt to the
  delivered GLB byte-for-byte.

## Deliberately not in this pass

- No starter-town spawn points or population map entries.
- No roster/species entry, stats, loot, respawn timer or combat tuning.
- No passive-until-hit AI: the `Attack` clip is ready, but nothing triggers it.
- No collision shape, navigation footprint, LOD chain or client/server sync.
- No separate flyer/hover role or additional ground-crawl clips.
- No town/city population changes.

For a later combat pass, likely starting values are `foot_offset = 0`,
`model_height = 0.97`, `body_radius ≈ 0.27`, `yaw_offset = 0`,
`attack_duration = 1.0` and `impact_delay ≈ 0.63`. A short reach and low damage
would fit this starter mob; those numbers are not wired yet. Do not add a hover
or root-height offset on top of the clips: all ground clips already contain their
own floor compensation.

## Build and regenerate

The asset is generated by
[`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py) on top of the
shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- deer
```

The build writes `art/starter_fauna/deer.blend` and
`assets/models/monsters/deer.glb`. The source blend keeps all six actions as NLA
tracks (Idle unmuted), so mute the tracks before inspecting an individual
action. The hero, face and side stills in this document are rendered at Idle
frame 27.

The same generator still builds the existing meadow mole, meadow duck, meadow
bee, meadow lamb and meadow piglet with `-- mole`, `-- duck`, `-- bee`, `-- lamb`
and `-- pig`; isolated rebuilds were checked to produce their approved GLBs
byte-for-byte.

## Review images

![Meadow deer face close-up](../art/starter_fauna/deer_face.png)

![Meadow deer side view](../art/starter_fauna/deer_side.png)

![Meadow deer animation contact sheet](../art/starter_fauna/deer_actions.png)

The motion preview below is a Workbench render of all six clips, sampled at
half rate for fast review; the authored clips are 30 fps. The hero, face and
side stills and the contact-sheet key frames are EEVEE renders.

![Meadow deer motion preview](../art/starter_fauna/deer_preview.gif)
