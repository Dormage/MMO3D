"""Loggia perimeter seating, flared steps and gallery in the arcade's local frame.

The floor datum and tread heights follow the survey. Stone breaks, corbel curves,
chip placement and the radius of the obscured seat return are approximations.
"""

import math
from itertools import pairwise

import numpy as np
from shapely import Polygon

from p3d import textures as tx
from p3d.kit import triangulate

TOP = 13.12
UP = np.array([0.0, 0.0, 1.0])
EDGE = 10.60
LEFT = 0.15
INSIDE = 0.599
FRONT = 10.151


def mineral(color, rough, n, seed, polish=False):
    rng = np.random.default_rng(seed)
    cloud = tx._periodic_noise(n, 1.92, seed)
    grit = rng.normal(size=(n, n))
    fossil = tx._periodic_noise(n, 1.38, seed + 7)
    veins = np.exp(-np.square((cloud + 0.16 * fossil) / 0.078))
    pores = np.clip((-fossil - 0.68 * grit - 2.2) * 0.86, 0, 1)
    tone = 1 + 0.028 * cloud + 0.017 * fossil - 0.055 * veins + 0.016 * grit
    tone -= pores * (0.06 if polish else 0.30)
    height = 0.08 * cloud + 0.07 * grit - 0.93 * pores
    if not polish:
        tone -= 0.046 * np.clip(-cloud - 1, 0, 1)
    tex = tx._img(
        tone[..., None] * np.array(color),
        relief=0.00048 if polish else 0.005,
        height=height,
    )
    tex.info["roughness_map"] = np.clip(
        rough + 0.035 * cloud + 0.02 * fossil + 0.11 * pores, 0.16, 0.96
    )
    tex.info["cavity_strength"] = 0.22 if polish else 0.68
    return tex


def materials(b):
    for i, (name, col, r, part) in enumerate(
        [
            ("seat_cap", (193, 183, 165), 0.49, "bench"),
            ("rail_aged", (165, 155, 140), 0.72, "baluster"),
            ("bracket", (184, 175, 155), 0.76, "corbel"),
            ("shell_bed", (124, 114, 94), 0.91, "mortar"),
            ("carso", (179, 174, 162), 0.65, "tread"),
            ("cloudy", (169, 164, 156), 0.70, "tread"),
            ("pearl", (194, 189, 175), 0.56, "tread"),
            ("broken", (155, 148, 135), 0.87, "fracture"),
            ("apron", (172, 156, 136), 0.65, "landing"),
            ("sand", (187, 173, 149), 0.65, "landing"),
            ("bluegrey", (156, 151, 139), 0.68, "landing"),
            ("sill_band", (194, 187, 172), 0.50, "coping"),
            ("honey", (180, 165, 147), 0.215, "gallery"),
            ("fog", (164, 157, 145), 0.235, "gallery"),
            ("cream", (192, 182, 166), 0.22, "gallery"),
        ]
    ):
        polished = part == "gallery"
        tex = mineral(col, r, [512, 256, 160, 96][b.lod], i + 14, polished)
        if name == "rail_aged":
            tex = tx.streaks(col, amount=0.094, seed=351)
        elif name == "seat_cap":
            tex = tx.streaks(col, amount=0.028, seed=150)
        b.material(
            name,
            col,
            rough=r,
            texture=tex,
            tile=(1.34, 1.34),
            sem=(
                "stone_slabs"
                if polished
                else "stone_steps"
                if part == "tread"
                else "stone_ashlar",
                "base" if polished else "object",
                "stone",
            ),
        )
        b.finish(
            name,
            "stone.limestone" if part != "mortar" else "mortar.lime",
            part,
            finish="polished" if polished else "worn",
            condition="maintained" if polished else "weathered",
            evidence="observed",
        )


def direction(b, x, y):
    return np.r_[b.frame.u * x + b.frame.v * y, 0]


