# Wetlands navigation audit — worker summary

Read-only rerun with the corrected harness (`bash .path_audit/run_map.sh wetlands all`, then the report stage again after the report-only fix). No maps, navigation files, collision, scripts, assets, or live server state were changed. The harness completed with exit 0; there was no harness failure.

- Client navmesh: 14,678 polygons, 9,936 vertices; production readiness reached (`SHIPPED_NAV`, `NAV_STITCH parts=2 links=1 unreached=0`).
- Server graph: 166,051 nodes. **`server-only` = 0** (166,051/166,051 server nodes match the client navmesh at the 0.80 m vertical tolerance). Client navmesh cells absent from the server graph: **258**.
- Validation disabled 63 dynamic actors; no `--nopop` was used.

## Counts

- Candidates: **15**
- Accepted: **7** — high **1**, medium **0**, minor **6**
- Rejected: **8** (7 failed the direct-walk test; 1 walked successfully but did not enter the patch and the server route was not longer than the real walk)
- Category **A** (client walk stays on the client navmesh): **7** (harness gap threshold `client_nav_gap_m <= 0.5`)
- Category **B** (client walk also crosses a client-navmesh hole): **0** per harness; see the borderline notes below.
- Missing-cell probes: 11 cells; 6 export-blocked, 4 player-blocked.
  - Cases 001 and 002: no exporter clearance blocker.
  - Case 006: no exporter clearance blocker, but `player_blocked=true`.
  - Cases 003 and 004: `WaterBarrier` clearance rejects the exporter capsule while the player capsule passes.
  - Case 005: `Solid_SM_Props_t3_-1`.
  - Case 007: `Solid_SM_Props_t-3_1`, `Solid_SM_Props_t-3_2`.

## Top cases

Top five by `walk_extra` (server route minus the actual client walk). All are Category A per the harness. Coordinates are world x, z; y is the node/walk height. "Walk" is the recorded client track length.

| Case | A (x, z; y) | B (x, z; y) | Server | Client walk | Straight line | Extra vs walk | Missing cells | Patch / image assessment |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| wetlands-001 | (14.750, -102.250; 1.434) | (13.250, -100.750; 1.548) | 13.66 m | 1.84 m | 2.12 m | **+11.81 m** | 2 | Narrow 2-cell diagonal land neck between dark water/hole areas. Red cells sit on the tan strip; cyan walk crosses them; orange server route loops around the large dark pond. Defensible clean server gap, no visible tree/building/water crossing on the walked strip. The missing cells are ~0.3 m above the collision floor (normal Recast offset); no exporter blocker. |
| wetlands-002 | (40.250, 9.250; 1.110) | (40.250, 10.750; 1.026) | 3.21 m | 1.29 m | 1.50 m | +1.92 m | 2 | 2-cell gap at the root of a narrow tan causeway/path meeting the main land; the card shows a narrow passage over dark water. Cyan walk stays on the tan path; server route loops around the junction. Defensible; no exporter blocker. |
| wetlands-003 | (27.250, 50.750; 0.201) | (28.250, 50.750; 0.159) | 2.00 m | 0.70 m | 1.00 m | +1.30 m | 1 | Waterside path; `WaterBarrier` clearance rejects the exporter capsule (0.34 m radius/1.38 m height) while the real player capsule passes. Image shows the red cell on the tan path; cyan crosses it; server detours around. Clean clearance-mismatch finding. |
| wetlands-004 | (-12.750, 15.750; 0.187) | (-11.750, 15.750; 0.190) | 2.00 m | 0.70 m | 1.00 m | +1.30 m | 1 | Waterside path; `WaterBarrier` clearance mismatch, same shape as 003. Image makes sense; the walk stays on the tan path. |
| wetlands-005 | (118.750, -14.750; 1.535) | (118.750, -15.750; 1.527) | 2.00 m | 0.70 m | 1.00 m | +1.30 m | 1 | Path pinch beside a prop; `Solid_SM_Props_t3_-1` rejects the exporter capsule while the player capsule passes. Image shows the red cell on the path; cyan crosses it. Clean clearance-mismatch finding. |

