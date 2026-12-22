"""Final weathering pass for exposed building stone. All geometry is in metres."""

from collections import defaultdict
from zlib import crc32

import cv2
import numpy as np

from . import finishes, textures
from .stone_texture import limestone_grain, surface as _surface

NOTE = (
    "Stone pores, chipped edges and bevel depths are inferred from the "
    "campanile treatment. The measured outlines and openings are retained."
)


def _dress(spec, slot, lod, *, fine=False):
    """Combine the existing courses and staining with the tower's limestone."""
    original = spec.get("texture")
    x_tile, y_tile = spec["tile"]
    n = (1024, 512, 256)[lod]
    if max(x_tile, y_tile) <= 1.55:
        n = n * 3 // 4
    if original is not None:
        n = max(n, original.width, original.height)

    def resize(image):
        return cv2.resize(
            np.asarray(image, np.float32),
            (n, n),
            interpolation=cv2.INTER_AREA if image.shape[0] > n else cv2.INTER_LINEAR,
        )

    # A stable phase per finish lets the two halves of the palace match.
    seed = crc32(slot.encode())
    offset = (seed % 1024, (seed >> 10) % 1024)

    def grain(a):
        a = np.roll(a, offset, axis=(0, 1))
        if max(x_tile, y_tile) >= 3.5:
            a = np.tile(a, (2 if y_tile >= 3.5 else 1, 2 if x_tile >= 3.5 else 1))
        return resize(a)

    if fine:
        tint, height = limestone_grain()
        tone, depth = grain(tint), grain(height)
        scale = 1
    else:
        rgb, relief = _surface("stone_white", (160, 160, 160), 2.0)
        tone = grain(rgb[:, :, 0]) / 160
        scale = 0.6 if slot in ("chalk", "relief", "stone_carved") else 0.88
        depth = grain(relief) * (scale * 0.001)
    base = np.array(spec["rgb"], np.float32)
    if original is not None:
        base = resize(np.asarray(original))
        info = original.info
        if "height" in info:
            amplitude = info["relief"]
            if fine and amplitude <= 0.0025:
                # The builder's generic grain already has its own noise relief.
                amplitude *= 0.2
            depth += resize(info["height"]) * amplitude
    color = base * (1 + scale * (tone - 1))[:, :, None]
    spec.update(
        texture=textures._img(color, height=depth, relief=float(np.ptp(depth))),
        rough=0.76 if fine else max(0.89, spec["rough"]),
    )
    if fine:
        spec["texture"].info["cavity_strength"] = 0.18 if np.ptp(depth) < 0.003 else 0.55


def _pairs(tri, lod):
    """Match two oppositely wound faces at a convex corner in the same stone."""
    delta = np.roll(tri, -1, axis=1) - tri
    length = np.linalg.norm(delta, axis=2)
    normal = np.cross(delta[:, 0], delta[:, 1])
    area2 = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(area2[:, None], 1e-14)
    perimeter = np.maximum(length.sum(axis=1), 1e-14)
    radius = area2 / perimeter
    weights = np.roll(length, -1, axis=1) / perimeter[:, None]
    centre = np.einsum("ij,ijk->ik", weights, tri)
    # Never join across an opening, a panel tessellation or a three-way seam.
    index = defaultdict(list)
    keys = np.round(tri, 6).tolist()
    minimum = (0.105, 0.38, 0.86)[lod]
    for i, j in zip(*np.where(length >= minimum)):
        p, q = tuple(keys[i][j]), tuple(keys[i][(j + 1) % 3])
        index[min(p, q), max(p, q)].append((i, j, p < q))
    pairs = []
    for group in index.values():
        if len(group) != 2:
            continue
        (a, i, first), (b, j, second) = group
        if first == second or min(radius[a], radius[b]) < 0.006:
            continue
        if not -0.46 < normal[a] @ normal[b] < 0.57:
            continue
        if (centre[b] - tri[a, i]) @ normal[a] >= -0.003:
            continue
        if (centre[a] - tri[b, j]) @ normal[b] >= -0.003:
            continue
        pairs.append((a, i, b, j))
    return pairs, weights, centre, radius


