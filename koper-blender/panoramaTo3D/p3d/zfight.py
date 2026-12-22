"""Find overlapping, (nearly) coplanar triangles: the faces that flicker ("z-fighting") in a viewer.

Two faces fight when they lie in the same plane and overlap with real area. The default tolerance is 5 mm:
a 24-bit depth buffer with the viewer's near plane of 0.5 m separates layers 1 cm apart out to about 300 m,
so the kit's deliberate layers (frames 1.5 cm in front of glass, doors 2 cm in front of a recess wall) are
fine. Faces that only touch along an edge are fine.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import shapely

from .kit import Builder


def _triangles(B: Builder):
    tris, mats = [], []
    for mat, faces in B.f.items():
        v = np.asarray(B.v[mat], float)
        for f in faces:
            tris.append(v[list(f)])
            mats.append(mat)
    return np.array(tris), mats


def find_overlaps(B: Builder, gap=0.005, min_area=0.002):
    """Pairs of triangles closer than `gap` metres to each other's plane that overlap by more than `min_area` m².

    Returns a list of dicts: materials, overlap area, plane gap and the centre of the overlap (local frame).
    """
    T, mats = _triangles(B)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area2 = np.linalg.norm(n, axis=1)
    ok = area2 > 1e-9
    n[ok] /= area2[ok, None]
    # canonical orientation: opposite-facing faces in one plane also fight (materials are double-sided)
    flip = (n[:, 2] < -1e-6) | ((np.abs(n[:, 2]) <= 1e-6) & ((n[:, 1] < -1e-6) | ((np.abs(n[:, 1]) <= 1e-6) & (n[:, 0] < 0))))
    n[flip] *= -1
    d = np.einsum("ij,ij->i", n, T[:, 0])
    # bucket by direction (about 1 degree) and plane offset (gap)
    buckets = defaultdict(list)
    keys = np.c_[np.round(n * 60).astype(int), np.floor(d / gap).astype(int)]
    for i in np.nonzero(ok)[0]:
        buckets[tuple(keys[i])].append(i)
    out = []
    seen = set()
    for (kx, ky, kz, kd), _ in list(buckets.items()):
        group = []
        for dd in (kd - 1, kd, kd + 1):  # neighbours in offset catch planes straddling a bucket edge
            group += buckets.get((kx, ky, kz, dd), [])
        if len(group) < 2:
            continue
        nn = n[group[0]]
        # 2D basis in the plane
        a = np.cross(nn, [0, 0, 1.0]) if abs(nn[2]) < 0.9 else np.cross(nn, [1.0, 0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(nn, a)
        # An orthogonal projection can only reduce area. Index the remaining
        # bounds to avoid a quadratic walk through every window in a row.
        group = [i for i in group if area2[i] >= min_area * 2 - 1e-10]
        if len(group) < 2:
            continue
        coords = np.stack((T[group] @ a, T[group] @ b), axis=2)
        shapes = shapely.polygons(coords)
        pairs = shapely.STRtree(shapes).query(shapes).T
        polys = dict(zip(group, shapes))
        for x, y in pairs[pairs[:, 0] < pairs[:, 1]]:
            i, j = group[x], group[y]
            if (i, j) in seen or abs(d[i] - d[j]) > gap or abs(np.dot(n[i], n[j])) < .9998:
                continue
            inter = polys[i].intersection(polys[j])
            if inter.area > min_area:
                # the real separation where they overlap: slightly tilted planes have different offsets far
                # from the origin even when they touch here, so measure at the overlap's corners
                pts2 = np.array(inter.exterior.coords if hasattr(inter, "exterior") else inter.convex_hull.exterior.coords)
                sep = 0.0
                for u, v in pts2:
                    # point on plane i above (u, v), then its distance to plane j
                    base = u * a + v * b
                    t_i = (d[i] - np.dot(n[i], base)) / np.dot(n[i], nn)
                    P = base + t_i * nn
                    sep = max(sep, abs(np.dot(n[j], P) - d[j]))
                if sep > gap:
                    continue
                seen.add((i, j))
                c = inter.centroid
                centre = c.x * a + c.y * b + d[i] * n[i]
                out.append({"materials": (mats[i], mats[j]), "area": float(inter.area), "gap": float(sep),
                            "centre": centre.tolist(), "tris": (int(i), int(j))})
    return out
