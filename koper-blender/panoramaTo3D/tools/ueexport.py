"""Export an area for Unreal: which models, where, what every material is, and where things stand.

    uv run python -m tools.ueexport [--area areas/nw-street] [--models ...] [--grass-density 6]

Writes out/ue/<area name>/:
  scene.json  models (GLB path, offset from the area origin in metres), every material of every model with its
              surface class (CLASSES below: asphalt, pavers, grass_lawn, glass, leaves, ...), the sun, the trees
              (trees.json) and signs/furniture (signs.json) as instance lists.
  layers/     the recognition layers as overlay GLBs + labels.json (tools/uelayers.py), shown in UE under Layers/
  grass.json  scatter points for grass per grass class: [e, n, h, yaw_deg, scale, r, g, b, fit] in metres from the area
              origin, sampled area-weighted on the ground model's triangles of that class, with the linear ground
              colour under each (for UE grass meshes; M_KoperGrass2 takes the green from it).

The Unreal side (ue/build_scene.py, run in the editor with tools.ue) imports the GLBs and gives every class the UE
material that ue/material_map.json names (Fab/Megascans or our own masters), so swapping a look never touches the
models. Our own meshes and textures stay as stand-ins for anything not mapped. No imagery goes into this export.
"""
from __future__ import annotations

import argparse
import json
import re
import struct

import numpy as np
import trimesh

from p3d.area import Area
from tools.common import ROOT
from tools.lookat import parse_view

AREA_MODELS = ["nw_street_ground_d", "nw_street_vegetation_c", "koper_office", "b100200000309443550"]
SUN = {"az_deg": 125.0, "el_deg": 38.0}  # the September morning of the panoramas

# material name -> surface class, first match wins (names as our builders write them)
CLASSES = [
    (r"^ground_backing", "ground_backing"),
    (r"^asph_", "asphalt"),
    (r"^red$", "paving_red"),
    (r"^paint_white", "road_paint"),
    (r"^paint_decal_(manhole|cover|valve|grate)", "ironwork"),
    (r"^paint_", "grime_decal"),
    (r"^kerb_granite", "kerb_granite"),
    (r"^kerb_", "kerb_concrete"),
    (r"^setts", "setts"),
    (r"^stone_slabs_sawn", "stone_slabs_sawn"),
    (r"^stone_slabs", "stone_slabs"),
    (r"^(stone_band|line_band)", "stone_band"),
    (r"^(sett_paving|line_setts)", "sett_mortar"),
    (r"^line_(drain|slot)", "drain_channel"),
    (r"^struct_(ashlar|granite)", "stone_ashlar"),
    (r"^struct_tread", "stone_steps"),
    (r"^struct_rubble", "stone_wall"),
    (r"^struct_plaster", "plaster"),
    (r"^struct_concrete", "concrete"),
    (r"^pavers$", "grass_pavers"),  # concrete lattice with grass in the openings
    (r"^blocks$", "pavers"),
    (r"^grass_lawn|^turf$", "grass_lawn"),
    (r"^grass_rough", "grass_rough"),
    (r"^dirtgrass", "grass_dirt"),
    (r"^(soil|furniture_soil)", "soil"),
    (r"^mulch", "mulch"),
    (r"^gravel", "gravel"),
    (r"^veg_tuft", "grass_tuft"),
    (r"^veg_bush|^mass_", "foliage_mass"),
    (r"^leaves_", "leaves"),
    (r"^bark_", "bark"),
    (r"^furniture_lamp_lens", "lamp_lens"),
    (r"^furniture_", "furniture"),
    (r"glass", "glass"),
    (r"^plaster", "plaster"),
    (r"^(concrete|flat)$", "concrete"),
    (r"^(frame|steel|rail_grey|mesh|screen|fin|panel_grey|metal)", "metal"),
    (r"^(roof|membrane|spandrel_roof)", "roof"),
    (r"^(blind|awning)", "blind"),
    (r"^(streaks|shadow)$", "grime_decal"),
]
PATCH_R = 0.3  # m: radius of the grass patches (tools.grassclump PATCH_M / 2)
NO_GRASS = {"ironwork", "kerb_concrete", "kerb_granite", "furniture", "soil", "mulch", "gravel", "setts", "pavers",
            "concrete", "asphalt", "grass_pavers", "paving_red", "road_paint", "lamp_lens", "bark", "stone_slabs",
            "stone_slabs_sawn", "stone_band", "sett_mortar", "drain_channel", "stone_ashlar", "stone_steps", "stone_wall"}
