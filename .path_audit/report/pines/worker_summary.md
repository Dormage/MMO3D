# pines — audit worker summary

Final run: `bash .path_audit/run_map.sh pines all` from the repository root with the corrected harness (production readiness, static services kept, 0.80 m Recast height matching, 3D walk arrival, patch-entry and A/B-straddle checks). The `report` stage was rerun once after the report-only clearance-cause lookup fix. No map, navigation, collision, game, or harness files were modified.

## Counts

| Item | Count |
| --- | ---: |
| Candidates | 173 |
| Accepted cases | 131 |
| Rejected candidates | 42 |
| High / Medium / Minor (by server route minus actual client walk) | 6 / 76 / 49 |
| Category A (walk stays within 0.5 m of client navmesh) | 131 |
| Category B (walk crosses a client-navmesh hole) | 0 |
| Client-navmesh cells absent from server graph | 2,100 |
| Server graph cells absent from client navmesh | **0** |
| Server nodes | 219,447 (all covered by the client navmesh) |
| Accepted cases with >=1 player-capsule-blocked candidate cell | 32 (62 cells) |
| Accepted cases with an exporter-capsule-blocked candidate cell | 1 (1 cell) |

`server-only` is zero, as required; the server graph is a subset of the client navigation mesh at the 0.80 m tolerance.

The 173 candidates produced 133 successful direct walks. Acceptance additionally requires the walk to touch the candidate patch and the server route to exceed the real client walk by more than 0.25 m. Consequently 42 were rejected: 40 failed the direct walk, and 2 walked successfully but never entered the missing patch.

Category A uses the harness's 0.5 m track-to-client-navmesh distance threshold. Of the 131 accepted cases, 47 have a measured gap of 0.0 m and 84 have a gap of exactly 0.5 m (edge-grazing); none exceed it. There are no accepted Category B cases.

## Top cases

| Case | Class | A (x, z; y) | B (x, z; y) | Server | Client walk | Straight | Extra vs walk | Missing cells |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| pines-001 | A | (-47.25, 104.25; 1.30) | (-47.25, 105.25; 1.45) | 9.41 m | 0.70 m | 1.00 m | +8.71 m | 4 |
| pines-002 | A | (38.25, 23.25; 2.00) | (37.75, 23.75; 2.00) | 8.12 m | 0.45 m | 0.71 m | +7.68 m | 1 |
| pines-003 | A | (-105.75, -77.25; 3.38) | (-104.75, -76.75; 3.33) | 6.91 m | 0.83 m | 1.12 m | +6.09 m | 2 |
| pines-004 | A | (-121.75, -91.25; 6.23) | (-120.75, -90.75; 5.92) | 6.91 m | 0.90 m | 1.12 m | +6.02 m | 1 |
| pines-005 | A | (-74.25, -5.25; 2.57) | (-73.25, -5.25; 2.76) | 6.41 m | 0.72 m | 1.00 m | +5.69 m | 1 |
| pines-006 | A | (63.25, 65.75; 6.43) | (62.75, 66.75; 6.61) | 6.50 m | 0.83 m | 1.12 m | +5.67 m | 2 |

All six top cases are Category A. None has an exporter clearance blocker or a player-capsule blocker at a candidate cell. Their cyan tracks touch the candidate patches, but the patches are small (1-4 cells) and the walks are short (0.45-0.90 m). The server detours are 6.4-9.4 m, so these are genuine grid/graph-detour discontinuities.

Image review (the case cards are overlays on the 502x502, 0.5 m/px minimap, so sub-metre obstacle assessment is limited):

- **pines-001** — open ground; the four red cells lie beside A/B and the orange route loops around them. The cyan track crosses the patch. This is the strongest and most defensible finding.
- **pines-002** — the single-cell patch visibly coincides with a small dark canopy/prop-like feature in the 2D card. Both capsule probes are clear at that cell, so it may be visual canopy or map shading, not collision. This is the only top-six case with a visible feature at the patch; check it in 3D before treating it as an open-ground gap.
- **pines-003 / pines-004 / pines-005** — open ground; the red cells are between A/B and the server route loops around them. Dark tree/rock shapes are nearby but not on the cyan track. These look defensible as Category A server-only gaps.
- **pines-006** — open ground, two red cells at the edge of the A/B pair; the track enters the patch. Its measured client-navmesh gap is exactly 0.5 m, the Category A threshold, so it is at the boundary of the classification but still A.

