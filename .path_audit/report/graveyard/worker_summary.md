# graveyard navigation audit — worker summary

Read-only audit of `graveyard` using the corrected `.path_audit/run_map.sh graveyard all` (production navmesh readiness, no `--nopop`, production static services/furniture retained, Recast 0.80 m vertical matching). The pipeline completed with exit 0. The report stage was rerun after the parent fixed the probe-lookup bug (it previously indexed probes by x only and hid clearance blockers); counts are unchanged and the corrected likely-cause lines are used below. No map, navigation, script, asset, or harness files were modified.

## Counts and flow

| Item | Count |
| --- | ---: |
| Candidates from the corrected client-navmesh/server diff | **87** |
| Accepted by the full test (3D arrival, no fall, patch entry, server longer than client walk by >0.25 m) | **45** |
| Validated-but-rejected | **42** |
| High / medium / minor (priority from server-extra vs *actual client walk*) | **6 / 15 / 24** |
| Category A (direct walk stays on client navmesh, track gap ≤0.5 m) | **44** |
| Category B (direct walk also crosses a client-navmesh hole, track gap >0.5 m) | **1** |

Flow: **87 candidates → 45 accepted → 42 rejected**.

Coverage diff after correction: 176,774 client navmesh cells, of which **1,762** have no server node at the 0.80 m tolerance (170 XZ components). The reverse direction has the 2 server-only cells documented below.

## Coverage mismatch — 2 server-only nodes (not zero)

**`server-only = 2` of 175,014 server nodes.** They are a localized client-navmesh hole, not a broad tolerance failure:

| Cell (x,z) | World x, z | Server y | Client navmesh | Physical ground |
| --- | --- | ---: | --- | ---: |
| (-106, 214) | -52.75, 107.25 | -0.106 | none at this cell | -0.106 |
| (-105, 215) | -52.25, 107.75 | -0.072 | none at this cell | -0.072 |

Neighbouring client navmesh cells are covered at y≈0.27 (e.g. (-106,215) and (-107,214)); physical ground under the two cells is -0.106/-0.072. So the client navmesh has a small local hole around x≈-52.5, z≈107.5, and two server nodes sit inside it. These nodes cannot appear in the candidate list because discovery starts from client-navmesh cells absent from the server (the reverse direction), so they are excluded from the candidate-detour analysis. This is the only residual server-only mismatch in the map; the parent confirmed it is a localized client-navmesh-hole/server-node mismatch, not a tolerance or harness failure.

## Top accepted cases (6 high + the 1 Category B)

All high cases are Category A; the only B case is medium. Coordinates are (x, z; y); “extra” is server route minus actual client walk. “Likely cause” is the corrected probe text.

| Case | Class | A | B | Server | Client walk | Extra | Cells | Image / cause assessment |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| graveyard-001 | A | 99.75, -104.75; 2.49 | 100.25, -108.25; 3.69 | 33.12 m | 3.30 m | **+29.8 m** | 111 | Long red rim strip along the edge of a large dark building/plot; cyan follows the red strip, not the dark interior; orange goes around. No exporter clearance blocker → sampling/connectivity/height/seam. Real 52-frame walk enters 4 cells. **Height-layer caution below.** |
| graveyard-002 | A | -18.25, -42.25; -0.06 | -17.25, -41.75; -0.04 | 25.86 m | 0.83 m | **+25.0 m** | 7 | Red 3.5 m strip along a building edge at a path corner. Cyan stays on the beige path and its centre enters 1 red cell; orange loops 25 m around the building. No clearance blocker → sampling/seam. Defensible server-only corner gap, though only the corner cell is used. |
| graveyard-003 | A | -23.75, -100.25; 1.34 | -22.25, -100.25; 1.20 | 17.45 m | 1.23 m | **+16.2 m** | 3 | Red patch on the rim of a dark channel/building edge; cyan follows the rim over the red cells; server route goes around. Exporter capsule rejects 1/3 cells; the rest are sampling/connectivity/height. Clean and consistent. |
| graveyard-004 | A | 46.25, -4.75; 0.10 | 45.75, -4.25; 0.08 | 12.12 m | 0.45 m | **+11.7 m** | 3 | Corner-cut at a path junction between dark buildings. Cyan is a short diagonal on the beige corner; red strip lies just east. No blocker → sampling/seam. Track centre does **not** enter a missing cell (nearest centre 0.35 m; accepted by the 0.4 m threshold). |
| graveyard-005 | A | 34.75, 114.75; 0.05 | 34.25, 115.75; 0.05 | 7.91 m | 1.07 m | **+6.8 m** | 3 | Inside building corner/intersection. **Exporter clearance blocks all 3 cells (Solid_SM_Buildings_t1_3) while the real player capsule fits** → clearance mismatch. Cyan curves around the corner on the beige side; track centre does **not** enter a missing cell (nearest 0.34 m). |
| graveyard-006 | A | 33.75, 108.25; 0.05 | 32.75, 109.25; 0.05 | 7.41 m | 1.46 m | **+6.0 m** | 3 | Narrow building-edge passage/row. **Exporter clearance blocks all 3 cells (Solid_SM_Buildings_t0_3, Solid_SM_Buildings_t1_3) while the player capsule fits** → clearance mismatch. Track centre does **not** enter a missing cell (nearest 0.35 m). |
| graveyard-007 | **B** | -12.25, -30.75; 0.04 | -25.25, -35.75; 0.22 | 18.12 m | 13.90 m | **+4.2 m** | 137 | Cyan walks a ~14 m diagonal straight across a large dark region with a 2.0 m client-navmesh gap; orange follows the beige path around it. 4/137 cells exporter-blocked; the rest are sampling plus the client-side hole. See Category B note. |

