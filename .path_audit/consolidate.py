#!/usr/bin/env python3
"""Build a cross-map index from the per-map audit reports. Read-only for map data."""
import json, re, csv, sys, math
from pathlib import Path

MAPS = ["town","island","pines","graveyard","wetlands","desert","ruins2","sobioor","dragon_lair"]
BASE = Path(".path_audit")

def load_json(p, default=None):
    try: return json.load(open(p))
    except Exception: return default

def stitch(region):
    log = (BASE/f"{region}_navmesh_export.log").read_text(errors="ignore") if (BASE/f"{region}_navmesh_export.log").exists() else ""
    m = re.search(r"NAV_STITCH parts=(\d+) links=(\d+)", log)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)

def coverage(region):
    log = (BASE/f"{region}_coverage.log").read_text(errors="ignore") if (BASE/f"{region}_coverage.log").exists() else ""
    server = nav = None
    m = re.search(r"server nodes (\d+) covered by navmesh (\d+) server-only (\d+)", log)
    if m: server = int(m.group(1))
    m = re.search(r"navmesh cells (\d+) navmesh-only (\d+)", log)
    if m: nav = int(m.group(1))
    d = load_json(BASE/f"{region}_diff.json", {})
    so = d.get("server_only", []) if isinstance(d.get("server_only"), list) else []
    no = d.get("navmesh_only", []) if isinstance(d.get("navmesh_only"), list) else []
    server_only = len(so) if isinstance(so, list) else (d.get("server_only") if isinstance(d.get("server_only"), int) else None)
    navmesh_only = len(no) if isinstance(no, list) else (d.get("navmesh_only") if isinstance(d.get("navmesh_only"), int) else None)
    return {"server_nodes":server,"navmesh_cells":nav,"server_only":server_only,"navmesh_only":navmesh_only}

def cause_kind(cause):
    s = " ".join(cause or [])
    if "clearance capsule" in s and "rejects all" in s: return "all_clearance"
    if "clearance capsule" in s and re.search(r"rejects \d+/\d+", s): return "partial_clearance"
    if "No exporter clearance blocker" in s: return "no_clearance"
    return "unknown"

