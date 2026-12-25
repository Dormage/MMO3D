# Navigation audit — island

Read-only audit of `island` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/island.nav`
- SHA-256: `cec2e6f21391c4eff5b5db1a535fbc67b8c242df741ee2f698251c99fd9fd994`
- Server navigation links exported: 0 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **198** (high 5, medium 97, minor 96)
- Category A (direct walk stays on the client navmesh except the candidate patch): **197**
- Category B (direct walk also crosses a hole in the client navmesh): **1**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 924 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

This map exports no navigation links.

No large client-navigation area was found without a server contact. There may still be smaller disconnected pieces; see `island_structure.json`.

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [island-001](#island-001) | A | High | (-112.8, 53.8; 6.00) | (-111.8, 54.2; 6.00) | 12.4 m | 0.8 m | 1.1 m | +11.6 m | 1 | [overview](cases/island-001_overview.png) / [detail](cases/island-001_detail.png) |
| [island-002](#island-002) | A | High | (8.8, 85.8; 3.00) | (7.8, 86.2; 3.00) | 11.3 m | 0.8 m | 1.1 m | +10.5 m | 1 | [overview](cases/island-002_overview.png) / [detail](cases/island-002_detail.png) |
| [island-003](#island-003) | A | High | (16.2, -58.2; 0.00) | (17.2, -57.8; 0.00) | 9.9 m | 0.8 m | 1.1 m | +9.1 m | 1 | [overview](cases/island-003_overview.png) / [detail](cases/island-003_detail.png) |
| [island-004](#island-004) | A | High | (-124.2, 114.8; 6.00) | (-124.2, 116.8; 6.00) | 10.4 m | 1.7 m | 2.0 m | +8.7 m | 4 | [overview](cases/island-004_overview.png) / [detail](cases/island-004_detail.png) |
| [island-005](#island-005) | A | High | (14.2, 54.8; 3.00) | (12.2, 55.8; 3.00) | 9.1 m | 2.0 m | 2.2 m | +7.1 m | 4 | [overview](cases/island-005_overview.png) / [detail](cases/island-005_detail.png) |
| [island-006](#island-006) | A | Medium | (-87.8, 74.2; 6.00) | (-87.2, 72.8; 6.00) | 5.0 m | 1.3 m | 1.6 m | +3.7 m | 2 | [overview](cases/island-006_overview.png) / [detail](cases/island-006_detail.png) |
| [island-007](#island-007) | A | Medium | (62.8, -55.8; 5.00) | (60.2, -54.8; 5.00) | 5.9 m | 2.4 m | 2.7 m | +3.5 m | 4 | [overview](cases/island-007_overview.png) / [detail](cases/island-007_detail.png) |
| [island-008](#island-008) | A | Medium | (94.2, 7.8; 7.00) | (93.8, 9.2; 7.00) | 4.7 m | 1.3 m | 1.6 m | +3.4 m | 2 | [overview](cases/island-008_overview.png) / [detail](cases/island-008_detail.png) |
| [island-009](#island-009) | A | Medium | (-61.2, 108.8; 6.00) | (-61.2, 109.8; 6.00) | 4.0 m | 0.7 m | 1.0 m | +3.3 m | 1 | [overview](cases/island-009_overview.png) / [detail](cases/island-009_detail.png) |
| [island-010](#island-010) | A | Medium | (62.2, -62.8; 5.00) | (62.2, -61.2; 5.00) | 4.5 m | 1.2 m | 1.5 m | +3.3 m | 2 | [overview](cases/island-010_overview.png) / [detail](cases/island-010_detail.png) |
| [island-011](#island-011) | A | Medium | (-9.2, -56.2; 0.00) | (-9.2, -54.8; 0.00) | 4.5 m | 1.2 m | 1.5 m | +3.3 m | 2 | [overview](cases/island-011_overview.png) / [detail](cases/island-011_detail.png) |
| [island-012](#island-012) | A | Medium | (-0.8, 63.8; 3.00) | (0.8, 63.8; 3.00) | 4.5 m | 1.2 m | 1.5 m | +3.3 m | 2 | [overview](cases/island-012_overview.png) / [detail](cases/island-012_detail.png) |
| [island-013](#island-013) | A | Medium | (-94.8, 63.2; 6.00) | (-94.8, 64.8; 6.00) | 4.5 m | 1.2 m | 1.5 m | +3.3 m | 2 | [overview](cases/island-013_overview.png) / [detail](cases/island-013_detail.png) |
| [island-014](#island-014) | A | Medium | (-54.2, 92.2; 6.00) | (-54.2, 93.8; 6.00) | 4.5 m | 1.2 m | 1.5 m | +3.3 m | 2 | [overview](cases/island-014_overview.png) / [detail](cases/island-014_detail.png) |
| [island-015](#island-015) | A | Medium | (-64.2, 118.2; 6.00) | (-64.2, 119.8; 6.00) | 4.5 m | 1.2 m | 1.5 m | +3.3 m | 2 | [overview](cases/island-015_overview.png) / [detail](cases/island-015_detail.png) |
| [island-016](#island-016) | B | Medium | (-85.2, -110.2; 10.00) | (-88.2, -108.8; 10.00) | 5.9 m | 3.1 m | 3.4 m | +2.9 m | 5 | [overview](cases/island-016_overview.png) / [detail](cases/island-016_detail.png) |
| [island-017](#island-017) | A | Medium | (114.2, -74.2; 12.00) | (111.8, -73.2; 12.00) | 5.2 m | 2.4 m | 2.7 m | +2.8 m | 4 | [overview](cases/island-017_overview.png) / [detail](cases/island-017_detail.png) |
| [island-018](#island-018) | A | Medium | (22.2, 65.2; 3.00) | (24.8, 64.2; 3.00) | 5.2 m | 2.4 m | 2.7 m | +2.8 m | 4 | [overview](cases/island-018_overview.png) / [detail](cases/island-018_detail.png) |
| [island-019](#island-019) | A | Medium | (69.8, 109.8; 7.00) | (72.2, 108.8; 7.00) | 5.2 m | 2.4 m | 2.7 m | +2.8 m | 4 | [overview](cases/island-019_overview.png) / [detail](cases/island-019_detail.png) |
| [island-020](#island-020) | A | Medium | (90.8, -107.2; 12.00) | (89.8, -104.8; 12.00) | 5.2 m | 2.4 m | 2.7 m | +2.8 m | 4 | [overview](cases/island-020_overview.png) / [detail](cases/island-020_detail.png) |
| [island-021](#island-021) | A | Medium | (-75.8, -1.2; 4.00) | (-76.2, 1.8; 4.00) | 5.5 m | 2.7 m | 3.0 m | +2.8 m | 5 | [overview](cases/island-021_overview.png) / [detail](cases/island-021_detail.png) |
| [island-022](#island-022) | A | Medium | (-87.2, 65.8; 6.00) | (-87.8, 67.2; 6.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/island-022_overview.png) / [detail](cases/island-022_detail.png) |
| [island-023](#island-023) | A | Medium | (-115.2, -94.8; 10.00) | (-116.8, -94.2; 10.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/island-023_overview.png) / [detail](cases/island-023_detail.png) |
| [island-024](#island-024) | A | Medium | (-120.8, 108.2; 6.00) | (-122.2, 108.8; 6.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/island-024_overview.png) / [detail](cases/island-024_detail.png) |
| [island-025](#island-025) | A | Medium | (-97.8, 62.2; 6.00) | (-99.2, 62.8; 6.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/island-025_overview.png) / [detail](cases/island-025_detail.png) |
| [island-026](#island-026) | A | Medium | (62.8, -112.8; 12.00) | (62.2, -111.2; 12.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/island-026_overview.png) / [detail](cases/island-026_detail.png) |
| [island-027](#island-027) | A | Medium | (-103.2, 60.8; 6.00) | (-104.8, 61.2; 6.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/island-027_overview.png) / [detail](cases/island-027_detail.png) |
| [island-028](#island-028) | A | Medium | (7.8, -33.2; 0.00) | (6.2, -32.8; 0.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/island-028_overview.png) / [detail](cases/island-028_detail.png) |
| [island-029](#island-029) | A | Medium | (18.8, 98.8; 3.00) | (18.2, 100.8; 3.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-029_overview.png) / [detail](cases/island-029_detail.png) |
| [island-030](#island-030) | A | Medium | (-12.2, -110.2; 4.00) | (-14.2, -109.8; 4.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-030_overview.png) / [detail](cases/island-030_detail.png) |
| [island-031](#island-031) | A | Medium | (-36.8, 5.8; 0.00) | (-37.2, 7.8; 0.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-031_overview.png) / [detail](cases/island-031_detail.png) |
| [island-032](#island-032) | A | Medium | (98.8, 61.8; 7.00) | (98.2, 63.8; 7.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-032_overview.png) / [detail](cases/island-032_detail.png) |
| [island-033](#island-033) | A | Medium | (2.2, 61.2; 3.00) | (1.8, 63.2; 3.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-033_overview.png) / [detail](cases/island-033_detail.png) |
| [island-034](#island-034) | A | Medium | (8.2, -39.2; 0.00) | (7.8, -37.2; 0.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-034_overview.png) / [detail](cases/island-034_detail.png) |
| [island-035](#island-035) | A | Medium | (-13.8, -12.8; 0.00) | (-14.2, -10.8; 0.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-035_overview.png) / [detail](cases/island-035_detail.png) |
| [island-036](#island-036) | A | Medium | (27.8, -16.8; 0.00) | (25.8, -16.2; 0.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-036_overview.png) / [detail](cases/island-036_detail.png) |
| [island-037](#island-037) | A | Medium | (-16.8, -48.8; 0.00) | (-18.8, -48.2; 0.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-037_overview.png) / [detail](cases/island-037_detail.png) |
| [island-038](#island-038) | A | Medium | (-35.8, 13.2; 0.00) | (-36.2, 15.2; 0.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/island-038_overview.png) / [detail](cases/island-038_detail.png) |
| [island-039](#island-039) | A | Medium | (-63.8, 106.8; 6.00) | (-62.8, 107.2; 6.00) | 3.5 m | 0.8 m | 1.1 m | +2.7 m | 1 | [overview](cases/island-039_overview.png) / [detail](cases/island-039_detail.png) |
| [island-040](#island-040) | A | Medium | (-22.8, 4.8; 0.00) | (-24.2, 6.2; 0.00) | 4.4 m | 1.8 m | 2.1 m | +2.6 m | 2 | [overview](cases/island-040_overview.png) / [detail](cases/island-040_detail.png) |
| [island-041](#island-041) | A | Medium | (-82.8, 107.8; 6.00) | (-83.8, 108.8; 6.00) | 3.7 m | 1.1 m | 1.4 m | +2.6 m | 1 | [overview](cases/island-041_overview.png) / [detail](cases/island-041_detail.png) |
| [island-042](#island-042) | A | Medium | (112.2, 77.2; 7.00) | (111.8, 77.8; 7.00) | 3.0 m | 0.4 m | 0.7 m | +2.6 m | 1 | [overview](cases/island-042_overview.png) / [detail](cases/island-042_detail.png) |
| [island-043](#island-043) | A | Medium | (58.2, -94.8; 12.00) | (57.2, -93.8; 11.90) | 3.7 m | 1.2 m | 1.4 m | +2.5 m | 2 | [overview](cases/island-043_overview.png) / [detail](cases/island-043_detail.png) |
| [island-044](#island-044) | A | Medium | (-111.8, 72.2; 6.00) | (-110.2, 72.8; 6.00) | 3.7 m | 1.3 m | 1.6 m | +2.4 m | 2 | [overview](cases/island-044_overview.png) / [detail](cases/island-044_detail.png) |
| [island-045](#island-045) | A | Medium | (-19.2, -38.2; 0.00) | (-18.8, -36.8; 0.00) | 3.7 m | 1.3 m | 1.6 m | +2.4 m | 2 | [overview](cases/island-045_overview.png) / [detail](cases/island-045_detail.png) |
| [island-046](#island-046) | A | Medium | (106.8, -107.2; 12.00) | (108.2, -106.8; 12.00) | 3.7 m | 1.3 m | 1.6 m | +2.4 m | 2 | [overview](cases/island-046_overview.png) / [detail](cases/island-046_detail.png) |
| [island-047](#island-047) | A | Medium | (90.2, 116.2; 7.00) | (91.8, 116.8; 7.00) | 3.7 m | 1.3 m | 1.6 m | +2.4 m | 2 | [overview](cases/island-047_overview.png) / [detail](cases/island-047_detail.png) |
| [island-048](#island-048) | A | Medium | (-112.8, 109.8; 6.00) | (-114.8, 110.2; 6.00) | 4.2 m | 1.8 m | 2.1 m | +2.4 m | 3 | [overview](cases/island-048_overview.png) / [detail](cases/island-048_detail.png) |
| [island-049](#island-049) | A | Medium | (-28.8, 4.8; 0.00) | (-29.2, 6.8; 0.00) | 4.2 m | 1.8 m | 2.1 m | +2.4 m | 3 | [overview](cases/island-049_overview.png) / [detail](cases/island-049_detail.png) |
| [island-050](#island-050) | A | Medium | (37.8, -23.8; 0.00) | (35.8, -23.2; 0.00) | 4.2 m | 1.8 m | 2.1 m | +2.4 m | 3 | [overview](cases/island-050_overview.png) / [detail](cases/island-050_detail.png) |
| [island-051](#island-051) | A | Medium | (-66.8, 89.2; 6.00) | (-66.8, 92.8; 6.00) | 5.5 m | 3.2 m | 3.5 m | +2.3 m | 6 | [overview](cases/island-051_overview.png) / [detail](cases/island-051_detail.png) |
| [island-052](#island-052) | A | Medium | (-13.2, -93.8; 4.00) | (-6.2, -93.8; 4.00) | 9.0 m | 6.7 m | 7.0 m | +2.3 m | 13 | [overview](cases/island-052_overview.png) / [detail](cases/island-052_detail.png) |
| [island-053](#island-053) | A | Medium | (-106.2, -90.8; 10.00) | (-110.2, -90.8; 10.00) | 6.0 m | 3.7 m | 4.0 m | +2.3 m | 7 | [overview](cases/island-053_overview.png) / [detail](cases/island-053_detail.png) |
| [island-054](#island-054) | A | Medium | (-38.8, -13.8; 0.00) | (-38.8, -12.8; 0.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-054_overview.png) / [detail](cases/island-054_detail.png) |
| [island-055](#island-055) | A | Medium | (3.8, -79.2; 4.00) | (2.8, -79.2; 4.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-055_overview.png) / [detail](cases/island-055_detail.png) |
| [island-056](#island-056) | A | Medium | (3.8, 92.2; 3.00) | (2.8, 92.2; 3.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-056_overview.png) / [detail](cases/island-056_detail.png) |
| [island-057](#island-057) | A | Medium | (24.8, -19.8; 0.00) | (25.8, -19.8; 0.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-057_overview.png) / [detail](cases/island-057_detail.png) |
| [island-058](#island-058) | A | Medium | (26.8, 87.8; 3.00) | (25.8, 87.8; 3.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-058_overview.png) / [detail](cases/island-058_detail.png) |
| [island-059](#island-059) | A | Medium | (90.2, -24.2; 7.00) | (90.2, -23.2; 7.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-059_overview.png) / [detail](cases/island-059_detail.png) |
| [island-060](#island-060) | A | Medium | (33.2, -31.8; 0.00) | (33.2, -30.8; 0.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-060_overview.png) / [detail](cases/island-060_detail.png) |
| [island-061](#island-061) | A | Medium | (12.2, -98.2; 4.00) | (12.2, -97.2; 4.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-061_overview.png) / [detail](cases/island-061_detail.png) |
| [island-062](#island-062) | A | Medium | (-98.8, -69.8; 10.00) | (-99.8, -69.8; 10.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-062_overview.png) / [detail](cases/island-062_detail.png) |
| [island-063](#island-063) | A | Medium | (102.2, -73.2; 12.00) | (102.2, -72.2; 12.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-063_overview.png) / [detail](cases/island-063_detail.png) |
| [island-064](#island-064) | A | Medium | (-95.8, 119.2; 6.00) | (-94.8, 119.2; 6.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-064_overview.png) / [detail](cases/island-064_detail.png) |
| [island-065](#island-065) | A | Medium | (-109.8, -75.8; 10.00) | (-109.8, -74.8; 10.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-065_overview.png) / [detail](cases/island-065_detail.png) |
| [island-066](#island-066) | A | Medium | (-103.2, 92.2; 6.00) | (-104.2, 92.2; 6.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-066_overview.png) / [detail](cases/island-066_detail.png) |
| [island-067](#island-067) | A | Medium | (-108.2, -76.2; 10.00) | (-109.2, -76.2; 10.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-067_overview.png) / [detail](cases/island-067_detail.png) |
| [island-068](#island-068) | A | Medium | (-87.8, -20.2; 4.00) | (-88.8, -20.2; 4.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/island-068_overview.png) / [detail](cases/island-068_detail.png) |
| [island-069](#island-069) | A | Medium | (62.8, -63.2; 5.00) | (64.2, -63.2; 5.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-069_overview.png) / [detail](cases/island-069_detail.png) |
| [island-070](#island-070) | A | Medium | (-63.2, 73.2; 6.00) | (-61.8, 73.2; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-070_overview.png) / [detail](cases/island-070_detail.png) |
| [island-071](#island-071) | A | Medium | (100.2, -14.8; 7.00) | (100.2, -13.2; 7.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-071_overview.png) / [detail](cases/island-071_detail.png) |
| [island-072](#island-072) | A | Medium | (-92.2, -3.8; 4.00) | (-92.2, -2.2; 4.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-072_overview.png) / [detail](cases/island-072_detail.png) |
| [island-073](#island-073) | A | Medium | (-94.8, 0.2; 4.00) | (-94.8, 1.8; 4.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-073_overview.png) / [detail](cases/island-073_detail.png) |
| [island-074](#island-074) | A | Medium | (6.8, 83.2; 3.00) | (8.2, 83.2; 3.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-074_overview.png) / [detail](cases/island-074_detail.png) |
| [island-075](#island-075) | A | Medium | (-18.2, 29.8; 0.00) | (-16.8, 29.8; 0.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-075_overview.png) / [detail](cases/island-075_detail.png) |
| [island-076](#island-076) | A | Medium | (26.8, -45.2; 0.00) | (25.2, -45.2; 0.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-076_overview.png) / [detail](cases/island-076_detail.png) |
| [island-077](#island-077) | A | Medium | (-24.8, 25.8; 0.00) | (-24.8, 27.2; 0.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-077_overview.png) / [detail](cases/island-077_detail.png) |
| [island-078](#island-078) | A | Medium | (-3.2, -24.8; 0.00) | (-3.2, -23.2; 0.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-078_overview.png) / [detail](cases/island-078_detail.png) |
| [island-079](#island-079) | A | Medium | (17.8, 15.8; 0.00) | (16.2, 15.8; 0.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-079_overview.png) / [detail](cases/island-079_detail.png) |
| [island-080](#island-080) | A | Medium | (-22.8, -61.2; 1.00) | (-24.2, -61.2; 1.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-080_overview.png) / [detail](cases/island-080_detail.png) |
| [island-081](#island-081) | A | Medium | (-91.8, -4.2; 4.00) | (-90.2, -4.2; 4.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-081_overview.png) / [detail](cases/island-081_detail.png) |
| [island-082](#island-082) | A | Medium | (95.2, -118.2; 12.00) | (93.8, -118.2; 12.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-082_overview.png) / [detail](cases/island-082_detail.png) |
| [island-083](#island-083) | A | Medium | (-63.8, 73.8; 6.00) | (-63.8, 75.2; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-083_overview.png) / [detail](cases/island-083_detail.png) |
| [island-084](#island-084) | A | Medium | (88.8, -112.2; 12.00) | (90.2, -112.2; 12.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-084_overview.png) / [detail](cases/island-084_detail.png) |
| [island-085](#island-085) | A | Medium | (6.2, 83.8; 3.00) | (6.2, 85.2; 3.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-085_overview.png) / [detail](cases/island-085_detail.png) |
| [island-086](#island-086) | A | Medium | (-105.2, 92.8; 6.00) | (-105.2, 94.2; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-086_overview.png) / [detail](cases/island-086_detail.png) |
| [island-087](#island-087) | A | Medium | (-90.8, 79.2; 6.00) | (-92.2, 79.2; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-087_overview.png) / [detail](cases/island-087_detail.png) |
| [island-088](#island-088) | A | Medium | (-79.2, 115.2; 6.00) | (-80.8, 115.2; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-088_overview.png) / [detail](cases/island-088_detail.png) |
| [island-089](#island-089) | A | Medium | (113.8, -99.8; 12.00) | (112.2, -99.8; 12.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-089_overview.png) / [detail](cases/island-089_detail.png) |
| [island-090](#island-090) | A | Medium | (-108.2, 117.2; 6.00) | (-108.2, 118.8; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-090_overview.png) / [detail](cases/island-090_detail.png) |
| [island-091](#island-091) | A | Medium | (-81.2, 115.8; 6.00) | (-81.2, 117.2; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-091_overview.png) / [detail](cases/island-091_detail.png) |
| [island-092](#island-092) | A | Medium | (-113.8, 101.8; 6.00) | (-113.8, 103.2; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-092_overview.png) / [detail](cases/island-092_detail.png) |
| [island-093](#island-093) | A | Medium | (101.8, -99.8; 12.00) | (103.2, -99.8; 12.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-093_overview.png) / [detail](cases/island-093_detail.png) |
| [island-094](#island-094) | A | Medium | (110.2, -106.8; 12.00) | (110.2, -105.2; 12.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-094_overview.png) / [detail](cases/island-094_detail.png) |
| [island-095](#island-095) | A | Medium | (104.2, -73.8; 12.00) | (102.8, -73.8; 12.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-095_overview.png) / [detail](cases/island-095_detail.png) |
| [island-096](#island-096) | A | Medium | (-103.8, 85.8; 6.00) | (-105.2, 85.8; 6.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-096_overview.png) / [detail](cases/island-096_detail.png) |
| [island-097](#island-097) | A | Medium | (-19.2, -107.8; 4.00) | (-19.2, -106.2; 4.00) | 3.5 m | 1.2 m | 1.5 m | +2.3 m | 2 | [overview](cases/island-097_overview.png) / [detail](cases/island-097_detail.png) |
| [island-098](#island-098) | A | Medium | (6.2, 32.8; 0.00) | (6.2, 34.8; 0.00) | 4.0 m | 1.7 m | 2.0 m | +2.3 m | 3 | [overview](cases/island-098_overview.png) / [detail](cases/island-098_detail.png) |
| [island-099](#island-099) | A | Medium | (8.8, 32.2; 0.00) | (6.8, 32.2; 0.00) | 4.0 m | 1.7 m | 2.0 m | +2.3 m | 3 | [overview](cases/island-099_overview.png) / [detail](cases/island-099_detail.png) |
| [island-100](#island-100) | A | Medium | (109.8, 74.8; 7.00) | (111.8, 74.8; 7.00) | 4.0 m | 1.7 m | 2.0 m | +2.3 m | 3 | [overview](cases/island-100_overview.png) / [detail](cases/island-100_detail.png) |
| [island-101](#island-101) | A | Medium | (71.8, -95.2; 12.00) | (71.8, -92.8; 12.00) | 4.5 m | 2.2 m | 2.5 m | +2.3 m | 4 | [overview](cases/island-101_overview.png) / [detail](cases/island-101_detail.png) |
| [island-102](#island-102) | A | Medium | (-77.8, 93.2; 6.00) | (-74.8, 93.2; 6.00) | 5.0 m | 2.7 m | 3.0 m | +2.3 m | 5 | [overview](cases/island-102_overview.png) / [detail](cases/island-102_detail.png) |
| [island-103](#island-103) | A | Minor | (105.8, 108.2; 7.00) | (104.8, 111.2; 7.00) | 4.7 m | 2.9 m | 3.2 m | +1.8 m | 5 | [overview](cases/island-103_overview.png) / [detail](cases/island-103_detail.png) |
| [island-104](#island-104) | A | Minor | (-90.8, 1.2; 4.00) | (-91.8, 4.8; 4.00) | 5.2 m | 3.4 m | 3.6 m | +1.8 m | 6 | [overview](cases/island-104_overview.png) / [detail](cases/island-104_detail.png) |
| [island-105](#island-105) | A | Minor | (-25.2, 17.8; 0.00) | (-26.2, 20.2; 0.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-105_overview.png) / [detail](cases/island-105_detail.png) |
| [island-106](#island-106) | A | Minor | (13.2, 64.8; 3.00) | (15.8, 63.8; 3.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-106_overview.png) / [detail](cases/island-106_detail.png) |
| [island-107](#island-107) | A | Minor | (37.2, -17.2; 0.00) | (36.2, -14.8; 0.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-107_overview.png) / [detail](cases/island-107_detail.png) |
| [island-108](#island-108) | A | Minor | (108.2, 47.8; 7.00) | (105.8, 48.8; 7.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-108_overview.png) / [detail](cases/island-108_detail.png) |
| [island-109](#island-109) | A | Minor | (-23.2, -91.8; 4.00) | (-24.2, -89.2; 4.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-109_overview.png) / [detail](cases/island-109_detail.png) |
| [island-110](#island-110) | A | Minor | (-48.2, 88.8; 6.00) | (-49.2, 91.2; 6.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-110_overview.png) / [detail](cases/island-110_detail.png) |
| [island-111](#island-111) | A | Minor | (85.2, -7.2; 7.00) | (84.2, -4.8; 7.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-111_overview.png) / [detail](cases/island-111_detail.png) |
| [island-112](#island-112) | A | Minor | (52.8, 117.2; 7.00) | (51.8, 119.8; 7.00) | 4.2 m | 2.4 m | 2.7 m | +1.8 m | 4 | [overview](cases/island-112_overview.png) / [detail](cases/island-112_detail.png) |
| [island-113](#island-113) | A | Minor | (30.8, 69.2; 3.00) | (27.8, 69.8; 3.00) | 4.5 m | 2.7 m | 3.0 m | +1.8 m | 5 | [overview](cases/island-113_overview.png) / [detail](cases/island-113_detail.png) |
| [island-114](#island-114) | A | Minor | (40.8, 19.2; 0.00) | (40.2, 20.8; 0.02) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-114_overview.png) / [detail](cases/island-114_detail.png) |
| [island-115](#island-115) | A | Minor | (-111.8, 72.2; 6.00) | (-112.2, 73.8; 6.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-115_overview.png) / [detail](cases/island-115_detail.png) |
| [island-116](#island-116) | A | Minor | (117.2, 67.2; 7.00) | (118.8, 67.8; 7.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-116_overview.png) / [detail](cases/island-116_detail.png) |
| [island-117](#island-117) | A | Minor | (-100.2, 114.2; 6.00) | (-99.8, 112.8; 6.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-117_overview.png) / [detail](cases/island-117_detail.png) |
| [island-118](#island-118) | A | Minor | (-89.2, 104.8; 6.00) | (-89.8, 106.2; 6.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-118_overview.png) / [detail](cases/island-118_detail.png) |
| [island-119](#island-119) | A | Minor | (25.8, 87.8; 3.00) | (25.2, 89.2; 3.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-119_overview.png) / [detail](cases/island-119_detail.png) |
| [island-120](#island-120) | A | Minor | (75.2, -1.8; 7.00) | (73.8, -1.2; 7.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-120_overview.png) / [detail](cases/island-120_detail.png) |
| [island-121](#island-121) | A | Minor | (-117.8, 55.8; 6.00) | (-119.2, 56.2; 6.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-121_overview.png) / [detail](cases/island-121_detail.png) |
| [island-122](#island-122) | A | Minor | (100.8, -7.2; 7.00) | (100.2, -5.8; 7.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-122_overview.png) / [detail](cases/island-122_detail.png) |
| [island-123](#island-123) | A | Minor | (-3.8, -36.8; 0.00) | (-5.2, -36.2; 0.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-123_overview.png) / [detail](cases/island-123_detail.png) |
| [island-124](#island-124) | A | Minor | (-5.2, -36.2; 0.00) | (-4.8, -34.8; 0.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-124_overview.png) / [detail](cases/island-124_detail.png) |
| [island-125](#island-125) | A | Minor | (34.8, -32.2; 0.00) | (33.2, -31.8; 0.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-125_overview.png) / [detail](cases/island-125_detail.png) |
| [island-126](#island-126) | A | Minor | (51.8, 109.8; 7.00) | (53.2, 110.2; 7.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-126_overview.png) / [detail](cases/island-126_detail.png) |
| [island-127](#island-127) | A | Minor | (71.8, 94.8; 7.00) | (72.2, 92.8; 7.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-127_overview.png) / [detail](cases/island-127_detail.png) |
| [island-128](#island-128) | A | Minor | (-92.8, 79.8; 6.00) | (-93.2, 81.8; 6.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-128_overview.png) / [detail](cases/island-128_detail.png) |
| [island-129](#island-129) | A | Minor | (81.2, 81.2; 7.00) | (79.2, 81.8; 7.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-129_overview.png) / [detail](cases/island-129_detail.png) |
| [island-130](#island-130) | A | Minor | (-106.2, 116.8; 6.00) | (-108.2, 117.2; 6.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-130_overview.png) / [detail](cases/island-130_detail.png) |
| [island-131](#island-131) | A | Minor | (116.2, -123.2; 12.00) | (115.8, -121.2; 12.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-131_overview.png) / [detail](cases/island-131_detail.png) |
| [island-132](#island-132) | A | Minor | (-122.2, 122.8; 6.00) | (-121.8, 120.8; 6.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-132_overview.png) / [detail](cases/island-132_detail.png) |
| [island-133](#island-133) | A | Minor | (-121.8, -119.2; 10.00) | (-123.8, -118.8; 10.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-133_overview.png) / [detail](cases/island-133_detail.png) |
| [island-134](#island-134) | A | Minor | (-114.2, 116.2; 6.00) | (-114.8, 118.2; 6.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-134_overview.png) / [detail](cases/island-134_detail.png) |
| [island-135](#island-135) | A | Minor | (-116.8, 96.8; 6.00) | (-118.8, 97.2; 6.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-135_overview.png) / [detail](cases/island-135_detail.png) |
| [island-136](#island-136) | A | Minor | (13.2, 76.8; 3.00) | (12.8, 78.8; 3.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-136_overview.png) / [detail](cases/island-136_detail.png) |
| [island-137](#island-137) | A | Minor | (114.2, 52.8; 7.00) | (113.8, 54.8; 7.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-137_overview.png) / [detail](cases/island-137_detail.png) |
| [island-138](#island-138) | A | Minor | (72.8, 38.2; 2.00) | (72.2, 40.2; 2.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-138_overview.png) / [detail](cases/island-138_detail.png) |
| [island-139](#island-139) | A | Minor | (-6.2, -62.2; 0.00) | (-6.8, -60.2; 0.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-139_overview.png) / [detail](cases/island-139_detail.png) |
| [island-140](#island-140) | A | Minor | (-26.8, -21.8; 0.00) | (-28.8, -21.2; 0.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-140_overview.png) / [detail](cases/island-140_detail.png) |
| [island-141](#island-141) | A | Minor | (-10.8, -55.2; 0.00) | (-12.8, -54.8; 0.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-141_overview.png) / [detail](cases/island-141_detail.png) |
| [island-142](#island-142) | A | Minor | (95.2, 69.8; 7.00) | (97.2, 69.2; 7.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-142_overview.png) / [detail](cases/island-142_detail.png) |
| [island-143](#island-143) | A | Minor | (38.8, -38.8; 0.15) | (38.2, -37.2; 0.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/island-143_overview.png) / [detail](cases/island-143_detail.png) |
| [island-144](#island-144) | A | Minor | (-34.8, 108.8; 6.00) | (-37.2, 109.2; 6.00) | 4.0 m | 2.3 m | 2.5 m | +1.7 m | 4 | [overview](cases/island-144_overview.png) / [detail](cases/island-144_detail.png) |
| [island-145](#island-145) | A | Minor | (109.2, -11.8; 7.00) | (106.8, -11.2; 7.00) | 4.0 m | 2.3 m | 2.5 m | +1.7 m | 4 | [overview](cases/island-145_overview.png) / [detail](cases/island-145_detail.png) |
| [island-146](#island-146) | A | Minor | (-76.8, -98.8; 10.00) | (-76.2, -96.8; 9.77) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/island-146_overview.png) / [detail](cases/island-146_detail.png) |
| [island-147](#island-147) | A | Minor | (-63.8, -11.2; 4.00) | (-63.2, -10.2; 3.85) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/island-147_overview.png) / [detail](cases/island-147_detail.png) |
| [island-148](#island-148) | A | Minor | (-104.2, 70.8; 6.00) | (-104.8, 72.8; 6.00) | 3.2 m | 1.8 m | 2.1 m | +1.4 m | 3 | [overview](cases/island-148_overview.png) / [detail](cases/island-148_detail.png) |
| [island-149](#island-149) | A | Minor | (110.2, -121.8; 12.00) | (109.8, -119.8; 12.00) | 3.2 m | 1.8 m | 2.1 m | +1.4 m | 3 | [overview](cases/island-149_overview.png) / [detail](cases/island-149_detail.png) |
| [island-150](#island-150) | A | Minor | (8.8, 26.8; 0.00) | (6.8, 27.2; 0.00) | 3.2 m | 1.8 m | 2.1 m | +1.4 m | 3 | [overview](cases/island-150_overview.png) / [detail](cases/island-150_detail.png) |
| [island-151](#island-151) | A | Minor | (71.8, 31.8; 2.00) | (71.2, 33.8; 2.00) | 3.2 m | 1.8 m | 2.1 m | +1.4 m | 3 | [overview](cases/island-151_overview.png) / [detail](cases/island-151_detail.png) |
| [island-152](#island-152) | A | Minor | (-29.2, -2.2; 0.00) | (-31.2, -1.8; 0.00) | 3.2 m | 1.8 m | 2.1 m | +1.4 m | 3 | [overview](cases/island-152_overview.png) / [detail](cases/island-152_detail.png) |
| [island-153](#island-153) | A | Minor | (88.2, -111.2; 12.00) | (88.2, -110.2; 12.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/island-153_overview.png) / [detail](cases/island-153_detail.png) |
| [island-154](#island-154) | A | Minor | (106.2, -106.8; 12.00) | (106.2, -105.8; 12.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/island-154_overview.png) / [detail](cases/island-154_detail.png) |
| [island-155](#island-155) | A | Minor | (-112.8, 116.2; 6.00) | (-113.8, 116.2; 6.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/island-155_overview.png) / [detail](cases/island-155_detail.png) |
| [island-156](#island-156) | A | Minor | (-5.2, 77.8; 3.00) | (-6.8, 77.8; 3.08) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-156_overview.png) / [detail](cases/island-156_detail.png) |
| [island-157](#island-157) | A | Minor | (-47.8, 109.8; 6.00) | (-49.2, 109.8; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-157_overview.png) / [detail](cases/island-157_detail.png) |
| [island-158](#island-158) | A | Minor | (-54.8, 82.8; 6.00) | (-53.2, 82.8; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-158_overview.png) / [detail](cases/island-158_detail.png) |
| [island-159](#island-159) | A | Minor | (-52.2, 91.8; 6.00) | (-53.8, 91.8; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-159_overview.png) / [detail](cases/island-159_detail.png) |
| [island-160](#island-160) | A | Minor | (-53.2, 116.8; 6.00) | (-54.8, 116.8; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-160_overview.png) / [detail](cases/island-160_detail.png) |
| [island-161](#island-161) | A | Minor | (63.2, 98.2; 7.00) | (61.8, 98.2; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-161_overview.png) / [detail](cases/island-161_detail.png) |
| [island-162](#island-162) | A | Minor | (5.2, -44.2; 0.00) | (5.2, -42.8; 0.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-162_overview.png) / [detail](cases/island-162_detail.png) |
| [island-163](#island-163) | A | Minor | (9.2, -19.8; 0.00) | (7.8, -19.8; 0.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-163_overview.png) / [detail](cases/island-163_detail.png) |
| [island-164](#island-164) | A | Minor | (13.2, -34.8; 0.00) | (14.8, -34.8; 0.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-164_overview.png) / [detail](cases/island-164_detail.png) |
| [island-165](#island-165) | A | Minor | (-22.2, -12.8; 0.00) | (-22.2, -14.2; 0.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-165_overview.png) / [detail](cases/island-165_detail.png) |
| [island-166](#island-166) | A | Minor | (-1.2, -25.2; 0.00) | (-2.8, -25.2; 0.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-166_overview.png) / [detail](cases/island-166_detail.png) |
| [island-167](#island-167) | A | Minor | (95.8, 7.8; 7.00) | (94.2, 7.8; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-167_overview.png) / [detail](cases/island-167_detail.png) |
| [island-168](#island-168) | A | Minor | (72.2, 95.8; 7.00) | (70.8, 95.8; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-168_overview.png) / [detail](cases/island-168_detail.png) |
| [island-169](#island-169) | A | Minor | (-97.8, 109.2; 6.00) | (-96.2, 109.2; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-169_overview.png) / [detail](cases/island-169_detail.png) |
| [island-170](#island-170) | A | Minor | (78.8, 82.2; 7.00) | (78.8, 83.8; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-170_overview.png) / [detail](cases/island-170_detail.png) |
| [island-171](#island-171) | A | Minor | (-119.2, 77.2; 6.00) | (-119.2, 78.8; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-171_overview.png) / [detail](cases/island-171_detail.png) |
| [island-172](#island-172) | A | Minor | (73.8, 92.8; 7.00) | (72.2, 92.8; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-172_overview.png) / [detail](cases/island-172_detail.png) |
| [island-173](#island-173) | A | Minor | (-94.2, -117.2; 10.00) | (-92.8, -117.2; 10.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-173_overview.png) / [detail](cases/island-173_detail.png) |
| [island-174](#island-174) | A | Minor | (115.8, 112.2; 7.00) | (117.2, 112.2; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-174_overview.png) / [detail](cases/island-174_detail.png) |
| [island-175](#island-175) | A | Minor | (-104.8, -115.2; 10.00) | (-104.8, -113.8; 10.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-175_overview.png) / [detail](cases/island-175_detail.png) |
| [island-176](#island-176) | A | Minor | (113.8, 88.2; 7.00) | (115.2, 88.2; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-176_overview.png) / [detail](cases/island-176_detail.png) |
| [island-177](#island-177) | A | Minor | (-111.2, 101.2; 6.00) | (-112.8, 101.2; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-177_overview.png) / [detail](cases/island-177_detail.png) |
| [island-178](#island-178) | A | Minor | (115.8, 52.8; 7.00) | (114.2, 52.8; 7.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-178_overview.png) / [detail](cases/island-178_detail.png) |
| [island-179](#island-179) | A | Minor | (-96.2, 119.8; 6.00) | (-96.2, 121.2; 6.00) | 2.5 m | 1.2 m | 1.5 m | +1.3 m | 2 | [overview](cases/island-179_overview.png) / [detail](cases/island-179_detail.png) |
| [island-180](#island-180) | A | Minor | (-114.2, 54.8; 6.00) | (-114.2, 56.8; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-180_overview.png) / [detail](cases/island-180_detail.png) |
| [island-181](#island-181) | A | Minor | (-38.8, 110.8; 6.00) | (-40.8, 110.8; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-181_overview.png) / [detail](cases/island-181_detail.png) |
| [island-182](#island-182) | A | Minor | (10.2, -39.2; 0.00) | (8.2, -39.2; 0.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-182_overview.png) / [detail](cases/island-182_detail.png) |
| [island-183](#island-183) | A | Minor | (33.8, -5.8; 0.00) | (33.8, -3.8; 0.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-183_overview.png) / [detail](cases/island-183_detail.png) |
| [island-184](#island-184) | A | Minor | (-15.2, -28.2; 0.00) | (-15.2, -26.2; 0.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-184_overview.png) / [detail](cases/island-184_detail.png) |
| [island-185](#island-185) | A | Minor | (9.8, 24.2; 0.00) | (9.8, 26.2; 0.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-185_overview.png) / [detail](cases/island-185_detail.png) |
| [island-186](#island-186) | A | Minor | (114.8, 114.8; 7.00) | (114.8, 112.8; 7.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-186_overview.png) / [detail](cases/island-186_detail.png) |
| [island-187](#island-187) | A | Minor | (-116.8, 76.8; 6.00) | (-118.8, 76.8; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-187_overview.png) / [detail](cases/island-187_detail.png) |
| [island-188](#island-188) | A | Minor | (61.2, 98.8; 7.00) | (61.2, 100.8; 7.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-188_overview.png) / [detail](cases/island-188_detail.png) |
| [island-189](#island-189) | A | Minor | (67.8, 117.8; 7.00) | (67.8, 119.8; 7.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-189_overview.png) / [detail](cases/island-189_detail.png) |
| [island-190](#island-190) | A | Minor | (-111.2, 96.2; 6.00) | (-113.2, 96.2; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-190_overview.png) / [detail](cases/island-190_detail.png) |
| [island-191](#island-191) | A | Minor | (-92.2, 62.8; 6.00) | (-94.2, 62.8; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-191_overview.png) / [detail](cases/island-191_detail.png) |
| [island-192](#island-192) | A | Minor | (-106.8, 78.8; 6.00) | (-106.8, 80.8; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-192_overview.png) / [detail](cases/island-192_detail.png) |
| [island-193](#island-193) | A | Minor | (109.2, 75.2; 7.00) | (109.2, 77.2; 7.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-193_overview.png) / [detail](cases/island-193_detail.png) |
| [island-194](#island-194) | A | Minor | (-113.8, 96.8; 6.00) | (-113.8, 98.8; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-194_overview.png) / [detail](cases/island-194_detail.png) |
| [island-195](#island-195) | A | Minor | (-109.8, 98.8; 6.00) | (-107.8, 98.8; 6.00) | 3.0 m | 1.7 m | 2.0 m | +1.3 m | 3 | [overview](cases/island-195_overview.png) / [detail](cases/island-195_detail.png) |
| [island-196](#island-196) | A | Minor | (20.2, 66.8; 3.00) | (17.8, 66.8; 3.00) | 3.5 m | 2.2 m | 2.5 m | +1.3 m | 4 | [overview](cases/island-196_overview.png) / [detail](cases/island-196_detail.png) |
| [island-197](#island-197) | A | Minor | (-72.8, -1.8; 4.00) | (-75.2, -1.8; 4.00) | 3.5 m | 2.2 m | 2.5 m | +1.3 m | 4 | [overview](cases/island-197_overview.png) / [detail](cases/island-197_detail.png) |
| [island-198](#island-198) | A | Minor | (-115.8, -105.8; 10.00) | (-112.8, -105.8; 10.00) | 4.0 m | 2.7 m | 3.0 m | +1.3 m | 5 | [overview](cases/island-198_overview.png) / [detail](cases/island-198_detail.png) |

## Cases

### island-001

**Class A** · **Priority:** High · **server extra vs client walk:** +11.6 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-112.750, z=53.750, y=6.000
- **Destination B:** x=-111.750, z=54.250, y=6.000
- **Server route:** 23 waypoints, 12.45 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -112.5..-112.0 in x and 53.5..54.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-001 overview](cases/island-001_overview.png)

![island-001 detail](cases/island-001_detail.png)

Evidence data: [`cases/island-001.json`](cases/island-001.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-002

**Class A** · **Priority:** High · **server extra vs client walk:** +10.5 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=8.750, z=85.750, y=3.000
- **Destination B:** x=7.750, z=86.250, y=3.000
- **Server route:** 22 waypoints, 11.33 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 8.0..8.5 in x and 86.0..86.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-002 overview](cases/island-002_overview.png)

![island-002 detail](cases/island-002_detail.png)

Evidence data: [`cases/island-002.json`](cases/island-002.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-003

**Class A** · **Priority:** High · **server extra vs client walk:** +9.1 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=16.250, z=-58.250, y=0.000
- **Destination B:** x=17.250, z=-57.750, y=0.000
- **Server route:** 20 waypoints, 9.91 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 16.5..17.0 in x and -58.5..-58.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-003 overview](cases/island-003_overview.png)

![island-003 detail](cases/island-003_detail.png)

Evidence data: [`cases/island-003.json`](cases/island-003.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-004

**Class A** · **Priority:** High · **server extra vs client walk:** +8.7 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=-124.250, z=114.750, y=6.000
- **Destination B:** x=-124.250, z=116.750, y=6.000
- **Server route:** 21 waypoints, 10.41 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -124.5..-123.5 in x and 114.5..116.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-004 overview](cases/island-004_overview.png)

![island-004 detail](cases/island-004_detail.png)

Evidence data: [`cases/island-004.json`](cases/island-004.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-005

**Class A** · **Priority:** High · **server extra vs client walk:** +7.1 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=14.250, z=54.750, y=3.000
- **Destination B:** x=12.250, z=55.750, y=3.000
- **Server route:** 18 waypoints, 9.12 m, versus 2.24 m straight-line and 1.97 m actual client walk.
- **Client direct walk:** succeeded in 31 physics frames; endpoint distance 0.26 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 12.5..14.5 in x and 55.0..55.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-005 overview](cases/island-005_overview.png)

![island-005 detail](cases/island-005_detail.png)

Evidence data: [`cases/island-005.json`](cases/island-005.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-006

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-87.750, z=74.250, y=6.000
- **Destination B:** x=-87.250, z=72.750, y=6.000
- **Server route:** 11 waypoints, 5.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -88.0..-87.5 in x and 73.0..74.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-006 overview](cases/island-006_overview.png)

![island-006 detail](cases/island-006_detail.png)

Evidence data: [`cases/island-006.json`](cases/island-006.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-007

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.5 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=62.750, z=-55.750, y=5.000
- **Destination B:** x=60.250, z=-54.750, y=5.000
- **Server route:** 12 waypoints, 5.91 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 60 physics frames; endpoint distance 0.30 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 60.5..62.5 in x and -56.0..-55.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-007 overview](cases/island-007_overview.png)

![island-007 detail](cases/island-007_detail.png)

Evidence data: [`cases/island-007.json`](cases/island-007.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-008

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.4 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=94.250, z=7.750, y=7.000
- **Destination B:** x=93.750, z=9.250, y=7.000
- **Server route:** 10 waypoints, 4.71 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 93.5..94.0 in x and 8.0..9.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-008 overview](cases/island-008_overview.png)

![island-008 detail](cases/island-008_detail.png)

Evidence data: [`cases/island-008.json`](cases/island-008.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-009

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-61.250, z=108.750, y=6.000
- **Destination B:** x=-61.250, z=109.750, y=6.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -61.5..-61.0 in x and 109.0..109.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-009 overview](cases/island-009_overview.png)

![island-009 detail](cases/island-009_detail.png)

Evidence data: [`cases/island-009.json`](cases/island-009.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-010

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=62.250, z=-62.750, y=5.000
- **Destination B:** x=62.250, z=-61.250, y=5.000
- **Server route:** 10 waypoints, 4.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 62.0..62.5 in x and -62.5..-61.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-010 overview](cases/island-010_overview.png)

![island-010 detail](cases/island-010_detail.png)

Evidence data: [`cases/island-010.json`](cases/island-010.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-011

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-9.250, z=-56.250, y=0.000
- **Destination B:** x=-9.250, z=-54.750, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -9.5..-9.0 in x and -56.0..-55.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-011 overview](cases/island-011_overview.png)

![island-011 detail](cases/island-011_detail.png)

Evidence data: [`cases/island-011.json`](cases/island-011.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-012

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-0.750, z=63.750, y=3.000
- **Destination B:** x=0.750, z=63.750, y=3.000
- **Server route:** 10 waypoints, 4.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -0.5..0.5 in x and 63.5..64.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-012 overview](cases/island-012_overview.png)

![island-012 detail](cases/island-012_detail.png)

Evidence data: [`cases/island-012.json`](cases/island-012.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-013

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-94.750, z=63.250, y=6.000
- **Destination B:** x=-94.750, z=64.750, y=6.000
- **Server route:** 10 waypoints, 4.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -95.0..-94.5 in x and 63.5..64.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-013 overview](cases/island-013_overview.png)

![island-013 detail](cases/island-013_detail.png)

Evidence data: [`cases/island-013.json`](cases/island-013.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-014

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-54.250, z=92.250, y=6.000
- **Destination B:** x=-54.250, z=93.750, y=6.000
- **Server route:** 10 waypoints, 4.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -54.5..-54.0 in x and 92.5..93.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-014 overview](cases/island-014_overview.png)

![island-014 detail](cases/island-014_detail.png)

Evidence data: [`cases/island-014.json`](cases/island-014.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-015

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-64.250, z=118.250, y=6.000
- **Destination B:** x=-64.250, z=119.750, y=6.000
- **Server route:** 10 waypoints, 4.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -64.5..-64.0 in x and 118.5..119.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-015 overview](cases/island-015_overview.png)

![island-015 detail](cases/island-015_detail.png)

Evidence data: [`cases/island-015.json`](cases/island-015.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-016

**Class B** · **Priority:** Medium · **server extra vs client walk:** +2.9 m · **missing cells:** 5

- **Map:** `island`
- **Origin A:** x=-85.250, z=-110.250, y=10.000
- **Destination B:** x=-88.250, z=-108.750, y=10.000
- **Server route:** 12 waypoints, 5.91 m, versus 3.35 m straight-line and 3.06 m actual client walk.
- **Client direct walk:** succeeded in 74 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.71 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans -88.0..-85.5 in x and -110.5..-109.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam. The real client walk also crossed cells absent from the client navmesh (a client-side navigation hole); the server is not the only layer missing this ground.

![island-016 overview](cases/island-016_overview.png)

![island-016 detail](cases/island-016_detail.png)

Evidence data: [`cases/island-016.json`](cases/island-016.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-017

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=114.250, z=-74.250, y=12.000
- **Destination B:** x=111.750, z=-73.250, y=12.000
- **Server route:** 11 waypoints, 5.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 55 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 112.0..114.0 in x and -74.5..-73.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-017 overview](cases/island-017_overview.png)

![island-017 detail](cases/island-017_detail.png)

Evidence data: [`cases/island-017.json`](cases/island-017.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-018

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=22.250, z=65.250, y=3.000
- **Destination B:** x=24.750, z=64.250, y=3.000
- **Server route:** 11 waypoints, 5.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 55 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 22.5..24.5 in x and 64.0..65.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-018 overview](cases/island-018_overview.png)

![island-018 detail](cases/island-018_detail.png)

Evidence data: [`cases/island-018.json`](cases/island-018.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-019

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=69.750, z=109.750, y=7.000
- **Destination B:** x=72.250, z=108.750, y=7.000
- **Server route:** 11 waypoints, 5.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 50 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 70.0..72.0 in x and 108.5..109.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-019 overview](cases/island-019_overview.png)

![island-019 detail](cases/island-019_detail.png)

Evidence data: [`cases/island-019.json`](cases/island-019.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-020

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=90.750, z=-107.250, y=12.000
- **Destination B:** x=89.750, z=-104.750, y=12.000
- **Server route:** 11 waypoints, 5.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 52 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 89.5..90.5 in x and -107.0..-105.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-020 overview](cases/island-020_overview.png)

![island-020 detail](cases/island-020_detail.png)

Evidence data: [`cases/island-020.json`](cases/island-020.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-021

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 5

- **Map:** `island`
- **Origin A:** x=-75.750, z=-1.250, y=4.000
- **Destination B:** x=-76.250, z=1.750, y=4.000
- **Server route:** 12 waypoints, 5.50 m, versus 3.04 m straight-line and 2.74 m actual client walk.
- **Client direct walk:** succeeded in 62 physics frames; endpoint distance 0.30 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans -76.5..-76.0 in x and -1.0..1.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-021 overview](cases/island-021_overview.png)

![island-021 detail](cases/island-021_detail.png)

Evidence data: [`cases/island-021.json`](cases/island-021.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-022

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-87.250, z=65.750, y=6.000
- **Destination B:** x=-87.750, z=67.250, y=6.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -88.0..-87.5 in x and 66.0..67.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-022 overview](cases/island-022_overview.png)

![island-022 detail](cases/island-022_detail.png)

Evidence data: [`cases/island-022.json`](cases/island-022.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-023

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-115.250, z=-94.750, y=10.000
- **Destination B:** x=-116.750, z=-94.250, y=10.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -116.5..-115.5 in x and -95.0..-94.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-023 overview](cases/island-023_overview.png)

![island-023 detail](cases/island-023_detail.png)

Evidence data: [`cases/island-023.json`](cases/island-023.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-024

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-120.750, z=108.250, y=6.000
- **Destination B:** x=-122.250, z=108.750, y=6.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -122.0..-121.0 in x and 108.0..108.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-024 overview](cases/island-024_overview.png)

![island-024 detail](cases/island-024_detail.png)

Evidence data: [`cases/island-024.json`](cases/island-024.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-025

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-97.750, z=62.250, y=6.000
- **Destination B:** x=-99.250, z=62.750, y=6.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -99.0..-98.0 in x and 62.0..62.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-025 overview](cases/island-025_overview.png)

![island-025 detail](cases/island-025_detail.png)

Evidence data: [`cases/island-025.json`](cases/island-025.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-026

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=62.750, z=-112.750, y=12.000
- **Destination B:** x=62.250, z=-111.250, y=12.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 62.0..62.5 in x and -112.5..-111.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-026 overview](cases/island-026_overview.png)

![island-026 detail](cases/island-026_detail.png)

Evidence data: [`cases/island-026.json`](cases/island-026.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-027

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-103.250, z=60.750, y=6.000
- **Destination B:** x=-104.750, z=61.250, y=6.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -104.5..-103.5 in x and 60.5..61.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-027 overview](cases/island-027_overview.png)

![island-027 detail](cases/island-027_detail.png)

Evidence data: [`cases/island-027.json`](cases/island-027.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-028

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=7.750, z=-33.250, y=0.000
- **Destination B:** x=6.250, z=-32.750, y=0.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 6.5..7.5 in x and -33.5..-33.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-028 overview](cases/island-028_overview.png)

![island-028 detail](cases/island-028_detail.png)

Evidence data: [`cases/island-028.json`](cases/island-028.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-029

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=18.750, z=98.750, y=3.000
- **Destination B:** x=18.250, z=100.750, y=3.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 18.0..18.5 in x and 99.0..100.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-029 overview](cases/island-029_overview.png)

![island-029 detail](cases/island-029_detail.png)

Evidence data: [`cases/island-029.json`](cases/island-029.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-030

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-12.250, z=-110.250, y=4.000
- **Destination B:** x=-14.250, z=-109.750, y=4.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -14.0..-12.5 in x and -110.5..-110.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-030 overview](cases/island-030_overview.png)

![island-030 detail](cases/island-030_detail.png)

Evidence data: [`cases/island-030.json`](cases/island-030.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-031

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-36.750, z=5.750, y=0.000
- **Destination B:** x=-37.250, z=7.750, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -37.5..-37.0 in x and 6.0..7.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-031 overview](cases/island-031_overview.png)

![island-031 detail](cases/island-031_detail.png)

Evidence data: [`cases/island-031.json`](cases/island-031.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-032

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=98.750, z=61.750, y=7.000
- **Destination B:** x=98.250, z=63.750, y=7.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 98.0..98.5 in x and 62.0..63.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-032 overview](cases/island-032_overview.png)

![island-032 detail](cases/island-032_detail.png)

Evidence data: [`cases/island-032.json`](cases/island-032.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-033

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=2.250, z=61.250, y=3.000
- **Destination B:** x=1.750, z=63.250, y=3.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 1.5..2.0 in x and 61.5..63.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-033 overview](cases/island-033_overview.png)

![island-033 detail](cases/island-033_detail.png)

Evidence data: [`cases/island-033.json`](cases/island-033.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-034

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=8.250, z=-39.250, y=0.000
- **Destination B:** x=7.750, z=-37.250, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 7.5..8.0 in x and -39.0..-37.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-034 overview](cases/island-034_overview.png)

![island-034 detail](cases/island-034_detail.png)

Evidence data: [`cases/island-034.json`](cases/island-034.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-035

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-13.750, z=-12.750, y=0.000
- **Destination B:** x=-14.250, z=-10.750, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -14.5..-14.0 in x and -12.5..-11.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-035 overview](cases/island-035_overview.png)

![island-035 detail](cases/island-035_detail.png)

Evidence data: [`cases/island-035.json`](cases/island-035.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-036

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=27.750, z=-16.750, y=0.000
- **Destination B:** x=25.750, z=-16.250, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 26.0..27.5 in x and -17.0..-16.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-036 overview](cases/island-036_overview.png)

![island-036 detail](cases/island-036_detail.png)

Evidence data: [`cases/island-036.json`](cases/island-036.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-037

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-16.750, z=-48.750, y=0.000
- **Destination B:** x=-18.750, z=-48.250, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -18.5..-17.0 in x and -49.0..-48.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-037 overview](cases/island-037_overview.png)

![island-037 detail](cases/island-037_detail.png)

Evidence data: [`cases/island-037.json`](cases/island-037.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-038

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-35.750, z=13.250, y=0.000
- **Destination B:** x=-36.250, z=15.250, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -36.5..-36.0 in x and 13.5..15.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-038 overview](cases/island-038_overview.png)

![island-038 detail](cases/island-038_detail.png)

Evidence data: [`cases/island-038.json`](cases/island-038.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-039

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-63.750, z=106.750, y=6.000
- **Destination B:** x=-62.750, z=107.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -63.5..-63.0 in x and 106.5..107.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-039 overview](cases/island-039_overview.png)

![island-039 detail](cases/island-039_detail.png)

Evidence data: [`cases/island-039.json`](cases/island-039.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-040

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-22.750, z=4.750, y=0.000
- **Destination B:** x=-24.250, z=6.250, y=0.000
- **Server route:** 9 waypoints, 4.41 m, versus 2.12 m straight-line and 1.85 m actual client walk.
- **Client direct walk:** succeeded in 29 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -24.0..-23.0 in x and 5.0..6.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-040 overview](cases/island-040_overview.png)

![island-040 detail](cases/island-040_detail.png)

Evidence data: [`cases/island-040.json`](cases/island-040.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-041

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-82.750, z=107.750, y=6.000
- **Destination B:** x=-83.750, z=108.750, y=6.000
- **Server route:** 8 waypoints, 3.71 m, versus 1.41 m straight-line and 1.15 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.27 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -83.5..-83.0 in x and 108.0..108.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-041 overview](cases/island-041_overview.png)

![island-041 detail](cases/island-041_detail.png)

Evidence data: [`cases/island-041.json`](cases/island-041.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-042

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=112.250, z=77.250, y=7.000
- **Destination B:** x=111.750, z=77.750, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 0.71 m straight-line and 0.45 m actual client walk.
- **Client direct walk:** succeeded in 7 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 112.0..112.5 in x and 77.5..78.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-042 overview](cases/island-042_overview.png)

![island-042 detail](cases/island-042_detail.png)

Evidence data: [`cases/island-042.json`](cases/island-042.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-043

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.5 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=58.250, z=-94.750, y=12.000
- **Destination B:** x=57.250, z=-93.750, y=11.900
- **Server route:** 8 waypoints, 3.71 m, versus 1.41 m straight-line and 1.19 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 57.5..58.0 in x and -94.5..-93.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-043 overview](cases/island-043_overview.png)

![island-043 detail](cases/island-043_detail.png)

Evidence data: [`cases/island-043.json`](cases/island-043.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-044

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-111.750, z=72.250, y=6.000
- **Destination B:** x=-110.250, z=72.750, y=6.000
- **Server route:** 8 waypoints, 3.71 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -111.5..-110.5 in x and 72.0..72.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-044 overview](cases/island-044_overview.png)

![island-044 detail](cases/island-044_detail.png)

Evidence data: [`cases/island-044.json`](cases/island-044.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-045

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-19.250, z=-38.250, y=0.000
- **Destination B:** x=-18.750, z=-36.750, y=0.000
- **Server route:** 8 waypoints, 3.71 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -19.5..-19.0 in x and -38.0..-37.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-045 overview](cases/island-045_overview.png)

![island-045 detail](cases/island-045_detail.png)

Evidence data: [`cases/island-045.json`](cases/island-045.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-046

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=106.750, z=-107.250, y=12.000
- **Destination B:** x=108.250, z=-106.750, y=12.000
- **Server route:** 8 waypoints, 3.71 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 23 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 107.0..108.0 in x and -107.5..-107.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-046 overview](cases/island-046_overview.png)

![island-046 detail](cases/island-046_detail.png)

Evidence data: [`cases/island-046.json`](cases/island-046.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-047

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=90.250, z=116.250, y=7.000
- **Destination B:** x=91.750, z=116.750, y=7.000
- **Server route:** 8 waypoints, 3.71 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 26 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 90.5..91.5 in x and 116.0..116.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-047 overview](cases/island-047_overview.png)

![island-047 detail](cases/island-047_detail.png)

Evidence data: [`cases/island-047.json`](cases/island-047.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-048

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-112.750, z=109.750, y=6.000
- **Destination B:** x=-114.750, z=110.250, y=6.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -114.5..-113.0 in x and 109.5..110.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-048 overview](cases/island-048_overview.png)

![island-048 detail](cases/island-048_detail.png)

Evidence data: [`cases/island-048.json`](cases/island-048.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-049

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-28.750, z=4.750, y=0.000
- **Destination B:** x=-29.250, z=6.750, y=0.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -29.5..-28.5 in x and 5.0..6.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-049 overview](cases/island-049_overview.png)

![island-049 detail](cases/island-049_detail.png)

Evidence data: [`cases/island-049.json`](cases/island-049.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-050

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=37.750, z=-23.750, y=0.000
- **Destination B:** x=35.750, z=-23.250, y=0.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 36.0..37.5 in x and -24.0..-23.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-050 overview](cases/island-050_overview.png)

![island-050 detail](cases/island-050_detail.png)

Evidence data: [`cases/island-050.json`](cases/island-050.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-051

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 6

- **Map:** `island`
- **Origin A:** x=-66.750, z=89.250, y=6.000
- **Destination B:** x=-66.750, z=92.750, y=6.000
- **Server route:** 12 waypoints, 5.50 m, versus 3.50 m straight-line and 3.18 m actual client walk.
- **Client direct walk:** succeeded in 50 physics frames; endpoint distance 0.32 m; track touched 6 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 6. The cluster spans -67.0..-66.5 in x and 89.5..92.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-051 overview](cases/island-051_overview.png)

![island-051 detail](cases/island-051_detail.png)

Evidence data: [`cases/island-051.json`](cases/island-051.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-052

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 13

- **Map:** `island`
- **Origin A:** x=-13.250, z=-93.750, y=4.000
- **Destination B:** x=-6.250, z=-93.750, y=4.000
- **Server route:** 19 waypoints, 9.00 m, versus 7.00 m straight-line and 6.69 m actual client walk.
- **Client direct walk:** succeeded in 105 physics frames; endpoint distance 0.31 m; track touched 13 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 13. The cluster spans -13.0..-6.5 in x and -94.0..-93.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-052 overview](cases/island-052_overview.png)

![island-052 detail](cases/island-052_detail.png)

Evidence data: [`cases/island-052.json`](cases/island-052.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-053

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 7

- **Map:** `island`
- **Origin A:** x=-106.250, z=-90.750, y=10.000
- **Destination B:** x=-110.250, z=-90.750, y=10.000
- **Server route:** 13 waypoints, 6.00 m, versus 4.00 m straight-line and 3.69 m actual client walk.
- **Client direct walk:** succeeded in 58 physics frames; endpoint distance 0.31 m; track touched 7 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 7. The cluster spans -110.0..-106.5 in x and -91.0..-90.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-053 overview](cases/island-053_overview.png)

![island-053 detail](cases/island-053_detail.png)

Evidence data: [`cases/island-053.json`](cases/island-053.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-054

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-38.750, z=-13.750, y=0.000
- **Destination B:** x=-38.750, z=-12.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -39.0..-38.5 in x and -13.5..-13.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-054 overview](cases/island-054_overview.png)

![island-054 detail](cases/island-054_detail.png)

Evidence data: [`cases/island-054.json`](cases/island-054.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-055

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=3.750, z=-79.250, y=4.000
- **Destination B:** x=2.750, z=-79.250, y=4.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 3.0..3.5 in x and -79.5..-79.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-055 overview](cases/island-055_overview.png)

![island-055 detail](cases/island-055_detail.png)

Evidence data: [`cases/island-055.json`](cases/island-055.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-056

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=3.750, z=92.250, y=3.000
- **Destination B:** x=2.750, z=92.250, y=3.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 3.0..3.5 in x and 92.0..92.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-056 overview](cases/island-056_overview.png)

![island-056 detail](cases/island-056_detail.png)

Evidence data: [`cases/island-056.json`](cases/island-056.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-057

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=24.750, z=-19.750, y=0.000
- **Destination B:** x=25.750, z=-19.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 25.0..25.5 in x and -20.0..-19.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-057 overview](cases/island-057_overview.png)

![island-057 detail](cases/island-057_detail.png)

Evidence data: [`cases/island-057.json`](cases/island-057.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-058

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=26.750, z=87.750, y=3.000
- **Destination B:** x=25.750, z=87.750, y=3.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 26.0..26.5 in x and 87.5..88.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-058 overview](cases/island-058_overview.png)

![island-058 detail](cases/island-058_detail.png)

Evidence data: [`cases/island-058.json`](cases/island-058.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-059

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=90.250, z=-24.250, y=7.000
- **Destination B:** x=90.250, z=-23.250, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 90.0..90.5 in x and -24.0..-23.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-059 overview](cases/island-059_overview.png)

![island-059 detail](cases/island-059_detail.png)

Evidence data: [`cases/island-059.json`](cases/island-059.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-060

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=33.250, z=-31.750, y=0.000
- **Destination B:** x=33.250, z=-30.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 33.0..33.5 in x and -31.5..-31.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-060 overview](cases/island-060_overview.png)

![island-060 detail](cases/island-060_detail.png)

Evidence data: [`cases/island-060.json`](cases/island-060.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-061

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=12.250, z=-98.250, y=4.000
- **Destination B:** x=12.250, z=-97.250, y=4.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 12.0..12.5 in x and -98.0..-97.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-061 overview](cases/island-061_overview.png)

![island-061 detail](cases/island-061_detail.png)

Evidence data: [`cases/island-061.json`](cases/island-061.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-062

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-98.750, z=-69.750, y=10.000
- **Destination B:** x=-99.750, z=-69.750, y=10.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -99.5..-99.0 in x and -70.0..-69.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-062 overview](cases/island-062_overview.png)

![island-062 detail](cases/island-062_detail.png)

Evidence data: [`cases/island-062.json`](cases/island-062.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-063

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=102.250, z=-73.250, y=12.000
- **Destination B:** x=102.250, z=-72.250, y=12.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 102.0..102.5 in x and -73.0..-72.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-063 overview](cases/island-063_overview.png)

![island-063 detail](cases/island-063_detail.png)

Evidence data: [`cases/island-063.json`](cases/island-063.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-064

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-95.750, z=119.250, y=6.000
- **Destination B:** x=-94.750, z=119.250, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -95.5..-95.0 in x and 119.0..119.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-064 overview](cases/island-064_overview.png)

![island-064 detail](cases/island-064_detail.png)

Evidence data: [`cases/island-064.json`](cases/island-064.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-065

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-109.750, z=-75.750, y=10.000
- **Destination B:** x=-109.750, z=-74.750, y=10.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -110.0..-109.5 in x and -75.5..-75.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-065 overview](cases/island-065_overview.png)

![island-065 detail](cases/island-065_detail.png)

Evidence data: [`cases/island-065.json`](cases/island-065.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-066

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-103.250, z=92.250, y=6.000
- **Destination B:** x=-104.250, z=92.250, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -104.0..-103.5 in x and 92.0..92.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-066 overview](cases/island-066_overview.png)

![island-066 detail](cases/island-066_detail.png)

Evidence data: [`cases/island-066.json`](cases/island-066.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-067

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-108.250, z=-76.250, y=10.000
- **Destination B:** x=-109.250, z=-76.250, y=10.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -109.0..-108.5 in x and -76.5..-76.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-067 overview](cases/island-067_overview.png)

![island-067 detail](cases/island-067_detail.png)

Evidence data: [`cases/island-067.json`](cases/island-067.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-068

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-87.750, z=-20.250, y=4.000
- **Destination B:** x=-88.750, z=-20.250, y=4.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -88.5..-88.0 in x and -20.5..-20.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-068 overview](cases/island-068_overview.png)

![island-068 detail](cases/island-068_detail.png)

Evidence data: [`cases/island-068.json`](cases/island-068.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-069

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=62.750, z=-63.250, y=5.000
- **Destination B:** x=64.250, z=-63.250, y=5.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 63.0..64.0 in x and -63.5..-63.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-069 overview](cases/island-069_overview.png)

![island-069 detail](cases/island-069_detail.png)

Evidence data: [`cases/island-069.json`](cases/island-069.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-070

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-63.250, z=73.250, y=6.000
- **Destination B:** x=-61.750, z=73.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -63.0..-62.0 in x and 73.0..73.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-070 overview](cases/island-070_overview.png)

![island-070 detail](cases/island-070_detail.png)

Evidence data: [`cases/island-070.json`](cases/island-070.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-071

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=100.250, z=-14.750, y=7.000
- **Destination B:** x=100.250, z=-13.250, y=7.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 100.0..100.5 in x and -14.5..-13.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-071 overview](cases/island-071_overview.png)

![island-071 detail](cases/island-071_detail.png)

Evidence data: [`cases/island-071.json`](cases/island-071.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-072

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-92.250, z=-3.750, y=4.000
- **Destination B:** x=-92.250, z=-2.250, y=4.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -92.5..-92.0 in x and -3.5..-2.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-072 overview](cases/island-072_overview.png)

![island-072 detail](cases/island-072_detail.png)

Evidence data: [`cases/island-072.json`](cases/island-072.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-073

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-94.750, z=0.250, y=4.000
- **Destination B:** x=-94.750, z=1.750, y=4.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -95.0..-94.5 in x and 0.5..1.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-073 overview](cases/island-073_overview.png)

![island-073 detail](cases/island-073_detail.png)

Evidence data: [`cases/island-073.json`](cases/island-073.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-074

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=6.750, z=83.250, y=3.000
- **Destination B:** x=8.250, z=83.250, y=3.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 7.0..8.0 in x and 83.0..83.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-074 overview](cases/island-074_overview.png)

![island-074 detail](cases/island-074_detail.png)

Evidence data: [`cases/island-074.json`](cases/island-074.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-075

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-18.250, z=29.750, y=0.000
- **Destination B:** x=-16.750, z=29.750, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -18.0..-17.0 in x and 29.5..30.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-075 overview](cases/island-075_overview.png)

![island-075 detail](cases/island-075_detail.png)

Evidence data: [`cases/island-075.json`](cases/island-075.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-076

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=26.750, z=-45.250, y=0.000
- **Destination B:** x=25.250, z=-45.250, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 25.5..26.5 in x and -45.5..-45.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-076 overview](cases/island-076_overview.png)

![island-076 detail](cases/island-076_detail.png)

Evidence data: [`cases/island-076.json`](cases/island-076.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-077

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-24.750, z=25.750, y=0.000
- **Destination B:** x=-24.750, z=27.250, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -25.0..-24.5 in x and 26.0..27.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-077 overview](cases/island-077_overview.png)

![island-077 detail](cases/island-077_detail.png)

Evidence data: [`cases/island-077.json`](cases/island-077.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-078

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-3.250, z=-24.750, y=0.000
- **Destination B:** x=-3.250, z=-23.250, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -3.5..-3.0 in x and -24.5..-23.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-078 overview](cases/island-078_overview.png)

![island-078 detail](cases/island-078_detail.png)

Evidence data: [`cases/island-078.json`](cases/island-078.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-079

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=17.750, z=15.750, y=0.000
- **Destination B:** x=16.250, z=15.750, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 16.5..17.5 in x and 15.5..16.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-079 overview](cases/island-079_overview.png)

![island-079 detail](cases/island-079_detail.png)

Evidence data: [`cases/island-079.json`](cases/island-079.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-080

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-22.750, z=-61.250, y=1.000
- **Destination B:** x=-24.250, z=-61.250, y=1.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -24.0..-23.0 in x and -61.5..-61.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-080 overview](cases/island-080_overview.png)

![island-080 detail](cases/island-080_detail.png)

Evidence data: [`cases/island-080.json`](cases/island-080.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-081

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-91.750, z=-4.250, y=4.000
- **Destination B:** x=-90.250, z=-4.250, y=4.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -91.5..-90.5 in x and -4.5..-4.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-081 overview](cases/island-081_overview.png)

![island-081 detail](cases/island-081_detail.png)

Evidence data: [`cases/island-081.json`](cases/island-081.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-082

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=95.250, z=-118.250, y=12.000
- **Destination B:** x=93.750, z=-118.250, y=12.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 94.0..95.0 in x and -118.5..-118.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-082 overview](cases/island-082_overview.png)

![island-082 detail](cases/island-082_detail.png)

Evidence data: [`cases/island-082.json`](cases/island-082.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-083

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-63.750, z=73.750, y=6.000
- **Destination B:** x=-63.750, z=75.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -64.0..-63.5 in x and 74.0..75.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-083 overview](cases/island-083_overview.png)

![island-083 detail](cases/island-083_detail.png)

Evidence data: [`cases/island-083.json`](cases/island-083.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-084

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=88.750, z=-112.250, y=12.000
- **Destination B:** x=90.250, z=-112.250, y=12.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 89.0..90.0 in x and -112.5..-112.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-084 overview](cases/island-084_overview.png)

![island-084 detail](cases/island-084_detail.png)

Evidence data: [`cases/island-084.json`](cases/island-084.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-085

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=6.250, z=83.750, y=3.000
- **Destination B:** x=6.250, z=85.250, y=3.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 6.0..6.5 in x and 84.0..85.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-085 overview](cases/island-085_overview.png)

![island-085 detail](cases/island-085_detail.png)

Evidence data: [`cases/island-085.json`](cases/island-085.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-086

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-105.250, z=92.750, y=6.000
- **Destination B:** x=-105.250, z=94.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -105.5..-105.0 in x and 93.0..94.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-086 overview](cases/island-086_overview.png)

![island-086 detail](cases/island-086_detail.png)

Evidence data: [`cases/island-086.json`](cases/island-086.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-087

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-90.750, z=79.250, y=6.000
- **Destination B:** x=-92.250, z=79.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -92.0..-91.0 in x and 79.0..79.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-087 overview](cases/island-087_overview.png)

![island-087 detail](cases/island-087_detail.png)

Evidence data: [`cases/island-087.json`](cases/island-087.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-088

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-79.250, z=115.250, y=6.000
- **Destination B:** x=-80.750, z=115.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -80.5..-79.5 in x and 115.0..115.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-088 overview](cases/island-088_overview.png)

![island-088 detail](cases/island-088_detail.png)

Evidence data: [`cases/island-088.json`](cases/island-088.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-089

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=113.750, z=-99.750, y=12.000
- **Destination B:** x=112.250, z=-99.750, y=12.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 112.5..113.5 in x and -100.0..-99.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-089 overview](cases/island-089_overview.png)

![island-089 detail](cases/island-089_detail.png)

Evidence data: [`cases/island-089.json`](cases/island-089.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-090

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-108.250, z=117.250, y=6.000
- **Destination B:** x=-108.250, z=118.750, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -108.5..-108.0 in x and 117.5..118.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-090 overview](cases/island-090_overview.png)

![island-090 detail](cases/island-090_detail.png)

Evidence data: [`cases/island-090.json`](cases/island-090.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-091

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-81.250, z=115.750, y=6.000
- **Destination B:** x=-81.250, z=117.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -81.5..-81.0 in x and 116.0..117.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-091 overview](cases/island-091_overview.png)

![island-091 detail](cases/island-091_detail.png)

Evidence data: [`cases/island-091.json`](cases/island-091.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-092

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-113.750, z=101.750, y=6.000
- **Destination B:** x=-113.750, z=103.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -114.0..-113.5 in x and 102.0..103.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-092 overview](cases/island-092_overview.png)

![island-092 detail](cases/island-092_detail.png)

Evidence data: [`cases/island-092.json`](cases/island-092.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-093

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=101.750, z=-99.750, y=12.000
- **Destination B:** x=103.250, z=-99.750, y=12.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 102.0..103.0 in x and -100.0..-99.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-093 overview](cases/island-093_overview.png)

![island-093 detail](cases/island-093_detail.png)

Evidence data: [`cases/island-093.json`](cases/island-093.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-094

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=110.250, z=-106.750, y=12.000
- **Destination B:** x=110.250, z=-105.250, y=12.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 110.0..110.5 in x and -106.5..-105.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-094 overview](cases/island-094_overview.png)

![island-094 detail](cases/island-094_detail.png)

Evidence data: [`cases/island-094.json`](cases/island-094.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-095

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=104.250, z=-73.750, y=12.000
- **Destination B:** x=102.750, z=-73.750, y=12.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 103.0..104.0 in x and -74.0..-73.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-095 overview](cases/island-095_overview.png)

![island-095 detail](cases/island-095_detail.png)

Evidence data: [`cases/island-095.json`](cases/island-095.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-096

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-103.750, z=85.750, y=6.000
- **Destination B:** x=-105.250, z=85.750, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -105.0..-104.0 in x and 85.5..86.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-096 overview](cases/island-096_overview.png)

![island-096 detail](cases/island-096_detail.png)

Evidence data: [`cases/island-096.json`](cases/island-096.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-097

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-19.250, z=-107.750, y=4.000
- **Destination B:** x=-19.250, z=-106.250, y=4.000
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -19.5..-19.0 in x and -107.5..-106.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-097 overview](cases/island-097_overview.png)

![island-097 detail](cases/island-097_detail.png)

Evidence data: [`cases/island-097.json`](cases/island-097.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-098

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=6.250, z=32.750, y=0.000
- **Destination B:** x=6.250, z=34.750, y=0.000
- **Server route:** 9 waypoints, 4.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 6.0..6.5 in x and 33.0..34.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-098 overview](cases/island-098_overview.png)

![island-098 detail](cases/island-098_detail.png)

Evidence data: [`cases/island-098.json`](cases/island-098.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-099

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=8.750, z=32.250, y=0.000
- **Destination B:** x=6.750, z=32.250, y=0.000
- **Server route:** 9 waypoints, 4.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 7.0..8.5 in x and 32.0..32.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-099 overview](cases/island-099_overview.png)

![island-099 detail](cases/island-099_detail.png)

Evidence data: [`cases/island-099.json`](cases/island-099.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-100

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=109.750, z=74.750, y=7.000
- **Destination B:** x=111.750, z=74.750, y=7.000
- **Server route:** 9 waypoints, 4.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 110.0..111.5 in x and 74.5..75.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-100 overview](cases/island-100_overview.png)

![island-100 detail](cases/island-100_detail.png)

Evidence data: [`cases/island-100.json`](cases/island-100.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-101

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=71.750, z=-95.250, y=12.000
- **Destination B:** x=71.750, z=-92.750, y=12.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.50 m straight-line and 2.23 m actual client walk.
- **Client direct walk:** succeeded in 35 physics frames; endpoint distance 0.27 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 71.5..72.0 in x and -95.0..-93.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-101 overview](cases/island-101_overview.png)

![island-101 detail](cases/island-101_detail.png)

Evidence data: [`cases/island-101.json`](cases/island-101.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-102

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 5

- **Map:** `island`
- **Origin A:** x=-77.750, z=93.250, y=6.000
- **Destination B:** x=-74.750, z=93.250, y=6.000
- **Server route:** 11 waypoints, 5.00 m, versus 3.00 m straight-line and 2.74 m actual client walk.
- **Client direct walk:** succeeded in 43 physics frames; endpoint distance 0.26 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans -77.5..-75.0 in x and 93.0..93.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-102 overview](cases/island-102_overview.png)

![island-102 detail](cases/island-102_detail.png)

Evidence data: [`cases/island-102.json`](cases/island-102.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-103

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 5

- **Map:** `island`
- **Origin A:** x=105.750, z=108.250, y=7.000
- **Destination B:** x=104.750, z=111.250, y=7.000
- **Server route:** 10 waypoints, 4.71 m, versus 3.16 m straight-line and 2.87 m actual client walk.
- **Client direct walk:** succeeded in 61 physics frames; endpoint distance 0.30 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 104.5..105.5 in x and 108.5..111.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-103 overview](cases/island-103_overview.png)

![island-103 detail](cases/island-103_detail.png)

Evidence data: [`cases/island-103.json`](cases/island-103.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-104

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 6

- **Map:** `island`
- **Origin A:** x=-90.750, z=1.250, y=4.000
- **Destination B:** x=-91.750, z=4.750, y=4.000
- **Server route:** 11 waypoints, 5.21 m, versus 3.64 m straight-line and 3.37 m actual client walk.
- **Client direct walk:** succeeded in 68 physics frames; endpoint distance 0.28 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 6. The cluster spans -92.0..-90.5 in x and 1.5..4.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-104 overview](cases/island-104_overview.png)

![island-104 detail](cases/island-104_detail.png)

Evidence data: [`cases/island-104.json`](cases/island-104.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-105

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=-25.250, z=17.750, y=0.000
- **Destination B:** x=-26.250, z=20.250, y=0.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 58 physics frames; endpoint distance 0.29 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -26.5..-25.5 in x and 18.0..20.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-105 overview](cases/island-105_overview.png)

![island-105 detail](cases/island-105_detail.png)

Evidence data: [`cases/island-105.json`](cases/island-105.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-106

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=13.250, z=64.750, y=3.000
- **Destination B:** x=15.750, z=63.750, y=3.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 53 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 13.5..15.5 in x and 63.5..64.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-106 overview](cases/island-106_overview.png)

![island-106 detail](cases/island-106_detail.png)

Evidence data: [`cases/island-106.json`](cases/island-106.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-107

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=37.250, z=-17.250, y=0.000
- **Destination B:** x=36.250, z=-14.750, y=0.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 53 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 36.0..37.0 in x and -17.0..-15.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-107 overview](cases/island-107_overview.png)

![island-107 detail](cases/island-107_detail.png)

Evidence data: [`cases/island-107.json`](cases/island-107.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-108

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=108.250, z=47.750, y=7.000
- **Destination B:** x=105.750, z=48.750, y=7.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 49 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 106.0..108.0 in x and 47.5..48.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-108 overview](cases/island-108_overview.png)

![island-108 detail](cases/island-108_detail.png)

Evidence data: [`cases/island-108.json`](cases/island-108.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-109

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=-23.250, z=-91.750, y=4.000
- **Destination B:** x=-24.250, z=-89.250, y=4.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 50 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -24.5..-23.5 in x and -91.5..-89.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-109 overview](cases/island-109_overview.png)

![island-109 detail](cases/island-109_detail.png)

Evidence data: [`cases/island-109.json`](cases/island-109.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-110

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=-48.250, z=88.750, y=6.000
- **Destination B:** x=-49.250, z=91.250, y=6.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 47 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -49.5..-48.5 in x and 89.0..91.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-110 overview](cases/island-110_overview.png)

![island-110 detail](cases/island-110_detail.png)

Evidence data: [`cases/island-110.json`](cases/island-110.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-111

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=85.250, z=-7.250, y=7.000
- **Destination B:** x=84.250, z=-4.750, y=7.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 48 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 84.0..85.0 in x and -7.0..-5.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-111 overview](cases/island-111_overview.png)

![island-111 detail](cases/island-111_detail.png)

Evidence data: [`cases/island-111.json`](cases/island-111.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-112

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=52.750, z=117.250, y=7.000
- **Destination B:** x=51.750, z=119.750, y=7.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.69 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 47 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 51.5..52.5 in x and 117.5..119.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-112 overview](cases/island-112_overview.png)

![island-112 detail](cases/island-112_detail.png)

Evidence data: [`cases/island-112.json`](cases/island-112.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-113

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 5

- **Map:** `island`
- **Origin A:** x=30.750, z=69.250, y=3.000
- **Destination B:** x=27.750, z=69.750, y=3.000
- **Server route:** 10 waypoints, 4.50 m, versus 3.04 m straight-line and 2.74 m actual client walk.
- **Client direct walk:** succeeded in 50 physics frames; endpoint distance 0.30 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 28.0..30.5 in x and 69.0..69.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-113 overview](cases/island-113_overview.png)

![island-113 detail](cases/island-113_detail.png)

Evidence data: [`cases/island-113.json`](cases/island-113.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-114

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=40.750, z=19.250, y=0.000
- **Destination B:** x=40.250, z=20.750, y=0.022
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 40.0..40.5 in x and 19.5..20.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-114 overview](cases/island-114_overview.png)

![island-114 detail](cases/island-114_detail.png)

Evidence data: [`cases/island-114.json`](cases/island-114.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-115

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-111.750, z=72.250, y=6.000
- **Destination B:** x=-112.250, z=73.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -112.5..-112.0 in x and 72.5..73.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-115 overview](cases/island-115_overview.png)

![island-115 detail](cases/island-115_detail.png)

Evidence data: [`cases/island-115.json`](cases/island-115.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-116

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=117.250, z=67.250, y=7.000
- **Destination B:** x=118.750, z=67.750, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 117.5..118.5 in x and 67.0..67.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-116 overview](cases/island-116_overview.png)

![island-116 detail](cases/island-116_detail.png)

Evidence data: [`cases/island-116.json`](cases/island-116.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-117

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-100.250, z=114.250, y=6.000
- **Destination B:** x=-99.750, z=112.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -100.5..-100.0 in x and 113.0..114.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-117 overview](cases/island-117_overview.png)

![island-117 detail](cases/island-117_detail.png)

Evidence data: [`cases/island-117.json`](cases/island-117.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-118

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-89.250, z=104.750, y=6.000
- **Destination B:** x=-89.750, z=106.250, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -90.0..-89.5 in x and 105.0..106.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-118 overview](cases/island-118_overview.png)

![island-118 detail](cases/island-118_detail.png)

Evidence data: [`cases/island-118.json`](cases/island-118.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-119

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=25.750, z=87.750, y=3.000
- **Destination B:** x=25.250, z=89.250, y=3.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 25.0..25.5 in x and 88.0..89.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-119 overview](cases/island-119_overview.png)

![island-119 detail](cases/island-119_detail.png)

Evidence data: [`cases/island-119.json`](cases/island-119.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-120

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=75.250, z=-1.750, y=7.000
- **Destination B:** x=73.750, z=-1.250, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 74.0..75.0 in x and -2.0..-1.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-120 overview](cases/island-120_overview.png)

![island-120 detail](cases/island-120_detail.png)

Evidence data: [`cases/island-120.json`](cases/island-120.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-121

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-117.750, z=55.750, y=6.000
- **Destination B:** x=-119.250, z=56.250, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -119.0..-118.0 in x and 55.5..56.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-121 overview](cases/island-121_overview.png)

![island-121 detail](cases/island-121_detail.png)

Evidence data: [`cases/island-121.json`](cases/island-121.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-122

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=100.750, z=-7.250, y=7.000
- **Destination B:** x=100.250, z=-5.750, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 100.0..100.5 in x and -7.0..-6.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-122 overview](cases/island-122_overview.png)

![island-122 detail](cases/island-122_detail.png)

Evidence data: [`cases/island-122.json`](cases/island-122.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-123

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-3.750, z=-36.750, y=0.000
- **Destination B:** x=-5.250, z=-36.250, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -5.0..-4.0 in x and -37.0..-36.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-123 overview](cases/island-123_overview.png)

![island-123 detail](cases/island-123_detail.png)

Evidence data: [`cases/island-123.json`](cases/island-123.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-124

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-5.250, z=-36.250, y=0.000
- **Destination B:** x=-4.750, z=-34.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -5.5..-5.0 in x and -36.0..-35.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-124 overview](cases/island-124_overview.png)

![island-124 detail](cases/island-124_detail.png)

Evidence data: [`cases/island-124.json`](cases/island-124.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-125

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=34.750, z=-32.250, y=0.000
- **Destination B:** x=33.250, z=-31.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 33.5..34.5 in x and -32.5..-32.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-125 overview](cases/island-125_overview.png)

![island-125 detail](cases/island-125_detail.png)

Evidence data: [`cases/island-125.json`](cases/island-125.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-126

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=51.750, z=109.750, y=7.000
- **Destination B:** x=53.250, z=110.250, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 52.0..53.0 in x and 109.5..110.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-126 overview](cases/island-126_overview.png)

![island-126 detail](cases/island-126_detail.png)

Evidence data: [`cases/island-126.json`](cases/island-126.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-127

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=71.750, z=94.750, y=7.000
- **Destination B:** x=72.250, z=92.750, y=7.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 71.5..72.0 in x and 93.0..94.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-127 overview](cases/island-127_overview.png)

![island-127 detail](cases/island-127_detail.png)

Evidence data: [`cases/island-127.json`](cases/island-127.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-128

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-92.750, z=79.750, y=6.000
- **Destination B:** x=-93.250, z=81.750, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -93.5..-93.0 in x and 80.0..81.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-128 overview](cases/island-128_overview.png)

![island-128 detail](cases/island-128_detail.png)

Evidence data: [`cases/island-128.json`](cases/island-128.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-129

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=81.250, z=81.250, y=7.000
- **Destination B:** x=79.250, z=81.750, y=7.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 79.5..81.0 in x and 81.0..81.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-129 overview](cases/island-129_overview.png)

![island-129 detail](cases/island-129_detail.png)

Evidence data: [`cases/island-129.json`](cases/island-129.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-130

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-106.250, z=116.750, y=6.000
- **Destination B:** x=-108.250, z=117.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -108.0..-106.5 in x and 116.5..117.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-130 overview](cases/island-130_overview.png)

![island-130 detail](cases/island-130_detail.png)

Evidence data: [`cases/island-130.json`](cases/island-130.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-131

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=116.250, z=-123.250, y=12.000
- **Destination B:** x=115.750, z=-121.250, y=12.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 115.5..116.0 in x and -123.0..-121.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-131 overview](cases/island-131_overview.png)

![island-131 detail](cases/island-131_detail.png)

Evidence data: [`cases/island-131.json`](cases/island-131.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-132

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-122.250, z=122.750, y=6.000
- **Destination B:** x=-121.750, z=120.750, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -122.5..-122.0 in x and 121.0..122.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-132 overview](cases/island-132_overview.png)

![island-132 detail](cases/island-132_detail.png)

Evidence data: [`cases/island-132.json`](cases/island-132.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-133

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-121.750, z=-119.250, y=10.000
- **Destination B:** x=-123.750, z=-118.750, y=10.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -123.5..-122.0 in x and -119.5..-119.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-133 overview](cases/island-133_overview.png)

![island-133 detail](cases/island-133_detail.png)

Evidence data: [`cases/island-133.json`](cases/island-133.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-134

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-114.250, z=116.250, y=6.000
- **Destination B:** x=-114.750, z=118.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -115.0..-114.5 in x and 116.5..118.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-134 overview](cases/island-134_overview.png)

![island-134 detail](cases/island-134_detail.png)

Evidence data: [`cases/island-134.json`](cases/island-134.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-135

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-116.750, z=96.750, y=6.000
- **Destination B:** x=-118.750, z=97.250, y=6.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -118.5..-117.0 in x and 96.5..97.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-135 overview](cases/island-135_overview.png)

![island-135 detail](cases/island-135_detail.png)

Evidence data: [`cases/island-135.json`](cases/island-135.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-136

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=13.250, z=76.750, y=3.000
- **Destination B:** x=12.750, z=78.750, y=3.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 12.5..13.0 in x and 77.0..78.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-136 overview](cases/island-136_overview.png)

![island-136 detail](cases/island-136_detail.png)

Evidence data: [`cases/island-136.json`](cases/island-136.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-137

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=114.250, z=52.750, y=7.000
- **Destination B:** x=113.750, z=54.750, y=7.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 113.5..114.0 in x and 53.0..54.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-137 overview](cases/island-137_overview.png)

![island-137 detail](cases/island-137_detail.png)

Evidence data: [`cases/island-137.json`](cases/island-137.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-138

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=72.750, z=38.250, y=2.000
- **Destination B:** x=72.250, z=40.250, y=2.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 72.0..72.5 in x and 38.5..40.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-138 overview](cases/island-138_overview.png)

![island-138 detail](cases/island-138_detail.png)

Evidence data: [`cases/island-138.json`](cases/island-138.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-139

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-6.250, z=-62.250, y=0.000
- **Destination B:** x=-6.750, z=-60.250, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -7.0..-6.5 in x and -62.0..-60.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-139 overview](cases/island-139_overview.png)

![island-139 detail](cases/island-139_detail.png)

Evidence data: [`cases/island-139.json`](cases/island-139.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-140

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-26.750, z=-21.750, y=0.000
- **Destination B:** x=-28.750, z=-21.250, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -28.5..-27.0 in x and -22.0..-21.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-140 overview](cases/island-140_overview.png)

![island-140 detail](cases/island-140_detail.png)

Evidence data: [`cases/island-140.json`](cases/island-140.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-141

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-10.750, z=-55.250, y=0.000
- **Destination B:** x=-12.750, z=-54.750, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -12.5..-11.0 in x and -55.5..-55.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-141 overview](cases/island-141_overview.png)

![island-141 detail](cases/island-141_detail.png)

Evidence data: [`cases/island-141.json`](cases/island-141.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-142

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=95.250, z=69.750, y=7.000
- **Destination B:** x=97.250, z=69.250, y=7.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 33 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 95.5..97.0 in x and 69.0..69.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-142 overview](cases/island-142_overview.png)

![island-142 detail](cases/island-142_detail.png)

Evidence data: [`cases/island-142.json`](cases/island-142.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-143

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=38.750, z=-38.750, y=0.155
- **Destination B:** x=38.250, z=-37.250, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 38.0..38.5 in x and -38.5..-37.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-143 overview](cases/island-143_overview.png)

![island-143 detail](cases/island-143_detail.png)

Evidence data: [`cases/island-143.json`](cases/island-143.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-144

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=-34.750, z=108.750, y=6.000
- **Destination B:** x=-37.250, z=109.250, y=6.000
- **Server route:** 9 waypoints, 4.00 m, versus 2.55 m straight-line and 2.29 m actual client walk.
- **Client direct walk:** succeeded in 36 physics frames; endpoint distance 0.26 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -37.0..-35.0 in x and 108.5..109.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-144 overview](cases/island-144_overview.png)

![island-144 detail](cases/island-144_detail.png)

Evidence data: [`cases/island-144.json`](cases/island-144.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-145

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=109.250, z=-11.750, y=7.000
- **Destination B:** x=106.750, z=-11.250, y=7.000
- **Server route:** 9 waypoints, 4.00 m, versus 2.55 m straight-line and 2.29 m actual client walk.
- **Client direct walk:** succeeded in 36 physics frames; endpoint distance 0.26 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 107.0..109.0 in x and -12.0..-11.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-145 overview](cases/island-145_overview.png)

![island-145 detail](cases/island-145_detail.png)

Evidence data: [`cases/island-145.json`](cases/island-145.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-146

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-76.750, z=-98.750, y=10.000
- **Destination B:** x=-76.250, z=-96.750, y=9.772
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.83 m actual client walk.
- **Client direct walk:** succeeded in 33 physics frames; endpoint distance 0.29 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -77.0..-76.5 in x and -98.5..-97.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-146 overview](cases/island-146_overview.png)

![island-146 detail](cases/island-146_detail.png)

Evidence data: [`cases/island-146.json`](cases/island-146.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-147

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-63.750, z=-11.250, y=4.000
- **Destination B:** x=-63.250, z=-10.250, y=3.851
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.89 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -64.0..-63.5 in x and -11.0..-10.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-147 overview](cases/island-147_overview.png)

![island-147 detail](cases/island-147_detail.png)

Evidence data: [`cases/island-147.json`](cases/island-147.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-148

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-104.250, z=70.750, y=6.000
- **Destination B:** x=-104.750, z=72.750, y=6.000
- **Server route:** 7 waypoints, 3.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -105.0..-104.0 in x and 71.0..72.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-148 overview](cases/island-148_overview.png)

![island-148 detail](cases/island-148_detail.png)

Evidence data: [`cases/island-148.json`](cases/island-148.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-149

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=110.250, z=-121.750, y=12.000
- **Destination B:** x=109.750, z=-119.750, y=12.000
- **Server route:** 7 waypoints, 3.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 109.5..110.5 in x and -121.5..-120.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-149 overview](cases/island-149_overview.png)

![island-149 detail](cases/island-149_detail.png)

Evidence data: [`cases/island-149.json`](cases/island-149.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-150

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=8.750, z=26.750, y=0.000
- **Destination B:** x=6.750, z=27.250, y=0.000
- **Server route:** 7 waypoints, 3.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 7.0..8.5 in x and 26.5..27.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-150 overview](cases/island-150_overview.png)

![island-150 detail](cases/island-150_detail.png)

Evidence data: [`cases/island-150.json`](cases/island-150.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-151

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=71.750, z=31.750, y=2.000
- **Destination B:** x=71.250, z=33.750, y=2.000
- **Server route:** 7 waypoints, 3.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 71.0..72.0 in x and 32.0..33.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-151 overview](cases/island-151_overview.png)

![island-151 detail](cases/island-151_detail.png)

Evidence data: [`cases/island-151.json`](cases/island-151.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-152

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-29.250, z=-2.250, y=0.000
- **Destination B:** x=-31.250, z=-1.750, y=0.000
- **Server route:** 7 waypoints, 3.21 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -31.0..-29.5 in x and -2.5..-1.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-152 overview](cases/island-152_overview.png)

![island-152 detail](cases/island-152_detail.png)

Evidence data: [`cases/island-152.json`](cases/island-152.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-153

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=88.250, z=-111.250, y=12.000
- **Destination B:** x=88.250, z=-110.250, y=12.000
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 88.0..88.5 in x and -111.0..-110.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-153 overview](cases/island-153_overview.png)

![island-153 detail](cases/island-153_detail.png)

Evidence data: [`cases/island-153.json`](cases/island-153.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-154

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=106.250, z=-106.750, y=12.000
- **Destination B:** x=106.250, z=-105.750, y=12.000
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 106.0..106.5 in x and -106.5..-106.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-154 overview](cases/island-154_overview.png)

![island-154 detail](cases/island-154_detail.png)

Evidence data: [`cases/island-154.json`](cases/island-154.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-155

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `island`
- **Origin A:** x=-112.750, z=116.250, y=6.000
- **Destination B:** x=-113.750, z=116.250, y=6.000
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -113.5..-113.0 in x and 116.0..116.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-155 overview](cases/island-155_overview.png)

![island-155 detail](cases/island-155_detail.png)

Evidence data: [`cases/island-155.json`](cases/island-155.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-156

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-5.250, z=77.750, y=3.000
- **Destination B:** x=-6.750, z=77.750, y=3.076
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -6.5..-5.5 in x and 77.5..78.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-156 overview](cases/island-156_overview.png)

![island-156 detail](cases/island-156_detail.png)

Evidence data: [`cases/island-156.json`](cases/island-156.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-157

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-47.750, z=109.750, y=6.000
- **Destination B:** x=-49.250, z=109.750, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -49.0..-48.0 in x and 109.5..110.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-157 overview](cases/island-157_overview.png)

![island-157 detail](cases/island-157_detail.png)

Evidence data: [`cases/island-157.json`](cases/island-157.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-158

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-54.750, z=82.750, y=6.000
- **Destination B:** x=-53.250, z=82.750, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -54.5..-53.5 in x and 82.5..83.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-158 overview](cases/island-158_overview.png)

![island-158 detail](cases/island-158_detail.png)

Evidence data: [`cases/island-158.json`](cases/island-158.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-159

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-52.250, z=91.750, y=6.000
- **Destination B:** x=-53.750, z=91.750, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -53.5..-52.5 in x and 91.5..92.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-159 overview](cases/island-159_overview.png)

![island-159 detail](cases/island-159_detail.png)

Evidence data: [`cases/island-159.json`](cases/island-159.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-160

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-53.250, z=116.750, y=6.000
- **Destination B:** x=-54.750, z=116.750, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -54.5..-53.5 in x and 116.5..117.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-160 overview](cases/island-160_overview.png)

![island-160 detail](cases/island-160_detail.png)

Evidence data: [`cases/island-160.json`](cases/island-160.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-161

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=63.250, z=98.250, y=7.000
- **Destination B:** x=61.750, z=98.250, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 62.0..63.0 in x and 98.0..98.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-161 overview](cases/island-161_overview.png)

![island-161 detail](cases/island-161_detail.png)

Evidence data: [`cases/island-161.json`](cases/island-161.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-162

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=5.250, z=-44.250, y=0.000
- **Destination B:** x=5.250, z=-42.750, y=0.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 5.0..5.5 in x and -44.0..-43.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-162 overview](cases/island-162_overview.png)

![island-162 detail](cases/island-162_detail.png)

Evidence data: [`cases/island-162.json`](cases/island-162.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-163

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=9.250, z=-19.750, y=0.000
- **Destination B:** x=7.750, z=-19.750, y=0.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 8.0..9.0 in x and -20.0..-19.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-163 overview](cases/island-163_overview.png)

![island-163 detail](cases/island-163_detail.png)

Evidence data: [`cases/island-163.json`](cases/island-163.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-164

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=13.250, z=-34.750, y=0.000
- **Destination B:** x=14.750, z=-34.750, y=0.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 13.5..14.5 in x and -35.0..-34.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-164 overview](cases/island-164_overview.png)

![island-164 detail](cases/island-164_detail.png)

Evidence data: [`cases/island-164.json`](cases/island-164.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-165

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-22.250, z=-12.750, y=0.000
- **Destination B:** x=-22.250, z=-14.250, y=0.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -22.5..-22.0 in x and -14.0..-13.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-165 overview](cases/island-165_overview.png)

![island-165 detail](cases/island-165_detail.png)

Evidence data: [`cases/island-165.json`](cases/island-165.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-166

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-1.250, z=-25.250, y=0.000
- **Destination B:** x=-2.750, z=-25.250, y=0.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -2.5..-1.5 in x and -25.5..-25.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-166 overview](cases/island-166_overview.png)

![island-166 detail](cases/island-166_detail.png)

Evidence data: [`cases/island-166.json`](cases/island-166.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-167

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=95.750, z=7.750, y=7.000
- **Destination B:** x=94.250, z=7.750, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 94.5..95.5 in x and 7.5..8.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-167 overview](cases/island-167_overview.png)

![island-167 detail](cases/island-167_detail.png)

Evidence data: [`cases/island-167.json`](cases/island-167.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-168

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=72.250, z=95.750, y=7.000
- **Destination B:** x=70.750, z=95.750, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 71.0..72.0 in x and 95.5..96.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-168 overview](cases/island-168_overview.png)

![island-168 detail](cases/island-168_detail.png)

Evidence data: [`cases/island-168.json`](cases/island-168.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-169

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-97.750, z=109.250, y=6.000
- **Destination B:** x=-96.250, z=109.250, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -97.5..-96.5 in x and 109.0..109.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-169 overview](cases/island-169_overview.png)

![island-169 detail](cases/island-169_detail.png)

Evidence data: [`cases/island-169.json`](cases/island-169.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-170

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=78.750, z=82.250, y=7.000
- **Destination B:** x=78.750, z=83.750, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 78.5..79.0 in x and 82.5..83.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-170 overview](cases/island-170_overview.png)

![island-170 detail](cases/island-170_detail.png)

Evidence data: [`cases/island-170.json`](cases/island-170.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-171

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-119.250, z=77.250, y=6.000
- **Destination B:** x=-119.250, z=78.750, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -119.5..-119.0 in x and 77.5..78.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-171 overview](cases/island-171_overview.png)

![island-171 detail](cases/island-171_detail.png)

Evidence data: [`cases/island-171.json`](cases/island-171.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-172

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=73.750, z=92.750, y=7.000
- **Destination B:** x=72.250, z=92.750, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 72.5..73.5 in x and 92.5..93.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-172 overview](cases/island-172_overview.png)

![island-172 detail](cases/island-172_detail.png)

Evidence data: [`cases/island-172.json`](cases/island-172.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-173

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-94.250, z=-117.250, y=10.000
- **Destination B:** x=-92.750, z=-117.250, y=10.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -94.0..-93.0 in x and -117.5..-117.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-173 overview](cases/island-173_overview.png)

![island-173 detail](cases/island-173_detail.png)

Evidence data: [`cases/island-173.json`](cases/island-173.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-174

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=115.750, z=112.250, y=7.000
- **Destination B:** x=117.250, z=112.250, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 116.0..117.0 in x and 112.0..112.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-174 overview](cases/island-174_overview.png)

![island-174 detail](cases/island-174_detail.png)

Evidence data: [`cases/island-174.json`](cases/island-174.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-175

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-104.750, z=-115.250, y=10.000
- **Destination B:** x=-104.750, z=-113.750, y=10.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -105.0..-104.5 in x and -115.0..-114.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-175 overview](cases/island-175_overview.png)

![island-175 detail](cases/island-175_detail.png)

Evidence data: [`cases/island-175.json`](cases/island-175.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-176

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=113.750, z=88.250, y=7.000
- **Destination B:** x=115.250, z=88.250, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 114.0..115.0 in x and 88.0..88.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-176 overview](cases/island-176_overview.png)

![island-176 detail](cases/island-176_detail.png)

Evidence data: [`cases/island-176.json`](cases/island-176.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-177

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-111.250, z=101.250, y=6.000
- **Destination B:** x=-112.750, z=101.250, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -112.5..-111.5 in x and 101.0..101.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-177 overview](cases/island-177_overview.png)

![island-177 detail](cases/island-177_detail.png)

Evidence data: [`cases/island-177.json`](cases/island-177.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-178

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=115.750, z=52.750, y=7.000
- **Destination B:** x=114.250, z=52.750, y=7.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 114.5..115.5 in x and 52.5..53.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-178 overview](cases/island-178_overview.png)

![island-178 detail](cases/island-178_detail.png)

Evidence data: [`cases/island-178.json`](cases/island-178.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-179

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 2

- **Map:** `island`
- **Origin A:** x=-96.250, z=119.750, y=6.000
- **Destination B:** x=-96.250, z=121.250, y=6.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -96.5..-96.0 in x and 120.0..121.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-179 overview](cases/island-179_overview.png)

![island-179 detail](cases/island-179_detail.png)

Evidence data: [`cases/island-179.json`](cases/island-179.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-180

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-114.250, z=54.750, y=6.000
- **Destination B:** x=-114.250, z=56.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -114.5..-114.0 in x and 55.0..56.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-180 overview](cases/island-180_overview.png)

![island-180 detail](cases/island-180_detail.png)

Evidence data: [`cases/island-180.json`](cases/island-180.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-181

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-38.750, z=110.750, y=6.000
- **Destination B:** x=-40.750, z=110.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -40.5..-39.0 in x and 110.5..111.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-181 overview](cases/island-181_overview.png)

![island-181 detail](cases/island-181_detail.png)

Evidence data: [`cases/island-181.json`](cases/island-181.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-182

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=10.250, z=-39.250, y=0.000
- **Destination B:** x=8.250, z=-39.250, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 8.5..10.0 in x and -39.5..-39.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-182 overview](cases/island-182_overview.png)

![island-182 detail](cases/island-182_detail.png)

Evidence data: [`cases/island-182.json`](cases/island-182.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-183

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=33.750, z=-5.750, y=0.000
- **Destination B:** x=33.750, z=-3.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 33.5..34.0 in x and -5.5..-4.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-183 overview](cases/island-183_overview.png)

![island-183 detail](cases/island-183_detail.png)

Evidence data: [`cases/island-183.json`](cases/island-183.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-184

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-15.250, z=-28.250, y=0.000
- **Destination B:** x=-15.250, z=-26.250, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -15.5..-15.0 in x and -28.0..-26.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-184 overview](cases/island-184_overview.png)

![island-184 detail](cases/island-184_detail.png)

Evidence data: [`cases/island-184.json`](cases/island-184.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-185

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=9.750, z=24.250, y=0.000
- **Destination B:** x=9.750, z=26.250, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 9.5..10.0 in x and 24.5..26.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-185 overview](cases/island-185_overview.png)

![island-185 detail](cases/island-185_detail.png)

Evidence data: [`cases/island-185.json`](cases/island-185.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-186

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=114.750, z=114.750, y=7.000
- **Destination B:** x=114.750, z=112.750, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 114.5..115.0 in x and 113.0..114.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-186 overview](cases/island-186_overview.png)

![island-186 detail](cases/island-186_detail.png)

Evidence data: [`cases/island-186.json`](cases/island-186.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-187

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-116.750, z=76.750, y=6.000
- **Destination B:** x=-118.750, z=76.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -118.5..-117.0 in x and 76.5..77.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-187 overview](cases/island-187_overview.png)

![island-187 detail](cases/island-187_detail.png)

Evidence data: [`cases/island-187.json`](cases/island-187.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-188

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=61.250, z=98.750, y=7.000
- **Destination B:** x=61.250, z=100.750, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 61.0..61.5 in x and 99.0..100.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-188 overview](cases/island-188_overview.png)

![island-188 detail](cases/island-188_detail.png)

Evidence data: [`cases/island-188.json`](cases/island-188.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-189

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=67.750, z=117.750, y=7.000
- **Destination B:** x=67.750, z=119.750, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 67.5..68.0 in x and 118.0..119.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-189 overview](cases/island-189_overview.png)

![island-189 detail](cases/island-189_detail.png)

Evidence data: [`cases/island-189.json`](cases/island-189.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-190

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-111.250, z=96.250, y=6.000
- **Destination B:** x=-113.250, z=96.250, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -113.0..-111.5 in x and 96.0..96.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-190 overview](cases/island-190_overview.png)

![island-190 detail](cases/island-190_detail.png)

Evidence data: [`cases/island-190.json`](cases/island-190.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-191

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-92.250, z=62.750, y=6.000
- **Destination B:** x=-94.250, z=62.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -94.0..-92.5 in x and 62.5..63.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-191 overview](cases/island-191_overview.png)

![island-191 detail](cases/island-191_detail.png)

Evidence data: [`cases/island-191.json`](cases/island-191.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-192

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-106.750, z=78.750, y=6.000
- **Destination B:** x=-106.750, z=80.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -107.0..-106.5 in x and 79.0..80.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-192 overview](cases/island-192_overview.png)

![island-192 detail](cases/island-192_detail.png)

Evidence data: [`cases/island-192.json`](cases/island-192.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-193

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=109.250, z=75.250, y=7.000
- **Destination B:** x=109.250, z=77.250, y=7.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 109.0..109.5 in x and 75.5..77.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-193 overview](cases/island-193_overview.png)

![island-193 detail](cases/island-193_detail.png)

Evidence data: [`cases/island-193.json`](cases/island-193.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-194

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-113.750, z=96.750, y=6.000
- **Destination B:** x=-113.750, z=98.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -114.0..-113.5 in x and 97.0..98.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-194 overview](cases/island-194_overview.png)

![island-194 detail](cases/island-194_detail.png)

Evidence data: [`cases/island-194.json`](cases/island-194.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-195

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 3

- **Map:** `island`
- **Origin A:** x=-109.750, z=98.750, y=6.000
- **Destination B:** x=-107.750, z=98.750, y=6.000
- **Server route:** 7 waypoints, 3.00 m, versus 2.00 m straight-line and 1.72 m actual client walk.
- **Client direct walk:** succeeded in 27 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -109.5..-108.0 in x and 98.5..99.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-195 overview](cases/island-195_overview.png)

![island-195 detail](cases/island-195_detail.png)

Evidence data: [`cases/island-195.json`](cases/island-195.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-196

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=20.250, z=66.750, y=3.000
- **Destination B:** x=17.750, z=66.750, y=3.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.50 m straight-line and 2.23 m actual client walk.
- **Client direct walk:** succeeded in 35 physics frames; endpoint distance 0.27 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 18.0..20.0 in x and 66.5..67.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-196 overview](cases/island-196_overview.png)

![island-196 detail](cases/island-196_detail.png)

Evidence data: [`cases/island-196.json`](cases/island-196.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-197

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 4

- **Map:** `island`
- **Origin A:** x=-72.750, z=-1.750, y=4.000
- **Destination B:** x=-75.250, z=-1.750, y=4.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.50 m straight-line and 2.23 m actual client walk.
- **Client direct walk:** succeeded in 35 physics frames; endpoint distance 0.27 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -75.0..-73.0 in x and -2.0..-1.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-197 overview](cases/island-197_overview.png)

![island-197 detail](cases/island-197_detail.png)

Evidence data: [`cases/island-197.json`](cases/island-197.json). Path data is also in [`island_accepted.json`](island_accepted.json).

### island-198

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 5

- **Map:** `island`
- **Origin A:** x=-115.750, z=-105.750, y=10.000
- **Destination B:** x=-112.750, z=-105.750, y=10.000
- **Server route:** 9 waypoints, 4.00 m, versus 3.00 m straight-line and 2.74 m actual client walk.
- **Client direct walk:** succeeded in 43 physics frames; endpoint distance 0.26 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans -115.5..-113.0 in x and -106.0..-105.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![island-198 overview](cases/island-198_overview.png)

![island-198 detail](cases/island-198_detail.png)

Evidence data: [`cases/island-198.json`](cases/island-198.json). Path data is also in [`island_accepted.json`](island_accepted.json).

## Rejected candidates

These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:

- cluster 10 at A (66.25, 109.75, 7.0) / B (62.25, 113.25, 7.0) — direct walk failed; ended 46.69 m from B; walk dropped below the endpoint floor; server is not longer than the real client walk (-39.29 m).
- cluster 15 at A (-66.75, 119.75, 6.0) / B (-69.25, 120.75, 6.0) — direct walk failed; ended 9.92 m from B; walk dropped below the endpoint floor; direct walk never entered the missing patch; server is not longer than the real client walk (-4.78 m).
- cluster 14 at A (12.75, -8.25, 0.0) / B (10.75, -5.75, 0.0) — direct walk failed; ended 14.32 m from B; walk dropped below the endpoint floor; server is not longer than the real client walk (-9.00 m).
- cluster 19 at A (106.75, -116.25, 12.0) / B (108.75, -118.25, 12.0) — direct walk failed; ended 3.64 m from B; walk dropped below the endpoint floor.
- cluster 20 at A (-85.75, -119.75, 10.0) / B (-87.75, -117.75, 10.0) — direct walk failed; ended 4.03 m from B; walk dropped below the endpoint floor; server is not longer than the real client walk (+0.06 m).
