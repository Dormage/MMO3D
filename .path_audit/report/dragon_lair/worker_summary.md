# dragon_lair worker summary

Read-only audit. `dragon_lair_review` was not audited. I removed the older provisional
`dragon_lair` audit artifacts first, then ran the full pipeline once with:

```sh
export PATH="$HOME/.cargo/bin:$PATH"
bash .path_audit/run_map.sh dragon_lair all
```

The pipeline exited 0 and reached production-ready navigation state. After the
report-only `likely_cause` fix, I reran `bash .path_audit/run_map.sh dragon_lair report`;
only the report text/case JSON changed. Counts below are unchanged.

## Counts

| Item | Value |
| --- | ---: |
| Server nodes | 9809 (all 9809 covered by the client navmesh) |
| `server-only` cells | 0 |
| Client navmesh cells | 10012 |
| `navmesh-only` cells | 203 |
| Missing-cell components (8-neighbour xz) | 20 |
| Components with a candidate | 13 |
| Candidates | 13 |
| Accepted | 13 |
| Rejected | 0 |
| High (`walk_extra` >= 5 m) | 0 |
| Medium (2 <= `walk_extra` < 5 m) | 1 |
| Minor (`walk_extra` < 2 m) | 12 |
| Category A | 10 |
| Category B | 3 |

All 203 navmesh-only cells have physical support within 0.80 m. The 13 candidate
clusters contain 144 cells; the other 7 supported components (59 cells) did not
produce candidates (details below). On the 144 case cells the missing-cell probe
reported `export_blocked=0` and `player_blocked=0`.

Accepted server-vs-real-walk gaps range from +1.03 m (case 013) to +2.73 m
(case 001). There are no high-priority cases.

## Top cases (all inspected)

| Case | Cl. | Priority | Extra vs client walk | A (x, z) -> B (x, z) | Patch | Physical feature / image check |
| --- | --- | --- | ---: | --- | --- | --- |
| `dragon_lair-001` | A | Medium | +2.73 m | (0.8, 34.8) -> (1.2, 36.2) | 2 cells, x 0.5..1.0, z 35.0..36.0 | Doorway threshold into the vestibule (north wall at z≈34.94). A/B track crosses the doorway; red cells sit immediately inside the room. Overview/detail are consistent and legible. No blocker. |
| `dragon_lair-002` | A | Minor | +1.79 m | (25.2, 2.8) -> (24.8, 10.8) | 15 cells, 0.5 m-wide strip at x 24.5..25.0, z 3.0..10.5 | Open floor east of the rune circle, along the floor-grid seam x=25.0. Long red strip on bare floor; cyan track hugs its west edge; no prop. 0.5 m of the real track is outside the client navmesh. |
| `dragon_lair-003` | A | Minor | +1.78 m | (-1.8, 32.2) -> (-7.2, 31.8) | 11 cells, x -7.5..-2.0, z 32.0..32.5 | Open floor just north of the vestibule wall, west of the doorway, near floor-grid seam z≈32.3. Nothing on the patch. |
| `dragon_lair-004` | A | Minor | +1.77 m | (-23.2, 12.8) -> (-29.2, 13.2) | 11 cells, x -29.0..-23.5, z 12.5..13.0 | Open floor west of the rune circle, along floor-grid seam z≈13.0. Nothing on the patch. |
| `dragon_lair-005` | A | Minor | +1.74 m | (-30.8, -14.8) -> (-26.8, -14.2) | 8 cells, x -31.0..-27.0, z -14.5..-14.0 | Open floor near the west cave wall, just outside the rune ring, near floor-grid seam z≈-14.1. Nothing on the patch. |

The overview/detail images for these five make sense: the red missing cells are on
flat floor, the cyan client track crosses them, and the orange server route detours
around them. The 3D backdrop is depth-blurred, but none of the top-five patches
contains or visibly crosses a tree, building, furniture, water, crystal cluster,
gold hoard, or dragon geometry. Case 001 is the only top case at a doorway; 002–005
are open-ground seam gaps. All five are clean Category A gaps.

The remaining cases are also on open floor or the vestibule approach; none of their
overview cards shows a non-walkable prop under the red/cyan overlay. Cases 007–009
are the Category B cases: the real client track also crosses a client navmesh hole
of 1.41 m, 1.00 m, and 1.00 m respectively. Those three need client-side
navmesh/collision review even though the patches themselves sit on open floor next
to the rune circle/wall.