Primary clean findings for review: **pines-001, pines-003, pines-004, pines-005** (and pines-006 with the 0.5 m tolerance caveat). **pines-002** is the largest detour but needs the 3D check described above.

## Rejected candidates

The report lists all 42 with reasons. Summary:

- **40 failed the direct walk** (ended 0.40-6.38 m from B or got stuck). The largest rejected detours by straight-line extra were cluster 165 at A (42.75, 8.75) / B (43.75, 9.75) (+4.59 m; ended 1.53 m from B and never entered the patch), cluster 29 at A (-15.25, -36.75) / B (-15.75, -38.75) (+4.56 m; ended 2.06 m from B and never entered the patch), cluster 127 at A (27.25, -32.25) / B (25.75, -32.25) (+3.41 m), and clusters 85, 101 and 144 at +4.13 m each. Three walk-failed candidates also had a server route no longer than the client walk (clusters 133, 55, 86).
- **2 passed the direct walk but never entered the missing patch**: cluster 110 at A (43.75, 9.75) / B (42.75, 11.25) and cluster 82 at A (19.25, -12.75) / B (18.75, -11.25). These were rejected by the patch-entry requirement, not by weakness of the walk.
- The remaining rejections are walk failures in the 1.3-2.7 m straight-line-extra range; the full ordered table with reasons is in `index.md` and `pines_accepted.json` (`rejected`).

## Structural findings

### Navigation links and stitching

`backend_v2/maps/pines.nav` exports **0 navigation links**. The live client navigation mesh nevertheless consists of **12 polygon components** (14,573 polygons in the main component plus 11 small islands: one 10-polygon, one 4-polygon, and nine 2-polygon components). The production client stitches them at runtime: every stage logs `NAV_STITCH parts=12 links=11 unreached=0`.

The server exporter deliberately clears link records for this map (`tools/export_navigation.gd`: `if region in ["sobioor","pines"]: links.clear()`), so those 11 client links never reach the server and the server pathfinder would not use them anyway. The 11 client islands match, one-for-one by bounds, the 11 "large client-navigation areas with no server node contact" in `pines_structure.json` (120-176 half-metre cells each):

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

The server graph has no node in or immediately beside these islands (within one cell and 0.95 m vertically). The client can reach them only through its stitched links, so the server cannot route to or from them. This is a structural gap independent of the 131 local A/B cases. If these islands are intended walkable space, the server is missing them; if they are padding or accidental navmesh fragments, the client is permitting access to them.

### Local gaps

The 131 accepted cases are local server-graph holes on the main client-navmesh component. No missing patch was caused by an exporter clearance blocker at the top cases; the cause line for those points to sampling, scanline connectivity, height selection, or an internal graph seam. Only **pines-120** has an exporter clearance blocker at its single missing cell (`Solid_SM_Town_Props_t1_0`).

### False-positive watch list

These are not Category B and remain Category A by the harness definition, but they deserve human review:

- **32 accepted cases (62 missing cells) have at least one candidate cell where the full player-capsule probe intersects collision.** The top affected cases are pines-008 (walk extra +4.26 m; 2/2 cells blocked), pines-009 (+4.02 m; 2/2), pines-010 (+3.88 m; 1/2), pines-011 (+3.82 m; 3/3) and pines-014 (+3.24 m; 3/3). The 2D cards for pines-008 and pines-009 show open ground at the red patch, so the capsule hit may come from overhead foliage, a steep slope edge, or an obstacle at the cell centre rather than a visible building. Because the walk only has to pass within 0.40 m of the cell centre, these should not be treated as clean server-side gaps until the 3D review confirms the patch is open.
- **1 accepted case has an exporter-capsule blocker**: pines-120 at A (47.75, 18.25) / B (46.75, 17.75), +1.53 m vs client walk, blocked by `Solid_SM_Town_Props_t1_0`. This is a clearance mismatch (the shorter exporter capsule rejects a cell the taller/player capsule passes), not necessarily a defect.
- The six high cases pines-001..pines-006 have no player-capsule or exporter-capsule blockers. Their cards were checked; only pines-002 has a dark feature at the patch.

