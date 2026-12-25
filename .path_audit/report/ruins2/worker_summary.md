# ruins2 — navigation audit worker summary

**Run:** `export PATH="$HOME/.cargo/bin:$PATH"; bash .path_audit/run_map.sh ruins2 all`, from the repository root, all stages, exit 0. Production flags were used (`--temporary-bag --rebake --no-nav-cache --no-stitch-cache`); **no `--nopop` was passed**. The production-readiness gate passed in both the walk and missing-cell runs (`SHIPPED_NAV polygons=8507 vertices=5600`; `NAV_STITCH parts=1 links=0`; static `NAV_SOLIDS cells=7415`; `AUDIT_DYNAMIC disabled=67`). The ruins2 town services (`MarraNinekeys` at `(4, 2.45, -21)` and the smuggler camp) were therefore present during validation. No accepted case is at the city centre or at the Marra/smuggler geometry; all accepted cases are in the outlying roads/cemetery/lava-side terrain.

**Shipped navigation map:** `backend_v2/maps/ruins2.nav`
**SHA-256:** `0b21700c84a47180a5ee26646605c3c536a1729843329a2bd3a615899d531543`

## Counts

| Item | Count |
| --- | ---: |
| Candidates evaluated | 61 |
| Accepted | 30 |
| Rejected | 31 |
| High / Medium / Minor | 1 / 5 / 24 |
| Category A / Category B | 30 / 0 |
| Server-only cells | 0 |
| Client-navmesh-only cells | 521 (of 200,389 client-navmesh cells; 199,872 server nodes) |
| Physically supported navmesh-only cells | 253 |
| Missing-cell probes (accepted cases) | 55 cells: 2 exporter-blocked, 1 player-blocked |
| Exported navigation links | 0 |
| Large no-contact client-nav clusters (structure check, ≥20 cells, zero contacts) | 0 |

The server graph is a zero-mismatch subset of the current client navmesh. The pipeline failed no stage; waits on the heavy limiter were expected and did not affect results.

## Top cases (all confirmed from the case cards)

| Case | A (x, z; y) | B (x, z; y) | Server | Client walk | Extra vs walk | Cells | Class | Feature |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| ruins2-001 | 88.25, 43.75; 4.14 | 89.25, 44.25; 3.78 | 6.33 m | 0.89 m | +5.44 m | 3 | A | Inside corner/gap at a path junction in outlying terrain (east). |
| ruins2-002 | -75.25, 77.75; -1.38 | -76.25, 79.25; -1.53 | 5.21 m | 1.53 m | +3.68 m | 10 | A | Centre of a looped path spur / turnaround bulb (south-west). |
| ruins2-003 | 102.25, -62.25; 2.23 | 103.25, -63.25; 2.23 | 4.00 m | 1.15 m | +2.85 m | 2 | A | Narrow gap between cemetery gravestones (Grave_018/Grave_019). |
| ruins2-004 | -72.25, -61.25; 1.84 | -71.25, -60.75; 1.39 | 3.50 m | 0.89 m | +2.61 m | 4 | A | Path bend/turnout, south-west terrain. |
| ruins2-005 | 106.25, -119.25; 1.63 | 107.75, -119.25; 2.08 | 3.50 m | 1.32 m | +2.18 m | 3 | A | Narrow path neck/pinch; nearest named feature is `Lava_Ribbon_02_GT` about 8 m away. |

**Do the images make sense?** Yes. In each detail card the cyan direct track joins A and B through or immediately beside the red missing cells, and the orange server route detours around the red patch. The designs match the wider overview:

- **001:** the red L-shaped patch sits on the inside corner between two tan path arms; the client cuts the corner while the server loops around the outside. The 3 patch cells pass both the exporter and player capsule probes. No doorway or solid object is indicated.
- **002:** the red 10-cell patch is at the middle of a bulb-shaped path spur; the client crosses the bulb and the server goes around its rim. No collision blockers.
- **003:** the cyan track is just beside a gravestone, not through it. Details in the caveat below.
- **004:** the client cuts a path bend; the server follows the outside of the bend. No collision blockers.
- **005:** the patch is a narrow neck in a path, with dark terrain on both sides; the client crosses and the server makes a rectangular detour. No collision blockers.

The top cases are clean **Category A** gaps by the harness definition. Two caveats:

