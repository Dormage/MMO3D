"""Stone carving, mouldings and interior fittings surveyed around Titov trg.

Use wall coordinates for facade relief and building coordinates for freestanding
parts. The silhouettes come from the panoramas. Fine carving is stylised.
"""

from itertools import pairwise

import numpy as np
from p3d import textures as tx
from p3d.kit import Wall, triangulate

UP = np.array([0.0, 0.0, 1.0])


def materials(B):
    for name, color in [
        ("chalk", (216, 209, 192)),
        ("patina", (158, 144, 122)),
        ("shadow_stone", (119, 107, 91)),
        ("gilt", (176, 139, 84)),
    ]:
        B.material(
            name,
            color,
            texture=tx.grain(color, low=0.047, fine=0.018),
            tile=(1, 1),
            sem=("stone_ashlar", "object", "stone"),
        )
    B.material("enamel", (41, 90, 120), rough=0.5, sem=("other", "object", "stone"))
    B.material(
        "ironwork",
        (49, 46, 43),
        rough=0.48,
        metal=0.55,
        sem=("ironwork", "object", "metal"),
    )


def turned(B, a, b, profile, mat="chalk", n=12):
    """Turn a sequence of (level, radius) around a vertical axis."""
    th = np.arange(n) * 2 * np.pi / n
    radial = (
        np.cos(th[:, None]) * np.r_[B.frame.u, 0]
        - np.sin(th[:, None]) * np.r_[B.frame.v, 0]
    )
    o = B.W([a, b, 0])
    rings = [o + z * UP + r * radial for z, r in profile]
    for first, last in pairwise(rings):
        for j in range(n):
            B.poly3(mat, [first[j - 1], first[j], last[j], last[j - 1]])
    for ring, normal in [(rings[0], -UP), (rings[-1], UP)]:
        for i in range(1, n - 1):
            B.poly3_out(mat, [ring[0], ring[i], ring[i + 1]], normal)


def relief(w, mat, outline, front, back):
    """Cut out a relief in (s,z) and give it a return to the wall."""
    pts = np.array(outline)
    F = np.array([w.pt(x, z, -front) for x, z in pts])
    R = F - (front - back) * w.n
    for tri in triangulate(pts):
        w.b.poly3_out(mat, F[list(tri)], w.n)
        w.b.poly3_out(mat, R[list(tri)], -w.n)
    area = np.sum(
        pts[:, 0] * np.roll(pts[:, 1], -1) - pts[:, 1] * np.roll(pts[:, 0], -1)
    )
    for j in range(len(pts)):
        dx, dz = pts[j] - pts[j - 1]
        w.b.poly3_out(
            mat, [F[j - 1], F[j], R[j], R[j - 1]], np.sign(area) * (dz * w.d - dx * UP)
        )


def bead(w, x, z, depth, rx, rz, mat="chalk", n=10):
    pts = [
        (x + rx * np.cos(t), z + rz * np.sin(t)) for t in np.arange(n) * 2 * np.pi / n
    ]
    relief(w, mat, pts, depth, depth - 0.083)


