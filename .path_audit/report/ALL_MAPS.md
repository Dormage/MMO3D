# Client WASD vs server navigation — all-map audit

Read-only audit of the production client navigation mesh, the real client `CharacterBody3D` controller/collision, and the production server `MovementPlanner::route`. No map, navigation file, collision asset, or game code was changed.

This directory is the index. Each linked map report lists every accepted and rejected candidate with origin/destination, server path, real client track, and case images.

## Map summary

| Map | Candidate patches | Accepted | Rejected | A | B | High | Med | Minor | Server nodes | Client nav cells | Navmesh-only cells | Server-only cells | Server links | Large no-contact areas (cells) | Report |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| town | 49 | 48 | 1 | 48 | 0 | 2 | 2 | 44 | 199187 | 201482 | 2300 | 0 | 1 | 3 (570) | [index](town/index.md) |
| island | 203 | 198 | 5 | 197 | 1 | 5 | 97 | 96 | 108982 | 109906 | 924 | 0 | 0 | 0 (0) | [index](island/index.md) |
| pines | 173 | 131 | 42 | 131 | 0 | 6 | 76 | 49 | 219447 | 221544 | 2100 | 0 | 0 | 11 (1431) | [index](pines/index.md) |
| graveyard | 87 | 45 | 42 | 44 | 1 | 6 | 15 | 24 | 175014 | 176774 | 1762 | 2 | 1 | 1 (20) | [index](graveyard/index.md) |
| wetlands | 15 | 7 | 8 | 7 | 0 | 1 | 0 | 6 | 166051 | 166306 | 258 | 0 | 1 | 0 (0) | [index](wetlands/index.md) |
| desert | 8 | 5 | 3 | 5 | 0 | 0 | 0 | 5 | 214337 | 216316 | 1983 | 0 | 0 | 1 (27) | [index](desert/index.md) |
| ruins2 | 61 | 30 | 31 | 30 | 0 | 1 | 5 | 24 | 199872 | 200389 | 521 | 0 | 0 | 0 (0) | [index](ruins2/index.md) |
| sobioor | 2 | 2 | 0 | 2 | 0 | 2 | 0 | 0 | 180354 | 180379 | 26 | 0 | 0 | 0 (0) | [index](sobioor/index.md) |
| dragon_lair | 13 | 13 | 0 | 10 | 3 | 0 | 1 | 12 | 9809 | 10012 | 203 | 0 | 1 | 0 (0) | [index](dragon_lair/index.md) |
| **Total** | **611** | **479** | **132** | **474** | **5** | **23** | **196** | **260** |  |  |  |  | **4** | **16 (2048)** |  |

