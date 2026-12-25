# sobioor navigation audit — worker summary

Read-only audit of `sobioor` using `.path_audit/run_map.sh sobioor all`. The full run exited 0; I then reran `run_map.sh sobioor report` after the parent's report-only `likely_cause` lookup fix (counts unchanged). No map, navigation file, collision mesh, script, scene, or harness was modified. `server-only` is **0**, so the audit proceeded to case inspection.

## Counts

| Item | Count |
| --- | ---: |
| Candidates | 2 |
| Accepted | 2 |
| Rejected by the walk/server-route acceptance test | 0 |
| High / Medium / Minor | 2 / 0 / 0 |
| Category A (harness `client_nav_clean`) | 2 |
| Category B | 0 |

Coverage diff: **server-only 0**, **navmesh-only 26** (12 XZ components). The server graph has 180354 nodes and all are covered by the client navmesh; the client navmesh raster is 180379 cells (11151 polygons, 7152 vertices, agent radius 0.25, bake cell 0.25). The shipped `backend_v2/maps/sobioor.nav` has 180354 nodes, 1 town service (body 108 present), and 0 link records. Its SHA-256 `bf8e44d357486311010e155c0feebc2651ee68109be36e61f3c98eead7f571e1` matches the second line of `backend_v2/maps/sobioor.sha256`; the first line is the source digest.

## Cases (all accepted cases)

### sobioor-001 — clean Category A gap, High, +23.3 m

- **A:** (-52.25, 13.25, y 0.00); **B:** (-51.25, 13.75, y 0.00).
- **Missing patch:** 2 cells, (-104,26) and (-104,27), i.e. x -52.0..-51.5, z 13.0..14.0, client-navmesh h 0.19, floor y 0.0.
- **Routes:** server 24.16 m / 46 waypoints versus 1.12 m straight and 0.83 m real client walk (13 frames). Track touches 2 candidate cells; client-navmesh gap along the track 0.00 m. Probe: both cells are `export_blocked=false` and `player_blocked=false`.
- **Feature / image review:** the minimap shows a roughly 0.5 m-wide pale sand line crossing the dark lava cut / basalt; the two red cells form a ~1 m-long bridge on that line. The overview shows the orange server route looping 24 m around the cut; the detail shows the cyan walk going straight across the red bridge cells. The region script comments that sobioor's sand mesh ends at the banks of the lava cut, so this looks like a narrow sand bridge/isthmus across the cut. The cards make sense and do not show the walk crossing a tree, building, furniture, water, or other non-walkable object.
- **Verdict:** clean server-only navigation gap (the server graph missed two cells on a sub-cell-width path). The only open question is gameplay intent: the passage is only ~0.5 m wide (one minimap pixel), so a human should confirm it is an intended tight crossing rather than a bake/seam artifact. No clearance blocker was found.

### sobioor-002 — Category A by the harness, borderline, High, +15.3 m

- **A:** (15.75, -41.75, y 2.894); **B:** (14.75, -42.75, y 2.465).
- **Missing patch:** 1 cell, (30,-85), i.e. x 15.0..15.5, z -42.5..-42.0, client-navmesh h 2.92, floor y 2.68.
- **Routes:** server 16.41 m / 33 waypoints versus 1.41 m straight and 1.15 m real client walk (16 frames). Track touches the candidate cell; client-navmesh gap 0.50 m — one 0.5 m cell, exactly the harness's `client_nav_clean <= 0.5` boundary.
- **Feature / image review:** the minimap and physical grid show a raised dark basalt shelf/block (physical-only top y≈3.0, ramp/step down to y≈2.46). The red cell is at the shelf's corner, the cyan track cuts the corner, and the orange route loops 16 m around the shelf. The cards make sense geometrically.
- **Review caveat:** the missing-cell probe marks the cell centre `player_blocked=true` (export capsule false), and the final part of the walk clips cell (29,-85), which is not on the client navmesh. So the client navmesh contains a corner cell the full player capsule cannot occupy at its centre, and the direct track briefly leaves the client navmesh (maximum cell gap 0.5 m, the clean/B threshold). This is a corner-cut / clearance mismatch and a client-navmesh over-inclusion candidate, not a clean server-only gap like 001. The track stays at the edge of the basalt rather than crossing its middle, so I would not call it a definite false positive, but it needs client-side navmesh/collision review. Treat it as "A with a client-navmesh caveat"; under a strict reading of the brief's Category A ("walk stays on the client navmesh") it is effectively B-adjacent.

## Rejected candidates

No candidate failed the harness walk/server-route acceptance test (`rejected` is empty; both candidates were accepted).

Ten other navmesh-only components never became candidates and are therefore not in the rejected list:

- **No server contact (client-only islands):** 8 cells at x 52.0..54.0, z 30.0..31.5, y 0.19; and 1 cell at x 12.0..12.5, z -123.0..-122.5, y 1.09. These are the two runtime-stitched client islands described below.
- **One-sided server contact (no A/B pair straddles the patch):** a 6-cell patch at x 38.5..40.5, z 26.5..27.5 (2 contacts, south side only); a 2-cell patch at x -22.0..-21.5, z -48.0..-47.0 (3 contacts, north/east side only); and 1-cell patches at (49.0, 12.0), (-100.0, -117.0), (-71.0, 94.0), (1.0, 107.0), (52.0, -28.0), and (57.0, -29.0).
- These are client-navmesh coverage gaps, not server detour cases. `find_cases.py` correctly excluded them. No large (≥20-cell) client-navigation region lacks server contact; `sobioor_structure.json` reports none.

