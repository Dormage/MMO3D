# Navigation audit — desert

Read-only audit of `desert` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/desert.nav`
- SHA-256: `fb0e70b45f204c6aadedb6402b16d0ac559e30eba5765da6f68888bbf296ad25`
- Server navigation links exported: 0 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **5** (high 0, medium 0, minor 5)
- Category A (direct walk stays on the client navmesh except the candidate patch): **5**
- Category B (direct walk also crosses a hole in the client navmesh): **0**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 1983 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

This map exports no navigation links.

The following large client-navigation areas have no server node in or immediately beside them (within one cell and 0.95 m vertically). They are not local detour cases, but they may be fully inaccessible to server pathing. They need review to decide whether they are intended walkable space or client navigation padding.

| Cells | X range | Z range | Y range |
| ---: | --- | --- | --- |
| 27 | -43.5..-42.5 | 18.0..25.5 | 0.20..0.20 |

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [desert-001](#desert-001) | A | Minor | (16.2, 94.2; -3.80) | (16.8, 93.2; -3.80) | 2.5 m | 1.1 m | 1.1 m | +1.4 m | 1 | [overview](cases/desert-001_overview.png) / [detail](cases/desert-001_detail.png) |
| [desert-002](#desert-002) | A | Minor | (-14.8, 94.2; -3.80) | (-14.2, 93.2; -3.80) | 2.5 m | 1.1 m | 1.1 m | +1.4 m | 1 | [overview](cases/desert-002_overview.png) / [detail](cases/desert-002_detail.png) |
| [desert-003](#desert-003) | A | Minor | (15.8, 79.2; -3.80) | (16.8, 79.2; -3.80) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/desert-003_overview.png) / [detail](cases/desert-003_detail.png) |
| [desert-004](#desert-004) | A | Minor | (51.2, -34.2; -3.82) | (51.2, -32.8; -3.82) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/desert-004_overview.png) / [detail](cases/desert-004_detail.png) |
| [desert-005](#desert-005) | A | Minor | (-31.8, -51.8; -3.75) | (-30.2, -51.8; -3.75) | 2.5 m | 1.7 m | 1.5 m | +0.8 m | 5 | [overview](cases/desert-005_overview.png) / [detail](cases/desert-005_detail.png) |

## Cases

### desert-001

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 1

- **Map:** `desert`
- **Origin A:** x=16.250, z=94.250, y=-3.800
- **Destination B:** x=16.750, z=93.250, y=-3.800
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 1.11 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 16.5..17.0 in x and 93.5..94.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![desert-001 overview](cases/desert-001_overview.png)

![desert-001 detail](cases/desert-001_detail.png)

Evidence data: [`cases/desert-001.json`](cases/desert-001.json). Path data is also in [`desert_accepted.json`](desert_accepted.json).

### desert-002

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 1

- **Map:** `desert`
- **Origin A:** x=-14.750, z=94.250, y=-3.800
- **Destination B:** x=-14.250, z=93.250, y=-3.800
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 1.11 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -14.5..-14.0 in x and 93.5..94.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![desert-002 overview](cases/desert-002_overview.png)

![desert-002 detail](cases/desert-002_detail.png)

Evidence data: [`cases/desert-002.json`](cases/desert-002.json). Path data is also in [`desert_accepted.json`](desert_accepted.json).

### desert-003

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `desert`
- **Origin A:** x=15.750, z=79.250, y=-3.800
- **Destination B:** x=16.750, z=79.250, y=-3.800
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 16.0..16.5 in x and 79.0..79.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![desert-003 overview](cases/desert-003_overview.png)

![desert-003 detail](cases/desert-003_detail.png)

Evidence data: [`cases/desert-003.json`](cases/desert-003.json). Path data is also in [`desert_accepted.json`](desert_accepted.json).

### desert-004

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `desert`
- **Origin A:** x=51.250, z=-34.250, y=-3.822
- **Destination B:** x=51.250, z=-32.750, y=-3.819
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 51.0..51.5 in x and -34.0..-33.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![desert-004 overview](cases/desert-004_overview.png)

![desert-004 detail](cases/desert-004_detail.png)

Evidence data: [`cases/desert-004.json`](cases/desert-004.json). Path data is also in [`desert_accepted.json`](desert_accepted.json).

### desert-005

**Class A** · **Priority:** Minor · **server extra vs client walk:** +0.8 m · **missing cells:** 5

- **Map:** `desert`
- **Origin A:** x=-31.750, z=-51.750, y=-3.755
- **Destination B:** x=-30.250, z=-51.750, y=-3.752
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.71 m actual client walk.
- **Client direct walk:** succeeded in 29 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans -32.0..-30.5 in x and -52.0..-51.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![desert-005 overview](cases/desert-005_overview.png)

![desert-005 detail](cases/desert-005_detail.png)

Evidence data: [`cases/desert-005.json`](cases/desert-005.json). Path data is also in [`desert_accepted.json`](desert_accepted.json).

## Rejected candidates

These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:

- cluster 29 at A (9.25, 76.75, -3.8) / B (8.25, 77.25, -3.71) — direct walk failed; ended 1.24 m from B; direct walk never entered the missing patch.
- cluster 12 at A (51.25, -29.75, -3.81) / B (51.25, -31.25, -3.82) — direct walk failed; ended 1.32 m from B.
- cluster 27 at A (51.25, -0.25, -3.74) / B (51.25, -1.75, -3.75) — direct walk failed; ended 1.45 m from B; direct walk never entered the missing patch.