def console(b, origin, out):
    normal = direction(b, *out)
    side = np.cross(UP, normal)
    zero = b.W([*origin, 0])
    # Concave foot flowing into the convex volute under the slab.
    profile = [
        (0.0, 12.12),
        (0.399, 12.12),
        (0.399, 12.317),
        (0.398, 12.332),
        (0.385, 12.346),
        (0.35, 12.377),
        (0.332, 12.411),
        (0.325, 12.443),
        (0.328, 12.471),
        (0.343, 12.497),
        (0.375, 12.532),
        (0.417, 12.563),
        (0.446, 12.60),
        (0.456, 12.67),
        (0.447, 12.702),
        (0.425, 12.739),
        (0.0, 12.739),
    ]
    if b.lod >= 2:
        profile = [profile[i] for i in [0, 1, 2, 6, 8, 11, 13, 15, 16]]
    for sign in (-1, 1):
        vert = [zero + UP * z + normal * s + sign * side * 0.088 for s, z in profile]
        for tri in triangulate(np.array(profile)):
            b.poly3_out("bracket", [vert[i] for i in tri], sign * side)
    for (s, z), (t, h) in pairwise(profile):
        p, q = zero + UP * z + normal * s, zero + UP * h + normal * t
        b.poly3_out(
            "bracket",
            [p - 0.088 * side, p + 0.088 * side, q + 0.088 * side, q - 0.088 * side],
            (h - z) * normal - (t - s) * UP,
        )


def corner(t, d):
    a = t * math.pi / 2
    return LEFT - d * math.cos(a), EDGE + d * math.sin(a)


def benches(b):
    # A continuous radial return between the two runs, with the same moulding.
    def sweep(locations, arc=False):
        section = [
            (0.012, 12.699),
            (0.462, 12.699),
            (0.478, 12.712),
            (0.479, 12.739),
            (0.51, 12.742),
            (0.527, 12.754),
            (0.527, 12.799),
            (0.515, 12.81),
            (0.0, 12.81),
        ]
        if b.lod == 3:
            section = [section[i] for i in (0, 1, 5, 6, 7, 8)]

        def profile(fn):
            return [b.W([*fn(d), z + 0.036]) for d, z in section]

        for first, last in pairwise(locations):
            a, c = profile(first), profile(last)
            for i, ((d, z), (D, h)) in enumerate(pairwise(section)):
                # Along the arc the innermost edge converges to a centre vertex.
                pts = [a[i], c[i], c[i + 1], a[i + 1]]
                if arc and D == 0:
                    pts.pop()
                normal = (h - z) * direction(b, *(np.subtract(first(1), first(0)))) - (
                    D - d
                ) * UP
                b.poly3_out("seat_cap", pts, normal)
        for fn, other in [(locations[0], locations[1]), (locations[-1], locations[-2])]:
            vs = profile(fn)
            for tri in triangulate(np.array(section)):
                b.poly3_out(
                    "seat_cap",
                    [vs[i] for i in tri],
                    direction(b, *np.subtract(fn(0.3), other(0.3))),
                )

    sweep(
        [
            lambda d, t=t: corner(t, d)
            for t in np.linspace(0, 1, [31, 21, 13, 9][b.lod])
        ],
        True,
    )
    console(b, (LEFT, EDGE), (-0.7071, 0.7071))
    for west, start, stop, num in [
        (True, 5.55, EDGE, 8),
        (False, LEFT, 4.96, 7),
        (False, 13.36, 17.92, 7),
    ]:

        def loc(x, west=west):
            return lambda d: (LEFT - d, x) if west else (x, EDGE + d)

        for s, t in pairwise(np.linspace(start, stop, 5)):
            sweep([loc(s + 0.003), loc(t - 0.003)])
        for x in np.linspace(start + 0.28, stop - 0.28, num):
            console(b, loc(x)(0), (-1, 0) if west else (0, 1))


def breaks(k):
    return [
        [5.02, 6.94, 8.35, 9.69, 10.94, 11.50, 13.26],
        [5.255, 6.01, 7.36, 8.54, 10.16, 11.07, 11.84, 13.025],
        [5.49, 6.49, 7.04, 7.92, 8.79, 9.73, 10.7, 11.48, 12.79],
        [5.725, 7.79, 9.46, 10.39, 11.05, 12.555],
    ][k]


