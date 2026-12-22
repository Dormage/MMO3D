"""Titov trg palace finishes in metres, including the separately registered east tower.

The north survey sheets locate the weathered fields, drips, dark coping and
splash zone. The individual plaster losses and grain are synthesised. No
colour, lighting or surface map is projected from the survey images.
"""

import itertools
from functools import lru_cache

import numpy as np
from p3d import textures as tx
from p3d.architecture import profiled
from PIL import Image

from models import square_stonework as detail

NOTES = [
    "N: weathering zones, dark coping and mottled parapets from the square views. Individual lime losses, run lengths, roughness and mineral colour are inferred.",
    "N: surround profiles, relief fields, lamp and joinery dimensions are simplified. No inscription or heraldic design is reconstructed from illegible marks.",
    "Plaster grit, trowel marks, pores and relief depth are visual estimates, not measured profiles.",
    "Unseen returns use plain finishes. Passage timber and stone reflectance are estimates in deep shade.",
]


def _unit(a):
    return np.clip(a, 0, 1)


@lru_cache(maxsize=4)
def _wash(east):
    # A border keeps filtering at the perimeter away from the opposite edge.
    width, height = (10 if east else 27), 23
    density = 72
    nx, ny = width * density, height * density
    x = (np.arange(nx, dtype=np.float32)[None, :] + 0.5) / density - 1
    z = 33 - (np.arange(ny, dtype=np.float32)[:, None] + 0.5) / density
    rng = np.random.default_rng(358 + int(east))

    def noise(s, t=None):
        grid = rng.standard_normal(
            (round(height / (t or s)), round(width / s)), dtype=np.float32
        )
        return np.asarray(
            Image.fromarray(grid).resize((nx, ny), Image.Resampling.BICUBIC)
        )

    def field(c, h, dx, dz):
        return np.exp(-(((x - c) / dx) ** 2 + ((z - h) / dz) ** 2))

    cloud, lime, grit = noise(0.74), noise(0.13), noise(0.034)
    fine = rng.standard_normal((ny, nx), dtype=np.float32)
    runs = noise(0.049, 0.68)
    noise_edge = 0.12 * lime + 0.075 * grit + 0.045 * fine
    ledge = 26.9 if east else np.where(x < 15.8, 23.36, 28.15)
    coping = _unit((z - ledge - 0.12) * 12)
    if east:
        # The upper west side of this tower is significantly more eroded
        # than the bay next to the adjoining house.
        wear = 0.96 * field(6.91, 24.21, 2.1, 2.36) + 0.42 * field(4.3, 25.9, 3.8, 1.36)
        wear += 0.37 * field(3.2, 22, 1.9, 1.2) + 0.27 * coping
        drips = [
            (1.37, 18.3, 2.5),
            (6.94, 18.3, 1.3),
            (2.8, 23, 1),
            (3.86, 21.96, 1.5),
            (5.49, 21.96, 1.55),
            (3.71, 24.28, 1.1),
            (5.85, 24.28, 0.9),
        ]
    else:
        wear = coping * (0.23 + 0.52 * _unit((10 - x) / 8))
        wear += 0.37 * field(2.6, 23.1, 2.75, 1.8) + 0.26 * field(21.3, 23.7, 1.47, 2.4)
        drips = [
            (x0, 14.01, 1.16)
            for c in (6.32, 9.69, 18.11, 21.21)
            for x0 in (c - 0.57, c + 0.57)
        ]
        drips += [
            (c, 15.64, 1.46)
            for x0 in (7.95, 11.42, 16.62, 19.55, 22.8)
            for c in (x0 - 0.45, x0 + 0.45)
        ]
        drips += [
            (6.98, 17.86, 1.96),
            (19.48, 17.86, 1.75),
            (20, 24.27, 1.92),
            (20.67, 24.27, 1.82),
        ]
    wear = _unit(wear * (1 + 0.18 * cloud) + noise_edge * 0.46)
    scab = _unit((wear + noise_edge * 1.6 - 0.84) * 4)
    chips = _unit((grit * 0.44 + lime * 0.25 + fine * 0.21 - 0.45) * 4) * scab
    # Short mineral streaks below exposed ledges. Keep sun and cast shadows out of the paint.
    deposit = np.zeros_like(lime)
    for c, h, length in drips:
        i, j = np.searchsorted(x[0], (c - 0.34, c + 0.34))
        d = (h - z) / length
        width_m = 0.028 + 0.074 * _unit(d)
        deposit[:, i:j] += (
            np.exp(-(((x[:, i:j] - c) / width_m) ** 2)) * _unit(1 - d) * _unit(d * 24)
        )
    deposit *= _unit(0.71 + 0.42 * runs + 0.18 * lime)
    below = _unit((ledge - z) * 25) * np.exp(-np.maximum(ledge - z, 0) * 3.1)
    splash = _unit((12.75 - z + 0.11 * cloud + 0.05 * lime + 0.035 * grit) / 0.69)
    streak = _unit(0.45 + 0.22 * runs + 0.08 * lime)
    tint = 1 + 0.016 * cloud + 0.015 * lime + 0.018 * grit + 0.015 * fine
    tint -= 0.09 * coping + 0.14 * wear + 0.085 * scab - 0.125 * chips + 0.14 * deposit
    tint -= 0.17 * below * streak + 0.24 * splash + 0.08 * wear * streak
    albedo = tint[:, :, None] * np.array([207, 194, 172], dtype=np.float32)
    albedo += (splash + wear)[:, :, None] * np.array([-7, -3, 2], dtype=np.float32)
    # Lime losses above the loggia, pale islands on the parapet and
    # a diffuse band of old runoff. Use the same height datum on both parcels.
    exposed = _unit(wear * 1.3 + 0.24 * coping)
    bleached = _unit((0.46 * lime + 0.28 * grit + 0.25 * cloud - 0.60) * 4) * exposed
    albedo += bleached[:, :, None] * np.array([30, 31, 32], dtype=np.float32)
    albedo -= (exposed * _unit(0.3 + 0.23 * runs + 0.25 * cloud))[:, :, None] * [
        17,
        12,
        6,
    ]
    height_field = (
        0.09 * cloud
        + 0.067 * lime
        + 0.063 * grit
        + 0.046 * fine
        - 0.48 * scab
        - 0.13 * splash
    )
    tex = tx._img(albedo, relief=0.009, height=height_field)
    tex.info["roughness_map"] = np.clip(
        0.83 + 0.10 * wear + 0.04 * grit + 0.035 * runs + 0.06 * chips, 0.66, 0.99
    )
    return tex, (width, height)


