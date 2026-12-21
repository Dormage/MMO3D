"""The standard visual check of an area model: photo and model from the same panorama, angled street views.

    uv run python -m tools.checkviews <model> [--with other models] [--only T11] [--per-tile 3]

Shots like the ones that read best (the user's Street View links): the camera 12-30 m from the tile centre,
looking at it, tilted down 8-24 deg (about 7 deg below the line to the tile centre), so the frame runs from the
ground a few metres in front of the car to the horizon.
Per tile, up to --per-tile panoramas from different directions, ranked by how much of the tile's ground they
really see (lines of sight checked against every lidar object: buildings, trees, poles, parked cars) and by
distance (best around 18 m). Plus the model's VIEWS (Street View links the user found useful), always.
Each output pairs the photo (top) with the model rendered from the same spot (bottom), both with the ground
grid every 5 m labelled a,b. Writes out/<model>/checks/<tile>_<pano>.jpg and index.json. Single links: tools.lookat.
"""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess

import numpy as np
from PIL import Image

from p3d.area import Area
from tools.common import ROOT, jobs, render_shots
from tools.contextviews import project_fn
from tools.lookat import FOV, H, W, draw_grid
from tools.render import photo_crop
from tools.renderarea import combined_glb

VFOV = 2 * np.degrees(np.arctan(np.tan(np.radians(FOV) / 2) * H / W))


def aim(p, target_xyz, bottom_min=2.5):
    """Heading and pitch (deg) for looking at a ground point from panorama p, framed like the user's links
    (pitch -11 to -24): tilted down about 7 deg more than the point itself, so the point sits a little above the
    middle and the frame shows the ground from a few metres in front of the car to the horizon; the bottom edge
    stays at least bottom_min metres out (the car itself is never in the frame)."""
    d = np.asarray(target_xyz, float) - p.centre
    dist = np.hypot(d[0], d[1])
    heading = np.degrees(np.arctan2(d[0], d[1]))
    elev = np.degrees(np.arctan2(d[2], dist))
    cam_h = max(p.centre[2] - target_xyz[2], 1.5)
    lowest_bottom = -np.degrees(np.arctan2(cam_h, bottom_min))
    pitch = max(elev - 7.0, lowest_bottom + VFOV / 2)
    return heading, float(np.clip(pitch, -24.0, -8.0))


def detail_target(area, F, T, box_ab, p, centre, near=12.0, kerbs=None):
    """A kerb point inside the box that the panorama sees, about `near` m away (kerbs: the model's kerbs layer,
    tools.common.layer_file; default nw-street's models/data/layers/kerbs.json, if present); otherwise the box centre."""
    from tools.groundsheets import _visible, surface_model

    path = kerbs or ROOT / "models" / "data" / "layers" / "kerbs.json"
    if not path.exists():
        return centre
    a0, a1, b0, b1 = box_ab
    pts = []
    for k in json.loads(path.read_text()).get("kerbs", []):
        L = np.asarray(k["line"], float)
        for q, r in zip(L[:-1], L[1:]):
            for t in np.linspace(0, 1, max(2, int(np.linalg.norm(r - q) / 1.0))):
                v = q + t * (r - q)
                if a0 < v[0] < a1 and b0 < v[1] < b1:
                    pts.append(v)
    if not pts:
        return centre
    xy = F.to_world(np.c_[np.asarray(pts), np.zeros(len(pts))])[:, :2]
    P = np.c_[xy, T(xy)]
    dist = np.linalg.norm(xy - p.centre[:2], axis=1)
    ok = _visible(surface_model(area), np.asarray(p.centre, float), P) & (dist > 6) & (dist < 25)
    if not ok.any():
        return centre
    i = np.argmin(np.where(ok, np.abs(dist - near), np.inf))
    return P[i]


def target_of(p, heading, pitch, dist=20.0):
    h, pt = np.radians(heading), np.radians(pitch)
    return p.centre + dist * np.array([np.sin(h) * np.cos(pt), np.cos(h) * np.cos(pt), np.sin(pt)])


def pick_views(area, F, T, box_ab, n=3, dmin=12.0, dmax=30.0, spread_deg=55.0):
    """Panoramas that see the ground of box_ab best: (score, pano, centre_xyz). Score = fraction of a grid of
    ground points in the box that the panorama sees unblocked, times a distance preference (best ~18 m)."""
    from tools.groundsheets import _visible, surface_model

    a0, a1, b0, b1 = box_ab
    A, B = np.meshgrid(np.linspace(a0 + 1, a1 - 1, 9), np.linspace(b0 + 1, b1 - 1, 9))
    xy = F.to_world(np.c_[A.ravel(), B.ravel(), np.zeros(A.size)])[:, :2]
    P = np.c_[xy, T(xy)]
    cxy = F.to_world(np.array([(a0 + a1) / 2, (b0 + b1) / 2, 0.0]))[:2]
    c = np.array([*cxy, T(cxy[None])[0]])
    dsm = surface_model(area)
    scored = []
    for p in area.panos.values():
        dist = np.linalg.norm(p.centre[:2] - cxy)
        if not dmin <= dist <= dmax:
            continue
        vis = _visible(dsm, np.asarray(p.centre, float), P).mean()
        if vis < 0.35:
            continue
        scored.append((vis * np.exp(-((dist - 18.0) / 10.0) ** 2), p))
    scored.sort(key=lambda t: -t[0])
    picked, dirs = [], []
    for sc, p in scored:
        ang = np.arctan2(*(p.centre[:2] - cxy)[::-1])
        if all(abs((ang - q + np.pi) % (2 * np.pi) - np.pi) > np.radians(spread_deg) for q in dirs):
            picked.append((sc, p, c))
            dirs.append(ang)
        if len(picked) == n:
            break
    return picked