Other accepted cases:

- **wetlands-006** — A (-65.250, 62.250; 1.125), B (-65.250, 61.250; 1.278); server 2.00 m, walk 0.72 m, extra +1.28 m; 1 cell; Category A by the harness. **Flag for 3D review:** the missing client-navmesh cell is at y=0.772 (floor y=0.772; zero Recast offset), while the real walk is at y=1.13–1.28 (0.52 m above that cell), and the adjacent client-navmesh cells are at 1.22–1.50. The probe also reports `player_blocked=true` at the missing cell. This looks like a lower ledge/underpass beneath the walked upper surface, not the surface the walk used; the case may be a vertical-layering false positive even though the xz walk crosses the cell. No exporter blocker was reported.
- **wetlands-007** — A (-83.750, 64.750; 0.436), B (-85.250, 63.250; 0.476); server 3.00 m, walk 1.94 m, extra +1.06 m; 3 cells; Category A by the harness with `client_nav_gap_m` exactly **0.50 m**. The patch is the inside corner of a path bend, with `Solid_SM_Props_t-3_1/_2` blocking the exporter capsule; the cyan walk cuts the corner. The final raw track point lies in a cell absent from the client navmesh (a one-cell-deep hole, hence the 0.50 m value). **Borderline Category B if "any client-navmesh hole cell" is the intended rule**; harness classifies it A. 3D review recommended.

For cases 001–005 the detail images show the red missing cells on tan walkable strips, the cyan track crossing them, and the orange route going around; no tree, building, furniture, or water crossing is visibly traversed on the walked lines. The minimap background is a server-nav coverage chart, not a lit 3D render, so the parent's 3D renders remain the final visual check.

## Rejected candidates

Rejected candidates are not cases. The full reason strings are in `wetlands_accepted.json`; summary:

| Cluster | A (x, z; y) | B (x, z; y) | Extra vs straight line | Server | Client walk | Rejection reason |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 10 | (37.75, 9.75; 0.99) | (37.25, 11.25; 1.43) | +7.83 m | 9.41 m | 0.37 m | Direct walk failed; ended 1.37 m from B. |
| 0 | (17.75, 10.25; 0.86) | (18.25, 11.75; 1.39) | +6.42 m | 8.00 m | 0.62 m | Direct walk failed; ended 1.43 m from B. |
| 41 | (108.25, -6.75; 1.90) | (109.25, -5.75; 1.84) | +5.71 m | 7.12 m | 0.61 m | Direct walk failed; ended 1.52 m from B; never entered the missing patch. |
| 12 | (40.25, 13.75; 1.04) | (39.75, 15.25; 0.67) | +2.42 m | 4.00 m | 0.61 m | Direct walk failed; ended 1.12 m from B; never entered the missing patch. |
| 34 | (102.75, -65.25; 2.39) | (103.75, -64.75; 2.38) | +2.38 m | 3.50 m | 0.81 m | Direct walk failed; ended 0.87 m from B; never entered the missing patch. |
| 5 | (15.75, 14.25; 0.96) | (16.25, 15.75; 0.61) | +2.13 m | 3.71 m | 0.67 m | Direct walk failed; ended 1.01 m from B. |
| 25 | (-34.75, -96.75; 0.26) | (-34.75, -97.75; 0.30) | +1.00 m | 2.00 m | 0.33 m | Direct walk failed; ended 0.76 m from B. |
| 13 | (-78.75, 51.75; 0.40) | (-77.75, 53.25; 0.38) | +0.70 m | 2.50 m | 2.61 m | Walk succeeded, but it never entered the missing patch and the server route was **shorter** than the real walk by 0.11 m. Rejected by the new "longer than the actual walk" and patch-entry rules. |

Seven of the eight rejected candidates failed the controller walk (ended 0.76–1.52 m from B). The data does not establish a single cause (collision obstruction, drop, or permissive client mesh); no rejection is claimed as a map defect here.

## Structural findings