def _mineral(rgb, n, seed, relief):
    grain = tx._periodic_noise(n, 0.75, seed)
    body = tx._periodic_noise(n, 1.53, seed + 1)
    vein = np.exp(-np.abs(body + 0.19 * grain + 0.5) * 14)
    pores = _unit((-grain - 1.76) * 2)
    tone = 1 + 0.042 * body + 0.019 * grain - 0.048 * vein - 0.105 * pores
    return tx._img(
        tone[..., None] * rgb,
        relief=relief,
        height=0.15 * body + 0.12 * grain - 0.66 * pores - 0.15 * vein,
    )


def _oak(rgb, seed):
    n = 384
    y, x = np.mgrid[:n, :n] / n
    fibres = tx._periodic_noise(n, 1.43, seed)
    line = np.sin(
        2
        * np.pi
        * (
            x * 85
            + 0.66 * np.sin(x * 20 * np.pi)
            + 0.18 * np.sin(y * 4 * np.pi)
            + 0.26 * fibres
        )
    )
    bands = np.sin(2 * np.pi * (x * 17 + 0.13 * fibres))
    tone = (
        1
        + 0.09 * fibres
        + 0.066 * line
        + 0.09 * bands
        + 0.03 * tx._periodic_noise(n, 0.65, seed + 1)
    )
    return tx._img(tone[..., None] * rgb, relief=0.0012, height=line + 0.38 * bands)