def cartouche(w, c, z, r, style, base=0):
    """Layered stone scrolls, ogee shield, scalloped crown and coloured fields."""

    def shape(mat, pts, d, b):
        relief(
            w, mat, [(c + x * r, z + y * r) for x, y in pts], base + d * r, base + b * r
        )

    shield = [
        (-0.83, 0.47),
        (-0.49, 0.62),
        (0, 0.55),
        (0.49, 0.62),
        (0.83, 0.47),
        (0.7, -0.34),
        (0.51, -0.72),
        (0, -1.03),
        (-0.51, -0.72),
        (-0.7, -0.34),
    ]
    shape("patina", shield, 0.36, -0.03)
    shape("chalk", [(x * 0.9, y * 0.93) for x, y in shield], 0.41, 0.34)
    shape(
        "enamel" if style in ("cross", "blue") else "shadow_stone",
        [(x * 0.72, y * 0.78) for x, y in shield],
        0.45,
        0.39,
    )
    for k in (-1, 1):
        for j, h in enumerate([0.38, -0.04, -0.48]):
            s = 0.86 - j * 0.04
            shape(
                "patina",
                [
                    (k * x, y + h)
                    for x, y in [
                        (s - 0.35, -0.3),
                        (s + 0.10, -0.14),
                        (s + 0.17, 0.09),
                        (s - 0.02, 0.21),
                        (s - 0.2, 0.09),
                        (s - 0.12, -0.06),
                    ]
                ],
                0.49 + 0.025 * j,
                0.16 + 0.026 * j,
            )
            bead(
                w,
                c + k * s * r,
                z + (h + 0.068) * r,
                base + 0.67 * r,
                0.109 * r,
                0.105 * r,
            )
        for h in (0.18, 0.42):
            shape(
                "patina",
                [
                    (k * x, y)
                    for x, y in [
                        (0, 0.46),
                        (h - 0.19, 1),
                        (h + 0.035, 1.1),
                        (h + 0.18, 0.84),
                        (h + 0.1, 0.52),
                    ]
                ],
                0.32 + 0.14 * h,
                0.03 + 0.09 * h,
            )
    bead(w, c, z + 0.72 * r, base + 0.305 * r + 0.083, 0.23 * r, 0.24 * r, "gilt")
    bead(w, c, z - 0.84 * r, base + 0.26 * r + 0.083, 0.15 * r, 0.12 * r, "gilt")
    if style == "cross":
        for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
            shape(
                "chalk",
                [
                    (dx * x - dy * y, dy * x + dx * y - 0.09)
                    for x, y in [(0.02, 0), (0.38, -0.17), (0.38, 0.17)]
                ],
                0.51,
                0.425,
            )
    elif style == "blue":
        for x, y in [(-0.29, 0.17), (0.29, 0.17), (0, -0.35)]:
            bead(
                w,
                c + x * r,
                z + y * r,
                base + 0.53 * r,
                0.086 * r,
                0.084 * r,
                "gilt",
                8,
            )
    else:
        bead(w, c, z - 0.085 * r, base + 0.5 * r, 0.37 * r, 0.46 * r, "patina")


def lion(w, c, z):
    w.box("patina", c - 0.59, c + 0.59, z - 0.35, z + 0.35, -0.048, 0, "fLRtu")

    def part(pts, d):
        relief(w, "chalk", [(c + x, z + y) for x, y in pts], d, 0.012 + d * 0.22)

    part(
        [
            (-0.35, -0.09),
            (-0.42, 0.09),
            (-0.22, 0.15),
            (0.22, 0.08),
            (0.44, 0.15),
            (0.33, -0.03),
            (0.42, -0.22),
            (0.27, -0.23),
            (0.14, -0.07),
            (-0.13, -0.09),
            (-0.22, -0.23),
            (-0.39, -0.23),
        ],
        0.095,
    )
    part(
        [
            (-0.28, 0.04),
            (-0.09, 0.205),
            (0.44, 0.28),
            (0.26, 0.17),
            (0.06, 0.055),
            (-0.2, -0.015),
        ],
        0.122,
    )
    bead(w, c - 0.33, z + 0.083, 0.15, 0.13, 0.14, "chalk", 12)
    bead(w, c - 0.34, z + 0.084, 0.194, 0.073, 0.082, "patina", 10)


def column(B, a, b, base, spring, inner=False):
    m = "shadow_stone" if inner else "chalk"

    def plinth(r, z, h):
        B.box_ab(m, a - r, a + r, b - r, b + r, z, z + h)

    if inner:
        plinth(0.37, base, 1.10)
        plinth(0.43, base + 1.105, 0.12)
        base += 1.22
    plinth(0.228, base + 0.006, 0.13)
    z = spring
    turned(
        B,
        a,
        b,
        [
            (base + 0.122, 0.219),
            (base + 0.18, 0.21),
            (base + 0.235, 0.155),
            (base + 0.27, 0.182),
            (base + 0.31, 0.15),
            (z - 0.465, 0.139),
            (z - 0.44, 0.17),
            (z - 0.404, 0.15),
            (z - 0.375, 0.183),
            (z - 0.34, 0.155),
            (z - 0.21, 0.189),
            (z - 0.11, 0.243),
            (z - 0.07, 0.25),
        ],
        m,
        16,
    )
    plinth(0.268, z - 0.078, 0.078)
    if not inner:
        for i, j in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            turned(
                B,
                a + i * 0.202,
                b + j * 0.202,
                [
                    (z - 0.223, 0.024),
                    (z - 0.16, 0.062),
                    (z - 0.09, 0.06),
                    (z - 0.072, 0.033),
                ],
                m,
                8,
            )


