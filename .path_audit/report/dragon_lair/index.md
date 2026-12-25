# Navigation audit — dragon_lair

Read-only audit of `dragon_lair` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/dragon_lair.nav`
- SHA-256: `7083ff637f07fa85b87ccaaaffaa5bebc16c56a724b13b512c593fcd4d2b8932`
- Server navigation links exported: 1 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **13** (high 0, medium 1, minor 12)
- Category A (direct walk stays on the client navmesh except the candidate patch): **10**
- Category B (direct walk also crosses a hole in the client navmesh): **3**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 203 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

The client exported 1 navigation link(s). The server parser reads these into `NavigationMap`, but the server pathfinder never uses them. This can break exactly the seams the client navigation mesh was stitched across.

- Link (9.25, 31.0, 0.012) <-> (8.25, 30.75, 0.012) (bidirectional: True)

No large client-navigation area was found without a server contact. There may still be smaller disconnected pieces; see `dragon_lair_structure.json`.

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [dragon_lair-001](#dragon_lair-001) | A | Medium | (0.8, 34.8; 0.00) | (1.2, 36.2; 0.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/dragon_lair-001_overview.png) / [detail](cases/dragon_lair-001_detail.png) |
| [dragon_lair-002](#dragon_lair-002) | A | Minor | (25.2, 2.8; -0.00) | (24.8, 10.8; 0.01) | 9.5 m | 7.7 m | 8.0 m | +1.8 m | 15 | [overview](cases/dragon_lair-002_overview.png) / [detail](cases/dragon_lair-002_detail.png) |
| [dragon_lair-003](#dragon_lair-003) | A | Minor | (-1.8, 32.2; 0.06) | (-7.2, 31.8; -0.00) | 7.0 m | 5.2 m | 5.5 m | +1.8 m | 11 | [overview](cases/dragon_lair-003_overview.png) / [detail](cases/dragon_lair-003_detail.png) |
| [dragon_lair-004](#dragon_lair-004) | A | Minor | (-23.2, 12.8; -0.01) | (-29.2, 13.2; -0.02) | 7.5 m | 5.7 m | 6.0 m | +1.8 m | 11 | [overview](cases/dragon_lair-004_overview.png) / [detail](cases/dragon_lair-004_detail.png) |
| [dragon_lair-005](#dragon_lair-005) | A | Minor | (-30.8, -14.8; -0.06) | (-26.8, -14.2; -0.02) | 5.5 m | 3.8 m | 4.0 m | +1.7 m | 8 | [overview](cases/dragon_lair-005_overview.png) / [detail](cases/dragon_lair-005_detail.png) |
| [dragon_lair-006](#dragon_lair-006) | A | Minor | (7.8, 29.2; -0.01) | (7.2, 25.2; 0.02) | 5.5 m | 3.8 m | 4.0 m | +1.7 m | 7 | [overview](cases/dragon_lair-006_overview.png) / [detail](cases/dragon_lair-006_detail.png) |
| [dragon_lair-007](#dragon_lair-007) | B | Minor | (16.2, 20.8; 0.01) | (10.2, 23.2; 0.00) | 7.9 m | 6.2 m | 6.5 m | +1.7 m | 18 | [overview](cases/dragon_lair-007_overview.png) / [detail](cases/dragon_lair-007_detail.png) |
| [dragon_lair-008](#dragon_lair-008) | B | Minor | (31.8, -9.2; -0.11) | (26.8, -6.8; -0.00) | 6.9 m | 5.3 m | 5.6 m | +1.6 m | 14 | [overview](cases/dragon_lair-008_overview.png) / [detail](cases/dragon_lair-008_detail.png) |
| [dragon_lair-009](#dragon_lair-009) | B | Minor | (16.8, 18.8; 0.00) | (21.2, 16.2; -0.02) | 6.4 m | 4.8 m | 5.1 m | +1.6 m | 11 | [overview](cases/dragon_lair-009_overview.png) / [detail](cases/dragon_lair-009_detail.png) |
| [dragon_lair-010](#dragon_lair-010) | A | Minor | (-18.2, 23.2; 0.01) | (-8.2, 24.2; 0.00) | 11.0 m | 9.7 m | 10.0 m | +1.3 m | 20 | [overview](cases/dragon_lair-010_overview.png) / [detail](cases/dragon_lair-010_detail.png) |
| [dragon_lair-011](#dragon_lair-011) | A | Minor | (0.8, 34.2; 0.09) | (4.8, 32.2; 0.01) | 5.4 m | 4.2 m | 4.5 m | +1.2 m | 10 | [overview](cases/dragon_lair-011_overview.png) / [detail](cases/dragon_lair-011_detail.png) |
| [dragon_lair-012](#dragon_lair-012) | A | Minor | (-2.2, -24.8; -0.00) | (-3.2, -29.2; 0.05) | 5.5 m | 4.3 m | 4.6 m | +1.2 m | 9 | [overview](cases/dragon_lair-012_overview.png) / [detail](cases/dragon_lair-012_detail.png) |
| [dragon_lair-013](#dragon_lair-013) | A | Minor | (7.8, 30.2; -0.07) | (5.8, 31.2; -0.06) | 3.0 m | 2.0 m | 2.2 m | +1.0 m | 8 | [overview](cases/dragon_lair-013_overview.png) / [detail](cases/dragon_lair-013_detail.png) |

## Cases

### dragon_lair-001

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `dragon_lair`
- **Origin A:** x=0.750, z=34.750, y=0.000
- **Destination B:** x=1.250, z=36.250, y=0.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 0.5..1.0 in x and 35.0..36.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-001 overview](cases/dragon_lair-001_overview.png)

![dragon_lair-001 detail](cases/dragon_lair-001_detail.png)

Evidence data: [`cases/dragon_lair-001.json`](cases/dragon_lair-001.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-002

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 15

- **Map:** `dragon_lair`
- **Origin A:** x=25.250, z=2.750, y=-0.001
- **Destination B:** x=24.750, z=10.750, y=0.007
- **Server route:** 20 waypoints, 9.50 m, versus 8.02 m straight-line and 7.71 m actual client walk.
- **Client direct walk:** succeeded in 121 physics frames; endpoint distance 0.31 m; track touched 12 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 15. The cluster spans 24.5..25.0 in x and 3.0..10.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-002 overview](cases/dragon_lair-002_overview.png)

![dragon_lair-002 detail](cases/dragon_lair-002_detail.png)

Evidence data: [`cases/dragon_lair-002.json`](cases/dragon_lair-002.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-003

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 11

- **Map:** `dragon_lair`
- **Origin A:** x=-1.750, z=32.250, y=0.056
- **Destination B:** x=-7.250, z=31.750, y=-0.003
- **Server route:** 15 waypoints, 7.00 m, versus 5.52 m straight-line and 5.22 m actual client walk.
- **Client direct walk:** succeeded in 82 physics frames; endpoint distance 0.30 m; track touched 8 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 11. The cluster spans -7.5..-2.0 in x and 32.0..32.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-003 overview](cases/dragon_lair-003_overview.png)

![dragon_lair-003 detail](cases/dragon_lair-003_detail.png)

Evidence data: [`cases/dragon_lair-003.json`](cases/dragon_lair-003.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-004

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 11

- **Map:** `dragon_lair`
- **Origin A:** x=-23.250, z=12.750, y=-0.009
- **Destination B:** x=-29.250, z=13.250, y=-0.018
- **Server route:** 16 waypoints, 7.50 m, versus 6.02 m straight-line and 5.73 m actual client walk.
- **Client direct walk:** succeeded in 90 physics frames; endpoint distance 0.29 m; track touched 9 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 11. The cluster spans -29.0..-23.5 in x and 12.5..13.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-004 overview](cases/dragon_lair-004_overview.png)

![dragon_lair-004 detail](cases/dragon_lair-004_detail.png)

Evidence data: [`cases/dragon_lair-004.json`](cases/dragon_lair-004.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-005

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 8

- **Map:** `dragon_lair`
- **Origin A:** x=-30.750, z=-14.750, y=-0.058
- **Destination B:** x=-26.750, z=-14.250, y=-0.018
- **Server route:** 12 waypoints, 5.50 m, versus 4.03 m straight-line and 3.76 m actual client walk.
- **Client direct walk:** succeeded in 59 physics frames; endpoint distance 0.27 m; track touched 6 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 8. The cluster spans -31.0..-27.0 in x and -14.5..-14.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-005 overview](cases/dragon_lair-005_overview.png)

![dragon_lair-005 detail](cases/dragon_lair-005_detail.png)

Evidence data: [`cases/dragon_lair-005.json`](cases/dragon_lair-005.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-006

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 7

- **Map:** `dragon_lair`
- **Origin A:** x=7.750, z=29.250, y=-0.009
- **Destination B:** x=7.250, z=25.250, y=0.016
- **Server route:** 12 waypoints, 5.50 m, versus 4.03 m straight-line and 3.76 m actual client walk.
- **Client direct walk:** succeeded in 59 physics frames; endpoint distance 0.28 m; track touched 6 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 7. The cluster spans 7.0..7.5 in x and 25.5..29.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-006 overview](cases/dragon_lair-006_overview.png)

![dragon_lair-006 detail](cases/dragon_lair-006_detail.png)

Evidence data: [`cases/dragon_lair-006.json`](cases/dragon_lair-006.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-007

**Class B** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 18

- **Map:** `dragon_lair`
- **Origin A:** x=16.250, z=20.750, y=0.008
- **Destination B:** x=10.250, z=23.250, y=0.001
- **Server route:** 16 waypoints, 7.91 m, versus 6.50 m straight-line and 6.24 m actual client walk.
- **Client direct walk:** succeeded in 98 physics frames; endpoint distance 0.26 m; track touched 6 candidate missing cell(s); client-navigation gap along track 1.41 m.
- **Missing client-navigation cells in this cluster:** 18. The cluster spans 9.0..16.5 in x and 21.0..24.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. The real client walk also crossed cells absent from the client navmesh (a client-side navigation hole); the server is not the only layer missing this ground. This map also contains a navigation link that the server ignores.

![dragon_lair-007 overview](cases/dragon_lair-007_overview.png)

![dragon_lair-007 detail](cases/dragon_lair-007_detail.png)

Evidence data: [`cases/dragon_lair-007.json`](cases/dragon_lair-007.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-008

**Class B** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 14

- **Map:** `dragon_lair`
- **Origin A:** x=31.750, z=-9.250, y=-0.113
- **Destination B:** x=26.750, z=-6.750, y=-0.002
- **Server route:** 14 waypoints, 6.91 m, versus 5.59 m straight-line and 5.29 m actual client walk.
- **Client direct walk:** succeeded in 83 physics frames; endpoint distance 0.31 m; track touched 5 candidate missing cell(s); client-navigation gap along track 1.00 m.
- **Missing client-navigation cells in this cluster:** 14. The cluster spans 27.0..32.5 in x and -9.5..-6.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. The real client walk also crossed cells absent from the client navmesh (a client-side navigation hole); the server is not the only layer missing this ground. This map also contains a navigation link that the server ignores.

![dragon_lair-008 overview](cases/dragon_lair-008_overview.png)

![dragon_lair-008 detail](cases/dragon_lair-008_detail.png)

Evidence data: [`cases/dragon_lair-008.json`](cases/dragon_lair-008.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-009

**Class B** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 11

- **Map:** `dragon_lair`
- **Origin A:** x=16.750, z=18.750, y=0.004
- **Destination B:** x=21.250, z=16.250, y=-0.022
- **Server route:** 13 waypoints, 6.41 m, versus 5.15 m straight-line and 4.84 m actual client walk.
- **Client direct walk:** succeeded in 76 physics frames; endpoint distance 0.31 m; track touched 5 candidate missing cell(s); client-navigation gap along track 1.00 m.
- **Missing client-navigation cells in this cluster:** 11. The cluster spans 17.0..21.5 in x and 16.5..19.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. The real client walk also crossed cells absent from the client navmesh (a client-side navigation hole); the server is not the only layer missing this ground. This map also contains a navigation link that the server ignores.

![dragon_lair-009 overview](cases/dragon_lair-009_overview.png)

![dragon_lair-009 detail](cases/dragon_lair-009_detail.png)

Evidence data: [`cases/dragon_lair-009.json`](cases/dragon_lair-009.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-010

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 20

- **Map:** `dragon_lair`
- **Origin A:** x=-18.250, z=23.250, y=0.008
- **Destination B:** x=-8.250, z=24.250, y=0.004
- **Server route:** 23 waypoints, 11.00 m, versus 10.05 m straight-line and 9.74 m actual client walk.
- **Client direct walk:** succeeded in 153 physics frames; endpoint distance 0.31 m; track touched 17 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 20. The cluster spans -18.5..-8.5 in x and 23.5..24.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-010 overview](cases/dragon_lair-010_overview.png)

![dragon_lair-010 detail](cases/dragon_lair-010_detail.png)

Evidence data: [`cases/dragon_lair-010.json`](cases/dragon_lair-010.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-011

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 10

- **Map:** `dragon_lair`
- **Origin A:** x=0.750, z=34.250, y=0.088
- **Destination B:** x=4.750, z=32.250, y=0.010
- **Server route:** 11 waypoints, 5.41 m, versus 4.47 m straight-line and 4.20 m actual client walk.
- **Client direct walk:** succeeded in 66 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 10. The cluster spans 1.0..5.0 in x and 32.5..34.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-011 overview](cases/dragon_lair-011_overview.png)

![dragon_lair-011 detail](cases/dragon_lair-011_detail.png)

Evidence data: [`cases/dragon_lair-011.json`](cases/dragon_lair-011.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-012

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.2 m · **missing cells:** 9

- **Map:** `dragon_lair`
- **Origin A:** x=-2.250, z=-24.750, y=-0.001
- **Destination B:** x=-3.250, z=-29.250, y=0.046
- **Server route:** 12 waypoints, 5.50 m, versus 4.61 m straight-line and 4.33 m actual client walk.
- **Client direct walk:** succeeded in 68 physics frames; endpoint distance 0.28 m; track touched 8 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 9. The cluster spans -3.0..-2.5 in x and -29.5..-25.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-012 overview](cases/dragon_lair-012_overview.png)

![dragon_lair-012 detail](cases/dragon_lair-012_detail.png)

Evidence data: [`cases/dragon_lair-012.json`](cases/dragon_lair-012.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

### dragon_lair-013

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.0 m · **missing cells:** 8

- **Map:** `dragon_lair`
- **Origin A:** x=7.750, z=30.250, y=-0.072
- **Destination B:** x=5.750, z=31.250, y=-0.064
- **Server route:** 7 waypoints, 3.00 m, versus 2.24 m straight-line and 1.97 m actual client walk.
- **Client direct walk:** succeeded in 31 physics frames; endpoint distance 0.26 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 8. The cluster spans 6.0..8.5 in x and 29.0..31.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. This map also contains a navigation link that the server ignores.

![dragon_lair-013 overview](cases/dragon_lair-013_overview.png)

![dragon_lair-013 detail](cases/dragon_lair-013_detail.png)

Evidence data: [`cases/dragon_lair-013.json`](cases/dragon_lair-013.json). Path data is also in [`dragon_lair_accepted.json`](dragon_lair_accepted.json).

## Rejected candidates

None.
