"""Parametric stair, tracery and relief work for the two Pretorska recipes.

The local x axis travels west, y points into the square. Use the same
survey datum for both stair flights. Edge wear, rail profiles and small
carvings are interpretations. No lettering or photographic textures.
"""

import itertools
import math

import numpy as np

from p3d import textures as tx
from p3d.kit import Wall

T = "stone_trim"
UP = np.array([0.0, 0.0, 1.0])
LAND = 13.60
DECK = 17.30
TURN = 2.45
FRONT = 1.655


def flights():
    """Each row is left edge, right edge, top elevation, in ascending order."""
    for start, stop, lo, hi, count in [
        (4.91, TURN, 11.955, LAND, 10),
        (TURN, 8.19, LAND, DECK, 22),
    ]:
        bounds = np.linspace(start, stop, count + 1)
        yield [
            (min(a, b), max(a, b), z)
            for a, b, z in zip(bounds, bounds[1:], np.linspace(lo, hi, count + 1)[1:])
        ]


def coping(w, a, b, za, zb, width=0.207):
    """Continuous sloping stone rail with a recessed lower arris."""
    p = w.pt
    for lo, hi, h in [(-0.151, -0.112, width * 0.41), (-0.112, 0, width * 0.5)]:
        for d, sign in [(-h, 1), (h, -1)]:
            w.b.poly3_out(
                T,
                [
                    p(a, za + lo, d),
                    p(b, zb + lo, d),
                    p(b, zb + hi, d),
                    p(a, za + hi, d),
                ],
                sign * w.n,
            )
        for k, sign in [(lo, -1), (hi, 1)]:
            if k == -0.112:
                continue
            w.b.poly3_out(
                T,
                [p(a, za + k, -h), p(b, zb + k, -h), p(b, zb + k, h), p(a, za + k, h)],
                sign * UP,
            )
        for x, z, sign in [(a, za, -1), (b, zb, 1)]:
            w.b.poly3_out(
                T,
                [p(x, z + lo, -h), p(x, z + lo, h), p(x, z + hi, h), p(x, z + hi, -h)],
                sign * w.d,
            )
    for sign in (-1, 1):
        a0, a1 = sign * 0.41 * width, sign * 0.50 * width
        w.b.poly3_out(
            T,
            [
                p(a, za - 0.112, a0),
                p(b, zb - 0.112, a0),
                p(b, zb - 0.112, a1),
                p(a, za - 0.112, a1),
            ],
            -UP,
        )


def spindle(B, turned, x, y, lo, hi, newel=False):
    """Faceted shafts with a stepped foot and a small octagonal abacus."""
    r = 0.101 if newel else 0.059
    cap = hi - 0.115
    if newel:
        r0 = r * 1.16
        profile = [
            (lo - 0.014, r0),
            (lo + 0.085, r0),
            (lo + 0.123, r),
            (cap, r),
            (cap + 0.041, r0),
            (hi + 0.041, r0),
            (hi + 0.059, 0.075),
            (hi + 0.094, 0.067),
            (hi + 0.138, 0.091),
            (hi + 0.191, 0.071),
            (hi + 0.247, 0.006),
        ]
    else:
        profile = [
            (lo - 0.012, r * 1.16),
            (lo + 0.06, r * 1.16),
            (lo + 0.093, r * 0.86),
            (cap - 0.056, r * 0.86),
            (cap - 0.028, r * 1.13),
            (cap + 0.053, r * 1.13),
        ]
    turned(B, x, y, profile, T, n=8 if B.lod <= 2 else 6)


