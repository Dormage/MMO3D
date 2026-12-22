"""Street elevations, entrance and rooftop equipment for Koper's RTV centre.

Coordinates on a Wall are metres along the face, height and inward depth.
South and east rows, the glazed lobby and fabric roof are photo and scan based.
Blind positions, door hardware, landing depth and aerial fittings are estimates.
"""

import itertools
import math

import numpy as np

from p3d import textures as tx

UP = np.array([0.0, 0.0, 1.0])
PANEL = "ivory"
GLASS = "vision"
FRAME = "alloy"
DARK = "rubber"
STEEL = "inox"
TREAD = "granite"
LEVELS = (13.43, 16.67, 19.92, 23.14)
ENTRY = 12.60
GRADE = 11.165


def materials(B):
    for name, color, rough, metal, tag, part in [
        (PANEL, (210, 202, 187), 0.73, 0, "concrete.precast", "cladding"),
        ("joint", (143, 137, 129), 0.8, 0, "concrete.precast", "joint"),
        (TREAD, (151, 143, 131), 0.68, 0, "stone.granite", "step"),
        ("skirt", (148, 141, 130), 0.81, 0, "concrete.precast", "plinth"),
        (STEEL, (166, 172, 174), 0.28, 0.72, "metal.stainless", "railing"),
        (DARK, (46, 50, 53), 0.52, 0.23, "metal.painted", "frame"),
        (FRAME, (177, 182, 183), 0.42, 0.51, "metal.painted", "window_frame"),
        ("shade", (92, 94, 96), 0.54, 0.46, "metal.painted", "louvre"),
        ("pipe", (65, 55, 49), 0.42, 0.48, "metal.painted", "downpipe"),
        ("cloth", (219, 204, 182), 0.69, 0, "fabric.canvas", "canopy"),
        ("rib", (107, 113, 115), 0.5, 0.51, "metal.painted", "flashing"),
        ("radio_white", (199, 201, 195), 0.49, 0.08, "metal.painted", "antenna"),
    ]:
        stone = not metal and name != "cloth"
        tex = tx.grain(
            color, low=0.038 if stone else 0.018, fine=0.045 if stone else 0.014
        )
        if name == PANEL:
            # Fine aggregate provides relief. Rain marks affect colour and roughness only.
            stains = np.asarray(tx.streaks(color, amount=0.034, seed=12), float)
            grain = np.random.default_rng(128).normal(size=(256, 256))
            wear = np.clip(1 - stains[:, :, 0] / color[0], 0, 0.16)
            tex = tx._img(
                stains * (1 + 0.026 * grain[..., None]), relief=0.0026, height=grain
            )
            tex.info["roughness_map"] = np.clip(
                rough + 0.035 * grain + wear, 0.55, 0.97
            )
            tex.info["cavity_strength"] = 0.24
        B.material(
            name,
            color,
            rough=rough,
            metal=metal,
            texture=tex,
            tile=(2.3, 2.3),
            sem=(
                "stone_steps"
                if name == TREAD
                else "concrete"
                if stone
                else "metal"
                if metal
                else "other",
                "object",
                "stone"
                if name == TREAD
                else "concrete"
                if stone
                else "metal"
                if metal
                else "plastic",
            ),
        )
        B.finish(
            name,
            tag,
            part,
            finish="brushed" if name == STEEL else "satin" if metal else "matte",
            evidence="observed",
        )
    for name, color in [
        (GLASS, (40, 81, 125)),
        ("skyglass", (83, 135, 182)),
        ("lobby", (31, 66, 100)),
        ("daylight", (68, 78, 87)),
        ("dim", (48, 54, 60)),
    ]:
        size = 192
        y, x = np.indices((size, size)) / size
        ripple = tx._periodic_noise(size, 2, 47)
        tone = 0.96 + 0.14 * np.cos(2 * np.pi * (y + 0.17 * x)) + 0.049 * ripple
        tex = tx._img(
            tone[..., None] * np.array(color), False, 0.0, np.zeros_like(tone)
        )
        B.material(
            name,
            color,
            rough=0.135,
            metal=0.24,
            texture=tex,
            tile=(4.5, 6.6),
            sem=("glass", "object", "glass"),
        )
        B.finish(
            name, "glass.clear", "glazing", finish="reflective", evidence="observed"
        )


