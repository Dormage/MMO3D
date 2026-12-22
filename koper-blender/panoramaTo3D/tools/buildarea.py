"""Build an area model (ground or vegetation): GLB, manifest, instance lists, overlap, coverage and (ground) terrain
checks (p3d/terraincheck.py: lumps, ridges and peaks; fails over its limits).

    uv run python -m tools.buildarea <model>
"""
from __future__ import annotations

import argparse
import importlib
import json
from datetime import datetime, timezone

import numpy as np
import trimesh

from p3d.area import Area
from p3d.paint import overlap_view, paint_view
from p3d.zfight import find_overlaps
from tools.common import ROOT


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    area = Area(ROOT / mod.AREA)
    out = ROOT / "out" / a.model
    out.mkdir(parents=True, exist_ok=True)
    cuts = []
    if getattr(mod, "KIND", "ground") == "ground":  # raised structures built as solids: cut out of the terrain
        from p3d.variant_c.structures import model_cuts
        cuts = model_cuts(mod)
    if getattr(mod, "TERRAIN_RAISED", None) or cuts:  # a ground model's own threshold for raised class-2 features (p3d.area)
        area.__dict__["terrain"] = area.terrain_raised(**(getattr(mod, "TERRAIN_RAISED", None) or {}), cuts=cuts)
    B = mod.build(area.terrain) if getattr(mod, "KIND", "ground") == "ground" else mod.build(area)
    context = ROOT / "ground-context.json"
    applied = {}
    if getattr(mod, "KIND", "ground") == "vegetation" and context.is_file():
        from p3d.trees import apply_tree_anchors
        applied = apply_tree_anchors(B, area, json.loads(context.read_text()).get("tree_anchors", {}))
    glb = out / f"{a.model}.glb"
    tris = B.export(glb)
    # paint lies 1 mm above the ground on purpose (docs/integration.md): count overlaps without it, and paint
    # against paint on its own (both must be 0)
    has_mats = hasattr(B, "f") and hasattr(B, "materials")
    ov = find_overlaps(overlap_view(B) if has_mats else B) if hasattr(B, "f") else []
    ov_paint = find_overlaps(paint_view(B)) if has_mats and paint_view(B).f else []
    scene = trimesh.load(glb)
    lo, hi = scene.bounds
    man = {"kind": getattr(mod, "KIND", "ground"), "id": getattr(mod, "ID", a.model), "glb": glb.name, "crs": "EPSG:3794",
           "origin_e_n_h": area.origin.tolist(), "axes": "glTF: +x east, +y up, -z north, metres from origin_e_n_h; height datum as the lidar",
           "bbox_local_xyz": np.round([[lo[0], -hi[2], lo[1]], [hi[0], -lo[2], hi[1]]], 2).tolist(), "triangles": tris,
           "bytes": glb.stat().st_size, "model_file": f"models/{a.model}.py", "job": str(mod.AREA), "inferred": list(getattr(mod, "INFERRED", [])),
           "overlapping_faces": len(ov), "overlapping_paint_faces": len(ov_paint), "height_maps": getattr(B, "height_maps", {}),
           "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if applied:
        man["tree_anchors"] = applied
    if hasattr(B, "coverage"):
        man["coverage"] = round(B.coverage(), 4)
    if man["kind"] == "ground" and area.meta.get("studio_ground") and hasattr(mod, "layers"):
        from p3d.paving_review import inspect_bands
        man["paving_checks"] = inspect_bands(area, mod.FRAME, mod.layers().get("surfaces", {}))
        for row in man["paving_checks"]:
            print(f"WARN stone band {row['id']}: {row['issue']}")
    if getattr(mod, "POSE_REPORT", None):
        man["poses"] = mod.POSE_REPORT  # ground models: the G1 numbers, panoramas fitted / switched off, status
    if getattr(mod, "OLD_PHOTOS_ONLY", None):
        man["from_old_photos_only"] = list(mod.OLD_PHOTOS_ONLY)
    # what the materials and ground nodes are (GLB extras, p3d.semantics), and faces wound into their solid
    man["materials"] = getattr(B, "material_table", {})
    if man["kind"] == "ground":
        from p3d.glb import edit_json
        from p3d.ground_finishes import tag

        def finishes(doc):
            man["materials"] = tag(doc, man["id"], specs=getattr(B, "materials", {}),
                                   heights=man["height_maps"], semantics=man["materials"],
                                   overrides=getattr(mod, "FINISHES", {}))

        edit_json(glb, finishes)
        man["bytes"] = glb.stat().st_size
        man["render_package"] = "materials.json"
        package = {"schema": 1, "id": str(man["id"]), "kind": "ground", "origin_e_n_h": man["origin_e_n_h"],
                   "levels": {"2": {"file": glb.name, "materials": man["materials"]}}, "height_maps": man["height_maps"]}
        (out / man["render_package"]).write_text(json.dumps(package, indent=1))
    if getattr(B, "node_extras", None):
        uses = {}
        for node, ex in B.node_extras.items():
            uses.setdefault(ex["use"], []).append(node)
        man["nodes_by_use"] = {u: sorted(v) for u, v in sorted(uses.items())}
    man["inward_faces"], fails = orientation(B)
    man["inward_faces_total"] = sum(v["inward"] for v in man["inward_faces"].values() if isinstance(v, dict) and "inward" in v)
    terr = None
    if hasattr(B, "ftag"):  # a ground model: lumps, ridges, peaks in the surfaces (p3d.terraincheck)
        from p3d.terraincheck import check_glb, summary

        terr = check_glb(glb, getattr(mod, "FRAME", None), getattr(mod, "TERRAIN_LIMITS", None))
        man["terrain_check"] = terr
    if getattr(B, "props", None):
        F = mod.FRAME
        inst = []
        for i, p in enumerate(B.props):
            xy = F.to_world(np.array([*p["ab"], 0.0]))[:2]
            q = {k: v for k, v in p.items() if k not in ("ab",)}
            q.update({"id": f"{p['type']}_{i:03d}", "x": round(float(xy[0]), 2), "y": round(float(xy[1]), 2)})
            if "facing_ab" in p:
                f = F.to_world(np.array([*p["facing_ab"], 0.0])) - F.to_world(np.zeros(3))
                q["facing_deg_from_north"] = round(float(np.degrees(np.arctan2(f[0], f[1])) % 360), 1)
                q.pop("facing_ab")
            inst.append(q)
        (out / "props.json").write_text(json.dumps(inst, indent=1))
        man["props"] = "props.json"
    for k in ("trees", "signs"):
        if getattr(B, k, None):
            (out / f"{k}.json").write_text(json.dumps(getattr(B, k), indent=1))
            man[k] = f"{k}.json"
    # one instance list for engines (furniture and signs, or trees, shrubs and beds): docs/integration.md
    (out / "instances.json").write_text(json.dumps(getattr(B, "instances", []), indent=1, ensure_ascii=False))
    man["instances"] = "instances.json"
    (out / "manifest.json").write_text(json.dumps(man, indent=1))
    print(f"{glb}: {tris} triangles, {man['bytes'] / 1e6:.2f} MB, overlaps {len(ov)} (paint {len(ov_paint)})" + (f", coverage {man['coverage']:.1%}" if "coverage" in man else ""))
    print("inward faces:", {k: v["inward"] if isinstance(v, dict) else v for k, v in man["inward_faces"].items()})
    if terr is not None:
        print(summary(terr))
    if fails:
        raise SystemExit(f"FAILED: faces wound into their solid (would draw inside-out in Unreal): {fails}; see "
                         f"manifest.json inward_faces")
    if terr is not None and terr["failed"]:
        raise SystemExit(f"FAILED: terrain spikes / steep ground over the limits {terr['failed']} (worst: "
                         f"{terr['surfaces']['worst'][:3]}); see manifest.json terrain_check (p3d/terraincheck.py)")
    return B


# checks that must be 0 (the build fails otherwise): kerbs and street furniture; the rest is reported
MUST_BE_ZERO = ("kerbs", "furniture", "bushes", "trunks_and_masses")


def orientation(B):
    """Faces whose front points into their solid (p3d.orient), per part of the model. Returns (report, failures)."""
    from p3d.orient import inward_buf, inward_builder, inward_ground, merge_counts

    rep = {}
    if hasattr(B, "ftag"):  # a ground builder (p3d.variant_c.kitc.GroundC)
        edge = None
        if getattr(B, "extent", None) is not None and getattr(B, "frame", None) is not None:
            from shapely.geometry import Polygon
            xy = np.asarray(B.extent.exterior.coords)
            edge = Polygon(B.frame.to_world(np.c_[xy, np.zeros(len(xy))])[:, :2])  # the model's edge, builder coordinates
        rep["kerbs"] = inward_ground(B, prefixes=("kerb",), edge=edge)
        protos = getattr(B, "furniture_protos", {}) or {}
        parts = [inward_buf(b) for b in protos.values()]
        if getattr(B, "furniture_world", None) is not None:
            parts.append(inward_buf(B.furniture_world))
        rep["furniture"] = merge_counts(*parts) if parts else {"checked": 0, "inward": 0, "by_material": {}}
        rep["furniture"]["prototypes"] = len(protos)
        rep["bushes"] = inward_builder(B, mats=("veg_bush",))
        # ground surfaces must face up
        down, checked = 0, 0
        for mat, faces in B.f.items():
            if not faces or mat.startswith(("kerb", "veg")):
                continue
            V = np.asarray(B.v[mat], float)
            T = V[np.asarray(faces)]
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            ln = np.linalg.norm(n, axis=1)
            ok = ln > 1e-12
            nz = n[ok, 2] / ln[ok]
            checked += int(ok.sum())
            down += int((nz < -0.3).sum())
        rep["ground_facing_down"] = {"checked": checked, "inward": down, "by_material": {}}
    elif hasattr(B, "orientation"):  # vegetation (p3d.trees.Vegetation)
        rep["trunks_and_masses"] = B.orientation
    fails = {k: v["inward"] for k, v in rep.items() if k in MUST_BE_ZERO + ("ground_facing_down",) and v["inward"] > 0}
    return rep, fails


if __name__ == "__main__":
    main()