- **Large no-server-contact regions:** none at the `structure.py` threshold (>=20 navmesh-only cells with zero server contacts). The largest navmesh-only cluster is 12 cells at x 15.0–18.0, z 10.5–11.5, height 1.07–1.54, with 17 server contacts. There are 154 navmesh-only xz clusters in total (258 cells); most are small patches with contacts.
- **Small link-side island (not caught by the >=20-cell report):** the only zero-server-contact client-navmesh clusters are two pieces at the exported link: 4 cells in x -102.5..-101.0, z -59.5..-58.5 and 3 cells in x -100.5..-99.0, z -59.5..-59.0 (7 cells total, ~1.75 m², y≈0.4). They have no server node in or beside them; the nearest server node is ~3.3 m away. This is the one client-navigation area with no server contact, but it is small, not a large region.
- **Exported navigation link:** 1 link, bidirectional, `(-102.307, -59.28, 0.4) <-> (-103.307, -59.03, 0.4)`. The client navmesh is stitched as 2 parts with 1 link (`NAV_STITCH parts=2 links=1 unreached=0`). The server parser reads links but the server pathfinder does not use them.
- **Does the map depend on the link?** The server graph is a single connected component (166,051 nodes), so normal ground connectivity does not depend on the link. However, the 7-cell client-navmesh island around the link has no server nodes at all, and the link is its client-side stitch; since the server ignores links, the server cannot path onto that small island. No accepted case is near the link, so this is a separate structural issue, not a local detour case.
- The link is far from all accepted cases (nearest is wetlands-001, ~124 m away).

## Category A/B and harness notes

- Harness results: **A=7, B=0**. The check uses the recorded track points and a 2D distance transform; `client_nav_gap_m <= 0.5` is A.
- **Case 007** is exactly at the threshold: one raw track point lies in a client-navmesh-absent cell (one-cell-deep hole, `client_nav_gap_m = 0.50`). If "crosses any client-navmesh hole" is interpreted literally rather than with the harness's one-cell tolerance, 007 is B. No accepted walk enters a hole deeper than one cell.
- **Case 001's** raw track points all lie on client-navmesh cells (gap 0.00); fine interpolation of its track segments grazes two non-nav corner cells for about 0.04 m. This is a corner graze, not an interior hole crossing, and is not reflected in the harness gap.
- **Case 006** has no client-navmesh cell absence in 2D (gap 0.00), but the walked surface is 0.52 m above the missing cell and the adjacent client-navmesh heights are 1.22–1.50; see the vertical-layering flag above. The harness's A/B check is 2D and does not test the walked height layer.
- **Report/card number mismatch (cosmetic):** case-card titles still print `case['extra']` (server route minus straight-line distance), while the report table/priority use `walk_extra` (server route minus actual client walk). Examples: 001 title +11.5 m vs report +11.8 m; 002 +1.7 vs +1.9; 007 +0.9 vs +1.1. Counts and priorities are unaffected.
- **Probe interpretation:** `player_blocked=true` at a cell does not invalidate a successful walk by itself because the probe places the player capsule at the ray-hit floor while the actual navmesh/player can be on a raised surface (cases 006 and 007). Conversely, an exporter capsule can fit where the taller player capsule would not. Treat these as clearance clues, not verdicts.
- The earlier provisional run's counts are superseded and should not be used.

## Output paths

- `.path_audit/report/wetlands/index.md`
- `.path_audit/report/wetlands/wetlands_accepted.json` (accepted + rejected)
- `.path_audit/report/wetlands/cases/wetlands-00{1..7}_{overview,detail}.png` and `.json`
- `.path_audit/report/wetlands/wetlands_missing_probe.json`
- `.path_audit/report/wetlands/worker_summary.md` (this file)
- `.path_audit/wetlands_candidates.json`
- `.path_audit/wetlands_server_routes.json`
- `.path_audit/wetlands_walk_all.json`
- `.path_audit/wetlands_structure.json`
- `.path_audit/wetlands_diff.json`, `wetlands_coverage.log`, `wetlands_validate.log`, `wetlands_missing_probe.log`, `wetlands_navmesh_export.log`
- `.path_audit/navmesh/wetlands_navmesh.json`