def rod(B, mat, p, q, r, n=8, close=False):
    axis = q - p
    axis = axis / np.linalg.norm(axis)
    v = np.cross(axis, UP if abs(axis[2]) < 0.98 else [1.0, 0.0, 0.0])
    v /= np.linalg.norm(v)
    u = np.cross(axis, v)
    ends = [
        r * (v * math.cos(t) + u * math.sin(t)) for t in np.arange(n) * 2 * math.pi / n
    ]
    for j, d in enumerate(ends):
        e = ends[j - 1]
        B.poly3_out(mat, [p + d, p + e, q + e, q + d], d + e)
    if close:
        for i in range(1, n - 1):
            for centre, out in [(p, -axis), (q, axis)]:
                B.poly3_out(mat, [centre + ends[j] for j in (0, i, i + 1)], out)


def slot(w, a, c, lo, hi, mat, depth=0.24, kind="window"):
    w.holes.append((a, c, lo, hi))
    w._opening(kind, a, c, lo, hi, 0.0)
    w.reveal(w.mat, a, c, lo, hi, 0, depth)
    w.rect(mat, a, c, lo, hi, depth)


def drain(w, x, z, top):
    b = w.b
    rod(b, "pipe", w.pt(x, z, -0.11), w.pt(x, top - 0.35, -0.11), 0.072, 10)
    path = [(0.072, top - 0.35), (0.095, top - 0.19), (0.17, top - 0.02), (0.17, top)]
    for (r, h), (s, k) in itertools.pairwise(path):
        for j in range(12):

            def ring(i, r, h):
                t = i * math.pi / 6
                return w.pt(x + r * math.cos(t), h, -0.11 - r * math.sin(t))

            pts = [ring(j, r, h), ring(j + 1, r, h), ring(j + 1, s, k), ring(j, s, k)]
            b.poly3_out("pipe", pts, pts[0] - w.pt(x, h, -0.11))
    if b.lod < 3:
        for h in np.arange(z + 0.75, top - 0.35, 2.45):
            w.box("pipe", x - 0.086, x + 0.086, h, h + 0.038, -0.195, 0, "fLRtu")


def panel_lines(w, intervals, base=11.85):
    if w.b.lod == 3:
        return
    for z in np.arange(base, 26.28, 0.81):
        for a, c in intervals:
            w.rect("joint", a, c, z, z + 0.012, -0.009)
    if w.b.lod < 2:
        for a, c in intervals:
            for x in np.arange(a + 1.12, c - 0.1, 1.12):
                w.rect("joint", x, x + 0.009, base, 26.24, -0.009)


def bays(length):
    return np.linspace(1.11, length - 1.10, 21)


