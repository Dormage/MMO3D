"""Render an area model (ground, vegetation, optionally with building GLBs) and compare with the photos.

    uv run python -m tools.renderarea <model> [--with other_model ...] [--street N]

Writes out/<model>/renders/: top_compare.jpg (orthophoto | top-down render of the EXTENT, same scale and grid),
street_<i>_compare.jpg (panorama view | render from the same position, looking across the extent).
Building models given with --with are placed by their manifest origin, so the area reads in context.
"""
from __future__ import annotations

import argparse
import importlib
import json

import numpy as np
import trimesh
from PIL import Image

from p3d.area import Area
from tools.common import ROOT, render_shots
from tools.groundsheets import grid_overlay, ortho_tile
from tools.render import photo_crop


def combined_glb(main_glb, others, origin, out_path):
    scene = trimesh.Scene()
    for glb, org in [(main_glb, origin)] + others:
        s = trimesh.load(glb)
        d = np.asarray(org, float) - np.asarray(origin, float)
        T = np.eye(4)
        T[:3, 3] = [d[0], d[2], -d[1]]  # glTF: x east, y up, z south
        for name, g in s.geometry.items():
            for node in s.graph.geometry_nodes.get(name, []):
                M, _ = s.graph[node]
                scene.add_geometry(g, geom_name=f"{glb.stem}_{name}", transform=T @ M)
    scene.export(out_path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--with", dest="others", nargs="*", default=[])
    ap.add_argument("--street", type=int, default=4)
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    area = Area(ROOT / mod.AREA)
    F = mod.FRAME
    out = ROOT / "out" / a.model / "renders"
    out.mkdir(parents=True, exist_ok=True)
    glb = ROOT / "out" / a.model / f"{a.model}.glb"
    others = []
    for o in a.others:
        man = json.loads((ROOT / "out" / o / "manifest.json").read_text())
        others.append((ROOT / "out" / o / man["glb"], man["origin_e_n_h"]))
    scene_glb = out / "scene.glb"
    combined_glb(glb, others, area.origin, scene_glb)
    A0, A1, B0, B1 = mod.EXTENT
    zmid = float(np.median(area.terrain.z))
    W = lambda p: F.to_world(np.asarray(p, float)).tolist()
    width_m = A1 - A0
    shots = []
    # top-down, rotated so a runs left to right and b downwards, like the sheets
    ang = np.degrees(np.arctan2(F.u[1], F.u[0]))
    shots.append({"name": "top", "eye": W([(A0 + A1) / 2, (B0 + B1) / 2, zmid + 200]), "target": W([(A0 + A1) / 2, (B0 + B1) / 2, zmid]),
                  "ortho_scale": width_m, "roll_deg": float(ang), "size": [int(width_m * 20), int((B1 - B0) * 20)]})
    # street views: panoramas inside the extent, looking along the street and across it
    panos = [p for p in area.panos.values() if A0 <= F.to_frame(p.centre)[0] <= A1 and B0 - 5 <= F.to_frame(p.centre)[1] <= B1]
    panos = sorted(panos, key=lambda p: F.to_frame(p.centre)[0])
    pick = [panos[i] for i in np.linspace(0, len(panos) - 1, min(a.street, len(panos))).round().astype(int)] if panos else []
    photos = {}
    for i, p in enumerate(pick):
        c = F.to_frame(p.centre)
        tgt = W([c[0] + 18.0, c[1] + 9.0, c[2] - 2.5])
        shot = {"name": f"street_{i}", "eye": p.centre.tolist(), "target": tgt, "fov_deg": 80, "size": [1400, 1000]}
        shots.append(shot)
        photos[shot["name"]] = (p, shot)
    (out / "shots.json").write_text(json.dumps(shots, indent=1))
    for name, (p, s) in photos.items():
        Image.fromarray(photo_crop(p, np.array(s["eye"]), np.array(s["target"]), s["fov_deg"], *s["size"])).save(out / f"{name}_photo.jpg", quality=90)
    log = render_shots(scene_glb, out / "shots.json", out, ["--no-ground-plane"], parts=1)
    if sum(ln.startswith("rendered") for ln in log.splitlines()) != len(shots):
        print(log[-3000:])
        raise SystemExit("Renderer did not finish every shot")
    ortho = Image.fromarray(ortho_tile(area, F, A0, A1, B0, B1, px=0.05))
    top = Image.open(out / "top.png").convert("RGB").resize(ortho.size)
    both = Image.new("RGB", (ortho.width, ortho.height * 2 + 8), "white")
    both.paste(grid_overlay(ortho, A0, B0, 0.05), (0, 0))
    both.paste(grid_overlay(top, A0, B0, 0.05), (0, ortho.height + 8))
    both.save(out / "top_compare.jpg", quality=88)
    for name in photos:
        ph, rd = Image.open(out / f"{name}_photo.jpg").convert("RGB"), Image.open(out / f"{name}.png").convert("RGB")
        w, h = ph.size
        c = Image.new("RGB", (2 * w + 8, h), "white")
        c.paste(ph, (0, 0))
        c.paste(rd.resize((w, h)), (w + 8, 0))
        c.save(out / f"{name}_compare.jpg", quality=88)
    print(f"{len(shots)} renders in {out}")


if __name__ == "__main__":
    main()