def railing(B, along_a, s0, s1, c, lo, hi):
    w = Wall(B, (0, c), (1, c)) if along_a else Wall(B, (c, 0), (c, 1))
    a, b = s0 + 0.012, s1 - 0.012
    w.box("stone", a, b, lo - 0.138, lo, -0.127, 0.127, "fbLRt")
    w.box("patina", a, b, hi - 0.152, hi - 0.113, -0.095, 0.095, "fbLRu")
    w.box("stone", a, b, hi - 0.113, hi - 0.039, -0.126, 0.126, "fbLRu")
    w.box("chalk", a - 0.005, b + 0.005, hi - 0.039, hi, -0.144, 0.144, "fbLRtu")
    count = max(2, round((b - a) / 0.315))
    for j in range(count):
        x = a + (j + 0.5) * (b - a) / count
        w.box("stone", x - 0.09, x + 0.09, lo, lo + 0.105, -0.088, 0.088, "fbLRt")
        turned(
            B,
            *((x, c) if along_a else (c, x)),
            [
                (lo + 0.09, 0.073),
                (lo + 0.127, 0.054),
                (lo + 0.166, 0.077),
                (lo + 0.23, 0.094),
                (lo + 0.307, 0.078),
                (hi - 0.225, 0.041),
                (hi - 0.174, 0.048),
                (hi - 0.143, 0.076),
            ],
            "chalk",
            10,
        )


def niche(w, x, z, size=1):
    """Small robed figure with projecting mantle, canopy and tapered corbel."""

    def piece(pts, d, b, m="chalk"):
        relief(w, m, [(x + size * a, z + size * h) for a, h in pts], d * size, b * size)

    piece(
        [
            (-0.24, -0.56),
            (0.24, -0.56),
            (0.24, 0.34),
            (0.14, 0.46),
            (0, 0.5),
            (-0.14, 0.46),
            (-0.24, 0.34),
        ],
        0.09,
        -0.02,
        "shadow_stone",
    )
    piece(
        [(-0.235, -0.53), (0.238, -0.53), (0.14, 0.12), (0, 0.27), (-0.135, 0.13)],
        0.228,
        0.08,
    )
    piece(
        [(-0.19, -0.49), (-0.117, 0.12), (0.168, -0.38), (0.08, -0.24)],
        0.252,
        0.218,
        "patina",
    )
    bead(w, x, z + 0.204 * size, 0.29 * size, 0.114 * size, 0.146 * size)
    bead(
        w,
        x - 0.096 * size,
        z + 0.021 * size,
        0.351 * size,
        0.072 * size,
        0.086 * size,
        "patina",
    )
    for h, width, depth in [
        (-0.625, 0.29, 0.315),
        (0.418, 0.285, 0.32),
        (0.504, 0.34, 0.36),
    ]:
        w.box(
            "chalk",
            x - width * size,
            x + width * size,
            z + h * size,
            z + (h + 0.076) * size,
            -depth * size,
            0.02 * size,
            "fLRtu",
        )
    piece([(-0.29, 0.59), (0.29, 0.59), (0, 0.815)], 0.302, 0.01)
    piece([(-0.26, -0.64), (0, -0.92), (0.26, -0.64)], 0.211, 0.01, "patina")


def archivolt(w, curve, sl, sr, spring, apex):
    # Stepped moulding and individually spaced projecting blocks at the outer edge.
    for low, high, depth, mat in [
        (0.015, 0.05, 0.077, "chalk"),
        (0.114, 0.162, 0.09, "chalk"),
        (0.162, 0.181, 0.067, "patina"),
    ]:
        inner = curve(sl, sr, spring, apex, n=15, grow=low)
        outer = curve(sl, sr, spring, apex, n=15, grow=high)
        for i, (p, q) in enumerate(pairwise(inner)):
            u, v = outer[i : i + 2]
            w.b.poly3_out(mat, [w.pt(*a, -depth) for a in [p, q, v, u]], w.n)
            for a, b, sign in [(p, q, -1), (u, v, 1)]:
                if sign == 1 and high == 0.162:
                    continue
                ds, dz = np.subtract(b, a)
                w.b.poly3_out(
                    mat,
                    [
                        w.pt(*a, -depth),
                        w.pt(*b, -depth),
                        w.pt(*b, -0.04),
                        w.pt(*a, -0.04),
                    ],
                    sign * (-dz * w.d + ds * UP),
                )
            if high == 0.162:
                pts = np.array([p, q, v, u])
                mid = pts.mean(axis=0)
                relief(w, "stone", mid + (pts - mid) * 0.78, 0.116, 0.089)


