"""Per-plant check of a vegetation model: each plant's photo crops next to renders of the model from the same cameras.

    uv run python -m tools.vegcompare <vegetation_model> [--with ground_model building ...] [--only name,...]
                                      [--views 2] [--per-sheet 6] [--no-render]

For every plant in out/<model>/trees.json (trees, shrubs, hedges and beds) picks the panoramas that see it best
(6-30 m away, spread in direction), frames the plant (height and crown width plus a margin, foot of the trunk at
the bottom) and renders the model, with the other models given by --with (ground, buildings) placed by their
manifest origins, from exactly the panorama's position. Writes out/<model>/compare/: <name>.jpg per plant
(photo | render per view) and sheet_<k>.jpg contact sheets, labelled with the plant's name, preset, height and
crown size. The photo crops are Street View pixels: they stay local (never commit or publish them).
"""
from __future__ import annotations

import argparse
import importlib
import json

import numpy as np
from PIL import Image, ImageDraw

from p3d.area import Area
from tools.common import ROOT, render_shots
from tools.render import photo_crop
from tools.renderarea import combined_glb

W, H = 420, 480


def plants(trees_json):
    out = []
    for t in json.loads(trees_json.read_text()):
        if "line" in t:  # hedge / bed: centre and size of its outline
            q = np.asarray(t["line"], float)
            c = (q.min(0) + q.max(0)) / 2
            out.append({**t, "x": float(c[0]), "y": float(c[1]), "w": float(np.max(q.max(0) - q.min(0))), "h": float(t["height_m"]),
                        "z": None})
        else:
            w = max(t.get("crown_width_m") or [2 * t.get("crown_radius_m", 1.0)])
            out.append({**t, "w": float(w), "h": float(t["height_m"]), "z": t.get("ground_z")})
    return out


