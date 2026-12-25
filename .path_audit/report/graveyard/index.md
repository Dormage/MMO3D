# Navigation audit — graveyard

Read-only audit of `graveyard` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/graveyard.nav`
- SHA-256: `faf219e8d1405ba569e02fdf51c35aa6d3fecdb2815e550e77618084f17c77d1`
- Server navigation links exported: 1 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **45** (high 6, medium 15, minor 24)
- Category A (direct walk stays on the client navmesh except the candidate patch): **44**
- Category B (direct walk also crosses a hole in the client navmesh): **1**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 1762 client-navigation cells not represented in the server graph and 2 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

The client exported 1 navigation link(s). The server parser reads these into `NavigationMap`, but the server pathfinder never uses them. This can break exactly the seams the client navigation mesh was stitched across.

- Link (-76.5, -32.25, 0.405) <-> (-76.25, -33.5, 0.405) (bidirectional: True)

The following large client-navigation areas have no server node in or immediately beside them (within one cell and 0.95 m vertically). They are not local detour cases, but they may be fully inaccessible to server pathing. They need review to decide whether they are intended walkable space or client navigation padding.

| Cells | X range | Z range | Y range |
| ---: | --- | --- | --- |
| 20 | -78.5..-76.5 | -32.5..-28.5 | 0.31..0.41 |

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [graveyard-001](#graveyard-001) | A | High | (99.8, -104.8; 2.49) | (100.2, -108.2; 3.69) | 33.1 m | 3.3 m | 3.5 m | +29.8 m | 111 | [overview](cases/graveyard-001_overview.png) / [detail](cases/graveyard-001_detail.png) |
| [graveyard-002](#graveyard-002) | A | High | (-18.2, -42.2; -0.06) | (-17.2, -41.8; -0.04) | 25.9 m | 0.8 m | 1.1 m | +25.0 m | 7 | [overview](cases/graveyard-002_overview.png) / [detail](cases/graveyard-002_detail.png) |
| [graveyard-003](#graveyard-003) | A | High | (-23.8, -100.2; 1.34) | (-22.2, -100.2; 1.20) | 17.4 m | 1.2 m | 1.5 m | +16.2 m | 3 | [overview](cases/graveyard-003_overview.png) / [detail](cases/graveyard-003_detail.png) |
| [graveyard-004](#graveyard-004) | A | High | (46.2, -4.8; 0.10) | (45.8, -4.2; 0.08) | 12.1 m | 0.4 m | 0.7 m | +11.7 m | 3 | [overview](cases/graveyard-004_overview.png) / [detail](cases/graveyard-004_detail.png) |
| [graveyard-005](#graveyard-005) | A | High | (34.8, 114.8; 0.05) | (34.2, 115.8; 0.05) | 7.9 m | 1.1 m | 1.1 m | +6.8 m | 3 | [overview](cases/graveyard-005_overview.png) / [detail](cases/graveyard-005_detail.png) |
| [graveyard-006](#graveyard-006) | A | High | (33.8, 108.2; 0.05) | (32.8, 109.2; 0.05) | 7.4 m | 1.5 m | 1.4 m | +6.0 m | 3 | [overview](cases/graveyard-006_overview.png) / [detail](cases/graveyard-006_detail.png) |
| [graveyard-007](#graveyard-007) | B | Medium | (-12.2, -30.8; 0.04) | (-25.2, -35.8; 0.22) | 18.1 m | 13.9 m | 13.9 m | +4.2 m | 137 | [overview](cases/graveyard-007_overview.png) / [detail](cases/graveyard-007_detail.png) |
| [graveyard-008](#graveyard-008) | A | Medium | (55.8, -14.8; 0.05) | (55.2, -12.8; 0.06) | 5.2 m | 1.8 m | 2.1 m | +3.4 m | 3 | [overview](cases/graveyard-008_overview.png) / [detail](cases/graveyard-008_detail.png) |
| [graveyard-009](#graveyard-009) | A | Medium | (40.2, -7.8; 0.00) | (38.2, -5.2; -0.04) | 6.2 m | 3.2 m | 3.2 m | +3.0 m | 6 | [overview](cases/graveyard-009_overview.png) / [detail](cases/graveyard-009_detail.png) |
| [graveyard-010](#graveyard-010) | A | Medium | (-24.8, 4.8; 0.01) | (-28.8, 5.2; 0.01) | 6.5 m | 3.8 m | 4.0 m | +2.7 m | 7 | [overview](cases/graveyard-010_overview.png) / [detail](cases/graveyard-010_detail.png) |
| [graveyard-011](#graveyard-011) | A | Medium | (-29.8, -103.2; 3.43) | (-30.2, -97.8; 2.40) | 8.0 m | 5.3 m | 5.5 m | +2.7 m | 10 | [overview](cases/graveyard-011_overview.png) / [detail](cases/graveyard-011_detail.png) |
| [graveyard-012](#graveyard-012) | A | Medium | (20.8, 25.2; 0.06) | (21.2, 26.2; 0.06) | 3.5 m | 0.8 m | 1.1 m | +2.7 m | 1 | [overview](cases/graveyard-012_overview.png) / [detail](cases/graveyard-012_detail.png) |
| [graveyard-013](#graveyard-013) | A | Medium | (42.8, -23.2; 0.08) | (39.8, -20.2; 0.14) | 6.5 m | 3.9 m | 4.2 m | +2.6 m | 5 | [overview](cases/graveyard-013_overview.png) / [detail](cases/graveyard-013_detail.png) |
| [graveyard-014](#graveyard-014) | A | Medium | (-14.2, -44.8; 0.07) | (-14.8, -44.2; 0.04) | 3.0 m | 0.4 m | 0.7 m | +2.6 m | 1 | [overview](cases/graveyard-014_overview.png) / [detail](cases/graveyard-014_detail.png) |
| [graveyard-015](#graveyard-015) | A | Medium | (-8.2, 18.2; 0.07) | (-8.8, 18.8; 0.09) | 3.0 m | 0.4 m | 0.7 m | +2.6 m | 1 | [overview](cases/graveyard-015_overview.png) / [detail](cases/graveyard-015_detail.png) |
| [graveyard-016](#graveyard-016) | A | Medium | (33.8, 46.2; -0.16) | (33.2, 46.8; -0.13) | 3.0 m | 0.4 m | 0.7 m | +2.6 m | 1 | [overview](cases/graveyard-016_overview.png) / [detail](cases/graveyard-016_detail.png) |
| [graveyard-017](#graveyard-017) | A | Medium | (55.2, -11.8; 0.07) | (55.2, -4.2; 0.14) | 9.5 m | 7.2 m | 7.5 m | +2.3 m | 14 | [overview](cases/graveyard-017_overview.png) / [detail](cases/graveyard-017_detail.png) |
| [graveyard-018](#graveyard-018) | A | Medium | (15.2, 82.8; 0.05) | (15.2, 84.2; 0.05) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/graveyard-018_overview.png) / [detail](cases/graveyard-018_detail.png) |
| [graveyard-019](#graveyard-019) | A | Medium | (49.2, 10.2; 0.01) | (51.2, 10.2; 0.00) | 4.0 m | 1.7 m | 2.0 m | +2.3 m | 3 | [overview](cases/graveyard-019_overview.png) / [detail](cases/graveyard-019_detail.png) |
| [graveyard-020](#graveyard-020) | A | Medium | (2.2, -103.2; 2.64) | (2.2, -101.2; 2.25) | 4.0 m | 1.7 m | 2.0 m | +2.3 m | 3 | [overview](cases/graveyard-020_overview.png) / [detail](cases/graveyard-020_detail.png) |
| [graveyard-021](#graveyard-021) | A | Medium | (89.8, -95.2; 0.48) | (86.8, -95.2; 0.49) | 5.0 m | 2.7 m | 3.0 m | +2.3 m | 5 | [overview](cases/graveyard-021_overview.png) / [detail](cases/graveyard-021_detail.png) |
| [graveyard-022](#graveyard-022) | A | Minor | (26.8, 40.2; -0.11) | (27.8, 46.2; -0.03) | 7.7 m | 5.8 m | 6.1 m | +1.9 m | 11 | [overview](cases/graveyard-022_overview.png) / [detail](cases/graveyard-022_detail.png) |
| [graveyard-023](#graveyard-023) | A | Minor | (-41.8, -21.8; 0.01) | (-40.8, -19.2; 0.02) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/graveyard-023_overview.png) / [detail](cases/graveyard-023_detail.png) |
| [graveyard-024](#graveyard-024) | A | Minor | (69.8, -76.2; 0.07) | (72.8, -75.8; 0.10) | 4.5 m | 2.7 m | 3.0 m | +1.8 m | 5 | [overview](cases/graveyard-024_overview.png) / [detail](cases/graveyard-024_detail.png) |
| [graveyard-025](#graveyard-025) | A | Minor | (49.8, -70.2; 2.06) | (53.8, -69.8; 2.04) | 5.5 m | 3.8 m | 4.0 m | +1.7 m | 7 | [overview](cases/graveyard-025_overview.png) / [detail](cases/graveyard-025_detail.png) |
| [graveyard-026](#graveyard-026) | A | Minor | (79.8, -1.8; 0.05) | (81.8, -1.2; 0.05) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/graveyard-026_overview.png) / [detail](cases/graveyard-026_detail.png) |
| [graveyard-027](#graveyard-027) | A | Minor | (-7.8, -72.2; 0.05) | (-8.2, -70.2; 0.05) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/graveyard-027_overview.png) / [detail](cases/graveyard-027_detail.png) |
| [graveyard-028](#graveyard-028) | A | Minor | (-30.2, 74.2; 0.12) | (-28.2, 74.8; 0.06) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/graveyard-028_overview.png) / [detail](cases/graveyard-028_detail.png) |
| [graveyard-029](#graveyard-029) | A | Minor | (13.8, -1.8; 0.12) | (15.8, -1.2; 0.11) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/graveyard-029_overview.png) / [detail](cases/graveyard-029_detail.png) |
| [graveyard-030](#graveyard-030) | A | Minor | (17.2, 30.2; 0.13) | (19.2, 29.8; 0.12) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/graveyard-030_overview.png) / [detail](cases/graveyard-030_detail.png) |
| [graveyard-031](#graveyard-031) | A | Minor | (59.2, -71.8; 1.55) | (60.8, -71.2; 1.78) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/graveyard-031_overview.png) / [detail](cases/graveyard-031_detail.png) |
| [graveyard-032](#graveyard-032) | A | Minor | (11.2, 93.8; 0.05) | (8.2, 94.8; 0.05) | 4.7 m | 3.0 m | 3.2 m | +1.7 m | 5 | [overview](cases/graveyard-032_overview.png) / [detail](cases/graveyard-032_detail.png) |
| [graveyard-033](#graveyard-033) | A | Minor | (87.2, -34.8; 1.44) | (88.2, -34.2; 1.57) | 2.5 m | 0.8 m | 1.1 m | +1.7 m | 1 | [overview](cases/graveyard-033_overview.png) / [detail](cases/graveyard-033_detail.png) |
| [graveyard-034](#graveyard-034) | A | Minor | (75.2, -87.2; 0.08) | (76.2, -87.8; 0.11) | 2.5 m | 0.8 m | 1.1 m | +1.7 m | 1 | [overview](cases/graveyard-034_overview.png) / [detail](cases/graveyard-034_detail.png) |
| [graveyard-035](#graveyard-035) | A | Minor | (-55.2, 104.2; -0.15) | (-54.8, 105.2; -0.03) | 2.5 m | 0.8 m | 1.1 m | +1.7 m | 2 | [overview](cases/graveyard-035_overview.png) / [detail](cases/graveyard-035_detail.png) |
| [graveyard-036](#graveyard-036) | A | Minor | (-0.2, 92.2; 0.00) | (-1.2, 92.8; -0.39) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/graveyard-036_overview.png) / [detail](cases/graveyard-036_detail.png) |
| [graveyard-037](#graveyard-037) | A | Minor | (-29.2, -82.2; 0.28) | (-30.2, -83.2; 0.52) | 2.7 m | 1.1 m | 1.4 m | +1.6 m | 1 | [overview](cases/graveyard-037_overview.png) / [detail](cases/graveyard-037_detail.png) |
| [graveyard-038](#graveyard-038) | A | Minor | (72.2, -14.8; -0.03) | (65.8, -14.2; 0.15) | 7.7 m | 6.2 m | 6.5 m | +1.5 m | 12 | [overview](cases/graveyard-038_overview.png) / [detail](cases/graveyard-038_detail.png) |
| [graveyard-039](#graveyard-039) | A | Minor | (81.2, -87.8; 0.37) | (82.2, -87.2; 0.51) | 2.2 m | 0.8 m | 1.1 m | +1.4 m | 69 | [overview](cases/graveyard-039_overview.png) / [detail](cases/graveyard-039_detail.png) |
| [graveyard-040](#graveyard-040) | A | Minor | (1.8, -78.2; 0.05) | (0.8, -77.2; 0.08) | 3.0 m | 1.7 m | 1.4 m | +1.3 m | 2 | [overview](cases/graveyard-040_overview.png) / [detail](cases/graveyard-040_detail.png) |
| [graveyard-041](#graveyard-041) | A | Minor | (-67.8, 4.8; 0.09) | (-65.8, 4.8; 0.05) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/graveyard-041_overview.png) / [detail](cases/graveyard-041_detail.png) |
| [graveyard-042](#graveyard-042) | A | Minor | (-72.2, -19.8; 0.11) | (-69.2, -19.8; 0.11) | 4.0 m | 2.7 m | 3.0 m | +1.3 m | 5 | [overview](cases/graveyard-042_overview.png) / [detail](cases/graveyard-042_detail.png) |
| [graveyard-043](#graveyard-043) | A | Minor | (-20.8, 77.2; 0.05) | (-16.8, 78.2; 0.05) | 5.0 m | 3.8 m | 4.1 m | +1.2 m | 7 | [overview](cases/graveyard-043_overview.png) / [detail](cases/graveyard-043_detail.png) |
| [graveyard-044](#graveyard-044) | A | Minor | (47.8, 10.8; 0.01) | (46.8, 13.2; 0.05) | 3.5 m | 2.4 m | 2.7 m | +1.1 m | 5 | [overview](cases/graveyard-044_overview.png) / [detail](cases/graveyard-044_detail.png) |
| [graveyard-045](#graveyard-045) | A | Minor | (68.8, 115.8; -0.13) | (67.8, 117.8; -0.33) | 3.0 m | 2.0 m | 2.2 m | +1.0 m | 3 | [overview](cases/graveyard-045_overview.png) / [detail](cases/graveyard-045_detail.png) |

## Cases

### graveyard-001

**Class A** · **Priority:** High · **server extra vs client walk:** +29.8 m · **missing cells:** 111

- **Map:** `graveyard`
- **Origin A:** x=99.750, z=-104.750, y=2.490
- **Destination B:** x=100.250, z=-108.250, y=3.685
- **Server route:** 66 waypoints, 33.12 m, versus 3.54 m straight-line and 3.30 m actual client walk.
- **Client direct walk:** succeeded in 52 physics frames; endpoint distance 0.30 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 111. The cluster spans 100.0..102.5 in x and -119.0..-98.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-001 overview](cases/graveyard-001_overview.png)

![graveyard-001 detail](cases/graveyard-001_detail.png)

Evidence data: [`cases/graveyard-001.json`](cases/graveyard-001.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-002

**Class A** · **Priority:** High · **server extra vs client walk:** +25.0 m · **missing cells:** 7

- **Map:** `graveyard`
- **Origin A:** x=-18.250, z=-42.250, y=-0.057
- **Destination B:** x=-17.250, z=-41.750, y=-0.042
- **Server route:** 49 waypoints, 25.86 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 7. The cluster spans -21.0..-17.5 in x and -42.0..-41.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-002 overview](cases/graveyard-002_overview.png)

![graveyard-002 detail](cases/graveyard-002_detail.png)

Evidence data: [`cases/graveyard-002.json`](cases/graveyard-002.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-003

**Class A** · **Priority:** High · **server extra vs client walk:** +16.2 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=-23.750, z=-100.250, y=1.338
- **Destination B:** x=-22.250, z=-100.250, y=1.199
- **Server route:** 33 waypoints, 17.45 m, versus 1.50 m straight-line and 1.23 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.28 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -23.5..-22.5 in x and -100.5..-99.5 in z.
- **Likely cause from the current evidence:** The exporter clearance capsule (radius 0.34 m, height 1.38 m) rejects 1/3 cells; the rest are lost by sampling/connectivity or height selection. This map also contains a navigation link that the server ignores.

![graveyard-003 overview](cases/graveyard-003_overview.png)

![graveyard-003 detail](cases/graveyard-003_detail.png)

Evidence data: [`cases/graveyard-003.json`](cases/graveyard-003.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-004

**Class A** · **Priority:** High · **server extra vs client walk:** +11.7 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=46.250, z=-4.750, y=0.102
- **Destination B:** x=45.750, z=-4.250, y=0.080
- **Server route:** 24 waypoints, 12.12 m, versus 0.71 m straight-line and 0.45 m actual client walk.
- **Client direct walk:** succeeded in 7 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 46.0..47.5 in x and -4.5..-4.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-004 overview](cases/graveyard-004_overview.png)

![graveyard-004 detail](cases/graveyard-004_detail.png)

Evidence data: [`cases/graveyard-004.json`](cases/graveyard-004.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-005

**Class A** · **Priority:** High · **server extra vs client walk:** +6.8 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=34.750, z=114.750, y=0.050
- **Destination B:** x=34.250, z=115.750, y=0.050
- **Server route:** 16 waypoints, 7.91 m, versus 1.12 m straight-line and 1.07 m actual client walk.
- **Client direct walk:** succeeded in 24 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 34.5..36.0 in x and 115.0..115.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Buildings_t1_3. This map also contains a navigation link that the server ignores.

![graveyard-005 overview](cases/graveyard-005_overview.png)

![graveyard-005 detail](cases/graveyard-005_detail.png)

Evidence data: [`cases/graveyard-005.json`](cases/graveyard-005.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-006

**Class A** · **Priority:** High · **server extra vs client walk:** +6.0 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=33.750, z=108.250, y=0.050
- **Destination B:** x=32.750, z=109.250, y=0.050
- **Server route:** 15 waypoints, 7.41 m, versus 1.41 m straight-line and 1.46 m actual client walk.
- **Client direct walk:** succeeded in 36 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 32.0..33.5 in x and 108.5..109.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Buildings_t0_3, Solid_SM_Buildings_t1_3. This map also contains a navigation link that the server ignores.

![graveyard-006 overview](cases/graveyard-006_overview.png)

![graveyard-006 detail](cases/graveyard-006_detail.png)

Evidence data: [`cases/graveyard-006.json`](cases/graveyard-006.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-007

**Class B** · **Priority:** Medium · **server extra vs client walk:** +4.2 m · **missing cells:** 137

- **Map:** `graveyard`
- **Origin A:** x=-12.250, z=-30.750, y=0.036
- **Destination B:** x=-25.250, z=-35.750, y=0.224
- **Server route:** 36 waypoints, 18.12 m, versus 13.93 m straight-line and 13.90 m actual client walk.
- **Client direct walk:** succeeded in 224 physics frames; endpoint distance 0.31 m; track touched 3 candidate missing cell(s); client-navigation gap along track 2.00 m.
- **Missing client-navigation cells in this cluster:** 137. The cluster spans -29.5..-12.0 in x and -35.5..-28.5 in z.
- **Likely cause from the current evidence:** The exporter clearance capsule (radius 0.34 m, height 1.38 m) rejects 4/137 cells; the rest are lost by sampling/connectivity or height selection. The real client walk also crossed cells absent from the client navmesh (a client-side navigation hole); the server is not the only layer missing this ground. This map also contains a navigation link that the server ignores.

![graveyard-007 overview](cases/graveyard-007_overview.png)

![graveyard-007 detail](cases/graveyard-007_detail.png)

Evidence data: [`cases/graveyard-007.json`](cases/graveyard-007.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-008

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.4 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=55.750, z=-14.750, y=0.050
- **Destination B:** x=55.250, z=-12.750, y=0.064
- **Server route:** 11 waypoints, 5.21 m, versus 2.06 m straight-line and 1.80 m actual client walk.
- **Client direct walk:** succeeded in 29 physics frames; endpoint distance 0.30 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 55.0..55.5 in x and -14.5..-13.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-008 overview](cases/graveyard-008_overview.png)

![graveyard-008 detail](cases/graveyard-008_detail.png)

Evidence data: [`cases/graveyard-008.json`](cases/graveyard-008.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-009

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.0 m · **missing cells:** 6

- **Map:** `graveyard`
- **Origin A:** x=40.250, z=-7.750, y=0.002
- **Destination B:** x=38.250, z=-5.250, y=-0.043
- **Server route:** 13 waypoints, 6.21 m, versus 3.20 m straight-line and 3.23 m actual client walk.
- **Client direct walk:** succeeded in 53 physics frames; endpoint distance 0.26 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 6. The cluster spans 38.0..40.0 in x and -7.5..-5.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-009 overview](cases/graveyard-009_overview.png)

![graveyard-009 detail](cases/graveyard-009_detail.png)

Evidence data: [`cases/graveyard-009.json`](cases/graveyard-009.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-010

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 7

- **Map:** `graveyard`
- **Origin A:** x=-24.750, z=4.750, y=0.005
- **Destination B:** x=-28.750, z=5.250, y=0.011
- **Server route:** 14 waypoints, 6.50 m, versus 4.03 m straight-line and 3.76 m actual client walk.
- **Client direct walk:** succeeded in 59 physics frames; endpoint distance 0.27 m; track touched 6 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 7. The cluster spans -28.5..-25.0 in x and 4.5..5.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-010 overview](cases/graveyard-010_overview.png)

![graveyard-010 detail](cases/graveyard-010_detail.png)

Evidence data: [`cases/graveyard-010.json`](cases/graveyard-010.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-011

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 10

- **Map:** `graveyard`
- **Origin A:** x=-29.750, z=-103.250, y=3.434
- **Destination B:** x=-30.250, z=-97.750, y=2.402
- **Server route:** 17 waypoints, 8.00 m, versus 5.52 m straight-line and 5.32 m actual client walk.
- **Client direct walk:** succeeded in 79 physics frames; endpoint distance 0.32 m; track touched 6 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 10. The cluster spans -30.5..-30.0 in x and -103.0..-98.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-011 overview](cases/graveyard-011_overview.png)

![graveyard-011 detail](cases/graveyard-011_detail.png)

Evidence data: [`cases/graveyard-011.json`](cases/graveyard-011.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-012

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=20.750, z=25.250, y=0.063
- **Destination B:** x=21.250, z=26.250, y=0.064
- **Server route:** 8 waypoints, 3.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 20.5..21.0 in x and 25.5..26.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-012 overview](cases/graveyard-012_overview.png)

![graveyard-012 detail](cases/graveyard-012_detail.png)

Evidence data: [`cases/graveyard-012.json`](cases/graveyard-012.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-013

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 5

- **Map:** `graveyard`
- **Origin A:** x=42.750, z=-23.250, y=0.076
- **Destination B:** x=39.750, z=-20.250, y=0.144
- **Server route:** 12 waypoints, 6.54 m, versus 4.24 m straight-line and 3.95 m actual client walk.
- **Client direct walk:** succeeded in 62 physics frames; endpoint distance 0.30 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 40.0..42.5 in x and -23.0..-20.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-013 overview](cases/graveyard-013_overview.png)

![graveyard-013 detail](cases/graveyard-013_detail.png)

Evidence data: [`cases/graveyard-013.json`](cases/graveyard-013.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-014

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=-14.250, z=-44.750, y=0.071
- **Destination B:** x=-14.750, z=-44.250, y=0.036
- **Server route:** 7 waypoints, 3.00 m, versus 0.71 m straight-line and 0.45 m actual client walk.
- **Client direct walk:** succeeded in 7 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -14.5..-14.0 in x and -44.5..-44.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-014 overview](cases/graveyard-014_overview.png)

![graveyard-014 detail](cases/graveyard-014_detail.png)

Evidence data: [`cases/graveyard-014.json`](cases/graveyard-014.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-015

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=-8.250, z=18.250, y=0.075
- **Destination B:** x=-8.750, z=18.750, y=0.089
- **Server route:** 7 waypoints, 3.00 m, versus 0.71 m straight-line and 0.45 m actual client walk.
- **Client direct walk:** succeeded in 7 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -8.5..-8.0 in x and 18.5..19.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-015 overview](cases/graveyard-015_overview.png)

![graveyard-015 detail](cases/graveyard-015_detail.png)

Evidence data: [`cases/graveyard-015.json`](cases/graveyard-015.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-016

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=33.750, z=46.250, y=-0.158
- **Destination B:** x=33.250, z=46.750, y=-0.134
- **Server route:** 7 waypoints, 3.00 m, versus 0.71 m straight-line and 0.45 m actual client walk.
- **Client direct walk:** succeeded in 7 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 33.5..34.0 in x and 46.5..47.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-016 overview](cases/graveyard-016_overview.png)

![graveyard-016 detail](cases/graveyard-016_detail.png)

Evidence data: [`cases/graveyard-016.json`](cases/graveyard-016.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-017

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 14

- **Map:** `graveyard`
- **Origin A:** x=55.250, z=-11.750, y=0.073
- **Destination B:** x=55.250, z=-4.250, y=0.141
- **Server route:** 20 waypoints, 9.50 m, versus 7.50 m straight-line and 7.20 m actual client walk.
- **Client direct walk:** succeeded in 113 physics frames; endpoint distance 0.30 m; track touched 14 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 14. The cluster spans 55.0..55.5 in x and -11.5..-4.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-017 overview](cases/graveyard-017_overview.png)

![graveyard-017 detail](cases/graveyard-017_detail.png)

Evidence data: [`cases/graveyard-017.json`](cases/graveyard-017.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-018

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `graveyard`
- **Origin A:** x=15.250, z=82.750, y=0.050
- **Destination B:** x=15.250, z=84.250, y=0.050
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 15.0..15.5 in x and 83.0..84.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-018 overview](cases/graveyard-018_overview.png)

![graveyard-018 detail](cases/graveyard-018_detail.png)

Evidence data: [`cases/graveyard-018.json`](cases/graveyard-018.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-019

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=49.250, z=10.250, y=0.015
- **Destination B:** x=51.250, z=10.250, y=0.003
- **Server route:** 9 waypoints, 4.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 49.5..51.0 in x and 10.0..10.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-019 overview](cases/graveyard-019_overview.png)

![graveyard-019 detail](cases/graveyard-019_detail.png)

Evidence data: [`cases/graveyard-019.json`](cases/graveyard-019.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-020

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=2.250, z=-103.250, y=2.643
- **Destination B:** x=2.250, z=-101.250, y=2.246
- **Server route:** 9 waypoints, 4.00 m, versus 2.00 m straight-line and 1.74 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.31 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 2.0..2.5 in x and -103.0..-101.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-020 overview](cases/graveyard-020_overview.png)

![graveyard-020 detail](cases/graveyard-020_detail.png)

Evidence data: [`cases/graveyard-020.json`](cases/graveyard-020.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-021

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 5

- **Map:** `graveyard`
- **Origin A:** x=89.750, z=-95.250, y=0.480
- **Destination B:** x=86.750, z=-95.250, y=0.494
- **Server route:** 11 waypoints, 5.00 m, versus 3.00 m straight-line and 2.74 m actual client walk.
- **Client direct walk:** succeeded in 43 physics frames; endpoint distance 0.26 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 87.0..89.5 in x and -95.5..-95.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-021 overview](cases/graveyard-021_overview.png)

![graveyard-021 detail](cases/graveyard-021_detail.png)

Evidence data: [`cases/graveyard-021.json`](cases/graveyard-021.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-022

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.9 m · **missing cells:** 11

- **Map:** `graveyard`
- **Origin A:** x=26.750, z=40.250, y=-0.113
- **Destination B:** x=27.750, z=46.250, y=-0.032
- **Server route:** 16 waypoints, 7.71 m, versus 6.08 m straight-line and 5.79 m actual client walk.
- **Client direct walk:** succeeded in 91 physics frames; endpoint distance 0.29 m; track touched 8 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 11. The cluster spans 27.0..28.0 in x and 40.5..46.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-022 overview](cases/graveyard-022_overview.png)

![graveyard-022 detail](cases/graveyard-022_detail.png)

Evidence data: [`cases/graveyard-022.json`](cases/graveyard-022.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-023

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `graveyard`
- **Origin A:** x=-41.750, z=-21.750, y=0.009
- **Destination B:** x=-40.750, z=-19.250, y=0.022
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 38 physics frames; endpoint distance 0.27 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -41.5..-41.0 in x and -21.5..-19.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-023 overview](cases/graveyard-023_overview.png)

![graveyard-023 detail](cases/graveyard-023_detail.png)

Evidence data: [`cases/graveyard-023.json`](cases/graveyard-023.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-024

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 5

- **Map:** `graveyard`
- **Origin A:** x=69.750, z=-76.250, y=0.067
- **Destination B:** x=72.750, z=-75.750, y=0.105
- **Server route:** 10 waypoints, 4.50 m, versus 3.04 m straight-line and 2.74 m actual client walk.
- **Client direct walk:** succeeded in 43 physics frames; endpoint distance 0.30 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 70.0..72.5 in x and -76.5..-76.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-024 overview](cases/graveyard-024_overview.png)

![graveyard-024 detail](cases/graveyard-024_detail.png)

Evidence data: [`cases/graveyard-024.json`](cases/graveyard-024.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-025

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 7

- **Map:** `graveyard`
- **Origin A:** x=49.750, z=-70.250, y=2.056
- **Destination B:** x=53.750, z=-69.750, y=2.044
- **Server route:** 12 waypoints, 5.50 m, versus 4.03 m straight-line and 3.76 m actual client walk.
- **Client direct walk:** succeeded in 59 physics frames; endpoint distance 0.28 m; track touched 6 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 7. The cluster spans 50.0..53.5 in x and -70.5..-70.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-025 overview](cases/graveyard-025_overview.png)

![graveyard-025 detail](cases/graveyard-025_detail.png)

Evidence data: [`cases/graveyard-025.json`](cases/graveyard-025.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-026

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=79.750, z=-1.750, y=0.050
- **Destination B:** x=81.750, z=-1.250, y=0.050
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 80.0..81.5 in x and -2.0..-1.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-026 overview](cases/graveyard-026_overview.png)

![graveyard-026 detail](cases/graveyard-026_detail.png)

Evidence data: [`cases/graveyard-026.json`](cases/graveyard-026.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-027

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=-7.750, z=-72.250, y=0.051
- **Destination B:** x=-8.250, z=-70.250, y=0.050
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -8.5..-8.0 in x and -72.0..-70.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-027 overview](cases/graveyard-027_overview.png)

![graveyard-027 detail](cases/graveyard-027_detail.png)

Evidence data: [`cases/graveyard-027.json`](cases/graveyard-027.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-028

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=-30.250, z=74.250, y=0.119
- **Destination B:** x=-28.250, z=74.750, y=0.060
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -30.0..-28.5 in x and 74.5..75.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-028 overview](cases/graveyard-028_overview.png)

![graveyard-028 detail](cases/graveyard-028_detail.png)

Evidence data: [`cases/graveyard-028.json`](cases/graveyard-028.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-029

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=13.750, z=-1.750, y=0.121
- **Destination B:** x=15.750, z=-1.250, y=0.109
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 14.0..15.5 in x and -2.0..-1.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-029 overview](cases/graveyard-029_overview.png)

![graveyard-029 detail](cases/graveyard-029_detail.png)

Evidence data: [`cases/graveyard-029.json`](cases/graveyard-029.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-030

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=17.250, z=30.250, y=0.134
- **Destination B:** x=19.250, z=29.750, y=0.118
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 17.5..19.0 in x and 29.5..30.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-030 overview](cases/graveyard-030_overview.png)

![graveyard-030 detail](cases/graveyard-030_detail.png)

Evidence data: [`cases/graveyard-030.json`](cases/graveyard-030.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-031

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `graveyard`
- **Origin A:** x=59.250, z=-71.750, y=1.554
- **Destination B:** x=60.750, z=-71.250, y=1.780
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.32 m actual client walk.
- **Client direct walk:** succeeded in 22 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 59.5..60.5 in x and -72.0..-71.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-031 overview](cases/graveyard-031_overview.png)

![graveyard-031 detail](cases/graveyard-031_detail.png)

Evidence data: [`cases/graveyard-031.json`](cases/graveyard-031.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-032

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 5

- **Map:** `graveyard`
- **Origin A:** x=11.250, z=93.750, y=0.050
- **Destination B:** x=8.250, z=94.750, y=0.050
- **Server route:** 10 waypoints, 4.71 m, versus 3.16 m straight-line and 3.03 m actual client walk.
- **Client direct walk:** succeeded in 51 physics frames; endpoint distance 0.31 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 8.5..11.0 in x and 93.5..94.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-032 overview](cases/graveyard-032_overview.png)

![graveyard-032 detail](cases/graveyard-032_detail.png)

Evidence data: [`cases/graveyard-032.json`](cases/graveyard-032.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-033

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=87.250, z=-34.750, y=1.440
- **Destination B:** x=88.250, z=-34.250, y=1.569
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 87.5..88.0 in x and -35.0..-34.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-033 overview](cases/graveyard-033_overview.png)

![graveyard-033 detail](cases/graveyard-033_detail.png)

Evidence data: [`cases/graveyard-033.json`](cases/graveyard-033.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-034

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=75.250, z=-87.250, y=0.081
- **Destination B:** x=76.250, z=-87.750, y=0.108
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 75.5..76.0 in x and -87.5..-87.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-034 overview](cases/graveyard-034_overview.png)

![graveyard-034 detail](cases/graveyard-034_detail.png)

Evidence data: [`cases/graveyard-034.json`](cases/graveyard-034.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-035

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `graveyard`
- **Origin A:** x=-55.250, z=104.250, y=-0.155
- **Destination B:** x=-54.750, z=105.250, y=-0.028
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.84 m actual client walk.
- **Client direct walk:** succeeded in 15 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -55.0..-54.5 in x and 104.0..105.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-035 overview](cases/graveyard-035_overview.png)

![graveyard-035 detail](cases/graveyard-035_detail.png)

Evidence data: [`cases/graveyard-035.json`](cases/graveyard-035.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-036

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=-0.250, z=92.250, y=0.002
- **Destination B:** x=-1.250, z=92.750, y=-0.388
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.87 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -1.0..-0.5 in x and 92.5..93.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-036 overview](cases/graveyard-036_overview.png)

![graveyard-036 detail](cases/graveyard-036_detail.png)

Evidence data: [`cases/graveyard-036.json`](cases/graveyard-036.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-037

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `graveyard`
- **Origin A:** x=-29.250, z=-82.250, y=0.276
- **Destination B:** x=-30.250, z=-83.250, y=0.523
- **Server route:** 6 waypoints, 2.71 m, versus 1.41 m straight-line and 1.14 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -30.0..-29.5 in x and -83.0..-82.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Buildings_t-1_-3. This map also contains a navigation link that the server ignores.

![graveyard-037 overview](cases/graveyard-037_overview.png)

![graveyard-037 detail](cases/graveyard-037_detail.png)

Evidence data: [`cases/graveyard-037.json`](cases/graveyard-037.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-038

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 12

- **Map:** `graveyard`
- **Origin A:** x=72.250, z=-14.750, y=-0.030
- **Destination B:** x=65.750, z=-14.250, y=0.153
- **Server route:** 16 waypoints, 7.71 m, versus 6.52 m straight-line and 6.24 m actual client walk.
- **Client direct walk:** succeeded in 98 physics frames; endpoint distance 0.28 m; track touched 11 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 12. The cluster spans 66.0..72.0 in x and -15.0..-14.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-038 overview](cases/graveyard-038_overview.png)

![graveyard-038 detail](cases/graveyard-038_detail.png)

Evidence data: [`cases/graveyard-038.json`](cases/graveyard-038.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-039

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 69

- **Map:** `graveyard`
- **Origin A:** x=81.250, z=-87.750, y=0.372
- **Destination B:** x=82.250, z=-87.250, y=0.505
- **Server route:** 5 waypoints, 2.21 m, versus 1.12 m straight-line and 0.82 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 69. The cluster spans 74.5..82.5 in x and -91.0..-87.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-039 overview](cases/graveyard-039_overview.png)

![graveyard-039 detail](cases/graveyard-039_detail.png)

Evidence data: [`cases/graveyard-039.json`](cases/graveyard-039.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-040

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `graveyard`
- **Origin A:** x=1.750, z=-78.250, y=0.050
- **Destination B:** x=0.750, z=-77.250, y=0.080
- **Server route:** 7 waypoints, 3.00 m, versus 1.41 m straight-line and 1.70 m actual client walk.
- **Client direct walk:** succeeded in 23 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 1.0..1.5 in x and -78.5..-77.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Buildings_t0_-3. This map also contains a navigation link that the server ignores.

![graveyard-040 overview](cases/graveyard-040_overview.png)

![graveyard-040 detail](cases/graveyard-040_detail.png)

Evidence data: [`cases/graveyard-040.json`](cases/graveyard-040.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-041

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=-67.750, z=4.750, y=0.090
- **Destination B:** x=-65.750, z=4.750, y=0.052
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -67.5..-66.0 in x and 4.5..5.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-041 overview](cases/graveyard-041_overview.png)

![graveyard-041 detail](cases/graveyard-041_detail.png)

Evidence data: [`cases/graveyard-041.json`](cases/graveyard-041.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-042

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 5

- **Map:** `graveyard`
- **Origin A:** x=-72.250, z=-19.750, y=0.106
- **Destination B:** x=-69.250, z=-19.750, y=0.110
- **Server route:** 9 waypoints, 4.00 m, versus 3.00 m straight-line and 2.74 m actual client walk.
- **Client direct walk:** succeeded in 43 physics frames; endpoint distance 0.26 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans -72.0..-69.5 in x and -20.0..-19.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-042 overview](cases/graveyard-042_overview.png)

![graveyard-042 detail](cases/graveyard-042_detail.png)

Evidence data: [`cases/graveyard-042.json`](cases/graveyard-042.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-043

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 7

- **Map:** `graveyard`
- **Origin A:** x=-20.750, z=77.250, y=0.050
- **Destination B:** x=-16.750, z=78.250, y=0.050
- **Server route:** 11 waypoints, 5.00 m, versus 4.12 m straight-line and 3.82 m actual client walk.
- **Client direct walk:** succeeded in 60 physics frames; endpoint distance 0.30 m; track touched 7 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 7. The cluster spans -20.5..-17.0 in x and 77.5..78.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-043 overview](cases/graveyard-043_overview.png)

![graveyard-043 detail](cases/graveyard-043_detail.png)

Evidence data: [`cases/graveyard-043.json`](cases/graveyard-043.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-044

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.1 m · **missing cells:** 5

- **Map:** `graveyard`
- **Origin A:** x=47.750, z=10.750, y=0.013
- **Destination B:** x=46.750, z=13.250, y=0.050
- **Server route:** 8 waypoints, 3.50 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 38 physics frames; endpoint distance 0.27 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 47.0..47.5 in x and 11.0..13.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-044 overview](cases/graveyard-044_overview.png)

![graveyard-044 detail](cases/graveyard-044_detail.png)

Evidence data: [`cases/graveyard-044.json`](cases/graveyard-044.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

### graveyard-045

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.0 m · **missing cells:** 3

- **Map:** `graveyard`
- **Origin A:** x=68.750, z=115.750, y=-0.132
- **Destination B:** x=67.750, z=117.750, y=-0.333
- **Server route:** 7 waypoints, 3.00 m, versus 2.24 m straight-line and 2.00 m actual client walk.
- **Client direct walk:** succeeded in 33 physics frames; endpoint distance 0.31 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 68.0..68.5 in x and 116.0..117.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![graveyard-045 overview](cases/graveyard-045_overview.png)

![graveyard-045 detail](cases/graveyard-045_detail.png)

Evidence data: [`cases/graveyard-045.json`](cases/graveyard-045.json). Path data is also in [`graveyard_accepted.json`](graveyard_accepted.json).

## Rejected candidates

These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:

- cluster 8 at A (98.75, -120.75, 1.34) / B (100.25, -118.75, 0.38) — direct walk failed; ended 2.71 m from B; walk dropped below the endpoint floor.
- cluster 7 at A (119.25, -87.25, 2.44) / B (118.75, -88.75, 3.4) — direct walk failed; ended 5.97 m from B; walk dropped below the endpoint floor.
- cluster 87 at A (-36.25, 110.25, -0.34) / B (-34.75, 111.25, 0.78) — direct walk failed; ended 2.96 m from B; walk dropped below the endpoint floor; direct walk never entered the missing patch.
- cluster 71 at A (-32.25, -14.75, 0.07) / B (-31.25, -14.75, 0.52) — direct walk failed; ended 0.96 m from B; direct walk never entered the missing patch.
- cluster 89 at A (-18.25, 111.25, 0.02) / B (-19.75, 111.75, 0.73) — direct walk failed; ended 2.87 m from B; walk dropped below the endpoint floor; direct walk never entered the missing patch.
- cluster 20 at A (-63.75, 95.25, 0.33) / B (-63.25, 90.75, 0.04) — direct walk failed; ended 1.90 m from B; walk dropped below the endpoint floor.
- cluster 86 at A (-99.75, -63.25, 0.05) / B (-99.75, -62.25, 0.05) — direct walk failed; ended 0.99 m from B; direct walk never entered the missing patch.
- cluster 55 at A (-87.75, 8.75, 0.11) / B (-88.75, 9.75, 0.21) — direct walk failed; ended 1.30 m from B; direct walk never entered the missing patch.
- cluster 100 at A (-98.75, -66.75, 0.05) / B (-98.75, -65.75, 0.05) — direct walk failed; ended 1.05 m from B; direct walk never entered the missing patch.
- cluster 41 at A (28.75, 114.75, 0.05) / B (29.75, 115.75, 0.05) — direct walk failed; ended 1.19 m from B; direct walk never entered the missing patch.
- cluster 49 at A (32.25, 114.75, 0.05) / B (33.25, 115.75, 0.05) — direct walk failed; ended 1.22 m from B; direct walk never entered the missing patch.
- cluster 63 at A (38.25, 108.25, 0.05) / B (39.25, 109.25, 0.05) — direct walk failed; ended 1.00 m from B.
- cluster 65 at A (34.75, 108.25, 0.05) / B (35.75, 109.25, 0.05) — direct walk failed; ended 0.95 m from B.
- cluster 73 at A (-96.25, -69.75, 0.05) / B (-95.25, -68.75, 0.05) — direct walk failed; ended 1.25 m from B; direct walk never entered the missing patch.
- cluster 77 at A (-103.25, -63.25, 0.05) / B (-102.25, -62.25, 0.05) — direct walk failed; ended 1.25 m from B; direct walk never entered the missing patch.
- cluster 78 at A (-93.75, -69.75, 0.05) / B (-92.75, -68.75, 0.05) — direct walk failed; ended 1.00 m from B.
- cluster 45 at A (28.75, 108.25, 0.05) / B (29.25, 109.25, 0.05) — direct walk failed; ended 0.99 m from B.
- cluster 60 at A (38.75, 114.75, 0.05) / B (39.25, 115.75, 0.05) — direct walk failed; ended 1.08 m from B; direct walk never entered the missing patch.
- cluster 88 at A (-93.25, -63.25, 0.05) / B (-92.75, -62.25, 0.08) — direct walk failed; ended 1.08 m from B; direct walk never entered the missing patch.
- cluster 47 at A (-88.75, 11.25, 0.29) / B (-88.75, 12.75, 0.38) — direct walk failed; ended 1.09 m from B; direct walk never entered the missing patch.
- cluster 106 at A (-85.75, 8.25, 0.06) / B (-85.75, 9.25, 0.06) — direct walk failed; ended 0.95 m from B; direct walk never entered the missing patch.
- cluster 43 at A (-88.75, 14.75, 0.49) / B (-88.75, 15.75, 0.55) — direct walk failed; ended 0.90 m from B; direct walk never entered the missing patch.
- cluster 67 at A (-85.25, 14.75, 0.28) / B (-85.75, 15.75, 0.38) — direct walk failed; ended 1.01 m from B.
- cluster 68 at A (-96.75, -63.25, 0.05) / B (-96.25, -62.25, 0.05) — direct walk failed; ended 1.03 m from B; direct walk never entered the missing patch.
- cluster 90 at A (-99.75, -69.75, 0.05) / B (-99.25, -68.75, 0.05) — direct walk failed; ended 1.03 m from B; direct walk never entered the missing patch.
- cluster 123 at A (-102.75, -66.75, 0.16) / B (-102.25, -65.75, 0.05) — direct walk failed; ended 0.94 m from B; direct walk never entered the missing patch.
- cluster 153 at A (-95.25, -68.75, 0.05) / B (-94.25, -68.25, 0.05) — direct walk failed; ended 0.86 m from B; direct walk never entered the missing patch.
- cluster 80 at A (37.75, 111.75, 0.05) / B (38.75, 112.75, 0.05) — direct walk failed; ended 1.18 m from B; direct walk never entered the missing patch.
- cluster 12 at A (22.25, 87.25, 0.05) / B (21.75, 84.75, 0.05) — direct walk failed; ended 2.78 m from B; direct walk never entered the missing patch.
- cluster 144 at A (-92.75, -66.75, 0.05) / B (-92.25, -65.75, 0.05) — direct walk failed; ended 0.93 m from B; direct walk never entered the missing patch.
- cluster 82 at A (-82.75, 7.75, 0.05) / B (-82.75, 9.25, 0.05) — direct walk failed; ended 1.07 m from B; direct walk never entered the missing patch.
- cluster 108 at A (39.25, 111.25, 0.05) / B (40.25, 112.25, 0.05) — direct walk failed; ended 1.00 m from B.
- cluster 114 at A (27.75, 111.75, 0.05) / B (28.75, 112.75, 0.05) — direct walk failed; ended 1.18 m from B; direct walk never entered the missing patch.
- cluster 34 at A (-63.25, 90.25, 0.35) / B (-62.75, 87.75, 2.0) — direct walk failed; ended 4.14 m from B; walk dropped below the endpoint floor; direct walk never entered the missing patch; server is not longer than the real client walk (-0.19 m).
- cluster 72 at A (107.25, -56.75, 0.11) / B (107.75, -55.25, 0.59) — direct walk failed; ended 3.34 m from B; walk dropped below the endpoint floor; direct walk never entered the missing patch; server is not longer than the real client walk (-0.94 m).
- cluster 37 at A (73.75, -100.75, 0.54) / B (72.25, -102.75, 1.09) — direct walk failed; ended 3.27 m from B; walk dropped below the endpoint floor; direct walk never entered the missing patch; server is not longer than the real client walk (-0.99 m).
- cluster 124 at A (-102.75, -69.75, 0.64) / B (-102.25, -68.75, 0.39) — direct walk failed; ended 1.15 m from B; direct walk never entered the missing patch.
- cluster 130 at A (-100.75, -69.25, 0.16) / B (-100.25, -68.25, 0.05) — direct walk failed; ended 1.22 m from B; direct walk never entered the missing patch.
- cluster 154 at A (-103.75, -66.25, 0.23) / B (-103.25, -65.25, 0.05) — direct walk failed; ended 1.13 m from B; direct walk never entered the missing patch.
- cluster 35 at A (32.75, 4.25, 0.02) / B (32.75, 7.25, 0.04) — direct walk failed; ended 3.05 m from B; direct walk never entered the missing patch.
- cluster 148 at A (-86.75, 15.25, 0.38) / B (-86.75, 14.25, 0.29) — direct walk failed; ended 0.96 m from B; direct walk never entered the missing patch.
- cluster 16 at A (-24.25, -16.25, 0.65) / B (-25.25, -22.25, 1.06) — direct walk failed; ended 6.05 m from B; direct walk never entered the missing patch.