def main():
    maps=[]
    all_cases=[]
    for region in MAPS:
        accp = BASE/"report"/region/f"{region}_accepted.json"
        candp = BASE/f"{region}_candidates.json"
        if not accp.exists(): continue
        acc = load_json(accp, {"cases":[],"rejected":[]})
        cand = load_json(candp, {"cases":[]})
        cov = coverage(region)
        struct = load_json(BASE/f"{region}_structure.json", {})
        links = struct.get("links", [])
        clusters = struct.get("no_server_contact_large_clusters", [])
        cases = acc.get("cases", [])
        probe = load_json(BASE/"report"/region/f"{region}_missing_probe.json", {"cases":[]})
        pmap = {x["case_id"]: x["cells"] for x in probe.get("cases",[])}
        any_player = any(any(cell.get("player_blocked") for cell in pmap.get(c["case_id"],[])) for c in cases)
        q_cases = 0
        for c in cases:
            cells = pmap.get(c["case_id"], [])
            if any(cell.get("player_blocked") for cell in cells):
                q_cases += 1
        any_export = 0
        for c in cases:
            cells = pmap.get(c["case_id"], [])
            if any(cell.get("export_blocked") for cell in cells):
                any_export += 1
        gapA = sum(1 for c in cases if c.get("client_nav_clean",True) and float(c.get("client_nav_gap_m",0)) > 0.0)
        height_cases = 0; height_cells = 0
        for c in cases:
            cells = pmap.get(c["case_id"], [])
            n = sum(1 for cell in cells if abs(float(cell.get("floor_y", 1e9)) - float(cell.get("h", -1e9))) <= 0.002)
            height_cells += n
            if n: height_cases += 1
        parts, stitches = stitch(region)
        for c in cases:
            cid = c["case_id"]
            cj = load_json(BASE/"report"/region/"cases"/f"{cid}.json", {})
            cause = cj.get("likely_cause", [])
            a,b = c["a_pos"], c["b_pos"]
            all_cases.append({
                "map":region,"case_id":cid,
                "class":"A" if c.get("client_nav_clean",True) else "B",
                "priority": cj.get("priority", "high" if c.get("walk_extra",c.get("extra",0))>=5 else "medium" if c.get("walk_extra",c.get("extra",0))>=2 else "minor"),
                "a_x":a[0],"a_z":a[1],"a_y":a[2],"b_x":b[0],"b_z":b[1],"b_y":b[2],
                "server_length_m":c["server_length"],"client_walk_length_m":c.get("client_walk_length",0),
                "straight_line_m":c["euclid"],"extra_vs_client_walk_m":c.get("walk_extra",c.get("extra",0)),
                "missing_cells":len(c.get("missing_cells",[])),
                "clearance_kind":cause_kind(cause),
                "likely_cause":" ".join(cause),
                "overview":f"{region}/cases/{cid}_overview.png",
                "detail":f"{region}/cases/{cid}_detail.png",
                "case_json":f"{region}/cases/{cid}.json",
            })
        maps.append({"region":region,"candidates":len(cand.get("cases",[])),"accepted":len(cases),
                     "rejected":len(acc.get("rejected",[])),
                     "A":sum(1 for c in cases if c.get("client_nav_clean",True)),
                     "B":sum(1 for c in cases if not c.get("client_nav_clean",True)),
                     "high":sum(1 for c in cases if c.get("walk_extra",c.get("extra",0))>=5),
                     "medium":sum(1 for c in cases if 2<=c.get("walk_extra",c.get("extra",0))<5),
                     "minor":sum(1 for c in cases if c.get("walk_extra",c.get("extra",0))<2),
                     "links":len(links),"client_parts":parts,"client_stitch_links":stitches,
                     "player_blocked_cases":q_cases,"export_blocked_cases":any_export,"A_gap_cases":gapA,
                     "height_cases":height_cases,"height_cells":height_cells,
                     "no_contact_clusters":len(clusters),
                     "no_contact_cells":sum(int(x.get("cells",0)) for x in clusters),
                     **cov})
    # CSV
    outdir = BASE/"report"; outdir.mkdir(parents=True, exist_ok=True)
    fields = list(all_cases[0].keys()) if all_cases else []
    with open(outdir/"all_cases.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(all_cases)
    json.dump(all_cases, open(outdir/"all_cases.json","w"), indent=1)

    L=[]
    L.append("# Client WASD vs server navigation — all-map audit\n")
    L.append("Read-only audit of the production client navigation mesh, the real client `CharacterBody3D` controller/collision, and the production server `MovementPlanner::route`. No map, navigation file, collision asset, or game code was changed.\n")
    L.append("This directory is the index. Each linked map report lists every accepted and rejected candidate with origin/destination, server path, real client track, and case images.\n")
    L.append("## Map summary\n")
    L.append("| Map | Candidate patches | Accepted | Rejected | A | B | High | Med | Minor | Server nodes | Client nav cells | Navmesh-only cells | Server-only cells | Server links | Large no-contact areas (cells) | Report |")
    L.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for m in maps:
        ncc = f"{m['no_contact_clusters']} ({m['no_contact_cells']})"
        L.append(f"| {m['region']} | {m['candidates']} | {m['accepted']} | {m['rejected']} | {m['A']} | {m['B']} | {m['high']} | {m['medium']} | {m['minor']} | {m['server_nodes']} | {m['navmesh_cells']} | {m['navmesh_only']} | {m['server_only']} | {m['links']} | {ncc} | [index]({m['region']}/index.md) |")
    tot = {k:sum(m[k] for m in maps) for k in ["candidates","accepted","rejected","A","B","high","medium","minor","links","no_contact_clusters","no_contact_cells"]}
    L.append(f"| **Total** | **{tot['candidates']}** | **{tot['accepted']}** | **{tot['rejected']}** | **{tot['A']}** | **{tot['B']}** | **{tot['high']}** | **{tot['medium']}** | **{tot['minor']}** |  |  |  |  | **{tot['links']}** | **{tot['no_contact_clusters']} ({tot['no_contact_cells']})** |  |")
    L.append("")
    L.append("`A` = the direct client walk stays within 0.5 m of the client navigation mesh (clean server-only gap at the audit's 0.5 m grid). `B` = the direct walk also crosses a client-navmesh hole larger than 0.5 m; still a real WASD/server difference, but also a client-side navmesh/collision issue. `Server-only` is the number of server graph nodes not matched to the client navmesh at 0.80 m vertical delta; a small number can be a local client-mesh hole. `Large no-contact areas` are client-navmesh regions with no server node in or immediately beside them; they are structural findings, not all counted as local detour cases.\n")
    L.append("## What counts as a case\n")
    L.append("1. The production client navmesh covers a 0.5 m cell that the production server graph does not contain (matched at a 0.80 m vertical delta because Recast raises navmesh surfaces above the collision floor).\n2. Client collision still supports the cell.\n3. The patch has server-node contacts on at least two sides, and the selected A/B straight segment actually crosses the patch.\n4. The real client controller can walk from A toward B without navigation-server pathfinding, reaches B in 3D, does not fall off a cliff, and its track actually enters the missing cells.\n5. The production server planner returns a route from A to B that is longer than the real client walk by more than 0.25 m.\n\nOne representative A/B pair is reported per connected missing patch. The audit deliberately does **not** reject a route just because it is narrow.\n")
    L.append("## What was found\n")
    L.append("- The server graph is a subset of the client navmesh on most maps (for example, `town` and `pines` previously looked like thousands of mismatches at a 0.30 m height tolerance; at 0.80 m they are zero server-only nodes). The remaining gaps are cells the exporter/scanline/clearance/component pruning omitted.\n")
    L.append("- **The server floor-ray height window is a concrete, fixable data loss mechanism.** `tools/export_navigation.gd:177-187` casts a floor ray only from `+0.36` to `-0.72 m` below the baked navmesh. Recast raises the exported client navmesh above the collision floor; the desert check found covered cells never exceed a **0.715 m** offset, while all 192 client-only cells with offset **>0.720 m** are server-absent. 37 accepted cases (286 cells) have a floor probe that missed the floor entirely; `ruins2` has 28/30 cases and `town-002` has 189/204 cells. The audit's own missing-cell probe uses the same window, so its 'no clearance blocker' label is **inconclusive for these height-window cells**.\n")
    L.append("- **Clearance is the second mechanism and the largest single-detour cause.** 61 of 479 accepted cases (57 all-clearance, 4 mixed) have exporter-capsule-blocked cells. The production exporter clearance capsule is radius 0.34 m and height 1.38 m, while the player capsule is radius 0.30 m and height 1.70 m. A 4 cm wider server footprint drops a 0.5 m doorway and can disconnect the graph; `town-001` (0.5 m passage, +48.6 m) is the clearest. Clearance dominates `town` (47 of 48) and `wetlands` (4 of 7). The audit deliberately keeps narrow cases.\n")
    L.append("- The remaining no-clearance cases point at navmesh sampling, scanline connectivity, seam handling, or spawn-component pruning. The large island/pines/dragon cases (198, 130, 13 accepted) have no floor-ray misses; their missing cells are on open ground, pit rims, or floor-grid strips. `graveyard-001` (111 cells, +29.8 m) is a cliff-edge rim; `island-001..005` are crystal-pit rims; `dragon_lair` strips follow x=25.0 and other floor seams.\n")
    L.append("- Edge/corner cells are also lost at valid client-navmesh boundaries. The 3D review shows the top graveyard case is a cliff rim, not a building; several island/pines cases are narrow but physically walkable rims.\n")
    L.append("- The client navmesh contains large regions with no server node at all. Those are listed in each map report and in the structural table below; they are not all covered by local A/B cases.\n")
    L.append("- The server parses the exported navigation links but the pathfinder never uses them. The client navmesh export uses links to stitch regions; this is a plausible source of seam detours and structural disconnections.\n")
    L.append("")
    L.append("## High-priority cases across maps\n")
    hi = [c for c in all_cases if c["priority"]=="high"]
    hi.sort(key=lambda c:c["extra_vs_client_walk_m"], reverse=True)
    L.append("| Map | Case | Class | A (x,z;y) | B (x,z;y) | Server | Client walk | Extra vs walk | Missing cells | Clearance | 2D | 3D |")
    L.append("| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |")
    for c in hi:
        f3 = BASE/"review"/"3d"/f"{c['case_id']}_3d_top.png"
        link3 = f"[3D]({c['case_id']}_3d_top.png)" if f3.exists() else "-"
        # relative link from report/ to review/3d
        link3 = f"[3D](../review/3d/{c['case_id']}_3d_top.png)" if f3.exists() else "-"
        L.append(f"| {c['map']} | {c['case_id']} | {c['class']} | ({c['a_x']:.1f},{c['a_z']:.1f};{c['a_y']:.2f}) | ({c['b_x']:.1f},{c['b_z']:.1f};{c['b_y']:.2f}) | {c['server_length_m']:.1f} m | {c['client_walk_length_m']:.1f} m | +{c['extra_vs_client_walk_m']:.1f} m | {c['missing_cells']} | {c['clearance_kind']} | [overview]({c['overview']}) / [detail]({c['detail']}) | {link3} |")
    L.append("")
    L.append("## 3D review of the high-priority cases\n")
    L.append("Top-down 3D images of every high-priority case are in `../review/3d/`. They are orthographic views from above (A/B, the real client track, the server route, and the missing cells are drawn). They are not a full game-client first-person view.\n")
    L.append("- `town-001`: confirmed 0.5 m building-to-building passage; the direct walk is through the gap, not through either building. This is the narrow-clearance case the audit deliberately keeps.\n")
    L.append("- `graveyard-001`: the 3D view shows a **cliff/chasm rim**, not a building. The client walk follows the rim; owner should decide whether that rim is intended walkable, but the route does not cross a building.\n")
    L.append("- `graveyard-002`: the 3D view shows a **large fallen tree/root** at the path tip. The real walk squeezes past/over the tip; flag for the big-tree rule before counting.\n")
    L.append("- `pines-002`: the missing cell is under a **large tree canopy**. Both capsule probes are clear at the cell centre, but the visual is a tree-overlap flag and needs owner review.\n")
    L.append("- `island-001..005`: narrow crystal-pit rim/ledge shortcuts; no tree/building crossed, but intended walkability of the rims should be confirmed.\n")
    L.append("- `town-002`: a large open-ground server gap near blue crystal vegetation, with 189/204 cells flagged as height-window suspects.\n")
    L.append("- `ruins2-001`: path-junction inside corner; all 3 cells are height-window suspects.\n")
    L.append("")
    L.append("## Client-navmesh holes (Category B) cases\n")
    b = [c for c in all_cases if c["class"]=="B"]
    if b:
        L.append("| Map | Case | A | B | Server | Client walk | Extra | Missing cells | Evidence |")
        L.append("| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |")
        for c in b:
            L.append(f"| {c['map']} | {c['case_id']} | ({c['a_x']:.1f},{c['a_z']:.1f}) | ({c['b_x']:.1f},{c['b_z']:.1f}) | {c['server_length_m']:.1f} m | {c['client_walk_length_m']:.1f} m | +{c['extra_vs_client_walk_m']:.1f} m | {c['missing_cells']} | [overview]({c['overview']}) / [detail]({c['detail']}) |")
    else:
        L.append("No Category B cases survived the full controller validation in the audited maps.\n")
    L.append("")
    L.append("## Structural findings\n")
    L.append("### Large client-navmesh areas with no server contact\n")
    L.append("| Map | Cells | X range | Z range | Y range |")
    L.append("| --- | ---: | --- | --- | --- |")
    for m in maps:
        st = load_json(BASE/f"{m['region']}_structure.json", {})
        cls = sorted(st.get("no_server_contact_large_clusters",[]), key=lambda x:x.get("cells",0), reverse=True)
        for c in cls[:6]:
            bb = c.get("bbox",[0,0,0,0]); hr = c.get("height_range",[0,0])
            L.append(f"| {m['region']} | {c.get('cells')} | {bb[0]:.1f}..{bb[1]:.1f} | {bb[2]:.1f}..{bb[3]:.1f} | {hr[0]:.2f}..{hr[1]:.2f} |")
    L.append("")
    L.append("### Exported navigation links (parsed by the server, unused by pathfinding)\n")
    L.append("| Map | Links |")
    L.append("| --- | ---: |")
    for m in maps:
        L.append(f"| {m['region']} | {m['links']} |")
    L.append("")
    L.append("## Cause mix (accepted cases)\n")
    L.append("| Map | All missing cells rejected by exporter capsule | Some rejected | No exporter clearance blocker |")
    L.append("| --- | ---: | ---: | ---: |")
    for m in maps:
        mc = [c for c in all_cases if c["map"]==m["region"]]
        L.append(f"| {m['region']} | {sum(1 for c in mc if c['clearance_kind']=='all_clearance')} | {sum(1 for c in mc if c['clearance_kind']=='partial_clearance')} | {sum(1 for c in mc if c['clearance_kind']=='no_clearance')} |")
    L.append("")
    L.append("## Floor-ray misses / height-window suspects\n")
    L.append("The exporter's floor ray (`+0.36/-0.72`) and the audit's missing-cell probe share the same window. Where the ray misses, `floor_y` equals the navmesh height and the clearance probes are run above the real floor. These cases are **not cleared** by the current probe; they are flagged for a wider-window recheck. The desert evidence (covered cells max offset 0.715 m; all 192 client-only cells >0.720 m absent) is the calibration.\n")
    L.append("| Map | Cases with floor-ray-missed cells | Missing cells where the floor ray missed |")
    L.append("| --- | ---: | ---: |")
    for m in maps:
        L.append(f"| {m['region']} | {m['height_cases']} | {m['height_cells']} |")
    L.append("")
    L.append("## Borderline review flags\n")
    L.append("These are flags for human/3D review, not automatic rejects. The real controller walk passed every accepted case. A player-blocked cell means the full player capsule overlaps something at that 0.5 m cell centre; the walk can still pass the cell edge. A client-navmesh gap > 0 means the sampled track left the rasterised client navmesh by up to 0.5 m (Category A tolerance); a 0.5 m grid can show this for interpolation between cell centres.\n")
    L.append("| Map | Accepted | Cases with a player-capsule-blocked missing-cell centre | Cases with any exporter-blocked cell | Category A cases with client-navmesh gap > 0 | Floor-ray-missed cases (height-window suspects) |")
    L.append("| --- | ---: | ---: | ---: | ---: | ---: |")
    for m in maps:
        L.append(f"| {m['region']} | {m['accepted']} | {m['player_blocked_cases']} | {m['export_blocked_cases']} | {m['A_gap_cases']} | {m['height_cases']} |")
    L.append("")
    L.append("## Client-navmesh stitching versus exported server links\n")
    L.append("The client navmesh is divided into parts and stitched with internal navigation links. The server `.nav` exports a separate link list (and its pathfinder does not use it). When the server has no link across a client stitch, a client-reachable island can be server-unreachable.\n")
    L.append("| Map | Client navmesh parts | Client stitch links | Exported server links | Large no-contact areas |")
    L.append("| --- | ---: | ---: | ---: | ---: |")
    for m in maps:
        L.append(f"| {m['region']} | {m['client_parts']} | {m['client_stitch_links']} | {m['links']} | {m['no_contact_clusters']} |")
    L.append("")
    L.append("## Audit method and calibration\n")
    L.append("- Full maps are scanned at 0.5 m cells, not sampled quadrants. Every physically supported client-navmesh cell absent from the server graph is clustered, and every straddling server-node pair is scored.\n")
    L.append("- The client navmesh is exported with the production flags and production readiness checks, and **without** `nopop`. Static town services/furniture remain in the client collision/controller test; only population, combat, and city guards are disabled. Passing `nopop` to validation would remove static town furniture and produce false shortcuts.\n")
    L.append("- Direct walk validation uses the real client controller, requires a 3D endpoint and no cliff fall, requires the track to enter the missing cells, and compares the client walk length with the actual production server route.\n")
    L.append("- The shipped server `.nav` files are current: `town` and `pines` were re-exported with `tools/export_navigation.gd` and were byte-identical. Source-stamp hashes match the current sources.\n")
    L.append("- The server graph is sampled from the client navmesh but is not identical to it. Recast raises navmesh vertices above the collision floor; matching at 0.30 m produced false gaps. At 0.80 m the server graph is a clean subset on `town`/`pines` and nearly so on `graveyard` (2 local cells).\n")
    L.append("")
    L.append("## Suggested fixes (not applied)\n")
    L.append("These are audit findings, not changes to the project. Start with the smallest changes that explain the largest detours:\n")
    L.append("1. **Widen the server exporter floor ray / fix Recast height snapping.** Raise the `+0.36/-0.72` window in `tools/export_navigation.gd` and the audit probe to cover the observed Recast offset (>=0.80 m), then re-export. This alone targets `town-002` (189/204 cells), 28/30 `ruins2` cases, most `desert` cases, and the 3 `graveyard` height-window cases.\n")
    L.append("2. Align the server exporter clearance capsule with the real player capsule (or verify the intended margin) and test narrow doorways. The 4 cm radius difference explains the high-priority single-cell disconnections such as `town-001`.\n")
    L.append("3. Make server pathfinding use the exported client navigation links, or stitch the server graph across the same seams. The server currently reads links but ignores them; `pines` has 11 client stitch links and 0 server links, leaving 11 client-only islands unreachable.\n")
    L.append("4. Investigate the remaining scanline/sampling/height-selection/seam losses (`island`, `pines`, `dragon_lair` floor-grid strips) only after the height window and clearance are fixed.\n")
    L.append("5. Review the large no-contact client-navmesh regions and cliff/pit/tree-rim cases with the map owners; some may be intentional client padding or the client navmesh may be too permissive.\n")
    L.append("")
    L.append("## Excluded / duplicated maps\n")
    L.append("- `arena`: no `scenes/region_arena.tscn`; not a playable exported region in this checkout.\n- `dragon_lair_review`: review duplicate of `dragon_lair`; audited once as `dragon_lair`.\n")
    L.append("## Files\n")
    L.append("- Per-map reports: `report/<region>/index.md`.\n- Machine-readable case index: `report/all_cases.csv` and `report/all_cases.json`.\n- Full per-case data and images: `report/<region>/cases/<case_id>.json`, `_overview.png`, `_detail.png`.\n- Raw harness artifacts: `.path_audit/<region>_*.json`, `.log`, `physical.tsv`, `navmesh/*.json`.\n")
    (outdir/"ALL_MAPS.md").write_text("\n".join(L))
    print("wrote", outdir/"ALL_MAPS.md", "maps", len(maps), "accepted", len(all_cases))

if __name__ == "__main__": main()