1. **ruins2-003 passes through a cemetery gap, but one of its two missing cells is over `Cemetery_Grave_019`.** The missing-cell probe finds that cell both **exporter-blocked and player-blocked** (a real gravestone). The walk's closest approach to that cell centre was 0.76 m; it hit 1/2 cells, and that hit was the open cell (0.06 m from its centre). The case is therefore not a walk through a gravestone, but the server-side hole partly overlaps a non-walkable grave and the client navmesh is permissive there. Flag for human review.
2. **ruins2-001, 003 and 011 are at the Category A/B threshold** with a `client_nav_gap_m` of exactly 0.50 m; the other 27 accepted cases are 0.00 m. The harness treats ≤0.50 m as A. The track briefly grazes a cell outside the client navmesh, but there is no multi-cell client-side hole. If a stricter A definition is wanted, these three are borderline rather than clean.

No accepted case shows the direct walk crossing a tree, building, furniture, water, or other collision-blocked object in the probed cells. The only blocked accepted cells are:

- **ruins2-003** — Grave_019 cell, avoided by the walk as described above;
- **ruins2-020** — one cell over/next to `Cemetery_Planting_GT`, exporter-blocked but **player-blocked = false**; the real player crosses it, so this is a clearance-capsule mismatch rather than a non-walkable-object crossing.

The remaining 53 accepted cells have no exporter or player blockers.

## Rejected candidates

All 31 rejections are client-walk/acceptance failures: 28 failed the direct walk and 3 reached B but never entered the missing patch. **No candidate was rejected because the server route was not longer than the client walk**; every rejected candidate has `walk_extra > 1.21 m`. Full records are in `ruins2_accepted.json`; the table below reproduces the reasons.

| Candidate | Cluster | A (x,z) | B (x,z) | Server | Client walk | Result | Reason |
| ---: | ---: | --- | --- | ---: | ---: | --- | --- |
| 0 | 37 | (-34.2, -47.8) | (-34.8, -46.8) | 38.9 m | 1.10 m | ok | direct walk never entered the missing patch |
| 1 | 1 | (110.8, -42.8) | (113.2, -41.8) | 32.6 m | 0.73 m | failed | direct walk failed; ended 2.62 m from B; never entered the patch |
| 2 | 4 | (46.8, 94.2) | (44.8, 95.2) | 23.9 m | 2.17 m | failed | direct walk failed; ended 0.40 m from B |
| 3 | 47 | (17.8, 83.2) | (17.2, 83.8) | 9.1 m | 0.51 m | failed | direct walk failed; ended 0.41 m from B |
| 5 | 26 | (113.8, 72.2) | (113.2, 72.8) | 4.7 m | 0.57 m | failed | direct walk failed; ended 0.40 m from B |
| 6 | 2 | (32.8, -47.8) | (33.8, -46.2) | 5.2 m | 0.08 m | failed | direct walk failed; ended 1.72 m from B; never entered the patch |
| 8 | 82 | (52.2, -8.2) | (51.8, -9.2) | 4.5 m | 1.17 m | ok | direct walk never entered the missing patch |
| 9 | 12 | (123.8, -114.8) | (122.2, -114.2) | 4.7 m | 1.09 m | failed | direct walk failed; ended 1.11 m from B |
| 12 | 46 | (50.8, -8.2) | (50.2, -7.2) | 3.5 m | 0.03 m | failed | direct walk failed; ended 1.15 m from B; never entered the patch |
| 13 | 56 | (79.8, 43.8) | (79.2, 44.2) | 3.0 m | 0.45 m | failed | direct walk failed; ended 0.48 m from B |
| 14 | 14 | (-33.8, -43.8) | (-32.8, -42.8) | 3.7 m | 0.19 m | failed | direct walk failed; ended 1.22 m from B; never entered the patch |
| 15 | 27 | (-4.8, 14.2) | (-5.8, 15.2) | 3.7 m | 0.02 m | failed | direct walk failed; ended 1.44 m from B; never entered the patch |
| 16 | 41 | (41.2, -2.2) | (42.2, -1.2) | 3.7 m | 0.11 m | failed | direct walk failed; ended 1.31 m from B; never entered the patch |
| 17 | 61 | (-18.8, 4.8) | (-17.8, 3.8) | 3.7 m | 0.00 m | failed | direct walk failed; ended 1.41 m from B; never entered the patch |
| 18 | 79 | (33.8, -10.2) | (32.8, -9.2) | 3.7 m | 0.21 m | failed | direct walk failed; ended 1.36 m from B; never entered the patch |
| 19 | 17 | (50.2, -26.2) | (50.8, -25.2) | 3.2 m | 0.13 m | failed | direct walk failed; ended 1.24 m from B; never entered the patch |
| 22 | 33 | (-18.2, -0.8) | (-17.2, 0.8) | 3.5 m | 0.53 m | failed | direct walk failed; ended 1.44 m from B |
| 24 | 31 | (-19.2, -1.8) | (-18.2, -0.8) | 3.0 m | 0.54 m | failed | direct walk failed; ended 0.98 m from B |
| 25 | 73 | (-7.8, 2.2) | (-6.8, 3.2) | 3.0 m | 0.13 m | failed | direct walk failed; ended 1.29 m from B; never entered the patch |
| 26 | 89 | (-28.2, 4.2) | (-29.2, 3.2) | 3.0 m | 0.03 m | failed | direct walk failed; ended 1.44 m from B; never entered the patch |
| 28 | 7 | (-39.8, -13.8) | (-38.2, -13.2) | 3.0 m | 0.19 m | failed | direct walk failed; ended 1.39 m from B |
| 29 | 11 | (16.8, 4.8) | (16.2, 3.2) | 3.0 m | 0.38 m | failed | direct walk failed; ended 1.33 m from B |
| 31 | 18 | (33.8, -32.8) | (34.2, -31.8) | 2.5 m | 0.22 m | failed | direct walk failed; ended 1.06 m from B; never entered the patch |
| 33 | 23 | (-38.2, -37.2) | (-38.8, -36.2) | 2.5 m | 0.00 m | failed | direct walk failed; ended 1.12 m from B; never entered the patch |
| 34 | 25 | (44.8, -6.2) | (43.8, -5.8) | 2.5 m | 0.64 m | failed | direct walk failed; ended 1.02 m from B |
| 38 | 63 | (95.8, 24.8) | (96.8, 25.2) | 2.5 m | 0.44 m | failed | direct walk failed; ended 0.99 m from B; never entered the patch |
| 39 | 64 | (111.2, -90.8) | (110.8, -89.8) | 2.5 m | 1.23 m | ok | direct walk never entered the missing patch |
| 42 | 92 | (23.2, 47.8) | (23.8, 48.8) | 2.5 m | 0.61 m | failed | direct walk failed; ended 0.80 m from B |
| 46 | 39 | (48.2, -34.2) | (48.2, -33.2) | 2.0 m | 0.05 m | failed | direct walk failed; ended 1.05 m from B; never entered the patch |
| 53 | 62 | (54.2, 40.2) | (55.2, 40.2) | 2.0 m | 0.78 m | failed | direct walk failed; ended 0.63 m from B; never entered the patch |
| 60 | 22 | (-33.2, -41.8) | (-32.2, -40.2) | 2.5 m | 0.66 m | failed | direct walk failed; ended 1.47 m from B; never entered the patch |

