#!/usr/bin/env python3
import json, sys, hashlib
from pathlib import Path

def main(region):
    root=Path(__file__).resolve().parent.parent
    base=Path('.path_audit')
    accdata=json.load(open(base/'report'/region/f'{region}_accepted.json'))
    acc=accdata['cases']; rejected=accdata.get('rejected',[])
    diff=json.load(open(base/f'{region}_diff.json'))
    probes={}
    for probe_case in json.load(open(base/'report'/region/f'{region}_missing_probe.json'))['cases']:
        probes[probe_case['case_id']] = {(int(cell['x']), int(cell['z']), round(float(cell['h']), 3)): cell for cell in probe_case['cells']}
    navsha=hashlib.sha256((root/'backend_v2'/'maps'/f'{region}.nav').read_bytes()).hexdigest()
    sys.path.insert(0,str(base))
    import analyze
    nav=analyze.parse_nav(str(root/'backend_v2'/'maps'/f'{region}.nav'))
    links=nav['links']
    structure_path=base/f'{region}_structure.json'
    structure=json.load(open(structure_path)) if structure_path.exists() else {'no_server_contact_large_clusters':[],'links':[]}
    outdir=base/'report'/region
    (outdir/'cases').mkdir(parents=True, exist_ok=True)

    def extra(c): return c.get('walk_extra',c['extra'])
    high=[c for c in acc if extra(c)>=5.0]
    med=[c for c in acc if 2.0<=extra(c)<5.0]
    low=[c for c in acc if extra(c)<2.0]
    clean=[c for c in acc if c.get('client_nav_clean',True)]
    holes=[c for c in acc if not c.get('client_nav_clean',True)]

    lines=[]
    lines.append(f"# Navigation audit — {region}")
    lines.append("")
    lines.append(f"Read-only audit of `{region}` using the client's production navigation mesh, the client's real collision/controller, and the server's production path planner. No map, navigation file, collision mesh, or game code was changed.")
    lines.append("")
    lines.append(f"- Navigation map: `backend_v2/maps/{region}.nav`")
    lines.append(f"- SHA-256: `{navsha}`")
    lines.append(f"- Server navigation links exported: {len(links)} (the server parses these records but does not currently use them in pathfinding)")
    lines.append(f"- Cases documented: **{len(acc)}** (high {len(high)}, medium {len(med)}, minor {len(low)})")
    lines.append(f"- Category A (direct walk stays on the client navmesh except the candidate patch): **{len(clean)}**")
    lines.append(f"- Category B (direct walk also crosses a hole in the client navmesh): **{len(holes)}**")
    lines.append("- Client evidence: the real `CharacterBody3D` was teleported to A and driven directly toward B. The successful track must reach B in 3D, must not fall, and must actually enter the candidate missing cells. It is drawn in cyan.")
    lines.append("- Server evidence: the production `MovementPlanner::route` (same code path as a manual move request) produced the orange route. Every route was replayed with the production Rust planner.")
    lines.append("")
    lines.append("## Scope and limits")
    lines.append("")
    lines.append("Discovery considers cells covered by the client navigation mesh that are absent from the server graph. A candidate pair is accepted only if the straight segment between its two server nodes actually crosses the missing patch, the client collision supports the patch, the real controller reaches B in 3D without falling, the walk uses the patch, and the production server route is longer than the real client walk. This deliberately excludes:")
    lines.append("")
    lines.append("- server nodes with no matching client navigation coverage;")
    lines.append("- missing patches with no server contact on two sides;")
    lines.append("- narrow gaps that the direct walk only grazes without using the missing cells;")
    lines.append("- same-side node pairs whose detour is unrelated to the patch.")
    lines.append("")
    lines.append(f"The coverage diff contains {len(diff.get('navmesh_only', []))} client-navigation cells not represented in the server graph and {len(diff.get('server_only', []))} server graph cells not covered by the client navigation mesh. Not all of those are defects: some are roofs, walls, tree clearance, or intentionally excluded ground.")
    lines.append("")
    lines.append("A **Category A** case is a clean server-only navigation gap. In a **Category B** case the client navigation mesh also omits part of the route, so the server is following a client-side hole/failure as well; these are still valid WASD-versus-server detours, but they are not a server-exporter issue alone and may need a client navmesh/collision review.")
    lines.append("")
    lines.append("The client-walk test is a direct steering test, not a navigation-server query. A successful case means the real player controller can cross the gap; the user still needs to decide whether the destination is intended gameplay space.")
    lines.append("")
    lines.append("## Structural findings")
    lines.append("")
    if links:
        lines.append(f"The client exported {len(links)} navigation link(s). The server parser reads these into `NavigationMap`, but the server pathfinder never uses them. This can break exactly the seams the client navigation mesh was stitched across.")
        lines.append("")
        for link in structure.get('links',[]):
            lines.append(f"- Link {tuple(round(v,3) for v in link['a'])} <-> {tuple(round(v,3) for v in link['b'])} (bidirectional: {link['bidirectional']})")
        lines.append("")
    else:
        lines.append("This map exports no navigation links.")
        lines.append("")
    large=structure.get('no_server_contact_large_clusters',[])
    if large:
        lines.append("The following large client-navigation areas have no server node in or immediately beside them (within one cell and 0.95 m vertically). They are not local detour cases, but they may be fully inaccessible to server pathing. They need review to decide whether they are intended walkable space or client navigation padding.")
        lines.append("")
        lines.append("| Cells | X range | Z range | Y range |")
        lines.append("| ---: | --- | --- | --- |")
        for f in large:
            b=f['bbox']; h=f['height_range']
            lines.append(f"| {f['cells']} | {b[0]:.1f}..{b[1]:.1f} | {b[2]:.1f}..{b[3]:.1f} | {h[0]:.2f}..{h[1]:.2f} |")
        lines.append("")
    else:
        lines.append(f"No large client-navigation area was found without a server contact. There may still be smaller disconnected pieces; see `{region}_structure.json`.")
        lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append("| Case | Class | Priority | A (x, z; y) | B (x, z; y) | Server path | Client walk | Straight line | Extra vs walk | Missing cells | Evidence |")
    lines.append("| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |")
    for c in acc:
        e=extra(c)
        pri='High' if e>=5 else ('Medium' if e>=2 else 'Minor')
        cls='A' if c.get('client_nav_clean',True) else 'B'
        a=c['a_pos']; b=c['b_pos']
        lines.append(f"| [{c['case_id']}](#{c['case_id'].lower()}) | {cls} | {pri} | ({a[0]:.1f}, {a[1]:.1f}; {a[2]:.2f}) | ({b[0]:.1f}, {b[1]:.1f}; {b[2]:.2f}) | {c['server_length']:.1f} m | {c.get('client_walk_length',0):.1f} m | {c['euclid']:.1f} m | +{e:.1f} m | {len(c['missing_cells'])} | [overview](cases/{c['case_id']}_overview.png) / [detail](cases/{c['case_id']}_detail.png) |")
    lines.append("")
    lines.append("## Cases")
    lines.append("")
    for c in acc:
        cid=c['case_id']; a=c['a_pos']; b=c['b_pos']; w=c['walk']
        cells=c.get('missing_cells',[])
        pr=probes.get(cid,{})
        bc=0
        blocked_names=[]
        for x,z,h in cells:
            cell=pr.get((int(x),int(z),round(float(h),3)))
            if cell and cell.get('export_blocked'):
                bc += 1
                for name in cell.get('export_blockers',[]):
                    if name not in blocked_names: blocked_names.append(name)
        cause=[]
        if bc==len(cells) and cells:
            cause.append("The production exporter's clearance capsule (radius 0.34 m, height 1.38 m) rejects all of these cells, while the real player capsule (radius 0.30 m, height 1.70 m) passes.")
            if blocked_names:
                cause.append("Blocking collider(s): " + ", ".join(blocked_names[:6]) + ".")
        elif bc==0:
            cause.append("No exporter clearance blocker was found at these cells; this points at navmesh sampling, scanline connectivity, height selection, or a graph seam.")
        else:
            cause.append(f"The exporter clearance capsule (radius 0.34 m, height 1.38 m) rejects {bc}/{len(cells)} cells; the rest are lost by sampling/connectivity or height selection.")
        if not c.get('client_nav_clean',True):
            cause.append("The real client walk also crossed cells absent from the client navmesh (a client-side navigation hole); the server is not the only layer missing this ground.")
        if links:
            cause.append("This map also contains a navigation link that the server ignores.")
        e=extra(c); cls='A' if c.get('client_nav_clean',True) else 'B'
        lines.append(f"### {cid}")
        lines.append("")
        lines.append(f"**Class {cls}** · **Priority:** {'High' if e>=5 else ('Medium' if e>=2 else 'Minor')} · **server extra vs client walk:** +{e:.1f} m · **missing cells:** {len(cells)}")
        lines.append("")
        lines.append(f"- **Map:** `{region}`")
        lines.append(f"- **Origin A:** x={a[0]:.3f}, z={a[1]:.3f}, y={a[2]:.3f}")
        lines.append(f"- **Destination B:** x={b[0]:.3f}, z={b[1]:.3f}, y={b[2]:.3f}")
        lines.append(f"- **Server route:** {len(c['route'])} waypoints, {c['server_length']:.2f} m, versus {c['euclid']:.2f} m straight-line and {c.get('client_walk_length',0):.2f} m actual client walk.")
        lines.append(f"- **Client direct walk:** succeeded in {w.get('frames')} physics frames; endpoint distance {w.get('end_distance',w.get('min_distance',0)):.2f} m; track touched {c.get('track_patch_hits',0)} candidate missing cell(s); client-navigation gap along track {c.get('client_nav_gap_m',0):.2f} m.")
        lines.append(f"- **Missing client-navigation cells in this cluster:** {len(cells)}. The cluster spans {c['bbox'][0]:.1f}..{c['bbox'][1]:.1f} in x and {c['bbox'][2]:.1f}..{c['bbox'][3]:.1f} in z.")
        lines.append(f"- **Likely cause from the current evidence:** {' '.join(cause)}")
        lines.append("")
        lines.append(f"![{cid} overview](cases/{cid}_overview.png)")
        lines.append("")
        lines.append(f"![{cid} detail](cases/{cid}_detail.png)")
        lines.append("")
        lines.append(f"Evidence data: [`cases/{cid}.json`](cases/{cid}.json). Path data is also in [`{region}_accepted.json`]({region}_accepted.json).")
        lines.append("")
        cp={'case_id':cid,'map':region,'class':cls,'priority':'high' if e>=5 else ('medium' if e>=2 else 'minor'),'origin_A':{'x':a[0],'z':a[1],'y':a[2]},'destination_B':{'x':b[0],'z':b[1],'y':b[2]},'server_path_length_m':c['server_length'],'straight_line_m':c['euclid'],'client_walk_length_m':c.get('client_walk_length',0),'extra_vs_client_walk_m':e,'client_navmesh_gap_m':c.get('client_nav_gap_m',0),'track_patch_hits':c.get('track_patch_hits',0),'server_route_waypoints':c['route'],'client_direct_walk':{'ok':w.get('walk_ok'),'frames':w.get('frames'),'track':w.get('track')},'missing_client_nav_cells':cells,'likely_cause':cause}
        (outdir/'cases'/f'{cid}.json').write_text(json.dumps(cp,indent=2))

    lines.append("## Rejected candidates")
    lines.append("")
    if rejected:
        lines.append("These candidates did not meet the full acceptance test (3D endpoint, no fall, the real walk must use the candidate patch, and the server route must be longer than that walk). No case is reported for them:")
        lines.append("")
        for r in rejected:
            reason='; '.join(r.get('reasons',[]))
            lines.append(f"- cluster {r.get('cluster')} at A {tuple(round(v,2) for v in r.get('a_pos',[]))} / B {tuple(round(v,2) for v in r.get('b_pos',[]))} — {reason}.")
    else:
        lines.append("None.")
    lines.append("")
    (outdir/'index.md').write_text('\n'.join(lines))
    print(region,'report',len(acc),'cases',outdir/'index.md')
if __name__=='__main__': main(sys.argv[1])
