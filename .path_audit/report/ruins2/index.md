# Navigation audit — ruins2

Read-only audit of `ruins2` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/ruins2.nav`
- SHA-256: `0b21700c84a47180a5ee26646605c3c536a1729843329a2bd3a615899d531543`
- Server navigation links exported: 0 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **30** (high 1, medium 5, minor 24)
- Category A (direct walk stays on the client navmesh except the candidate patch): **30**
- Category B (direct walk also crosses a hole in the client navmesh): **0**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 521 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

This map exports no navigation links.

No large client-navigation area was found without a server contact. There may still be smaller disconnected pieces; see `ruins2_structure.json`.

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [ruins2-001](#ruins2-001) | A | High | (88.2, 43.8; 4.14) | (89.2, 44.2; 3.78) | 6.3 m | 0.9 m | 1.1 m | +5.4 m | 3 | [overview](cases/ruins2-001_overview.png) / [detail](cases/ruins2-001_detail.png) |
| [ruins2-002](#ruins2-002) | A | Medium | (-75.2, 77.8; -1.38) | (-76.2, 79.2; -1.53) | 5.2 m | 1.5 m | 1.8 m | +3.7 m | 10 | [overview](cases/ruins2-002_overview.png) / [detail](cases/ruins2-002_detail.png) |
| [ruins2-003](#ruins2-003) | A | Medium | (102.2, -62.2; 2.23) | (103.2, -63.2; 2.23) | 4.0 m | 1.2 m | 1.4 m | +2.8 m | 2 | [overview](cases/ruins2-003_overview.png) / [detail](cases/ruins2-003_detail.png) |
| [ruins2-004](#ruins2-004) | A | Medium | (-72.2, -61.2; 1.84) | (-71.2, -60.8; 1.39) | 3.5 m | 0.9 m | 1.1 m | +2.6 m | 4 | [overview](cases/ruins2-004_overview.png) / [detail](cases/ruins2-004_detail.png) |
| [ruins2-005](#ruins2-005) | A | Medium | (106.2, -119.2; 1.63) | (107.8, -119.2; 2.08) | 3.5 m | 1.3 m | 1.5 m | +2.2 m | 3 | [overview](cases/ruins2-005_overview.png) / [detail](cases/ruins2-005_detail.png) |
| [ruins2-006](#ruins2-006) | A | Medium | (-74.8, 68.8; -3.24) | (-74.8, 70.2; -3.28) | 3.2 m | 1.2 m | 1.5 m | +2.0 m | 2 | [overview](cases/ruins2-006_overview.png) / [detail](cases/ruins2-006_detail.png) |
| [ruins2-007](#ruins2-007) | A | Minor | (50.2, -58.8; 1.22) | (49.2, -57.8; 1.66) | 3.0 m | 1.1 m | 1.4 m | +1.9 m | 2 | [overview](cases/ruins2-007_overview.png) / [detail](cases/ruins2-007_detail.png) |
| [ruins2-008](#ruins2-008) | A | Minor | (87.8, 43.2; 4.36) | (87.2, 44.2; 4.53) | 2.5 m | 0.8 m | 1.1 m | +1.7 m | 2 | [overview](cases/ruins2-008_overview.png) / [detail](cases/ruins2-008_detail.png) |
| [ruins2-009](#ruins2-009) | A | Minor | (84.2, -131.2; 0.51) | (84.8, -130.2; 0.55) | 2.5 m | 0.8 m | 1.1 m | +1.7 m | 2 | [overview](cases/ruins2-009_overview.png) / [detail](cases/ruins2-009_detail.png) |
| [ruins2-010](#ruins2-010) | A | Minor | (124.2, 56.8; -0.99) | (122.2, 57.2; -0.51) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/ruins2-010_overview.png) / [detail](cases/ruins2-010_detail.png) |
| [ruins2-011](#ruins2-011) | A | Minor | (26.8, 85.2; 2.49) | (26.2, 84.2; 2.96) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/ruins2-011_overview.png) / [detail](cases/ruins2-011_detail.png) |
| [ruins2-012](#ruins2-012) | A | Minor | (89.8, 42.2; 3.31) | (90.2, 43.2; 3.03) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/ruins2-012_overview.png) / [detail](cases/ruins2-012_detail.png) |
| [ruins2-013](#ruins2-013) | A | Minor | (98.2, 54.8; 5.92) | (98.8, 55.8; 5.66) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/ruins2-013_overview.png) / [detail](cases/ruins2-013_detail.png) |
| [ruins2-014](#ruins2-014) | A | Minor | (-31.8, 55.2; 0.68) | (-31.2, 56.2; 0.16) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/ruins2-014_overview.png) / [detail](cases/ruins2-014_detail.png) |
| [ruins2-015](#ruins2-015) | A | Minor | (37.8, 39.8; 0.93) | (37.2, 38.8; 0.23) | 2.5 m | 1.1 m | 1.1 m | +1.4 m | 2 | [overview](cases/ruins2-015_overview.png) / [detail](cases/ruins2-015_detail.png) |
| [ruins2-016](#ruins2-016) | A | Minor | (-120.8, 47.2; -2.79) | (-120.8, 46.2; -2.63) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/ruins2-016_overview.png) / [detail](cases/ruins2-016_detail.png) |
| [ruins2-017](#ruins2-017) | A | Minor | (106.2, -119.2; 1.63) | (106.2, -118.2; 1.79) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/ruins2-017_overview.png) / [detail](cases/ruins2-017_detail.png) |
| [ruins2-018](#ruins2-018) | A | Minor | (-124.2, -82.2; 1.67) | (-124.2, -83.2; 1.69) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/ruins2-018_overview.png) / [detail](cases/ruins2-018_detail.png) |
| [ruins2-019](#ruins2-019) | A | Minor | (-74.8, -51.2; 1.08) | (-74.8, -50.2; 0.98) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/ruins2-019_overview.png) / [detail](cases/ruins2-019_detail.png) |
| [ruins2-020](#ruins2-020) | A | Minor | (117.8, -76.2; 2.23) | (117.8, -75.2; 2.23) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/ruins2-020_overview.png) / [detail](cases/ruins2-020_detail.png) |
| [ruins2-021](#ruins2-021) | A | Minor | (97.2, 56.2; 5.74) | (98.2, 56.2; 5.63) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/ruins2-021_overview.png) / [detail](cases/ruins2-021_detail.png) |
| [ruins2-022](#ruins2-022) | A | Minor | (0.8, 69.8; 1.09) | (1.8, 69.8; 1.47) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-022_overview.png) / [detail](cases/ruins2-022_detail.png) |
| [ruins2-023](#ruins2-023) | A | Minor | (24.8, 85.2; 1.83) | (25.8, 85.2; 2.19) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-023_overview.png) / [detail](cases/ruins2-023_detail.png) |
| [ruins2-024](#ruins2-024) | A | Minor | (-35.2, -104.2; 7.86) | (-34.2, -104.2; 7.62) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-024_overview.png) / [detail](cases/ruins2-024_detail.png) |
| [ruins2-025](#ruins2-025) | A | Minor | (122.8, 59.2; -0.84) | (123.8, 59.2; -1.11) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-025_overview.png) / [detail](cases/ruins2-025_detail.png) |
| [ruins2-026](#ruins2-026) | A | Minor | (122.2, 57.2; -0.51) | (122.2, 58.8; -0.79) | 2.5 m | 1.3 m | 1.5 m | +1.2 m | 2 | [overview](cases/ruins2-026_overview.png) / [detail](cases/ruins2-026_detail.png) |
| [ruins2-027](#ruins2-027) | A | Minor | (124.2, -128.8; 0.88) | (125.2, -128.8; 0.88) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-027_overview.png) / [detail](cases/ruins2-027_detail.png) |
| [ruins2-028](#ruins2-028) | A | Minor | (97.8, -110.8; 1.03) | (98.8, -110.8; 0.86) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-028_overview.png) / [detail](cases/ruins2-028_detail.png) |
| [ruins2-029](#ruins2-029) | A | Minor | (85.8, 43.8; 5.28) | (86.8, 43.8; 4.79) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-029_overview.png) / [detail](cases/ruins2-029_detail.png) |
| [ruins2-030](#ruins2-030) | A | Minor | (-71.2, -62.8; 2.25) | (-70.2, -62.8; 1.76) | 2.0 m | 0.8 m | 1.0 m | +1.2 m | 1 | [overview](cases/ruins2-030_overview.png) / [detail](cases/ruins2-030_detail.png) |

## Cases

### ruins2-001

**Class A** · **Priority:** High · **server extra vs client walk:** +5.4 m · **missing cells:** 3

- **Map:** `ruins2`
- **Origin A:** x=88.250, z=43.750, y=4.141
- **Destination B:** x=89.250, z=44.250, y=3.783
- **Server route:** 12 waypoints, 6.33 m, versus 1.12 m straight-line and 0.89 m actual client walk.
- **Client direct walk:** succeeded in 14 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 88.5..89.5 in x and 43.0..44.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-001 overview](cases/ruins2-001_overview.png)

![ruins2-001 detail](cases/ruins2-001_detail.png)

Evidence data: [`cases/ruins2-001.json`](cases/ruins2-001.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-002

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.7 m · **missing cells:** 10

- **Map:** `ruins2`
- **Origin A:** x=-75.250, z=77.750, y=-1.382
- **Destination B:** x=-76.250, z=79.250, y=-1.526
- **Server route:** 11 waypoints, 5.21 m, versus 1.80 m straight-line and 1.53 m actual client walk.
- **Client direct walk:** succeeded in 24 physics frames; endpoint distance 0.29 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 10. The cluster spans -76.5..-75.0 in x and 77.0..80.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-002 overview](cases/ruins2-002_overview.png)

![ruins2-002 detail](cases/ruins2-002_detail.png)

Evidence data: [`cases/ruins2-002.json`](cases/ruins2-002.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-003

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 2

- **Map:** `ruins2`
- **Origin A:** x=102.250, z=-62.250, y=2.230
- **Destination B:** x=103.250, z=-63.250, y=2.230
- **Server route:** 9 waypoints, 4.00 m, versus 1.41 m straight-line and 1.15 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 102.0..103.0 in x and -63.5..-62.5 in z.
- **Likely cause from the current evidence:** The exporter clearance capsule (radius 0.34 m, height 1.38 m) rejects 1/2 cells; the rest are lost by sampling/connectivity or height selection.

![ruins2-003 overview](cases/ruins2-003_overview.png)

![ruins2-003 detail](cases/ruins2-003_detail.png)

Evidence data: [`cases/ruins2-003.json`](cases/ruins2-003.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-004

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 4

- **Map:** `ruins2`
- **Origin A:** x=-72.250, z=-61.250, y=1.840
- **Destination B:** x=-71.250, z=-60.750, y=1.391
- **Server route:** 8 waypoints, 3.50 m, versus 1.12 m straight-line and 0.89 m actual client walk.
- **Client direct walk:** succeeded in 14 physics frames; endpoint distance 0.33 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -72.0..-71.0 in x and -62.0..-60.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-004 overview](cases/ruins2-004_overview.png)

![ruins2-004 detail](cases/ruins2-004_detail.png)

Evidence data: [`cases/ruins2-004.json`](cases/ruins2-004.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-005

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.2 m · **missing cells:** 3

- **Map:** `ruins2`
- **Origin A:** x=106.250, z=-119.250, y=1.627
- **Destination B:** x=107.750, z=-119.250, y=2.078
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.32 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 106.5..107.5 in x and -120.0..-119.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-005 overview](cases/ruins2-005_overview.png)

![ruins2-005 detail](cases/ruins2-005_detail.png)

Evidence data: [`cases/ruins2-005.json`](cases/ruins2-005.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-006

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.0 m · **missing cells:** 2

- **Map:** `ruins2`
- **Origin A:** x=-74.750, z=68.750, y=-3.244
- **Destination B:** x=-74.750, z=70.250, y=-3.276
- **Server route:** 7 waypoints, 3.21 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.33 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -75.0..-74.0 in x and 69.0..70.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-006 overview](cases/ruins2-006_overview.png)

![ruins2-006 detail](cases/ruins2-006_detail.png)

Evidence data: [`cases/ruins2-006.json`](cases/ruins2-006.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-007

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.9 m · **missing cells:** 2

- **Map:** `ruins2`
- **Origin A:** x=50.250, z=-58.750, y=1.224
- **Destination B:** x=49.250, z=-57.750, y=1.658
- **Server route:** 7 waypoints, 3.00 m, versus 1.41 m straight-line and 1.14 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.33 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 49.0..50.0 in x and -58.5..-58.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-007 overview](cases/ruins2-007_overview.png)

![ruins2-007 detail](cases/ruins2-007_detail.png)

Evidence data: [`cases/ruins2-007.json`](cases/ruins2-007.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-008

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `ruins2`
- **Origin A:** x=87.750, z=43.250, y=4.357
- **Destination B:** x=87.250, z=44.250, y=4.534
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 87.0..88.0 in x and 43.5..44.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-008 overview](cases/ruins2-008_overview.png)

![ruins2-008 detail](cases/ruins2-008_detail.png)

Evidence data: [`cases/ruins2-008.json`](cases/ruins2-008.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-009

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `ruins2`
- **Origin A:** x=84.250, z=-131.250, y=0.507
- **Destination B:** x=84.750, z=-130.250, y=0.552
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 84.0..85.0 in x and -131.0..-130.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-009 overview](cases/ruins2-009_overview.png)

![ruins2-009 detail](cases/ruins2-009_detail.png)

Evidence data: [`cases/ruins2-009.json`](cases/ruins2-009.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-010

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `ruins2`
- **Origin A:** x=124.250, z=56.750, y=-0.994
- **Destination B:** x=122.250, z=57.250, y=-0.514
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.84 m actual client walk.
- **Client direct walk:** succeeded in 29 physics frames; endpoint distance 0.31 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 122.5..124.0 in x and 56.5..57.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-010 overview](cases/ruins2-010_overview.png)

![ruins2-010 detail](cases/ruins2-010_detail.png)

Evidence data: [`cases/ruins2-010.json`](cases/ruins2-010.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-011

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=26.750, z=85.250, y=2.491
- **Destination B:** x=26.250, z=84.250, y=2.962
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.88 m actual client walk.
- **Client direct walk:** succeeded in 14 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 26.0..26.5 in x and 84.5..85.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-011 overview](cases/ruins2-011_overview.png)

![ruins2-011 detail](cases/ruins2-011_detail.png)

Evidence data: [`cases/ruins2-011.json`](cases/ruins2-011.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-012

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=89.750, z=42.250, y=3.313
- **Destination B:** x=90.250, z=43.250, y=3.027
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.96 m actual client walk.
- **Client direct walk:** succeeded in 15 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 90.0..90.5 in x and 42.5..43.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-012 overview](cases/ruins2-012_overview.png)

![ruins2-012 detail](cases/ruins2-012_detail.png)

Evidence data: [`cases/ruins2-012.json`](cases/ruins2-012.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-013

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=98.250, z=54.750, y=5.916
- **Destination B:** x=98.750, z=55.750, y=5.655
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.99 m actual client walk.
- **Client direct walk:** succeeded in 14 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 98.0..98.5 in x and 55.0..55.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-013 overview](cases/ruins2-013_overview.png)

![ruins2-013 detail](cases/ruins2-013_detail.png)

Evidence data: [`cases/ruins2-013.json`](cases/ruins2-013.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-014

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=-31.750, z=55.250, y=0.683
- **Destination B:** x=-31.250, z=56.250, y=0.164
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 1.00 m actual client walk.
- **Client direct walk:** succeeded in 16 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -32.0..-31.5 in x and 55.5..56.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-014 overview](cases/ruins2-014_overview.png)

![ruins2-014 detail](cases/ruins2-014_detail.png)

Evidence data: [`cases/ruins2-014.json`](cases/ruins2-014.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-015

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 2

- **Map:** `ruins2`
- **Origin A:** x=37.750, z=39.750, y=0.933
- **Destination B:** x=37.250, z=38.750, y=0.225
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 1.10 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 37.0..38.0 in x and 39.0..39.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-015 overview](cases/ruins2-015_overview.png)

![ruins2-015 detail](cases/ruins2-015_detail.png)

Evidence data: [`cases/ruins2-015.json`](cases/ruins2-015.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-016

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=-120.750, z=47.250, y=-2.789
- **Destination B:** x=-120.750, z=46.250, y=-2.635
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -121.0..-120.5 in x and 46.5..47.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-016 overview](cases/ruins2-016_overview.png)

![ruins2-016 detail](cases/ruins2-016_detail.png)

Evidence data: [`cases/ruins2-016.json`](cases/ruins2-016.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-017

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=106.250, z=-119.250, y=1.627
- **Destination B:** x=106.250, z=-118.250, y=1.787
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 106.0..106.5 in x and -119.0..-118.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-017 overview](cases/ruins2-017_overview.png)

![ruins2-017 detail](cases/ruins2-017_detail.png)

Evidence data: [`cases/ruins2-017.json`](cases/ruins2-017.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-018

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=-124.250, z=-82.250, y=1.669
- **Destination B:** x=-124.250, z=-83.250, y=1.685
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -124.5..-124.0 in x and -83.0..-82.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-018 overview](cases/ruins2-018_overview.png)

![ruins2-018 detail](cases/ruins2-018_detail.png)

Evidence data: [`cases/ruins2-018.json`](cases/ruins2-018.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-019

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=-74.750, z=-51.250, y=1.085
- **Destination B:** x=-74.750, z=-50.250, y=0.976
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -75.0..-74.5 in x and -51.0..-50.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-019 overview](cases/ruins2-019_overview.png)

![ruins2-019 detail](cases/ruins2-019_detail.png)

Evidence data: [`cases/ruins2-019.json`](cases/ruins2-019.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-020

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=117.750, z=-76.250, y=2.230
- **Destination B:** x=117.750, z=-75.250, y=2.230
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 117.5..118.0 in x and -76.0..-75.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_Cemetery_Planting_GT_t3_-3.

![ruins2-020 overview](cases/ruins2-020_overview.png)

![ruins2-020 detail](cases/ruins2-020_detail.png)

Evidence data: [`cases/ruins2-020.json`](cases/ruins2-020.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-021

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=97.250, z=56.250, y=5.741
- **Destination B:** x=98.250, z=56.250, y=5.634
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 97.5..98.0 in x and 56.0..56.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-021 overview](cases/ruins2-021_overview.png)

![ruins2-021 detail](cases/ruins2-021_detail.png)

Evidence data: [`cases/ruins2-021.json`](cases/ruins2-021.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-022

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=0.750, z=69.750, y=1.091
- **Destination B:** x=1.750, z=69.750, y=1.466
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.76 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 1.0..1.5 in x and 69.5..70.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-022 overview](cases/ruins2-022_overview.png)

![ruins2-022 detail](cases/ruins2-022_detail.png)

Evidence data: [`cases/ruins2-022.json`](cases/ruins2-022.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-023

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=24.750, z=85.250, y=1.830
- **Destination B:** x=25.750, z=85.250, y=2.195
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.76 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 25.0..25.5 in x and 85.0..85.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-023 overview](cases/ruins2-023_overview.png)

![ruins2-023 detail](cases/ruins2-023_detail.png)

Evidence data: [`cases/ruins2-023.json`](cases/ruins2-023.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-024

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=-35.250, z=-104.250, y=7.861
- **Destination B:** x=-34.250, z=-104.250, y=7.619
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.76 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -35.0..-34.5 in x and -104.5..-104.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-024 overview](cases/ruins2-024_overview.png)

![ruins2-024 detail](cases/ruins2-024_detail.png)

Evidence data: [`cases/ruins2-024.json`](cases/ruins2-024.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-025

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=122.750, z=59.250, y=-0.838
- **Destination B:** x=123.750, z=59.250, y=-1.114
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.77 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 123.0..123.5 in x and 59.0..59.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-025 overview](cases/ruins2-025_overview.png)

![ruins2-025 detail](cases/ruins2-025_detail.png)

Evidence data: [`cases/ruins2-025.json`](cases/ruins2-025.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-026

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 2

- **Map:** `ruins2`
- **Origin A:** x=122.250, z=57.250, y=-0.514
- **Destination B:** x=122.250, z=58.750, y=-0.792
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.26 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 122.0..122.5 in x and 57.5..58.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-026 overview](cases/ruins2-026_overview.png)

![ruins2-026 detail](cases/ruins2-026_detail.png)

Evidence data: [`cases/ruins2-026.json`](cases/ruins2-026.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-027

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=124.250, z=-128.750, y=0.875
- **Destination B:** x=125.250, z=-128.750, y=0.884
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.80 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 124.5..125.0 in x and -129.0..-128.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-027 overview](cases/ruins2-027_overview.png)

![ruins2-027 detail](cases/ruins2-027_detail.png)

Evidence data: [`cases/ruins2-027.json`](cases/ruins2-027.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-028

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=97.750, z=-110.750, y=1.035
- **Destination B:** x=98.750, z=-110.750, y=0.864
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 98.0..98.5 in x and -111.0..-110.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-028 overview](cases/ruins2-028_overview.png)

![ruins2-028 detail](cases/ruins2-028_detail.png)

Evidence data: [`cases/ruins2-028.json`](cases/ruins2-028.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-029

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=85.750, z=43.750, y=5.279
- **Destination B:** x=86.750, z=43.750, y=4.790
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 86.0..86.5 in x and 43.5..44.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-029 overview](cases/ruins2-029_overview.png)

![ruins2-029 detail](cases/ruins2-029_detail.png)

Evidence data: [`cases/ruins2-029.json`](cases/ruins2-029.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

### ruins2-030

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 1

- **Map:** `ruins2`
- **Origin A:** x=-71.250, z=-62.750, y=2.254
- **Destination B:** x=-70.250, z=-62.750, y=1.765
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -71.0..-70.5 in x and -63.0..-62.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![ruins2-030 overview](cases/ruins2-030_overview.png)

![ruins2-030 detail](cases/ruins2-030_detail.png)

Evidence data: [`cases/ruins2-030.json`](cases/ruins2-030.json). Path data is also in [`ruins2_accepted.json`](ruins2_accepted.json).

## Rejected candidates

These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:

- cluster 37 at A (-34.25, -47.75, 2.45) / B (-34.75, -46.75, 2.45) — direct walk never entered the missing patch.
- cluster 1 at A (110.75, -42.75, 1.97) / B (113.25, -41.75, 2.14) — direct walk failed; ended 2.62 m from B; direct walk never entered the missing patch.
- cluster 4 at A (46.75, 94.25, 3.45) / B (44.75, 95.25, 2.3) — direct walk failed; ended 0.40 m from B.
- cluster 47 at A (17.75, 83.25, 0.54) / B (17.25, 83.75, 0.06) — direct walk failed; ended 0.41 m from B.
- cluster 26 at A (113.75, 72.25, -2.18) / B (113.25, 72.75, -2.72) — direct walk failed; ended 0.40 m from B.
- cluster 2 at A (32.75, -47.75, 2.45) / B (33.75, -46.25, 2.45) — direct walk failed; ended 1.72 m from B; direct walk never entered the missing patch.
- cluster 82 at A (52.25, -8.25, 2.45) / B (51.75, -9.25, 2.45) — direct walk never entered the missing patch.
- cluster 12 at A (123.75, -114.75, 0.64) / B (122.25, -114.25, 1.43) — direct walk failed; ended 1.11 m from B.
- cluster 46 at A (50.75, -8.25, 2.45) / B (50.25, -7.25, 2.45) — direct walk failed; ended 1.15 m from B; direct walk never entered the missing patch.
- cluster 56 at A (79.75, 43.75, 7.67) / B (79.25, 44.25, 7.27) — direct walk failed; ended 0.48 m from B.
- cluster 14 at A (-33.75, -43.75, 2.45) / B (-32.75, -42.75, 2.45) — direct walk failed; ended 1.22 m from B; direct walk never entered the missing patch.
- cluster 27 at A (-4.75, 14.25, 2.45) / B (-5.75, 15.25, 2.45) — direct walk failed; ended 1.44 m from B; direct walk never entered the missing patch.
- cluster 41 at A (41.25, -2.25, 2.45) / B (42.25, -1.25, 2.45) — direct walk failed; ended 1.31 m from B; direct walk never entered the missing patch.
- cluster 61 at A (-18.75, 4.75, 2.45) / B (-17.75, 3.75, 2.45) — direct walk failed; ended 1.41 m from B; direct walk never entered the missing patch.
- cluster 79 at A (33.75, -10.25, 2.45) / B (32.75, -9.25, 2.45) — direct walk failed; ended 1.36 m from B; direct walk never entered the missing patch.
- cluster 17 at A (50.25, -26.25, 2.45) / B (50.75, -25.25, 2.45) — direct walk failed; ended 1.24 m from B; direct walk never entered the missing patch.
- cluster 33 at A (-18.25, -0.75, 2.45) / B (-17.25, 0.75, 2.45) — direct walk failed; ended 1.44 m from B.
- cluster 31 at A (-19.25, -1.75, 2.45) / B (-18.25, -0.75, 2.45) — direct walk failed; ended 0.98 m from B.
- cluster 73 at A (-7.75, 2.25, 2.45) / B (-6.75, 3.25, 2.45) — direct walk failed; ended 1.29 m from B; direct walk never entered the missing patch.
- cluster 89 at A (-28.25, 4.25, 2.45) / B (-29.25, 3.25, 2.45) — direct walk failed; ended 1.44 m from B; direct walk never entered the missing patch.
- cluster 7 at A (-39.75, -13.75, 2.45) / B (-38.25, -13.25, 2.45) — direct walk failed; ended 1.39 m from B.
- cluster 11 at A (16.75, 4.75, 2.45) / B (16.25, 3.25, 2.45) — direct walk failed; ended 1.33 m from B.
- cluster 18 at A (33.75, -32.75, 2.45) / B (34.25, -31.75, 2.45) — direct walk failed; ended 1.06 m from B; direct walk never entered the missing patch.
- cluster 23 at A (-38.25, -37.25, 2.45) / B (-38.75, -36.25, 2.45) — direct walk failed; ended 1.12 m from B; direct walk never entered the missing patch.
- cluster 25 at A (44.75, -6.25, 2.45) / B (43.75, -5.75, 2.45) — direct walk failed; ended 1.02 m from B.
- cluster 63 at A (95.75, 24.75, 0.47) / B (96.75, 25.25, 1.26) — direct walk failed; ended 0.99 m from B; direct walk never entered the missing patch.
- cluster 64 at A (111.25, -90.75, 2.23) / B (110.75, -89.75, 2.23) — direct walk never entered the missing patch.
- cluster 92 at A (23.25, 47.75, 3.04) / B (23.75, 48.75, 3.94) — direct walk failed; ended 0.80 m from B.
- cluster 39 at A (48.25, -34.25, 2.45) / B (48.25, -33.25, 2.45) — direct walk failed; ended 1.05 m from B; direct walk never entered the missing patch.
- cluster 62 at A (54.25, 40.25, 5.46) / B (55.25, 40.25, 5.86) — direct walk failed; ended 0.63 m from B; direct walk never entered the missing patch.
- cluster 22 at A (-33.25, -41.75, 2.45) / B (-32.25, -40.25, 2.45) — direct walk failed; ended 1.47 m from B; direct walk never entered the missing patch.