def offices(w):
    b = w.b
    w.mat = PANEL
    for j, z in enumerate(LEVELS):
        for i, x in enumerate(bays(w.length)):
            if j == 0 and 8 <= i <= 15:
                continue
            a, c = x - 0.355, x + 0.355
            h = z + 1.915
            slot(w, a, c, z, h, "dim" if (i + j) % 3 else "daylight", 0.295)
            # Milled jambs and the deeper shadow beneath the blind housing.
            if b.lod == 3:
                continue
            for u in (a + 0.014, c - 0.058):
                w.box(FRAME, u, u + 0.044, z + 0.013, h - 0.012, 0.216, 0.28, "fLR")
            for v in [z + 0.012, h - 0.083, h - 0.484]:
                w.box(FRAME, a + 0.06, c - 0.06, v, v + 0.057, 0.212, 0.282, "ftu")
            w.box(
                "rib",
                a - 0.005,
                c + 0.005,
                z - 0.027,
                z + 0.005,
                -0.032,
                0.206,
                "fLRtu",
            )
            drop = (
                [
                    0.9,
                    0.45,
                    1.5,
                    0.22,
                    0.21,
                    0.24,
                    0.39,
                    0.2,
                    0.26,
                    0.23,
                    0.26,
                    0.49,
                    0.21,
                    0.17,
                    0.27,
                    0.39,
                    0.19,
                    0.3,
                    0.28,
                    0.21,
                    0.49,
                ][i]
                if j == 3
                else [0.19, 0.32, 0.19, 0.16, 0.17, 0.19, 0.21, 0.4][(i + j) % 8]
            )
            if (j, i) in [
                (0, 0),
                (0, 1),
                (0, 3),
                (0, 5),
                (1, 0),
                (1, 2),
                (1, 4),
                (2, 19),
            ]:
                drop = 1.84 if not j else 1.16
            w.box(
                "shade", a + 0.024, c - 0.024, h - drop, h - 0.01, 0.128, 0.16, "fLRu"
            )
            if b.lod <= 1:
                for v in np.arange(
                    h - drop + 0.018, h - 0.014, 0.064 if not b.lod else 0.1
                ):
                    w.box("rib", a + 0.026, c - 0.026, v, v + 0.014, 0.109, 0.13, "fu")
    w.panel(PANEL, 0, w.length, 10.94, 26.26)
    for z in [11.81, 13.395, 15.37, 16.63, 18.61, 19.88, 21.86, 23.10, 25.09]:
        w.rect("joint", 0.005, w.length - 0.005, z, z + 0.014, -0.011)
    if b.lod < 3:
        for x in np.linspace(0.55, w.length - 0.55, 22):
            w.rect("joint", x, x + 0.011, 11.86, 26.18, -0.009)
            if b.lod < 2:
                for z in [12.42, 14.4, 17.625, 20.86, 24.10]:
                    w.rect("joint", x - 0.173, x + 0.173, z, z + 0.012, -0.009)
    w.box("skirt", 0.004, w.length - 0.004, 10.966, 11.798, -0.037, 0.001, "fLRt")
    if b.lod < 2:
        for i in range(24):
            for dx in (0, 0.145, 0.29):
                for z in (11.43, 11.62):
                    u = 0.32 + i * 0.32 + dx
                    w.rect("shade", u, u + 0.035, z, z + 0.032, -0.049)


