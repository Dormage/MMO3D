"""Measure how far something sits behind (or in front of) a wall plane: recessed ground floors, arcades, loggias.

    uv run python -m tools.depth <model> <WALL> [S0 S1] [--z 2.0] [--top 5.8] [--pano ID] [--fov 35] [--max 6]

A facade sheet flattens everything onto the wall plane and the aerial lidar cannot see under an overhang, so
depth below a projecting floor is invisible to both. This tool looks along the wall from a panorama that sees
it at a grazing angle (picked automatically, or --pano) and draws on the photo, in the wall's frame:
  - depth lines at height --z (the floor you expect under the overhang) every 0.5 m behind the wall plane,
    coloured and labelled +0.0, +1.0 ... (negative = in front of the wall);
  - red ticks every 5 m along the wall plane from --z to --top (the soffit), labelled with s.
Read where the base of the glazing, piers or back wall meets the floor: that line's label is the recess
depth. A wrong --z shifts every line, so check it first where the floor meets the wall's own front edge (kerb,
plinth) and compare two panoramas from opposite ends: the depth must agree. Writes out/<model>/depth/.
"""
from __future__ import annotations

import argparse

import numpy as np
from PIL import Image, ImageDraw

from tools.common import Model
from tools.render import photo_crop

W_PX, H_PX = 1600, 1000
COLOURS = [(255, 0, 255), (0, 255, 0), (255, 255, 0), (0, 255, 255), (255, 128, 0), (0, 128, 255), (255, 255, 255),
           (160, 80, 255), (255, 60, 60)]  # one per whole metre; half metres are thin lines in the colour below them


def camera(eye, target, fov, w, h):
    fwd = target - eye
    fwd = fwd / np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    f = (w / 2) / np.tan(np.radians(fov) / 2)

    def proj(X):
        v = np.atleast_2d(X) - eye
        z = v @ fwd
        return np.c_[w / 2 + f * (v @ right) / np.maximum(z, 1e-6), h / 2 - f * (v @ up) / np.maximum(z, 1e-6)], z
    return proj


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("wall")
    ap.add_argument("range", nargs="*", type=float, help="S0 S1 along the wall (default: whole wall)")
    ap.add_argument("--z", type=float, default=None, help="floor height under the overhang (default: lidar ground + 0.1)")
    ap.add_argument("--top", type=float, default=None, help="soffit height for the ticks (default: z + 3.8)")
    ap.add_argument("--pano", action="append", help="panorama id (repeatable); default: the two most grazing ones")
    ap.add_argument("--fov", type=float, default=40.0)
    ap.add_argument("--max", type=float, default=6.0, help="deepest depth line")
    ap.add_argument("--front", type=float, default=0.0, help="also draw lines this far in front of the wall")
    a = ap.parse_args(argv)
    m = Model(a.model)
    F = m.frame
    spec = m.sheets[a.wall]
    L_ab, R_ab = np.array(spec["left"], float), np.array(spec["right"], float)
    length = float(np.linalg.norm(R_ab - L_ab))
    d = (R_ab - L_ab) / length
    n_out = np.array([d[1], -d[0]])
    P, cls = m.frame_points()
    if np.median((P[cls == 6, :2] - L_ab) @ n_out) > 0:  # the building lies behind the wall: flip to point outwards
        n_out = -n_out
    s0, s1 = (a.range + [0.0, length])[:2] if a.range else (0.0, length)
    if a.z is None:
        from tools.common import ground_and_top
        a.z = ground_and_top(m.job)[0] + 0.1
    top = a.top if a.top is not None else a.z + 3.8
    ab = lambda s, dep: L_ab + d * s - n_out * dep  # dep > 0: behind the wall plane
    W = lambda a_b_z: F.to_world(np.asarray(a_b_z, float))

    mid_s = (s0 + s1) / 2
    cands = []
    for pid, p in m.job.panos.items():
        c = F.to_frame(p.centre[None])[0][:2]
        v = c - ab(mid_s, 0)
        dist = np.linalg.norm(v)
        out = v @ n_out
        if out < 1.5 or dist > 45:
            continue
        along = (c - L_ab) @ d
        if s0 - 2 < along < s1 + 2:
            continue  # in front of the stretch: sees it head-on, no depth
        angle = np.degrees(np.arccos(out / dist))  # 0 = head-on; 65-80 shows depth best
        cands.append((abs(angle - 72) / 8 + dist / 25, pid, along, out))
    cands.sort()
    picks = a.pano
    if not picks and cands:
        other_end = [c[1] for c in cands if (c[2] < s0) != (cands[0][2] < s0)]  # best one from the opposite end
        picks = [cands[0][1]] + other_end[:1]
    if not picks:
        raise SystemExit("no panorama looks along this stretch of wall; pass --pano")
    for c in cands[:6]:
        print(f"  candidate {c[1]}: {c[2]:+.1f} m along, {c[3]:.1f} m out")

    out_dir = m.out / "depth"
    out_dir.mkdir(exist_ok=True)
    depths = np.arange(-a.front, a.max + 1e-6, 0.5)
    S = np.arange(s0, s1 + 1e-6, 0.1)
    for pid in picks:
        p = m.job.panos[pid]
        eye = p.centre
        tgt = W([*ab(mid_s, 1.0), (a.z + top) / 2])
        im = Image.fromarray(photo_crop(p, eye, tgt, a.fov, W_PX, H_PX))
        dr = ImageDraw.Draw(im)
        proj = camera(eye, tgt, a.fov, W_PX, H_PX)
        for k, dep in enumerate(depths):
            col = COLOURS[int(np.floor(dep)) % len(COLOURS)] if dep >= 0 else (128, 128, 128)
            uv, zc = proj(W(np.c_[[ab(s, dep) for s in S], np.full(len(S), a.z)]))
            pts = [tuple(q) for q, zz in zip(uv, zc) if zz > 1]
            if len(pts) > 1:
                dr.line(pts, fill=col, width=1 if dep % 1 else 2)
                lab = min(pts, key=lambda q: abs(q[0] - 40) if 0 < q[1] < H_PX else 1e9)
                if dep % 1 == 0:
                    dr.text((lab[0], lab[1] - 12), f"{dep:+.1f}", fill=col)
        for s in np.arange(np.ceil(s0 / 5) * 5, s1 + 1e-6, 5):
            uv, zc = proj(W([[*ab(s, 0), a.z], [*ab(s, 0), top]]))
            if (zc > 1).all():
                dr.line([tuple(uv[0]), tuple(uv[1])], fill=(255, 0, 0), width=1)
                dr.text((uv[1][0] + 2, uv[1][1] - 12), f"s{s:.0f}", fill=(255, 0, 0))
        uv, zc = proj(W(np.c_[[ab(s, 0) for s in S], np.full(len(S), top)]))
        dr.line([tuple(q) for q, zz in zip(uv, zc) if zz > 1], fill=(255, 0, 0), width=1)
        path = out_dir / f"{a.wall}_{int(s0)}-{int(s1)}_{pid[:6]}.jpg"
        im.save(path, quality=90)
        print(f"{pid}: {path}")


if __name__ == "__main__":
    main()