def _front(b, east):
    # Split just the wall facing the square. Back faces and reveals keep their
    # original metric UVs. No overlays crossing the portal, arches or glazing.
    vertices = np.asarray(b.v["stone"])
    f = np.asarray(b.f["stone"])
    local = b.frame.to_frame(vertices)
    front = local[f, 1] - (0 if east else 22.16)
    a, c, d = vertices[f].transpose(1, 0, 2)
    normals = np.cross(c - a, d - a)
    take = (normals[:, :2] @ b.frame.v) > 0.9999 * np.linalg.norm(normals, axis=1)
    take &= (np.abs(front) < 0.16).all(axis=1)
    if not take.any():
        raise ValueError("Palace survey plane changed")
    tex, box = _wash(east)
    if b.lod in (1, 2):
        # Keep the same patches in both views, including the small paint losses.
        size = tuple(i // 2 for i in tex.size)
        low = tex.resize(size, Image.Resampling.LANCZOS)
        low.info["height"] = np.asarray(
            Image.fromarray(tex.info["height"].astype(np.float32)).resize(
                size, Image.Resampling.BOX
            )
        )
        low.info["relief"] = tex.info["relief"]
        low.info["roughness_map"] = np.asarray(
            Image.fromarray(tex.info["roughness_map"]).resize(
                size, Image.Resampling.BOX
            )
        )
        tex = low
    slot = "north_limewash"
    b.material(
        slot,
        (207, 194, 172),
        texture=tex,
        tile=box,
        rough=0.89,
        sem=("plaster", "base", "concrete"),
    )
    b.finish(
        slot,
        "plaster.painted",
        "facade",
        finish="limewash",
        condition="weathered",
        variant="east_tower" if east else "titov_trg",
        evidence="observed",
    )
    for mask, mat in [(take, slot), (~take, "stone")]:
        ids, inv = np.unique(f[mask].ravel(), return_inverse=True)
        b.f[mat] = list(map(tuple, inv.reshape(-1, 3)))
        b.v[mat] = vertices[ids].tolist()
        b.uv[mat] = np.asarray(b.uv["stone"])[ids].tolist()
        if mat == slot:
            b.uvw[mat] = (local[ids][:, [0, 2]] + [1, -10]).tolist()
        else:
            b.uvw[mat] = np.asarray(b.uvw["stone"])[ids].tolist()


# Hand-applied lime render, estimated from the photographs. Roughness controls
# specular spread. The grain tile controls physical scale and peak-to-valley depth.
PLASTER_ROUGHNESS = 0.91
PLASTER_TILE_M = 1.60
PLASTER_DEPTH_M = 0.006


@lru_cache(maxsize=3)
def _plaster_normal(lod, tile_m, depth_m):
    """Seamless fine sand, open pores and broader irregular trowel marks."""
    from scipy.ndimage import gaussian_filter

    n = 1024
    rng = np.random.default_rng(9521)

    def grain(x_mm, y_mm):
        noise = rng.standard_normal((n, n), dtype=np.float32)
        smooth = gaussian_filter(
            noise, np.array([y_mm, x_mm]) * n / (1000 * tile_m), mode="wrap"
        )
        return smooth / smooth.std()

    sweep = grain(32, 12)
    plaster = grain(7, 6)
    grit = grain(1.05, 1.05)
    voids = _unit((grain(1.7, 1.7) - 1.48) * 1.48)
    h = 0.46 * sweep + 0.33 * plaster + 0.21 * grit - 0.64 * voids
    h = np.clip(h, -2, 2)
    if lod:
        factor = 2**lod
        h = h.reshape(n // factor, factor, n // factor, factor).mean(axis=(1, 3))
    # glTF tangent-space normal map, positive V towards the top of the image.
    step = tile_m / h.shape[0]
    h *= depth_m / 4
    sx = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) / (2 * step)
    sy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * step)
    v = np.dstack((sx, sy, np.ones_like(h)))
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return tx._img((1 + v) * 127.5, jpeg=False)


def _plaster(b):
    if b.lod == 3:
        return
    normal = _plaster_normal(b.lod, PLASTER_TILE_M, PLASTER_DEPTH_M)
    for slot in ("stone", "north_limewash", "arcade_lime", "arcade_shade", "rear"):
        if slot in b.materials and b.f.get(slot):
            b.materials[slot]["rough"] = PLASTER_ROUGHNESS
            b.detail_normal(slot, normal, PLASTER_TILE_M, PLASTER_DEPTH_M)