def south(w):
    w.mat = PANEL
    b = w.b
    mid = w.length / 2
    a, c = mid - 1.03, mid + 1.03
    slot(w, a, c, 16.02, 25.69, "skyglass", 0.174)
    for x in (a - 0.197, c):
        w.box("rib", x, x + 0.197, 15.92, 26.32, -0.15, 0.023, "fLRtu")
    for z in [17.36, 18.89, 20.14, 21.78, 23.28, 24.16]:
        w.box(DARK, a, c, z, z + 0.024, 0.106, 0.166, "ftu")
    w.box(DARK, mid - 0.016, mid + 0.016, 16.025, 25.665, 0.089, 0.147, "fLR")
    w.panel(PANEL, 0, w.length, 10.91, 26.26)
    w.box("skirt", 0.025, w.length - 0.025, 10.95, 11.79, -0.036, 0, "fLRt")
    panel_lines(w, [(0, a - 0.20), (c + 0.2, w.length)])
    for x in (0.69, w.length - 0.69):
        drain(w, x, 11.12, 26.05)

    # The ledge and upper steel guard bow out from the central glazed recess.
    def arc(x, z):
        return w.pt(mid + x, z, -0.148 - 0.41 * (1 - (x / 1.23) ** 2))

    xs = np.linspace(-1.23, 1.23, 21 if b.lod < 3 else 9)
    for l, r in itertools.pairwise(xs):
        for lo, hi, mat in [(15.865, 16.018, FRAME), (25.69, 26.01, "rib")]:
            b.poly3_out(mat, [arc(l, lo), arc(r, lo), arc(r, hi), arc(l, hi)], w.n)
            for z, sign in [(lo, -1), (hi, 1)]:
                b.poly3_out(
                    mat,
                    [
                        arc(l, z),
                        arc(r, z),
                        w.pt(mid + r, z, 0.002),
                        w.pt(mid + l, z, 0.002),
                    ],
                    UP * sign,
                )
        for z in np.linspace(26.14, 26.94, 6 if b.lod < 3 else 3):
            rod(b, STEEL, arc(l, z), arc(r, z), 0.023 if z > 26.9 else 0.012, 6)
    for x in xs[:: len(xs) // 4]:
        rod(b, STEEL, arc(x, 25.99), arc(x, 26.95), 0.024)


def treads():
    """Outside edge, rear edge and rise to each nosing. The eighth is flush with the landing."""
    for i in range(8):
        yield (
            -4.60 + i * 0.3125,
            -4.60 + (i + 1) * 0.3125,
            GRADE + (ENTRY - GRADE) * (i + 1) / 8,
        )


def entry(w):
    b = w.b
    width = w.length
    floor = "skirt"
    w.box(floor, 0.02, width - 0.03, 10.94, ENTRY, -0.04, 0.024, "fLRt")
    w._opening("door", 1.50, 3.54, ENTRY, 15.10, 0)
    # Dark vestibule between two deep glass sidelights.
    for a, c in [(0.008, 1.50), (3.54, width)]:
        w.rect("lobby", a, c, ENTRY, 16.046, -0.024)
        for z in [13.32, 14.61]:
            w.rect(DARK, a, c, z, z + 0.034, -0.045)
        x = (a + c) * 0.5
        w.box(DARK, x - 0.015, x + 0.015, ENTRY, 16.045, -0.061, -0.026, "fLR")
    w.reveal(DARK, 1.5, 3.54, ENTRY, 15.10, -0.024, 0.22)
    w.rect(GLASS, 1.5, 3.54, ENTRY, 15.10, 0.22)
    w.rect("lobby", 1.5, 3.54, 15.1, 16.046, -0.024)
    w.box(DARK, 1.49, 3.55, 15.076, 15.19, -0.091, 0.033, "fLRtu")
    for s in [1.525, 2.52, 3.515]:
        w.box(DARK, s - 0.025, s + 0.025, ENTRY, 15.082, 0.139, 0.219, "fLR")
    for x in [2.41, 2.63]:
        rod(b, STEEL, w.pt(x, 13.33, 0.047), w.pt(x, 14.25, 0.047), 0.021)
        for z in [13.39, 14.19]:
            rod(b, STEEL, w.pt(x, z, 0.047), w.pt(x, z, 0.166), 0.018)
    # Portal canopy measured above the open approach. No diagonal braces across the entrance.
    w.box(FRAME, 0.06, width - 0.02, 15.674, 15.852, -6.50, -0.031)
    w.box("rib", 0.12, width - 0.10, 15.621, 15.674, -6.35, -0.061, "LRfu")
    for x in [0.49, width - 0.46]:
        rod(b, FRAME, w.pt(x, 11.02, -5.24), w.pt(x, 15.63, -5.24), 0.094, 12)
        for s, d in [(-0.28, 0), (0.28, 0), (0, -0.35), (0, 0.35)]:
            rod(b, FRAME, w.pt(x, 15.29, -5.24), w.pt(x + s, 15.64, -5.24 + d), 0.04)
    for d in np.arange(-6.19, -0.20, 0.53):
        w.box(FRAME, width - 0.52, width - 0.039, 15.56, 15.674, d, d + 0.042, "fLRu")
    w.box(floor, 1.135, 3.986, 11.01, ENTRY, -2.10, 0.002, "fLRt")
    bottom = GRADE - 0.12
    for a, c, h in treads():
        w.box("rib", 1.254, 3.850, bottom, h - 0.049, a, c, "fLR")
        bottom = h - 0.001
        w.box(TREAD, 1.254, 3.850, h - 0.049, h, a - 0.031, c - 0.001, "fLRtu")
    for x in [1.185, 3.919]:
        pts = [
            w.pt(x, z, d)
            for z, d in [
                (11.0, -4.68),
                (11.31, -4.68),
                (ENTRY + 0.10, -2.1),
                (ENTRY + 0.10, -0.071),
                (11.0, -0.071),
            ]
        ]
        for j in range(len(pts)):
            p, q = pts[j - 1], pts[j]
            off = 0.083 * w.d
            b.poly3_out(
                "rib", [p - off, p + off, q + off, q - off], np.cross(w.d, q - p)
            )
        for sign in (-1, 1):
            for j in (1, 2, 3):
                b.poly3_out(
                    "rib",
                    [pts[i] + sign * 0.083 * w.d for i in (0, j, j + 1)],
                    sign * w.d,
                )
        # Curved stainless balustrades, sloped posts following the stair.
        for u in [0, 0.5, 1.0, 1.47]:
            d = -4.53 + 2.48 * u if u <= 1 else -0.25
            z = 11.34 + 1.33 * min(1, u) + 0.62 * u * max(0, 1 - u)
            rod(b, STEEL, w.pt(x, z - 0.24, d), w.pt(x, z + 1, d), 0.028)
        for h in (0.28, 0.52, 0.76, 1):
            path = [
                w.pt(x, 11.33 + 1.33 * t + h + 0.62 * t * (1 - t), -4.53 + 2.48 * t)
                for t in np.linspace(0, 1, 7)
            ]
            path.append(w.pt(x, 12.66 + h, -0.25))
            for p, q in itertools.pairwise(path):
                rod(b, STEEL, p, q, 0.029 if h == 1 else 0.012, 7)
    for x in [0.34, width - 0.25]:
        w.box("rib", x - 0.061, x + 0.061, 11.04, 16.12, -0.088, 0.012, "fLRtu")


def lobby(B, wall, SE, NE, line_at):
    # Outer wall follows the LiDAR edge. Dimensions narrow towards the north.
    p = line_at(SE, NE, -4.65)
    a = (28.47, -3.58)
    c = (26.81, 4.08)
    q = line_at(SE, NE, 2.74)
    front = wall(B, p, a, "RTV entry", "lobby")
    entry(front)
    side = wall(B, a, c, "RTV lobby", "lobby")
    end = wall(B, c, q, "Lobby return", PANEL)
    length = side.length
    side.box("skirt", 0.01, length - 0.014, 10.96, 12.367, -0.051, 0.095, "fLRt")
    side.rect("lobby", 0, 5.04, 12.37, 16.076, 0)
    side._opening("window", 0.02, 5.04, 12.37, 16.076, 0)
    for z in [13.63, 14.82]:
        side.rect(DARK, 0, 5.04, z, z + 0.026, -0.012)
    for x in np.linspace(0.035, 5.02, 5):
        side.box(DARK, x - 0.016, x + 0.016, 12.37, 16.071, -0.033, 0.013, "fLR")
    for x in np.linspace(0.43, 4.63, 6):
        centre = side.pt(x, 11.93, -0.063)
        for j in range(18):

            def ring(i, r, centre=centre):
                angle = i * math.pi / 9
                return centre + r * (math.cos(angle) * side.d + math.sin(angle) * UP)

            b1, b2 = ring(j, 0.241), ring(j + 1, 0.241)
            B.poly3_out(DARK, [centre, b1, b2], side.n)
            B.poly3_out(STEEL, [b1, b2, ring(j + 1, 0.259), ring(j, 0.259)], side.n)
    side.rect(PANEL, 5.04, length, 12.368, 16.085)
    end.panel(PANEL, 0, end.length, 10.95, 16.076, holes=[])
    for w in [side, end, front]:
        w.box(FRAME, 0.005, w.length - 0.005, 16.08, 16.182, -0.056, 0.043, "fLRt")
    roof = [(x, -y) for x, y in [p, a, c, q]]
    B.flat("metal_roof", roof, 16.081, up=True)


def roof_screen(w, profile, is_south):
    b = w.b
    length = w.length
    # The outer glass is recessed behind the metal edge of the barrel.
    for j, (za, zb) in enumerate(itertools.pairwise(profile)):
        a, c = j * length / 12, (j + 1) * length / 12
        if not is_south:
            za, zb = zb, za
        if not is_south:
            a, c = length - c, length - a
        head = [w.pt(a, za, -0.059), w.pt(c, zb, -0.059)]
        pts = [w.pt(a, 26.26, 0.025), w.pt(c, 26.26, 0.025)]
        if zb > 26.26:
            pts.append(w.pt(c, zb, 0.025))
        if za > 26.26:
            pts.append(w.pt(a, za, 0.025))
        mat = "skyglass" if j % 3 else GLASS
        if not is_south and j in (5, 6):
            mat = "cap_infill"
        b.poly3_out(mat, pts, w.n)
        b.poly3_out(DARK, [*head, head[1] + UP * 0.109, head[0] + UP * 0.109], w.n)
        b.poly3_out("rib", [*head, head[1] - w.n * 0.109, head[0] - w.n * 0.109], -UP)
        if za > 26.37:
            w.box(FRAME, a - 0.026, a + 0.026, 26.26, za, -0.052, 0.011, "fLR")
        if is_south and j in (2, 3, 4, 8, 9):
            h = min(za, zb) - 0.067
            w.box("shade", a + 0.041, c - 0.041, 26.28, h, -0.072, -0.02, "fLRt")
            if b.lod < 3:
                for z in np.arange(26.32, h, 0.066 if not b.lod else 0.103):
                    w.box(
                        FRAME, a + 0.044, c - 0.044, z, z + 0.025, -0.091, -0.073, "ftu"
                    )
    w.box(FRAME, 0, length, 26.19, 26.285, -0.058, 0.01, "fLRt")
    w._opening("window", 0.78, length - 0.78, 26.26, max(profile), 0.0)
    b.openings[-1]["shape"] = "curved_head"


def roof_side(w):
    b = w.b
    for i in range(22):
        a, c = w.length * i / 22, w.length * (i + 1) / 22
        b.poly3_out(
            GLASS,
            [
                w.pt(a, 26.29, -0.026),
                w.pt(c, 26.29, -0.026),
                w.pt(c, 27.62, 0.93),
                w.pt(a, 27.62, 0.93),
            ],
            w.n + UP,
        )
        rod(b, FRAME, w.pt(a, 26.27, -0.054), w.pt(a, 27.65, 0.92), 0.04, 6)
    rod(b, DARK, w.pt(0, 27.64, 0.934), w.pt(w.length, 27.64, 0.934), 0.063)


def loading(B, wall, SW, NW, line_at):
    """The fabric canopy rises in a shallow arc above the delivery bay."""
    w = wall(B, (3.17, -16.53), line_at(SW, NW, -16.53), "Loading canopy", "cloth")
    n = 28 if B.lod < 2 else 14

    def point(t, d, h=0):
        span = line_at(SW, NW, d - 16.53)[0] - w.p0[0]
        return w.pt(t * span, 16.09 + 6.65 * t * (1 - t) + h, d)

    for u, v in itertools.pairwise(np.linspace(0, 1, n + 1)):
        pts = [point(u, 0), point(v, 0), point(v, 9.55), point(u, 9.55)]
        B.poly3_out("cloth", pts, UP)
        B.poly3_out("cloth", [p - UP * 0.04 for p in pts], -UP)
        for d in [0.0, 1.83, 3.69, 5.55, 7.41, 9.47]:
            rod(B, "rib", point(u, d, -0.078), point(v, d, -0.078), 0.05, 6)
    for t in np.linspace(0.035, 0.965, 9):
        rod(B, "rib", point(t, 0.01, -0.108), point(t, 9.54, -0.108), 0.026, 6)
    for t in [0.0, 1.0]:
        rod(B, "rib", point(t, 0, -0.025), point(t, 9.54, -0.025), 0.067)
    for d in (0.12, 3.69, 7.41, 9.37):
        rod(B, "rib", point(0, d, -0.03), point(0, d, -0.64), 0.042)
        rod(B, "rib", point(1, d, -0.03), point(1, d, -0.64), 0.042)
        for t, inner in [(0, 0.068), (1, 0.932)]:
            rod(B, "rib", point(t, d, -0.58), point(inner, d, -0.084), 0.036)
    rear = wall(B, (3.17, -7.03), (12.48, -7.03), "Loading dock", "service")
    rear.box("rib", 0.12, 6.45, 10.96, 12.41, -1.69, 0.06, "fLRt")
    rear.box("service", 0.43, 6.15, 12.41, 15.46, -0.127, 0.033, "fLRu")
    rear.box("frame", 1.8, 4.5, 12.416, 14.911, -0.203, -0.105, "fLRt")
    rear._opening("door", 1.87, 4.43, 12.41, 14.86, -0.203)
    for x in (1.87, 3.17):
        rear.rect("dim", x, x + 1.24, 12.73, 14.844, -0.216)
    for x in np.linspace(0.13, 6.3, 17):
        rod(B, FRAME, rear.pt(x, 12.42, -1.65), rear.pt(x, 13.43, -1.65), 0.018, 6)
    rod(B, FRAME, rear.pt(0.10, 13.43, -1.65), rear.pt(6.34, 13.43, -1.65), 0.03)
    for x in [2.26, 3.65, 7.78]:
        rear.box(FRAME, x, x + 0.83, 14.97, 15.53, -0.42, -0.01, "fLRtu")
        for z in np.arange(15.03, 15.48, 0.06):
            rear.rect("shade", x + 0.08, x + 0.63, z, z + 0.034, -0.432)


def west_windows(w):
    # Equipment is visible at the southern end above the fabric roof.
    for j, z in enumerate([16.67, 19.92]):
        for i, x in enumerate(bays(w.length)):
            if x < (16.7 if j == 0 else 10.1):
                continue
            w.window(
                x - 0.35,
                x + 0.35,
                z,
                z + 1.91,
                kind="blind" if i % 4 == 0 else "glass",
                panes=1,
                reveal=0.21,
            )
            w.b.openings[-1]["evidence"] = "inferred"
            if w.b.lod < 3:
                w.box(
                    "trim",
                    x + 0.374,
                    x + 0.455,
                    z - 0.04,
                    z + 1.96,
                    -0.21,
                    0.012,
                    "fLRtu",
                )
    for s in (2.1, 5.81, 8.15, 20.13, 22.07):
        z = 21.52 if s < 10 else 18.82
        w.box(FRAME, s, s + 0.84, z, z + 0.61, -0.41, 0.006, "fLRtu")
        if w.b.lod < 3:
            for v in np.arange(z + 0.08, z + 0.56, 0.052):
                w.rect("shade", s + 0.125, s + 0.744, v, v + 0.025, -0.425)


def antenna(B, base):
    if B.lod == 3:
        return

    def at(t, r, z):
        return np.r_[base + r * np.array([math.cos(t), math.sin(t)]), z]

    for z, r in [(32.18, 1.35), (36.57, 1.65), (41.20, 0.95)]:
        for i in range(8):
            a, c = i * math.pi / 4, (i + 1) * math.pi / 4
            B.poly3_out("rib", [at(a, 0, z), at(a, r, z), at(c, r, z)], UP)
            B.poly3_out(
                "rib",
                [at(a, 0, z - 0.071), at(a, r, z - 0.071), at(c, r, z - 0.071)],
                -UP,
            )
            rod(B, STEEL, at(a, r, z - 0.08), at(a, r, z + 0.83), 0.028, 6)
            for h in (0, 0.43, 0.83):
                rod(B, STEEL, at(a, r, z + h), at(c, r, z + h), 0.027, 6)
    for i in range(6):
        a = i * math.pi / 3 + 0.21
        for z, r, h, d in [
            (31.09, 1.68, 0.78, 0.26),
            (34.5, 1.48, 0.72, 0.28),
            (37.79, 1.33, 1.3, 0.19),
            (40.56, 1.25, 2.4, 0.15),
            (44.41, 1.0, 2.26, 0.14),
        ]:
            if i % 2 and z > 38:
                continue
            rod(B, "mast", at(a, 0.1, z), at(a, r, z), 0.045)
            rod(B, "radio_white", at(a, r, z - h / 2), at(a, r, z + h / 2), d, 6, True)
        rod(B, "mast", at(a, 1.71, 30.23), at(a, 0.4, 47.13), 0.017, 5)
    if B.lod < 2:
        for h in np.arange(30, 53, 0.34):
            rod(
                B,
                "mast",
                np.r_[base + [-0.18, -0.265], h],
                np.r_[base + [0.18, -0.265], h],
                0.017,
                5,
            )
    rod(B, "mast", at(0, 0, 53), at(0, 0, 56.15), 0.049)


def north_detail(w):
    # Twin exhaust stacks continue above the roofline.
    b = w.b
    for s, r, h in [(7.47, 0.205, 30.3), (7.895, 0.17, 30.13)]:
        rod(b, "rib", w.pt(s, 11.24, -0.34), w.pt(s, h, -0.34), r, 16, True)
        rod(
            b,
            "pipe",
            w.pt(s, h - 0.279, -0.34),
            w.pt(s, h - 0.279, -0.695),
            r * 0.63,
            12,
            True,
        )
        for z in np.arange(12.1, 29, 2.3):
            w.box("rib", s - 0.072, s + 0.072, z, z + 0.063, -0.32, 0.014, "fLRtu")
    drain(w, 0.79, 11.22, 26.06)
    panel_lines(w, [(0.01, 4.32), (7.09, 9.83), (11.09, w.length - 0.015)])


def condenser(w, x, z, size, depth):
    """Painted casing with a fan grille and exposed mounting brackets."""
    b = w.b
    w.box(FRAME, x - size / 2, x + size / 2, z, z + size * 0.81, depth, depth + 0.44)

    def pt(dx, dz, d):
        return w.pt(x + size * dx, z + size * dz, depth + d)

    rod(b, DARK, pt(-0.06, 0.40, -0.016), pt(-0.06, 0.40, 0.02), size * 0.338, 16, True)
    if b.lod < 2:
        for i in range(-4, 5):
            r = math.sqrt(0.335**2 - (i * 0.072) ** 2)
            rod(
                b,
                "rib",
                pt(-0.06 - r, 0.4 + i * 0.072, -0.021),
                pt(-0.06 + r, 0.4 + i * 0.072, -0.021),
                0.009,
                5,
            )
        for t in [0.36, 0.396, 0.432]:
            w.rect(
                "shade",
                x + t * size,
                x + (t + 0.022) * size,
                z + 0.09 * size,
                z + 0.63 * size,
                depth - 0.01,
            )
    for dx in [-0.31, 0.31]:
        w.box(
            "rib",
            x + dx * size - 0.025,
            x + dx * size + 0.025,
            z - 0.092,
            z,
            depth + 0.055,
            depth + 0.429,
            "fLRu",
        )


def equipment(w):
    # Three fans along the parapet above the projecting red bay.
    for x in [1.35, 2.1, 2.85]:
        condenser(w, x, 20.41, 0.74, 0.36)
    w.box("rib", 0.05, w.length - 0.05, 19.84, 20.014, -0.40, -0.04, "fLRtu")
    for x in [2.26, 3.54]:
        w.box(FRAME, x - 0.035, x + 0.035, 16.58, 19.42, -0.038, 0.052, "fLR")
    for z in [16.64, 18.16, 19.37]:
        w.box(FRAME, 2.24, 3.55, z, z + 0.055, -0.042, 0.024, "fLRtu")
    s = w.length - 0.06
    rod(w.b, "pipe", w.pt(s, 16.10, -0.11), w.pt(s, 20.21, -0.11), 0.062)
    rod(w.b, "pipe", w.pt(s, 16.10, -0.11), w.pt(s, 15.46, 0.52), 0.062)
    rod(w.b, "pipe", w.pt(s, 15.46, 0.52), w.pt(s, 11.02, 0.52), 0.062)


def yard_wall(w):
    for x in [3.28, 4.32]:
        w.window(
            x - 0.324, x + 0.324, 14.01, 15.14, kind="glass", panes=1, reveal=0.132
        )
        w.box("trim", x - 0.35, x + 0.35, 13.93, 14.01, -0.11, 0, faces="fLRtu")
    condenser(w, 1.04, 14.47, 0.96, -0.49)
    condenser(w, 2.11, 14.43, 0.68, -0.46)
    w.box("rib", 0.01, w.length - 0.01, 15.908, 16.15, -0.156, 0.009, "fLRtu")
    rod(w.b, "pipe", w.pt(0.25, 11.27, -0.11), w.pt(0.25, 15.95, -0.11), 0.057)
