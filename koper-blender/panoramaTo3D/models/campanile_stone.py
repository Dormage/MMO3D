"""Koper campanile. Coursed sandstone and finely dressed pale trim."""

import cv2
import numpy as np

from models import campanile_relief as masonry
from p3d import textures as tx
from p3d.architecture import profiled
from p3d.kit import Z, triangulate
from p3d.stone_texture import surface as _surface
from p3d.stone_finish import _dress


def materials(builder):
    if builder.lod < 3:
        builder.shaft_corners = {}
        masonry.sandstone(builder, "shaft_blocks", (164,155,131))
        builder.material("shaft_lime", (175,166,145), rough=.96, sem=("stone_ashlar","base","stone"))
        builder.finish("shaft_lime","mortar.lime","facade",finish="rough",condition="weathered",evidence="inferred")
    for slot, base, tile, key in (
        ("ashlar", (154, 142, 120), 4.5, "stone.sandstone"),
        ("stone_white", (202, 198, 184), 2.0, "stone.limestone"),
        ("stone_band", (170, 160, 140), 2.0, "stone.sandstone"),
    ):
        texture = None
        if builder.lod < 3:
            rgb, height = _surface(slot, base, tile)
            relief = float(np.ptp(height)) / 1000
            if builder.lod:
                # Downsample the master before computing the metric slopes.
                size = len(height) // 2
                rgb = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA)
                height = cv2.resize(height, (size, size), interpolation=cv2.INTER_AREA)
            texture = tx._img(rgb, relief=relief, height=height)
        builder.material(
            slot, base, texture=texture, tile=(tile, tile),
            rough=0.91, sem=("stone_ashlar", "base", "stone"),
        )
        if texture is not None and slot != "ashlar":
            spec = builder.materials[slot]
            spec["edge_wear"] = texture
            spec["texture"] = None
            _dress(spec, slot, builder.lod, fine=True)
        builder.finish(
            slot, key, "facade", finish="rough" if slot == "ashlar" else "dressed",
            condition="weathered", evidence="inferred",
        )


def panel(wall, z0, z1, offset, perimeter, first_vertex, street):
    """Continue bed heights across the four walls, leaving openings clear."""
    if wall.b.lod >= 3:
        wall.panel("ashlar", 0, wall.length, z0, z1)
        return
    wall.panel("shaft_lime", 0, wall.length, z0, z1)
    # The first corbel overhangs one end of every belfry wall by 8 mm.
    # Run the entire top bed below it on both sides of each corner.
    trims = getattr(wall, "stone_trim", ())
    limit = min((lo for _, _, lo, hi in trims if z1 - .01 < lo < z1 <= hi), default=z1)
    masonry.facing(wall, "shaft_blocks", z0, limit,
                   seed=round(z0 * 100), face=round(offset * 100),
                   trim=trims, corners=wall.b.shaft_corners)


def _miters(points):
    """Directions that inset each edge of a polygon by one metre."""
    edges = np.roll(points, -1, axis=0) - points
    tangent = edges / np.linalg.norm(edges, axis=1, keepdims=True)
    normal = tangent[:, ::-1] * [-1, 1]
    if np.sum(edges[:, 1] * points[:, 0]) < 0:
        normal *= -1
    both = normal + np.roll(normal, 1, axis=0)
    return both / np.sum(both * normal, axis=1, keepdims=True)


def _wear(wall, mat, points):
    """A wider chip where the existing stone map has a pit."""
    spec = wall.b.materials[mat]
    image = spec.get("edge_wear", spec["texture"])
    u = points[:, 0] + wall.p0 @ wall.d
    col = np.floor(u * image.width / spec["tile"][0]).astype(int) % image.width
    row = np.floor(-points[:, 1] * image.height / spec["tile"][1]).astype(int) % image.height
    depth = 0.57 - image.info["height"][row, col]
    return np.clip(1 + 3.2 * depth, 0.48, 1.7)


def carving(wall, mat, outline, front, back, radius, ends="b"):
    """Relief in wall coordinates. The perimeter of the front is worn back
    in two slopes. Returns terminate at the original bedding plane.
    """
    builder = wall.b
    points = np.asarray(outline, dtype=float)
    inner = points + radius * _miters(points)

    def world(path, depth):
        return wall.p0 + path[:, :1] * wall.d + path[:, 1:] * Z - np.asarray(depth)[..., None] * wall.n

    face = world(inner, front)
    rear = world(points, back)
    for tri in triangulate(inner):
        builder.poly3_out(mat, face[list(tri)], wall.n)
    if "b" in ends:
        for tri in triangulate(points):
            builder.poly3_out(mat, rear[list(tri)], -wall.n)
    # Sample the longer sill and jamb edges at finer spacing near the street.
    pitch = (0.028 if points[0, 1] < 16 else 0.28, 0.55, 1.1)[builder.lod]
    for i, p in enumerate(points):
        length = np.linalg.norm(p - points[i - 1])
        steps = max(1, round(length / pitch))
        outer = np.linspace(points[i - 1], p, steps + 1)
        inset = np.linspace(inner[i - 1], inner[i], steps + 1)
        wear = _wear(wall, mat, outer)
        lip = world(outer, front + radius * wear)
        top = world(inset, front)
        layers = [lip]
        if builder.lod == 0:
            middle = outer + (inset - outer) * (0.34 * wear[:, None])
            layers.append(world(middle, front + 0.28 * radius * wear))
        layers.append(top)
        # Rectangle edges end at bottom left, bottom right, top right, top left.
        if len(points) != 4 or ("L", "u", "R", "t")[i] in ends:
            side = world(outer, back)
            normal = (outer[0] - inset[0]) + (outer[-1] - inset[-1])
            for j in range(steps):
                builder.poly3_out(mat, [side[j], side[j+1], lip[j+1], lip[j]],
                                  normal[0] * wall.d + normal[1] * Z)
        for low, high in zip(layers, layers[1:]):
            for j in range(steps):
                builder.poly3_out(mat, [low[j], low[j+1], high[j+1], high[j]], wall.n)