**Rejected candidates worth a human look (large server detour):**

- **Candidate 1 (cluster 1), `(110.8, -42.8) → (113.2, -41.8)`, 40-cell patch.** The server route is 32.6 m vs 2.7 m straight-line. The location is the cemetery gate (`Cemetery_Gate_GT` at `(113.8, -42.2)`); the direct walk ended 2.62 m from B. This is the largest candidate patch and the second-largest server detour, but it fails the client-walk test. It may deserve a separate client-side/cemetery-gate review.
- **Candidate 0 (cluster 37), `(-34.2, -47.8) → (-34.8, -46.8)`, 1-cell patch.** The server route is 38.9 m vs ~1.1 m straight-line, but the direct walk reached B without entering the patch. The client direct route therefore does not reproduce the detour; whether this single cell is the critical server link cannot be determined from the probe, and it is not counted as a case.
- **Candidate 2 (cluster 4), `(46.8, 94.2) → (44.8, 95.2)`:** 23.9 m server route, 9-cell patch, direct walk stopped 0.40 m from B.
- **Candidate 3 (cluster 47), `(17.8, 83.2) → (17.2, 83.8)`:** 9.1 m server route, 1-cell patch, direct walk stopped 0.41 m from B.

Candidates 2, 3 and 5 all stopped with the horizontal endpoint within the walk's 0.32 m stop radius and vertical difference ≤0.35 m but with a final **3-D** endpoint of 0.40–0.41 m, above the harness's 0.35 m 3-D arrival requirement. They are near-misses under the corrected acceptance rule, not clear pass/fail gaps.

## Structural findings