def _bevel(builder, slot, *, street_top=None):
    """Cut matched strips from the original triangles, then bridge their lips.

    The incenter divides a triangle into three regions, one per edge. Each cut
    stays in its own region even on a narrow sill. Tapering to the original
    endpoints keeps adjacent unmodified surfaces closed at the joints.
    """
    lod = builder.lod
    faces = np.array(builder.f[slot])
    tri = np.asarray(builder.v[slot])[faces]
    pairs, weights, centre, radius = _pairs(tri, lod)
    if not pairs:
        return 0
    uv = np.asarray(builder.uvw[slot])[faces]
    fit = np.asarray(builder.uv[slot])[faces]
    vertices = builder.v[slot]
    cuts = {}
    strips = []
    spec = builder.materials[slot]
    height = spec["texture"].info["height"]
    x_tile, y_tile = spec["tile"]
    if street_top is None:
        street_top = tri[:, :, 2].min() + 6.0
    for a, i, b, j in pairs:
        p, q = tri[a, i], tri[a, (i + 1) % 3]
        length = np.linalg.norm(q - p)
        street = min(p[2], q[2]) < street_top
        pitch = (0.115 if street else 0.55, 1.2, 2.8)[lod]
        count = min(16, max(2, round(length / pitch)))
        t = np.linspace(0.14, 0.86, count)[:, None]
        axis = (q - p) / length
        edge = p + t * (q - p)
        coords = uv[a, i] + t * (uv[a, (i + 1) % 3] - uv[a, i])
        col, row = (
            np.floor(coords * [height.shape[1] / x_tile, -height.shape[0] / y_tile])
            .astype(int)
            .T
        )
        wear = np.clip(
            1 + 2.3 * (0.55 - height[row % len(height), col % height.shape[1]]),
            0.52,
            1.58,
        )
        width = min(0.013, 0.065 * length, 0.39 * min(radius[a], radius[b]))
        sides = []
        for face, corner, sign in ((a, i, 1), (b, j, -1)):
            # Restrict the inset with the two angle bisectors at the ends.
            along = np.clip((centre[face] - p) @ axis / length, 1e-6, 1 - 1e-6)
            limit = np.minimum(t / along, (1 - t) / (1 - along))
            factor = np.minimum(width * wear[:, None] / radius[face], 0.84 * limit)
            # A large chip on a very thin return can fold the fan back on
            # itself. Bound the slope so rays from the incenter stay ordered.
            step = 0.30 * t
            factor = np.minimum.accumulate(factor - step) + step
            factor = np.minimum.accumulate((factor + step)[::-1])[::-1] - step
            w = factor * weights[face]
            start = corner if sign == 1 else (corner + 1) % 3
            w[:, start] += (1 - t - factor * (1 - along)).ravel()
            w[:, (start + sign) % 3] += (t - factor * along).ravel()
            path = w @ tri[face]
            offset = len(vertices)
            vertices.extend(path.tolist())
            builder.uvw[slot].extend((w @ uv[face]).tolist())
            builder.uv[slot].extend((w @ fit[face]).tolist())
            cuts[face, corner] = list(range(offset, offset + count))[::sign]
            sides.append(path)

        layers = [sides[0]]
        if street and lod == 0:
            layers.append(0.27 * (sides[0] + sides[1]) + 0.46 * edge)
        layers.append(sides[1])
        for x, y in zip(layers, layers[1:]):
            # Independent vertices keep a crisp lighting transition at each lip.
            strips.append([p, y[0], x[0]])
            for k in range(1, count):
                strips.append([x[k - 1], y[k - 1], y[k], x[k]])
            strips.append([x[-1], y[-1], q])

    affected = {f for f, _ in cuts}
    updated = [tuple(f) for i, f in enumerate(faces) if i not in affected]
    for face in sorted(affected):
        start = len(vertices)
        vertices.append(centre[face].tolist())
        builder.uvw[slot].append((weights[face] @ uv[face]).tolist())
        builder.uv[slot].append((weights[face] @ fit[face]).tolist())
        for j in range(3):
            run = [faces[face, j], *cuts.get((face, j), ()), faces[face, (j + 1) % 3]]
            updated.extend((start, u, v) for u, v in zip(run, run[1:]))
    builder.f[slot] = updated
    for polygon in strips:
        builder.poly3(slot, polygon)
    return len(pairs)