### Category B note (graveyard-007)

This is the only accepted B case and the only one that visibly leaves the client navmesh. The cyan track cuts diagonally across a large dark region; the client navmesh gap along the track is 2.0 m, while the A–B straight line crosses the missing patch (11 cells along the sampled line; the harness counts 3 patch contacts for the track) and the server route goes around the region. The minimap alone does not identify the feature as a tree, building, or water, but the region is large and the client walk is 13.9 m across ground the client navmesh does not fully cover. Treat this as a permissive client-collision/client-navmesh crossing needing 3D review, not as a clean server-only defect. It is still a valid WASD-versus-server detour and is reported separately, not dropped.

### Category A caveats

- **graveyard-001 height layer:** at A the client track starts at y≈3.04 while the nearest baked client-navmesh height is 2.67; the physical raster has two stacked surfaces there (3.034 and 2.49). The walk may be on the top of a low wall/ledge rather than the same surface as the server node. It is Category A by xz navmesh coverage (gap 0.00 m) and does reach B in 3D, but the 3D render should confirm the surface.
- **graveyard-004/005/006 (and graveyard-014/015/016/036)** are accepted even though the walk-track centre never lies inside a candidate missing cell. Their nearest missing-cell centres are 0.34–0.35 m away (0.26 m for 036); the harness’s 0.4 m centre-distance threshold accepts this graze. The straight A–B segment does cross the patch and the server detour is real, so they remain server-side corner/edge gaps, but the client walk itself only uses the patch edge. In 005/006 the exporter clearance mismatch is the direct reason the server lacks those edge cells.
- The top patches sit at narrow edges of dark building/plot footprints and path corners on the minimap. The corrected probe found **no exporter clearance blocker** for 001, 002, 004, 008, 009 and **partial/all blockers** for 003, 005, 006, 007. For the no-blocker cases the data points to navmesh sampling/scanline/height/graph seams; for 005/006 it is a clearance mismatch (exporter capsule radius 0.34 m vs player radius 0.30 m; exporter capsule height 1.38 m vs player 1.70 m). The data does not establish intent for either.

No top server route visibly cuts through a tree, building, furniture, water, or roof on the cards inspected; the orange routes stay on the beige corridors around the dark building footprints. The client walks in the top A cases stay on the beige path or the red rim strip. The exception is the B case 007 described above.

## Rejected candidates — 42

All 42 had `walk_ok = false`; 33 also never entered the missing patch, 8 dropped below the endpoint floor, and 3 had a server route shorter than the client walk. Top rejects by line-based detour:

- cluster 8: A (98.75, -120.75, 1.34) / B (100.25, -118.75, 0.38), +24.8 m — walk failed, ended 2.71 m from B, dropped below endpoint floor.
- cluster 7: A (119.25, -87.25, 2.44) / B (118.75, -88.75, 3.4), +19.1 m — walk failed, ended 5.97 m from B, fell.
- cluster 87: A (-36.25, 110.25, -0.34) / B (-34.75, 111.25, 0.78), +13.4 m — walk failed, ended 2.96 m from B, fell, never entered patch.
- cluster 71: A (-32.25, -14.75, 0.07) / B (-31.25, -14.75, 0.52), +8.8 m — walk failed, ended 0.96 m from B, never entered patch.
- cluster 89: A (-18.25, 111.25, 0.02) / B (-19.75, 111.75, 0.73), +7.4 m — walk failed, ended 2.87 m from B, fell, never entered patch.
- cluster 20: A (-63.75, 95.25, 0.33) / B (-63.25, 90.75, 0.04), +6.2 m — walk failed, ended 1.90 m from B, fell.
- cluster 86: A (-99.75, -63.25, 0.05) / B (-99.75, -62.25, 0.05), +4.8 m — walk failed, ended 0.99 m from B, never entered patch.