def stairs(B, arched, turned, G):
    # The lower flight is on the square side. Its top returns towards the
    # gallery, clear of the arch. Its landing is a single uninterrupted slab.
    lower, upper = flights()
    low = Wall(B, (0, 3.415), (5, 3.415), "Lower stair", "stone")
    high = Wall(B, (0, FRONT), (8.739, FRONT), "Stair", "stone")
    arched(
        high,
        4.65,
        7.65,
        G,
        13.55,
        15.05,
        FRONT + 0.36,
        open_through=True,
        kind="arch",
        nseg=36 if B.lod < 2 else 18,
    )
    B.box_ab("stone", 0.628, TURN, 0.008, 3.411, G, LAND - 0.116)
    B.box_ab(T, 0.57, TURN, 0.006, 3.47, LAND - 0.114, LAND)
    low.box(T, 0.582, TURN - 0.012, LAND - 0.19, LAND - 0.118, -0.023, 0.045, "fLRu")
    for flight, w, sign, width, base, ball_y in [
        (lower, low, 1, 1.753, 11.955, 3.291),
        (upper, high, -1, FRONT, LAND, 1.548),
    ]:
        zprev = base
        # The plaster stringer ends at the underside of individual limestone treads.
        for i, (l, r, z) in enumerate(flight):
            rim = r if sign > 0 else l
            w.panel("stone", l, r, G, z - 0.087)
            if sign > 0:
                w.rect("stone", l, r, G, z - 0.087, width, face=-1)
            w.side(
                T,
                rim,
                0,
                width,
                zprev - 0.001 if i or sign < 0 else G,
                z - 0.087,
                face=sign,
            )
            lip = 0.035 if sign > 0 else -0.035
            left, right = l + min(lip, 0), r + max(lip, 0)
            w.box(T, left + 0.001, right - 0.001, z - 0.087, z, -0.038, width, "fLRtu")
            if B.lod < 3:
                w.box(
                    "relief",
                    l + 0.002,
                    r - 0.002,
                    z - 0.098,
                    z - 0.09,
                    -0.019,
                    0,
                    "fLRu",
                )
            zprev = z
        x0 = flight[0][1 if sign > 0 else 0] - 0.12 * sign
        x1 = flight[-1][0 if sign > 0 else 1] + 0.025 * sign
        rail = Wall(B, (0, ball_y), (9, ball_y))
        start = flight[0][2] + 0.982
        end = flight[-1][2] + 1.038
        if sign > 0:
            coping(rail, x1, x0, end, start)
        else:
            coping(rail, x0, x1, start, end)
        for i, (l, r, z) in enumerate(flight):
            x = (l + r) / 2
            top = start + (end - start) * (x - x0) / (x1 - x0)
            major = i in ((0, 5) if sign > 0 else (0, 5, 11, 16))
            spindle(B, turned, x, ball_y, z, top, major)
        if sign > 0:
            w.side("stone", TURN, 0.006, width - 0.01, G, LAND - 0.11, face=1)
    # Landing guard continues around the exposed end, including the return.
    for a, b, y in [(0.748, TURN, 3.291)]:
        B.box_ab(T, a - 0.115, b, y - 0.11, y + 0.11, 14.494, 14.638)
        for i, x in enumerate(np.linspace(a, b, 8)):
            spindle(B, turned, x, y, LAND, 14.638, i in (0, 7))
    B.box_ab(T, 0.633, 0.864, 0.01, 3.17, 14.494, 14.638)
    for i, y in enumerate(np.linspace(0.175, 3.038, 13)):
        spindle(B, turned, 0.748, y, LAND, 14.638, i == 0)
    # Top tread and apron abut the central palace slab, whose leading edge
    # projects another 43 cm towards the square.
    high.panel("stone", 8.19, 8.739, G, DECK - 0.25)
    high.side("stone", 8.738, 0.002, FRONT, G, DECK - 0.25, face=1)
    # The gallery module owns the level deck and the end post. Turn the
    # handrail outwards here to meet its front edge without doubling the slab.
    B.box_ab(T, 8.073, 8.318, 1.616, 1.965, 18.19, 18.339)
    spindle(B, turned, 8.261, 1.76, DECK, 18.338)


def glazing(B):
    """Repeat small circular pale-green glass quarries with a dark lead edge."""
    n = 256 if B.lod < 2 else 128
    y, x = (np.indices((n, n)) + 0.5) * 4 / n
    r = np.hypot(x % 1 - 0.5, y % 1 - 0.5)
    tint = np.random.default_rng(128).uniform(0.88, 1.12, (4, 4))[
        y.astype(int), x.astype(int)
    ]
    fall = np.exp(-(((r - 0.32) / 0.052) ** 2))
    light = (0.93 + 0.18 * fall + 0.13 * (x % 1 - y % 1)) * tint
    colour = light[..., None] * np.array([78, 91, 72])
    colour[(r > 0.419) & (r < 0.48)] = [39, 44, 37]
    colour[r >= 0.48] = [62, 68, 56]
    B.material(
        "roundels",
        (78, 91, 72),
        rough=0.28,
        texture=tx._img(colour, False, 0.002, fall),
        tile=(0.52, 0.52),
        sem=("glass", "object", "glass"),
    )
    B.finish(
        "roundels", "glass.leaded", "lancet", finish="patterned", evidence="observed"
    )
    B.material(
        "sash_oak",
        (81, 49, 38),
        rough=0.54,
        texture=tx.grain((81, 49, 38), 128, 0.09, 0.04, 48),
        tile=(0.55, 1.7),
        sem=("other", "object", "wood"),
    )
    B.finish(
        "sash_oak", "wood.oak", "window_frame", finish="stained", evidence="observed"
    )


