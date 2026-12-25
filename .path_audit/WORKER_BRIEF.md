# Navigation audit map worker brief

You are a map worker for a read-only navigation audit. Do not fix maps, navigation files, collision, scripts, data, or servers. You may write only under `.path_audit/` (plus generated `user://` cache/log files from Godot). The shared harness is at `.path_audit/run_map.sh`; use it, not a new implementation.

## Guardrails

- Do not run `backend_v2/run.sh`, `server/run.sh`, or any live server/client session. The user's live server is on port 8088; leave it alone.
- Do not modify `backend_v2/maps/*.nav`, `backend_v2/maps/*.sha256`, assets, scenes, map scripts, or the harness itself. If the harness is wrong or incomplete, report the concrete failure instead of patching it in place.
- Godot heavy stages are limited by `.path_audit/heavy.sh` to two concurrent instances. Use `run_map.sh`, which applies the limiter.
- Use the production navigation-mesh flags for client navmesh capture:
  `--temporary-bag --region=<region> --rebake --no-nav-cache --no-stitch-cache`, **without** `--nopop`.
- Do **not** pass `--nopop` to physical-grid, controller-walk, or missing-cell-probe runs either. `--nopop` also removes the town services, including static town furniture/nav footprints. The harness now waits for the full production map, keeps the static services, and disables only population/combat/city guards. A `--nopop` validation can walk through real furniture and turn correct server detours into false positives.
- The server's `.nav` file is the current production artifact. `town` and `pines` were re-exported with `tools/export_navigation.gd` and were byte-identical to the shipped `.nav`. Use the shipped file as the source of truth.
- The real server route is replayed through the audit-only Rust example `nav_audit.rs`, preserved at `.path_audit/nav_audit.rs` (copy it into `backend_v2/examples/` to rerun). It calls the production `MovementPlanner::route`. Do not hand-compute server routes.

## Command

From the repository root:

```sh
export PATH="$HOME/.cargo/bin:$PATH"
bash .path_audit/run_map.sh <region> all
```

This runs production navmesh export, physical collision raster, client-navmesh/server coverage diff, candidate clusters, direct client-controller walk validation, production server-route replay, visual case cards, missing-cell probes, and the map report. Logs are `.path_audit/<region>_*.log`.

You can run individual stages (`navmesh`, `physical`, `analyze`, `validate`, `report`) if you must resume, but the final state must come from `all` or the correct sequence. Never validate against a stale `<region>_validate.json`: `analyze` rebuilds it. If you inherit an earlier run, discard its accepted counts and rerun everything.

## Harness corrections that invalidate earlier provisional results

1. The client navmesh export previously waited only for `nav.polygons > 0`. It now waits for production readiness (`game.links_ready`, town services with body 108, NavigationServer map ready), matching `tools/export_navigation.gd`.
2. The navmesh is a Recast surface raised above the collision floor. Comparing navmesh heights to server node heights with a 0.30 m tolerance created thousands of false gaps. Coverage now matches at 0.80 m vertical delta. On `town` and `pines`, the server graph is now a zero-mismatch subset of the client navmesh. If your map still reports a non-zero `server-only` count, stop and report it.
3. `--nopop` removes town services and their static furniture. Controller validation and physical support now include those static services and omit only dynamic actors.
4. The walk must arrive in 3D and without a cliff fall. A horizontal-only arrival after falling is rejected.
5. A/B are chosen only when the straight segment actually crosses the candidate missing-cell set. Same-side pairs are excluded.
6. An accepted case also requires the real client track to enter the missing cells and the production server route to be longer than the real client walk by more than 0.25 m.

Do not use accepted counts from the earlier provisional run. Rerun from scratch.

## What the audit considers a case

1. A 0.5 m cell is covered by the client's production navigation mesh but absent from the server graph.
2. The client collision still supports that cell.
3. There is a server node contact on at least two sides of the missing patch.
4. The real client `CharacterBody3D` can walk directly from contact A to contact B across the missing area without navigation-server assistance.
5. The production server planner returns a route between A and B, and that route is longer than the real client walk, not merely longer than the straight line.

One representative A/B pair is chosen per connected missing patch. A patch can contain several affected pairs; do not multiply cases.

Cases are split into:

- **Category A**: the direct client walk stays on the client navmesh (the candidate missing cells themselves are on that navmesh). These are clean server-only navigation gaps.
- **Category B**: the direct walk also crosses a hole in the client navmesh. These may still be valid WASD-versus-server detours but need a client-side navmesh/collision review. Do not silently drop them; report them explicitly.

## Deliverables

For your map, produce and inspect:

- `.path_audit/report/<region>/index.md`
- `.path_audit/report/<region>/<region>_accepted.json` (includes accepted and rejected cases)
- `.path_audit/report/<region>/cases/*_overview.png` and `*_detail.png`, plus `*.json`
- `.path_audit/<region>_candidates.json`
- `.path_audit/<region>_server_routes.json`
- `.path_audit/<region>_walk_all.json`
- `.path_audit/<region>_structure.json`
- `.path_audit/<region>_missing_probe.log` / report probe JSON

Then write `.path_audit/report/<region>/worker_summary.md` with:

- counts: candidates, accepted, rejected, high/medium/minor, Category A/B;
- the top 3-5 cases and whether their overview/detail images make sense;
- explicitly rejected candidates and why;
- any large client-navigation regions that have no server node contact;
- exported navigation links and whether the map depends on them (the server pathfinder parses links but does not use them);
- any harness or data problems you hit;
- whether the top cases are clean Category A gaps, and what physical feature the patch corresponds to (doorway, narrow passage, open ground, seam, etc.).

Do not just report success counts. Read the top case cards. If a successful direct-walk case visibly crosses a tree, building, furniture, water, or other non-walkable object, flag it as a false positive for human review (the client collision/navmesh may be permissive) and explain the evidence. Do not claim a cause the probe data does not support.

## Review cautions

- The direct-walk test proves the client collision/controller allows the crossing. It does not prove the area is intended gameplay space.
- Missing cells blocked by the exporter capsule are a clearance mismatch, not necessarily a bug; the client navmesh used the player capsule. Report the observed mismatch, not a presumed intent.
- Missing cells with no clearance blocker may point at sampling/scanline/seam/component issues rather than clearance.
- Navigation links are ignored by the server. A link crossing can be a separate structural defect even if it does not appear as a local A/B case.
- Files and outputs are untracked audit artifacts. Do not commit anything.

Report back with a concise summary, output paths, top cases, rejected candidates, and any blockers.