def finishes(b, east=False):
    n = (512, 320, 192, 128)[b.lod]
    for name, color, component, finish, seed in [
        ("stone_trim", (216, 212, 202), "surround", "cut", 821),
        ("relief", (184, 176, 161), "relief", "carved", 73),
        ("arcade_stone", (180, 171, 150), "column", "honed", 50),
    ]:
        if name in b.materials:
            b.materials[name].update(
                rgb=color, texture=_mineral(color, n, seed, 0.004), rough=0.76
            )
            b.finish(
                name,
                "stone.limestone",
                component,
                finish=finish,
                condition="aged",
                evidence="inferred",
            )
    b.materials["stone"].update(
        texture=tx.grain((207, 194, 172), n, low=0.038, fine=0.018, seed=953),
        sem={"surface": "plaster", "role": "base", "phys": "concrete"},
    )
    b.materials["bronze"].update(
        rgb=(76, 68, 53),
        rough=0.49,
        metal=0.72,
        texture=tx.grain((76, 68, 53), n, 0.12, 0.038, 375),
    )
    b.finish(
        "bronze",
        "metal.bronze",
        "metalwork",
        condition="patinated",
        evidence="inferred",
    )
    for slot, key, component in [
        ("arcade_boards", "wood.boards", "ceiling"),
        ("arcade_oak", "wood.oak", "beam"),
        ("arcade_paving", "paving.stone", "passage"),
        ("arcade_setts", "paving.stone", "passage"),
        ("arcade_curb", "stone.limestone", "curb"),
        ("arcade_lime", "plaster.painted", "passage"),
        ("grille", "metal.iron", "grille"),
    ]:
        if slot in b.materials:
            b.finish(slot, key, component, evidence="inferred")
    b.finish("iron", "metal.iron", "lantern", finish="painted", evidence="inferred")
    b.finish(
        "lantern_glass",
        "glass.window",
        "lantern",
        finish="frosted",
        evidence="inferred",
    )
    if b.lod <= 2:
        _front(b, east)
    _plaster(b)
    if b.lod > 2:
        return
    detail.materials(b)
    for name, color, key, component in [
        ("patina", (158, 149, 128), "stone.limestone", "relief"),
        ("chalk", (217, 210, 194), "stone.limestone", "carving"),
        ("shadow_stone", (132, 124, 109), "stone.limestone", "recess"),
        ("capstone", (101, 94, 81), "stone.limestone", "coping"),
    ]:
        b.material(
            name,
            color,
            texture=_mineral(color, n, 5 + len(name), 0.004),
            tile=(1.3, 1.3),
            rough=0.82,
            sem=("stone_ashlar", "object", "stone"),
        )
        b.finish(name, key, component, condition="weathered", evidence="inferred")
    b.finish(
        "ironwork",
        "metal.iron",
        "railing",
        finish="painted",
        condition="aged",
        evidence="inferred",
    )
    if east:
        b.material(
            "glass",
            (72, 77, 60),
            rough=0.16,
            texture=tx.grain((72, 77, 60), 256, 0.07, 0.01, 73),
            sem=("glass", "object", "glass"),
        )
        b.finish("glass", "glass.leaded", "lancet", evidence="observed")
    else:
        b.material(
            "frame",
            (73, 46, 31),
            rough=0.47,
            texture=_oak((73, 46, 31), 16),
            tile=(0.74, 2.1),
            sem=("other", "object", "wood"),
        )
        b.material(
            "panel_oak",
            (63, 39, 26),
            rough=0.52,
            texture=_oak((63, 39, 26), 61),
            tile=(1.16, 2.2),
            sem=("door", "object", "wood"),
        )
        b.finish(
            "panel_oak",
            "wood.oak",
            "entrance",
            finish="stained",
            condition="aged",
            evidence="inferred",
        )
        b.material(
            "sash_glass",
            (94, 113, 127),
            rough=0.12,
            metal=0,
            texture=tx.grain((94, 113, 127), 256, 0.074, 0.009, 33),
            tile=(1.26, 1.85),
            sem=("glass", "object", "glass"),
        )
        b.finish(
            "sash_glass",
            "glass.window",
            "window",
            finish="reflective",
            evidence="inferred",
        )


