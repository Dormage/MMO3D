"""Tree kit lineup: every archetype form and variant rendered at street level next to photo examples.

    uv run python -m tools.treekit <kit_model> [--no-render]

<kit_model> (models/<name>.py) defines GALLERY (a tools.treegallery output folder, with index.json) and
KIT = [{"form": <p3d.treegen form>, "variants": 3, "h": m, "r": m, "examples": [gallery numbers]}, ...].
Writes out/<name>/: kit.glb (one row of variants per form on a ground plane, at the given size),
renders/<form>.png (street-level view of the row, Blender) and compare/<form>.jpg (photo examples above,
renders below), plus kit.json (triangles per archetype). Photo crops are Street View: stays local.
"""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess

import numpy as np
import trimesh
from PIL import Image, ImageDraw

from p3d.trees import Library
from tools.common import ROOT, blender

ROW_GAP = 150.0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    out = ROOT / "out" / a.model
    (out / "renders").mkdir(parents=True, exist_ok=True)
    (out / "compare").mkdir(exist_ok=True)
    kit = [k for k in mod.KIT if not a.only or k["form"] in a.only.split(",")]
    lib = Library(out)
    scene = trimesh.Scene()
    shots, stats = [], {}
    for row, k in enumerate(kit):
        y = row * ROW_GAP
        gap = 2.6 * k["r"] + 1.5
        for v in range(k["variants"]):
            parts, (h0, r0) = lib.archetype(k["form"], v)
            x = (v - (k["variants"] - 1) / 2) * gap
            M = np.eye(4)
            M[:3, :3] = trimesh.transformations.rotation_matrix(np.radians(37 * v), [0, 1, 0])[:3, :3] @ np.diag([k["r"] / r0, k["h"] / h0, k["r"] / r0])
            M[:3, 3] = [x + y, 0.0, -y]  # rows on a diagonal: no other row behind a shot
            for part, m in parts.items():
                scene.geometry[f"{k['form']}_{v}_{part}"] = m
                scene.graph.update(frame_to=f"{k['form']}_{v}_{part}_node", geometry=f"{k['form']}_{v}_{part}", matrix=M)
            stats[f"{k['form']}_{v}"] = {p: len(m.faces) for p, m in parts.items()}
        width = gap * k["variants"]
        dist = max(width / 2 / np.tan(np.radians(27)), k["h"] * 1.9)
        shots.append({"name": k["form"], "eye": [y, y - dist, 2.5], "target": [y, y, k["h"] * 0.5], "fov_deg": 60, "size": [1500, 800]})
    g = trimesh.creation.box(extents=[400 + ROW_GAP * len(kit), 0.2, 400 + ROW_GAP * len(kit)])
    g.apply_translation([ROW_GAP * len(kit) / 2, -0.1, -ROW_GAP * len(kit) / 2])
    g.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
        name="ground", baseColorFactor=[0.23, 0.30, 0.16, 1.0], roughnessFactor=1.0, metallicFactor=0.0))
    scene.geometry["ground"] = g
    scene.graph.update(frame_to="ground_node", geometry="ground")
    glb = out / "kit.glb"
    scene.export(glb)
    (out / "kit.json").write_text(json.dumps({"triangles": stats, "bytes": glb.stat().st_size}, indent=1))
    print(f"{glb}: {glb.stat().st_size / 1e6:.1f} MB")
    for n, s in stats.items():
        print(f"  {n}: {s}")
    if a.no_render:
        return
    (out / "renders" / "shots.json").write_text(json.dumps(shots))
    subprocess.run([blender(), "-b", "-P", str(ROOT / "tools/blender_render.py"), "--", str(glb), str(out / "renders/shots.json"),
                    str(out / "renders"), "--no-ground-plane"], check=True, capture_output=True)
    gal = ROOT / mod.GALLERY
    index = {e["n"]: e for e in json.loads((gal / "index.json").read_text())}
    per = getattr(mod, "GALLERY_PER_SHEET", 20)
    cw, ch = 300, 380
    for k in kit:
        r = Image.open(out / "renders" / f"{k['form']}.png").convert("RGB")
        photos = []
        for n in k.get("examples", []):
            e = index[n]
            sh = Image.open(gal / f"sheet_{e['sheet']:02d}.jpg")
            c = n % per
            photos.append(sh.crop(((c % 5) * cw, (c // 5) * ch, (c % 5 + 1) * cw, (c // 5 + 1) * ch)))
        W = max(r.width, cw * max(1, len(photos)))
        im = Image.new("RGB", (W, ch + r.height + 24), (24, 24, 24))
        for i, p in enumerate(photos):
            im.paste(p, (i * cw, 0))
        im.paste(r, (0, ch + 24))
        ImageDraw.Draw(im).text((6, ch + 5), f"{k['form']}  photos above, generated variants below ({k['h']} m, crown r {k['r']} m)", fill=(255, 255, 0))
        im.save(out / "compare" / f"{k['form']}.jpg", quality=88)
    print("renders and compares in", out)


if __name__ == "__main__":
    main()