## Rejected candidates

None. All 13 candidates passed the full acceptance test: 3D arrival without a fall,
the real client track entered the candidate cells, and the production server route
was longer than the real client walk by more than 0.25 m.

For completeness, these 7 physically supported navmesh-only components (59 cells)
never became candidates because they failed the pair/threshold selection, not because
they were rejected after a walk:

- 27 cells, L-shaped along the east and south edge of the spawn area (x -6..6,
  z 37.5..39.5), 25 server contacts on one side only. Its far edge has no server
  node beyond it, so no straddling A/B pair exists; this is a server-graph boundary
  inset, not a local detour.
- 12 cells, x 22.5..27.5, z 11.5..13.0: best straddling pair had only ~0.60 m
  extra, just under the candidate floor.
- 8 cells, x 27.0..27.5, z -2.5..1.5: one-sided strip, no straddling pair.
- 5 cells, x 9.0..10.0, z 31.0..32.5: the detached client navmesh island with
  zero server contacts (link issue below).
- 4 cells, x -31.0..-29.0, z 13.5..14.0: no straddling pair.
- 2 cells, x 25.5..26.0, z 2.0..3.0: best extra ~0.59 m.
- 1 cell, x 5.5..6.0, z 31.5..32.0: best extra ~0.29 m.

## Structural findings

- **Navigation link:** the server `.nav` exports **1** link:
  `(9.25, 31.0, 0.012) <-> (8.25, 30.75, 0.012)`, bidirectional. The server parser
  reads it but the production pathfinder does not use it.
- **Link dependency:** the client navmesh has **2 connected components**: the main
  arena/vestibule component (134 polygons) and a detached **3-polygon island** at
  x 9.25..10.5, z 31.0..32.25, y 0.01. That single link is the only stitch between
  the island and the main mesh. The island's 5 client cells are physically supported,
  but the server graph has **no nodes in or adjacent to** them (cells x 18..20,
  z 62..65). So the client navigation of this island depends on the link, while the
  server has no graph coverage there at all. The main arena/vestibule component itself
  does not need the link. This is the concrete "server ignores links" structural
  issue on this map. The report's structural section mentions the link but does not
  state this dependency.
- **Large zero-contact regions:** none at the harness's >=20-cell threshold
  (`no_server_contact_large_clusters` is empty). The only zero-contact client
  component is the small link island above.
- **Seam pattern:** the top missing strips align with floor-mesh grid seams
  (x=25.0, z≈13.0, z≈32.3, z≈-14.1, etc.) and carry no physical obstruction; the
  exporter-capsule probe and the real player-capsule probe both report zero blockers
  on all 144 case cells. This is evidence of server-graph sampling/seam coverage
  differences rather than collision obstacles, but I am not claiming a specific
  exporter root cause.
- **Category B:** cases 007–009 have client navmesh holes along the real walk.
  Their overview cards show open floor/rune area, but the client-side navmesh itself
  is incomplete there; they should not be described as clean server-only gaps.

## Harness / data problems encountered

1. **Case-card header label uses the wrong comparison.** The cards print
   `server +<case['extra']> m` (server route minus straight line), while
   `index.md` and the acceptance table use `walk_extra` (server route minus the real
   client walk). Example: case 005 card shows `server +1.5 m`, index shows +1.7 m;
   case 002 card shows +1.5 m, index shows +1.8 m. This is a labeling/report
   inconsistency only; the counts and acceptance data are unchanged.
2. **`structure.py` misses the link island.** It only flags zero-contact xz clusters
   of >=20 cells, so the detached 5-cell island with zero server contacts is not
   reported, and it does not analyze link/component dependency. The server's link
   handling is exactly what makes this island structurally interesting.
3. **Component-count wording differs between stages.** `analyze.py` prints
   `navmesh-only xz comps 26` using 4-neighbour connectivity, while the candidate
   clustering uses 8-neighbour connectivity and finds 20 components. Both are
   internally consistent, but the two numbers can look contradictory in the logs.
4. No pipeline failures. The heavy limiter waits were expected. I did not modify the
   harness, map, nav assets, or game code.