def _band(w, mat, path, thickness, front, back=None):
    """Continuous raised strips, following the profile in wall coordinates."""
    for (a, z), (c, h) in itertools.pairwise(path):
        p, q, r, s = [
            w.pt(x, y, -front)
            for x, y in [(a, z), (c, h), (c, h + thickness), (a, z + thickness)]
        ]
        w.b.poly3_out(mat, [p, q, r, s], w.n)
        if back is not None:
            v = (front - back) * w.n
            up = (z - h) * w.d + np.array([0, 0, c - a])
            w.b.poly3_out(mat, [s, r, r - v, s - v], up)
            w.b.poly3_out(mat, [q, p, p - v, q - v], -up)


def coping(w, path):
    _band(w, "capstone", path, 0.064, 0.027, 0.0)


def _portal(w, x, r, spring):
    for k in (-1, 1):
        cx = x + k * (r + 0.145)
        profiled(
            w,
            "chalk",
            cx - 0.07,
            cx + 0.07,
            12.20,
            spring - 0.085,
            -0.136,
            -0.041,
            0.016,
            "LR",
        )
        profiled(
            w,
            "stone_trim",
            cx - 0.122,
            cx + 0.122,
            spring - 0.085,
            spring + 0.014,
            -0.175,
            -0.012,
            0.013,
            "LRtu",
        )
        profiled(
            w,
            "patina",
            cx - 0.12,
            cx + 0.12,
            12.17,
            12.49,
            -0.166,
            -0.014,
            0.016,
            "LRt",
        )
    # Two concentric carved bands over the oak doors.
    for ri, ro, depth in [(r + 0.018, r + 0.094, 0.139), (r + 0.111, r + 0.20, 0.101)]:

        def curve(radius, depth=depth):
            return [
                w.pt(x + radius * np.cos(t), spring + radius * np.sin(t), -depth)
                for t in np.linspace(0, np.pi, 37)
            ]

        low, high = curve(ri), curve(ro)
        for a, b, c, d in zip(low, low[1:], high, high[1:]):
            w.b.poly3_out("chalk", [a, b, d, c], w.n)
            v = (depth - 0.061) * w.n
            radial = (a + b) * 0.5 - w.pt(x, spring, -depth)
            w.b.poly3_out("chalk", [c, d, d - v, c - v], radial)
            w.b.poly3_out("chalk", [b, a, a - v, b - v], -radial)
    # Radial iron fanlight above the transom.
    for t in np.linspace(0.21, np.pi - 0.21, 9):
        along = np.array([np.cos(t), np.sin(t)])
        across = np.array([-along[1], along[0]]) * 0.012
        shape = [
            np.array([x, spring]) + along * y + across * k
            for y, k in [(0.105, -1), (r - 0.018, -1), (r - 0.018, 1), (0.105, 1)]
        ]
        detail.relief(w, "ironwork", shape, -0.116, -0.143)
    detail.bead(w, x, spring + 0.041, -0.095, 0.115, 0.077, "bronze", 16)