def cafe(B, front, west, screen):
    """Open west corner and the second colonnade seen through the glazing."""
    B.material(
        "cafe_glass",
        (84, 82, 74),
        rough=0.22,
        alpha=0.20,
        sem=("glass", "object", "glass"),
    )
    B.material(
        "gallery_wall",
        (103, 91, 73),
        texture=tx.grain((103, 91, 73)),
        tile=(3, 3),
        sem=("plaster", "base", "concrete"),
    )
    B.material(
        "wood_ceiling",
        (51, 41, 34),
        texture=tx.planks((51, 41, 34)),
        tile=(2, 2),
        sem=("soffit", "base", "wood"),
    )
    B.material(
        "gallery_tiles",
        (127, 113, 99),
        texture=tx.paving((127, 113, 99)),
        tile=(1.7, 1.7),
        sem=("pavers", "base", "stone"),
    )
    B.material("lamp", (248, 208, 141), sem=("lamp_lens", "object", "glass"))
    floor = 13.55
    # The public corner wraps into the two west arches. Do not box it in.
    left = 0.25 + screen
    edge = 10.5 - screen
    B.flat(
        "gallery_tiles",
        [
            (left, edge),
            (17.51, edge),
            (17.51, 0.25),
            (0.58, 0.25),
            (0.58, 5.54),
            (left, 5.54),
        ],
        floor,
        up=True,
    )
    B.flat(
        "wood_ceiling",
        [(0.61, 10.06), (17.57, 10.06), (17.57, 0.20), (0.61, 0.20)],
        18.12,
        up=False,
    )
    rear = Wall(B, (0.55, 0.23), (17.56, 0.23))
    rear.rect("gallery_wall", 0, 17.01, floor, 18.16)
    front.rect("gallery_wall", 0.35, screen, 13.42, 18.12, 4.96)
    Wall(B, (17.51, 0.22), (17.51, 10.05)).rect("gallery_wall", 0, 9.83, floor, 18.16)
    Wall(B, (0.59, 5.54), (0.59, 0.22)).rect("gallery_wall", 0, 5.32, floor, 18.16)
    for s in (2.1, 8.52, 14.7):
        rear.box("wood_ceiling", s - 0.8, s + 0.8, floor, 16.33, -0.105, 0, "fLRt")
        rear.box("patina", s - 0.88, s + 0.88, 16.32, 16.43, -0.15, 0, "fLRtu")
    for s in (0.76, 4.52, 6.98, 10.21, 13.07, 16.14):
        rear.box("ironwork", s - 0.068, s + 0.068, 15.55, 16.03, -0.092, 0, "fLRtu")
        rear.box("lamp", s - 0.035, s + 0.035, 15.6, 15.99, -0.119, -0.092, "fLRtu")
    for a in (3.28, 8.00, 12.80, 17.12):
        column(B, a, 5.36, floor, 17.92, True)
    front.box("wood_ceiling", 0.31, 17.27, 17.90, 18.12, 4.95, 5.38, "fbu")
    # Tie rods below the stone arches. Shade fabric stops above each opening.
    front.box("ironwork", 0.18, 17.28, 16.504, 16.535, 0.188, 0.225, "fbtu")
    west.box("ironwork", 6.42, 11.18, 16.496, 16.527, 0.171, 0.194, "fbtu")
    for a, b in [
        (3.27, 5.61),
        (5.64, 7.99),
        (8.01, 10.37),
        (10.39, 12.79),
        (12.81, 15.19),
        (15.21, 17.5),
    ]:
        front.rect("patina", a - 0.25, b - 0.25, 17.31, 18.14, 0.55)
    for w, l, r in [(front, screen, 17.25), (west, 6.44, edge + 0.9)]:
        w._opening("shopfront", l, r, floor, 18.08, screen)
        w.rect("cafe_glass", l, r, floor, 18.08, screen)
        for z in [13.61, 15.79, 18.02]:
            w.box(
                "ironwork",
                l + 0.06,
                r - 0.06,
                z,
                z + 0.048,
                screen - 0.054,
                screen - 0.015,
                "fbtu",
            )
        for s in np.linspace(l, r, max(2, round((r - l) / 2.50) + 1)):
            w.box(
                "ironwork",
                s - 0.019,
                s + 0.019,
                floor,
                18.08,
                screen - 0.027,
                screen + 0.045,
                "fbLR",
            )
    # Lanterns suspended over the rear seating zone.
    for a in (2.05, 5.62, 10.38, 15.2):
        b = 6.01
        turned(B, a, b, [(16.79, 0.018), (18.13, 0.018)], "ironwork", 6)
        turned(
            B,
            a,
            b,
            [
                (16.16, 0.042),
                (16.24, 0.154),
                (16.28, 0.116),
                (16.67, 0.186),
                (16.71, 0.222),
                (16.82, 0.034),
            ],
            "ironwork",
            6,
        )
        turned(B, a, b, [(16.282, 0.132), (16.669, 0.202)], "patina", 6)
        for t in np.arange(6) * np.pi / 3:
            x, y = np.cos(t), np.sin(t)
            strip = Wall(B, (a + 0.13 * x, b + 0.13 * y), (a + 0.20 * x, b + 0.20 * y))
            for d, face in [(-0.013, 1), (0.013, -1)]:
                B.poly3_out(
                    "ironwork",
                    [
                        strip.pt(s, z, d)
                        for s, z in [
                            (-0.01, 16.26),
                            (0.01, 16.26),
                            (0.084, 16.68),
                            (0.062, 16.68),
                        ]
                    ],
                    face * strip.n,
                )


