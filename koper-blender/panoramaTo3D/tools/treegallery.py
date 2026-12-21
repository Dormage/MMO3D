"""Tree gallery: every lidar tree cut out of the street panoramas that see it, as numbered contact sheets.

    uv run python -m tools.treegallery <viewer_dir> <pano_dir> [--out out/<name>/gallery] [--per-sheet 20]
                                       [--max-dist 30] [--views 1] [--only id,id]

<viewer_dir> is a 3dkp viewer folder (trees.json, meta.json, terrain.f32; local frame = meta["window"] corner),
<pano_dir> holds <pano_id>_{low,medium}.jpg and panos.json (Google pose: e, n, heading). Poses are Google's,
good to a few metres, so crops are framed with a margin. Each cell: perspective view centred on the tree,
framed on its height and crown, with id, height, crown radius, distance and the lidar's evergreen flag.
Output: sheet_<k>.jpg and index.json (sheet, cell -> tree id, pano). Derived from Street View: stays local.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from tools.common import ROOT

CAM_H = 2.5  # Street View camera height above the road


def load_panos(pano_dir: Path, window):
    meta = json.loads((pano_dir / "panos.json").read_text())["panos"]
    out = []
    for p in meta:
        for q in ("medium", "low"):
            f = pano_dir / f"{p['pano_id']}_{q}.jpg"
            if f.exists() and not (pano_dir / f"{p['pano_id']}_{q}.json").exists():  # skip partial (tile-sidecar) panoramas
                out.append({"id": p["pano_id"], "xy": np.array([p["e"] - window[0], p["n"] - window[1]]), "heading": p["heading"],
                            "date": p.get("date"), "path": f})
                break
    return out


def crop(img, eye, target, fov_deg, w, h, heading):
    """Perspective view from eye towards target out of an equirectangular panorama (x east, y north, z up)."""
    fwd = target - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    f = (w / 2) / math.tan(math.radians(fov_deg) / 2)
    xs, ys = np.meshgrid(np.arange(w) + 0.5 - w / 2, np.arange(h) + 0.5 - h / 2)
    d = fwd[None, None] * f + right[None, None] * xs[..., None] - up[None, None] * ys[..., None]
    bearing = np.degrees(np.arctan2(d[..., 0], d[..., 1]))
    elev = np.degrees(np.arctan2(d[..., 2], np.hypot(d[..., 0], d[..., 1])))
    H, W = img.shape[:2]
    u = (((bearing - heading) / 360 + 0.5) % 1.0) * W
    v = (0.5 - elev / 180) * H
    return cv2.remap(img, u.astype(np.float32), v.astype(np.float32), cv2.INTER_AREA, borderMode=cv2.BORDER_WRAP)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("viewer_dir")
    ap.add_argument("pano_dir")
    ap.add_argument("--out", default="out/tree_gallery")
    ap.add_argument("--per-sheet", type=int, default=20)
    ap.add_argument("--max-dist", type=float, default=30.0)
    ap.add_argument("--views", type=int, default=1)
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    vd, pd = Path(a.viewer_dir), Path(a.pano_dir)
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    meta = json.loads((vd / "meta.json").read_text())
    tj = json.loads((vd / "trees.json").read_text())
    cols = tj["columns"]
    trees = [dict(zip(cols, t)) for t in tj["trees"]]
    if a.only:
        keep = set(a.only.split(","))
        trees = [t for t in trees if t["id"] in keep]
    panos = load_panos(pd, meta["window"])
    P = np.array([p["xy"] for p in panos])
    ny, nx, cell = meta["terrain"]["ny"], meta["terrain"]["nx"], meta["terrain"]["cell"]
    terrain = np.fromfile(vd / "terrain.f32", dtype=np.float32).reshape(ny, nx)

    def ground(xy):
        r = int(np.clip(xy[1] / cell, 0, ny - 1))
        c = int(np.clip(xy[0] / cell, 0, nx - 1))
        return float(terrain[r, c])

    jobs = []  # (tree, pano, dist)
    for t in trees:
        txy = np.array([t["x"], t["y"]])
        d = np.linalg.norm(P - txy, axis=1)
        order = [i for i in np.argsort(d) if 5.0 < d[i] < a.max_dist][: a.views]
        if order:
            jobs.append((t, [(panos[i], float(d[i])) for i in order]))
    jobs.sort(key=lambda j: (j[0]["y"] // 60, j[0]["x"]))  # bands south to north, west to east
    print(f"{len(trees)} trees, {len(jobs)} seen by a panorama within {a.max_dist} m")
    cw, ch = 300, 380
    cache: dict = {}
    index = []
    for s in range(0, len(jobs), a.per_sheet):
        chunk = jobs[s : s + a.per_sheet]
        ncol = 5
        nrow = math.ceil(len(chunk) / ncol)
        sheet = Image.new("RGB", (ncol * cw * a.views, nrow * ch), (30, 30, 30))
        dr = ImageDraw.Draw(sheet)
        for k, (t, views) in enumerate(chunk):
            n = s + k
            for j, (p, dist) in enumerate(views):
                if p["id"] not in cache:
                    cache.clear()  # one panorama in memory at a time is enough when sorted spatially
                    cache[p["id"]] = np.asarray(Image.open(p["path"]).convert("RGB"))
                img = cache[p["id"]]
                g = t["ground_h"]
                eye = np.array([*p["xy"], ground(p["xy"]) + CAM_H])
                target = np.array([t["x"], t["y"], g + t["height"] * 0.5])
                span = max(t["height"] * 1.25, 2.6 * t["crown_radius"] * 1.3)  # world size to fit vertically
                fov = float(np.clip(np.degrees(2 * math.atan(span / 2 / dist)) * 1.15, 25, 110))
                v = crop(img, eye, target, fov, cw, ch, p["heading"])
                x0 = (k % ncol) * cw * a.views + j * cw
                y0 = (k // ncol) * ch
                sheet.paste(Image.fromarray(v), (x0, y0))
                lab = f"#{n} h{t['height']:.1f} r{t['crown_radius']:.1f} {'E' if t['evergreen'] else 'D'} {dist:.0f}m"
                dr.rectangle([x0, y0, x0 + cw, y0 + 16], fill=(0, 0, 0))
                dr.text((x0 + 4, y0 + 2), lab, fill=(255, 255, 0))
                dr.rectangle([x0, y0, x0 + cw - 1, y0 + ch - 1], outline=(0, 0, 0))
            index.append({"n": n, "sheet": s // a.per_sheet, "id": t["id"], "x": t["x"], "y": t["y"], "height": t["height"],
                          "crown_radius": t["crown_radius"], "crown_base": t["crown_base"], "evergreen": t["evergreen"],
                          "panos": [p["id"] for p, _ in views]})
        sheet.save(out / f"sheet_{s // a.per_sheet:02d}.jpg", quality=88)
        print("sheet", s // a.per_sheet)
    (out / "index.json").write_text(json.dumps(index, indent=1))


if __name__ == "__main__":
    main()
