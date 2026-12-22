"""Campanile shaft. Weathered sandstone on shared beds, in metres."""

from math import pi, sin
from random import Random

import numpy as np

from p3d import textures
from p3d.masonry import courses
from p3d.variant_c.tex import _blur_wrap


def sandstone(builder, slot, base, seed=82):
    """One tiled atlas of stone faces. No painted joints under the bevels."""
    n = (1536, 1024, 768)[builder.lod]
    rng = np.random.default_rng(seed)

    def field(x, y):
        a = rng.standard_normal((n, n), dtype=np.float32)
        a = _blur_wrap(a, x * n / 4, y * n / 2)
        return a / a.std()

    beds, grit, pores = field(0.048, 0.035), field(0.006, 0.004), field(0.0015, 0.0015)
    # Flaking beds and small pits are deepest on the exposed, friable stones.
    exposure = np.random.default_rng(seed + 2).uniform(0.55, 1.48, (4, 4))
    wear = exposure.repeat(n // 4, 0).repeat(n // 4, 1)
    weather = field(0.075, 0.052)
    wear = np.clip(wear + 0.24 * weather, 0.65, 1.45)
    flakes = np.clip((field(0.023, 0.019) + 0.45 * beds - 0.6) * 2, 0, 1)
    pits = np.clip(-pores - 1.1 - 0.32 * beds, 0, 2)
    height = 0.0045 * beds + 0.0025 * field(0.019, 0.015) + wear * (0.00095 * grit - 0.0015 * pits - 0.0038 * flakes)
    tone = (
        1
        + 0.030 * beds
        + wear * (0.033 * grit - 0.072 * pits - 0.048 * flakes)
        + 0.032 * weather
    )
    # Independent of the number of grain samples at each resolution.
    rng = np.random.default_rng(seed + 1)
    colors = (
        np.array(base)
        + rng.normal(0, 4, (4, 4, 1))
        + rng.normal(0, 1.8, (4, 4, 1)) * [1, 0.12, -0.9]
    )
    rgb = colors.repeat(n // 4, 0).repeat(n // 4, 1) * tone[:, :, None]
    tex = textures._img(rgb, relief=float(np.ptp(height)), height=height)
    tex.info["roughness_map"] = np.clip(
        0.63 + 0.21 * wear + 0.035 * grit + 0.08 * pits + 0.05 * flakes, 0.55, 1
    )
    builder.material(
        slot,
        base,
        texture=tex,
        tile=(4, 2),
        rough=0.91,
        sem=("stone_ashlar", "base", "stone"),
    )
    builder.finish(
        slot,
        "stone.sandstone",
        "facade",
        finish="rough",
        condition="weathered",
        evidence="inferred",
    )


def _warp(wall, s, level, bottom, top, holes):
    # Both sides of a joint sample the same field. Taper only locally near
    # a reveal, so a narrow slit cannot straighten a course across the wall.
    margin = min(s, wall.length - s, level - bottom, top - level)
    for lo, hi, base, cap in holes:
        margin = min(margin, max(lo - s, s - hi, base - level, level - cap))
    fade = max(0, min(1, margin / 0.38))
    return (
        s + fade * (0.018 * sin(5.1 * level + 1.9 * s) + 0.009 * sin(9 * level - s)),
        level + fade * (0.021 * sin(1.7 * s + 1.8 * level) + 0.009 * sin(4.5 * s - level)),
    )


def _return(wall, slot, rect, left, seed, seams, warp):
    """Half a quoin. Adjacent walls share the centre of its rounded arris."""
    b = wall.b
    x, y, z, t = rect
    width, h = y - x, t - z
    end, sign = (0, 1) if left else (wall.length, -1)
    origin = wall.pt(end, z)
    key = tuple(round(float(v), 5) for v in (*origin, t))
    stone = Random(f"{seed}/{key}")
    atlas = (stone.randrange(4) + 0.5, stone.randrange(4) * 0.5 + 0.25)
    # Mirror both returns together to vary the mineral bedding without a seam.
    flip = Random(f"grain/{key}")
    across, up = flip.choice((-1, 1)), flip.choice((-1, 1))
    depth = stone.uniform(0.016, 0.038)
    radius = stone.uniform(0.018, 0.042)
    bevel = min(0.16 * h, stone.uniform(0.020, 0.045))
    lo, hi = stone.uniform(0.003, 0.008), stone.uniform(0.003, 0.008)
    rows = [
        (lo, 0),
        (lo + bevel * 0.28, 0.73),
        (lo + bevel, 1),
        (h * 0.5, 1),
        (h - hi - bevel, 1),
        (h - hi - bevel * 0.28, 0.73),
        (h - hi, 0),
    ]
    if not b.lod:
        rows[3:4] = [(h * f, 1) for f in (0.30, 0.5, 0.70)]
    # Orient the UV axis around the bend, with the same atlas cell on both walls.
    shared = seams.setdefault(key, [])
    noise = Random(f"{key}/{sign}")
    previous = []
    for j, (v, weight) in enumerate(rows):
        d = weight * (depth + stone.uniform(-0.007, 0.007))
        r = min(radius * stone.uniform(0.72, 1.25), d * 1.35, width * 0.19)
        mid = d - r * (1 - 2**-0.5)
        edge = (
            width
            - 0.006
            - noise.uniform(-0.003, 0.003)
            - min(0.1 * width, 0.014) * (1 - weight)
        )
        lip = min(0.19 * edge, bevel)
        # Distance along the wall from the corner, and proud of its backing.
        line = [(-mid, mid), (r - d if weight else 0.007, d)]
        for f in (0.22, 0.47, 0.73) if not b.lod else (0.5,):
            line.append((edge * f, d + weight * noise.uniform(-0.009, 0.012)))
        line.extend([(edge - lip, d), (edge - lip * 0.28, d * 0.72), (edge, 0)])
        row = []
        for k, (u, relief) in enumerate(line):
            if k == 0 and j < len(shared):
                row.append(shared[j])
                continue
            idx = len(b.v[slot])
            row.append(idx)
            if k == 0:
                shared.append(idx)
            level = v if k < 2 else v + noise.uniform(-0.0007, 0.0007)
            b.v[slot].append(wall.pt(*warp(end + sign * u, z + level), -relief))
            b.uv[slot].append(
                [0.5 + sign * (u + mid) / (2 * (width + depth)), level / h]
            )
            b.uvw[slot].append(
                [
                    atlas[0]
                    + across * sign * (u + mid) * min(1, 0.46 / (width + 0.04)),
                    atlas[1] + up * (level - h / 2) * min(1, 0.44 / h),
                ]
            )
        if previous:
            for k in range(len(row) - 1):
                a, c = previous[k : k + 2]
                e, f = row[k : k + 2]
                b.f[slot].extend(((a, c, f)[::sign], (a, f, e)[::sign]))
        previous = row


def facing(
    wall,
    slot,
    bottom,
    top,
    *,
    seed,
    face,
    pitch=0.365,
    span=0.62,
    trim=(),
    corners=None,
):
    """Lay open-backed stones against an existing mortar panel with rectangular holes."""
    builder = wall.b
    if builder.lod >= 3:
        return
    holes = [*wall.holes, *trim]
    def warp(s, level):
        return _warp(wall, s, level, bottom, top, holes)

    layout = Random(seed + face * 419)
    verts, faces = builder.v[slot], builder.f[slot]
    uv, metric = builder.uv[slot], builder.uvw[slot]
    for x, y, z, t in courses(
        wall.length,
        bottom,
        top,
        holes,
        seed=seed,
        face=face,
        pitch=pitch,
        span=span,
    ):
        # Separate streams keep the outlines, tint and depth stable at each LOD.
        rng = Random(layout.getrandbits(48))
        wear = Random(layout.getrandbits(48))
        if corners is not None and (x == 0 or y == wall.length):
            _return(wall, slot, (x, y, z, t), x == 0, seed, corners, warp)
            continue
        # Paired points on either side of each worn corner, plus bowed long edges.
        w, h = y - x, t - z
        depth = rng.uniform(0.014, 0.033)
        radius = min(0.19 * min(w, h), rng.uniform(0.023, 0.063))
        atlas = (rng.randrange(4), rng.randrange(4) * 0.5)
        grain = Random(f"{seed}/{face}/{x}/{z}")
        across = grain.choice((-1, 1)) * min(1, 0.92 / w)
        up = grain.choice((-1, 1)) * min(1, 0.44 / h)
        phase_x = grain.uniform(-0.45, 0.45) * (0.92 - w * abs(across))
        phase_y = grain.uniform(-0.45, 0.45) * (0.44 - h * abs(up))
        outline = []
        for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
            sx, sz = 1 - 2 * a, 1 - 2 * b
            r = radius * rng.uniform(0.42, 1.55)
            u, v = (
                w * a + sx * rng.uniform(0.002, 0.007),
                h * b + sz * rng.uniform(0.002, 0.007),
            )
            pair = [(u, v + sz * r), (u + sx * r, v)]
            outline.extend(pair if a == b else pair[::-1])
            # A displaced shoulder breaks the straight edge of a sawn block.
            mid = rng.uniform(0.39, 0.61)
            bite = min(0.06 * min(w, h), 0.025 * rng.random() ** 3)
            outline.append((w * mid, v + sz * bite) if a == b else (u + sx * bite, h * mid))
        n = len(outline)
        bevel = min(0.16 * min(w, h), radius * 0.93)
        start = len(verts)

        def point(u, v, d):
            s, level = warp(x + u, z + v)
            verts.append(wall.pt(s, level, -d))
            uv.append([u / w, v / h])
            metric.append(
                [
                    atlas[0] + 0.5 + phase_x + (u - w / 2) * across,
                    atlas[1] + 0.25 + phase_y + (v - h / 2) * up,
                ]
            )

        rings = [(0, 0)]
        if builder.lod < 2:
            rings.append((0.30, 0.72))
        rings.append((1, 1))
        # Keep the weathering on the same rays at every level of detail.
        shoulders = [(wear.uniform(0.5, 1.35), wear.uniform(-0.011, 0.009))
                     for _ in outline]
        if not builder.lod:
            rings.append((1, 1))
        for ring, (inset, high) in enumerate(rings):
            for (u, v), (scale, chip) in zip(outline, shoulders):
                inset_x = inset_y = inset * bevel * scale
                if ring == 3:
                    inset_x += (w / 2 - inset_x) * 0.46
                    inset_y += (h / 2 - inset_y) * 0.46
                    chip = wear.uniform(-0.006, 0.016)
                du, dv = (u / w - 0.5) * 2, (v / h - 0.5) * 2
                point(
                    u - inset_x * du,
                    v - inset_y * dv,
                    high * (depth + chip),
                )
        centre = len(verts)
        point(w * 0.5, h * 0.5, depth + rng.uniform(-0.007, 0.011))
        for i in range(n):
            a = start + i
            b = start + (i + 1) % n
            for _ in rings[1:]:
                faces.extend(((a, b, b + n), (a, b + n, a + n)))
                a += n
                b += n
            faces.append((a, b, centre))