def cafe_seating(B):
    """Movable furniture behind the screen, segregated from the masonry."""
    B.material(
        "cafe_furniture", (54, 43, 35), rough=0.77, sem=("furniture", "object", "wood")
    )
    m = "cafe_furniture"
    for i, a in enumerate((4.15, 6.51, 9.12, 11.53, 14.01, 16.22)):
        b = 6.9 - 0.11 * (i % 3)
        turned(
            B,
            a,
            b,
            [
                (13.539, 0.28),
                (13.602, 0.245),
                (13.65, 0.048),
                (14.26, 0.045),
                (14.29, 0.365),
                (14.334, 0.365),
            ],
            m,
            12,
        )
        for k in (-1, 1):
            x = a + k * 0.635
            w = Wall(B, (x, b), (x + 1, b))
            w.box(m, -0.206, 0.206, 13.963, 14.026, -0.197, 0.197)
            for s in (-0.168, 0.168):
                for d in (-0.168, 0.168):
                    w.box(
                        m,
                        s - 0.019,
                        s + 0.019,
                        13.55,
                        13.963,
                        d - 0.02,
                        d + 0.02,
                        "fbLR",
                    )
            w.box(
                m,
                k * 0.19 - 0.026,
                k * 0.19 + 0.026,
                14.026,
                14.43,
                -0.18,
                0.18,
                "fbLRt",
            )


def bust(w, x, z, scale):
    # The shoulders taper into a shallow carved head.
    def stone(shape, d):
        relief(w, "chalk", [(x + scale * s, z + scale * t) for s, t in shape], d, -0.04)

    stone(
        [
            (-0.32, 0),
            (0.32, 0),
            (0.42, 0.27),
            (0.25, 0.4),
            (0.106, 0.48),
            (-0.11, 0.48),
            (-0.26, 0.4),
            (-0.42, 0.27),
        ],
        0.123,
    )
    bead(w, x, z + 0.63 * scale, 0.19, 0.175 * scale, 0.221 * scale, "chalk", 12)
    w.box(
        "patina",
        x - 0.39 * scale,
        x + 0.39 * scale,
        z - 0.07 * scale,
        z + 0.014,
        -0.193,
        0.04,
        "fLRtu",
    )


def grille(w, x, r, bottom, spring, mat, depth):
    """Bars cut to the arched fanlight. Horizontal rails sit behind the bars."""
    for s in np.arange(-r + 0.09, r - 0.045, 0.148):
        h = spring + np.sqrt(r * r - s * s)
        w.box(
            mat, x + s - 0.015, x + s + 0.015, bottom, h, depth - 0.025, depth, "fbLR"
        )
    for h in np.arange(bottom + 0.04, spring + r - 0.045, 0.16):
        a = np.sqrt(r * r - max(0, h - spring) ** 2)
        w.box(
            mat,
            x - a,
            x + a,
            h - 0.014,
            h + 0.014,
            depth + 0.003,
            depth + 0.026,
            "fbtu",
        )
