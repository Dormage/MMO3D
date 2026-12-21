"""Rectified (ortho) images of a vertical wall plane, sampled from the panoramas."""
from __future__ import annotations

import cv2
import numpy as np

from .data import Job, Pano
from .frame import Frame


def wall_grid(frame: Frame, p0_ab, p1_ab, z0: float, z1: float, texel: float):
    """World positions of the texel centres of a wall from p0 to p1 (building frame), image row 0 at z1.

    Seen from outside, p0 is on the left and p1 on the right, so the outward normal is to the left of p0->p1
    when looking from above with b pointing down, i.e. normal = (-d_b, d_a) in building coordinates.
    """
    p0, p1 = np.asarray(p0_ab, float), np.asarray(p1_ab, float)
    length = np.linalg.norm(p1 - p0)
    d = (p1 - p0) / length
    w, h = int(round(length / texel)), int(round((z1 - z0) / texel))
    s = (np.arange(w) + 0.5) * texel
    t = z1 - (np.arange(h) + 0.5) * texel
    ab = p0[None, :] + s[:, None] * d[None, :]
    abz = np.concatenate([np.broadcast_to(ab[None], (h, w, 2)), np.broadcast_to(t[:, None, None], (h, w, 1))], axis=-1)
    normal_ab = np.array([-d[1], d[0]])  # left of travel direction in (a, b) with b as "y"
    n_world = frame.to_world(np.array([[*normal_ab, 0.0]]))[0] - frame.to_world(np.array([[0.0, 0.0, 0.0]]))[0]
    return frame.to_world(abz), n_world, (w, h)


def sample(pano: Pano, img: np.ndarray, pts: np.ndarray) -> np.ndarray:
    H, W = img.shape[:2]
    u, v, _ = pano.project(pts, (W, H))
    return cv2.remap(img, (u - 0.5).astype(np.float32), (v - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def view_scores(panos: list[Pano], pts: np.ndarray, normal: np.ndarray) -> np.ndarray:
    """Per pano and texel: cos(incidence) / distance, zero when the pano is behind the wall."""
    out = []
    for p in panos:
        d = p.centre - pts
        r = np.linalg.norm(d, axis=-1)
        out.append(np.clip((d @ normal) / r, 0, 1) / r)
    return np.stack(out)


def rectify_best(job: Job, frame: Frame, p0_ab, p1_ab, z0, z1, texel=0.03, max_panos=6, only: list[str] | None = None):
    """Mosaic where every texel comes from the pano that sees it most squarely and closely. No occlusion test."""
    pts, n, (w, h) = wall_grid(frame, p0_ab, p1_ab, z0, z1, texel)
    panos = [job.panos[i] for i in only] if only is not None else list(job.panos.values())
    if not panos:
        raise ValueError("No cameras for this sheet. Omit unobserved walls from SHEETS.")
    coarse = pts[::16, ::16]
    sc = view_scores(panos, coarse, n)
    # A tie at zero is behind the wall, not evidence from camera zero.
    wins = np.bincount(sc.argmax(0)[sc.max(0) > 0], minlength=len(panos))
    keep = [i for i in np.argsort(wins)[::-1][:max_panos] if wins[i] > 0]
    if not keep:
        raise ValueError("No camera faces this sheet. Check left/right and the camera selection.")
    panos = [panos[i] for i in keep]
    sc = view_scores(panos, pts, n)
    best = sc.argmax(0)
    out = np.zeros((h, w, 3), np.uint8)
    for i, p in enumerate(panos):
        m = best == i
        if m.any():
            out[m] = sample(p, p.image(), pts)[m]
    return out, [p.pano_id for p in panos], best