def nosing(b, x, X, y, Y, z, seed, mat):
    """Undercut nosing with chips cut into both front arrises and the bed joint."""
    rng = np.random.default_rng(seed)
    low = z - 0.157
    # Largest losses are at the ends. Hairline chips are sparse on the lip.
    cuts = [(0, rng.uniform(0.009, 0.033)), (1, rng.uniform(0.008, 0.025))]
    if b.lod < 3:
        cuts.extend([(0.022, 0.002), (0.98, 0.002)])
        count = round((X - x) * [3.3, 1.9, 0.8][b.lod])
        for i in range(count):
            mid = (i + 0.28 + 0.43 * rng.random()) / count
            width = min(rng.uniform(0.018, 0.064) / (X - x), 0.14 / count)
            size = (
                rng.uniform(0.004, 0.012)
                if rng.random() < 0.78
                else rng.uniform(0.013, 0.026)
            )
            cuts.extend(
                [
                    (mid - width, 0),
                    (mid - width * 0.31, size * 0.35),
                    (mid, size),
                    (mid + width * 0.62, 0.001),
                ]
            )

    def ring(frac, chip):
        s = x + (X - x) * frac
        depth = 0.013 + chip
        drop = 0.0025 * np.sin(frac * math.pi)
        # Spalling under the roll is rougher than the polished front lip.
        loss = min(0.037, chip + rng.uniform(0.0, 0.009)) if b.lod < 3 else 0.003
        pts = [
            (y, z),
            (Y - depth - 0.026, z - drop),
            (Y - depth, z - drop - 0.006),
            (Y - 0.003 - chip * 0.39, z - 0.016 - chip * 0.46),
            (Y - 0.006 - chip * 0.26, z - 0.043),
            (Y - 0.021 - chip * 0.42, z - 0.056),
            (Y - 0.032, z - 0.059),
            (Y - 0.034, z - 0.072),
            (Y - 0.037 - loss * 0.22, low + 0.008 + loss * 0.94),
            (Y - 0.049 - loss * 0.24, low + loss * 0.39),
            (y, low),
        ]
        if b.lod == 3:
            pts = [pts[i] for i in (0, 2, 3, 4, 6, 8, 10)]
        # Recess the fractured ends by different amounts at the lip and foot.
        offset = 1 if frac == 0 else -1 if frac == 1 else 0
        vertices = [
            b.W(
                [
                    s + offset * min(0.008, 0.002 + (Y - d) * 0.015 + (z - h) * 0.012),
                    d,
                    h,
                ]
            )
            for d, h in pts
        ]
        return pts, vertices

    rings = [ring(*cut) for cut in sorted(cuts)]
    for (pr, p), (_, q) in pairwise(rings):
        for i, ((a, h), (c, H)) in enumerate(pairwise(pr)):
            tag = "broken" if i == 8 and b.lod < 3 and h > low + 0.021 else mat
            b.poly3_out(
                tag,
                [p[i], q[i], q[i + 1], p[i + 1]],
                direction(b, 0, h - H) + (c - a) * UP,
            )
    for sign, (pr, p) in [(-1, rings[0]), (1, rings[-1])]:
        for tri in triangulate(np.array(pr)):
            b.poly3_out(mat, [p[i] for i in tri], direction(b, sign, 0))


def stairs(b, ground, rise, base):
    rng = np.random.default_rng(763)
    bed_rng = np.random.default_rng(995)
    for k in range(4):
        edges = breaks(k)
        x, X = edges[0], edges[-1]
        Y = EDGE + 2.11 - 0.30 * k
        z = ground + (k + 1) * rise
        # The central apron is inset into the deep upper landing.
        front = Y - 0.34 if k == 3 else Y - 0.31
        b.box_ab(
            "shell_bed",
            x + 0.025,
            X - 0.025,
            EDGE + 0.010 + 0.009 * k,
            Y - 0.054,
            base if k == 0 else z - rise,
            z - 0.016,
        )
        for j, (a, c) in enumerate(pairwise(edges)):
            nosing(
                b,
                a + 0.0035,
                c - 0.0035,
                front,
                Y,
                z,
                39 * k + j,
                ("carso", "pearl", "carso", "cloudy", "carso")[(j * 3 + k) % 5],
            )
        for a, c in [(x, x + 0.233), (X - 0.233, X)]:
            b.box_ab(
                "carso",
                a + 0.004,
                c - 0.004,
                EDGE + 0.002,
                front - 0.004,
                z - 0.152,
                z - 0.003,
            )
        if b.lod < 3:
            # Fragments of the bedding remain in the lower joint.
            for j in range(46 if b.lod == 0 else 25):
                q = x + 0.12 + (X - x - 0.24) * (j + 0.28) / (46 if b.lod == 0 else 25)
                size = bed_rng.uniform(0.012, 0.065)
                h = z - rise
                top = h + bed_rng.uniform(0.005, 0.017)
                ring = [
                    (q - size, Y - 0.071),
                    (q - size * 0.87, Y - 0.046),
                    (q + 0.22 * size, Y - 0.041),
                    (q + size, Y - 0.049),
                    (q + size * 0.87, Y - 0.071),
                ]
                b.prism("broken" if j % 5 else "cloudy", ring, h - 0.004, top)
        if k == 3:
            divs = np.linspace(x + 0.244, X - 0.244, 20)
            divs[1:-1] += rng.uniform(-0.033, 0.033, len(divs) - 2)
            for j, (a, c) in enumerate(pairwise(divs)):
                for i, (d, D) in enumerate(pairwise(np.linspace(EDGE, front, 4))):
                    chips = rng.uniform(0.002, 0.022, 4)
                    mat = rng.choice(["apron", "apron", "sand", "sand", "bluegrey"])
                    A, C = a + 0.004, c - 0.004
                    lo, hi = d + 0.004, D - 0.004
                    u, v, w, t = chips
                    ring = [
                        (A + u, lo),
                        (C - v, lo),
                        (C, lo + v),
                        (C, hi - w),
                        (C - w, hi),
                        (A + t, hi),
                        (A, hi - t),
                        (A, lo + u),
                    ]
                    b.prism(mat, ring, z - 0.021, z - rng.uniform(0.0005, 0.004))
            for x0 in [x + 0.13, X - 0.13]:
                b.box_ab(
                    "ironwork",
                    x0 - 0.014,
                    x0 + 0.014,
                    front - 0.093,
                    front + 0.066,
                    z - 0.003,
                    z + 0.009,
                )


