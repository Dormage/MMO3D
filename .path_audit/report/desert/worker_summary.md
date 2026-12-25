# desert navigation audit — worker summary

Read-only audit of `desert` using `bash .path_audit/run_map.sh desert all`. The pipeline completed with exit code 0 and `server-only` is **0**, so the stop condition passed. No maps, `.nav` files, assets, scenes, scripts, or harness code were modified. The report-only pass was rerun after the parent's `write_report.py` probe-key fix (`bash .path_audit/run_map.sh desert report`); counts are unchanged and the corrected per-cell probe lookup was used.

## Counts

| Item | Count |
| --- | ---: |
| Candidate clusters produced by the coverage/case finder | 8 |
| Accepted by the direct-walk + server-route test | 5 |
| Rejected by that test | 3 |
| High / medium / minor (priority from server detour vs real client walk) | 0 / 0 / 5 |
| Category A / Category B (harness classification) | 5 / 0 |
| Server-only nav graph cells (server node not covered by client navmesh) | 0 |
| Navmesh-only client cells (client navmesh not represented in server graph) | 1983 |
| Exported server navigation links | 0 |

All five accepted detours are small; the maximum server-vs-walk extra is +1.39 m. There are no high or medium cases on this map.

Review qualification: cases `desert-001` through `desert-004` survive a height-aware check. **`desert-005` is flagged below as a probable harness false positive**, so the effective count of clean Category A cases is **4**, with 1 accepted case that should not be counted as demonstrated.

## Top cases and image review

Top accepted cases by server detour vs real client walk:

1. **desert-001** — A (16.25, 94.25, y −3.80) to B (16.75, 93.25, y −3.80); server 2.50 m, client walk 1.11 m, **+1.39 m**; one missing 0.5 m cell.
   The cell is at a corner of the tan perimeter around a small isolated house in the southern open desert (z≈94). The overview/detail cards show the square house footprint, the red cell at the corner, the cyan track cutting the corner on the tan border, and the orange server route looping around. The images make sense and do **not** show the walk crossing the dark house interior. The walk stays at y≈−3.79 on a physical floor of −3.80. Clean Category A, but tiny.
2. **desert-002** — A (−14.75, 94.25, y −3.80) to B (−14.25, 93.25, y −3.80); server 2.50 m, client walk 1.11 m, **+1.39 m**; one missing cell.
   Mirror of 001 at a second small house corner in the south (x≈−15, z≈94). The cards again show the corner red cell, the cyan corner cut, and the orange loop. Images make sense; no building/tree/furniture overlap visible. Clean Category A.
3. **desert-003** — A (15.75, 79.25, y −3.80) to B (16.75, 79.25, y −3.80); server 2.00 m, client walk 0.70 m, **+1.30 m**; one missing cell.
   The cell is on the south edge of the tan path around a small house (x≈16, z≈79). The cards show the red cell in the narrow perimeter strip, the cyan walk along it, and the orange route bowing around it. Images make sense. Clean Category A.
4. **desert-004** — A (51.25, −34.25, y −3.82) to B (51.25, −32.75, y −3.82); server 2.50 m, client walk 1.21 m, **+1.29 m**; two missing cells.
   This is the cleanest visual case: the two red cells sit in the middle of an open tan path on the eastern perimeter, the cyan track runs straight through them, and the orange server route detours to one side of the path. Images make sense; it is open ground/path, not a doorway or building edge. Clean Category A.
5. **desert-005** — A (−31.75, −51.75, y −3.75) to B (−30.25, −51.75, y −3.75); server 2.50 m, client walk 1.71 m, **+0.79 m**; five missing cells.
   **Flagged false positive.** The five red cells are a raised patch on the south edge of a narrow tan path. The real client track stays at y≈−3.74 (the lower path), while the missing cells' physical floors are −3.02 to −3.11 and their navmesh heights are −2.72 to −2.95 (the physical floor is 0.63–0.72 m above the walk). The track is 0.38–0.80 m horizontally from the cell centres and never climbs onto the patch. The harness records one "hit" only because `track_hits_patch` accepts an 0.85 m vertical delta between the walk and the navmesh-cell height. The code also reports **2 of 5 cells player-blocked**. The overview/detail cards show the cyan track arcing north of the red patch, not through it. This is a client-navmesh upper ledge/step that the client walk routes around; it is not a demonstrated A-to-B crossing of the missing cells.

