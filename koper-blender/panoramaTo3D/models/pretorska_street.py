"""Čevljarska side of the palace passage. All dimensions in metres.

The projecting ledge and railing use separate survey bands. The keystone,
rolled iron ends, roundel glass and stepped consoles are interpretations.
"""

import itertools
import math

import numpy as np

from p3d import textures as tx

DECK = 17.735
CENTRE = 12.60
TRIM = "stone_trim"
UP = np.array([0.0, 0.0, 1.0])
LEFT, RIGHT = 10.80, 14.40
DEPTH = 0.80


def opening_curve(x, n):
    """Two low shoulders, a cusp and the pointed centre of each light."""
    # The tangent changes abruptly at the junction between the lobes.
    t = np.linspace(0, math.pi / 2, n + 1)
    left = [
        (x - 0.48 + 0.21 * (1 - math.cos(a)), 20.34 + 0.506 * math.sin(a)) for a in t
    ]
    left.extend([(x - 0.294, 20.857), (x - 0.299, 20.894)])
    left.extend(
        (
            x - 0.299 + 0.299 * a**1.5,
            20.894 + 0.27 * math.sin(a * math.pi / 2) + 0.113 * a**3,
        )
        for a in np.linspace(0, 1, n + 1)[1:]
    )
    return left + [(2 * x - u, z) for u, z in left[-2::-1]]


def bow(level):
    """Projection from an upright chord. The S bend returns to the handrail."""
    return float(
        np.interp(
            level,
            [0, 0.12, 0.25, 0.38, 0.53, 0.65, 0.73, 0.81, 0.9, 1],
            [0, 0.126, 0.184, 0.198, 0.164, 0.073, -0.015, -0.037, -0.023, 0],
        )
    )