def joinery(w, x, r, b, z, curve, door, poly):
    # Keep the transmitting outer pane for close renders only.
    B = w.b
    if "render_pane" not in B.materials:
        B.material(
            "render_pane", (244, 249, 250), rough=0.07, sem=("glass", "object", "glass")
        )
        B.finish(
            "render_pane", "glass.clear", "glazing", finish="clear", evidence="inferred"
        )
    start = z if door else b
    outline = [(x - r, start), (x + r, start), *curve[::-1][:-1]] if not door else curve
    if B.lod < 2:
        poly(B, "render_pane", [w.pt(s, y, 0.209) for s, y in outline], w.n)
    profiled(w, "frame", x - r, x + r, z - 0.09, z + 0.006, 0.087, 0.17, 0.007, "tu")
    if not door:
        profiled(
            w, "frame", x - 0.028, x + 0.028, b, z - 0.09, 0.112, 0.187, 0.005, "LR"
        )
        for side in (-1, 1):
            c = x + side * (r - 0.024)
            profiled(
                w,
                "frame",
                c - 0.024,
                c + 0.024,
                b,
                z - 0.09,
                0.122,
                0.18,
                0.004,
                "R" if side < 0 else "L",
            )
            left, right = sorted((x + side * 0.028, x + side * (r - 0.048)))
            for h in np.arange(b + 0.6, z - 0.15, 0.68):
                profiled(
                    w, "frame", left, right, h, h + 0.035, 0.12, 0.166, 0.003, "tu"
                )
        return
    if r > 1:
        _portal(w, x, r, z)
    for k in (-1, 1):
        c = x + k * r * 0.5
        a, e = c - r * 0.5 + 0.007, c + r * 0.5 - 0.007
        profiled(w, "panel_oak", a, e, b, z - 0.095, 0.142, 0.197, 0.009, "LR")
        levels = np.array([0, 0.27, 0.68, 1]) * (z - 0.1 - b) + b
        for y, t in itertools.pairwise(levels):
            profiled(
                w,
                "frame",
                a + 0.092,
                e - 0.092,
                y + 0.082,
                t - 0.082,
                0.097,
                0.149,
                0.019,
                "LRtu",
            )
            profiled(
                w,
                "panel_oak",
                a + 0.144,
                e - 0.144,
                y + 0.135,
                t - 0.135,
                0.076,
                0.106,
                0.017,
                "LRtu",
            )
        detail.bead(w, x + k * 0.061, b + 1.23, -0.064, 0.038, 0.045, "bronze")


def _sconce(w, x):
    w.box("iron", x - 0.024, x + 0.024, 15.54, 15.59, -0.34, 0, "fLRtu")
    w.box("iron", x - 0.017, x + 0.017, 15.43, 15.54, -0.307, -0.27, "fbLR")
    w.box("iron", x - 0.146, x + 0.146, 15.38, 15.43, -0.424, -0.154)
    w.box("lantern_glass", x - 0.099, x + 0.099, 15.12, 15.38, -0.388, -0.19, "fbLR")
    for s in (x - 0.101, x + 0.101):
        for d in (-0.39, -0.188):
            w.box(
                "iron", s - 0.012, s + 0.012, 15.12, 15.38, d - 0.012, d + 0.012, "fbLR"
            )
    w.box("iron", x - 0.12, x + 0.12, 15.075, 15.12, -0.409, -0.169)


def plaque(w, x, z, r, base):
    # Recessed field and stepped outline without guessing worn heraldry.
    for scale, depth, mat in [
        (1, 0.044, "patina"),
        (0.865, 0.071, "chalk"),
        (0.695, 0.093, "relief"),
    ]:
        pts = [
            (x + a * r * scale, z + b * r * scale)
            for a, b in [
                (-0.82, 0.74),
                (0, 0.64),
                (0.82, 0.74),
                (0.74, -0.27),
                (0.51, -0.66),
                (0, -0.96),
                (-0.51, -0.66),
                (-0.74, -0.27),
            ]
        ]
        detail.relief(w, mat, pts, base + depth, base + depth - 0.061)


