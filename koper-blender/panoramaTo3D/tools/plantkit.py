"""Plant kit gallery: every p3d.plantgen preset, parameter sweeps, shrubs, hedges and an instancing test, rendered
at street level with Blender and laid out as labelled sheets.

    uv run python -m tools.plantkit [--only presets_a,sweep_trunk,...] [--no-render] [--samples 32]

Goes through p3d.trees.Vegetation (plan(), variants, rotations, tints, dedupe), so what it shows is what an area
model gets. Writes out/plantkit/: plantkit.glb (the kit), plantkit.json (triangles per mesh, mesh families, sizes),
renders/<group>.png and sheets/<group>.jpg (render + caption: what each plant is, left to right), and
sheets/index.jpg (all groups). Everything is generated: no photo pixels.
"""
from __future__ import annotations

import argparse
import json
import subprocess

import numpy as np
import trimesh
from PIL import Image, ImageDraw

from p3d.plantgen import PRESETS, ShrubParams, TreeParams, make, plan, triangles
from p3d.trees import Vegetation
from tools.common import ROOT, blender

GAP = 140.0
TOP_VIEWS = ("sweep_width_xy", "hedges", "instancing", "shrubs")


class _Flat:
    """Identity frame and flat terrain."""

    def to_world(self, abz):
        return np.asarray(abz, float)


def _tree(label, **kw):
    return ("tree", label, TreeParams(**kw))


def _shrub(label, **kw):
    return ("shrub", label, ShrubParams(**kw))


def groups():
    trees = [n for n, p in PRESETS.items() if p.kind in ("tree", "palm")]
    shrubs = [n for n, p in PRESETS.items() if p.kind in ("shrub", "clipped")]
    G = {
        "presets_a": [_tree(n, preset=n) for n in trees[:8]],
        "presets_b": [_tree(n, preset=n) for n in trees[8:]],
        "shrubs": [_shrub(n, preset=n) for n in shrubs] + [_shrub("mound 0.8 m, clipped", preset="mound", height=0.8, width=1.4, clipped=True),
                                                           _shrub("upright 1.6 m, dense 1.5", preset="upright", height=1.6, density=1.5)],
        "sweep_trunk": [_tree(f"broadleaf 10 m, clear trunk {t} m", preset="broadleaf", height=10, clear_trunk=t, crown_base=t)
                        for t in (1.2, 2.5, 4.0, 5.5)]
                       + [_tree(f"stone pine 10 m, clear trunk {t} m", preset="stone_pine", height=10, clear_trunk=t, crown_base=max(t, 4.5))
                          for t in (2.5, 4.5, 6.5)],
        "sweep_crown_height": [_tree(f"lime, crown {c} m on 2.5 m", preset="lime", height=2.5 + c, crown_base=2.5) for c in (3, 5, 7, 9)]
                              + [_tree(f"stone pine, crown {c} m on 4 m", preset="stone_pine", height=4 + c, crown_base=4) for c in (2.5, 4, 6)],
        "sweep_width": [_tree(f"broadleaf 9 m, width {w} m", preset="broadleaf", height=9, crown_width=w) for w in (3, 5, 7, 9, 11)]
                       + [_tree(f"stone pine 8 m, width {w} m", preset="stone_pine", height=8, crown_width=w) for w in (5, 8, 11)],
        "sweep_width_xy": [_tree(f"broadleaf, width {wx} x {wy} m", preset="broadleaf", height=9, crown_width=(wx, wy)) for wx, wy in
                           ((7, 7), (9, 5), (5, 9), (10, 4))],
        "sweep_shape": [_tree(f"broadleaf, shape {s}", preset="broadleaf", height=9, crown_width=6, shape=s)
                        for s in ("round", "oval", "ovoid", "vase", "spreading", "weeping", "narrow_conical", "columnar")],
        "sweep_lean_density": [_tree(f"olive, lean {l} m", preset="olive", height=5.5, lean=l, lean_dir=0) for l in (0, 1.0, 2.0)]
                              + [_tree(f"plane, density {d}", preset="plane", height=9, density=d) for d in (0.5, 1.0, 1.5)],
    }
    return G