def grille(w):
    # The little opening behind the stair is barred on the outside.
    w.window(1.52, 2.38, 14.27, 15.57, panes=1, frame_mat="sash_oak", frame=0.035)
    for x in [1.435, 2.385]:
        w.box(T, x, x + 0.079, 14.235, 15.57, -0.045, 0.001, "fLR")
    for z in (14.163, 15.577):
        w.box("relief", 1.398, 2.505, z, z + 0.092, -0.088, 0, "fLRtu")
    for x in np.linspace(1.59, 2.31, 5):
        w.box("bronze", x - 0.016, x + 0.016, 14.27, 15.57, 0.027, 0.059, "fbLR")
    for z in np.linspace(14.36, 15.49, 8):
        w.box("bronze", 1.52, 2.38, z, z + 0.025, 0.003, 0.026, "fbtu")
    # Wall lantern, with projecting bracket and a folded hood.
    w.box("bronze", 0.933, 1.01, 16.17, 16.67, -0.082, 0.002, "fLRtu")
    w.box("bronze", 0.948, 0.993, 16.61, 16.66, -0.422, -0.077, "fLRtu")
    w.box("bronze", 0.957, 0.984, 16.442, 16.606, -0.39, -0.352, "fLR")
    w.box("glass", 0.883, 1.057, 16.16, 16.402, -0.462, -0.28)
    for x in (0.873, 1.06):
        w.box("bronze", x, x + 0.014, 16.143, 16.414, -0.474, -0.267, "fbLR")
    for z in [16.12, 16.405]:
        w.box("bronze", 0.858, 1.09, z, z + 0.039, -0.488, -0.255)
    w.box("bronze", 0.904, 1.044, 16.445, 16.49, -0.45, -0.295)