No inspected case shows the cyan track crossing a tree, building, furniture, water, or other dark/non-walkable object. The 001–004 tracks are on tan supported ground; 005's cyan is on the lower path rather than on the raised red cells.

## Structural findings and cause evidence

### 1. The missing cells in 001–004 are a server-exporter height-snap failure, not clearance

The client navmesh is the raised Recast surface. In the server's production exporter, `tools/export_navigation.gd` `sample()` casts a floor ray from `pos + 0.36` to `pos − 0.72` and returns `-1` if it misses (`tools/export_navigation.gd:177-187`). The `.nav` nodes are the floor-snapped samples.

The observed numbers match that window exactly:

- For the four clean case cells, the client navmesh is **0.724–0.756 m** above the collision floor (physical raster at −3.80, navmesh at −3.05 to −3.08). Adjacent covered cells reach only 0.715 m.
- In the full raster comparison, server-covered cells never exceed **0.715 m** over their physical floor (212,587 cells checked); cells with an offset **> 0.72 m** are client-only, and there are 192 such client-only cells.
- The independent physical raster says those four cells have standable floor at −3.80, so the floor exists; the exporter's downward ray simply ends about 4–36 mm short of it.

This is a concrete server-data/exporter issue for this map: cells whose Recast surface sits in the 0.72–0.80 m band are visible to the client navmesh and to the audit's 0.80 m coverage test but are dropped by the production exporter before any clearance test. It is consistent with the missing cells being exactly the deepest-offset cells and with the adjacent cells (offset ≤0.715 m) having server nodes. I did not modify the exporter; this is reported as the likely root cause, supported by the code path and the offset distribution.

The same window affects the audit's own missing-cell probe: for 001–004 the probe's `floor_y` is the navmesh height itself (the ray missed the floor), so `export_blocked`/`player_blocked` were evaluated at the navmesh height rather than at the real floor. The report's "No exporter clearance blocker" line is therefore not a meaningful clearance result for those four cases.

### 2. Large client-only area in the centre with only one-sided server contact

The largest physically supported client-only cluster is **436 cells**:

- bbox x −6.0..6.5, z −12.5..1.0 (about 12.5 × 13.5 m), just south of the spawn;
- client navmesh height 0.20–0.62 m, physical floor 0.03–0.48 m;
- only **4 server contact nodes**, all on its north edge at z≈0.5 and y≈0.53.

It produced no A/B case because there are not server contacts on two sides of the patch. On the minimap this is the large dark central footprint; it is more consistent with a building/pavilion interior or a sunken central area than with open plaza. The client navmesh is a single edge-connected component (all 4,352 triangles share edges), so this area is not an isolated client-mesh island. Whether players are intended to enter it needs a human decision; if they are, the server has no nodes inside and cannot route there. This is the largest discrepancy the local case logic misses.

### 3. Zero-server-contact strip along the west side

The report's only ≥20-cell cluster with **zero** server contact is **27 cells**: x −43.5..−42.5, z 18.0..25.5, y≈0.20. It is a 0.5 m-wide, 7.5 m-long strip. It is part of a longer series of navmesh-only strips at the same x, including z −33.5..−31.5, −1.0..6.5, 8.5..16.0 and 29.5..33.5. Across all sizes there are **9 zero-contact clusters containing 94 cells**. The area has stacked physical surfaces (0.09/0.0 and −3.8; roofs up to 8.27 m nearby), so it looks like a narrow edge/ledge along a wall or the town perimeter rather than open plaza. The client navmesh is one connected mesh; the server graph has no nodes along that strip. It is not a local A/B case because there is no two-sided server contact. Needs review to decide whether it is intended walkable space or edge padding/wall geometry.

### 4. Coverage composition

Of the 1,983 navmesh-only cells, **825** also have a standable physical floor at the 0.80 m coverage tolerance; the rest are largely roofs, walls, or unsupported upper surfaces. The 436-cell central patch and some roof/ledge components account for most of those 825. Only 8 clusters met the local two-sided-contact/segment-crossing filter and the detour threshold. The largest raw navmesh-only components (556, 244, 179, … cells) are mostly not walking cases; they do not have the two-sided, physically supported, traversable structure needed for a valid A/B pair.

### 5. Navigation links

**0 links exported.** The navmesh export log reports `NAV_STITCH parts=1 links=0 unreached=0`. The server parses links but does not use them, but this map has none, so there is no link dependency or link-only seam risk.

