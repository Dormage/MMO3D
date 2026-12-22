"""Render the model with Blender and put it next to the photos.

    uv run python -m tools.render <model> [--only street|aerial|close]

Cameras: four aerial views around the building; for every wall in SHEETS a street view from the panorama
that sees it best, saved together with the same view cut from that panorama (<shot>_compare.jpg);
plus any SHOTS = [{"name", "eye": (a, b, z), "target": (a, b, z), "fov_deg"}] defined in the model file.
Output in out/<model>/renders/.
"""
from __future__ import annotations

import argparse
import json

import cv2
import numpy as np
from PIL import Image

from tools.build import main as build
from tools.common import Model, ground_and_top, render_shots


def photo_crop(pano, eye, target, fov, w, h):
    fwd = target - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    f = (w / 2) / np.tan(np.radians(fov) / 2)
    xs, ys = np.meshgrid(np.arange(w) + 0.5 - w / 2, np.arange(h) + 0.5 - h / 2)
    rays = fwd[None, None] * f + right[None, None] * xs[..., None] - up[None, None] * ys[..., None]
    img = pano.image()
    u, v, _ = pano.project(eye + rays, (img.shape[1], img.shape[0]))
    return cv2.remap(img, (u - 0.5).astype(np.float32), (v - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--only", choices=["street", "aerial", "close"])
    a = ap.parse_args(argv)
    m = Model(a.model)
    build([a.model])
    out = m.out / "renders"
    out.mkdir(exist_ok=True)
    F = m.frame
    W = lambda p: F.to_world(np.asarray(p, float)).tolist()
    ground, top = ground_and_top(m.job)
    ring = F.to_frame(np.c_[m.job.outline, np.zeros(len(m.job.outline))])[:, :2]
    lo, hi = ring.min(0), ring.max(0)
    c = (lo + hi) / 2
    r = 1.05 * np.linalg.norm(hi - lo)  # far enough to keep the whole building in a 50 degree view
    shots = []
    if a.only in (None, "aerial"):
        for name, (da, db) in {"aerial_1": (-1, -1), "aerial_2": (1, -1), "aerial_3": (1, 1), "aerial_4": (-1, 1)}.items():
            eye = [c[0] + da * r * 0.8, c[1] + db * r * 0.8, ground + 0.7 * r]
            shots.append({"name": name, "eye": W(eye), "target": W([*c, ground + (top - ground) * 0.35]), "fov_deg": 50})
    photos = {}
    if a.only in (None, "street"):
        for name, spec in m.sheets.items():
            pl, pr = np.array(W([*spec["left"], 0])), np.array(W([*spec["right"], 0]))
            length = np.linalg.norm(pr - pl)
            d = (pr - pl) / length
            n = np.array([d[1], -d[0], 0.0])
            mid = (pl + pr) / 2 + np.array([0, 0, ground + 0.45 * (top - ground)])
            best, score = None, 0.0
            only = spec.get("only")
            for pid in (only if only is not None else m.job.panos):
                p = m.job.panos[pid]
                v = p.centre - mid
                dist = np.linalg.norm(v)
                cos = np.dot(v, n) / dist
                # Verified alley views can be much closer than the normal overview threshold.
                eligible = cos > 0 if only is not None else cos > 0.35 and dist > 8
                if eligible and cos / dist > score:
                    best, score = p, cos / dist
            if best is None:
                print(f"{name}: no panorama sees this wall from the front; skipped")
                continue
            dist = np.linalg.norm(best.centre - mid)
            fov = float(np.clip(np.degrees(2 * np.arctan((length / 2 + 4) / dist)), 60, 100))
            shot = {"name": f"street_{name}", "eye": best.centre.tolist(), "target": mid.tolist(), "fov_deg": fov, "size": [1400, 1000]}
            shots.append(shot)
            photos[shot["name"]] = (best, shot)
    if a.only in (None, "close"):
        for s in getattr(m.mod, "SHOTS", []):
            shots.append({**s, "eye": W(s["eye"]), "target": W(s["target"])})
    (out / "shots.json").write_text(json.dumps(shots, indent=1))
    for name, (p, s) in photos.items():
        w, h = s["size"]
        Image.fromarray(photo_crop(p, np.array(s["eye"]), np.array(s["target"]), s["fov_deg"], w, h)).save(out / f"{name}_photo.jpg", quality=90)
    glb = m.out / f"{a.model}.glb"
    log = render_shots(glb, out / "shots.json", out, parts=1)
    done = [ln for ln in log.splitlines() if ln.startswith("rendered")]
    if len(done) != len(shots):
        print(log[-3000:])
        raise SystemExit("Renderer did not finish every shot")
    for name in photos:
        ph, rd = Image.open(out / f"{name}_photo.jpg").convert("RGB"), Image.open(out / f"{name}.png").convert("RGB")
        w, h = ph.size
        both = Image.new("RGB", (2 * w + 8, h), "white")
        both.paste(ph, (0, 0))
        both.paste(rd.resize((w, h)), (w + 8, 0))
        both.save(out / f"{name}_compare.jpg", quality=88)
    print(f"{len(shots)} renders in {out}: " + ", ".join(s["name"] for s in shots))


if __name__ == "__main__":
    main()
