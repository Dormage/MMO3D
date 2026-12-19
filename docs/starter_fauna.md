# Starter Fauna — Meadow Mole

[Hero still](../art/starter_fauna/mole_hero.png) ·
[Face close-up](../art/starter_fauna/mole_face.png) ·
[Side view](../art/starter_fauna/mole_side.png) ·
[Animation contact sheet](../art/starter_fauna/mole_actions.png) ·
[Motion preview](../art/starter_fauna/mole_preview.gif) ·
[Source blend](../art/starter_fauna/mole.blend) ·
[Game GLB](../assets/models/monsters/mole.glb)

See also: [Meadow Duck](starter_duck.md), [Meadow Bee](starter_bee.md),
[Meadow Lamb](starter_lamb.md), [Meadow Piglet](starter_pig.md),
[Meadow Deer](starter_deer.md), [Meadow Peacock](starter_peacock.md),
[Meadow Wolf](starter_wolf.md), the [Meadow Bear family](starter_bears.md) and
the [Meadow Elephant family](starter_elephants.md).

![Meadow mole hero still](../art/starter_fauna/mole_hero.png)

The meadow mole is the first of the intended starter-zone fauna set: a small,
friendly, low-tier burrower meant to live on the ground around the starter city.
This pass is **modelling, rig and animation only**. It does not add starter-town
spawns, roster entries, AI, combat values, collision, navigation or server
content. Those belong to the later population pass.

## Design and scale

- Chubby, round-bodied mole with a broad tan whiskered muzzle, large pink nose,
  oversized pink digging forepaws, rounded ears and a stubby pink tail.
- Deliberately non-threatening: no fangs, glow, armour or menacing features.
  The bite is a short blunt nip, not a monster lunge.
- The model faces Blender **-Y**, which becomes **+Z** in the Godot scene. That
  matches the project's `atan2(x, z)` yaw convention, so `yaw_offset = 0` is the
  natural starting value.
- Feet sit on the ground plane; object origin is at the feet; scale is `1.0`.
- Size: **0.603 m high × 1.229 m long × 0.711 m wide**.
- Source mesh `mole shell`: **1,799 vertices**, **3,418 triangles**, no n-gons.
- Rig `Mole`: **17 bones**. Six flat-colour material slots, no textures.
- Exported game file: [`assets/models/monsters/mole.glb`](../assets/models/monsters/mole.glb)
  (328,136 bytes).

## Rig and materials

The skeleton is:

`Root`, `Body`, `Head`, `Snout`, `Jaw`, `EarL`, `EarR`, `LegFL`, `LegFR`,
`LegBL`, `LegBR`, `PawFL`, `PawFR`, `PawBL`, `PawBR`, `Tail1`, `Tail2`.

The four `Paw*` bones are children of their corresponding leg bones. Walk and
Run counter-rotate the paws to keep the soles flat, and Attack/Hit use the same
rule so the big feet do not hinge through the floor.

Weights were assigned manually. The final QA pass reports no unweighted
vertices, no vertices above four influences, no non-manifold edges, no loose
geometry and no degenerate faces.

The six materials are inherited flat-colour slots. They are not textures:

| Material | Used for |
| --- | --- |
| `Obsidian` | Eyes, nostrils, open-mouth interior |
| `Basalt` | Main fur on body, head, outer ears, limbs and tail cuff |
| `Glaze` | Muzzle and cheeks |
| `Inlay` | Pale lower jaw, digging claws, whiskers |
| `Moonstone` | Eye glints |
| `Soul` | Nose, inner ears, paw pads, tongue, tail |

UVs exist but are intentionally unused because the asset is untextured. The
QA report's accepted warning is ~99.18% UV overlap; no bake is planned.

## Animation clips

All clips are in-place at 30 fps and key the complete skeleton, so Godot
one-shots return cleanly to a rest pose.

