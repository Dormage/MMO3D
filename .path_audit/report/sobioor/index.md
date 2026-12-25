# Navigation audit — sobioor

Read-only audit of `sobioor` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/sobioor.nav`
- SHA-256: `bf8e44d357486311010e155c0feebc2651ee68109be36e61f3c98eead7f571e1`
- Server navigation links exported: 0 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **2** (high 2, medium 0, minor 0)
- Category A (direct walk stays on the client navmesh except the candidate patch): **2**
- Category B (direct walk also crosses a hole in the client navmesh): **0**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 26 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

This map exports no navigation links.

No large client-navigation area was found without a server contact. There may still be smaller disconnected pieces; see `sobioor_structure.json`.

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [sobioor-001](#sobioor-001) | A | High | (-52.2, 13.2; 0.00) | (-51.2, 13.8; 0.00) | 24.2 m | 0.8 m | 1.1 m | +23.3 m | 2 | [overview](cases/sobioor-001_overview.png) / [detail](cases/sobioor-001_detail.png) |
| [sobioor-002](#sobioor-002) | A | High | (15.8, -41.8; 2.89) | (14.8, -42.8; 2.46) | 16.4 m | 1.2 m | 1.4 m | +15.3 m | 1 | [overview](cases/sobioor-002_overview.png) / [detail](cases/sobioor-002_detail.png) |

## Cases

### sobioor-001

**Class A** · **Priority:** High · **server extra vs client walk:** +23.3 m · **missing cells:** 2

- **Map:** `sobioor`
- **Origin A:** x=-52.250, z=13.250, y=0.000
- **Destination B:** x=-51.250, z=13.750, y=0.000
- **Server route:** 46 waypoints, 24.16 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -52.0..-51.5 in x and 13.0..14.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![sobioor-001 overview](cases/sobioor-001_overview.png)

![sobioor-001 detail](cases/sobioor-001_detail.png)

Evidence data: [`cases/sobioor-001.json`](cases/sobioor-001.json). Path data is also in [`sobioor_accepted.json`](sobioor_accepted.json).

### sobioor-002

**Class A** · **Priority:** High · **server extra vs client walk:** +15.3 m · **missing cells:** 1

- **Map:** `sobioor`
- **Origin A:** x=15.750, z=-41.750, y=2.894
- **Destination B:** x=14.750, z=-42.750, y=2.465
- **Server route:** 33 waypoints, 16.41 m, versus 1.41 m straight-line and 1.15 m actual client walk.
- **Client direct walk:** succeeded in 16 physics frames; endpoint distance 0.33 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 15.0..15.5 in x and -42.5..-42.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![sobioor-002 overview](cases/sobioor-002_overview.png)

![sobioor-002 detail](cases/sobioor-002_detail.png)

Evidence data: [`cases/sobioor-002.json`](cases/sobioor-002.json). Path data is also in [`sobioor_accepted.json`](sobioor_accepted.json).

## Rejected candidates

None.