def gallery_tiles():
    # Clipped on both sides at the inner line of the balustrade plinth.
    boundary = Polygon(
        [(INSIDE, 5.54), (INSIDE, FRONT), (17.51, FRONT), (17.51, 0.25), (0.599, 0.25)]
    )
    half = 0.475
    for j in range(23):
        y = FRONT - j * half
        for i in range(-1, 20):
            x = 9.19 + (2 * i - 17 + j % 2) * half
            diamond = Polygon(
                [(x - half, y), (x, y - half), (x + half, y), (x, y + half)]
            )
            piece = diamond.intersection(boundary)
            if piece.area > 0.0001:
                yield (
                    piece,
                    ("fog" if j % 2 else ("honey" if (i + j) % 4 == 0 else "cream")),
                )


def gallery(b, base):
    materials(b)
    # End the tread pattern behind a continuous limestone border.
    b.prism(
        "bracket",
        [
            (LEFT, 5.54),
            (INSIDE, 5.54),
            (INSIDE, 0.25),
            (17.51, 0.25),
            (17.51, 8.05),
            (17.95, 8.05),
            (17.95, EDGE),
            (LEFT, EDGE),
        ],
        base,
        TOP - 0.011,
        top="shell_bed",
        skip_edges=(0, 1, 2, 3, 4, 5),
    )
    for poly, mat in gallery_tiles():
        piece = poly.buffer(-0.003, join_style="mitre")
        if not piece.is_empty:
            b.prism(
                mat, list(piece.exterior.coords)[:-1], TOP - 0.014, TOP, sides=b.lod < 2
            )
    for x, X in pairwise(
        [
            LEFT,
            0.815,
            2.1,
            3.54,
            4.52,
            5.88,
            6.85,
            7.77,
            8.26,
            9.23,
            10.15,
            10.64,
            11.67,
            12.54,
            13.07,
            14.01,
            15.46,
            16.78,
            17.95,
        ]
    ):
        b.box_ab(
            "sill_band", x + 0.002, X - 0.002, FRONT, EDGE + 0.02, TOP - 0.092, TOP
        )
    b.box_ab("sill_band", 0.58, INSIDE, 0.25, 5.54, TOP - 0.08, TOP)
    for y, Y in pairwise(np.linspace(5.54, FRONT, 6)):
        b.box_ab(
            "sill_band", LEFT - 0.02, INSIDE, y + 0.002, Y - 0.002, TOP - 0.092, TOP
        )
    for x, X in [(LEFT, 5.49), (5.5, 12.89), (12.9, 17.95)]:
        b.box_ab("sill_band", x, X, EDGE + 0.001, EDGE + 0.045, 12.98, 13.026)
    b.box_ab("sill_band", LEFT - 0.045, LEFT - 0.001, 5.54, EDGE, 12.98, 13.026)