| Clip | Frames | Time | Playback | Notes |
| --- | --- | --- | --- | --- |
| `Idle` | 0–108 | 3.6 s | Loop | Breathing, sniffing, small head/tail/ear movement. |
| `Walk` | 0–36 | 1.2 s | Loop | Diagonal-pair walk with flat, counter-rotated paws. |
| `Run` | 0–24 | 0.8 s | Loop | Faster, larger-stride version of Walk. |
| `Attack` | 0–30 | 1.0 s | One-shot | Defensive bite: mouth opens, body/root lunges, mouth snaps closed and returns to rest. Peak impact is about **0.63 s** / frame 19. |
| `Hit` | 0–15 | 0.5 s | One-shot | Short flinch; ends at rest. |
| `Death` | 0–50 | 1.67 s | One-shot | Staggers, topples sideways with a brief bounce, settles and holds. |

The brief asked for walking, dying and biting; those map to `Walk`, `Death` and
`Attack`. `Idle`, `Run` and `Hit` are included because `PopulationActor` looks
for the six case-insensitive roles `idle`, `walk`, `run`, `attack`, `hit` and
`die`. The `Loop`/`One-shot` column is the intended role playback policy; glTF
itself has no loop flag, and the existing actor sets its Idle/Walk/Run tracks to
loop when it binds a model. No spawner or actor code has been pointed at the
mole yet.

Walk and Run min-Z checks stay at ground level; Attack and Hit keep the paws out
of the floor during the lunge/flinch. Death's roll and bounce were framed so no
body part clips the ground. Idle, Walk and Run loop cleanly with no pop. The loop
checker's seam notes on Attack and Hit are expected for one-shots: both clips
end at rest.

## Verification

- Final static asset QA: **pass**, no errors. The only warning is the unused-UV
  overlap noted above.
- Random-angle and wire review sheets were inspected: no detached/floating parts
  or topology errors.
- Fresh-Blender GLB reimport: **6 clips**, **17 bones**, 3,418 triangles and six
  material slots. Clip durations survive the 24 fps import conversion.
- Godot runtime check through [`scripts/glb_util.gd`](../scripts/glb_util.gd)
  reports one `AnimationPlayer` with `Attack`, `Death`, `Hit`, `Idle`, `Run` and
  `Walk`; lengths **1.0 s, 1.667 s, 0.5 s, 3.6 s, 0.8 s and 1.2 s**; one
  `Skeleton3D` with 17 bones; one mesh with six surfaces and an AABB of
  `0.711 × 0.603 × 1.229 m`. The GLB contains no extra scene content.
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
`model_height = 0.60`, `body_radius ≈ 0.35`, `yaw_offset = 0`,
`attack_duration = 1.0` and `impact_delay ≈ 0.62`. A short reach and low damage
would fit this mob; those numbers are not wired yet.

## Build and regenerate

The asset is generated by [`tools/build_starter_fauna.py`](../tools/build_starter_fauna.py)
on top of the shared [`tools/fauna_rig.py`](../tools/fauna_rig.py) pipeline:

```bash
# Blender 5.3 in this workspace; the /snap/bin/blender wrapper can fail here.
/snap/blender/7998/blender -b --factory-startup --python-exit-code 1 \
  -P tools/build_starter_fauna.py -- mole
```

The build writes `art/starter_fauna/mole.blend` and
`assets/models/monsters/mole.glb`. The source blend keeps all six actions as NLA
tracks (Idle unmuted), so mute the tracks before inspecting an individual
action.

## Review images

![Meadow mole face close-up](../art/starter_fauna/mole_face.png)

![Meadow mole animation contact sheet](../art/starter_fauna/mole_actions.png)

The motion preview below is a Workbench render of all six clips, sampled at
half rate for fast review; the authored clips are 30 fps. The hero, face and
side stills and the contact-sheet key frames are EEVEE renders.

![Meadow mole motion preview](../art/starter_fauna/mole_preview.gif)