## Structural findings

- **Exported links:** the shipped server `.nav` contains **0 links** (confirmed by `structure.py` and by parsing the file). The client runtime navmesh, however, reports `NAV_STITCH parts=3 links=2` (and `NAV_STITCH_CACHE hit links=2`) in the production/flags logs. I verified 3 edge-connected client navmesh components: the main component (11146 polygons), a 4-polygon island (the 8 navmesh-only cells at x 52..54, z 30..31.5), and a 1-triangle island (the 1 cell at x 12..12.5, z -123..-122.5). The nearest vertex pairs between the main component and those islands are 0.56 m and 0.35 m, within `stitch_max_gap=1.3`, so these are the two runtime stitch links.
- The server graph has **no nodes inside either island** (nearest server nodes are 3 and 4 nodes respectively, roughly 1.5 m from the island edges). `tools/export_navigation.gd` deliberately clears links for `sobioor` and `pines`, and the server pathfinder parses but does not use links. Therefore both islands are client-reachable only through the ignored runtime stitch links and are unreachable to server pathfinding. The main navmesh network does not depend on the links; these two small client-only islands do. If the 8-cell island is intended gameplay space, it is a server structural dead end.
- The audit's `structure.py` only reads links from the server `.nav`, so `index.md`'s "no navigation links" statement is true for the server file but hides the client's 2 stitch links. The 8-cell island is the largest navmesh-only component but is below the report's ≥20-cell "large no-contact" threshold, so it is not surfaced as a no-contact area.
- The two accepted cases are on the main navmesh component and are **not** at the stitch seams.
- **Client-only islands:** the 8-cell island (x 52.0..54.0, z 30.0..31.5, y 0.19) is a ~2 m × 1.5 m client navmesh patch with no server nodes; the 1-cell island at (12.0..12.5, -123.0..-122.5, y 1.09) is at the south map edge. Both lack server contact and are the only such components.
- Server `.nav` has 1 service (body 108) and 0 links. No large client-navigation region lacks server contact.

## Harness / data problems

1. **Nav cache and log write failures during the heavy stages.** The production-flags navmesh export logged `ERROR: Cannot create file 'user://region_cache/sobioor_nav.res'`; `sobioor_validate.log` and `sobioor_missing_probe.log` also logged `Failed to open 'user://logs/...'` / `Failed to open log file for writing`. The export still completed (`EXPORTED_NAVMESH ... polys=11151 verts=7152`). The pre-existing nav cache is dated 2026-12-22, but its key `sobioor|src=92789|...` matches the fresh bake's `source_tris=92789`, and the cache loaded with the same counts (11151 polygons, 7152 vertices); `physical`/`validate` reported `NAV_CACHE hit`. So the validation probably used an equivalent production cache, but the freshly rebaked navmesh was not persisted. A serial rerun with an isolated/cleared `user://` would definitively confirm the cache matches. This is consistent with shared-`user://` contention between concurrent Godot instances, the same pattern reported for graveyard.
2. **Client links are invisible to the audit.** `structure.py` only reads the server `.nav`; the client's 2 runtime stitch links appear only in the Godot logs and were found here by component analysis. A client-vs-server link comparison would be a useful harness addition.
3. **No-contact threshold.** `structure.py` only reports components with ≥20 cells, so the 8-cell client-only island is missing from the "large no-contact" table even though it is the only sizeable no-contact piece.
4. **Category A boundary.** `client_nav_clean` treats a 0.5 m cell gap as clean; sobioor-002 is exactly at that threshold and briefly clips a non-navmesh cell. The report also does not mention case 002's `player_blocked=true` probe result in its likely-cause line (it checks only exporter clearance). Both cases still explicitly say "No exporter clearance blocker", which is correct (`export_blocked=0` on all 3 probed cells).
5. **Report-only fix.** The parent's likely-cause lookup fix was applied and I reran `run_map.sh sobioor report`; accepted/rejected counts and case IDs are unchanged.
6. **Server route replay succeeded:** `2 routes, region sobioor`; cargo compiled with pre-existing warnings only. No other harness failure was observed. The run was from scratch (`all`), so no stale validate file was used.

## Evidence paths

- `.path_audit/report/sobioor/index.md`
- `.path_audit/report/sobioor/sobioor_accepted.json`
- `.path_audit/report/sobioor/sobioor_missing_probe.json`
- `.path_audit/report/sobioor/cases/sobioor-001_overview.png`, `sobioor-001_detail.png`, `sobioor-001.json`
- `.path_audit/report/sobioor/cases/sobioor-002_overview.png`, `sobioor-002_detail.png`, `sobioor-002.json`
- `.path_audit/sobioor_candidates.json`, `sobioor_server_routes.json`, `sobioor_walk_all.json`, `sobioor_structure.json`, `sobioor_diff.json`, `sobioor_validate.json`
- `.path_audit/sobioor_missing_probe.log` and the report probe JSON above
- `.path_audit/navmesh/sobioor_navmesh.json`
- `.path_audit/sobioor_*.log`
