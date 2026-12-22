"""Building frame: a runs along the main street facade, b into the building, z up (metres).

The frame is a rigid turn of the job's local frame, chosen so that the main walls are axis-aligned.
"""
from __future__ import annotations

import numpy as np


class Frame:
    def __init__(self, origin_xy, a_dir_xy):
        self.o = np.asarray(origin_xy, float)
        u = np.asarray(a_dir_xy, float)
        self.u = u / np.linalg.norm(u)
        self.v = np.array([self.u[1], -self.u[0]])  # b axis, to the right of a when seen from above

    def to_world(self, abz: np.ndarray) -> np.ndarray:
        abz = np.asarray(abz, float)
        xy = self.o + abz[..., :1] * self.u + abz[..., 1:2] * self.v
        return np.concatenate([xy, abz[..., 2:3]], axis=-1)

    def to_frame(self, xyz: np.ndarray) -> np.ndarray:
        xyz = np.asarray(xyz, float)
        d = xyz[..., :2] - self.o
        return np.stack([d @ self.u, d @ self.v, xyz[..., 2]], axis=-1)


def suggest_frame(outline_xy: np.ndarray) -> Frame:
    """Frame whose a axis runs along the longest outline edge, b into the building, origin at the min corner.

    A starting point only: check it on the height map and adjust so the main walls are axis-aligned.
    """
    ring = np.asarray(outline_xy, float)
    edges = np.diff(ring, axis=0)
    u = edges[np.argmax(np.linalg.norm(edges, axis=1))]
    u = u / np.linalg.norm(u)
    v = np.array([u[1], -u[0]])
    ctr = ring[:-1].mean(0)
    if np.dot(ctr - ring[0], v) < 0:  # make b point into the building
        u = -u
        v = -v
    a = (ring - ring[0]) @ u
    b = (ring - ring[0]) @ v
    origin = ring[0] + a.min() * u + b.min() * v
    return Frame(np.round(origin, 2), np.round(u, 5))
