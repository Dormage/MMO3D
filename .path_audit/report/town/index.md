# Navigation audit — town

Read-only audit of `town` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/town.nav`
- SHA-256: `7da0547bee109d6da1b13142b698d2acf7405359297fdbcc475685ca07217fbd`
- Server navigation links exported: 1 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **48** (high 2, medium 2, minor 44)
- Category A (direct walk stays on the client navmesh except the candidate patch): **48**
- Category B (direct walk also crosses a hole in the client navmesh): **0**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 2300 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

The client exported 1 navigation link(s). The server parser reads these into `NavigationMap`, but the server pathfinder never uses them. This can break exactly the seams the client navigation mesh was stitched across.

- Link (-11.451, -37.138, 0.173) <-> (-11.451, -36.388, 0.173) (bidirectional: True)

The following large client-navigation areas have no server node in or immediately beside them (within one cell and 0.95 m vertically). They are not local detour cases, but they may be fully inaccessible to server pathing. They need review to decide whether they are intended walkable space or client navigation padding.

| Cells | X range | Z range | Y range |
| ---: | --- | --- | --- |
| 220 | 10.5..32.5 | -40.5..-31.5 | 0.17..0.17 |
| 205 | -31.0..-11.5 | -40.0..-30.5 | 0.17..0.17 |
| 145 | -9.5..10.0 | -40.5..-38.0 | 0.17..0.17 |

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [town-001](#town-001) | A | High | (-12.2, 40.2; -0.00) | (-13.2, 39.8; -0.00) | 49.4 m | 0.8 m | 1.1 m | +48.6 m | 1 | [overview](cases/town-001_overview.png) / [detail](cases/town-001_detail.png) |
| [town-002](#town-002) | A | High | (90.8, -123.8; -3.36) | (83.2, -122.8; -3.42) | 25.7 m | 7.3 m | 7.6 m | +18.4 m | 204 | [overview](cases/town-002_overview.png) / [detail](cases/town-002_detail.png) |
| [town-003](#town-003) | A | Medium | (92.8, -35.2; 0.03) | (91.8, -34.8; -0.05) | 3.2 m | 0.9 m | 1.1 m | +2.3 m | 1 | [overview](cases/town-003_overview.png) / [detail](cases/town-003_detail.png) |
| [town-004](#town-004) | A | Medium | (-114.8, -48.8; -1.38) | (-115.8, -48.2; -1.37) | 3.2 m | 1.0 m | 1.1 m | +2.3 m | 1 | [overview](cases/town-004_overview.png) / [detail](cases/town-004_detail.png) |
| [town-005](#town-005) | A | Minor | (-40.2, 71.8; 0.77) | (-39.2, 72.2; 0.76) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/town-005_overview.png) / [detail](cases/town-005_detail.png) |
| [town-006](#town-006) | A | Minor | (-95.2, -50.8; -2.73) | (-94.2, -50.2; -2.77) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/town-006_overview.png) / [detail](cases/town-006_detail.png) |
| [town-007](#town-007) | A | Minor | (5.8, -109.2; 0.49) | (4.8, -109.8; 0.53) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/town-007_overview.png) / [detail](cases/town-007_detail.png) |
| [town-008](#town-008) | A | Minor | (49.8, -100.8; -1.04) | (50.8, -100.2; -1.06) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/town-008_overview.png) / [detail](cases/town-008_detail.png) |
| [town-009](#town-009) | A | Minor | (-53.8, -34.2; 0.60) | (-52.8, -33.8; 0.57) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/town-009_overview.png) / [detail](cases/town-009_detail.png) |
| [town-010](#town-010) | A | Minor | (16.2, -75.8; -1.31) | (15.2, -76.8; -1.13) | 2.7 m | 1.1 m | 1.4 m | +1.6 m | 1 | [overview](cases/town-010_overview.png) / [detail](cases/town-010_detail.png) |
| [town-011](#town-011) | A | Minor | (-25.2, 108.2; -0.28) | (-24.8, 109.2; -0.42) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/town-011_overview.png) / [detail](cases/town-011_detail.png) |
| [town-012](#town-012) | A | Minor | (105.8, 65.2; 0.40) | (104.8, 66.2; 0.35) | 2.7 m | 1.1 m | 1.4 m | +1.6 m | 1 | [overview](cases/town-012_overview.png) / [detail](cases/town-012_detail.png) |
| [town-013](#town-013) | A | Minor | (50.2, -3.2; 0.00) | (50.8, -1.2; -0.01) | 3.5 m | 1.9 m | 2.1 m | +1.6 m | 3 | [overview](cases/town-013_overview.png) / [detail](cases/town-013_detail.png) |
| [town-014](#town-014) | A | Minor | (53.8, 1.8; -0.07) | (53.2, 2.8; -0.09) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/town-014_overview.png) / [detail](cases/town-014_detail.png) |
| [town-015](#town-015) | A | Minor | (119.2, 69.2; -2.13) | (120.2, 69.8; -2.35) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/town-015_overview.png) / [detail](cases/town-015_detail.png) |
| [town-016](#town-016) | A | Minor | (56.2, -66.8; 0.83) | (55.8, -67.8; 0.83) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/town-016_overview.png) / [detail](cases/town-016_detail.png) |
| [town-017](#town-017) | A | Minor | (-94.8, 109.8; 1.24) | (-94.2, 110.8; 1.50) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/town-017_overview.png) / [detail](cases/town-017_detail.png) |
| [town-018](#town-018) | A | Minor | (11.8, -108.8; 0.43) | (11.2, -107.2; 0.28) | 3.0 m | 1.5 m | 1.6 m | +1.5 m | 2 | [overview](cases/town-018_overview.png) / [detail](cases/town-018_detail.png) |
| [town-019](#town-019) | A | Minor | (53.8, -2.8; -0.07) | (53.8, -1.8; -0.07) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-019_overview.png) / [detail](cases/town-019_detail.png) |
| [town-020](#town-020) | A | Minor | (110.2, 112.2; 0.79) | (110.2, 113.2; 0.84) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-020_overview.png) / [detail](cases/town-020_detail.png) |
| [town-021](#town-021) | A | Minor | (-42.2, 42.8; 0.34) | (-42.2, 41.8; 0.29) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-021_overview.png) / [detail](cases/town-021_detail.png) |
| [town-022](#town-022) | A | Minor | (-67.8, -53.8; -1.79) | (-67.8, -52.8; -1.60) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-022_overview.png) / [detail](cases/town-022_detail.png) |
| [town-023](#town-023) | A | Minor | (-46.2, 94.8; 0.87) | (-45.2, 94.8; 0.91) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-023_overview.png) / [detail](cases/town-023_detail.png) |
| [town-024](#town-024) | A | Minor | (71.8, 90.8; -0.76) | (70.8, 90.8; -0.83) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-024_overview.png) / [detail](cases/town-024_detail.png) |
| [town-025](#town-025) | A | Minor | (43.8, -55.8; -0.64) | (42.8, -55.8; -0.66) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-025_overview.png) / [detail](cases/town-025_detail.png) |
| [town-026](#town-026) | A | Minor | (100.8, -75.2; 1.08) | (101.8, -75.2; 0.93) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-026_overview.png) / [detail](cases/town-026_detail.png) |
| [town-027](#town-027) | A | Minor | (-21.8, -58.2; 1.25) | (-21.8, -57.2; 1.24) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-027_overview.png) / [detail](cases/town-027_detail.png) |
| [town-028](#town-028) | A | Minor | (52.8, 25.8; -0.28) | (52.8, 26.8; -0.30) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-028_overview.png) / [detail](cases/town-028_detail.png) |
| [town-029](#town-029) | A | Minor | (47.8, -11.2; 0.00) | (47.8, -10.2; 0.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-029_overview.png) / [detail](cases/town-029_detail.png) |
| [town-030](#town-030) | A | Minor | (-19.2, -11.2; -0.00) | (-19.2, -10.2; -0.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-030_overview.png) / [detail](cases/town-030_detail.png) |
| [town-031](#town-031) | A | Minor | (-23.2, -5.2; -0.00) | (-23.2, -4.2; -0.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-031_overview.png) / [detail](cases/town-031_detail.png) |
| [town-032](#town-032) | A | Minor | (-47.2, 36.2; 0.18) | (-48.2, 36.2; 0.22) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-032_overview.png) / [detail](cases/town-032_detail.png) |
| [town-033](#town-033) | A | Minor | (-100.2, 25.2; -0.90) | (-100.2, 26.2; -0.86) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-033_overview.png) / [detail](cases/town-033_detail.png) |
| [town-034](#town-034) | A | Minor | (60.8, -64.8; 1.30) | (60.8, -63.8; 1.20) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-034_overview.png) / [detail](cases/town-034_detail.png) |
| [town-035](#town-035) | A | Minor | (79.2, 85.8; 0.35) | (79.2, 86.8; 0.24) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-035_overview.png) / [detail](cases/town-035_detail.png) |
| [town-036](#town-036) | A | Minor | (52.2, 58.8; 0.53) | (52.2, 57.8; 0.41) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-036_overview.png) / [detail](cases/town-036_detail.png) |
| [town-037](#town-037) | A | Minor | (57.2, 45.8; -0.17) | (57.2, 46.8; -0.09) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-037_overview.png) / [detail](cases/town-037_detail.png) |
| [town-038](#town-038) | A | Minor | (-118.2, 70.2; 1.84) | (-118.2, 71.2; 1.82) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-038_overview.png) / [detail](cases/town-038_detail.png) |
| [town-039](#town-039) | A | Minor | (94.8, -11.2; -0.43) | (94.8, -12.2; -0.38) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-039_overview.png) / [detail](cases/town-039_detail.png) |
| [town-040](#town-040) | A | Minor | (42.2, -98.8; -1.31) | (42.2, -99.8; -1.24) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-040_overview.png) / [detail](cases/town-040_detail.png) |
| [town-041](#town-041) | A | Minor | (-51.2, -65.2; -0.58) | (-50.2, -65.2; -0.45) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-041_overview.png) / [detail](cases/town-041_detail.png) |
| [town-042](#town-042) | A | Minor | (-55.2, 92.2; 0.09) | (-55.2, 93.2; 0.20) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-042_overview.png) / [detail](cases/town-042_detail.png) |
| [town-043](#town-043) | A | Minor | (4.2, -124.2; 1.93) | (5.8, -124.2; 2.12) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/town-043_overview.png) / [detail](cases/town-043_detail.png) |
| [town-044](#town-044) | A | Minor | (113.2, 74.2; -1.63) | (113.2, 75.2; -1.68) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-044_overview.png) / [detail](cases/town-044_detail.png) |
| [town-045](#town-045) | A | Minor | (-109.8, -6.8; 1.20) | (-109.8, -5.8; 1.12) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-045_overview.png) / [detail](cases/town-045_detail.png) |
| [town-046](#town-046) | A | Minor | (31.8, -123.8; 2.73) | (33.2, -123.8; 2.60) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/town-046_overview.png) / [detail](cases/town-046_detail.png) |
| [town-047](#town-047) | A | Minor | (-3.2, 1.2; -0.00) | (-3.2, 2.2; -0.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/town-047_overview.png) / [detail](cases/town-047_detail.png) |
| [town-048](#town-048) | A | Minor | (18.2, -14.8; 0.00) | (20.2, -14.8; -0.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/town-048_overview.png) / [detail](cases/town-048_detail.png) |

## Cases

### town-001

**Class A** · **Priority:** High · **server extra vs client walk:** +48.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-12.250, z=40.250, y=-0.003
- **Destination B:** x=-13.250, z=39.750, y=-0.002
- **Server route:** 87 waypoints, 49.42 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -13.0..-12.5 in x and 40.0..40.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Buildings_t-1_1. This map also contains a navigation link that the server ignores.

![town-001 overview](cases/town-001_overview.png)

![town-001 detail](cases/town-001_detail.png)

Evidence data: [`cases/town-001.json`](cases/town-001.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-002

**Class A** · **Priority:** High · **server extra vs client walk:** +18.4 m · **missing cells:** 204

- **Map:** `town`
- **Origin A:** x=90.750, z=-123.750, y=-3.360
- **Destination B:** x=83.250, z=-122.750, y=-3.424
- **Server route:** 47 waypoints, 25.69 m, versus 7.57 m straight-line and 7.26 m actual client walk.
- **Client direct walk:** succeeded in 114 physics frames; endpoint distance 0.31 m; track touched 24 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 204. The cluster spans 79.0..90.5 in x and -124.5..-117.0 in z.
- **Likely cause from the current evidence:** The exporter clearance capsule (radius 0.34 m, height 1.38 m) rejects 1/204 cells; the rest are lost by sampling/connectivity or height selection. This map also contains a navigation link that the server ignores.

![town-002 overview](cases/town-002_overview.png)

![town-002 detail](cases/town-002_detail.png)

Evidence data: [`cases/town-002.json`](cases/town-002.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-003

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=92.750, z=-35.250, y=0.026
- **Destination B:** x=91.750, z=-34.750, y=-0.047
- **Server route:** 7 waypoints, 3.21 m, versus 1.12 m straight-line and 0.95 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 92.0..92.5 in x and -35.0..-34.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@537. This map also contains a navigation link that the server ignores.

![town-003 overview](cases/town-003_overview.png)

![town-003 detail](cases/town-003_detail.png)

Evidence data: [`cases/town-003.json`](cases/town-003.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-004

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-114.750, z=-48.750, y=-1.384
- **Destination B:** x=-115.750, z=-48.250, y=-1.368
- **Server route:** 7 waypoints, 3.21 m, versus 1.12 m straight-line and 0.95 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -115.5..-115.0 in x and -48.5..-48.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@273. This map also contains a navigation link that the server ignores.

![town-004 overview](cases/town-004_overview.png)

![town-004 detail](cases/town-004_detail.png)

Evidence data: [`cases/town-004.json`](cases/town-004.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-005

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-40.250, z=71.750, y=0.772
- **Destination B:** x=-39.250, z=72.250, y=0.761
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.90 m actual client walk.
- **Client direct walk:** succeeded in 16 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -40.0..-39.5 in x and 71.5..72.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@461. This map also contains a navigation link that the server ignores.

![town-005 overview](cases/town-005_overview.png)

![town-005 detail](cases/town-005_detail.png)

Evidence data: [`cases/town-005.json`](cases/town-005.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-006

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-95.250, z=-50.750, y=-2.725
- **Destination B:** x=-94.250, z=-50.250, y=-2.774
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.90 m actual client walk.
- **Client direct walk:** succeeded in 16 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -95.0..-94.5 in x and -51.0..-50.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@159. This map also contains a navigation link that the server ignores.

![town-006 overview](cases/town-006_overview.png)

![town-006 detail](cases/town-006_detail.png)

Evidence data: [`cases/town-006.json`](cases/town-006.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-007

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=5.750, z=-109.250, y=0.489
- **Destination B:** x=4.750, z=-109.750, y=0.527
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.93 m actual client walk.
- **Client direct walk:** succeeded in 15 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 5.0..5.5 in x and -110.0..-109.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@193. This map also contains a navigation link that the server ignores.

![town-007 overview](cases/town-007_overview.png)

![town-007 detail](cases/town-007_detail.png)

Evidence data: [`cases/town-007.json`](cases/town-007.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-008

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=49.750, z=-100.750, y=-1.041
- **Destination B:** x=50.750, z=-100.250, y=-1.056
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.93 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 50.0..50.5 in x and -101.0..-100.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@227. This map also contains a navigation link that the server ignores.

![town-008 overview](cases/town-008_overview.png)

![town-008 detail](cases/town-008_detail.png)

Evidence data: [`cases/town-008.json`](cases/town-008.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-009

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-53.750, z=-34.250, y=0.600
- **Destination B:** x=-52.750, z=-33.750, y=0.572
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.93 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -53.5..-53.0 in x and -34.5..-34.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@454. This map also contains a navigation link that the server ignores.

![town-009 overview](cases/town-009_overview.png)

![town-009 detail](cases/town-009_detail.png)

Evidence data: [`cases/town-009.json`](cases/town-009.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-010

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=16.250, z=-75.750, y=-1.313
- **Destination B:** x=15.250, z=-76.750, y=-1.131
- **Server route:** 6 waypoints, 2.71 m, versus 1.41 m straight-line and 1.14 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 15.5..16.0 in x and -76.5..-76.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@171. This map also contains a navigation link that the server ignores.

![town-010 overview](cases/town-010_overview.png)

![town-010 detail](cases/town-010_detail.png)

Evidence data: [`cases/town-010.json`](cases/town-010.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-011

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-25.250, z=108.250, y=-0.281
- **Destination B:** x=-24.750, z=109.250, y=-0.423
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.94 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -25.0..-24.5 in x and 108.5..109.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@351. This map also contains a navigation link that the server ignores.

![town-011 overview](cases/town-011_overview.png)

![town-011 detail](cases/town-011_detail.png)

Evidence data: [`cases/town-011.json`](cases/town-011.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-012

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=105.750, z=65.250, y=0.402
- **Destination B:** x=104.750, z=66.250, y=0.346
- **Server route:** 6 waypoints, 2.71 m, versus 1.41 m straight-line and 1.14 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.27 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 105.0..105.5 in x and 65.5..66.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@523. This map also contains a navigation link that the server ignores.

![town-012 overview](cases/town-012_overview.png)

![town-012 detail](cases/town-012_detail.png)

Evidence data: [`cases/town-012.json`](cases/town-012.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-013

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 3

- **Map:** `town`
- **Origin A:** x=50.250, z=-3.250, y=0.001
- **Destination B:** x=50.750, z=-1.250, y=-0.015
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.95 m actual client walk.
- **Client direct walk:** succeeded in 30 physics frames; endpoint distance 0.32 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 50.0..50.5 in x and -3.0..-1.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Rampart_t1_-1. This map also contains a navigation link that the server ignores.

![town-013 overview](cases/town-013_overview.png)

![town-013 detail](cases/town-013_detail.png)

Evidence data: [`cases/town-013.json`](cases/town-013.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-014

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=53.750, z=1.750, y=-0.070
- **Destination B:** x=53.250, z=2.750, y=-0.085
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.95 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.27 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 53.5..54.0 in x and 2.0..2.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Rampart_t1_0. This map also contains a navigation link that the server ignores.

![town-014 overview](cases/town-014_overview.png)

![town-014 detail](cases/town-014_detail.png)

Evidence data: [`cases/town-014.json`](cases/town-014.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-015

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=119.250, z=69.250, y=-2.130
- **Destination B:** x=120.250, z=69.750, y=-2.354
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.96 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 119.5..120.0 in x and 69.0..69.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@180. This map also contains a navigation link that the server ignores.

![town-015 overview](cases/town-015_overview.png)

![town-015 detail](cases/town-015_detail.png)

Evidence data: [`cases/town-015.json`](cases/town-015.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-016

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=56.250, z=-66.750, y=0.827
- **Destination B:** x=55.750, z=-67.750, y=0.834
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.96 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 55.5..56.0 in x and -67.5..-67.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@203. This map also contains a navigation link that the server ignores.

![town-016 overview](cases/town-016_overview.png)

![town-016 detail](cases/town-016_detail.png)

Evidence data: [`cases/town-016.json`](cases/town-016.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-017

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-94.750, z=109.750, y=1.243
- **Destination B:** x=-94.250, z=110.750, y=1.498
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.96 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -95.0..-94.5 in x and 110.0..110.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@320. This map also contains a navigation link that the server ignores.

![town-017 overview](cases/town-017_overview.png)

![town-017 detail](cases/town-017_detail.png)

Evidence data: [`cases/town-017.json`](cases/town-017.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-018

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 2

- **Map:** `town`
- **Origin A:** x=11.750, z=-108.750, y=0.432
- **Destination B:** x=11.250, z=-107.250, y=0.276
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.51 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 11.5..12.0 in x and -108.5..-107.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@171. This map also contains a navigation link that the server ignores.

![town-018 overview](cases/town-018_overview.png)

![town-018 detail](cases/town-018_detail.png)

Evidence data: [`cases/town-018.json`](cases/town-018.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-019

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=53.750, z=-2.750, y=-0.065
- **Destination B:** x=53.750, z=-1.750, y=-0.067
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 53.5..54.0 in x and -2.5..-2.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Rampart_t1_-1. This map also contains a navigation link that the server ignores.

![town-019 overview](cases/town-019_overview.png)

![town-019 detail](cases/town-019_detail.png)

Evidence data: [`cases/town-019.json`](cases/town-019.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-020

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=110.250, z=112.250, y=0.790
- **Destination B:** x=110.250, z=113.250, y=0.838
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 110.0..110.5 in x and 112.5..113.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@237. This map also contains a navigation link that the server ignores.

![town-020 overview](cases/town-020_overview.png)

![town-020 detail](cases/town-020_detail.png)

Evidence data: [`cases/town-020.json`](cases/town-020.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-021

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-42.250, z=42.750, y=0.341
- **Destination B:** x=-42.250, z=41.750, y=0.287
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -42.5..-42.0 in x and 42.0..42.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@270. This map also contains a navigation link that the server ignores.

![town-021 overview](cases/town-021_overview.png)

![town-021 detail](cases/town-021_detail.png)

Evidence data: [`cases/town-021.json`](cases/town-021.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-022

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-67.750, z=-53.750, y=-1.793
- **Destination B:** x=-67.750, z=-52.750, y=-1.601
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -68.0..-67.5 in x and -53.5..-53.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@310. This map also contains a navigation link that the server ignores.

![town-022 overview](cases/town-022_overview.png)

![town-022 detail](cases/town-022_detail.png)

Evidence data: [`cases/town-022.json`](cases/town-022.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-023

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-46.250, z=94.750, y=0.869
- **Destination B:** x=-45.250, z=94.750, y=0.909
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -46.0..-45.5 in x and 94.5..95.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@461. This map also contains a navigation link that the server ignores.

![town-023 overview](cases/town-023_overview.png)

![town-023 detail](cases/town-023_detail.png)

Evidence data: [`cases/town-023.json`](cases/town-023.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-024

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=71.750, z=90.750, y=-0.759
- **Destination B:** x=70.750, z=90.750, y=-0.830
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 71.0..71.5 in x and 90.5..91.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@421. This map also contains a navigation link that the server ignores.

![town-024 overview](cases/town-024_overview.png)

![town-024 detail](cases/town-024_detail.png)

Evidence data: [`cases/town-024.json`](cases/town-024.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-025

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=43.750, z=-55.750, y=-0.635
- **Destination B:** x=42.750, z=-55.750, y=-0.661
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 43.0..43.5 in x and -56.0..-55.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@203. This map also contains a navigation link that the server ignores.

![town-025 overview](cases/town-025_overview.png)

![town-025 detail](cases/town-025_detail.png)

Evidence data: [`cases/town-025.json`](cases/town-025.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-026

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=100.750, z=-75.250, y=1.077
- **Destination B:** x=101.750, z=-75.250, y=0.928
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 101.0..101.5 in x and -75.5..-75.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@191. This map also contains a navigation link that the server ignores.

![town-026 overview](cases/town-026_overview.png)

![town-026 detail](cases/town-026_detail.png)

Evidence data: [`cases/town-026.json`](cases/town-026.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-027

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-21.750, z=-58.250, y=1.254
- **Destination B:** x=-21.750, z=-57.250, y=1.243
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -22.0..-21.5 in x and -58.0..-57.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@590. This map also contains a navigation link that the server ignores.

![town-027 overview](cases/town-027_overview.png)

![town-027 detail](cases/town-027_detail.png)

Evidence data: [`cases/town-027.json`](cases/town-027.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-028

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=52.750, z=25.750, y=-0.278
- **Destination B:** x=52.750, z=26.750, y=-0.300
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 52.5..53.0 in x and 26.0..26.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@416. This map also contains a navigation link that the server ignores.

![town-028 overview](cases/town-028_overview.png)

![town-028 detail](cases/town-028_detail.png)

Evidence data: [`cases/town-028.json`](cases/town-028.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-029

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=47.750, z=-11.250, y=0.001
- **Destination B:** x=47.750, z=-10.250, y=0.001
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.35 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 47.5..48.0 in x and -11.0..-10.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Buildings_t1_-1. This map also contains a navigation link that the server ignores.

![town-029 overview](cases/town-029_overview.png)

![town-029 detail](cases/town-029_detail.png)

Evidence data: [`cases/town-029.json`](cases/town-029.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-030

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-19.250, z=-11.250, y=-0.001
- **Destination B:** x=-19.250, z=-10.250, y=-0.001
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -19.5..-19.0 in x and -11.0..-10.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Buildings_t-1_-1. This map also contains a navigation link that the server ignores.

![town-030 overview](cases/town-030_overview.png)

![town-030 detail](cases/town-030_detail.png)

Evidence data: [`cases/town-030.json`](cases/town-030.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-031

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-23.250, z=-5.250, y=-0.001
- **Destination B:** x=-23.250, z=-4.250, y=-0.001
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -23.5..-23.0 in x and -5.0..-4.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Buildings_t-1_-1. This map also contains a navigation link that the server ignores.

![town-031 overview](cases/town-031_overview.png)

![town-031 detail](cases/town-031_detail.png)

Evidence data: [`cases/town-031.json`](cases/town-031.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-032

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-47.250, z=36.250, y=0.184
- **Destination B:** x=-48.250, z=36.250, y=0.218
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -48.0..-47.5 in x and 36.0..36.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@270. This map also contains a navigation link that the server ignores.

![town-032 overview](cases/town-032_overview.png)

![town-032 detail](cases/town-032_detail.png)

Evidence data: [`cases/town-032.json`](cases/town-032.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-033

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-100.250, z=25.250, y=-0.902
- **Destination B:** x=-100.250, z=26.250, y=-0.860
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -100.5..-100.0 in x and 25.5..26.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@392. This map also contains a navigation link that the server ignores.

![town-033 overview](cases/town-033_overview.png)

![town-033 detail](cases/town-033_detail.png)

Evidence data: [`cases/town-033.json`](cases/town-033.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-034

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=60.750, z=-64.750, y=1.297
- **Destination B:** x=60.750, z=-63.750, y=1.203
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 60.5..61.0 in x and -64.5..-64.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@203. This map also contains a navigation link that the server ignores.

![town-034 overview](cases/town-034_overview.png)

![town-034 detail](cases/town-034_detail.png)

Evidence data: [`cases/town-034.json`](cases/town-034.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-035

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=79.250, z=85.750, y=0.347
- **Destination B:** x=79.250, z=86.750, y=0.242
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 79.0..79.5 in x and 86.0..86.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@477. This map also contains a navigation link that the server ignores.

![town-035 overview](cases/town-035_overview.png)

![town-035 detail](cases/town-035_detail.png)

Evidence data: [`cases/town-035.json`](cases/town-035.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-036

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=52.250, z=58.750, y=0.532
- **Destination B:** x=52.250, z=57.750, y=0.409
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 52.0..52.5 in x and 58.0..58.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@176. This map also contains a navigation link that the server ignores.

![town-036 overview](cases/town-036_overview.png)

![town-036 detail](cases/town-036_detail.png)

Evidence data: [`cases/town-036.json`](cases/town-036.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-037

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=57.250, z=45.750, y=-0.175
- **Destination B:** x=57.250, z=46.750, y=-0.093
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 57.0..57.5 in x and 46.0..46.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@176. This map also contains a navigation link that the server ignores.

![town-037 overview](cases/town-037_overview.png)

![town-037 detail](cases/town-037_detail.png)

Evidence data: [`cases/town-037.json`](cases/town-037.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-038

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-118.250, z=70.250, y=1.841
- **Destination B:** x=-118.250, z=71.250, y=1.822
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -118.5..-118.0 in x and 70.5..71.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@178. This map also contains a navigation link that the server ignores.

![town-038 overview](cases/town-038_overview.png)

![town-038 detail](cases/town-038_detail.png)

Evidence data: [`cases/town-038.json`](cases/town-038.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-039

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=94.750, z=-11.250, y=-0.434
- **Destination B:** x=94.750, z=-12.250, y=-0.381
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 94.5..95.0 in x and -12.0..-11.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@537. This map also contains a navigation link that the server ignores.

![town-039 overview](cases/town-039_overview.png)

![town-039 detail](cases/town-039_detail.png)

Evidence data: [`cases/town-039.json`](cases/town-039.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-040

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=42.250, z=-98.750, y=-1.311
- **Destination B:** x=42.250, z=-99.750, y=-1.236
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 42.0..42.5 in x and -99.5..-99.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@227. This map also contains a navigation link that the server ignores.

![town-040 overview](cases/town-040_overview.png)

![town-040 detail](cases/town-040_detail.png)

Evidence data: [`cases/town-040.json`](cases/town-040.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-041

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-51.250, z=-65.250, y=-0.584
- **Destination B:** x=-50.250, z=-65.250, y=-0.447
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -51.0..-50.5 in x and -65.5..-65.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@310. This map also contains a navigation link that the server ignores.

![town-041 overview](cases/town-041_overview.png)

![town-041 detail](cases/town-041_detail.png)

Evidence data: [`cases/town-041.json`](cases/town-041.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-042

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-55.250, z=92.250, y=0.088
- **Destination B:** x=-55.250, z=93.250, y=0.201
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -55.5..-55.0 in x and 92.5..93.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@461. This map also contains a navigation link that the server ignores.

![town-042 overview](cases/town-042_overview.png)

![town-042 detail](cases/town-042_detail.png)

Evidence data: [`cases/town-042.json`](cases/town-042.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-043

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `town`
- **Origin A:** x=4.250, z=-124.250, y=1.929
- **Destination B:** x=5.750, z=-124.250, y=2.116
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.20 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 4.5..5.5 in x and -124.5..-124.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@193. This map also contains a navigation link that the server ignores.

![town-043 overview](cases/town-043_overview.png)

![town-043 detail](cases/town-043_detail.png)

Evidence data: [`cases/town-043.json`](cases/town-043.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-044

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=113.250, z=74.250, y=-1.631
- **Destination B:** x=113.250, z=75.250, y=-1.682
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 113.0..113.5 in x and 74.5..75.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@210. This map also contains a navigation link that the server ignores.

![town-044 overview](cases/town-044_overview.png)

![town-044 detail](cases/town-044_detail.png)

Evidence data: [`cases/town-044.json`](cases/town-044.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-045

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-109.750, z=-6.750, y=1.197
- **Destination B:** x=-109.750, z=-5.750, y=1.119
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -110.0..-109.5 in x and -6.5..-6.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@195. This map also contains a navigation link that the server ignores.

![town-045 overview](cases/town-045_overview.png)

![town-045 detail](cases/town-045_detail.png)

Evidence data: [`cases/town-045.json`](cases/town-045.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-046

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `town`
- **Origin A:** x=31.750, z=-123.750, y=2.734
- **Destination B:** x=33.250, z=-123.750, y=2.601
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 32.0..33.0 in x and -124.0..-123.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): @StaticBody3D@193. This map also contains a navigation link that the server ignores.

![town-046 overview](cases/town-046_overview.png)

![town-046 detail](cases/town-046_detail.png)

Evidence data: [`cases/town-046.json`](cases/town-046.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-047

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `town`
- **Origin A:** x=-3.250, z=1.250, y=-0.001
- **Destination B:** x=-3.250, z=2.250, y=-0.001
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.72 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -3.5..-3.0 in x and 1.5..2.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Buildings_t-1_0. This map also contains a navigation link that the server ignores.

![town-047 overview](cases/town-047_overview.png)

![town-047 detail](cases/town-047_detail.png)

Evidence data: [`cases/town-047.json`](cases/town-047.json). Path data is also in [`town_accepted.json`](town_accepted.json).

### town-048

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `town`
- **Origin A:** x=18.250, z=-14.750, y=0.000
- **Destination B:** x=20.250, z=-14.750, y=-0.001
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 18.5..20.0 in x and -15.0..-14.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Buildings_t0_-1. This map also contains a navigation link that the server ignores.

![town-048 overview](cases/town-048_overview.png)

![town-048 detail](cases/town-048_detail.png)

Evidence data: [`cases/town-048.json`](cases/town-048.json). Path data is also in [`town_accepted.json`](town_accepted.json).

## Rejected candidates

These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:

- cluster 6 at A (50.75, 1.25, -0.01) / B (50.25, 3.25, 0.0) — direct walk failed; ended 1.81 m from B; direct walk never entered the missing patch.