GRASS = {"grass_lawn": 1.0, "grass_rough": 1.0, "grass_dirt": 0.35}  # relative scatter density


def classify(name: str) -> str:
    """Fallback only, for GLBs written before the builders put the class into the material extras."""
    for pat, cls in CLASSES:
        if re.search(pat, name):
            return cls
    return "other"


ROLE_FALLBACK = {"road_paint": "paint", "grime_decal": "overlay", "ironwork": "decal", "furniture": "object",
                 "leaves": "object", "bark": "object", "foliage_mass": "object", "grass_tuft": "object",
                 "lamp_lens": "object"}


def gltf_json(path) -> dict:
    """The JSON chunk of a GLB (materials, nodes and their extras, which trimesh does not keep)."""
    with open(path, "rb") as f:
        f.read(12)
        n, kind = struct.unpack("<I4s", f.read(8))
        return json.loads(f.read(n))


def _materials(glb) -> dict:
    """Material name -> {class, role, phys, source}: the builder's extras when present, else the name rules."""
    out = {}
    for m in gltf_json(glb).get("materials", []):
        name, ex = m.get("name", ""), m.get("extras") or {}
        if ex.get("surface"):
            out[name] = {"class": ex["surface"], "role": ex.get("role", "base"), "phys": ex.get("phys"),
                         "source": "extras"}
        else:
            c = classify(name)
            out[name] = {"class": c, "role": "paint" if ex.get("paint") else ROLE_FALLBACK.get(c, "base"),
                         "phys": None, "source": "name"}
    return out


def _nodes(glb) -> dict:
    """Node name -> extras (use, region_ids, ...) for nodes that carry any."""
    return {n["name"]: n["extras"] for n in gltf_json(glb).get("nodes", []) if n.get("extras") and n.get("name")}


