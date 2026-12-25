# Navigation audit — island worker summary

Run after the harness corrections: `bash .path_audit/run_map.sh island all` (exit 0), plus a final `run_map.sh island report` after the `likely_cause` lookup fix. This run used the production readiness wait and did **not** use `--nopop` anywhere.

- Map: `backend_v2/maps/island.nav`, SHA-256 `cec2e6f21391c4eff5b5db1a535fbc67b8c242df741ee2f698251c99fd9fd994`
- Exported navigation links: **0**. The map therefore has no ignored-link dependence.
- Coverage: 109,906 client navmesh cells; **924 navmesh-only**; **server-only 0** (verified).
- Missing probe: 506 accepted-case cells; 0 `export_blocked`, 1 `player_blocked`.

## Counts

| Item | Count |
|---|---:|
| Candidate clusters | 203 |
| Accepted cases | 198 |
| Rejected candidates | 5 |
| High / Medium / Minor (by server route minus actual client walk) | 5 / 97 / 96 |
| Category A (client walk stays on client navmesh; official `gap <= 0.5 m`) | 197 |
| Category B (client walk also reaches a client-navmesh hole > 0.5 m) | 1 |

The `likely_cause` lines now agree for all cases: **no exporter clearance blocker** was found at any accepted missing cell; the report attributes the cells to navmesh sampling/scanline connectivity, height selection, or a graph seam. One accepted cell is marked `player_blocked`; the four other cells of that case are not.

## Top accepted cases

All top five are harness **Category A**. The orange server route loops around the dark pit/hole; the cyan direct walk hugs the tan rim. Player height stays constant (no fall) in every row.

| Case | Class | A (x, z; y) | B (x, z; y) | Server route | Client walk | Straight | Extra vs walk | Missing cells | Layout / physical feature |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| island-001 | A | (-112.75, 53.75; 6.00) | (-111.75, 54.25; 6.00) | 12.45 m | 0.83 m | 1.12 m | +11.62 m | 1 | 0.5 m tan rim at the edge of a round dark pit; cyan stays on the rim, route loops the pit |
| island-002 | A | (8.75, 85.75; 3.00) | (7.75, 86.25; 3.00) | 11.33 m | 0.83 m | 1.12 m | +10.50 m | 1 | Outer rim of a round dark pit on a circular path; 2 exact walk cells are outside the navmesh polygons |
| island-003 | A | (16.25, -58.25; 0.00) | (17.25, -57.75; 0.00) | 9.91 m | 0.83 m | 1.12 m | +9.09 m | 1 | Corner of a square pit at the island edge; cyan on the corner lip |
| island-004 | A | (-124.25, 114.75; 6.00) | (-124.25, 116.75; 6.00) | 10.41 m | 1.72 m | 2.00 m | +8.69 m | 4 | 0.5 m tan ledge along the west side of a rectangular pit; cyan goes straight down the ledge, server loops around the east side |
| island-005 | A | (14.25, 54.75; 3.00) | (12.25, 55.75; 3.00) | 9.12 m | 1.97 m | 2.24 m | +7.15 m | 4 | Strip across the top-left edge of a square pit; 2 exact walk cells are outside the navmesh polygons |
| island-011 (clean medium) | A | (-9.25, -56.25; 0.00) | (-9.25, -54.75; 0.00) | 4.50 m | 1.21 m | 1.50 m | +3.29 m | 2 | Tan ridge between two dark pits; cyan stays on the ridge, server loops around the west pit |

### Image check and false-positive assessment

- The top detail/overview cards are internally consistent: the orange route goes around the dark feature; the cyan track is on the tan navmesh-covered rim/passage, not the dark interior; the red cells straddle the rim because the audit raster is 0.5 m.
- I did not see a tree, building, furniture, or water interior crossed by the accepted top cyan tracks. No orange server route crosses a visible object.
- The dark features behave like pits/holes: the five rejected candidates walked into one and fell 3.6-46.7 m. The top cases are therefore **narrow-rim shortcuts**, not open-ground or doorway gaps. Whether a 0.5 m rim around a pit is intended walkable space is a decision for the owner; if the rims are meant to be off-limits, these are client collision/navmesh-permissiveness cases rather than server-only bugs.
- **island-004 and island-011** are the most defensible from the images (clear narrow tan ledges/passages between pits). **island-001/002/003/005** are the large-detour but shortest-walk rim cuts and deserve 3D/owner confirmation.
- Strict edge note: the harness classifies B only above a 0.5 m client-navmesh gap. 87 accepted Category A cases have a maximum cell-center gap of exactly 0.5 m (one cell). A point-in-polygon post-check of the tracks (`.path_audit/island_walk_postcheck.json`) finds 88 accepted cases with exact samples outside the navmesh; 87 of them are harness A. Among the top five, **island-002 and island-005** have exact samples outside the navmesh (2 cells each); 001, 003 and 004 do not. If the owner defines Category B as any 0.5 m client-navmesh edge cell, the B count is much higher than 1; if B means a real >0.5 m hole, the harness figure is the intended one.