STONE_KEYS = {
    "stone",
    "stone_wall",
    "stone_ashlar",
    "stone.limestone",
    "stone.sandstone",
    "stone.masonry",
    "stone.cut",
    "stone.ashlar",
    "stone.dressed",
    "stone.rubble",
}


def fine_limestone(tag):
    """Legacy cut-stone slots often omit finish or describe wear instead."""
    if tag["key"] not in {"stone.limestone", "stone.cut", "stone.dressed"}:
        return False
    description = " ".join(tag.get(k) or "" for k in ("finish", "component"))
    words = description.lower().replace("-", " ").replace("_", " ").split()
    rough = {"rough", "rusticated", "rubble", "split", "rockface", "rockfaced"}
    return rough.isdisjoint(words)


def eligible(spec):
    """Leave mapped carvings, translucent surfaces and bespoke normals alone."""
    tex = spec.get("texture")
    x, y = spec.get("tile", (1, 1))
    return (
        spec.get("uv") == "tile"
        and min(x, y) > 0
        and not spec.get("detail_normal")
        and spec.get("alpha", 1) == 1
        and not spec.get("metal")
        and (tex is None or tex.mode == "RGB")
    )


def apply_slots(builder, slots, *, fine_slots=(), street_top=None):
    """Apply once per generated mesh, even in a recipe with its own finalizer."""
    if hasattr(builder, "stone_report"):
        return builder.stone_report
    stats = {}
    if builder.lod < 3:
        for slot in slots:
            if not builder.f.get(slot) or not eligible(builder.materials.get(slot, {})):
                continue
            spec = builder.materials[slot]
            original = spec.get("texture")
            # Retain the same edge silhouette when the face finish changes.
            _dress(spec, slot, builder.lod)
            stats[slot] = _bevel(builder, slot, street_top=street_top)
            if slot in fine_slots:
                spec["texture"] = original
                _dress(spec, slot, builder.lod, fine=True)
    builder.stone_report = dict(slots=stats, edges=sum(stats.values()))
    return builder.stone_report


def finish(builder, recipe, context, mode=None):
    """Run after holes, seam repairs and joinery, before validation and export."""
    mode = mode or context.get("stone_finish", "auto")
    if mode not in ("auto", "on", "off"):
        raise ValueError("Choose auto, on or off for the stone finish")
    historic = getattr(recipe, "HISTORICAL", context.get("historical", False)) is True
    # These earlier recipes shape the masonry themselves, including custom
    # silhouettes. Never machine the same stone a second time.
    authored = hasattr(recipe, "titov_stone") or hasattr(recipe, "campanile_stone")
    report = dict(mode=mode, historical=historic, status="skipped", edges=0, slots={})
    if authored:
        report.update(status="authored")
    elif mode == "on" or (mode == "auto" and historic):
        tags = finishes.slots(builder, getattr(recipe, "MATERIAL_TAGS", {}))
        slots = [
            slot for slot, info in tags.items() if info["koper"]["key"] in STONE_KEYS
        ]
        fine = {
            slot for slot in slots
            if fine_limestone(tags[slot]["koper"])
        }
        report.update(apply_slots(builder, slots, fine_slots=fine))
        report["status"] = (
            "distant"
            if builder.lod == 3
            else "applied"
            if report["slots"]
            else "no-stone"
        )
    builder.detail_report["stone_finish"] = report
    return report