def _grass_points(scene: trimesh.Scene, density: float, mats: dict, seed: int = 7) -> dict:
    """Scatter points per grass class, area-weighted on the ground model's triangles of that class (stratified per
    triangle, so a lawn is covered evenly), each with the ground colour under it: [e, n, h, yaw_deg, scale, r, g, b, fit]
    with r, g, b linear (the triangle's vertex colours, which carry the photo's lawn colour, times its texture's
    mean). The grass meshes take their green from it, so the grass is as patchy, dry or lush as the photo. fit is the
    plan scale (0..1) that keeps a patch off kerbs, covers, posts and other surfaces."""
    from p3d.kit import srgb_to_linear

    rng = np.random.default_rng(seed)
    tris = {c: [] for c in GRASS}
    blockers = []  # footprints grass must not grow over: kerbs, covers, posts, other surfaces
    for name, T, gname in ((n, *scene.graph[n]) for n in scene.graph.nodes_geometry):
        g = scene.geometry[gname]
        mat = getattr(g.visual, "material", None)
        mn = getattr(mat, "name", "")
        c = mats.get(mn, {}).get("class") or classify(mn)
        if c in NO_GRASS:
            blockers.append(trimesh.transform_points(g.vertices, T)[g.faces])
        if c not in tris:
            continue
        v = trimesh.transform_points(g.vertices, T)
        va = getattr(g.visual, "vertex_attributes", {}) or {}
        vc = np.asarray(va["color"], float)[:, :3] / 255.0 if "color" in va else np.ones((len(v), 3))
        tex = getattr(mat, "baseColorTexture", None)
        tm = np.asarray(tex.convert("RGB").resize((64, 64)), float).reshape(-1, 3).mean(0) if tex is not None else np.full(3, 255.0)
        col = vc * srgb_to_linear(tm)  # linear
        tris[c].append((v[g.faces], col[g.faces]))
    # where grass may grow: the grass triangles minus the blockers, on a 5 cm grid; each patch is shrunk (in plan,
    # not in height) to the room it has there, and dropped where it has less than 6 cm (a patch is a 0.6 m disc
    # and grew onto kerbs and manhole covers from lawn points near them)
    allg = [p[0] for ps in tris.values() for p in ps]
    room = None
    if allg:
        import cv2
        from scipy.ndimage import distance_transform_edt
        G = np.concatenate(allg)[:, :, [0, 2]]
        lo = G.reshape(-1, 2).min(0) - 1
        hi = G.reshape(-1, 2).max(0) + 1
        cell = 0.05
        shape = tuple(np.ceil((hi - lo) / cell).astype(int)[::-1])
        mask = np.zeros(shape, np.uint8)
        q = lambda tt: np.round((tt[:, :, [0, 2]] - lo) / cell * 4).astype(np.int32)
        cv2.fillPoly(mask, list(q(np.concatenate(allg))), 1, shift=2)
        for B in blockers:
            cv2.fillPoly(mask, list(q(B)), 0, shift=2)
        dist = distance_transform_edt(mask) * cell
        room = lambda pts: dist[np.clip(((pts[:, 1] - lo[1]) / cell).astype(int), 0, shape[0] - 1),
                                np.clip(((pts[:, 0] - lo[0]) / cell).astype(int), 0, shape[1] - 1)]
    out = {}
    for c, parts in tris.items():
        if not parts:
            continue
        t = np.concatenate([p[0] for p in parts])  # glTF: x east, y up, z south
        tc = np.concatenate([p[1] for p in parts])
        area = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        k = area * density * GRASS[c]
        cnt = np.floor(k + rng.random(len(k))).astype(int)  # stratified: each triangle its own share
        idx = np.repeat(np.arange(len(t)), cnt)
        n = len(idx)
        r1, r2 = rng.random(n), rng.random(n)
        s = np.sqrt(r1)
        w = np.c_[1 - s, s * (1 - r2), s * r2]
        p = (w[:, :, None] * t[idx]).sum(1)
        col = (w[:, :, None] * tc[idx]).sum(1)
        enh = np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
        sc = rng.uniform(0.8, 1.2, n)
        if room is not None:
            r = room(p[:, [0, 2]])
            fit = np.clip(r / (PATCH_R * sc), 0, 1)  # plan scale that keeps the disc inside the grass
            ok = r > 0.06
            enh, sc, col, fit, n = enh[ok], sc[ok], col[ok], fit[ok], int(ok.sum())
        else:
            fit = np.ones(n)
        pts = np.column_stack([enh, rng.uniform(0, 360, n), sc, col, fit])
        out[c] = {"area_m2": round(float(area.sum()), 1), "points": np.round(pts, 3).tolist()}
    return out


