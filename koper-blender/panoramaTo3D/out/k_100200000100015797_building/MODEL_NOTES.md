# Building 100200000100015797 — LiDAR / orthophoto reconstruction

**Job:** `k_100200000100015797_building`  
**Cadastre:** 3 storeys, 1870, stone (`kamen`), 165.8 m²  
**Building frame:** origin ENU `(-3.48, 8.23)`, rotation `(0.916358, -0.400359)`  
**Survey mode:** LiDAR + orthophoto only. There is no target panorama in the handoff.

This building was built with the project's own `models/` recipe format, the
`facade_completion` window pattern and the `building-fit` roof assessment. The
matching is intentionally conservative: the roof and massing are fitted to the
survey; the unseen facade treatment is explicitly inferred.

## What is from the survey

- Footprint, wall lines, base datum and the `N`, `S`, `W`, `XW` and `XE` roof
  planes were fitted to the LiDAR crop.
- The roof reads as a main N/S gable with a west hip, an east skew gable at the
  party edge, and a broad cross-gable on the street (N) side. The main ridge is
  about 20.6–20.7 m.
- The chimney, the four roof-light positions and the measured string-course
  band near 14.3 m come from the survey/orthophoto.
- The roof-light **positions** are observed; their low glazed curbs, frames and
  mullions are inferred.

## What is inferred

- All facades are treated as unseen (`observed_walls` is empty).
- 32 windows are inferred from reference building `100200000100015698` (same
  three-storey pre-1900 masonry type): N 12, W 6, S 12, E 2. Width 0.85 m,
  height 1.32 m, bay pitch 2.95 m.
- Two facade window rows fit below the measured eave. The cadastre's third
  storey is interpreted as the attic in the roof, lit by the four observed roof
  lights. No target photograph exists to verify a gable-window row; the street
  gable above the two rows is therefore left plain rather than inventing
  openings.
- Lime plaster, weathered low base, stone sills/heads and the stone band at
  about 14.3 m; tile module, ridge/hip caps, chimney construction and roof-light
  curbs. The cadastre says stone structure; exposed stone and the exact render
  colour are unverified.
- The party wall with `100200000100015805` is left blank.
- Interior floors, stairs and rooms are not modelled.

The ground-floor datum is uncertain because the site slopes. The lowest
adjacent ground is about 8.7 m; the walls extend down to 8.4 m so the block can
be embedded in terrain. Floor levels are `[10.70, 14.30, 17.40]` m.

## Outputs

| File | Notes |
|---|---|
| `lod0.glb` | 10,285 triangles, 9 materials |
| `lod1.glb` | 3,613 triangles |
| `lod3.glb` | 633 triangles |
| `k_100200000100015797_building.glb` | master / render package, 1,273 triangles |
| `building-fit.json` | `failed=false`, 0 issues, roof delta -0.02 m, MAD 0.03 m, 172/172 cells |
| `manifest.json` | survey, facade completion, materials and inferred list |
| `previews/` | final Blender renders, review sheet and live-scene copy |

Validation: 0 overlapping coplanar faces, 0 suspect inward faces in every LOD,
0 non-finite values in all GLB JSON. Blender asset QA on the imported LOD0:
**pass=true, 0 errors**. Remaining warnings are the project's expected
unwelded flat-face construction (duplicate vertices per face) and the fact that
the georeferenced asset's lowest point is 8.4 m, not the preview ground at
10.0 m.

## Live Blender scene

`previews/koper_15797_live_preview.blend` is a copy saved from the running
Blender instance. It keeps the original default `Scene`; the active scene is
`Koper_100200000100015797_LOD0`.

- Collections: `Koper_15797_Asset`, `Koper_15797_Context`,
  `Koper_15797_Presentation`.
- Asset root: `Koper_15797_BUILDING`; 9 mesh objects named
  `SM_Koper_15797_*`.
- Cameras: `CAM_Koper_15797_Hero` (north/west high 3/4, active),
  `CAM_Koper_15797_Street`, `CAM_Koper_15797_WestOblique`,
  `CAM_Koper_15797_RearSW`, `CAM_Koper_15797_Aerial`.
- Lighting: warm key sun from the northeast, cool fill from the southwest,
  blue-grey world ambient.
- The context ground is a flat neutral review plane at **z = 10.00 m**; it is
  not surveyed terrain. The building geometry itself remains georeferenced and
  extends to z = 8.40 m.

## Reproduce

From `panoramaTo3D/`:

```bash
MPLCONFIGDIR=/tmp/mpl \
PYTHONPATH=/home/dormage/code/MMO3D2/koper-blender/.deps:. \
python3 -m tools.build k_100200000100015797_building
```

The live preview/review images were rendered in the local Blender 5.3.1
instance through the Blender MCP bridge. The source handoff was treated as
read-only; all generated files are under `/home/dormage/code/MMO3D2`.

## Suggested next checks

1. Obtain target street/panorama photography. If it shows attic windows in the
   street gable, add them as a separate inferred row; the current geometry keeps
   that gable intentionally plain.
2. Confirm the ground-floor datum and facade finish against the measured
   reference row once target photos are available.
3. For city integration, use the 3dkp terrain and the surveyed slope; do not
   treat the flat preview ground as the final site.
