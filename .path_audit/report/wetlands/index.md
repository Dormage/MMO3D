# Navigation audit — wetlands

Read-only audit of `wetlands` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/wetlands.nav`
- SHA-256: `7005a96f4a16b49a51a17a0ff5c065228a7a4335fe5040077cc76f78679a09bf`
- Server navigation links exported: 1 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **7** (high 1, medium 0, minor 6)
- Category A (direct walk stays on the client navmesh except the candidate patch): **7**
- Category B (direct walk also crosses a hole in the client navmesh): **0**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 258 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

The client exported 1 navigation link(s). The server parser reads these into `NavigationMap`, but the server pathfinder never uses them. This can break exactly the seams the client navigation mesh was stitched across.

- Link (-102.307, -59.28, 0.4) <-> (-103.307, -59.03, 0.4) (bidirectional: True)

No large client-navigation area was found without a server contact. There may still be smaller disconnected pieces; see `wetlands_structure.json`.

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [wetlands-001](#wetlands-001) | A | High | (14.8, -102.2; 1.43) | (13.2, -100.8; 1.55) | 13.7 m | 1.8 m | 2.1 m | +11.8 m | 2 | [overview](cases/wetlands-001_overview.png) / [detail](cases/wetlands-001_detail.png) |
| [wetlands-002](#wetlands-002) | A | Minor | (40.2, 9.2; 1.11) | (40.2, 10.8; 1.03) | 3.2 m | 1.3 m | 1.5 m | +1.9 m | 2 | [overview](cases/wetlands-002_overview.png) / [detail](cases/wetlands-002_detail.png) |
| [wetlands-003](#wetlands-003) | A | Minor | (27.2, 50.8; 0.20) | (28.2, 50.8; 0.16) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/wetlands-003_overview.png) / [detail](cases/wetlands-003_detail.png) |
| [wetlands-004](#wetlands-004) | A | Minor | (-12.8, 15.8; 0.19) | (-11.8, 15.8; 0.19) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/wetlands-004_overview.png) / [detail](cases/wetlands-004_detail.png) |
| [wetlands-005](#wetlands-005) | A | Minor | (118.8, -14.8; 1.53) | (118.8, -15.8; 1.53) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/wetlands-005_overview.png) / [detail](cases/wetlands-005_detail.png) |
| [wetlands-006](#wetlands-006) | A | Minor | (-65.2, 62.2; 1.12) | (-65.2, 61.2; 1.28) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/wetlands-006_overview.png) / [detail](cases/wetlands-006_detail.png) |
| [wetlands-007](#wetlands-007) | A | Minor | (-83.8, 64.8; 0.44) | (-85.2, 63.2; 0.48) | 3.0 m | 1.9 m | 2.1 m | +1.1 m | 3 | [overview](cases/wetlands-007_overview.png) / [detail](cases/wetlands-007_detail.png) |

## Cases

### wetlands-001

**Class A** · **Priority:** High · **server extra vs client walk:** +11.8 m · **missing cells:** 2

- **Map:** `wetlands`
- **Origin A:** x=14.750, z=-102.250, y=1.434
- **Destination B:** x=13.250, z=-100.750, y=1.548
- **Server route:** 25 waypoints, 13.66 m, versus 2.12 m straight-line and 1.84 m actual client walk.
- **Client direct walk:** succeeded in 29 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 13.5..14.5 in x and -102.0..-101.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![wetlands-001 overview](cases/wetlands-001_overview.png)

![wetlands-001 detail](cases/wetlands-001_detail.png)

Evidence data: [`cases/wetlands-001.json`](cases/wetlands-001.json). Path data is also in [`wetlands_accepted.json`](wetlands_accepted.json).

### wetlands-002

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.9 m · **missing cells:** 2

- **Map:** `wetlands`
- **Origin A:** x=40.250, z=9.250, y=1.110
- **Destination B:** x=40.250, z=10.750, y=1.026
- **Server route:** 7 waypoints, 3.21 m, versus 1.50 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.22 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 40.0..41.0 in x and 9.5..10.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![wetlands-002 overview](cases/wetlands-002_overview.png)

![wetlands-002 detail](cases/wetlands-002_detail.png)

Evidence data: [`cases/wetlands-002.json`](cases/wetlands-002.json). Path data is also in [`wetlands_accepted.json`](wetlands_accepted.json).

### wetlands-003

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `wetlands`
- **Origin A:** x=27.250, z=50.750, y=0.201
- **Destination B:** x=28.250, z=50.750, y=0.159
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 27.5..28.0 in x and 50.5..51.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): WaterBarrier. This map also contains a navigation link that the server ignores.

![wetlands-003 overview](cases/wetlands-003_overview.png)

![wetlands-003 detail](cases/wetlands-003_detail.png)

Evidence data: [`cases/wetlands-003.json`](cases/wetlands-003.json). Path data is also in [`wetlands_accepted.json`](wetlands_accepted.json).

### wetlands-004

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `wetlands`
- **Origin A:** x=-12.750, z=15.750, y=0.187
- **Destination B:** x=-11.750, z=15.750, y=0.190
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -12.5..-12.0 in x and 15.5..16.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): WaterBarrier. This map also contains a navigation link that the server ignores.

![wetlands-004 overview](cases/wetlands-004_overview.png)

![wetlands-004 detail](cases/wetlands-004_detail.png)

Evidence data: [`cases/wetlands-004.json`](cases/wetlands-004.json). Path data is also in [`wetlands_accepted.json`](wetlands_accepted.json).

### wetlands-005

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `wetlands`
- **Origin A:** x=118.750, z=-14.750, y=1.535
- **Destination B:** x=118.750, z=-15.750, y=1.527
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 118.5..119.0 in x and -15.5..-15.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Props_t3_-1. This map also contains a navigation link that the server ignores.

![wetlands-005 overview](cases/wetlands-005_overview.png)

![wetlands-005 detail](cases/wetlands-005_detail.png)

Evidence data: [`cases/wetlands-005.json`](cases/wetlands-005.json). Path data is also in [`wetlands_accepted.json`](wetlands_accepted.json).

### wetlands-006

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `wetlands`
- **Origin A:** x=-65.250, z=62.250, y=1.125
- **Destination B:** x=-65.250, z=61.250, y=1.278
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.72 m actual client walk.
- **Client direct walk:** succeeded in 14 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -65.5..-65.0 in x and 61.5..62.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![wetlands-006 overview](cases/wetlands-006_overview.png)

![wetlands-006 detail](cases/wetlands-006_detail.png)

Evidence data: [`cases/wetlands-006.json`](cases/wetlands-006.json). Path data is also in [`wetlands_accepted.json`](wetlands_accepted.json).

### wetlands-007

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.1 m · **missing cells:** 3

- **Map:** `wetlands`
- **Origin A:** x=-83.750, z=64.750, y=0.436
- **Destination B:** x=-85.250, z=63.250, y=0.476
- **Server route:** 7 waypoints, 3.00 m, versus 2.12 m straight-line and 1.94 m actual client walk.
- **Client direct walk:** succeeded in 31 physics frames; endpoint distance 0.31 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -85.0..-84.0 in x and 63.5..64.5 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Props_t-3_1, Solid_SM_Props_t-3_2. This map also contains a navigation link that the server ignores.

![wetlands-007 overview](cases/wetlands-007_overview.png)

![wetlands-007 detail](cases/wetlands-007_detail.png)

Evidence data: [`cases/wetlands-007.json`](cases/wetlands-007.json). Path data is also in [`wetlands_accepted.json`](wetlands_accepted.json).

## Rejected candidates

These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:

- cluster 10 at A (37.75, 9.75, 0.99) / B (37.25, 11.25, 1.43) — direct walk failed; ended 1.37 m from B.
- cluster 0 at A (17.75, 10.25, 0.86) / B (18.25, 11.75, 1.39) — direct walk failed; ended 1.43 m from B.
- cluster 41 at A (108.25, -6.75, 1.9) / B (109.25, -5.75, 1.84) — direct walk failed; ended 1.52 m from B; direct walk never entered the missing patch.
- cluster 12 at A (40.25, 13.75, 1.04) / B (39.75, 15.25, 0.67) — direct walk failed; ended 1.12 m from B; direct walk never entered the missing patch.
- cluster 34 at A (102.75, -65.25, 2.39) / B (103.75, -64.75, 2.38) — direct walk failed; ended 0.87 m from B; direct walk never entered the missing patch.
- cluster 5 at A (15.75, 14.25, 0.96) / B (16.25, 15.75, 0.61) — direct walk failed; ended 1.01 m from B.
- cluster 25 at A (-34.75, -96.75, 0.26) / B (-34.75, -97.75, 0.3) — direct walk failed; ended 0.76 m from B.
- cluster 13 at A (-78.75, 51.75, 0.4) / B (-77.75, 53.25, 0.38) — direct walk never entered the missing patch; server is not longer than the real client walk (-0.11 m).