## Harness and data problems

- **`user://` writes are blocked in this worker sandbox**: Godot logs `Cannot create file 'user://region_cache/pines.scn' / '..._nav.res'` and cannot rotate `user://logs/godot.log`. This did not stop the pipeline. The navmesh export reached the new production-readiness gate and exported 14,605 polygons / 8,736 vertices; the physical, walk, and probe stages all loaded a production navmesh with the same polygon/vertex counts. Because `--no-nav-cache --no-stitch-cache` is used for the capture, the failed cache save is not part of the result. It is an environment limitation, not a pines data error.
- The report-only clearance-cause lookup was fixed by the parent after the main run; I reran `bash .path_audit/run_map.sh pines report`. The corrected cause for pines-120 now names `Solid_SM_Town_Props_t1_0`; the other cause lines remain sampling/seam/shape statements where no exporter blocker exists.
- Do not use the log line `NAV_LINKS links=0` as a client link count: `scripts/game_controller.gd:493` prints that literal. The real client stitch count is the `NAV_STITCH parts=12 links=11` line; the server `.nav` genuinely has 0 links.
- No other harness failure was observed. The required `server-only == 0` check passes.

## Output paths

- `.path_audit/report/pines/index.md`
- `.path_audit/report/pines/pines_accepted.json`
- `.path_audit/report/pines/cases/*_overview.png`, `*_detail.png`, `*.json`
- `.path_audit/report/pines/pines_missing_probe.json`
- `.path_audit/pines_candidates.json`
- `.path_audit/pines_server_routes.json`
- `.path_audit/pines_walk_all.json`
- `.path_audit/pines_structure.json`
- `.path_audit/pines_diff.json`
- `.path_audit/pines_navmesh_export.log`, `pines_validate.log`, `pines_missing_probe.log`, `pines_run.log`

No fixes were made.

## Appendix: all rejected candidates

Coordinates are (x, z); extra is server route length minus the straight A-B line (the rejection decision uses the actual client walk instead).