HEDGES = [  # (label, line, kwargs), placed along x in the hedge group
    ("clipped hedge 1.4 x 0.8 m, flat top", [(0, 0), (6, 0)], dict(height=1.4, width=0.8, top="flat")),
    ("clipped hedge 1.0 x 0.7 m, round top", [(0, 0), (6, 0)], dict(height=1.0, width=0.7, top="round", foliage="box")),
    ("loose hedge 1.8 x 1.2 m", [(0, 0), (6, 0)], dict(height=1.8, width=1.2, top="loose", clipped=False, foliage="pittosporum")),
    ("L-shaped clipped hedge 2.0 m", [(0, 0), (5, 0), (5, 4)], dict(height=2.0, width=0.9, foliage="laurel")),
    ("ring hedge 0.8 m", [(0, 0), (4, 0), (4, 3), (0, 3)], dict(height=0.8, width=0.5, closed=True, foliage="box")),
    ("bed of bushes 0.8 m", [(0, 0), (6, 0.5), (6.5, 4), (2, 4.5), (-0.5, 2.5)], dict(height=0.8, fill=True, clipped=False, foliage="pittosporum")),
    ("juniper bed 0.45 m", [(0, 0), (5, 0), (5, 3.5), (0, 3.5)], dict(height=0.45, fill=True, clipped=False, foliage="juniper")),
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args(argv)
    out = ROOT / "out" / "plantkit"
    for d in ("renders", "sheets"):
        (out / d).mkdir(parents=True, exist_ok=True)
    V = Vegetation(_Flat(), lambda xy: np.zeros(len(xy)))
    G = groups()
    names = list(G) + ["hedges", "instancing"]
    if a.only:
        names = [n for n in names if n in a.only.split(",")]
    shots, captions, stats = [], {}, {"meshes": {}, "plants": {}}
    for gi, name in enumerate(names):
        oy = gi * GAP
        ox = gi * GAP
        labels, xs, H = [], [], 4.0
        if name == "hedges":
            x = 0.0
            for k, (label, line, kw) in enumerate(HEDGES):
                pts = np.asarray(line, float)
                span = np.ptp(pts[:, 0]) + 2.5
                V.add_hedge(f"{name}_{k}", (pts - [pts[:, 0].min(), 0]) + [ox + x, oy], **kw)
                labels.append(label)
                xs.append(x + span / 2)
                x += span
                H = max(H, kw["height"] * 2)
            width = x
        elif name == "instancing":
            # a row of identical young limes 5 m apart and a group of young stone pines: variants and rotations
            for k in range(8):
                V.add_tree(f"{name}_lime_{k}", (ox + k * 5.5, oy + 6), TreeParams("lime", height=8, crown_width=5))
            for k, (dx, dy) in enumerate(((0, 0), (5, 1), (10, -0.5), (2.5, -4.5), (7.5, -4), (12.5, -4.5))):
                V.add_tree(f"{name}_pine_{k}", (ox + 8 + dx, oy - 4 + dy), TreeParams("stone_pine_young", height=7, crown_width=5.5))
            labels = ["8 identical limes (8 m, 5 m wide) 5.5 m apart behind 6 young stone pines: variants, rotations and tints chosen per neighbour"]
            xs = [20.0]
            width, H = 40.0, 9.0
        else:
            x = 0.0
            for k, (kind, label, p) in enumerate(G[name]):
                pl = plan(p)
                w = max(pl.dims["wx"], pl.dims["wy"])
                x += w / 2
                add = V.add_tree if kind == "tree" else V.add_shrub
                add(f"{name}_{k}", (ox + x, oy), p, variant=0, rotation_deg=0.0 if not pl.rot_free else 20.0)
                labels.append(label)
                xs.append(x)
                x += w / 2 + 1.5
                H = max(H, pl.dims["height"])
                stats["plants"][f"{name}_{k}"] = {"label": label, "mesh": pl.family, "shared": pl.shared}
            width = x
        cx = ox + width / 2
        dist = max(width / 2 / np.tan(np.radians(28)) * 1.02, H * 1.9)
        eye_y = oy - dist if name != "hedges" else oy - dist * 0.8
        ez = H * 0.5 if name not in ("shrubs", "hedges") else max(2.5, H)  # level camera: plants fill the middle band
        shots.append({"name": name, "eye": [cx, eye_y, ez], "target": [cx, oy, H * 0.5 if ez == H * 0.5 else 0.3], "fov_deg": 60,
                      "size": [1600, 600]})
        if name in TOP_VIEWS:
            shots.append({"name": f"{name}_top", "eye": [cx, oy, 60.0], "target": [cx, oy, 0.0], "ortho_scale": width + 6,
                          "size": [1600, 700 if name == "instancing" else 500]})
        captions[name] = (labels, xs, width, cx)
    glb = out / "plantkit.glb"
    tris = V.export(glb)
    for rec in V.trees:
        if "mesh" in rec:
            stats["plants"].setdefault(rec["id"], {}).update({"mesh": rec["mesh"], "variant": rec.get("variant"), "rotation_deg": rec.get("rotation_deg"),
                                                             "scale": rec.get("mesh_scale"), "tint": rec.get("tint")})
        else:
            stats["plants"][rec["id"]] = {"triangles": rec.get("triangles"), "footprint_m2": rec.get("footprint_m2"), "kind": rec["kind"]}
    for n, p in PRESETS.items():
        params = ShrubParams(n) if p.kind in ("shrub", "clipped") else TreeParams(n)
        stats["meshes"][n] = triangles(make(params))
    stats["triangles_total"], stats["bytes"] = tris, glb.stat().st_size
    (out / "plantkit.json").write_text(json.dumps(stats, indent=1))
    print(f"{glb}: {tris} triangles, {glb.stat().st_size / 1e6:.1f} MB")
    for n, t in stats["meshes"].items():
        print(f"  {n:18s} {t}  total {sum(t.values())}")
    if a.no_render:
        return
    # render copy with a ground plane
    sc = trimesh.load(glb)
    g = trimesh.creation.box(extents=[GAP * (len(names) + 2) * 1.5, 0.2, GAP * (len(names) + 2) * 1.5])
    g.apply_translation([GAP * len(names) / 2, -0.1, -GAP * len(names) / 2])
    g.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
        name="ground", baseColorFactor=[0.42, 0.40, 0.36, 1.0], roughnessFactor=1.0, metallicFactor=0.0))
    sc.add_geometry(g, node_name="ground_node", geom_name="ground")
    rglb = out / "renders" / "render.glb"
    sc.export(rglb)
    (out / "renders" / "shots.json").write_text(json.dumps(shots))
    subprocess.run([blender(), "-b", "-P", str(ROOT / "tools/blender_render.py"), "--", str(rglb), str(out / "renders/shots.json"),
                    str(out / "renders"), "--no-ground-plane"], check=True, capture_output=True)
    sheets = []
    for name in names:
        labels, xs, width, cx = captions[name]
        r = Image.open(out / "renders" / f"{name}.png").convert("RGB")
        top = out / "renders" / f"{name}_top.png"
        imgs = [r] + ([Image.open(top).convert("RGB")] if top.exists() and name in TOP_VIEWS else [])
        cap_h = 22 + 16 * len(labels)
        W = r.width
        im = Image.new("RGB", (W, sum(i.height for i in imgs) + cap_h), (24, 24, 24))
        y = 0
        for i in imgs:
            im.paste(i, (0, y))
            y += i.height
        d = ImageDraw.Draw(im)
        d.text((8, y + 4), f"{name}  (left to right)", fill=(255, 220, 0))
        for k, l in enumerate(labels):
            d.text((8, y + 20 + 16 * k), f"{k + 1}. {l}", fill=(235, 235, 235))
        im.save(out / "sheets" / f"{name}.jpg", quality=88)
        sheets.append(im)
    W = 1600
    idx = Image.new("RGB", (W, sum(s.height * W // s.width for s in sheets)), (0, 0, 0))
    y = 0
    for s in sheets:
        s2 = s.resize((W, s.height * W // s.width))
        idx.paste(s2, (0, y))
        y += s2.height
    idx.save(out / "sheets" / "index.jpg", quality=85)
    print("sheets in", out / "sheets")


if __name__ == "__main__":
    main()