`A` = the direct client walk stays within 0.5 m of the client navigation mesh (clean server-only gap at the audit's 0.5 m grid). `B` = the direct walk also crosses a client-navmesh hole larger than 0.5 m; still a real WASD/server difference, but also a client-side navmesh/collision issue. `Server-only` is the number of server graph nodes not matched to the client navmesh at 0.80 m vertical delta; a small number can be a local client-mesh hole. `Large no-contact areas` are client-navmesh regions with no server node in or immediately beside them; they are structural findings, not all counted as local detour cases.

## What counts as a case

1. The production client navmesh covers a 0.5 m cell that the production server graph does not contain (matched at a 0.80 m vertical delta because Recast raises navmesh surfaces above the collision floor).
2. Client collision still supports the cell.
3. The patch has server-node contacts on at least two sides, and the selected A/B straight segment actually crosses the patch.
4. The real client controller can walk from A toward B without navigation-server pathfinding, reaches B in 3D, does not fall off a cliff, and its track actually enters the missing cells.
5. The production server planner returns a route from A to B that is longer than the real client walk by more than 0.25 m.

One representative A/B pair is reported per connected missing patch. The audit deliberately does **not** reject a route just because it is narrow.

## What was found

- The server graph is a subset of the client navmesh on most maps (for example, `town` and `pines` previously looked like thousands of mismatches at a 0.30 m height tolerance; at 0.80 m they are zero server-only nodes). The remaining gaps are cells the exporter/scanline/clearance/component pruning omitted.

- **The server floor-ray height window is a concrete, fixable data loss mechanism.** `tools/export_navigation.gd:177-187` casts a floor ray only from `+0.36` to `-0.72 m` below the baked navmesh. Recast raises the exported client navmesh above the collision floor; the desert check found covered cells never exceed a **0.715 m** offset, while all 192 client-only cells with offset **>0.720 m** are server-absent. 37 accepted cases (286 cells) have a floor probe that missed the floor entirely; `ruins2` has 28/30 cases and `town-002` has 189/204 cells. The audit's own missing-cell probe uses the same window, so its 'no clearance blocker' label is **inconclusive for these height-window cells**.

- **Clearance is the second mechanism and the largest single-detour cause.** 61 of 479 accepted cases (57 all-clearance, 4 mixed) have exporter-capsule-blocked cells. The production exporter clearance capsule is radius 0.34 m and height 1.38 m, while the player capsule is radius 0.30 m and height 1.70 m. A 4 cm wider server footprint drops a 0.5 m doorway and can disconnect the graph; `town-001` (0.5 m passage, +48.6 m) is the clearest. Clearance dominates `town` (47 of 48) and `wetlands` (4 of 7). The audit deliberately keeps narrow cases.

- The remaining no-clearance cases point at navmesh sampling, scanline connectivity, seam handling, or spawn-component pruning. The large island/pines/dragon cases (198, 130, 13 accepted) have no floor-ray misses; their missing cells are on open ground, pit rims, or floor-grid strips. `graveyard-001` (111 cells, +29.8 m) is a cliff-edge rim; `island-001..005` are crystal-pit rims; `dragon_lair` strips follow x=25.0 and other floor seams.

- Edge/corner cells are also lost at valid client-navmesh boundaries. The 3D review shows the top graveyard case is a cliff rim, not a building; several island/pines cases are narrow but physically walkable rims.

- The client navmesh contains large regions with no server node at all. Those are listed in each map report and in the structural table below; they are not all covered by local A/B cases.

- The server parses the exported navigation links but the pathfinder never uses them. The client navmesh export uses links to stitch regions; this is a plausible source of seam detours and structural disconnections.


## High-priority cases across maps

| Map | Case | Class | A (x,z;y) | B (x,z;y) | Server | Client walk | Extra vs walk | Missing cells | Clearance | 2D | 3D |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| town | town-001 | A | (-12.2,40.2;-0.00) | (-13.2,39.8;-0.00) | 49.4 m | 0.8 m | +48.6 m | 1 | all_clearance | [overview](town/cases/town-001_overview.png) / [detail](town/cases/town-001_detail.png) | [3D](../review/3d/town-001_3d_top.png) |
| graveyard | graveyard-001 | A | (99.8,-104.8;2.49) | (100.2,-108.2;3.69) | 33.1 m | 3.3 m | +29.8 m | 111 | no_clearance | [overview](graveyard/cases/graveyard-001_overview.png) / [detail](graveyard/cases/graveyard-001_detail.png) | [3D](../review/3d/graveyard-001_3d_top.png) |
| graveyard | graveyard-002 | A | (-18.2,-42.2;-0.06) | (-17.2,-41.8;-0.04) | 25.9 m | 0.8 m | +25.0 m | 7 | no_clearance | [overview](graveyard/cases/graveyard-002_overview.png) / [detail](graveyard/cases/graveyard-002_detail.png) | [3D](../review/3d/graveyard-002_3d_top.png) |
| sobioor | sobioor-001 | A | (-52.2,13.2;0.00) | (-51.2,13.8;0.00) | 24.2 m | 0.8 m | +23.3 m | 2 | no_clearance | [overview](sobioor/cases/sobioor-001_overview.png) / [detail](sobioor/cases/sobioor-001_detail.png) | [3D](../review/3d/sobioor-001_3d_top.png) |
| town | town-002 | A | (90.8,-123.8;-3.36) | (83.2,-122.8;-3.42) | 25.7 m | 7.3 m | +18.4 m | 204 | partial_clearance | [overview](town/cases/town-002_overview.png) / [detail](town/cases/town-002_detail.png) | [3D](../review/3d/town-002_3d_top.png) |
| graveyard | graveyard-003 | A | (-23.8,-100.2;1.34) | (-22.2,-100.2;1.20) | 17.4 m | 1.2 m | +16.2 m | 3 | partial_clearance | [overview](graveyard/cases/graveyard-003_overview.png) / [detail](graveyard/cases/graveyard-003_detail.png) | [3D](../review/3d/graveyard-003_3d_top.png) |
| sobioor | sobioor-002 | A | (15.8,-41.8;2.89) | (14.8,-42.8;2.46) | 16.4 m | 1.2 m | +15.3 m | 1 | no_clearance | [overview](sobioor/cases/sobioor-002_overview.png) / [detail](sobioor/cases/sobioor-002_detail.png) | [3D](../review/3d/sobioor-002_3d_top.png) |
| wetlands | wetlands-001 | A | (14.8,-102.2;1.43) | (13.2,-100.8;1.55) | 13.7 m | 1.8 m | +11.8 m | 2 | no_clearance | [overview](wetlands/cases/wetlands-001_overview.png) / [detail](wetlands/cases/wetlands-001_detail.png) | [3D](../review/3d/wetlands-001_3d_top.png) |
| graveyard | graveyard-004 | A | (46.2,-4.8;0.10) | (45.8,-4.2;0.08) | 12.1 m | 0.4 m | +11.7 m | 3 | no_clearance | [overview](graveyard/cases/graveyard-004_overview.png) / [detail](graveyard/cases/graveyard-004_detail.png) | [3D](../review/3d/graveyard-004_3d_top.png) |
| island | island-001 | A | (-112.8,53.8;6.00) | (-111.8,54.2;6.00) | 12.4 m | 0.8 m | +11.6 m | 1 | no_clearance | [overview](island/cases/island-001_overview.png) / [detail](island/cases/island-001_detail.png) | [3D](../review/3d/island-001_3d_top.png) |
| island | island-002 | A | (8.8,85.8;3.00) | (7.8,86.2;3.00) | 11.3 m | 0.8 m | +10.5 m | 1 | no_clearance | [overview](island/cases/island-002_overview.png) / [detail](island/cases/island-002_detail.png) | [3D](../review/3d/island-002_3d_top.png) |
| island | island-003 | A | (16.2,-58.2;0.00) | (17.2,-57.8;0.00) | 9.9 m | 0.8 m | +9.1 m | 1 | no_clearance | [overview](island/cases/island-003_overview.png) / [detail](island/cases/island-003_detail.png) | [3D](../review/3d/island-003_3d_top.png) |
| pines | pines-001 | A | (-47.2,104.2;1.30) | (-47.2,105.2;1.45) | 9.4 m | 0.7 m | +8.7 m | 4 | no_clearance | [overview](pines/cases/pines-001_overview.png) / [detail](pines/cases/pines-001_detail.png) | [3D](../review/3d/pines-001_3d_top.png) |
| island | island-004 | A | (-124.2,114.8;6.00) | (-124.2,116.8;6.00) | 10.4 m | 1.7 m | +8.7 m | 4 | no_clearance | [overview](island/cases/island-004_overview.png) / [detail](island/cases/island-004_detail.png) | [3D](../review/3d/island-004_3d_top.png) |
| pines | pines-002 | A | (38.2,23.2;2.00) | (37.8,23.8;2.00) | 8.1 m | 0.4 m | +7.7 m | 1 | no_clearance | [overview](pines/cases/pines-002_overview.png) / [detail](pines/cases/pines-002_detail.png) | [3D](../review/3d/pines-002_3d_top.png) |
| island | island-005 | A | (14.2,54.8;3.00) | (12.2,55.8;3.00) | 9.1 m | 2.0 m | +7.1 m | 4 | no_clearance | [overview](island/cases/island-005_overview.png) / [detail](island/cases/island-005_detail.png) | [3D](../review/3d/island-005_3d_top.png) |
| graveyard | graveyard-005 | A | (34.8,114.8;0.05) | (34.2,115.8;0.05) | 7.9 m | 1.1 m | +6.8 m | 3 | all_clearance | [overview](graveyard/cases/graveyard-005_overview.png) / [detail](graveyard/cases/graveyard-005_detail.png) | [3D](../review/3d/graveyard-005_3d_top.png) |
| pines | pines-003 | A | (-105.8,-77.2;3.38) | (-104.8,-76.8;3.33) | 6.9 m | 0.8 m | +6.1 m | 2 | no_clearance | [overview](pines/cases/pines-003_overview.png) / [detail](pines/cases/pines-003_detail.png) | [3D](../review/3d/pines-003_3d_top.png) |
| pines | pines-004 | A | (-121.8,-91.2;6.23) | (-120.8,-90.8;5.92) | 6.9 m | 0.9 m | +6.0 m | 1 | no_clearance | [overview](pines/cases/pines-004_overview.png) / [detail](pines/cases/pines-004_detail.png) | [3D](../review/3d/pines-004_3d_top.png) |
| graveyard | graveyard-006 | A | (33.8,108.2;0.05) | (32.8,109.2;0.05) | 7.4 m | 1.5 m | +6.0 m | 3 | all_clearance | [overview](graveyard/cases/graveyard-006_overview.png) / [detail](graveyard/cases/graveyard-006_detail.png) | [3D](../review/3d/graveyard-006_3d_top.png) |
| pines | pines-005 | A | (-74.2,-5.2;2.57) | (-73.2,-5.2;2.76) | 6.4 m | 0.7 m | +5.7 m | 1 | no_clearance | [overview](pines/cases/pines-005_overview.png) / [detail](pines/cases/pines-005_detail.png) | [3D](../review/3d/pines-005_3d_top.png) |
| pines | pines-006 | A | (63.2,65.8;6.43) | (62.8,66.8;6.61) | 6.5 m | 0.8 m | +5.7 m | 2 | no_clearance | [overview](pines/cases/pines-006_overview.png) / [detail](pines/cases/pines-006_detail.png) | [3D](../review/3d/pines-006_3d_top.png) |
| ruins2 | ruins2-001 | A | (88.2,43.8;4.14) | (89.2,44.2;3.78) | 6.3 m | 0.9 m | +5.4 m | 3 | no_clearance | [overview](ruins2/cases/ruins2-001_overview.png) / [detail](ruins2/cases/ruins2-001_detail.png) | [3D](../review/3d/ruins2-001_3d_top.png) |

## 3D review of the high-priority cases

Top-down 3D images of every high-priority case are in `../review/3d/`. They are orthographic views from above (A/B, the real client track, the server route, and the missing cells are drawn). They are not a full game-client first-person view.

- `town-001`: confirmed 0.5 m building-to-building passage; the direct walk is through the gap, not through either building. This is the narrow-clearance case the audit deliberately keeps.

- `graveyard-001`: the 3D view shows a **cliff/chasm rim**, not a building. The client walk follows the rim; owner should decide whether that rim is intended walkable, but the route does not cross a building.

- `graveyard-002`: the 3D view shows a **large fallen tree/root** at the path tip. The real walk squeezes past/over the tip; flag for the big-tree rule before counting.

- `pines-002`: the missing cell is under a **large tree canopy**. Both capsule probes are clear at the cell centre, but the visual is a tree-overlap flag and needs owner review.

- `island-001..005`: narrow crystal-pit rim/ledge shortcuts; no tree/building crossed, but intended walkability of the rims should be confirmed.

- `town-002`: a large open-ground server gap near blue crystal vegetation, with 189/204 cells flagged as height-window suspects.

- `ruins2-001`: path-junction inside corner; all 3 cells are height-window suspects.


## Client-navmesh holes (Category B) cases

| Map | Case | A | B | Server | Client walk | Extra | Missing cells | Evidence |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| island | island-016 | (-85.2,-110.2) | (-88.2,-108.8) | 5.9 m | 3.1 m | +2.9 m | 5 | [overview](island/cases/island-016_overview.png) / [detail](island/cases/island-016_detail.png) |
| graveyard | graveyard-007 | (-12.2,-30.8) | (-25.2,-35.8) | 18.1 m | 13.9 m | +4.2 m | 137 | [overview](graveyard/cases/graveyard-007_overview.png) / [detail](graveyard/cases/graveyard-007_detail.png) |
| dragon_lair | dragon_lair-007 | (16.2,20.8) | (10.2,23.2) | 7.9 m | 6.2 m | +1.7 m | 18 | [overview](dragon_lair/cases/dragon_lair-007_overview.png) / [detail](dragon_lair/cases/dragon_lair-007_detail.png) |
| dragon_lair | dragon_lair-008 | (31.8,-9.2) | (26.8,-6.8) | 6.9 m | 5.3 m | +1.6 m | 14 | [overview](dragon_lair/cases/dragon_lair-008_overview.png) / [detail](dragon_lair/cases/dragon_lair-008_detail.png) |
| dragon_lair | dragon_lair-009 | (16.8,18.8) | (21.2,16.2) | 6.4 m | 4.8 m | +1.6 m | 11 | [overview](dragon_lair/cases/dragon_lair-009_overview.png) / [detail](dragon_lair/cases/dragon_lair-009_detail.png) |

## Structural findings

### Large client-navmesh areas with no server contact

| Map | Cells | X range | Z range | Y range |
| --- | ---: | --- | --- | --- |
| town | 220 | 10.5..32.5 | -40.5..-31.5 | 0.17..0.17 |
| town | 205 | -31.0..-11.5 | -40.0..-30.5 | 0.17..0.17 |
| town | 145 | -9.5..10.0 | -40.5..-38.0 | 0.17..0.17 |
| pines | 176 | 24.0..33.0 | 24.5..31.0 | 2.12..2.22 |
| pines | 175 | 27.5..37.0 | -39.0..-31.0 | 2.12..2.12 |
| pines | 120 | 97.0..103.0 | 45.5..50.5 | 4.12..4.12 |
| pines | 120 | 83.0..89.0 | -73.5..-68.5 | 7.12..7.12 |
| pines | 120 | -99.0..-93.0 | -11.5..-6.5 | 0.12..0.12 |
| pines | 120 | 27.0..33.0 | 85.5..90.5 | 2.12..2.12 |
| graveyard | 20 | -78.5..-76.5 | -32.5..-28.5 | 0.31..0.41 |
| desert | 27 | -43.5..-42.5 | 18.0..25.5 | 0.20..0.20 |

### Exported navigation links (parsed by the server, unused by pathfinding)

| Map | Links |
| --- | ---: |
| town | 1 |
| island | 0 |
| pines | 0 |
| graveyard | 1 |
| wetlands | 1 |
| desert | 0 |
| ruins2 | 0 |
| sobioor | 0 |
| dragon_lair | 1 |

## Cause mix (accepted cases)

| Map | All missing cells rejected by exporter capsule | Some rejected | No exporter clearance blocker |
| --- | ---: | ---: | ---: |
| town | 47 | 1 | 0 |
| island | 0 | 0 | 198 |
| pines | 1 | 0 | 130 |
| graveyard | 4 | 2 | 39 |
| wetlands | 4 | 0 | 3 |
| desert | 0 | 0 | 5 |
| ruins2 | 1 | 1 | 28 |
| sobioor | 0 | 0 | 2 |
| dragon_lair | 0 | 0 | 13 |

## Floor-ray misses / height-window suspects

The exporter's floor ray (`+0.36/-0.72`) and the audit's missing-cell probe share the same window. Where the ray misses, `floor_y` equals the navmesh height and the clearance probes are run above the real floor. These cases are **not cleared** by the current probe; they are flagged for a wider-window recheck. The desert evidence (covered cells max offset 0.715 m; all 192 client-only cells >0.720 m absent) is the calibration.

| Map | Cases with floor-ray-missed cells | Missing cells where the floor ray missed |
| --- | ---: | ---: |
| town | 1 | 189 |
| island | 0 | 0 |
| pines | 0 | 0 |
| graveyard | 3 | 39 |
| wetlands | 1 | 1 |
| desert | 4 | 5 |
| ruins2 | 28 | 52 |
| sobioor | 0 | 0 |
| dragon_lair | 0 | 0 |

## Borderline review flags

These are flags for human/3D review, not automatic rejects. The real controller walk passed every accepted case. A player-blocked cell means the full player capsule overlaps something at that 0.5 m cell centre; the walk can still pass the cell edge. A client-navmesh gap > 0 means the sampled track left the rasterised client navmesh by up to 0.5 m (Category A tolerance); a 0.5 m grid can show this for interpolation between cell centres.

| Map | Accepted | Cases with a player-capsule-blocked missing-cell centre | Cases with any exporter-blocked cell | Category A cases with client-navmesh gap > 0 | Floor-ray-missed cases (height-window suspects) |
| --- | ---: | ---: | ---: | ---: | ---: |
| town | 48 | 5 | 48 | 0 | 1 |
| island | 198 | 1 | 0 | 87 | 0 |
| pines | 131 | 32 | 1 | 84 | 0 |
| graveyard | 45 | 8 | 6 | 20 | 3 |
| wetlands | 7 | 2 | 4 | 1 | 1 |
| desert | 5 | 1 | 0 | 0 | 4 |
| ruins2 | 30 | 1 | 2 | 3 | 28 |
| sobioor | 2 | 1 | 0 | 1 | 0 |
| dragon_lair | 13 | 0 | 0 | 8 | 0 |

## Client-navmesh stitching versus exported server links

The client navmesh is divided into parts and stitched with internal navigation links. The server `.nav` exports a separate link list (and its pathfinder does not use it). When the server has no link across a client stitch, a client-reachable island can be server-unreachable.

| Map | Client navmesh parts | Client stitch links | Exported server links | Large no-contact areas |
| --- | ---: | ---: | ---: | ---: |
| town | 2 | 1 | 1 | 3 |
| island | 1 | 0 | 0 | 0 |
| pines | 12 | 11 | 0 | 11 |
| graveyard | 2 | 1 | 1 | 1 |
| wetlands | 2 | 1 | 1 | 0 |
| desert | 1 | 0 | 0 | 1 |
| ruins2 | 1 | 0 | 0 | 0 |
| sobioor | 3 | 2 | 0 | 0 |
| dragon_lair | 2 | 1 | 1 | 0 |

## Audit method and calibration

- Full maps are scanned at 0.5 m cells, not sampled quadrants. Every physically supported client-navmesh cell absent from the server graph is clustered, and every straddling server-node pair is scored.

- The client navmesh is exported with the production flags and production readiness checks, and **without** `nopop`. Static town services/furniture remain in the client collision/controller test; only population, combat, and city guards are disabled. Passing `nopop` to validation would remove static town furniture and produce false shortcuts.

- Direct walk validation uses the real client controller, requires a 3D endpoint and no cliff fall, requires the track to enter the missing cells, and compares the client walk length with the actual production server route.

- The shipped server `.nav` files are current: `town` and `pines` were re-exported with `tools/export_navigation.gd` and were byte-identical. Source-stamp hashes match the current sources.

- The server graph is sampled from the client navmesh but is not identical to it. Recast raises navmesh vertices above the collision floor; matching at 0.30 m produced false gaps. At 0.80 m the server graph is a clean subset on `town`/`pines` and nearly so on `graveyard` (2 local cells).


## Suggested fixes (not applied)

These are audit findings, not changes to the project. Start with the smallest changes that explain the largest detours:

1. **Widen the server exporter floor ray / fix Recast height snapping.** Raise the `+0.36/-0.72` window in `tools/export_navigation.gd` and the audit probe to cover the observed Recast offset (>=0.80 m), then re-export. This alone targets `town-002` (189/204 cells), 28/30 `ruins2` cases, most `desert` cases, and the 3 `graveyard` height-window cases.

2. Align the server exporter clearance capsule with the real player capsule (or verify the intended margin) and test narrow doorways. The 4 cm radius difference explains the high-priority single-cell disconnections such as `town-001`.

3. Make server pathfinding use the exported client navigation links, or stitch the server graph across the same seams. The server currently reads links but ignores them; `pines` has 11 client stitch links and 0 server links, leaving 11 client-only islands unreachable.

4. Investigate the remaining scanline/sampling/height-selection/seam losses (`island`, `pines`, `dragon_lair` floor-grid strips) only after the height window and clearance are fixed.

5. Review the large no-contact client-navmesh regions and cliff/pit/tree-rim cases with the map owners; some may be intentional client padding or the client navmesh may be too permissive.


## Excluded / duplicated maps

- `arena`: no `scenes/region_arena.tscn`; not a playable exported region in this checkout.
- `dragon_lair_review`: review duplicate of `dragon_lair`; audited once as `dragon_lair`.

## Files

- Per-map reports: `report/<region>/index.md`.
- Machine-readable case index: `report/all_cases.csv` and `report/all_cases.json`.
- Full per-case data and images: `report/<region>/cases/<case_id>.json`, `_overview.png`, `_detail.png`.
- Raw harness artifacts: `.path_audit/<region>_*.json`, `.log`, `physical.tsv`, `navmesh/*.json`.
