# Navigation audit — pines

Read-only audit of `pines` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.

- Navigation map: `backend_v2/maps/pines.nav`
- SHA-256: `423383fd70d3271d2e0d0c7e2416e9f5c1b4118638619322e875d69fc6011fbc`
- Server navigation links exported: 0 (the server parses these records but does not currently use them in pathfinding)
- Cases documented: **131** (high 6, medium 76, minor 49)
- Category A (direct walk stays on the client navmesh except the candidate patch): **131**
- Category B (direct walk also crosses a hole in the client navmesh): **0**
- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.
- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.

## Scope and limits

Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:

- server nodes with no matching client navigation coverage;
- missing patches with no server contact on two sides;
- narrow gaps that the direct walk only grazes without using the missing cells;
- same-side node pairs whose detour is unrelated to the patch.

The coverage diff contains 2100 client-navigation cells not represented in the server graph and 0 server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.

A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.

The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.

## Structural findings

This map exports no navigation links.

The following large client-navigation areas have no server node in or immediately beside them (within one cell and 0.95 m vertically). They are not local detour cases, but they may be fully inaccessible to server pathing. They need review to decide whether they are intended walkable space or client navigation padding.

| Cells | X range | Z range | Y range |
| ---: | --- | --- | --- |
| 176 | 24.0..33.0 | 24.5..31.0 | 2.12..2.22 |
| 175 | 27.5..37.0 | -39.0..-31.0 | 2.12..2.12 |
| 120 | 97.0..103.0 | 45.5..50.5 | 4.12..4.12 |
| 120 | 83.0..89.0 | -73.5..-68.5 | 7.12..7.12 |
| 120 | -99.0..-93.0 | -11.5..-6.5 | 0.12..0.12 |
| 120 | 27.0..33.0 | 85.5..90.5 | 2.12..2.12 |
| 120 | 11.0..17.0 | -96.5..-91.5 | 4.12..4.12 |
| 120 | 79.0..85.0 | 61.5..66.5 | 5.12..5.12 |
| 120 | -107.0..-101.0 | -65.5..-60.5 | 3.12..3.12 |
| 120 | -86.0..-80.0 | 51.5..56.5 | 3.12..3.12 |
| 120 | -86.0..-80.0 | -79.5..-74.5 | 4.12..4.12 |

## Summary

| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [pines-001](#pines-001) | A | High | (-47.2, 104.2; 1.30) | (-47.2, 105.2; 1.45) | 9.4 m | 0.7 m | 1.0 m | +8.7 m | 4 | [overview](cases/pines-001_overview.png) / [detail](cases/pines-001_detail.png) |
| [pines-002](#pines-002) | A | High | (38.2, 23.2; 2.00) | (37.8, 23.8; 2.00) | 8.1 m | 0.4 m | 0.7 m | +7.7 m | 1 | [overview](cases/pines-002_overview.png) / [detail](cases/pines-002_detail.png) |
| [pines-003](#pines-003) | A | High | (-105.8, -77.2; 3.38) | (-104.8, -76.8; 3.33) | 6.9 m | 0.8 m | 1.1 m | +6.1 m | 2 | [overview](cases/pines-003_overview.png) / [detail](cases/pines-003_detail.png) |
| [pines-004](#pines-004) | A | High | (-121.8, -91.2; 6.23) | (-120.8, -90.8; 5.92) | 6.9 m | 0.9 m | 1.1 m | +6.0 m | 1 | [overview](cases/pines-004_overview.png) / [detail](cases/pines-004_detail.png) |
| [pines-005](#pines-005) | A | High | (-74.2, -5.2; 2.57) | (-73.2, -5.2; 2.76) | 6.4 m | 0.7 m | 1.0 m | +5.7 m | 1 | [overview](cases/pines-005_overview.png) / [detail](cases/pines-005_detail.png) |
| [pines-006](#pines-006) | A | High | (63.2, 65.8; 6.43) | (62.8, 66.8; 6.61) | 6.5 m | 0.8 m | 1.1 m | +5.7 m | 2 | [overview](cases/pines-006_overview.png) / [detail](cases/pines-006_detail.png) |
| [pines-007](#pines-007) | A | Medium | (13.8, 70.2; 0.00) | (13.2, 71.8; 0.00) | 5.7 m | 1.3 m | 1.6 m | +4.4 m | 2 | [overview](cases/pines-007_overview.png) / [detail](cases/pines-007_detail.png) |
| [pines-008](#pines-008) | A | Medium | (-48.2, 117.2; 7.05) | (-48.8, 118.8; 7.85) | 5.7 m | 1.5 m | 1.6 m | +4.3 m | 2 | [overview](cases/pines-008_overview.png) / [detail](cases/pines-008_detail.png) |
| [pines-009](#pines-009) | A | Medium | (108.8, -65.8; 7.27) | (110.2, -66.2; 7.86) | 5.4 m | 1.4 m | 1.6 m | +4.0 m | 2 | [overview](cases/pines-009_overview.png) / [detail](cases/pines-009_detail.png) |
| [pines-010](#pines-010) | A | Medium | (-105.2, 37.2; 0.92) | (-106.8, 37.8; 1.45) | 5.7 m | 1.8 m | 1.6 m | +3.9 m | 2 | [overview](cases/pines-010_overview.png) / [detail](cases/pines-010_detail.png) |
| [pines-011](#pines-011) | A | Medium | (37.8, 36.8; 1.62) | (36.8, 37.8; 1.33) | 5.0 m | 1.2 m | 1.4 m | +3.8 m | 3 | [overview](cases/pines-011_overview.png) / [detail](cases/pines-011_detail.png) |
| [pines-012](#pines-012) | A | Medium | (52.2, 72.2; 5.80) | (52.8, 73.8; 5.66) | 5.0 m | 1.6 m | 1.6 m | +3.4 m | 2 | [overview](cases/pines-012_overview.png) / [detail](cases/pines-012_detail.png) |
| [pines-013](#pines-013) | A | Medium | (-5.2, -47.8; 0.00) | (-5.2, -46.2; 0.00) | 4.5 m | 1.2 m | 1.5 m | +3.3 m | 2 | [overview](cases/pines-013_overview.png) / [detail](cases/pines-013_detail.png) |
| [pines-014](#pines-014) | A | Medium | (-70.2, 62.8; 5.12) | (-68.2, 63.2; 6.13) | 5.2 m | 2.0 m | 2.1 m | +3.2 m | 3 | [overview](cases/pines-014_overview.png) / [detail](cases/pines-014_detail.png) |
| [pines-015](#pines-015) | A | Medium | (-78.2, 104.2; 4.39) | (-79.8, 105.8; 4.57) | 4.7 m | 1.8 m | 2.1 m | +2.9 m | 3 | [overview](cases/pines-015_overview.png) / [detail](cases/pines-015_detail.png) |
| [pines-016](#pines-016) | A | Medium | (31.2, -81.2; 4.16) | (29.8, -79.8; 4.19) | 4.7 m | 1.9 m | 2.1 m | +2.8 m | 3 | [overview](cases/pines-016_overview.png) / [detail](cases/pines-016_detail.png) |
| [pines-017](#pines-017) | A | Medium | (10.8, 1.2; 0.00) | (9.8, 3.8; 0.00) | 5.2 m | 2.4 m | 2.7 m | +2.8 m | 4 | [overview](cases/pines-017_overview.png) / [detail](cases/pines-017_detail.png) |
| [pines-018](#pines-018) | A | Medium | (-112.2, 97.2; 3.44) | (-110.8, 98.8; 3.16) | 4.7 m | 1.9 m | 2.1 m | +2.8 m | 4 | [overview](cases/pines-018_overview.png) / [detail](cases/pines-018_detail.png) |
| [pines-019](#pines-019) | A | Medium | (120.2, 100.2; 9.58) | (118.2, 101.8; 9.17) | 5.2 m | 2.4 m | 2.5 m | +2.8 m | 4 | [overview](cases/pines-019_overview.png) / [detail](cases/pines-019_detail.png) |
| [pines-020](#pines-020) | A | Medium | (-86.8, -80.8; 4.00) | (-87.2, -73.8; 3.99) | 9.5 m | 6.7 m | 7.0 m | +2.8 m | 13 | [overview](cases/pines-020_overview.png) / [detail](cases/pines-020_detail.png) |
| [pines-021](#pines-021) | A | Medium | (-107.8, -66.8; 3.00) | (-108.2, -59.8; 3.00) | 9.5 m | 6.7 m | 7.0 m | +2.8 m | 13 | [overview](cases/pines-021_overview.png) / [detail](cases/pines-021_detail.png) |
| [pines-022](#pines-022) | A | Medium | (-10.2, -93.8; 3.70) | (-10.8, -92.2; 3.81) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-022_overview.png) / [detail](cases/pines-022_detail.png) |
| [pines-023](#pines-023) | A | Medium | (56.2, -12.8; 0.73) | (55.8, -11.2; 0.76) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-023_overview.png) / [detail](cases/pines-023_detail.png) |
| [pines-024](#pines-024) | A | Medium | (45.8, 14.2; 0.00) | (45.2, 15.8; 0.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-024_overview.png) / [detail](cases/pines-024_detail.png) |
| [pines-025](#pines-025) | A | Medium | (45.8, -9.2; 0.00) | (45.2, -7.8; 0.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-025_overview.png) / [detail](cases/pines-025_detail.png) |
| [pines-026](#pines-026) | A | Medium | (34.8, 45.2; 0.00) | (34.2, 46.8; 0.00) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-026_overview.png) / [detail](cases/pines-026_detail.png) |
| [pines-027](#pines-027) | A | Medium | (-95.2, 51.2; 2.95) | (-96.8, 51.8; 2.93) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-027_overview.png) / [detail](cases/pines-027_detail.png) |
| [pines-028](#pines-028) | A | Medium | (-19.2, -100.8; 4.70) | (-20.8, -100.2; 4.61) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-028_overview.png) / [detail](cases/pines-028_detail.png) |
| [pines-029](#pines-029) | A | Medium | (101.2, -50.8; 5.56) | (99.8, -50.2; 5.63) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-029_overview.png) / [detail](cases/pines-029_detail.png) |
| [pines-030](#pines-030) | A | Medium | (-80.8, 71.8; 5.18) | (-81.2, 73.2; 5.37) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-030_overview.png) / [detail](cases/pines-030_detail.png) |
| [pines-031](#pines-031) | A | Medium | (-97.2, 16.2; 0.26) | (-97.8, 17.8; 0.46) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-031_overview.png) / [detail](cases/pines-031_detail.png) |
| [pines-032](#pines-032) | A | Medium | (-86.8, 50.2; 3.00) | (-87.2, 52.2; 3.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/pines-032_overview.png) / [detail](cases/pines-032_detail.png) |
| [pines-033](#pines-033) | A | Medium | (48.8, 67.8; 5.60) | (48.2, 69.2; 5.33) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-033_overview.png) / [detail](cases/pines-033_detail.png) |
| [pines-034](#pines-034) | A | Medium | (102.2, -56.8; 5.79) | (103.8, -57.2; 5.81) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-034_overview.png) / [detail](cases/pines-034_detail.png) |
| [pines-035](#pines-035) | A | Medium | (-72.2, -73.2; 3.99) | (-72.8, -71.8; 4.01) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-035_overview.png) / [detail](cases/pines-035_detail.png) |
| [pines-036](#pines-036) | A | Medium | (-63.2, 79.2; 3.38) | (-63.8, 80.8; 3.04) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-036_overview.png) / [detail](cases/pines-036_detail.png) |
| [pines-037](#pines-037) | A | Medium | (-22.2, 30.8; 0.00) | (-22.8, 33.2; 0.00) | 5.0 m | 2.3 m | 2.5 m | +2.7 m | 4 | [overview](cases/pines-037_overview.png) / [detail](cases/pines-037_detail.png) |
| [pines-038](#pines-038) | A | Medium | (78.8, -51.2; 3.10) | (79.2, -49.2; 2.90) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/pines-038_overview.png) / [detail](cases/pines-038_detail.png) |
| [pines-039](#pines-039) | A | Medium | (40.8, 4.2; 0.00) | (38.8, 4.8; 0.00) | 4.5 m | 1.8 m | 2.1 m | +2.7 m | 3 | [overview](cases/pines-039_overview.png) / [detail](cases/pines-039_detail.png) |
| [pines-040](#pines-040) | A | Medium | (66.2, -14.8; 2.69) | (64.8, -14.2; 2.35) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-040_overview.png) / [detail](cases/pines-040_detail.png) |
| [pines-041](#pines-041) | A | Medium | (-106.8, -28.2; 0.46) | (-108.2, -27.8; 0.36) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-041_overview.png) / [detail](cases/pines-041_detail.png) |
| [pines-042](#pines-042) | A | Medium | (-0.2, 28.2; 0.28) | (-20.2, 28.8; 0.00) | 22.5 m | 19.8 m | 20.0 m | +2.7 m | 39 | [overview](cases/pines-042_overview.png) / [detail](cases/pines-042_detail.png) |
| [pines-043](#pines-043) | A | Medium | (109.2, 63.2; 4.45) | (108.8, 64.8; 4.36) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-043_overview.png) / [detail](cases/pines-043_detail.png) |
| [pines-044](#pines-044) | A | Medium | (-35.2, 9.2; 0.00) | (-35.8, 20.2; 0.00) | 13.5 m | 10.8 m | 11.0 m | +2.7 m | 21 | [overview](cases/pines-044_overview.png) / [detail](cases/pines-044_detail.png) |
| [pines-045](#pines-045) | A | Medium | (-48.2, 103.2; 1.04) | (-47.2, 103.8; 1.24) | 3.5 m | 0.8 m | 1.1 m | +2.7 m | 1 | [overview](cases/pines-045_overview.png) / [detail](cases/pines-045_detail.png) |
| [pines-046](#pines-046) | A | Medium | (-119.8, -81.2; 7.09) | (-121.2, -80.8; 7.59) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-046_overview.png) / [detail](cases/pines-046_detail.png) |
| [pines-047](#pines-047) | A | Medium | (119.8, -121.8; 12.13) | (119.2, -120.2; 11.65) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-047_overview.png) / [detail](cases/pines-047_detail.png) |
| [pines-048](#pines-048) | A | Medium | (55.2, 27.2; 0.54) | (53.8, 27.8; 0.28) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-048_overview.png) / [detail](cases/pines-048_detail.png) |
| [pines-049](#pines-049) | A | Medium | (-51.2, -122.2; 8.84) | (-51.8, -120.8; 8.31) | 4.0 m | 1.3 m | 1.6 m | +2.7 m | 2 | [overview](cases/pines-049_overview.png) / [detail](cases/pines-049_detail.png) |
| [pines-050](#pines-050) | A | Medium | (-87.8, -42.2; 2.46) | (-88.2, -41.2; 2.29) | 3.5 m | 0.9 m | 1.1 m | +2.6 m | 2 | [overview](cases/pines-050_overview.png) / [detail](cases/pines-050_detail.png) |
| [pines-051](#pines-051) | A | Medium | (64.8, -121.8; 11.30) | (64.2, -120.2; 10.72) | 4.0 m | 1.4 m | 1.6 m | +2.6 m | 2 | [overview](cases/pines-051_overview.png) / [detail](cases/pines-051_detail.png) |
| [pines-052](#pines-052) | A | Medium | (-113.2, 24.8; 3.26) | (-115.8, 25.2; 4.16) | 5.0 m | 2.4 m | 2.5 m | +2.6 m | 4 | [overview](cases/pines-052_overview.png) / [detail](cases/pines-052_detail.png) |
| [pines-053](#pines-053) | A | Medium | (-61.2, -109.2; 4.55) | (-61.8, -108.8; 4.43) | 3.0 m | 0.4 m | 0.7 m | +2.6 m | 1 | [overview](cases/pines-053_overview.png) / [detail](cases/pines-053_detail.png) |
| [pines-054](#pines-054) | A | Medium | (19.2, 106.8; 1.79) | (17.8, 107.8; 2.26) | 4.2 m | 1.6 m | 1.8 m | +2.6 m | 2 | [overview](cases/pines-054_overview.png) / [detail](cases/pines-054_detail.png) |
| [pines-055](#pines-055) | A | Medium | (-65.8, 25.8; 0.36) | (-66.8, 26.8; 0.53) | 3.7 m | 1.1 m | 1.4 m | +2.6 m | 1 | [overview](cases/pines-055_overview.png) / [detail](cases/pines-055_detail.png) |
| [pines-056](#pines-056) | A | Medium | (19.8, 107.8; 2.21) | (19.2, 108.2; 2.45) | 3.0 m | 0.4 m | 0.7 m | +2.6 m | 1 | [overview](cases/pines-056_overview.png) / [detail](cases/pines-056_detail.png) |
| [pines-057](#pines-057) | A | Medium | (-79.8, 110.2; 5.79) | (-78.8, 109.2; 5.42) | 3.7 m | 1.2 m | 1.4 m | +2.5 m | 1 | [overview](cases/pines-057_overview.png) / [detail](cases/pines-057_detail.png) |
| [pines-058](#pines-058) | A | Medium | (35.2, 59.2; 1.92) | (34.2, 60.2; 2.08) | 3.7 m | 1.2 m | 1.4 m | +2.5 m | 1 | [overview](cases/pines-058_overview.png) / [detail](cases/pines-058_detail.png) |
| [pines-059](#pines-059) | A | Medium | (75.8, -21.2; 3.33) | (74.2, -20.8; 3.28) | 3.7 m | 1.3 m | 1.6 m | +2.4 m | 2 | [overview](cases/pines-059_overview.png) / [detail](cases/pines-059_detail.png) |
| [pines-060](#pines-060) | A | Medium | (26.8, 36.2; 1.89) | (26.2, 39.2; 0.27) | 5.5 m | 3.2 m | 3.0 m | +2.3 m | 5 | [overview](cases/pines-060_overview.png) / [detail](cases/pines-060_detail.png) |
| [pines-061](#pines-061) | A | Medium | (-32.2, -98.8; 2.36) | (-31.2, -98.8; 2.59) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-061_overview.png) / [detail](cases/pines-061_detail.png) |
| [pines-062](#pines-062) | A | Medium | (-34.8, 63.2; 3.04) | (-35.8, 63.2; 2.91) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-062_overview.png) / [detail](cases/pines-062_detail.png) |
| [pines-063](#pines-063) | A | Medium | (69.2, -58.8; 2.87) | (70.2, -58.8; 2.93) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-063_overview.png) / [detail](cases/pines-063_detail.png) |
| [pines-064](#pines-064) | A | Medium | (33.8, 22.8; 2.00) | (34.8, 22.8; 2.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-064_overview.png) / [detail](cases/pines-064_detail.png) |
| [pines-065](#pines-065) | A | Medium | (45.2, 10.8; 0.00) | (45.2, 11.8; 0.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-065_overview.png) / [detail](cases/pines-065_detail.png) |
| [pines-066](#pines-066) | A | Medium | (9.2, 25.8; 0.00) | (8.2, 25.8; 0.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-066_overview.png) / [detail](cases/pines-066_detail.png) |
| [pines-067](#pines-067) | A | Medium | (-47.2, 24.2; 0.00) | (-47.2, 25.2; 0.00) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-067_overview.png) / [detail](cases/pines-067_detail.png) |
| [pines-068](#pines-068) | A | Medium | (63.8, -46.8; 2.11) | (63.8, -45.8; 2.02) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-068_overview.png) / [detail](cases/pines-068_detail.png) |
| [pines-069](#pines-069) | A | Medium | (73.8, 31.8; 4.27) | (74.8, 31.8; 4.20) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-069_overview.png) / [detail](cases/pines-069_detail.png) |
| [pines-070](#pines-070) | A | Medium | (-64.2, 54.2; 5.90) | (-65.2, 54.2; 5.92) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-070_overview.png) / [detail](cases/pines-070_detail.png) |
| [pines-071](#pines-071) | A | Medium | (-42.8, -90.8; 1.40) | (-42.8, -89.8; 1.55) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-071_overview.png) / [detail](cases/pines-071_detail.png) |
| [pines-072](#pines-072) | A | Medium | (-10.2, -93.8; 3.70) | (-9.2, -93.8; 3.50) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-072_overview.png) / [detail](cases/pines-072_detail.png) |
| [pines-073](#pines-073) | A | Medium | (55.8, 79.8; 5.02) | (55.8, 80.8; 4.83) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-073_overview.png) / [detail](cases/pines-073_detail.png) |
| [pines-074](#pines-074) | A | Medium | (-72.2, 114.2; 7.06) | (-73.2, 114.2; 7.12) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-074_overview.png) / [detail](cases/pines-074_detail.png) |
| [pines-075](#pines-075) | A | Medium | (35.2, -64.2; 6.42) | (35.2, -63.2; 6.19) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-075_overview.png) / [detail](cases/pines-075_detail.png) |
| [pines-076](#pines-076) | A | Medium | (94.8, 33.2; 2.36) | (94.8, 34.2; 2.72) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-076_overview.png) / [detail](cases/pines-076_detail.png) |
| [pines-077](#pines-077) | A | Medium | (-67.2, -12.8; 1.29) | (-66.2, -12.8; 1.29) | 3.0 m | 0.7 m | 1.0 m | +2.3 m | 1 | [overview](cases/pines-077_overview.png) / [detail](cases/pines-077_detail.png) |
| [pines-078](#pines-078) | A | Medium | (25.8, 84.8; 2.00) | (25.8, 91.2; 2.00) | 8.5 m | 6.2 m | 6.5 m | +2.3 m | 12 | [overview](cases/pines-078_overview.png) / [detail](cases/pines-078_detail.png) |
| [pines-079](#pines-079) | A | Medium | (-11.8, 58.8; 1.58) | (-11.8, 59.8; 1.96) | 3.0 m | 0.8 m | 1.0 m | +2.2 m | 1 | [overview](cases/pines-079_overview.png) / [detail](cases/pines-079_detail.png) |
| [pines-080](#pines-080) | A | Medium | (52.2, 118.8; 11.02) | (52.2, 119.8; 11.40) | 3.0 m | 0.8 m | 1.0 m | +2.2 m | 1 | [overview](cases/pines-080_overview.png) / [detail](cases/pines-080_detail.png) |
| [pines-081](#pines-081) | A | Medium | (-120.2, 81.8; 7.05) | (-118.8, 82.2; 6.25) | 3.7 m | 1.5 m | 1.6 m | +2.2 m | 2 | [overview](cases/pines-081_overview.png) / [detail](cases/pines-081_detail.png) |
| [pines-082](#pines-082) | A | Medium | (-67.8, -11.8; 1.67) | (-67.8, -10.2; 2.35) | 3.5 m | 1.3 m | 1.5 m | +2.2 m | 2 | [overview](cases/pines-082_overview.png) / [detail](cases/pines-082_detail.png) |
| [pines-083](#pines-083) | A | Minor | (0.2, 13.2; 0.00) | (2.8, 13.2; 0.00) | 4.2 m | 2.2 m | 2.5 m | +2.0 m | 4 | [overview](cases/pines-083_overview.png) / [detail](cases/pines-083_detail.png) |
| [pines-084](#pines-084) | A | Minor | (-39.2, 17.2; 0.03) | (-38.2, 20.2; 0.00) | 4.7 m | 2.9 m | 3.2 m | +1.8 m | 6 | [overview](cases/pines-084_overview.png) / [detail](cases/pines-084_detail.png) |
| [pines-085](#pines-085) | A | Minor | (-77.8, -8.2; 1.39) | (-79.8, -8.2; 0.71) | 3.7 m | 1.9 m | 2.0 m | +1.8 m | 3 | [overview](cases/pines-085_overview.png) / [detail](cases/pines-085_detail.png) |
| [pines-086](#pines-086) | A | Minor | (-100.8, -11.8; -0.03) | (-100.2, -5.8; 0.00) | 7.5 m | 5.7 m | 6.0 m | +1.8 m | 12 | [overview](cases/pines-086_overview.png) / [detail](cases/pines-086_detail.png) |
| [pines-087](#pines-087) | A | Minor | (78.2, 60.2; 5.00) | (77.8, 67.2; 5.00) | 8.5 m | 6.7 m | 7.0 m | +1.8 m | 13 | [overview](cases/pines-087_overview.png) / [detail](cases/pines-087_detail.png) |
| [pines-088](#pines-088) | A | Minor | (2.8, -111.2; 5.93) | (3.8, -109.8; 4.95) | 3.5 m | 1.8 m | 1.8 m | +1.7 m | 2 | [overview](cases/pines-088_overview.png) / [detail](cases/pines-088_detail.png) |
| [pines-089](#pines-089) | A | Minor | (-21.2, -18.2; 0.00) | (-21.8, -16.8; 0.00) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-089_overview.png) / [detail](cases/pines-089_detail.png) |
| [pines-090](#pines-090) | A | Minor | (104.2, 7.2; 3.70) | (104.8, 8.8; 3.47) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-090_overview.png) / [detail](cases/pines-090_detail.png) |
| [pines-091](#pines-091) | A | Minor | (75.2, -99.2; 0.93) | (76.8, -98.8; 0.70) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-091_overview.png) / [detail](cases/pines-091_detail.png) |
| [pines-092](#pines-092) | A | Minor | (87.2, -92.8; 0.44) | (87.8, -90.8; 0.53) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-092_overview.png) / [detail](cases/pines-092_detail.png) |
| [pines-093](#pines-093) | A | Minor | (34.2, 74.8; 2.25) | (33.8, 76.8; 2.06) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-093_overview.png) / [detail](cases/pines-093_detail.png) |
| [pines-094](#pines-094) | A | Minor | (-117.2, 14.8; 0.00) | (-117.8, 16.8; 0.15) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-094_overview.png) / [detail](cases/pines-094_detail.png) |
| [pines-095](#pines-095) | A | Minor | (105.8, -55.2; 5.76) | (105.2, -53.2; 5.54) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-095_overview.png) / [detail](cases/pines-095_detail.png) |
| [pines-096](#pines-096) | A | Minor | (-28.8, -41.2; 4.00) | (-28.2, -43.2; 4.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-096_overview.png) / [detail](cases/pines-096_detail.png) |
| [pines-097](#pines-097) | A | Minor | (26.8, -11.2; 0.00) | (26.2, -9.2; 0.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-097_overview.png) / [detail](cases/pines-097_detail.png) |
| [pines-098](#pines-098) | A | Minor | (-19.2, 25.2; 0.00) | (-19.8, 27.2; 0.00) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-098_overview.png) / [detail](cases/pines-098_detail.png) |
| [pines-099](#pines-099) | A | Minor | (-68.8, -59.2; 4.05) | (-69.2, -57.2; 3.92) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-099_overview.png) / [detail](cases/pines-099_detail.png) |
| [pines-100](#pines-100) | A | Minor | (-76.2, -70.2; 4.00) | (-74.2, -69.8; 4.03) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-100_overview.png) / [detail](cases/pines-100_detail.png) |
| [pines-101](#pines-101) | A | Minor | (63.8, -53.2; 2.65) | (65.8, -52.8; 2.40) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-101_overview.png) / [detail](cases/pines-101_detail.png) |
| [pines-102](#pines-102) | A | Minor | (-28.2, 52.8; 0.58) | (-26.8, 52.2; 0.47) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-102_overview.png) / [detail](cases/pines-102_detail.png) |
| [pines-103](#pines-103) | A | Minor | (-95.8, 78.8; 3.80) | (-97.2, 78.2; 3.52) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-103_overview.png) / [detail](cases/pines-103_detail.png) |
| [pines-104](#pines-104) | A | Minor | (55.2, -15.8; 0.45) | (55.8, -14.2; 0.58) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-104_overview.png) / [detail](cases/pines-104_detail.png) |
| [pines-105](#pines-105) | A | Minor | (-10.8, -97.8; 3.81) | (-10.2, -96.2; 3.69) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-105_overview.png) / [detail](cases/pines-105_detail.png) |
| [pines-106](#pines-106) | A | Minor | (-52.2, 108.8; 2.18) | (-54.2, 109.2; 2.47) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-106_overview.png) / [detail](cases/pines-106_detail.png) |
| [pines-107](#pines-107) | A | Minor | (-57.2, -11.8; 0.64) | (-57.8, -9.8; 1.18) | 3.5 m | 1.8 m | 2.1 m | +1.7 m | 3 | [overview](cases/pines-107_overview.png) / [detail](cases/pines-107_detail.png) |
| [pines-108](#pines-108) | A | Minor | (-107.2, -93.2; 1.65) | (-108.2, -92.8; 1.69) | 2.5 m | 0.8 m | 1.1 m | +1.7 m | 1 | [overview](cases/pines-108_overview.png) / [detail](cases/pines-108_detail.png) |
| [pines-109](#pines-109) | A | Minor | (-54.8, 104.8; 0.89) | (-53.2, 105.2; 0.96) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-109_overview.png) / [detail](cases/pines-109_detail.png) |
| [pines-110](#pines-110) | A | Minor | (45.2, -78.8; 4.75) | (45.8, -80.2; 4.42) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-110_overview.png) / [detail](cases/pines-110_detail.png) |
| [pines-111](#pines-111) | A | Minor | (-111.8, -98.2; 2.35) | (-110.2, -97.8; 2.03) | 3.0 m | 1.3 m | 1.6 m | +1.7 m | 2 | [overview](cases/pines-111_overview.png) / [detail](cases/pines-111_detail.png) |
| [pines-112](#pines-112) | A | Minor | (-19.8, -110.8; 6.64) | (-20.2, -109.2; 6.09) | 3.0 m | 1.4 m | 1.6 m | +1.6 m | 2 | [overview](cases/pines-112_overview.png) / [detail](cases/pines-112_detail.png) |
| [pines-113](#pines-113) | A | Minor | (8.2, 26.2; 0.00) | (8.8, 27.2; 0.00) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/pines-113_overview.png) / [detail](cases/pines-113_detail.png) |
| [pines-114](#pines-114) | A | Minor | (-103.2, 122.2; 11.95) | (-104.2, 121.8; 11.63) | 2.5 m | 0.9 m | 1.1 m | +1.6 m | 1 | [overview](cases/pines-114_overview.png) / [detail](cases/pines-114_detail.png) |
| [pines-115](#pines-115) | A | Minor | (-55.8, -50.2; 1.29) | (-54.2, -50.8; 0.93) | 3.0 m | 1.4 m | 1.6 m | +1.6 m | 2 | [overview](cases/pines-115_overview.png) / [detail](cases/pines-115_detail.png) |
| [pines-116](#pines-116) | A | Minor | (-67.8, -118.8; 10.65) | (-68.2, -117.2; 10.03) | 3.0 m | 1.4 m | 1.6 m | +1.6 m | 2 | [overview](cases/pines-116_overview.png) / [detail](cases/pines-116_detail.png) |
| [pines-117](#pines-117) | A | Minor | (-36.8, 36.2; 0.00) | (-37.8, 37.2; 0.00) | 2.7 m | 1.1 m | 1.4 m | +1.6 m | 1 | [overview](cases/pines-117_overview.png) / [detail](cases/pines-117_detail.png) |
| [pines-118](#pines-118) | A | Minor | (-8.8, -118.2; 10.19) | (-8.2, -116.8; 9.42) | 3.0 m | 1.4 m | 1.6 m | +1.6 m | 2 | [overview](cases/pines-118_overview.png) / [detail](cases/pines-118_detail.png) |
| [pines-119](#pines-119) | A | Minor | (52.2, 110.8; 7.01) | (52.8, 109.2; 6.19) | 3.0 m | 1.5 m | 1.6 m | +1.5 m | 2 | [overview](cases/pines-119_overview.png) / [detail](cases/pines-119_detail.png) |
| [pines-120](#pines-120) | A | Minor | (47.8, 18.2; 0.00) | (46.8, 17.8; 0.00) | 2.5 m | 1.0 m | 1.1 m | +1.5 m | 1 | [overview](cases/pines-120_overview.png) / [detail](cases/pines-120_detail.png) |
| [pines-121](#pines-121) | A | Minor | (-114.2, 65.8; 5.74) | (-113.8, 67.2; 5.35) | 3.0 m | 1.5 m | 1.6 m | +1.5 m | 2 | [overview](cases/pines-121_overview.png) / [detail](cases/pines-121_detail.png) |
| [pines-122](#pines-122) | A | Minor | (-58.2, 120.2; 8.78) | (-58.8, 118.8; 8.14) | 3.0 m | 1.5 m | 1.6 m | +1.5 m | 2 | [overview](cases/pines-122_overview.png) / [detail](cases/pines-122_detail.png) |
| [pines-123](#pines-123) | A | Minor | (-62.2, -110.8; 5.46) | (-62.8, -108.8; 4.61) | 3.5 m | 2.1 m | 2.1 m | +1.4 m | 3 | [overview](cases/pines-123_overview.png) / [detail](cases/pines-123_detail.png) |
| [pines-124](#pines-124) | A | Minor | (30.8, 14.8; 0.00) | (37.8, 14.8; 0.00) | 8.0 m | 6.7 m | 7.0 m | +1.3 m | 13 | [overview](cases/pines-124_overview.png) / [detail](cases/pines-124_detail.png) |
| [pines-125](#pines-125) | A | Minor | (110.8, -19.8; 4.77) | (110.8, -18.8; 4.84) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/pines-125_overview.png) / [detail](cases/pines-125_detail.png) |
| [pines-126](#pines-126) | A | Minor | (8.8, -7.2; 0.00) | (8.8, -6.2; 0.00) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/pines-126_overview.png) / [detail](cases/pines-126_detail.png) |
| [pines-127](#pines-127) | A | Minor | (80.8, 5.8; 6.34) | (80.8, 6.8; 6.20) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/pines-127_overview.png) / [detail](cases/pines-127_detail.png) |
| [pines-128](#pines-128) | A | Minor | (45.8, 114.2; 9.12) | (44.8, 114.2; 9.06) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/pines-128_overview.png) / [detail](cases/pines-128_detail.png) |
| [pines-129](#pines-129) | A | Minor | (-94.2, -112.2; 6.29) | (-94.2, -111.2; 5.90) | 2.0 m | 0.7 m | 1.0 m | +1.3 m | 1 | [overview](cases/pines-129_overview.png) / [detail](cases/pines-129_detail.png) |
| [pines-130](#pines-130) | A | Minor | (95.8, 44.8; 4.00) | (95.8, 51.2; 4.00) | 7.5 m | 6.2 m | 6.5 m | +1.3 m | 12 | [overview](cases/pines-130_overview.png) / [detail](cases/pines-130_detail.png) |
| [pines-131](#pines-131) | A | Minor | (81.8, -74.2; 7.00) | (81.8, -67.8; 7.00) | 7.5 m | 6.2 m | 6.5 m | +1.3 m | 12 | [overview](cases/pines-131_overview.png) / [detail](cases/pines-131_detail.png) |

## Cases

### pines-001

**Class A** · **Priority:** High · **server extra vs client walk:** +8.7 m · **missing cells:** 4

- **Map:** `pines`
- **Origin A:** x=-47.250, z=104.250, y=1.296
- **Destination B:** x=-47.250, z=105.250, y=1.451
- **Server route:** 19 waypoints, 9.41 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -47.5..-45.5 in x and 104.0..105.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-001 overview](cases/pines-001_overview.png)

![pines-001 detail](cases/pines-001_detail.png)

Evidence data: [`cases/pines-001.json`](cases/pines-001.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-002

**Class A** · **Priority:** High · **server extra vs client walk:** +7.7 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=38.250, z=23.250, y=2.000
- **Destination B:** x=37.750, z=23.750, y=2.000
- **Server route:** 16 waypoints, 8.12 m, versus 0.71 m straight-line and 0.45 m actual client walk.
- **Client direct walk:** succeeded in 7 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 38.0..38.5 in x and 23.5..24.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-002 overview](cases/pines-002_overview.png)

![pines-002 detail](cases/pines-002_detail.png)

Evidence data: [`cases/pines-002.json`](cases/pines-002.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-003

**Class A** · **Priority:** High · **server extra vs client walk:** +6.1 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-105.750, z=-77.250, y=3.379
- **Destination B:** x=-104.750, z=-76.750, y=3.331
- **Server route:** 14 waypoints, 6.91 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -105.5..-105.0 in x and -78.0..-77.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-003 overview](cases/pines-003_overview.png)

![pines-003 detail](cases/pines-003_detail.png)

Evidence data: [`cases/pines-003.json`](cases/pines-003.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-004

**Class A** · **Priority:** High · **server extra vs client walk:** +6.0 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-121.750, z=-91.250, y=6.234
- **Destination B:** x=-120.750, z=-90.750, y=5.924
- **Server route:** 14 waypoints, 6.91 m, versus 1.12 m straight-line and 0.90 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.27 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -121.5..-121.0 in x and -91.0..-90.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-004 overview](cases/pines-004_overview.png)

![pines-004 detail](cases/pines-004_detail.png)

Evidence data: [`cases/pines-004.json`](cases/pines-004.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-005

**Class A** · **Priority:** High · **server extra vs client walk:** +5.7 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-74.250, z=-5.250, y=2.568
- **Destination B:** x=-73.250, z=-5.250, y=2.761
- **Server route:** 13 waypoints, 6.41 m, versus 1.00 m straight-line and 0.72 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -74.0..-73.5 in x and -5.5..-5.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-005 overview](cases/pines-005_overview.png)

![pines-005 detail](cases/pines-005_detail.png)

Evidence data: [`cases/pines-005.json`](cases/pines-005.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-006

**Class A** · **Priority:** High · **server extra vs client walk:** +5.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=63.250, z=65.750, y=6.432
- **Destination B:** x=62.750, z=66.750, y=6.609
- **Server route:** 14 waypoints, 6.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 63.0..64.0 in x and 66.0..66.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-006 overview](cases/pines-006_overview.png)

![pines-006 detail](cases/pines-006_detail.png)

Evidence data: [`cases/pines-006.json`](cases/pines-006.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-007

**Class A** · **Priority:** Medium · **server extra vs client walk:** +4.4 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=13.750, z=70.250, y=0.002
- **Destination B:** x=13.250, z=71.750, y=0.003
- **Server route:** 12 waypoints, 5.71 m, versus 1.58 m straight-line and 1.28 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 13.0..13.5 in x and 70.5..71.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-007 overview](cases/pines-007_overview.png)

![pines-007 detail](cases/pines-007_detail.png)

Evidence data: [`cases/pines-007.json`](cases/pines-007.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-008

**Class A** · **Priority:** Medium · **server extra vs client walk:** +4.3 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-48.250, z=117.250, y=7.049
- **Destination B:** x=-48.750, z=118.750, y=7.848
- **Server route:** 12 waypoints, 5.71 m, versus 1.58 m straight-line and 1.45 m actual client walk.
- **Client direct walk:** succeeded in 45 physics frames; endpoint distance 0.34 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -49.0..-48.5 in x and 117.5..118.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-008 overview](cases/pines-008_overview.png)

![pines-008 detail](cases/pines-008_detail.png)

Evidence data: [`cases/pines-008.json`](cases/pines-008.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-009

**Class A** · **Priority:** Medium · **server extra vs client walk:** +4.0 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=108.750, z=-65.750, y=7.271
- **Destination B:** x=110.250, z=-66.250, y=7.860
- **Server route:** 11 waypoints, 5.41 m, versus 1.58 m straight-line and 1.39 m actual client walk.
- **Client direct walk:** succeeded in 25 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 109.0..110.0 in x and -66.5..-66.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-009 overview](cases/pines-009_overview.png)

![pines-009 detail](cases/pines-009_detail.png)

Evidence data: [`cases/pines-009.json`](cases/pines-009.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-010

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.9 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-105.250, z=37.250, y=0.917
- **Destination B:** x=-106.750, z=37.750, y=1.454
- **Server route:** 12 waypoints, 5.71 m, versus 1.58 m straight-line and 1.83 m actual client walk.
- **Client direct walk:** succeeded in 97 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -106.5..-105.5 in x and 37.0..37.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-010 overview](cases/pines-010_overview.png)

![pines-010 detail](cases/pines-010_detail.png)

Evidence data: [`cases/pines-010.json`](cases/pines-010.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-011

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.8 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=37.750, z=36.750, y=1.624
- **Destination B:** x=36.750, z=37.750, y=1.335
- **Server route:** 11 waypoints, 5.00 m, versus 1.41 m straight-line and 1.18 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 36.5..38.0 in x and 37.0..37.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-011 overview](cases/pines-011_overview.png)

![pines-011 detail](cases/pines-011_detail.png)

Evidence data: [`cases/pines-011.json`](cases/pines-011.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-012

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.4 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=52.250, z=72.250, y=5.804
- **Destination B:** x=52.750, z=73.750, y=5.664
- **Server route:** 11 waypoints, 5.00 m, versus 1.58 m straight-line and 1.55 m actual client walk.
- **Client direct walk:** succeeded in 726 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 52.0..52.5 in x and 72.5..73.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-012 overview](cases/pines-012_overview.png)

![pines-012 detail](cases/pines-012_detail.png)

Evidence data: [`cases/pines-012.json`](cases/pines-012.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-013

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.3 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-5.250, z=-47.750, y=0.000
- **Destination B:** x=-5.250, z=-46.250, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 1.50 m straight-line and 1.21 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -5.5..-5.0 in x and -47.5..-46.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-013 overview](cases/pines-013_overview.png)

![pines-013 detail](cases/pines-013_detail.png)

Evidence data: [`cases/pines-013.json`](cases/pines-013.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-014

**Class A** · **Priority:** Medium · **server extra vs client walk:** +3.2 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-70.250, z=62.750, y=5.124
- **Destination B:** x=-68.250, z=63.250, y=6.135
- **Server route:** 11 waypoints, 5.21 m, versus 2.06 m straight-line and 1.97 m actual client walk.
- **Client direct walk:** succeeded in 51 physics frames; endpoint distance 0.33 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -70.0..-68.5 in x and 62.5..63.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-014 overview](cases/pines-014_overview.png)

![pines-014 detail](cases/pines-014_detail.png)

Evidence data: [`cases/pines-014.json`](cases/pines-014.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-015

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.9 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-78.250, z=104.250, y=4.390
- **Destination B:** x=-79.750, z=105.750, y=4.567
- **Server route:** 10 waypoints, 4.71 m, versus 2.12 m straight-line and 1.83 m actual client walk.
- **Client direct walk:** succeeded in 30 physics frames; endpoint distance 0.30 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -80.0..-78.5 in x and 104.5..105.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-015 overview](cases/pines-015_overview.png)

![pines-015 detail](cases/pines-015_detail.png)

Evidence data: [`cases/pines-015.json`](cases/pines-015.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-016

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=31.250, z=-81.250, y=4.156
- **Destination B:** x=29.750, z=-79.750, y=4.190
- **Server route:** 10 waypoints, 4.71 m, versus 2.12 m straight-line and 1.89 m actual client walk.
- **Client direct walk:** succeeded in 168 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 30.0..31.0 in x and -81.5..-80.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-016 overview](cases/pines-016_overview.png)

![pines-016 detail](cases/pines-016_detail.png)

Evidence data: [`cases/pines-016.json`](cases/pines-016.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-017

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 4

- **Map:** `pines`
- **Origin A:** x=10.750, z=1.250, y=0.000
- **Destination B:** x=9.750, z=3.750, y=0.000
- **Server route:** 11 waypoints, 5.21 m, versus 2.69 m straight-line and 2.41 m actual client walk.
- **Client direct walk:** succeeded in 38 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 9.5..10.5 in x and 1.5..3.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-017 overview](cases/pines-017_overview.png)

![pines-017 detail](cases/pines-017_detail.png)

Evidence data: [`cases/pines-017.json`](cases/pines-017.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-018

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 4

- **Map:** `pines`
- **Origin A:** x=-112.250, z=97.250, y=3.444
- **Destination B:** x=-110.750, z=98.750, y=3.164
- **Server route:** 10 waypoints, 4.71 m, versus 2.12 m straight-line and 1.92 m actual client walk.
- **Client direct walk:** succeeded in 48 physics frames; endpoint distance 0.27 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -112.5..-110.5 in x and 97.5..98.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-018 overview](cases/pines-018_overview.png)

![pines-018 detail](cases/pines-018_detail.png)

Evidence data: [`cases/pines-018.json`](cases/pines-018.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-019

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 4

- **Map:** `pines`
- **Origin A:** x=120.250, z=100.250, y=9.584
- **Destination B:** x=118.250, z=101.750, y=9.167
- **Server route:** 11 waypoints, 5.21 m, versus 2.50 m straight-line and 2.44 m actual client walk.
- **Client direct walk:** succeeded in 144 physics frames; endpoint distance 0.28 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 118.5..120.0 in x and 100.0..101.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-019 overview](cases/pines-019_overview.png)

![pines-019 detail](cases/pines-019_detail.png)

Evidence data: [`cases/pines-019.json`](cases/pines-019.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-020

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 13

- **Map:** `pines`
- **Origin A:** x=-86.750, z=-80.750, y=4.000
- **Destination B:** x=-87.250, z=-73.750, y=3.991
- **Server route:** 20 waypoints, 9.50 m, versus 7.02 m straight-line and 6.75 m actual client walk.
- **Client direct walk:** succeeded in 106 physics frames; endpoint distance 0.27 m; track touched 11 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 13. The cluster spans -87.5..-87.0 in x and -80.5..-74.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-020 overview](cases/pines-020_overview.png)

![pines-020 detail](cases/pines-020_detail.png)

Evidence data: [`cases/pines-020.json`](cases/pines-020.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-021

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.8 m · **missing cells:** 13

- **Map:** `pines`
- **Origin A:** x=-107.750, z=-66.750, y=3.000
- **Destination B:** x=-108.250, z=-59.750, y=3.000
- **Server route:** 20 waypoints, 9.50 m, versus 7.02 m straight-line and 6.75 m actual client walk.
- **Client direct walk:** succeeded in 106 physics frames; endpoint distance 0.27 m; track touched 11 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 13. The cluster spans -108.5..-108.0 in x and -66.5..-60.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-021 overview](cases/pines-021_overview.png)

![pines-021 detail](cases/pines-021_detail.png)

Evidence data: [`cases/pines-021.json`](cases/pines-021.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-022

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-10.250, z=-93.750, y=3.696
- **Destination B:** x=-10.750, z=-92.250, y=3.813
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -11.0..-10.5 in x and -93.5..-92.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-022 overview](cases/pines-022_overview.png)

![pines-022 detail](cases/pines-022_detail.png)

Evidence data: [`cases/pines-022.json`](cases/pines-022.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-023

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=56.250, z=-12.750, y=0.732
- **Destination B:** x=55.750, z=-11.250, y=0.759
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 55.5..56.0 in x and -12.5..-11.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-023 overview](cases/pines-023_overview.png)

![pines-023 detail](cases/pines-023_detail.png)

Evidence data: [`cases/pines-023.json`](cases/pines-023.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-024

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=45.750, z=14.250, y=0.000
- **Destination B:** x=45.250, z=15.750, y=0.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 45.0..45.5 in x and 14.5..15.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-024 overview](cases/pines-024_overview.png)

![pines-024 detail](cases/pines-024_detail.png)

Evidence data: [`cases/pines-024.json`](cases/pines-024.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-025

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=45.750, z=-9.250, y=0.000
- **Destination B:** x=45.250, z=-7.750, y=0.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 45.0..45.5 in x and -9.0..-8.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-025 overview](cases/pines-025_overview.png)

![pines-025 detail](cases/pines-025_detail.png)

Evidence data: [`cases/pines-025.json`](cases/pines-025.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-026

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=34.750, z=45.250, y=0.000
- **Destination B:** x=34.250, z=46.750, y=0.000
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 34.0..34.5 in x and 45.5..46.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-026 overview](cases/pines-026_overview.png)

![pines-026 detail](cases/pines-026_detail.png)

Evidence data: [`cases/pines-026.json`](cases/pines-026.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-027

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-95.250, z=51.250, y=2.950
- **Destination B:** x=-96.750, z=51.750, y=2.929
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -96.5..-95.5 in x and 51.0..51.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-027 overview](cases/pines-027_overview.png)

![pines-027 detail](cases/pines-027_detail.png)

Evidence data: [`cases/pines-027.json`](cases/pines-027.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-028

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-19.250, z=-100.750, y=4.697
- **Destination B:** x=-20.750, z=-100.250, y=4.606
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -20.5..-19.5 in x and -101.0..-100.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-028 overview](cases/pines-028_overview.png)

![pines-028 detail](cases/pines-028_detail.png)

Evidence data: [`cases/pines-028.json`](cases/pines-028.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-029

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=101.250, z=-50.750, y=5.561
- **Destination B:** x=99.750, z=-50.250, y=5.633
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 100.0..101.0 in x and -51.0..-50.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-029 overview](cases/pines-029_overview.png)

![pines-029 detail](cases/pines-029_detail.png)

Evidence data: [`cases/pines-029.json`](cases/pines-029.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-030

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-80.750, z=71.750, y=5.176
- **Destination B:** x=-81.250, z=73.250, y=5.366
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -81.5..-81.0 in x and 72.0..73.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-030 overview](cases/pines-030_overview.png)

![pines-030 detail](cases/pines-030_detail.png)

Evidence data: [`cases/pines-030.json`](cases/pines-030.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-031

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-97.250, z=16.250, y=0.260
- **Destination B:** x=-97.750, z=17.750, y=0.460
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -98.0..-97.5 in x and 16.5..17.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-031 overview](cases/pines-031_overview.png)

![pines-031 detail](cases/pines-031_detail.png)

Evidence data: [`cases/pines-031.json`](cases/pines-031.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-032

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-86.750, z=50.250, y=3.000
- **Destination B:** x=-87.250, z=52.250, y=3.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -87.5..-87.0 in x and 50.5..52.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-032 overview](cases/pines-032_overview.png)

![pines-032 detail](cases/pines-032_detail.png)

Evidence data: [`cases/pines-032.json`](cases/pines-032.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-033

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=48.750, z=67.750, y=5.604
- **Destination B:** x=48.250, z=69.250, y=5.335
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 48.0..48.5 in x and 68.0..69.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-033 overview](cases/pines-033_overview.png)

![pines-033 detail](cases/pines-033_detail.png)

Evidence data: [`cases/pines-033.json`](cases/pines-033.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-034

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=102.250, z=-56.750, y=5.785
- **Destination B:** x=103.750, z=-57.250, y=5.808
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 102.5..103.5 in x and -57.5..-57.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-034 overview](cases/pines-034_overview.png)

![pines-034 detail](cases/pines-034_detail.png)

Evidence data: [`cases/pines-034.json`](cases/pines-034.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-035

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-72.250, z=-73.250, y=3.989
- **Destination B:** x=-72.750, z=-71.750, y=4.007
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -73.0..-72.5 in x and -73.0..-72.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-035 overview](cases/pines-035_overview.png)

![pines-035 detail](cases/pines-035_detail.png)

Evidence data: [`cases/pines-035.json`](cases/pines-035.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-036

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-63.250, z=79.250, y=3.380
- **Destination B:** x=-63.750, z=80.750, y=3.039
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.33 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -64.0..-63.5 in x and 79.5..80.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-036 overview](cases/pines-036_overview.png)

![pines-036 detail](cases/pines-036_detail.png)

Evidence data: [`cases/pines-036.json`](cases/pines-036.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-037

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 4

- **Map:** `pines`
- **Origin A:** x=-22.250, z=30.750, y=0.000
- **Destination B:** x=-22.750, z=33.250, y=0.000
- **Server route:** 11 waypoints, 5.00 m, versus 2.55 m straight-line and 2.29 m actual client walk.
- **Client direct walk:** succeeded in 36 physics frames; endpoint distance 0.26 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -23.0..-22.5 in x and 31.0..33.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-037 overview](cases/pines-037_overview.png)

![pines-037 detail](cases/pines-037_detail.png)

Evidence data: [`cases/pines-037.json`](cases/pines-037.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-038

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=78.750, z=-51.250, y=3.105
- **Destination B:** x=79.250, z=-49.250, y=2.901
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.80 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.27 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 78.5..79.0 in x and -51.0..-49.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-038 overview](cases/pines-038_overview.png)

![pines-038 detail](cases/pines-038_detail.png)

Evidence data: [`cases/pines-038.json`](cases/pines-038.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-039

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=40.750, z=4.250, y=0.000
- **Destination B:** x=38.750, z=4.750, y=0.000
- **Server route:** 10 waypoints, 4.50 m, versus 2.06 m straight-line and 1.80 m actual client walk.
- **Client direct walk:** succeeded in 29 physics frames; endpoint distance 0.29 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 39.0..40.5 in x and 4.0..4.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-039 overview](cases/pines-039_overview.png)

![pines-039 detail](cases/pines-039_detail.png)

Evidence data: [`cases/pines-039.json`](cases/pines-039.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-040

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=66.250, z=-14.750, y=2.687
- **Destination B:** x=64.750, z=-14.250, y=2.352
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.31 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 65.0..66.0 in x and -15.0..-14.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-040 overview](cases/pines-040_overview.png)

![pines-040 detail](cases/pines-040_detail.png)

Evidence data: [`cases/pines-040.json`](cases/pines-040.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-041

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-106.750, z=-28.250, y=0.458
- **Destination B:** x=-108.250, z=-27.750, y=0.365
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.32 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -108.0..-107.0 in x and -28.5..-28.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-041 overview](cases/pines-041_overview.png)

![pines-041 detail](cases/pines-041_detail.png)

Evidence data: [`cases/pines-041.json`](cases/pines-041.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-042

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 39

- **Map:** `pines`
- **Origin A:** x=-0.250, z=28.250, y=0.279
- **Destination B:** x=-20.250, z=28.750, y=0.000
- **Server route:** 46 waypoints, 22.50 m, versus 20.01 m straight-line and 19.82 m actual client walk.
- **Client direct walk:** succeeded in 311 physics frames; endpoint distance 0.31 m; track touched 32 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 39. The cluster spans -20.0..-0.5 in x and 28.0..28.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-042 overview](cases/pines-042_overview.png)

![pines-042 detail](cases/pines-042_detail.png)

Evidence data: [`cases/pines-042.json`](cases/pines-042.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-043

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=109.250, z=63.250, y=4.446
- **Destination B:** x=108.750, z=64.750, y=4.356
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.32 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 108.5..109.0 in x and 63.5..64.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-043 overview](cases/pines-043_overview.png)

![pines-043 detail](cases/pines-043_detail.png)

Evidence data: [`cases/pines-043.json`](cases/pines-043.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-044

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 21

- **Map:** `pines`
- **Origin A:** x=-35.250, z=9.250, y=0.000
- **Destination B:** x=-35.750, z=20.250, y=0.000
- **Server route:** 28 waypoints, 13.50 m, versus 11.01 m straight-line and 10.83 m actual client walk.
- **Client direct walk:** succeeded in 170 physics frames; endpoint distance 0.27 m; track touched 17 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 21. The cluster spans -36.0..-35.5 in x and 9.5..20.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-044 overview](cases/pines-044_overview.png)

![pines-044 detail](cases/pines-044_detail.png)

Evidence data: [`cases/pines-044.json`](cases/pines-044.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-045

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-48.250, z=103.250, y=1.043
- **Destination B:** x=-47.250, z=103.750, y=1.240
- **Server route:** 8 waypoints, 3.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -48.0..-47.5 in x and 103.0..103.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-045 overview](cases/pines-045_overview.png)

![pines-045 detail](cases/pines-045_detail.png)

Evidence data: [`cases/pines-045.json`](cases/pines-045.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-046

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-119.750, z=-81.250, y=7.092
- **Destination B:** x=-121.250, z=-80.750, y=7.586
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.33 m actual client walk.
- **Client direct walk:** succeeded in 22 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -121.0..-120.0 in x and -81.5..-81.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-046 overview](cases/pines-046_overview.png)

![pines-046 detail](cases/pines-046_detail.png)

Evidence data: [`cases/pines-046.json`](cases/pines-046.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-047

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=119.750, z=-121.750, y=12.128
- **Destination B:** x=119.250, z=-120.250, y=11.653
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.34 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 119.0..119.5 in x and -121.5..-120.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-047 overview](cases/pines-047_overview.png)

![pines-047 detail](cases/pines-047_detail.png)

Evidence data: [`cases/pines-047.json`](cases/pines-047.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-048

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=55.250, z=27.250, y=0.535
- **Destination B:** x=53.750, z=27.750, y=0.281
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.34 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.26 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 54.0..55.0 in x and 27.0..27.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-048 overview](cases/pines-048_overview.png)

![pines-048 detail](cases/pines-048_detail.png)

Evidence data: [`cases/pines-048.json`](cases/pines-048.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-049

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-51.250, z=-122.250, y=8.842
- **Destination B:** x=-51.750, z=-120.750, y=8.315
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.34 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.33 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -52.0..-51.5 in x and -122.0..-121.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-049 overview](cases/pines-049_overview.png)

![pines-049 detail](cases/pines-049_detail.png)

Evidence data: [`cases/pines-049.json`](cases/pines-049.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-050

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-87.750, z=-42.250, y=2.465
- **Destination B:** x=-88.250, z=-41.250, y=2.288
- **Server route:** 8 waypoints, 3.50 m, versus 1.12 m straight-line and 0.87 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.27 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -88.0..-87.5 in x and -42.0..-41.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-050 overview](cases/pines-050_overview.png)

![pines-050 detail](cases/pines-050_detail.png)

Evidence data: [`cases/pines-050.json`](cases/pines-050.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-051

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=64.750, z=-121.750, y=11.303
- **Destination B:** x=64.250, z=-120.250, y=10.719
- **Server route:** 9 waypoints, 4.00 m, versus 1.58 m straight-line and 1.38 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 64.0..64.5 in x and -121.5..-120.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-051 overview](cases/pines-051_overview.png)

![pines-051 detail](cases/pines-051_detail.png)

Evidence data: [`cases/pines-051.json`](cases/pines-051.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-052

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 4

- **Map:** `pines`
- **Origin A:** x=-113.250, z=24.750, y=3.262
- **Destination B:** x=-115.750, z=25.250, y=4.158
- **Server route:** 11 waypoints, 5.00 m, versus 2.55 m straight-line and 2.42 m actual client walk.
- **Client direct walk:** succeeded in 52 physics frames; endpoint distance 0.31 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans -115.5..-113.5 in x and 24.5..25.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-052 overview](cases/pines-052_overview.png)

![pines-052 detail](cases/pines-052_detail.png)

Evidence data: [`cases/pines-052.json`](cases/pines-052.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-053

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-61.250, z=-109.250, y=4.549
- **Destination B:** x=-61.750, z=-108.750, y=4.426
- **Server route:** 7 waypoints, 3.00 m, versus 0.71 m straight-line and 0.42 m actual client walk.
- **Client direct walk:** succeeded in 6 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -61.5..-61.0 in x and -109.0..-108.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-053 overview](cases/pines-053_overview.png)

![pines-053 detail](cases/pines-053_detail.png)

Evidence data: [`cases/pines-053.json`](cases/pines-053.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-054

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=19.250, z=106.750, y=1.790
- **Destination B:** x=17.750, z=107.750, y=2.259
- **Server route:** 9 waypoints, 4.21 m, versus 1.80 m straight-line and 1.64 m actual client walk.
- **Client direct walk:** succeeded in 64 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 18.0..19.0 in x and 106.5..107.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-054 overview](cases/pines-054_overview.png)

![pines-054 detail](cases/pines-054_detail.png)

Evidence data: [`cases/pines-054.json`](cases/pines-054.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-055

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-65.750, z=25.750, y=0.365
- **Destination B:** x=-66.750, z=26.750, y=0.532
- **Server route:** 8 waypoints, 3.71 m, versus 1.41 m straight-line and 1.15 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -66.5..-66.0 in x and 26.0..26.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-055 overview](cases/pines-055_overview.png)

![pines-055 detail](cases/pines-055_detail.png)

Evidence data: [`cases/pines-055.json`](cases/pines-055.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-056

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.6 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=19.750, z=107.750, y=2.210
- **Destination B:** x=19.250, z=108.250, y=2.450
- **Server route:** 7 waypoints, 3.00 m, versus 0.71 m straight-line and 0.44 m actual client walk.
- **Client direct walk:** succeeded in 9 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 19.5..20.0 in x and 108.0..108.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-056 overview](cases/pines-056_overview.png)

![pines-056 detail](cases/pines-056_detail.png)

Evidence data: [`cases/pines-056.json`](cases/pines-056.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-057

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.5 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-79.750, z=110.250, y=5.790
- **Destination B:** x=-78.750, z=109.250, y=5.422
- **Server route:** 8 waypoints, 3.71 m, versus 1.41 m straight-line and 1.17 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -79.5..-79.0 in x and 109.5..110.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-057 overview](cases/pines-057_overview.png)

![pines-057 detail](cases/pines-057_detail.png)

Evidence data: [`cases/pines-057.json`](cases/pines-057.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-058

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.5 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=35.250, z=59.250, y=1.924
- **Destination B:** x=34.250, z=60.250, y=2.082
- **Server route:** 8 waypoints, 3.71 m, versus 1.41 m straight-line and 1.17 m actual client walk.
- **Client direct walk:** succeeded in 99 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 34.5..35.0 in x and 59.5..60.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-058 overview](cases/pines-058_overview.png)

![pines-058 detail](cases/pines-058_detail.png)

Evidence data: [`cases/pines-058.json`](cases/pines-058.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-059

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.4 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=75.750, z=-21.250, y=3.326
- **Destination B:** x=74.250, z=-20.750, y=3.282
- **Server route:** 8 waypoints, 3.71 m, versus 1.58 m straight-line and 1.31 m actual client walk.
- **Client direct walk:** succeeded in 126 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 74.5..75.5 in x and -21.5..-21.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-059 overview](cases/pines-059_overview.png)

![pines-059 detail](cases/pines-059_detail.png)

Evidence data: [`cases/pines-059.json`](cases/pines-059.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-060

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 5

- **Map:** `pines`
- **Origin A:** x=26.750, z=36.250, y=1.892
- **Destination B:** x=26.250, z=39.250, y=0.270
- **Server route:** 12 waypoints, 5.50 m, versus 3.04 m straight-line and 3.17 m actual client walk.
- **Client direct walk:** succeeded in 37 physics frames; endpoint distance 0.28 m; track touched 4 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 5. The cluster spans 26.0..26.5 in x and 36.5..39.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-060 overview](cases/pines-060_overview.png)

![pines-060 detail](cases/pines-060_detail.png)

Evidence data: [`cases/pines-060.json`](cases/pines-060.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-061

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-32.250, z=-98.750, y=2.359
- **Destination B:** x=-31.250, z=-98.750, y=2.593
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.33 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -32.0..-31.5 in x and -99.0..-98.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-061 overview](cases/pines-061_overview.png)

![pines-061 detail](cases/pines-061_detail.png)

Evidence data: [`cases/pines-061.json`](cases/pines-061.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-062

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-34.750, z=63.250, y=3.039
- **Destination B:** x=-35.750, z=63.250, y=2.908
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -35.5..-35.0 in x and 63.0..63.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-062 overview](cases/pines-062_overview.png)

![pines-062 detail](cases/pines-062_detail.png)

Evidence data: [`cases/pines-062.json`](cases/pines-062.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-063

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=69.250, z=-58.750, y=2.874
- **Destination B:** x=70.250, z=-58.750, y=2.933
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 69.5..70.0 in x and -59.0..-58.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-063 overview](cases/pines-063_overview.png)

![pines-063 detail](cases/pines-063_detail.png)

Evidence data: [`cases/pines-063.json`](cases/pines-063.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-064

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=33.750, z=22.750, y=2.000
- **Destination B:** x=34.750, z=22.750, y=2.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 34.0..34.5 in x and 22.5..23.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-064 overview](cases/pines-064_overview.png)

![pines-064 detail](cases/pines-064_detail.png)

Evidence data: [`cases/pines-064.json`](cases/pines-064.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-065

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=45.250, z=10.750, y=0.000
- **Destination B:** x=45.250, z=11.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 45.0..45.5 in x and 11.0..11.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-065 overview](cases/pines-065_overview.png)

![pines-065 detail](cases/pines-065_detail.png)

Evidence data: [`cases/pines-065.json`](cases/pines-065.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-066

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=9.250, z=25.750, y=0.000
- **Destination B:** x=8.250, z=25.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 8.5..9.0 in x and 25.5..26.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-066 overview](cases/pines-066_overview.png)

![pines-066 detail](cases/pines-066_detail.png)

Evidence data: [`cases/pines-066.json`](cases/pines-066.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-067

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-47.250, z=24.250, y=0.000
- **Destination B:** x=-47.250, z=25.250, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -47.5..-47.0 in x and 24.5..25.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-067 overview](cases/pines-067_overview.png)

![pines-067 detail](cases/pines-067_detail.png)

Evidence data: [`cases/pines-067.json`](cases/pines-067.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-068

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=63.750, z=-46.750, y=2.107
- **Destination B:** x=63.750, z=-45.750, y=2.024
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 63.5..64.0 in x and -46.5..-46.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-068 overview](cases/pines-068_overview.png)

![pines-068 detail](cases/pines-068_detail.png)

Evidence data: [`cases/pines-068.json`](cases/pines-068.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-069

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=73.750, z=31.750, y=4.271
- **Destination B:** x=74.750, z=31.750, y=4.203
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 74.0..74.5 in x and 31.5..32.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-069 overview](cases/pines-069_overview.png)

![pines-069 detail](cases/pines-069_detail.png)

Evidence data: [`cases/pines-069.json`](cases/pines-069.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-070

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-64.250, z=54.250, y=5.896
- **Destination B:** x=-65.250, z=54.250, y=5.922
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -65.0..-64.5 in x and 54.0..54.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-070 overview](cases/pines-070_overview.png)

![pines-070 detail](cases/pines-070_detail.png)

Evidence data: [`cases/pines-070.json`](cases/pines-070.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-071

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-42.750, z=-90.750, y=1.401
- **Destination B:** x=-42.750, z=-89.750, y=1.555
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -43.0..-42.5 in x and -90.5..-90.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-071 overview](cases/pines-071_overview.png)

![pines-071 detail](cases/pines-071_detail.png)

Evidence data: [`cases/pines-071.json`](cases/pines-071.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-072

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-10.250, z=-93.750, y=3.696
- **Destination B:** x=-9.250, z=-93.750, y=3.503
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -10.0..-9.5 in x and -94.0..-93.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-072 overview](cases/pines-072_overview.png)

![pines-072 detail](cases/pines-072_detail.png)

Evidence data: [`cases/pines-072.json`](cases/pines-072.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-073

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=55.750, z=79.750, y=5.023
- **Destination B:** x=55.750, z=80.750, y=4.827
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.71 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 55.5..56.0 in x and 80.0..80.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-073 overview](cases/pines-073_overview.png)

![pines-073 detail](cases/pines-073_detail.png)

Evidence data: [`cases/pines-073.json`](cases/pines-073.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-074

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-72.250, z=114.250, y=7.062
- **Destination B:** x=-73.250, z=114.250, y=7.117
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.71 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -73.0..-72.5 in x and 114.0..114.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-074 overview](cases/pines-074_overview.png)

![pines-074 detail](cases/pines-074_detail.png)

Evidence data: [`cases/pines-074.json`](cases/pines-074.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-075

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=35.250, z=-64.250, y=6.423
- **Destination B:** x=35.250, z=-63.250, y=6.193
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.71 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 35.0..35.5 in x and -64.0..-63.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-075 overview](cases/pines-075_overview.png)

![pines-075 detail](cases/pines-075_detail.png)

Evidence data: [`cases/pines-075.json`](cases/pines-075.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-076

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=94.750, z=33.250, y=2.360
- **Destination B:** x=94.750, z=34.250, y=2.716
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.73 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.33 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 94.5..95.0 in x and 33.5..34.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-076 overview](cases/pines-076_overview.png)

![pines-076 detail](cases/pines-076_detail.png)

Evidence data: [`cases/pines-076.json`](cases/pines-076.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-077

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-67.250, z=-12.750, y=1.286
- **Destination B:** x=-66.250, z=-12.750, y=1.295
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.74 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.27 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -67.0..-66.5 in x and -13.0..-12.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-077 overview](cases/pines-077_overview.png)

![pines-077 detail](cases/pines-077_detail.png)

Evidence data: [`cases/pines-077.json`](cases/pines-077.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-078

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.3 m · **missing cells:** 12

- **Map:** `pines`
- **Origin A:** x=25.750, z=84.750, y=2.000
- **Destination B:** x=25.750, z=91.250, y=2.000
- **Server route:** 18 waypoints, 8.50 m, versus 6.50 m straight-line and 6.24 m actual client walk.
- **Client direct walk:** succeeded in 98 physics frames; endpoint distance 0.26 m; track touched 12 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 12. The cluster spans 25.5..26.0 in x and 85.0..91.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-078 overview](cases/pines-078_overview.png)

![pines-078 detail](cases/pines-078_detail.png)

Evidence data: [`cases/pines-078.json`](cases/pines-078.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-079

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.2 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-11.750, z=58.750, y=1.585
- **Destination B:** x=-11.750, z=59.750, y=1.959
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.76 m actual client walk.
- **Client direct walk:** succeeded in 16 physics frames; endpoint distance 0.32 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -12.0..-11.5 in x and 59.0..59.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-079 overview](cases/pines-079_overview.png)

![pines-079 detail](cases/pines-079_detail.png)

Evidence data: [`cases/pines-079.json`](cases/pines-079.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-080

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.2 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=52.250, z=118.750, y=11.020
- **Destination B:** x=52.250, z=119.750, y=11.397
- **Server route:** 7 waypoints, 3.00 m, versus 1.00 m straight-line and 0.76 m actual client walk.
- **Client direct walk:** succeeded in 14 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 52.0..52.5 in x and 119.0..119.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-080 overview](cases/pines-080_overview.png)

![pines-080 detail](cases/pines-080_detail.png)

Evidence data: [`cases/pines-080.json`](cases/pines-080.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-081

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.2 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-120.250, z=81.750, y=7.049
- **Destination B:** x=-118.750, z=82.250, y=6.254
- **Server route:** 8 waypoints, 3.71 m, versus 1.58 m straight-line and 1.48 m actual client walk.
- **Client direct walk:** succeeded in 40 physics frames; endpoint distance 0.34 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -120.0..-119.0 in x and 81.5..82.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-081 overview](cases/pines-081_overview.png)

![pines-081 detail](cases/pines-081_detail.png)

Evidence data: [`cases/pines-081.json`](cases/pines-081.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-082

**Class A** · **Priority:** Medium · **server extra vs client walk:** +2.2 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-67.750, z=-11.750, y=1.674
- **Destination B:** x=-67.750, z=-10.250, y=2.347
- **Server route:** 8 waypoints, 3.50 m, versus 1.50 m straight-line and 1.33 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -68.0..-67.5 in x and -11.5..-10.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-082 overview](cases/pines-082_overview.png)

![pines-082 detail](cases/pines-082_detail.png)

Evidence data: [`cases/pines-082.json`](cases/pines-082.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-083

**Class A** · **Priority:** Minor · **server extra vs client walk:** +2.0 m · **missing cells:** 4

- **Map:** `pines`
- **Origin A:** x=0.250, z=13.250, y=0.000
- **Destination B:** x=2.750, z=13.250, y=0.000
- **Server route:** 9 waypoints, 4.21 m, versus 2.50 m straight-line and 2.23 m actual client walk.
- **Client direct walk:** succeeded in 38 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 4. The cluster spans 0.5..2.5 in x and 12.5..13.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-083 overview](cases/pines-083_overview.png)

![pines-083 detail](cases/pines-083_detail.png)

Evidence data: [`cases/pines-083.json`](cases/pines-083.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-084

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 6

- **Map:** `pines`
- **Origin A:** x=-39.250, z=17.250, y=0.026
- **Destination B:** x=-38.250, z=20.250, y=0.000
- **Server route:** 10 waypoints, 4.71 m, versus 3.16 m straight-line and 2.87 m actual client walk.
- **Client direct walk:** succeeded in 45 physics frames; endpoint distance 0.30 m; track touched 5 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 6. The cluster spans -39.0..-38.5 in x and 17.0..20.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-084 overview](cases/pines-084_overview.png)

![pines-084 detail](cases/pines-084_detail.png)

Evidence data: [`cases/pines-084.json`](cases/pines-084.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-085

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-77.750, z=-8.250, y=1.394
- **Destination B:** x=-79.750, z=-8.250, y=0.713
- **Server route:** 8 waypoints, 3.71 m, versus 2.00 m straight-line and 1.88 m actual client walk.
- **Client direct walk:** succeeded in 61 physics frames; endpoint distance 0.33 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -79.5..-78.0 in x and -9.0..-8.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-085 overview](cases/pines-085_overview.png)

![pines-085 detail](cases/pines-085_detail.png)

Evidence data: [`cases/pines-085.json`](cases/pines-085.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-086

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 12

- **Map:** `pines`
- **Origin A:** x=-100.750, z=-11.750, y=-0.029
- **Destination B:** x=-100.250, z=-5.750, y=0.000
- **Server route:** 16 waypoints, 7.50 m, versus 6.02 m straight-line and 5.73 m actual client walk.
- **Client direct walk:** succeeded in 90 physics frames; endpoint distance 0.29 m; track touched 9 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 12. The cluster spans -100.5..-100.0 in x and -12.0..-6.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-086 overview](cases/pines-086_overview.png)

![pines-086 detail](cases/pines-086_detail.png)

Evidence data: [`cases/pines-086.json`](cases/pines-086.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-087

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.8 m · **missing cells:** 13

- **Map:** `pines`
- **Origin A:** x=78.250, z=60.250, y=5.000
- **Destination B:** x=77.750, z=67.250, y=5.000
- **Server route:** 18 waypoints, 8.50 m, versus 7.02 m straight-line and 6.75 m actual client walk.
- **Client direct walk:** succeeded in 106 physics frames; endpoint distance 0.27 m; track touched 11 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 13. The cluster spans 77.5..78.0 in x and 60.5..67.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-087 overview](cases/pines-087_overview.png)

![pines-087 detail](cases/pines-087_detail.png)

Evidence data: [`cases/pines-087.json`](cases/pines-087.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-088

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=2.750, z=-111.250, y=5.927
- **Destination B:** x=3.750, z=-109.750, y=4.948
- **Server route:** 8 waypoints, 3.50 m, versus 1.80 m straight-line and 1.76 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 3.0..3.5 in x and -111.0..-110.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-088 overview](cases/pines-088_overview.png)

![pines-088 detail](cases/pines-088_detail.png)

Evidence data: [`cases/pines-088.json`](cases/pines-088.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-089

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-21.250, z=-18.250, y=0.000
- **Destination B:** x=-21.750, z=-16.750, y=0.000
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.27 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -22.0..-21.5 in x and -18.0..-17.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-089 overview](cases/pines-089_overview.png)

![pines-089 detail](cases/pines-089_detail.png)

Evidence data: [`cases/pines-089.json`](cases/pines-089.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-090

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=104.250, z=7.250, y=3.698
- **Destination B:** x=104.750, z=8.750, y=3.472
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.28 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 104.0..104.5 in x and 7.5..8.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-090 overview](cases/pines-090_overview.png)

![pines-090 detail](cases/pines-090_detail.png)

Evidence data: [`cases/pines-090.json`](cases/pines-090.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-091

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=75.250, z=-99.250, y=0.932
- **Destination B:** x=76.750, z=-98.750, y=0.702
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.28 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 75.5..76.5 in x and -99.5..-99.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-091 overview](cases/pines-091_overview.png)

![pines-091 detail](cases/pines-091_detail.png)

Evidence data: [`cases/pines-091.json`](cases/pines-091.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-092

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=87.250, z=-92.750, y=0.444
- **Destination B:** x=87.750, z=-90.750, y=0.526
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 87.0..87.5 in x and -92.5..-91.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-092 overview](cases/pines-092_overview.png)

![pines-092 detail](cases/pines-092_detail.png)

Evidence data: [`cases/pines-092.json`](cases/pines-092.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-093

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=34.250, z=74.750, y=2.245
- **Destination B:** x=33.750, z=76.750, y=2.061
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.29 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 33.5..34.0 in x and 75.0..76.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-093 overview](cases/pines-093_overview.png)

![pines-093 detail](cases/pines-093_detail.png)

Evidence data: [`cases/pines-093.json`](cases/pines-093.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-094

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-117.250, z=14.750, y=0.000
- **Destination B:** x=-117.750, z=16.750, y=0.153
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.29 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -118.0..-117.5 in x and 15.0..16.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-094 overview](cases/pines-094_overview.png)

![pines-094 detail](cases/pines-094_detail.png)

Evidence data: [`cases/pines-094.json`](cases/pines-094.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-095

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=105.750, z=-55.250, y=5.764
- **Destination B:** x=105.250, z=-53.250, y=5.541
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.29 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 105.0..105.5 in x and -55.0..-53.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-095 overview](cases/pines-095_overview.png)

![pines-095 detail](cases/pines-095_detail.png)

Evidence data: [`cases/pines-095.json`](cases/pines-095.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-096

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-28.750, z=-41.250, y=4.000
- **Destination B:** x=-28.250, z=-43.250, y=4.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -29.0..-28.5 in x and -43.0..-41.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-096 overview](cases/pines-096_overview.png)

![pines-096 detail](cases/pines-096_detail.png)

Evidence data: [`cases/pines-096.json`](cases/pines-096.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-097

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=26.750, z=-11.250, y=0.000
- **Destination B:** x=26.250, z=-9.250, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 26.0..26.5 in x and -11.0..-9.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-097 overview](cases/pines-097_overview.png)

![pines-097 detail](cases/pines-097_detail.png)

Evidence data: [`cases/pines-097.json`](cases/pines-097.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-098

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-19.250, z=25.250, y=0.000
- **Destination B:** x=-19.750, z=27.250, y=0.000
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -20.0..-19.5 in x and 25.5..27.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-098 overview](cases/pines-098_overview.png)

![pines-098 detail](cases/pines-098_detail.png)

Evidence data: [`cases/pines-098.json`](cases/pines-098.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-099

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-68.750, z=-59.250, y=4.047
- **Destination B:** x=-69.250, z=-57.250, y=3.915
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -69.5..-69.0 in x and -59.0..-57.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-099 overview](cases/pines-099_overview.png)

![pines-099 detail](cases/pines-099_detail.png)

Evidence data: [`cases/pines-099.json`](cases/pines-099.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-100

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-76.250, z=-70.250, y=4.000
- **Destination B:** x=-74.250, z=-69.750, y=4.032
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.78 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.28 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -76.0..-74.5 in x and -70.5..-70.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-100 overview](cases/pines-100_overview.png)

![pines-100 detail](cases/pines-100_detail.png)

Evidence data: [`cases/pines-100.json`](cases/pines-100.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-101

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=63.750, z=-53.250, y=2.649
- **Destination B:** x=65.750, z=-52.750, y=2.395
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.79 m actual client walk.
- **Client direct walk:** succeeded in 28 physics frames; endpoint distance 0.29 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans 64.0..65.5 in x and -53.5..-53.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-101 overview](cases/pines-101_overview.png)

![pines-101 detail](cases/pines-101_detail.png)

Evidence data: [`cases/pines-101.json`](cases/pines-101.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-102

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-28.250, z=52.750, y=0.582
- **Destination B:** x=-26.750, z=52.250, y=0.473
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 112 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -28.0..-27.0 in x and 52.0..52.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-102 overview](cases/pines-102_overview.png)

![pines-102 detail](cases/pines-102_detail.png)

Evidence data: [`cases/pines-102.json`](cases/pines-102.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-103

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-95.750, z=78.750, y=3.798
- **Destination B:** x=-97.250, z=78.250, y=3.524
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.29 m actual client walk.
- **Client direct walk:** succeeded in 20 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -97.0..-96.0 in x and 78.0..78.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-103 overview](cases/pines-103_overview.png)

![pines-103 detail](cases/pines-103_detail.png)

Evidence data: [`cases/pines-103.json`](cases/pines-103.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-104

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=55.250, z=-15.750, y=0.452
- **Destination B:** x=55.750, z=-14.250, y=0.580
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.30 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.29 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 55.0..55.5 in x and -15.5..-14.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-104 overview](cases/pines-104_overview.png)

![pines-104 detail](cases/pines-104_detail.png)

Evidence data: [`cases/pines-104.json`](cases/pines-104.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-105

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-10.750, z=-97.750, y=3.807
- **Destination B:** x=-10.250, z=-96.250, y=3.690
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.31 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -11.0..-10.5 in x and -97.5..-96.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-105 overview](cases/pines-105_overview.png)

![pines-105 detail](cases/pines-105_detail.png)

Evidence data: [`cases/pines-105.json`](cases/pines-105.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-106

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-52.250, z=108.750, y=2.181
- **Destination B:** x=-54.250, z=109.250, y=2.467
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.82 m actual client walk.
- **Client direct walk:** succeeded in 34 physics frames; endpoint distance 0.30 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -54.0..-52.5 in x and 108.5..109.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-106 overview](cases/pines-106_overview.png)

![pines-106 detail](cases/pines-106_detail.png)

Evidence data: [`cases/pines-106.json`](cases/pines-106.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-107

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-57.250, z=-11.750, y=0.643
- **Destination B:** x=-57.750, z=-9.750, y=1.182
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 1.82 m actual client walk.
- **Client direct walk:** succeeded in 29 physics frames; endpoint distance 0.31 m; track touched 3 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -58.0..-57.5 in x and -11.5..-10.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-107 overview](cases/pines-107_overview.png)

![pines-107 detail](cases/pines-107_detail.png)

Evidence data: [`cases/pines-107.json`](cases/pines-107.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-108

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-107.250, z=-93.250, y=1.650
- **Destination B:** x=-108.250, z=-92.750, y=1.694
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.83 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -108.0..-107.5 in x and -93.0..-92.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-108 overview](cases/pines-108_overview.png)

![pines-108 detail](cases/pines-108_detail.png)

Evidence data: [`cases/pines-108.json`](cases/pines-108.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-109

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-54.750, z=104.750, y=0.893
- **Destination B:** x=-53.250, z=105.250, y=0.962
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.33 m actual client walk.
- **Client direct walk:** succeeded in 154 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -54.5..-53.5 in x and 104.5..105.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-109 overview](cases/pines-109_overview.png)

![pines-109 detail](cases/pines-109_detail.png)

Evidence data: [`cases/pines-109.json`](cases/pines-109.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-110

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=45.250, z=-78.750, y=4.747
- **Destination B:** x=45.750, z=-80.250, y=4.419
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.34 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 45.0..45.5 in x and -80.0..-79.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-110 overview](cases/pines-110_overview.png)

![pines-110 detail](cases/pines-110_detail.png)

Evidence data: [`cases/pines-110.json`](cases/pines-110.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-111

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.7 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-111.750, z=-98.250, y=2.349
- **Destination B:** x=-110.250, z=-97.750, y=2.028
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.34 m actual client walk.
- **Client direct walk:** succeeded in 21 physics frames; endpoint distance 0.27 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -111.5..-110.5 in x and -98.5..-98.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-111 overview](cases/pines-111_overview.png)

![pines-111 detail](cases/pines-111_detail.png)

Evidence data: [`cases/pines-111.json`](cases/pines-111.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-112

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-19.750, z=-110.750, y=6.644
- **Destination B:** x=-20.250, z=-109.250, y=6.091
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.36 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -20.5..-20.0 in x and -110.5..-109.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-112 overview](cases/pines-112_overview.png)

![pines-112 detail](cases/pines-112_detail.png)

Evidence data: [`cases/pines-112.json`](cases/pines-112.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-113

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=8.250, z=26.250, y=0.000
- **Destination B:** x=8.750, z=27.250, y=0.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.87 m actual client walk.
- **Client direct walk:** succeeded in 14 physics frames; endpoint distance 0.26 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 8.0..8.5 in x and 26.5..27.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-113 overview](cases/pines-113_overview.png)

![pines-113 detail](cases/pines-113_detail.png)

Evidence data: [`cases/pines-113.json`](cases/pines-113.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-114

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-103.250, z=122.250, y=11.954
- **Destination B:** x=-104.250, z=121.750, y=11.630
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.88 m actual client walk.
- **Client direct walk:** succeeded in 13 physics frames; endpoint distance 0.29 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -104.0..-103.5 in x and 121.5..122.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-114 overview](cases/pines-114_overview.png)

![pines-114 detail](cases/pines-114_detail.png)

Evidence data: [`cases/pines-114.json`](cases/pines-114.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-115

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-55.750, z=-50.250, y=1.287
- **Destination B:** x=-54.250, z=-50.750, y=0.929
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.39 m actual client walk.
- **Client direct walk:** succeeded in 285 physics frames; endpoint distance 0.28 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -55.5..-54.5 in x and -51.0..-50.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-115 overview](cases/pines-115_overview.png)

![pines-115 detail](cases/pines-115_detail.png)

Evidence data: [`cases/pines-115.json`](cases/pines-115.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-116

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-67.750, z=-118.750, y=10.654
- **Destination B:** x=-68.250, z=-117.250, y=10.030
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.40 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.31 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -68.5..-68.0 in x and -118.5..-117.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-116 overview](cases/pines-116_overview.png)

![pines-116 detail](cases/pines-116_detail.png)

Evidence data: [`cases/pines-116.json`](cases/pines-116.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-117

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-36.750, z=36.250, y=0.000
- **Destination B:** x=-37.750, z=37.250, y=0.000
- **Server route:** 6 waypoints, 2.71 m, versus 1.41 m straight-line and 1.15 m actual client walk.
- **Client direct walk:** succeeded in 18 physics frames; endpoint distance 0.27 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -37.5..-37.0 in x and 36.5..37.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-117 overview](cases/pines-117_overview.png)

![pines-117 detail](cases/pines-117_detail.png)

Evidence data: [`cases/pines-117.json`](cases/pines-117.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-118

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.6 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-8.750, z=-118.250, y=10.194
- **Destination B:** x=-8.250, z=-116.750, y=9.418
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.45 m actual client walk.
- **Client direct walk:** succeeded in 22 physics frames; endpoint distance 0.33 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -9.0..-8.5 in x and -118.0..-117.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-118 overview](cases/pines-118_overview.png)

![pines-118 detail](cases/pines-118_detail.png)

Evidence data: [`cases/pines-118.json`](cases/pines-118.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-119

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=52.250, z=110.750, y=7.008
- **Destination B:** x=52.750, z=109.250, y=6.188
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.47 m actual client walk.
- **Client direct walk:** succeeded in 17 physics frames; endpoint distance 0.32 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans 52.0..52.5 in x and 109.5..110.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-119 overview](cases/pines-119_overview.png)

![pines-119 detail](cases/pines-119_detail.png)

Evidence data: [`cases/pines-119.json`](cases/pines-119.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-120

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=47.750, z=18.250, y=0.000
- **Destination B:** x=46.750, z=17.750, y=0.000
- **Server route:** 6 waypoints, 2.50 m, versus 1.12 m straight-line and 0.97 m actual client walk.
- **Client direct walk:** succeeded in 19 physics frames; endpoint distance 0.28 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 47.0..47.5 in x and 17.5..18.0 in z.
- **Likely cause from the current evidence:** The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes. Blocking collider(s): Solid_SM_Town_Props_t1_0.

![pines-120 overview](cases/pines-120_overview.png)

![pines-120 detail](cases/pines-120_detail.png)

Evidence data: [`cases/pines-120.json`](cases/pines-120.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-121

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-114.250, z=65.750, y=5.742
- **Destination B:** x=-113.750, z=67.250, y=5.350
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.53 m actual client walk.
- **Client direct walk:** succeeded in 55 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -114.5..-114.0 in x and 66.0..67.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-121 overview](cases/pines-121_overview.png)

![pines-121 detail](cases/pines-121_detail.png)

Evidence data: [`cases/pines-121.json`](cases/pines-121.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-122

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.5 m · **missing cells:** 2

- **Map:** `pines`
- **Origin A:** x=-58.250, z=120.250, y=8.780
- **Destination B:** x=-58.750, z=118.750, y=8.140
- **Server route:** 7 waypoints, 3.00 m, versus 1.58 m straight-line and 1.53 m actual client walk.
- **Client direct walk:** succeeded in 48 physics frames; endpoint distance 0.30 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 2. The cluster spans -59.0..-58.5 in x and 119.0..120.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-122 overview](cases/pines-122_overview.png)

![pines-122 detail](cases/pines-122_detail.png)

Evidence data: [`cases/pines-122.json`](cases/pines-122.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-123

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.4 m · **missing cells:** 3

- **Map:** `pines`
- **Origin A:** x=-62.250, z=-110.750, y=5.459
- **Destination B:** x=-62.750, z=-108.750, y=4.608
- **Server route:** 8 waypoints, 3.50 m, versus 2.06 m straight-line and 2.10 m actual client walk.
- **Client direct walk:** succeeded in 63 physics frames; endpoint distance 0.33 m; track touched 2 candidate missing cell(s); client-navigation gap along track 0.50 m.
- **Missing client-navigation cells in this cluster:** 3. The cluster spans -63.0..-62.5 in x and -110.5..-109.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-123 overview](cases/pines-123_overview.png)

![pines-123 detail](cases/pines-123_detail.png)

Evidence data: [`cases/pines-123.json`](cases/pines-123.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-124

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 13

- **Map:** `pines`
- **Origin A:** x=30.750, z=14.750, y=0.000
- **Destination B:** x=37.750, z=14.750, y=0.000
- **Server route:** 17 waypoints, 8.00 m, versus 7.00 m straight-line and 6.69 m actual client walk.
- **Client direct walk:** succeeded in 105 physics frames; endpoint distance 0.31 m; track touched 13 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 13. The cluster spans 31.0..37.5 in x and 14.5..15.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-124 overview](cases/pines-124_overview.png)

![pines-124 detail](cases/pines-124_detail.png)

Evidence data: [`cases/pines-124.json`](cases/pines-124.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-125

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=110.750, z=-19.750, y=4.770
- **Destination B:** x=110.750, z=-18.750, y=4.844
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 110.5..111.0 in x and -19.5..-19.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-125 overview](cases/pines-125_overview.png)

![pines-125 detail](cases/pines-125_detail.png)

Evidence data: [`cases/pines-125.json`](cases/pines-125.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-126

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=8.750, z=-7.250, y=0.000
- **Destination B:** x=8.750, z=-6.250, y=0.000
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.30 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 8.5..9.0 in x and -7.0..-6.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-126 overview](cases/pines-126_overview.png)

![pines-126 detail](cases/pines-126_detail.png)

Evidence data: [`cases/pines-126.json`](cases/pines-126.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-127

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=80.750, z=5.750, y=6.342
- **Destination B:** x=80.750, z=6.750, y=6.202
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.70 m actual client walk.
- **Client direct walk:** succeeded in 11 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 80.5..81.0 in x and 6.0..6.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-127 overview](cases/pines-127_overview.png)

![pines-127 detail](cases/pines-127_detail.png)

Evidence data: [`cases/pines-127.json`](cases/pines-127.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-128

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=45.750, z=114.250, y=9.124
- **Destination B:** x=44.750, z=114.250, y=9.058
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.71 m actual client walk.
- **Client direct walk:** succeeded in 12 physics frames; endpoint distance 0.31 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans 45.0..45.5 in x and 114.0..114.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-128 overview](cases/pines-128_overview.png)

![pines-128 detail](cases/pines-128_detail.png)

Evidence data: [`cases/pines-128.json`](cases/pines-128.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-129

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 1

- **Map:** `pines`
- **Origin A:** x=-94.250, z=-112.250, y=6.291
- **Destination B:** x=-94.250, z=-111.250, y=5.898
- **Server route:** 5 waypoints, 2.00 m, versus 1.00 m straight-line and 0.74 m actual client walk.
- **Client direct walk:** succeeded in 10 physics frames; endpoint distance 0.34 m; track touched 1 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 1. The cluster spans -94.5..-94.0 in x and -112.0..-111.5 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-129 overview](cases/pines-129_overview.png)

![pines-129 detail](cases/pines-129_detail.png)

Evidence data: [`cases/pines-129.json`](cases/pines-129.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-130

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 12

- **Map:** `pines`
- **Origin A:** x=95.750, z=44.750, y=4.000
- **Destination B:** x=95.750, z=51.250, y=4.000
- **Server route:** 16 waypoints, 7.50 m, versus 6.50 m straight-line and 6.24 m actual client walk.
- **Client direct walk:** succeeded in 98 physics frames; endpoint distance 0.26 m; track touched 12 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 12. The cluster spans 95.5..96.0 in x and 45.0..51.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-130 overview](cases/pines-130_overview.png)

![pines-130 detail](cases/pines-130_detail.png)

Evidence data: [`cases/pines-130.json`](cases/pines-130.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

### pines-131

**Class A** · **Priority:** Minor · **server extra vs client walk:** +1.3 m · **missing cells:** 12

- **Map:** `pines`
- **Origin A:** x=81.750, z=-74.250, y=7.000
- **Destination B:** x=81.750, z=-67.750, y=7.000
- **Server route:** 16 waypoints, 7.50 m, versus 6.50 m straight-line and 6.24 m actual client walk.
- **Client direct walk:** succeeded in 98 physics frames; endpoint distance 0.26 m; track touched 12 candidate missing cell(s); client-navigation gap along track 0.00 m.
- **Missing client-navigation cells in this cluster:** 12. The cluster spans 81.5..82.0 in x and -74.0..-68.0 in z.
- **Likely cause from the current evidence:** No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.

![pines-131 overview](cases/pines-131_overview.png)

![pines-131 detail](cases/pines-131_detail.png)

Evidence data: [`cases/pines-131.json`](cases/pines-131.json). Path data is also in [`pines_accepted.json`](pines_accepted.json).

## Rejected candidates

These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:

- cluster 165 at A (42.75, 8.75, 0.0) / B (43.75, 9.75, 0.0) — direct walk failed; ended 1.53 m from B; direct walk never entered the missing patch.
- cluster 29 at A (-15.25, -36.75, 4.0) / B (-15.75, -38.75, 4.0) — direct walk failed; ended 2.06 m from B; direct walk never entered the missing patch.
- cluster 85 at A (-22.75, -91.25, 3.88) / B (-24.25, -90.75, 3.65) — direct walk failed; ended 0.77 m from B.
- cluster 101 at A (59.25, 113.25, 6.93) / B (58.75, 114.75, 7.87) — direct walk failed; ended 1.29 m from B.
- cluster 144 at A (120.25, -97.25, 8.45) / B (118.75, -96.75, 7.82) — direct walk failed; ended 0.90 m from B.
- cluster 127 at A (27.25, -32.25, 2.0) / B (25.75, -32.25, 2.0) — direct walk failed; ended 1.41 m from B; direct walk never entered the missing patch.
- cluster 133 at A (-24.75, -108.25, 5.52) / B (-23.25, -108.75, 5.82) — direct walk failed; ended 1.17 m from B; server is not longer than the real client walk (-8.73 m).
- cluster 26 at A (-9.75, 56.25, 0.47) / B (-11.25, 58.25, 1.28) — direct walk failed; ended 1.41 m from B.
- cluster 37 at A (64.25, -96.75, 3.15) / B (62.75, -94.75, 3.38) — direct walk failed; ended 1.36 m from B.
- cluster 17 at A (10.75, -97.75, 4.0) / B (9.75, -90.75, 4.0) — direct walk failed; ended 6.38 m from B; direct walk never entered the missing patch.
- cluster 69 at A (88.75, -95.75, 0.85) / B (87.25, -94.25, 0.52) — direct walk failed; ended 1.61 m from B.
- cluster 96 at A (41.25, -2.25, 0.0) / B (41.75, -0.75, 0.0) — direct walk failed; ended 1.25 m from B; direct walk never entered the missing patch.
- cluster 100 at A (-113.25, 76.25, 3.96) / B (-114.75, 76.75, 4.63) — direct walk failed; ended 1.72 m from B.
- cluster 106 at A (-62.75, 60.75, 5.75) / B (-64.25, 61.25, 6.36) — direct walk failed; ended 1.19 m from B.
- cluster 142 at A (67.75, -91.75, 2.31) / B (66.75, -90.25, 2.58) — direct walk failed; ended 1.08 m from B.
- cluster 164 at A (-25.25, 9.25, 0.0) / B (-24.25, 9.75, 0.0) — direct walk failed; ended 1.05 m from B; direct walk never entered the missing patch.
- cluster 39 at A (59.75, -60.75, 3.39) / B (57.75, -60.25, 3.62) — direct walk failed; ended 1.80 m from B; direct walk never entered the missing patch.
- cluster 47 at A (-69.25, -103.75, 3.49) / B (-67.25, -103.25, 3.26) — direct walk failed; ended 0.76 m from B.
- cluster 48 at A (107.75, -115.75, 7.26) / B (109.75, -115.25, 7.45) — direct walk failed.
- cluster 65 at A (-92.75, -66.75, 3.15) / B (-90.75, -66.25, 3.43) — direct walk failed; ended 0.81 m from B.
- cluster 68 at A (56.25, -123.75, 11.77) / B (56.75, -121.75, 11.42) — direct walk failed; ended 1.01 m from B.
- cluster 97 at A (99.75, 2.25, 5.01) / B (100.25, 3.75, 4.84) — direct walk failed; ended 0.63 m from B.
- cluster 177 at A (66.25, 102.75, 2.49) / B (66.75, 103.75, 2.47) — direct walk failed; ended 0.49 m from B.
- cluster 160 at A (-19.25, -17.75, 0.0) / B (-19.25, -16.75, 0.0) — direct walk failed; ended 0.43 m from B.
- cluster 110 at A (43.75, 9.75, 0.0) / B (42.75, 11.25, 0.0) — direct walk never entered the missing patch.
- cluster 64 at A (-32.25, -17.25, 0.0) / B (-31.25, -16.25, 0.0) — direct walk failed; ended 1.27 m from B; direct walk never entered the missing patch.
- cluster 30 at A (-33.25, -23.75, 2.23) / B (-32.75, -26.25, 3.5) — direct walk failed; ended 2.14 m from B.
- cluster 36 at A (56.25, -12.75, 0.73) / B (58.75, -12.25, 1.15) — direct walk failed; ended 0.80 m from B.
- cluster 34 at A (111.75, 113.25, 7.69) / B (112.25, 115.25, 8.7) — direct walk failed.
- cluster 44 at A (41.75, 75.25, 3.07) / B (43.75, 75.75, 3.45) — direct walk failed; ended 1.48 m from B.
- cluster 55 at A (80.25, 79.75, 3.12) / B (78.25, 79.25, 3.46) — direct walk failed; ended 1.88 m from B; direct walk never entered the missing patch; server is not longer than the real client walk (-1.94 m).
- cluster 58 at A (64.75, 8.75, 4.11) / B (62.75, 9.25, 3.65) — direct walk failed; ended 1.02 m from B.
- cluster 82 at A (19.25, -12.75, 0.0) / B (18.75, -11.25, 0.0) — direct walk never entered the missing patch.
- cluster 86 at A (-106.75, 50.75, 3.48) / B (-107.25, 52.25, 3.8) — direct walk failed; ended 1.35 m from B; server is not longer than the real client walk (-1.98 m).
- cluster 94 at A (103.25, -9.75, 4.3) / B (104.75, -9.25, 4.23) — direct walk failed; ended 0.51 m from B.
- cluster 99 at A (20.75, -53.75, 2.62) / B (22.25, -53.25, 2.54) — direct walk failed; ended 0.73 m from B.
- cluster 118 at A (-67.25, -112.75, 7.41) / B (-65.75, -112.25, 6.9) — direct walk failed; ended 0.97 m from B.
- cluster 135 at A (-89.25, -42.75, 3.06) / B (-87.75, -42.25, 2.46) — direct walk failed; ended 0.92 m from B.
- cluster 138 at A (-112.75, 90.75, 3.08) / B (-114.25, 91.25, 3.76) — direct walk failed; ended 0.99 m from B.
- cluster 98 at A (18.25, 9.75, 0.0) / B (17.75, 10.75, 0.0) — direct walk failed; ended 0.40 m from B.
- cluster 163 at A (-0.75, -30.75, 0.0) / B (0.25, -30.25, 0.0) — direct walk failed; ended 1.40 m from B; direct walk never entered the missing patch.
- cluster 167 at A (-11.75, 70.25, 3.34) / B (-12.75, 71.25, 3.67) — direct walk failed; ended 1.46 m from B.