def tablets(w, east=False):
    """Shallow inset fields and worn borders. Leave unreadable lettering blank."""
    if east:
        for x, z, width, height in (
            (2.305, 24.015, 1.13, 2.03),
            (4.65, 22.95, 1.7, 1.98),
            (4.785, 24.9, 2.19, 1.24),
        ):
            for sign in (-1, 1):
                u = x + sign * (width / 2 - 0.039)
                profiled(
                    w,
                    "stone_trim",
                    u - 0.031,
                    u + 0.031,
                    z - height / 2 + 0.065,
                    z + height / 2 - 0.06,
                    -0.091,
                    -0.019,
                    0.008,
                    "LRtu",
                )
            profiled(
                w,
                "patina",
                x - width / 2,
                x + width / 2,
                z - height / 2 + 0.018,
                z - height / 2 + 0.06,
                -0.105,
                -0.027,
                0.007,
                "LRtu",
            )
            if z < 24.5:
                for sign in (-1, 1):
                    for j in range(4):
                        detail.bead(
                            w,
                            x + sign * width * (0.36 - 0.018 * j),
                            z + 0.34 - j * 0.21,
                            0.157,
                            0.075,
                            0.09,
                            "stone_trim",
                        )
            else:
                plaque(w, x, z, 0.39, 0.043)
        return
    for x, z, width, height in (
        (4.63, 22.47, 1.65, 0.50),
        (8.07, 21.58, 0.94, 0.24),
        (9.53, 21.58, 0.94, 0.24),
        (11.93, 21.58, 0.94, 0.24),
        (13.40, 21.58, 0.94, 0.24),
        (14.85, 21.58, 0.94, 0.24),
        (17.22, 21.58, 0.94, 0.24),
        (18.67, 21.58, 0.94, 0.24),
        (18.35, 25.9, 0.76, 0.9),
        (22.91, 24.86, 0.68, 1.15),
    ):
        profiled(
            w,
            "relief",
            x - width / 2,
            x + width / 2,
            z - height / 2,
            z + height / 2,
            -0.028,
            -0.004,
            0.009,
            "LRtu",
        )
    # Roundel and small shield between the niches, above the loggia rail.
    detail.bead(w, 5.02, 20.23, 0.052, 0.39, 0.39, "relief", 24)
    detail.bead(w, 5.02, 20.23, 0.076, 0.326, 0.326, "stone_trim", 24)
    plaque(w, 5.02, 20.23, 0.241, 0.077)
    plaque(w, 5.02, 21.28, 0.34, 0.008)


def piers(w):
    """Engaged limestone posts and stepped springers on the square-facing arch."""
    for x in (-0.072, 4.19):
        # The stair core projects past the arch on the left.
        extra = 0.32 if x < 0 else 0
        for lo, hi, r, d, mat in [
            (11.89, 12.27, 0.221, 0.28, "relief"),
            (12.27, 12.38, 0.202, 0.24, "stone_trim"),
            (12.38, 12.45, 0.177, 0.218, "chalk"),
            (12.45, 14.74, 0.141, 0.182, "stone_trim"),
            (14.74, 14.82, 0.169, 0.207, "relief"),
            (14.82, 14.95, 0.208, 0.252, "stone_trim"),
            (14.95, 15.08, 0.258, 0.304, "chalk"),
        ]:
            profiled(w, mat, x - r, x + r, lo, hi, -d - extra, 0.012, 0.017, "LR")
        for z, r in ((12.39, 0.218), (14.81, 0.192), (15.08, 0.287)):
            profiled(
                w,
                "stone_trim",
                x - r,
                x + r,
                z,
                z + 0.034,
                -r - 0.083 - extra,
                -0.036,
                0.006,
                "LRtu",
            )