def trim(wall, mat, x, right, z, top, front, back, bevel=0.012, ends="bLRtu"):
    """Use the original cap selection on joined mouldings and omit buried faces."""
    if wall.b.lod == 3 or mat not in ("stone_band", "stone_white"):
        profiled(wall, mat, x, right, z, top, front, back, bevel, ends)
        return
    # Reserve the footprint of projecting sills and jambs on the facing.
    # The lime backing remains behind them.
    if front < 0 and back == 0:
        if not hasattr(wall, "stone_trim"):
            wall.stone_trim = []
        wall.stone_trim.append((x, right, z, top))
    radius = min(bevel, (right - x) / 4, (top - z) / 4, (back - front) / 3)
    outline = [(x, z), (right, z), (right, top), (x, top)]
    carving(wall, mat, outline, front, back, radius, ends)


def clipped(points, distance):
    """Clip the vertical arrises of a convex stone course in plan."""
    points = np.asarray(points)
    if not distance:
        return points
    pair = []
    for step in (1, -1):
        direction = np.roll(points, step, axis=0) - points
        pair.append(points + distance * direction / np.linalg.norm(direction, axis=1, keepdims=True))
    return np.stack(pair, axis=1).reshape(-1, 2)


def ledge(builder, mat, outer, inner, lo, hi, *, rim=False):
    """Return a continuous worn lip around a square or octagonal course."""
    radius = 0.018 if builder.lod < 3 else 0
    outer = clipped(outer, 1.65 * radius)
    inner = clipped(inner, radius)
    inset = outer + radius * _miters(outer)
    if not rim:
        builder.flat(mat, inset, hi, up=True)
    for i in range(len(outer)):
        strip = [inset[i-1], inset[i], inner[i], inner[i-1]]
        builder.flat(mat, strip, lo, up=False)
        if rim:
            builder.flat(mat, strip, hi, up=True)
    layers = [(outer, lo), (outer, hi)]
    if radius:
        # Extend the wear around the corner, keeping the long straight runs
        # on the measured facade planes. Each pair straddles the original vertex.
        layers = [(inset, lo), (outer, lo + radius)]
        if builder.lod == 0:
            samples = max(1, round((hi - lo) / 0.07))
            neighbours = np.roll(outer, 1, axis=0)
            neighbours[1::2] = np.roll(outer, -1, axis=0)[1::2]
            tangent = neighbours - outer
            tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
            for z in np.linspace(lo + radius, hi - radius, samples + 1)[1:-1]:
                chip = 0.007 * np.sin(outer @ [7, 11] + z * 53)
                layers.append((outer + tangent * chip[:, None], z))
        layers.extend([(outer, hi - radius), (inset, hi)])
    centre = builder.W([*outer.mean(axis=0), 0])
    for (a, bottom), (b, top) in zip(layers, layers[1:]):
        for i in range(len(outer)):
            quad = builder.W([[*a[i-1], bottom], [*a[i], bottom], [*b[i], top], [*b[i-1], top]])
            outward = quad.mean(axis=0) - centre
            outward[2] = 0
            builder.poly3_out(mat, quad, outward)


def lantern(wall, lo, hi):
    """Meet adjacent octagonal faces on their shared angle bisector."""
    width = 0 if wall.b.lod == 3 else 0.026
    wall.panel("stone_white", width, wall.length - width, lo, hi)
    if width:
        # A chord between points 26 mm from the original octagon vertex.
        inset = width * (1 - np.cos(np.pi / 4)) / 2
        depth = width * np.sin(np.pi / 4) / 2
        for edge, sign in ((0, 1), (wall.length, -1)):
            a, b = edge + sign * inset, edge + sign * width
            wall.b.poly3_out("stone_white", [
                wall.pt(a, lo, depth), wall.pt(b, lo), wall.pt(b, hi), wall.pt(a, hi, depth)
            ], wall.n)


def slit(wall, left, right, lo, hi, depth):
    """Splay just the exposed lip and preserve the clear slit dimensions."""
    radius = 0.014 if wall.b.lod < 3 else 0
    wall.holes.append((left - radius, right + radius, lo - radius, hi + radius))
    wall.reveal("ashlar", left, right, lo, hi, radius, depth)
    if radius:
        throat = np.array([(left, lo), (right, lo), (right, hi), (left, hi)])
        outer = throat - radius * _miters(throat)
        for i in range(4):
            wall.b.poly3_out("ashlar", [
                wall.pt(*outer[i-1]), wall.pt(*outer[i]),
                wall.pt(*throat[i], radius), wall.pt(*throat[i-1], radius),
            ], wall.n)