def pick_views(area, p, n, dmin=6.0, dmax=30.0):
    xy = np.array([p["x"], p["y"]])
    cands = []
    for pano in area.panos.values():
        d = float(np.hypot(*(pano.centre[:2] - xy)))
        if dmin <= d <= dmax:
            az = float(np.degrees(np.arctan2(*(xy - pano.centre[:2])[::-1])))
            cands.append((abs(d - 12.0) + 0.2 * max(0.0, 8 - d) * 5, d, az, pano))
    cands.sort(key=lambda c: c[0])
    out = []
    for c in cands:
        if all(min(abs(c[2] - o[2]) % 360, 360 - abs(c[2] - o[2]) % 360) > 50 for o in out):
            out.append(c)
        if len(out) == n:
            break
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--with", dest="others", nargs="*", default=[])
    ap.add_argument("--only", default="")
    ap.add_argument("--views", type=int, default=2)
    ap.add_argument("--per-sheet", type=int, default=6)
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--samples", type=int, default=0, help="Cycles samples (0: the render script's default)")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    area = Area(ROOT / mod.AREA)
    out = ROOT / "out" / a.model / "compare"
    (out / "views").mkdir(parents=True, exist_ok=True)
    P = plants(ROOT / "out" / a.model / "trees.json")
    P = [p for p in P if not p.get("part_of")]  # parts of a mass are shown with it
    if a.only:
        keep = set(a.only.split(","))
        P = [p for p in P if p.get("name") in keep or p["id"] in keep]
    shots, rows, crops = [], [], []
    for p in P:
        g = p["z"] if p["z"] is not None else float(area.terrain(np.array([[p["x"], p["y"]]]))[0])
        views = pick_views(area, p, a.views)
        row = {"p": p, "views": []}
        for k, (_, d, az, pano) in enumerate(views):
            span = max(p["h"] * 1.25, p["w"] * 1.15 * H / W) + 1.0
            tgt = np.array([p["x"], p["y"], g + span / 2 - 0.6])
            fov = float(np.degrees(2 * np.arctan(span / 2 / d)))
            fov_w = float(np.degrees(2 * np.arctan(np.tan(np.radians(fov) / 2) * W / H)))  # Blender takes the horizontal fov
            fov_w = min(fov_w, 100.0)
            name = f"{p.get('name', p['id'])}_{k}"
            shots.append({"name": name, "eye": pano.centre.tolist(), "target": tgt.tolist(), "fov_deg": fov_w, "size": [W, H]})
            crops.append((pano, tgt, fov_w, name))
            row["views"].append((name, pano.pano_id, d))
        rows.append(row)
    crops.sort(key=lambda c: c[0].pano_id)  # one panorama image in memory at a time
    for k, (pano, tgt, fov_w, name) in enumerate(crops):
        if k == 0 or crops[k - 1][0].pano_id != pano.pano_id:
            img = pano.image()
        pano_c = type("P", (), {"image": lambda self: img, "project": lambda self, *q: pano.project(*q)})()
        Image.fromarray(photo_crop(pano_c, pano.centre, tgt, fov_w, W, H)).save(out / "views" / f"{name}_photo.jpg", quality=88)
    (out / "shots.json").write_text(json.dumps(shots, indent=1))
    if not a.no_render:
        glb = ROOT / "out" / a.model / f"{a.model}.glb"
        others = []
        for o in a.others:
            man = json.loads((ROOT / "out" / o / "manifest.json").read_text())
            others.append((ROOT / "out" / o / man["glb"], man["origin_e_n_h"]))
        scene_glb = out / "scene.glb"
        combined_glb(glb, others, area.origin, scene_glb)
        # P3D_RENDER_JOBS Blender processes side by side (tools.common.render_shots; 1 = one process as before)
        stdout = render_shots(scene_glb, out / "shots.json", out / "views", ["--no-ground-plane"] if a.others else [])
        if sum(ln.startswith("rendered") for ln in stdout.splitlines()) != len(shots):
            print(stdout[-3000:])
            raise SystemExit("Blender did not render every shot")
    cells = []
    for row in rows:
        p = row["p"]
        n = max(1, len(row["views"]))
        im = Image.new("RGB", (n * (2 * W + 6) + 4, H + 40), (24, 24, 24))
        dr = ImageDraw.Draw(im)
        cw = p.get("crown_width_m") or [p["w"]]
        dr.text((6, 4), f"{p.get('name', p['id'])}  {p.get('preset', p.get('kind'))}  h {p['h']:.1f} m  "
                        f"w {' x '.join(f'{c:.1f}' for c in cw)} m  cb {p.get('crown_base_m', '-')}  trunk {p.get('clear_trunk_m', '-')}  "
                        f"var {p.get('variant', '-')} rot {p.get('rotation_deg', '-')}", fill=(250, 220, 90))
        dr.text((6, 20), f"{str(p.get('species', ''))[:70]}   mesh {str(p.get('mesh', ''))[:60]}", fill=(200, 200, 200))
        for k, (name, pid, d) in enumerate(row["views"]):
            x0 = 4 + k * (2 * W + 6)
            ph = Image.open(out / "views" / f"{name}_photo.jpg")
            im.paste(ph, (x0, 38))
            rp = out / "views" / f"{name}.png"
            if rp.exists():
                im.paste(Image.open(rp).convert("RGB").resize((W, H)), (x0 + W + 2, 38))
            dr.text((x0 + 4, 40), f"photo {pid[:6]} {d:.0f} m", fill=(255, 255, 255))
            dr.text((x0 + W + 6, 40), "model", fill=(255, 255, 255))
        im.save(out / f"{p.get('name', p['id'])}.jpg", quality=86)
        cells.append(im)
    for s in range(0, len(cells), a.per_sheet):
        group = cells[s:s + a.per_sheet]
        sw = max(c.width for c in group)
        sheet = Image.new("RGB", (sw, sum(c.height + 4 for c in group)), (12, 12, 12))
        y = 0
        for c in group:
            sheet.paste(c, (0, y))
            y += c.height + 4
        sheet.save(out / f"sheet_{s // a.per_sheet:02d}.jpg", quality=84)
    print(f"{len(rows)} plants, {len(shots)} views -> {out}")


if __name__ == "__main__":
    main()