def central(w):
    tablets(w)
    for x in (7.95, 11.42, 16.62, 19.55, 22.8):
        _sconce(w, x)
        for h in (15.83, 17.26):
            profiled(
                w,
                "stone_trim",
                x - 0.44,
                x + 0.44,
                h,
                h + 0.059,
                -0.103,
                -0.042,
                0.009,
                "LRtu",
            )
        for s in (x - 0.388, x + 0.388):
            profiled(
                w,
                "stone_trim",
                s - 0.025,
                s + 0.025,
                15.90,
                17.25,
                -0.097,
                -0.037,
                0.006,
                "LR",
            )
        if x in (11.42, 16.62):
            plaque(w, x, 16.56, 0.228, 0.062)
            profiled(
                w,
                "stone_trim",
                x - 0.35,
                x + 0.35,
                16.85,
                16.89,
                -0.097,
                -0.037,
                0.003,
                "tu",
            )
        elif x == 22.8:
            profiled(
                w,
                "patina",
                x - 0.31,
                x + 0.31,
                16.04,
                17.1,
                -0.068,
                -0.024,
                0.012,
                "LRtu",
            )
    # Low stone seats flanking the main door on the north elevation.
    for a, c in [(5.17, 11.67), (21.89, 24.93)]:
        w.box("stone_trim", a, c, 11.88, 12.72, -0.38, 0, "fLR")
        profiled(
            w, "capstone", a - 0.035, c + 0.035, 12.72, 12.818, -0.465, 0, 0.013, "LRtu"
        )
    for x, z in [(3.66, 20.23), (6.38, 20.23), (20.32, 20.23)]:
        profiled(
            w,
            "relief",
            x - 0.50,
            x + 0.50,
            z - 0.61,
            z + 0.67,
            -0.037,
            -0.003,
            0.015,
            "LRtu",
        )
        for a in (x - 0.475, x + 0.475):
            profiled(
                w,
                "stone_trim",
                a - 0.038,
                a + 0.038,
                z - 0.58,
                z + 0.64,
                -0.077,
                -0.029,
                0.005,
                "LRtu",
            )
        profiled(
            w,
            "stone_trim",
            x - 0.515,
            x + 0.515,
            z - 0.64,
            z - 0.584,
            -0.10,
            0,
            0.006,
            "LRtu",
        )
    for x, z in [
        (1.2, 24.5),
        (17.65, 24.6),
        (21.72, 25.4),
        (21.2, 17.15),
        (22.55, 19.4),
    ]:
        if x in (1.2, 21.72, 21.2):
            plaque(w, x, z, 0.374, 0.14)
            for k in (-1, 1):
                for i in range(3):
                    detail.bead(
                        w,
                        x + k * (0.35 - 0.029 * i),
                        z + 0.21 - i * 0.22,
                        0.215 + 0.014 * i,
                        0.094,
                        0.108,
                        "stone_trim",
                    )
            detail.bead(w, x, z + 0.42, 0.21, 0.17, 0.082, "chalk")
        elif x == 17.65:
            plaque(w, x, z, 0.401, 0.14)
    for x in [3.66, 6.38, 20.32]:
        profiled(
            w,
            "stone_trim",
            x - 0.624,
            x + 0.624,
            20.91,
            21.007,
            -0.36,
            0,
            0.017,
            "LRtu",
        )
    _band(w, "capstone", [(0, 23.36), (15.8, 23.36)], 0.055, 0.23, 0.21)
    _band(w, "capstone", [(15.8, 28.15), (25, 28.15)], 0.055, 0.23, 0.21)
    coping(w, [(23.55, 31.13), (24.24, 32.19), (24.94, 31.13)])


def swallowtail(w, left, right, base, notch, top, front, back):
    """Curved stone coping above each limewashed merlon on the square."""
    # The shoulders curve inwards towards the notch on both tower fronts.
    centre = (left + right) / 2
    steps = (12, 8, 6)[w.b.lod]
    path = []
    for f in np.linspace(-1, 1, steps + 1):
        h = abs(f)
        path.append(
            (
                centre + f * (right - left) / 2,
                notch + (top - notch) * (1.55 * h - 0.55 * h * h),
            )
        )
    for (x, z), (y, t) in itertools.pairwise(path):
        for d, n in ((front, w.n), (back, -w.n)):
            w.b.poly3_out(
                "stone",
                [w.pt(x, base, d), w.pt(y, base, d), w.pt(y, t, d), w.pt(x, z, d)],
                n,
            )
        normal = np.array([0.0, 0.0, y - x]) - (t - z) * w.d
        w.b.poly3_out(
            "capstone",
            [
                w.pt(x, z + 0.061, front - 0.025),
                w.pt(y, t + 0.061, front - 0.025),
                w.pt(y, t + 0.061, back),
                w.pt(x, z + 0.061, back),
            ],
            normal,
        )
    for x, side in ((left, -1), (right, 1)):
        w.side("stone", x, front, back, base, top, face=side)
        w.side("capstone", x, front - 0.025, back, top, top + 0.061, face=side)
    _band(w, "capstone", path, 0.061, 0.025 - front)
    for (x, z), (y, t) in itertools.pairwise(path):
        w.b.poly3_out(
            "capstone",
            [
                w.pt(x, z, back),
                w.pt(y, t, back),
                w.pt(y, t + 0.061, back),
                w.pt(x, z + 0.061, back),
            ],
            -w.n,
        )