## Rejected candidates

Three candidate clusters failed the full acceptance test. All failed the direct client walk, so they are not reported as cases:

- **cluster 29** — A (9.25, 76.75, −3.80) / B (8.25, 77.25, −3.71), detour +1.38 m; direct walk failed, ended 1.24 m from B, and never entered the missing patch (player stuck after ~0.27 m).
- **cluster 12** — A (51.25, −29.75, −3.81) / B (51.25, −31.25, −3.82), detour +1.00 m; direct walk failed, ended 1.32 m from B (stuck after ~0.21 m).
- **cluster 27** — A (51.25, −0.25, −3.74) / B (51.25, −1.75, −3.75), detour +1.00 m; direct walk failed, ended 1.45 m from B, and never entered the missing patch (stuck after ~0.05 m).

These are likely narrow/blocked edge cells rather than controller-traversable gaps, but the audit does not probe the rejected patches for clearance or cause.

## Harness / data problems hit

1. **Concurrent `user://` cache error.** The navmesh export logged `ERROR: Cannot create file 'user://region_cache/desert_nav.res'` and the missing probe ended with `ERROR: 1 resources still in use at exit`. The export still completed (4,352 polygons, 2,655 vertices), the probe completed (10 cells), and the harness exited 0. This is the same concurrency artifact seen on graveyard; worth confirming in a serial run.
2. **The missing-cell probe's 1.08 m vertical window is too short for the deepest Recast offsets.** It searches only ±0.36/−0.72 around the navmesh point. For 001–004 the floor is 0.724–0.756 m below, so the probe misses, `floor_y` equals the navmesh height, and the clearance queries run at the wrong height. A deeper window, or snapping to the physical floor first, is needed before the "no clearance blocker" conclusion is trusted.
3. **`track_hits_patch` accepts a different vertical layer.** The 0.85 m height tolerance (combined with 0.40 m horizontal) let `desert-005` count a walk at y −3.74 as touching cells whose floors are −3.02..−3.11. A height-aware test against the cell's physical floor (e.g. 0.3 m) would reject 005. Also, for multi-cell patches one hit is weak evidence; 005 has 5 cells and only 1 tolerance-hit while the walk goes around the patch.
4. **Category A is XZ-only.** The harness's `client_nav_clean` and `track_nav_gap` checks only 2D XZ coverage. That is appropriate for the raised Recast surface when the walk is on the floor, but it does not catch a walk that is on a different layer below the patch. `desert-005` is XZ-clean yet is not on the patch floor.
5. **Structure report completeness.** `structure.py` only reports zero-contact clusters of at least 20 cells. It therefore hides the other 8 zero-contact clusters (94 cells total) and the large 436-cell one-sided-contact patch. The summary above recovers those with an independent post-check, not by changing the harness.
6. **The missing probe only covers accepted cases.** The rejected patches and the large 436-cell central patch have no clearance/cause probe. That limits what can be concluded about those areas.
7. **Correction lookup took effect but did not change desert's cause text.** After the parent's fix, the report still says "No exporter clearance blocker" for 001–004 because the probe ray missed the floor; the corrected lookup is not the issue. Counts did not change.

## Verdict

The map passes the `server-only` gate (0) and the harness exited cleanly. The five accepted cases are all minor detours; four (001–004) are genuine small server-only cells caused by the production exporter's 0.72 m floor-snap range versus Recast offsets up to 0.76 m. `desert-005` is a harness false positive under height-aware review and should not be counted as demonstrated. The two structural items that need human attention are the 436-cell central client-only area with only one-sided server contact, and the zero-contact west-side strip/edge (94 cells across 9 clusters). There are no exported navigation links.

## Evidence paths

- `.path_audit/report/desert/index.md`
- `.path_audit/report/desert/desert_accepted.json`
- `.path_audit/report/desert/desert_missing_probe.json`
- `.path_audit/report/desert/cases/desert-*.json`, `*_overview.png`, `*_detail.png`
- `.path_audit/desert_candidates.json`, `desert_diff.json`, `desert_structure.json`
- `.path_audit/desert_server_routes.json`, `desert_walk_all.json`
- `.path_audit/desert_physical.tsv`, `.path_audit/desert_bounds.txt`
- Logs: `.path_audit/desert_*.log`
- Supplemental inspection crops written only under `.path_audit/`: `desert_minimap.png`, `desert_center_crop.png`, `desert_nocontact_crop.png`