The full 42-entry list with coordinates and every recorded reason is in `index.md` under “Rejected candidates”. The dominant rejection mode is the real controller failing to reach B or falling, not the older same-side/no-entry artifact.

## Structural findings

- **Coverage diff:** 1,762 client-navmesh-only cells (170 XZ components) versus 2 server-only nodes (above).
- **Exported navigation links:** the server `.nav` contains **1** link: (-76.5, -32.25, 0.405) ↔ (-76.25, -33.5, 0.405), bidirectional. The client bake still reports `NAV_STITCH parts=2 links=1`, so the client mesh is stitched across that seam. The server parses the link but does not use it in pathfinding.
- **Client-navigation area with no server node contact:** one cluster ≥20 cells — **20 cells**, x -78.5..-76.5, z -32.5..-28.5, y 0.31..0.41. One endpoint of the single link lies on its south-east edge. This small (~2×4 m) island is therefore reachable to the client through the stitch link but unreachable to the server pathfinder. It is the only such cluster and the map depends on the ignored link for it.
- Missing-cell probe: 490 cells, **14 export-blocked** and **140 player-blocked**. Clearance explains a minority of the accepted patches; the rest are sampling/connectivity/height/seam or, for 005/006, a radius mismatch at building corners.

## Harness / data problems hit

1. **Residual server-only = 2** (documented above). Not zero; localized to the small client-navmesh hole at x≈-52.5, z≈107.5. Per the brief this was flagged rather than treated as success; the parent confirmed it is a local hole/server-node mismatch, not a broad tolerance failure.
2. **Patch-entry threshold is a 0.4 m centre distance, not strict cell membership.** Seven accepted cases (graveyard-004, -005, -006, -014, -015, -016, -036) have tracks whose centre never enters a missing cell, only grazing within 0.34–0.35 m (0.26 m for 036). A 0.3 m player capsule overlaps the cell, so this may be intentional, but the top high cases 004–006 are affected and should be reviewed if strict “centre enters the patch” is required.
3. **Category A boundary is a 0.5 m track gap.** graveyard-008 and -009 are recorded with a 0.50 m client-navmesh gap and still classified A; B requires >0.5 m. That is the harness’s current definition, not a failure, but the A/B split is sensitive to this threshold.
4. **`graveyard-001` height-layer ambiguity** (track 0.35 m above the baked navmesh at A; physical raster shows two stacked surfaces). This can make a wall/ledge-top walk look like a clean navmesh walk. Needs 3D confirmation.
5. **Report-only probe-lookup bug** initially indexed missing-cell probes by x alone, so every clearance blocker read as absent. The parent fixed it and `run_map.sh graveyard report` was rerun; the causes above are from the corrected report. Counts did not change.
6. **Godot `user://` cache/log errors during the run:** `ERROR: Cannot create file 'user://region_cache/graveyard.scn'` and `.../graveyard_nav.res'`, plus `Failed to open 'user://logs/...'`. This looks like concurrent workers sharing `user://`; the export still completed with 8,987 polygons / 6,058 vertices and the pipeline exited 0. Worth rechecking in a serial run, but it did not change the captured mesh in this run (same polygon/vertex counts as the production export used for the diff).
7. **Category B visual caution:** graveyard-007’s cyan track crosses a large dark region with a 2.0 m client-navmesh gap. The minimap alone cannot identify the feature; the 3D render should determine whether it is an open courtyard or a non-walkable roof/pit/plot. This is the main false-positive risk among accepted cases.

## Evidence paths

- `.path_audit/report/graveyard/index.md`
- `.path_audit/report/graveyard/graveyard_accepted.json` (45 accepted, 42 rejected)
- `.path_audit/report/graveyard/graveyard_missing_probe.json`
- `.path_audit/report/graveyard/cases/graveyard-*.json`, `*_overview.png`, `*_detail.png`
- `.path_audit/graveyard_candidates.json`, `graveyard_server_routes.json`, `graveyard_walk_all.json`, `graveyard_structure.json`, `graveyard_diff.json`
- `.path_audit/graveyard_diff.png`, `graveyard_struct_overview.png`
- Logs: `.path_audit/graveyard_*.log`