_JOB = None


def _finish(pair):
    """Photo crop + render of one view, both with the grid; saves them and returns the index entry."""
    out, F, T, split = _JOB
    sname, p, tgt, tile, fov, kind = pair
    P = project_fn(p.centre, tgt, fov, W, H)
    render = Image.open(out / f"{sname}.png").convert("RGB").resize((W, H))
    (out / f"{sname}.png").unlink()
    photo = Image.fromarray(photo_crop(p, p.centre, tgt, fov, W, H))
    if kind != "zoom":
        photo, render = draw_grid(photo, P, F, T, p.centre), draw_grid(render, P, F, T, p.centre)
    entry = {"tile": tile, "kind": kind, "pano": p.pano_id, "fov": fov, "camera_ab": F.to_frame(p.centre)[:2].round(1).tolist()}
    if split:
        photo.save(out / f"{sname}_photo.jpg", quality=88)
        render.save(out / f"{sname}_model.jpg", quality=88)
        entry.update(name=sname, photo=f"{sname}_photo.jpg", model=f"{sname}_model.jpg")
    else:
        both = Image.new("RGB", (W, 2 * H + 8), "white")
        both.paste(photo, (0, 0))
        both.paste(render, (0, H + 8))
        both.save(out / f"{sname}.jpg", quality=86)
        entry["file"] = f"{sname}.jpg"
    return entry


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--with", dest="others", nargs="*", default=[])
    ap.add_argument("--only")
    ap.add_argument("--per-tile", type=int, default=3)
    ap.add_argument("--tile", type=float, default=25.0)
    ap.add_argument("--out", help="output folder (relative to the project), default out/<model>/checks")
    ap.add_argument("--split", action="store_true", help="write <view>_photo.jpg and <view>_model.jpg instead of one pair image")
    ap.add_argument("--detail", action="store_true", help="per picked panorama also a zoomed view (35 deg) at the tile centre")
    ap.add_argument("--views-model", help="take the VIEWS links from this model file instead (to compare versions)")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    try:  # kerbs to aim the --detail views at: the model's (base, else own) kerbs layer
        from tools.common import layer_file
        kerbs = layer_file(mod, "kerbs", prefer="base")
    except SystemExit:
        kerbs = None
    area = Area(ROOT / mod.AREA)
    F, T = mod.FRAME, area.terrain
    out = ROOT / a.out if a.out else ROOT / "out" / a.model / "checks"
    out.mkdir(parents=True, exist_ok=True)
    A0, A1, B0, B1 = mod.EXTENT
    shots, pairs = [], []

    def add(sname, p, heading, pitch, tile, fov=FOV, kind="view"):
        tgt = target_of(p, heading, pitch)
        shots.append({"name": sname, "eye": p.centre.tolist(), "target": tgt.tolist(), "fov_deg": fov, "size": [W, H]})
        pairs.append((sname, p, tgt, tile, fov, kind))

    for i, ta in enumerate(np.arange(A0, A1, a.tile)):
        for j, tb in enumerate(np.arange(B0, B1, a.tile)):
            name = f"T{j}{i}"
            if a.only and name != a.only:
                continue
            box_ab = (ta, min(ta + a.tile, A1), tb, min(tb + a.tile, B1))
            for _, p, c in pick_views(area, F, T, box_ab, n=a.per_tile):
                heading, pitch = aim(p, c)
                add(f"{name}_{p.pano_id[:6]}", p, heading, pitch, name)
                if a.detail:  # zoomed at a kerb in the tile (or its centre): kerb profiles, joints, cracks, paint edges
                    d = detail_target(area, F, T, box_ab, p, c, kerbs=kerbs) - p.centre
                    elev = float(np.degrees(np.arctan2(d[2], np.hypot(d[0], d[1]))))
                    add(f"{name}_{p.pano_id[:6]}_zoom", p, heading, elev, name, fov=35.0, kind="zoom")
    if a.views_model:
        mod_views = importlib.import_module(f"models.{a.views_model}")
    else:
        mod_views = mod
    if not a.only:
        from tools.lookat import parse_view
        for url in getattr(mod_views, "VIEWS", []):
            pano, heading, pitch = parse_view(url)
            if pano in area.panos:
                add(f"V_{pano[:6]}_{heading:.0f}", area.panos[pano], heading, pitch, "VIEWS")
    others = []
    for o in a.others:
        man = json.loads((ROOT / "out" / o / "manifest.json").read_text())
        others.append((ROOT / "out" / o / man["glb"], man["origin_e_n_h"]))
    scene = out / "scene.glb"
    combined_glb(ROOT / "out" / a.model / f"{a.model}.glb", others, area.origin, scene)
    (out / "shots.json").write_text(json.dumps(shots))
    log = render_shots(scene, out / "shots.json", out, ["--no-ground-plane"])
    if sum(ln.startswith("rendered") for ln in log.splitlines()) != len(shots):
        print(log[-3000:])
        raise SystemExit("Blender did not render every view")
    global _JOB
    _JOB = (out, F, T, a.split)
    n = jobs()
    if n > 1:  # photo crops read an 8k panorama each: spread over the CPUs (fork shares area, frame, terrain)
        import multiprocessing as mp
        with mp.get_context("fork").Pool(n) as pool:
            index = pool.map(_finish, pairs)
    else:
        index = [_finish(x) for x in pairs]
    (out / "index.json").write_text(json.dumps(index, indent=1))
    print(f"{len(index)} check views in {out}")


if __name__ == "__main__":
    main()