- **No exported navigation links** (`NAV_LINKS links=0`; `ruins2_structure.json` was empty). The map does not depend on server-ignored navigation links, and there is no link-crossing defect on this map.
- **No client-navigation cluster of ≥20 cells is completely without server contacts**; the structure check found none.
- **But one large client-only patch has server contact on only one side.** The largest physically-supported navmesh-only component has **50 cells**, bbox **x 23.5–30.0, z 12.5–16.5, y 2.58–3.26**, near the city's south wall (`Wall_073–075`). All six server contacts are along its southern edge (`z 12.25–13.25`); no server node contacts it from the north. There is no A/B pair that straddles it, so it produces no case. This one-sided-contact patch escapes the harness's "no contact" structural check (it has contacts) and the candidate test (no straddling pair). It is the main structural item for human review on ruins2.
- 521 client-only cells remain in 197 four-connected / 172 eight-connected xz components; 253 cells (94 eight-connected components) are physically supported. 61 candidate cases were generated from those clusters; 30 met the full acceptance test. The largest supported component is the 50-cell one-sided patch above; the next largest is the rejected 40-cell cemetery-gate candidate.
- The missing-cell probe found only **2/55 exporter-blocked** cells (Grave_019 and the Cemetery_Planting cell) and **1/55 player-blocked** cell (Grave_019). For 53/55 accepted patch cells there is no clearance blocker at all. The evidence therefore does not support a general clearance-capsule explanation; it points to sampling/scanline connectivity, height selection, or graph-seam effects for most cases. The probe cannot distinguish those causes, so they should not be stated as more specific than that.
- **Category B count is zero.** All accepted crossings keep the client walk on the client navmesh; the three 0.50 m gap cases are the only borderline ones.

## Harness / data issues

- **Report-only probe-key bug (already fixed by the parent during this run):** `write_report.py` was looking up missing-cell probes by x alone, so per-case `likely_cause` falsely said "no exporter clearance blocker". The parent fixed it and I reran `bash .path_audit/run_map.sh ruins2 report`; the regenerated index now correctly reports the 1/2 exporter-blocked cell on ruins2-003. Counts were unchanged.
- **Case-card titles use `extra` (server detour vs straight line), while the index uses `walk_extra` (server detour vs real client walk).** Examples: ruins2-001 card title says "+5.2 m" but the index says +5.44 m; ruins2-003 says "+2.6 m" vs +2.85 m. This is cosmetic and does not affect acceptance, but the two numbers should not be confused when reading the cards.
- **Walk stopping rule vs final 3-D acceptance:** the loop stops steering when horizontal distance ≤0.32 m and vertical difference ≤0.35 m, which can be up to ~0.47 m in 3-D, but the final check requires 3-D distance ≤0.35 m. Three candidates (2, 3, 5) ended at 0.40–0.41 m 3-D after satisfying the loop's horizontal criterion; they are rejected. This is consistent with the strict final rule but makes the stop criterion looser than the acceptance criterion. Worth clarifying if near-miss candidates matter.
- **A/B threshold tolerance:** Category A includes walks with up to 0.50 m client-nav gap; ruins2-001, -003 and -011 sit exactly at that boundary. Revisit if a "clean A" should require a 0.00 m gap.
- **Non-fatal cache-write errors in the navmesh export:** `.path_audit/ruins2_navmesh_export.log` contains `ERROR: Cannot create file 'user://region_cache/ruins2.scn'` (line 33) and `ERROR: Cannot create file 'user://region_cache/ruins2_nav.res'` (line 529). The export still completed: the in-memory bake reported `NAV_BAKE polygons=8851`, `NAV_PRUNE isolated=344`, and the exported/attached navmesh was 8507 polygons / 5600 vertices; the validate and missing-probe logs independently show `SHIPPED_NAV polygons=8507 vertices=5600`. The cache persistence failures did not change the audit result, but they should be fixed or the user-data cache path made writable.
- The heavy limiter caused expected waits; no stage timed out or failed. No map/nav/game/harness files were modified by this worker. Only `.path_audit/` audit artifacts were written (plus this summary).

## Deliverables checked

All are present under `.path_audit/`:

- `report/ruins2/index.md`
- `report/ruins2/ruins2_accepted.json` (30 accepted + 31 rejected)
- `report/ruins2/cases/*_overview.png`, `*_detail.png`, `*.json` (30 cases)
- `ruins2_candidates.json`, `ruins2_server_routes.json`, `ruins2_walk_all.json`, `ruins2_structure.json`, `ruins2_missing_probe.log` / `report/ruins2/ruins2_missing_probe.json`