def strip(w, points, across, width, thickness):
    """Bent flat iron. Sweep a rectangular cross section along a planar path."""
    b = w.b
    mat = "ironwork" if b.lod < 3 else "bronze"
    path = np.array(points)
    prev = None
    for i, point in enumerate(path):
        direction = path[min(len(path) - 1, i + 1)] - path[max(0, i - 1)]
        normal = np.cross(across, direction)
        normal /= np.linalg.norm(normal)
        ring = [
            point + u * across * width / 2 + v * normal * thickness / 2
            for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
        if prev is None:
            b.poly3_out(mat, ring, -direction)
        else:
            for j, out in enumerate([-across, -normal, across, normal]):
                b.poly3_out(mat, [prev[j - 1], prev[j], ring[j], ring[j - 1]], out)
        prev = ring
    b.poly3_out(mat, prev, direction)


def guard(w):
    b = w.b
    mat = "ironwork" if b.lod < 3 else "bronze"
    a, c = LEFT + 0.09, RIGHT - 0.09
    z = DECK + 0.966
    front = 0.652
    levels = np.linspace(0, 1, (21, 14, 10, 6)[b.lod])
    for h in (DECK + 0.029, z):
        w.box(
            mat,
            a - 0.022,
            c + 0.022,
            h - 0.018,
            h + 0.018,
            -front - 0.023,
            -front + 0.023,
        )
    for x in np.linspace(a, c, 5):
        w.box(
            mat,
            x - 0.037,
            x + 0.037,
            DECK - 0.007,
            DECK + 0.026,
            -front - 0.037,
            -front + 0.037,
            "fbLRt",
        )
    for x in np.linspace(a, c, 20):
        strip(
            w,
            [
                w.pt(x, DECK + 0.018 + (z - DECK - 0.018) * t, -front - bow(t))
                for t in levels
            ],
            w.d,
            0.026,
            0.024,
        )
    for x, sign in [(a, -1), (c, 1)]:
        for h in [DECK + 0.031, z]:
            w.box(
                mat, x - 0.021, x + 0.021, h - 0.017, h + 0.017, -front + 0.024, 0.015
            )
        for y in np.linspace(0.035, 0.595, 5):
            strip(
                w,
                [w.pt(x + sign * bow(t), DECK + 0.022 + 0.937 * t, -y) for t in levels],
                w.n,
                0.024,
                0.021,
            )
        if b.lod >= 3:
            continue
        for offset in (0, 0.54):
            scroll = []
            for theta in np.linspace(0, math.pi * 1.72, 22):
                r = 0.084 - 0.011 * theta
                scroll.append(
                    w.pt(
                        x + sign * (0.09 - r * math.cos(theta)),
                        z - 0.006 + r * math.sin(theta),
                        -front + offset,
                    )
                )
            strip(w, scroll, w.n, 0.027, 0.019)
    if b.lod < 2:
        for x in np.linspace(a, c, 20)[1:-1]:
            w.box(
                mat,
                x - 0.021,
                x + 0.021,
                z - 0.082,
                z - 0.052,
                -front - 0.011,
                -front + 0.031,
                "fbLR",
            )


def console(w, x, poly):
    # The tail is bedded in the wall and the scroll reaches the soffit.
    profile = [
        (-0.018, -0.63),
        (0.182, -0.63),
        (0.19, -0.571),
        (0.223, -0.48),
        (0.282, -0.414),
        (0.388, -0.361),
        (0.551, -0.339),
        (0.638, -0.312),
        (0.702, -0.265),
        (0.722, -0.173),
        (0.722, -0.137),
        (-0.018, -0.137),
    ]
    for sign in (-1, 1):
        poly(
            w.b,
            TRIM,
            [w.pt(x + sign * 0.095, DECK + h, -d) for d, h in profile],
            sign * w.d,
        )
    for (d, h), (e, k) in itertools.pairwise(profile):
        w.b.poly3_out(
            TRIM,
            [
                w.pt(x + q, DECK + v, -u)
                for q, u, v in [
                    (-0.095, d, h),
                    (0.095, d, h),
                    (0.095, e, k),
                    (-0.095, e, k),
                ]
            ],
            (k - h) * w.n - (e - d) * UP,
        )
    if w.b.lod < 3:
        for dx in [-0.061, 0.061]:
            strip_path = [
                w.pt(x + dx, DECK + h - 0.007, -d - 0.008) for d, h in profile[1:-2]
            ]
            for a, c in itertools.pairwise(strip_path):
                out = np.cross(w.d, c - a)
                w.b.poly3_out(
                    "relief",
                    [
                        a - w.d * 0.014,
                        a + w.d * 0.014,
                        c + w.d * 0.014,
                        c - w.d * 0.014,
                    ],
                    out,
                )


def balcony(w, poly):
    w._opening("balcony", LEFT, RIGHT, DECK - 0.14, DECK + 0.985, -DEPTH)
    w.box(TRIM, LEFT, RIGHT, DECK - 0.14, DECK, -DEPTH, 0.012, "fLRtu")
    w.box(
        "relief",
        LEFT - 0.017,
        RIGHT + 0.017,
        DECK - 0.068,
        DECK - 0.029,
        -DEPTH - 0.019,
        -DEPTH + 0.01,
        "fLRtu",
    )
    for x in np.linspace(LEFT + 0.119, RIGHT - 0.119, 4):
        console(w, x, poly)
    guard(w)


def glazing(b):
    n = 256 if b.lod < 2 else 128
    y, x = (np.indices((n, n)) + 0.5) * 4 / n
    r = np.hypot(x % 1 - 0.5, y % 1 - 0.5)
    tint = np.random.default_rng(16).uniform(0.82, 1.10, (4, 4))[
        y.astype(int), x.astype(int)
    ]
    band = np.exp(-(((r - 0.31) / 0.057) ** 2))
    c = ((0.95 + 0.37 * band + 0.18 * (x % 1 - y % 1)) * tint)[..., None] * [
        129,
        141,
        121,
    ]
    c[(r > 0.42) & (r < 0.48)] = [55, 66, 60]
    c[r >= 0.48] = [106, 105, 83]
    b.material(
        "street_roundels",
        (129, 141, 121),
        rough=0.29,
        texture=tx._img(c, False, 0.002, band),
        tile=(0.426, 0.426),
        sem=("glass", "object", "glass"),
    )
    b.finish(
        "street_roundels",
        "glass.leaded",
        "lancet",
        finish="patterned",
        evidence="observed",
    )


def windows(w, arch):
    glazing(w.b)
    for x in (11.46, 12.60, 13.74):
        arc = opening_curve(x, 10 if w.b.lod < 2 else 6)
        arch(w, arc, 17.78, 0.175, "street_roundels", TRIM, "window", (0.068, 0.086))
        for dx in [-0.443, 0, 0.443]:
            w.box(
                "frame",
                x + dx - 0.032,
                x + dx + 0.032,
                17.785,
                20.287,
                0.076,
                0.166,
                "fbLR",
            )
        for z in [17.797, 18.469, 20.263]:
            w.box("frame", x - 0.478, x + 0.478, z, z + 0.08, 0.058, 0.164, "ftu")
        for u in [x - 0.408, x + 0.036]:
            w.box("frame", u, u + 0.372, 17.88, 18.468, 0.105, 0.17, "fLR")
            if w.b.lod < 3:
                w.box(
                    "frame", u + 0.035, u + 0.337, 17.923, 18.425, 0.084, 0.104, "fLRtu"
                )
    for x in [10.89, 12.03, 13.17, 14.31]:
        # Continuous returns meet the reveals without an internal plaster skin.
        w.holes.append((x - 0.09, x + 0.09, 17.78, 20.34))
        w.box(TRIM, x - 0.09, x + 0.09, 17.762, 20.365, -0.103, 0, "fLR")
        for h, r, d in [
            (17.747, 0.106, 0.133),
            (17.855, 0.10, 0.118),
            (20.165, 0.103, 0.124),
            (20.245, 0.11, 0.14),
            (20.338, 0.117, 0.161),
        ]:
            w.box(TRIM, x - r, x + r, h, h + 0.078, -d, -0.072, "fLRtu")


def details(w, extrude):
    # Low relief at the keystone and the timber tails under the roof edge.
    x = CENTRE
    shield = [
        (x + u, 17.223 + z)
        for u, z in [
            (-0.173, 0.078),
            (-0.065, 0.128),
            (0, 0.205),
            (0.065, 0.128),
            (0.173, 0.078),
            (0.145, -0.057),
            (0.09, -0.119),
            (0, -0.139),
            (-0.09, -0.119),
            (-0.145, -0.057),
        ]
    ]
    extrude(w, "relief", shield, -0.151, -0.016)
    w.box("arcade_oak", 10.07, 15.10, 22.354, 22.452, -0.555, -0.446)
    w.box("roof_tile_ns", 10.045, 15.125, 22.46, 22.543, -0.594, 0.016, "fLRtu")
    w.b.poly3_out(
        "roof_tile_ns",
        [
            w.pt(x, z, d)
            for x, z, d in [
                (10.045, 22.543, -0.594),
                (15.125, 22.543, -0.594),
                (15.125, 23.12, 0),
                (10.045, 23.12, 0),
            ]
        ],
        UP,
    )
    for x in np.linspace(10.21, 14.97, 10):
        w.box("arcade_oak", x - 0.055, x + 0.055, 22.227, 22.36, -0.483, 0.01, "fLRu")