def tracery(w, x, arc):
    """Shaped cusps in the reveals, oak crossbars and matching sash edges."""
    box = w.box
    for u in (x + 0.014, x + 0.478, x + 0.938):
        box("sash_oak", u, u + 0.057, 18.45, 20.22, 0.177, 0.263, "fbLR")
    box("sash_oak", x, x + 1.01, 20.215, 20.31, 0.153, 0.269, "fbtu")
    box("sash_oak", x, x + 1.01, 18.45, 18.498, 0.159, 0.265, "ft")
    if w.b.lod < 3:
        for z in [18.96, 19.5, 20.04]:
            box("bronze", x, x + 1.01, z, z + 0.011, 0.199, 0.221, "ftu")
    # A carved cusp interrupts each side of the pointed arch. A recessed
    # shadow rim follows the same profile inside the glazing reveal.
    points = np.array(arc)
    centre = x + 0.505
    half = points[: len(points) // 2 + 1]
    z0 = 20.35
    heights = np.linspace(0, 0.88, 19 if w.b.lod < 2 else 11)

    def pair(h, side):
        span = centre - np.interp(z0 + h, half[:, 1], half[:, 0])
        lip = np.interp(
            h,
            [0, 0.12, 0.25, 0.32, 0.36, 0.4, 0.47, 0.59, 0.78, 0.88],
            [0.033, 0.048, 0.09, 0.15, 0.204, 0.104, 0.074, 0.059, 0.034, 0.002],
        )
        return (centre + side * (span + 0.008), z0 + h), (
            centre + side * max(0, span - lip),
            z0 + h,
        )

    for side in (-1, 1):
        for h, k in itertools.pairwise(heights):
            a, b = pair(h, side)
            d, e = pair(k, side)
            w.b.poly3_out(T, [w.pt(*p, -0.021) for p in (a, b, e, d)], w.n)
            w.b.poly3_out(
                "relief",
                [w.pt(*b, -0.021), w.pt(*e, -0.021), w.pt(*e, 0.126), w.pt(*b, 0.126)],
                -side * w.d - UP,
            )


def ornament(w, detail):
    """Scrolled surrounds and crown to the shield, without invented lettering."""
    b = w.b
    if b.lod == 3:
        return
    bead = detail.bead
    for x, z, r in [(2.305, 24.015, 0.53), (4.65, 22.95, 0.68)]:
        for sign in (-1, 1):
            # Side pilasters with abacus and base on the framed relief.
            if x > 4:
                u = x + sign * 0.748
                w.box(
                    T, u - 0.063, u + 0.063, z - 0.86, z + 0.84, -0.141, -0.043, "fLRtu"
                )
                for t in (z - 0.925, z + 0.80):
                    w.box(
                        "chalk",
                        u - 0.091,
                        u + 0.091,
                        t,
                        t + 0.081,
                        -0.162,
                        -0.06,
                        "fLRtu",
                    )
            count = (14, 10, 7)[b.lod]
            for j in range(count):
                theta = j / (count - 1) * math.pi
                u = x + sign * r * (0.27 + 0.54 * math.sin(theta))
                h = z + 0.71 * math.cos(theta)
                bead(
                    w,
                    u,
                    h,
                    0.165 + 0.011 * math.cos(3 * theta),
                    0.067,
                    0.079,
                    "chalk",
                    10,
                )
                if b.lod < 2:
                    bead(
                        w, u + 0.054 * sign, h - 0.036, 0.183, 0.043, 0.039, "patina", 8
                    )
        for j in range(5):
            u = x + (j - 2) * 0.097
            h = z + 0.742 + abs(j - 2) * 0.023
            bead(w, u, h, 0.199, 0.052, 0.098, "stone_trim", 10)
        w.box(
            "relief", x - 0.26, x + 0.26, z + 0.622, z + 0.693, -0.226, -0.11, "fLRtu"
        )
        bead(w, x, z - 0.72, 0.18, 0.073, 0.107, "stone_trim", 12)
    for s in (-1, 1):
        for j in range(6):
            t = math.pi * j / 5
            bead(
                w,
                4.78 + s * (0.58 + 0.14 * math.sin(t)),
                24.91 + 0.28 * math.cos(t),
                0.127,
                0.066,
                0.089,
                "stone_trim",
                8,
            )


def gallery_guard(B, turned):
    """Pierced limestone parapet at the head of the stairs."""
    w = Wall(B, (-0.537, 24.197), (4.52, 24.197))
    length = w.length
    w.box(T, 0, length, 17.30, 17.387, -0.102, 0.1, "fLRtu")
    w.box(T, -0.014, length + 0.014, 18.303, 18.384, -0.137, 0.128)
    w.box("relief", 0, length, 18.269, 18.301, -0.098, 0.097, "fbLR")
    for j in range(21):
        x = j * length / 20
        major = j % 5 == 0
        r = 0.073 if major else 0.032
        w.box(T, x - r, x + r, 17.386, 18.272, -r - 0.012, r + 0.012, "fbLR")
        if major:
            w.box(T, x - 0.093, x + 0.093, 18.194, 18.30, -0.115, 0.115, "fbLRu")
            w.box(T, x - 0.084, x + 0.084, 17.387, 17.50, -0.099, 0.098, "fbLRt")
            turned(
                B,
                T,
                x - 0.704,
                24.197,
                [
                    (0.095, 18.38),
                    (0.093, 18.43),
                    (0.059, 18.464),
                    (0.074, 18.502),
                    (0.053, 18.562),
                    (0.009, 18.606),
                ],
                10,
            )
        if j == 20:
            break
        # The voids are open through the full depth of the parapet.
        h = length / 40
        for sign in (-1, 1):
            x0 = x + h
            pad = 0.073 if (j + (sign > 0)) % 5 == 0 else 0.032
            outline = [
                (x0 + sign * (h - pad) * u, z)
                for u, z in [
                    (1, 18.055),
                    (0.90, 18.104),
                    (0.63, 18.15),
                    (0.47, 18.145),
                    (0.41, 18.19),
                    (0, 18.24),
                ]
            ]
            for a, c in itertools.pairwise(outline):
                pts = [a, c, (c[0], 18.27), (a[0], 18.27)]
                for d in (-0.039, 0.039):
                    B.poly3_out(T, [w.pt(*p, d) for p in pts], -d * w.n)
                B.poly3_out(
                    T,
                    [
                        w.pt(*a, -0.039),
                        w.pt(*c, -0.039),
                        w.pt(*c, 0.039),
                        w.pt(*a, 0.039),
                    ],
                    -UP,
                )


def niche(w, joinery):
    """The stone bust beside the upper door. The door owns the bronze bust."""
    B = w.b
    if B.lod == 3:
        return
    x = -0.048
    w.box("relief", x - 0.583, x + 0.583, 18.58, 20.835, -0.087, 0.012, "fLRtu")
    for u in (x - 0.52, x + 0.52):
        w.box(T, u - 0.035, u + 0.035, 18.60, 20.818, -0.124, -0.082, "fLR")
    for z in [18.554, 20.81, 20.91]:
        w.box(T, x - 0.631, x + 0.631, z, z + 0.088, -0.187, -0.036, "fLRtu")
    for i in range(24):
        a, b = [
            (x + 0.548 * math.cos(t), 21.42 + 0.548 * math.sin(t))
            for t in (i * math.pi / 24, (i + 1) * math.pi / 24)
        ]
        B.poly3_out(
            "patina", [w.pt(x, 21.42, -0.082), w.pt(*a, -0.082), w.pt(*b, -0.082)], w.n
        )
    w.rect("patina", x - 0.548, x + 0.548, 21.0, 21.42, -0.082)
    joinery.sculpture(w, x)


def lunette(left, right, base, rise, segments):
    """Round the crown of the recessed landing niche, retaining its spring and apex."""
    centre = (left + right) / 2
    radius = (right - left) / 2
    return [
        (centre - radius * math.cos(angle), base + rise * math.sin(angle))
        for angle in np.linspace(0, math.pi, 2 * segments + 1)
    ]