def _grass_colour_map(grass: dict, out, res=0.25):
    """grass_colour.png + .json: the ground colour under the grass (linear values of grass.json, stored as sRGB) on a
    res-metre grid over all grass points, gaps filled from the nearest point and softened. M_KoperGrass2 samples it by
    world position, so the grass meshes need no per-instance data (setting 3 floats on each of ~30 000 instances
    from Python was the slowest part of a level build)."""
    from PIL import Image
    from scipy.ndimage import distance_transform_edt, gaussian_filter

    P = np.concatenate([np.asarray(v["points"], float) for v in grass.values() if len(v["points"])])
    if P.shape[1] < 8:
        return
    lo = P[:, :2].min(0) - 1.0
    hi = P[:, :2].max(0) + 1.0
    W, H = (np.ceil((hi - lo) / res).astype(int) + 1)
    acc = np.zeros((H, W, 3))
    cnt = np.zeros((H, W))
    ix = ((P[:, 0] - lo[0]) / res).astype(int)
    iy = ((hi[1] - P[:, 1]) / res).astype(int)  # row 0 = north
    np.add.at(acc, (iy, ix), P[:, 5:8])
    np.add.at(cnt, (iy, ix), 1)
    has = cnt > 0
    acc[has] /= cnt[has][:, None]
    _, (yy, xx) = distance_transform_edt(~has, return_indices=True)
    acc = acc[yy, xx]
    acc = np.stack([gaussian_filter(acc[..., c], 1.0) for c in range(3)], -1)
    srgb = np.where(acc <= 0.0031308, acc * 12.92, 1.055 * np.power(np.clip(acc, 0, None), 1 / 2.4) - 0.055)
    Image.fromarray(np.clip(srgb * 255, 0, 255).astype(np.uint8)).save(out / "grass_colour.png")
    (out / "grass_colour.json").write_text(json.dumps({"west_m": float(lo[0]), "north_m": float(hi[1]),
                                                       "width_m": float(W * res), "height_m": float(H * res)}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", default="areas/nw-street")
    ap.add_argument("--models", nargs="*", default=AREA_MODELS)
    ap.add_argument("--grass-density", type=float, default=7.0,
                    help="grass meshes per m2 on mown lawn (7: the 0.6 m discs of tools.grassclump cover it ~2x, no bare gaps)")
    ap.add_argument("--layers-model", default="nw_street_ground_d", help="model whose layers are shown (its FRAME, its own kerbs / surfaces if it has them)")
    ap.add_argument("--view", nargs="*", default=[], help="Street View links to set up as cameras")
    a = ap.parse_args(argv)
    area = Area(ROOT / a.area)
    origin = np.asarray(area.origin, float)
    out = ROOT / "out" / "ue" / area.dir.name
    out.mkdir(parents=True, exist_ok=True)
    models, trees, beds, signs, grass, instances = [], [], [], [], {}, []
    for name in a.models:
        d = ROOT / "out" / name
        man = json.loads((d / "manifest.json").read_text())
        glb = d / man["glb"]
        sc = trimesh.load(glb, force="scene")
        models.append({"name": name, "kind": man.get("kind", ""), "glb": str(glb),
                       "offset_m": (np.asarray(man["origin_e_n_h"], float) - origin).round(3).tolist(),
                       "materials": _materials(glb), "nodes": _nodes(glb)})
        off = np.asarray(man["origin_e_n_h"], float) - origin
        mod_ = __import__(f"models.{name}", fromlist=["x"])
        gp = getattr(mod_, "GROUND_PHOTO", None)
        if gp and (ROOT / gp["image"]).exists():  # the ground view as the ground's colour (Street View: stays local)
            from PIL import Image
            im = Image.open(ROOT / gp["image"]).convert("RGB")
            wm, hm = im.width * gp["px"], im.height * gp["px"]
            im = im.resize((8192, 4096) if im.width >= im.height else (4096, 8192), Image.LANCZOS)
            f_ = out / f"ground_photo_{name}.jpg"
            im.save(f_, quality=92)
            F_ = mod_.FRAME
            models[-1]["ground_photo"] = {"image": str(f_), "frame_origin_m": [float(F_.o[0]), float(F_.o[1])],
                                          "frame_u": [float(F_.u[0]), float(F_.u[1])],
                                          "grid": [gp["a0"], gp["b0"], wm, hm],
                                          "doc": "a = (p - origin) . u, b = (p - origin) . (u_y, -u_x) for p = [east, north] m "
                                                 "from the area origin; uv = ((a - a0) / w, (b - b0) / h)"}
        if man.get("kind") == "ground":
            for c, v in _grass_points(sc, a.grass_density, models[-1]["materials"]).items():
                v["points"] = (np.asarray(v["points"]) + np.r_[off, 0, 0, 0, 0, 0, 0]).round(3).tolist()
                grass[c] = v
            if (d / "signs.json").exists():
                for s in json.loads((d / "signs.json").read_text()):
                    s["position"] = (np.asarray(s["position"], float) + off).round(3).tolist()
                    signs.append(s)
        if (d / "instances.json").exists():  # one list per model: furniture, signs, trees, with collision shapes
            for it in json.loads((d / "instances.json").read_text()):
                if "position_m" in it:
                    it["position_m"] = (np.asarray(it["position_m"], float) + off).round(3).tolist()
                it["model"] = name
                instances.append(it)
        if (d / "trees.json").exists():
            for t in json.loads((d / "trees.json").read_text()):
                if "x" not in t:  # shrub beds and hedges: an outline in the same local metres
                    beds.append({k: t.get(k) for k in ("id", "name", "kind", "species", "form", "leaf", "height_m",
                                                       "width_m", "closed")}
                                | {"line": (np.asarray(t["line"], float) + off[:2]).round(3).tolist()})
                    continue
                trees.append({"id": t["id"], "name": t.get("name"), "species": t.get("species"),
                              "preset": t.get("preset"), "form": t.get("form"), "leaf": t.get("leaf"),
                              "position": [round(t["x"] + off[0], 3), round(t["y"] + off[1], 3),
                                           round(t["ground_z"] + off[2], 3)],
                              "height_m": t.get("height_m"), "crown_width_m": t.get("crown_width_m"),
                              "crown_base_m": t.get("crown_base_m"), "rotation_deg": t.get("rotation_deg", 0)})
    cameras = []
    if not a.view and (out / "scene.json").exists():  # keep the cameras of the last export
        cameras = json.loads((out / "scene.json").read_text()).get("cameras", [])
    for url in a.view:  # Street View links: the camera stands at the panorama (corrected pose), looks as the link
        pano, heading, pitch = parse_view(url)
        z = re.search(r",([\d.]+)y,", url)
        eye = np.asarray(area.panos[pano].centre, float)  # area frame = metres from the area origin
        cameras.append({"name": f"{pano[:6]}_{heading:.0f}", "eye_m": eye.round(3).tolist(), "heading_deg": heading,
                        "pitch_deg": pitch, "vfov_deg": float(z.group(1)) if z else 75.0})
    scene = {"area": area.dir.name, "origin_e_n_h": origin.tolist(), "crs": "EPSG:3794",
             "axes": "positions in metres from origin_e_n_h: [east, north, height]; UE cm: X=east, Y=-north, Z=height",
             "sun": SUN, "cameras": cameras, "models": models, "trees": trees, "beds": beds, "signs": signs,
             "instances": instances,
             "grass": {c: {"area_m2": v["area_m2"], "count": len(v["points"])} for c, v in grass.items()}}
    from tools.uelayers import build as build_layers  # recognition layers as overlays (tools/uelayers.py)
    scene["layers"], scene["labels"] = build_layers(a.layers_model)
    (out / "scene.json").write_text(json.dumps(scene, indent=1, ensure_ascii=False))
    (out / "grass.json").write_text(json.dumps({c: v["points"] for c, v in grass.items()}))
    _grass_colour_map(grass, out)
    cls = {}
    for m in models:
        for k, v in m["materials"].items():
            cls.setdefault(v["class"], []).append(k)
    for c in sorted(cls):
        print(f"{c:14s} {len(cls[c]):3d}  {', '.join(sorted(cls[c]))[:110]}")
    print({c: v["count"] for c, v in scene["grass"].items()}, len(trees), "trees", len(signs), "signs")
    print(out / "scene.json")


if __name__ == "__main__":
    main()