## Category B (the one harness case)

- **island-016**: A (-85.25, -110.25; 10.00) / B (-88.25, -108.75; 10.00); server 5.91 m vs client walk 3.06 m (straight 3.35 m), extra +2.86 m; 5 missing cells; harness client-navmesh gap 0.71 m. The detail card shows the cyan line cutting the top-left corner of a square pit at y=10; 49 track samples / 9 cells are outside the client navmesh. This is the explicit Category B example: valid WASD-vs-server detour, but the client navmesh also omits part of the route.

## Rejected candidates (5)

All failed the corrected direct-walk test by falling below the endpoint floor; the old horizontal-arrival false positives are gone.

| Cluster | A (x, z; y) | B (x, z; y) | Server route | Result |
| ---: | --- | --- | ---: | --- |
| 10 | (66.25, 109.75; 7.00) | (62.25, 113.25; 7.00) | 8.62 m | Fell; ended 46.69 m from B; walk extra -39.29 m |
| 15 | (-66.75, 119.75; 6.00) | (-69.25, 120.75; 6.00) | 5.91 m | Fell; ended 9.92 m from B; never entered the patch |
| 14 | (12.75, -8.25; 0.00) | (10.75, -5.75; 0.00) | 6.21 m | Fell; ended 14.32 m from B |
| 19 | (106.75, -116.25; 12.00) | (108.75, -118.25; 12.00) | 5.71 m | Fell; ended 3.64 m from B; walk extra +0.40 m |
| 20 | (-85.75, -119.75; 10.00) | (-87.75, -117.75; 10.00) | 5.71 m | Fell; ended 4.03 m from B; walk extra +0.06 m |

## Structural findings

- **Server-only = 0**: the server graph is now a subset of the client navmesh at the 0.80 m coverage tolerance. The earlier 43 server-only cells were false gaps and are gone.
- **924 navmesh-only cells**: 506 are in accepted cases; the rest are mostly narrow edge/shoulder bands and clusters that did not produce a qualifying A/B detour pair. 362 four-connected components (303 eight-connected).
- Largest navmesh-only component: **108 cells four-connected / 109 eight-connected**, x -71.5..-70.5, z 12.0..66.5, heights 4.11-6.21 m. It is a 54 m-long, roughly 1 m-wide band with server contact along its length (112 adjacent contact cells), so it is not an isolated client-only region. It generated no case because no pair from it met the detour criteria; it is a systematic narrow-band/shoulder difference rather than a local route failure.
- No component of 20+ cells has zero server contact within one cell and 0.95 m vertically (`no_server_contact_large_clusters` is empty). There is no large client-navigation region without server contact.
- **0 navigation links** exported. The server pathfinder parses links but does not use them; this map has none, so no link-dependent seams.

This map's pattern is narrow rims/ledges around many dark pits and along island edges: the client navmesh and controller represent those 0.5 m edges; the server graph generally does not, so it routes around the pit. That is the physical feature behind the top detours.

## Harness / data problems

- No harness failure in the corrected run. The production-readiness export log reports `SHIPPED_NAV polygons=3771 vertices=3049`, `NAV_LINKS links=0`, and `EXPORTED_NAVMESH`; physical/validation/missing-probe stages completed.
- Report-only mismatch: case-card titles use server-route minus **straight-line** distance, while the index table/priority uses server-route minus **actual client walk**. Example: island-001 card says `server +11.3 m`, table says `+11.62 m`; island-004 card says `+8.4 m`, table says `+8.69 m`. Use the index/JSON `walk_extra` values when comparing to the real client walk.
- Category B threshold caveat as described above (official B=1; 87 additional A cases have a one-cell 0.5 m edge gap; strict point test finds 87 A cases with exact samples off-navmesh).
- Non-fatal Godot environment noise: `user://logs` and `user://region_cache/island_nav.res` could not be written; the navmesh export still succeeded with the same polygon/vertex counts as the shipped navigation readiness log.
- The five rejected candidates have no rendered cards by design (only accepted cases are drawn).

## Outputs

- `.path_audit/report/island/index.md`
- `.path_audit/report/island/island_accepted.json` (198 accepted + 5 rejected)
- `.path_audit/report/island/cases/` (accepted overview/detail PNGs and JSON)
- `.path_audit/island_candidates.json`, `.path_audit/island_server_routes.json`, `.path_audit/island_walk_all.json`, `.path_audit/island_structure.json`, `.path_audit/island_diff.json`
- `.path_audit/island_walk_postcheck.json` (current-run strict edge post-check)
