"""Build a model's GLB.

    uv run python -m tools.build <model>

Set HISTORICAL = True in historic recipes to enable the automatic stone pass.
Use --stone-finish auto|on|off to override the Studio workspace setting.

Writes out/<model>/<model>.glb, <model>.stats.json and openings.json (every window, shopfront and loggia).
"""
from __future__ import annotations

import argparse
import json

from datetime import datetime, timezone

import numpy as np

from tools.common import Model, ROOT
from pathlib import Path
from p3d import architecture, facade_completion, building_detail, building_fit, stone_finish


def floor_rings(m):
    """Use the exact same surveyed floor boundaries in checks and exports."""
    result = {}
    for attr, key in (("FLOOR_EXTENSIONS", "floor_extensions_en"), ("FLOOR_SETBACKS", "floor_setbacks_en")):
        if rings := getattr(m.mod, attr, None):
            result[key] = {}
            for level, ring in rings.items():
                points = np.column_stack((ring, np.zeros(len(ring))))
                en = m.frame.to_world(points)[:, :2] + m.job.origin[:2]
                result[key][str(level)] = en.round(4).tolist()
    return result


def write_manifest(m: Model, glb, triangles: int, kind: str | None = None, extra: dict | None = None):
    """manifest.json next to the GLB: what 3dkp needs to place the file in the world (docs/integration.md)."""
    import trimesh

    scene = trimesh.load(glb)
    lo, hi = scene.bounds  # glTF frame: x east, y up, z south
    manifest = {
        "kind": kind or getattr(m.mod, "KIND", "building"),
        "id": getattr(m.mod, "ID", m.name),
        "glb": glb.name,
        "crs": "EPSG:3794",
        "origin_e_n_h": m.job.origin.tolist(),
        "axes": "glTF: +x east, +y up, -z north, metres from origin_e_n_h; height datum as the lidar",
        "bbox_local_xyz": [[lo[0], -hi[2], lo[1]], [hi[0], -lo[2], hi[1]]],
        "triangles": triangles,
        "bytes": glb.stat().st_size,
        "model_file": f"models/{m.name}.py",
        "job": str(m.mod.JOB),
        "inferred": list(getattr(m.mod, "INFERRED", [])),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    manifest["bbox_local_xyz"] = np.round(manifest["bbox_local_xyz"], 2).tolist()
    manifest.update(floor_rings(m))
    manifest.update(extra or {})
    (glb.parent / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return manifest


def facade_context(m):
    path = ROOT / "facade_context.json"
    if not path.is_file():
        return {}
    context = json.loads(path.read_text())
    if str(context["id"]) != str(m.mod.ID):
        return {}
    if not np.allclose(context["origin_e_n_h"], m.job.origin, atol=.01, rtol=0):
        raise ValueError("Façade context is in a different survey frame")
    return context


def completed_build(mod, context, *, stone_mode=None):
    builder, report = facade_completion.build(mod, context)
    building_detail.apply(builder, mod)
    stone_finish.finish(builder, mod, context, stone_mode)
    return builder, report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--check-lods", action="store_true", help="Compatibility option. All levels are checked by default.")
    ap.add_argument("--output", type=Path, help="Isolated output directory for this model")
    ap.add_argument("--stone-finish", choices=("auto", "on", "off"),
                    help="Weather exposed masonry after detailing (default: project setting or auto)")
    a = ap.parse_args(argv)
    m = Model(a.model)
    if a.output:
        m.out = a.output
        m.out.mkdir(parents=True, exist_ok=True)
    context = facade_context(m)
    B, report = completed_build(m.mod, context, stone_mode=a.stone_finish)
    fit = building_fit.check(m, B, context)
    for issue in building_fit.floor_issues(m.job.dir, m.mod.ID, floor_rings(m)):
        fit["issues"].append(issue)
        fit["failed"] = True
        print(f"Floor {issue['level']} · {issue['reason']}")
    (m.out / "building-fit.json").write_text(json.dumps(fit, indent=1))
    for issue in fit["issues"]:
        print("Survey", issue["status"], issue["id"], issue["kind"], issue.get("wall", ""),
              issue.get("offset_m", issue.get("delta_m", "")))
    inferred = list(getattr(m.mod, "INFERRED", []))
    if B.detail_report["mode"] == "automatic":
        inferred.append("Procedural surface grain, joinery profiles and clay roof edge details are estimates.")
    for item in report:
        note = f"{item['wall']}: {item['count']} inferred windows ({item['source']})"
        print(note)
        inferred.append(note)
    tags = getattr(m.mod, "MATERIAL_TAGS", {})
    inward = building_detail.repair_winding(B)
    glb = m.out / f"{a.model}.glb"
    tris = B.export(glb, building=m.mod.ID, tags=tags)
    stats = {"triangles": tris, "bytes": glb.stat().st_size, "openings": len(B.openings), "by_material": B.stats()}
    (m.out / f"{a.model}.stats.json").write_text(json.dumps(stats, indent=1))
    (m.out / "openings.json").write_text(json.dumps(B.openings))
    # Export explicit corrections as local evidence, outside portable scene files.
    overrides = {pid: {k: v[k] for k in ("centre", "cam_from_world", "warp") if k in v}
                 for pid, v in m.job.override_poses.items()
                 if not v.get("skip") and "centre" in v and "cam_from_world" in v}
    (m.out / "camera-overrides.json").write_text(json.dumps(overrides, default=lambda a: a.tolist()))
    from p3d.zfight import find_overlaps

    ov = find_overlaps(B)
    # a building has no instances of its own yet (entrances would go here): an empty list keeps one format per model
    (m.out / "instances.json").write_text("[]")
    levels = {"2": dict(file=glb.name, triangles=tris, materials=B.material_table,
                        overlaps=len(ov), inward=inward["inward"], detail=B.detail_report)}
    heights = dict(B.height_maps)
    # Levels share displacement sidecars. Write close-view maps last so the
    # street mesh cannot replace a high-resolution height field.
    for lod in (3, 1, 0):
        token = architecture.level.set(lod)
        try:
            detail, _ = completed_build(m.mod, context, stone_mode=a.stone_finish)
        finally:
            architecture.level.reset(token)
        if detail.openings != B.openings:
            raise ValueError(f"LOD{lod} changed the building opening register")
        bad = building_detail.repair_winding(detail)["inward"]
        dst = m.out / f"lod{lod}.glb"
        count = detail.export(dst, building=m.mod.ID, tags=tags)
        heights.update(detail.height_maps)
        levels[str(lod)] = dict(file=dst.name, triangles=count, materials=detail.material_table)
        clashes = len(find_overlaps(detail))
        levels[str(lod)].update(overlaps=clashes, inward=bad)
        print(f"LOD{lod}: {clashes} overlapping pairs, {bad} suspect inward triangles")
        levels[str(lod)]["detail"] = detail.detail_report
        print(f"LOD{lod}: {count} triangles, {len(detail.material_table)} materials")
    stone = levels["0"]["detail"]["stone_finish"]
    print(f"Stone finish {stone['status']} · {stone['edges']} worn edges at LOD0")
    if stone["status"] == "applied" and stone_finish.NOTE not in inferred:
        inferred.append(stone_finish.NOTE)
    unknown = sorted({slot for row in levels.values() for slot, info in row["materials"].items()
                      if info["koper"]["key"] == "unknown"})
    if unknown:
        print("Unresolved finish slots:", ", ".join(unknown))
    quality = dict(version=1, survey="building-fit.json", unresolved_slots=unknown,
                   failed=fit["failed"] or any(row["inward"] or row["overlaps"] for row in levels.values()))
    if quality["failed"]:
        print("ACTION: Review building-fit.json and materials.json before Studio registration.")
    package = dict(schema=1, id=str(m.mod.ID), origin_e_n_h=m.job.origin.tolist(),
                   levels=levels, height_maps=heights,
                   views=[dict(name=shot["name"], eye=m.frame.to_world(shot["eye"]).tolist(),
                               target=m.frame.to_world(shot["target"]).tolist(), hfov=shot.get("fov_deg", 60))
                          for shot in getattr(m.mod, "SHOTS", []) if "eye" in shot and "target" in shot],
                   facade_completion=report,
                   inferred=["Render profile dimensions and room proxies are visual estimates.",
                             *inferred])
    (m.out / "materials.json").write_text(json.dumps(package, indent=1))
    write_manifest(m, glb, tris, extra={"stone_finish": stone, "building_quality": quality, "render_package": "materials.json", "facade_completion": report,
                                        "observed_walls": sorted(facade_completion.observed_walls(m.mod)),
                                        "inferred": inferred, "overlapping_faces": len(ov), "height_maps": B.height_maps,
                                        "materials": getattr(B, "material_table", {}), "inward_faces": {"building": inward},
                                        "inward_faces_total": inward["inward"], "instances": "instances.json"})
    from tools.render_review import geometry_sheet
    geometry_sheet(m.out)
    print(f"{glb}: {tris} triangles, {stats['bytes'] / 1e6:.2f} MB, {len(B.openings)} openings, inward faces {inward['inward']}")
    if ov:
        print(f"WARNING: {len(ov)} pairs of overlapping coplanar faces will flicker; run tools.zfight {a.model}")
    if inward["inward"]:
        print(f"WARNING: {inward['inward']} faces wound into their piece: "
              f"{ {k: v['inward'] for k, v in inward['by_material'].items() if v['inward']} }")
    return B


if __name__ == "__main__":
    main()