| # | Cluster | A (x, z) | B (x, z) | Extra vs line | Reasons |
| ---: | ---: | --- | --- | ---: | --- |
| 1 | 165 | (42.75, 8.75) | (43.75, 9.75) | 4.59 | direct walk failed; ended 1.53 m from B; direct walk never entered the missing patch |
| 2 | 29 | (-15.25, -36.75) | (-15.75, -38.75) | 4.56 | direct walk failed; ended 2.06 m from B; direct walk never entered the missing patch |
| 3 | 85 | (-22.75, -91.25) | (-24.25, -90.75) | 4.13 | direct walk failed; ended 0.77 m from B |
| 4 | 101 | (59.25, 113.25) | (58.75, 114.75) | 4.13 | direct walk failed; ended 1.29 m from B |
| 5 | 144 | (120.25, -97.25) | (118.75, -96.75) | 4.13 | direct walk failed; ended 0.90 m from B |
| 6 | 127 | (27.25, -32.25) | (25.75, -32.25) | 3.41 | direct walk failed; ended 1.41 m from B; direct walk never entered the missing patch |
| 7 | 133 | (-24.75, -108.25) | (-23.25, -108.75) | 3.13 | direct walk failed; ended 1.17 m from B; server is not longer than the real client walk (-8.73 m) |
| 8 | 26 | (-9.75, 56.25) | (-11.25, 58.25) | 3.00 | direct walk failed; ended 1.41 m from B |
| 9 | 37 | (64.25, -96.75) | (62.75, -94.75) | 2.71 | direct walk failed; ended 1.36 m from B |
| 10 | 17 | (10.75, -97.75) | (9.75, -90.75) | 2.64 | direct walk failed; ended 6.38 m from B; direct walk never entered the missing patch |
| 11 | 69 | (88.75, -95.75) | (87.25, -94.25) | 2.59 | direct walk failed; ended 1.61 m from B |
| 12 | 96 | (41.25, -2.25) | (41.75, -0.75) | 2.42 | direct walk failed; ended 1.25 m from B; direct walk never entered the missing patch |
| 13 | 100 | (-113.25, 76.25) | (-114.75, 76.75) | 2.42 | direct walk failed; ended 1.72 m from B |
| 14 | 106 | (-62.75, 60.75) | (-64.25, 61.25) | 2.42 | direct walk failed; ended 1.19 m from B |
| 15 | 142 | (67.75, -91.75) | (66.75, -90.25) | 2.40 | direct walk failed; ended 1.08 m from B |
| 16 | 164 | (-25.25, 9.25) | (-24.25, 9.75) | 2.38 | direct walk failed; ended 1.05 m from B; direct walk never entered the missing patch |
| 17 | 39 | (59.75, -60.75) | (57.75, -60.25) | 2.15 | direct walk failed; ended 1.80 m from B; direct walk never entered the missing patch |
| 18 | 47 | (-69.25, -103.75) | (-67.25, -103.25) | 2.15 | direct walk failed; ended 0.76 m from B |
| 19 | 48 | (107.75, -115.75) | (109.75, -115.25) | 2.15 | direct walk failed |
| 20 | 65 | (-92.75, -66.75) | (-90.75, -66.25) | 2.15 | direct walk failed; ended 0.81 m from B |
| 21 | 68 | (56.25, -123.75) | (56.75, -121.75) | 2.15 | direct walk failed; ended 1.01 m from B |
| 22 | 97 | (99.75, 2.25) | (100.25, 3.75) | 2.13 | direct walk failed; ended 0.63 m from B |
| 23 | 177 | (66.25, 102.75) | (66.75, 103.75) | 2.09 | direct walk failed; ended 0.49 m from B |
| 24 | 160 | (-19.25, -17.75) | (-19.25, -16.75) | 2.00 | direct walk failed; ended 0.43 m from B |
| 25 | 110 | (43.75, 9.75) | (42.75, 11.25) | 1.70 | direct walk never entered the missing patch |
| 26 | 64 | (-32.25, -17.25) | (-31.25, -16.25) | 1.59 | direct walk failed; ended 1.27 m from B; direct walk never entered the missing patch |
| 27 | 30 | (-33.25, -23.75) | (-32.75, -26.25) | 1.45 | direct walk failed; ended 2.14 m from B |
| 28 | 36 | (56.25, -12.75) | (58.75, -12.25) | 1.45 | direct walk failed; ended 0.80 m from B |
| 29 | 34 | (111.75, 113.25) | (112.25, 115.25) | 1.44 | direct walk failed |
| 30 | 44 | (41.75, 75.25) | (43.75, 75.75) | 1.44 | direct walk failed; ended 1.48 m from B |
| 31 | 55 | (80.25, 79.75) | (78.25, 79.25) | 1.44 | direct walk failed; ended 1.88 m from B; direct walk never entered the missing patch; server is not longer than the real client walk (-1.94 m) |
| 32 | 58 | (64.75, 8.75) | (62.75, 9.25) | 1.44 | direct walk failed; ended 1.02 m from B |
| 33 | 82 | (19.25, -12.75) | (18.75, -11.25) | 1.42 | direct walk never entered the missing patch |
| 34 | 86 | (-106.75, 50.75) | (-107.25, 52.25) | 1.42 | direct walk failed; ended 1.35 m from B; server is not longer than the real client walk (-1.98 m) |
| 35 | 94 | (103.25, -9.75) | (104.75, -9.25) | 1.42 | direct walk failed; ended 0.51 m from B |
| 36 | 99 | (20.75, -53.75) | (22.25, -53.25) | 1.42 | direct walk failed; ended 0.73 m from B |
| 37 | 118 | (-67.25, -112.75) | (-65.75, -112.25) | 1.42 | direct walk failed; ended 0.97 m from B |
| 38 | 135 | (-89.25, -42.75) | (-87.75, -42.25) | 1.42 | direct walk failed; ended 0.92 m from B |
| 39 | 138 | (-112.75, 90.75) | (-114.25, 91.25) | 1.42 | direct walk failed; ended 0.99 m from B |
| 40 | 98 | (18.25, 9.75) | (17.75, 10.75) | 1.38 | direct walk failed; ended 0.40 m from B |
| 41 | 163 | (-0.75, -30.75) | (0.25, -30.25) | 1.38 | direct walk failed; ended 1.40 m from B; direct walk never entered the missing patch |
| 42 | 167 | (-11.75, 70.25) | (-12.75, 71.25) | 1.29 | direct walk failed; ended 1.46 m from B |
