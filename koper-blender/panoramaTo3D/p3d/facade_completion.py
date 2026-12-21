"""Complete exposed unseen wall panels once all authored window rows are known."""

from collections import defaultdict
from contextvars import ContextVar
from itertools import pairwise
from math import dist, floor
from statistics import median

import numpy as np
from shapely.geometry import Polygon, shape

from .architecture import profiled

# Only tools.build enables deferral. Other uses of the kit remain immediate.
defer_panel = ContextVar("defer_panel", default=None)


def window_rows(windows):
    """Cluster sill heights, measuring spacing only within a single wall and row."""
    samples = []
    for o in windows:
        a, b = o["p0"], o["p1"]
        width, height = dist(a[:2], b[:2]), abs(b[2] - a[2])
        if 0.48 <= width <= 2.4 and 0.65 <= height <= 2.8:
            samples.append(
                (
                    min(a[2], b[2]),
                    width,
                    height,
                    o["wall"],
                    ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2),
                )
            )
    bands = []
    for sample in sorted(samples):
        if not bands or sample[0] - bands[-1][0][0] > 0.45:
            bands.append([])
        bands[-1].append(sample)
    gaps, rows = [], []
    for band in bands:
        if len(band) < 2:
            continue
        by_wall = defaultdict(list)
        for z, width, height, wall, point in band:
            by_wall[wall].append(point)
        for points in by_wall.values():
            gaps.extend(
                dist(a, b)
                for a, b in pairwise(sorted(points))
                if 0.9 <= dist(a, b) <= 6
            )
        rows.append(tuple(map(median, zip(*(v[:3] for v in band)))))
    if not rows:
        return [], None, []
    # Reject isolated overlapping rows (e.g. split-level stair windows).
    kept = []
    for z, w, h in sorted(rows):
        if not kept or z >= kept[-1][0] + kept[-1][2] + 0.38:
            kept.append((z, w, h))
    width = max(r[1] for r in kept)
    return (
        kept,
        max(width + 0.45, median(gaps) if gaps else 2.25 * width),
        sorted({s[3] for b in bands if len(b) >= 2 for s in b}),
    )


def observed_walls(mod):
    status = getattr(mod, "FACADE_STATUS", {})
    sheets = getattr(mod, "SHEETS", {})
    return {
        name
        for name in set(sheets) | set(status)
        if status.get(name, "observed") == "observed"
    }


def style(mod, context, openings):
    observed = observed_walls(mod)
    rows, pitch, walls = window_rows(
        o
        for o in openings
        if o["kind"] == "window"
        and o.get("evidence", "observed") == "observed"
        and o["wall"] in observed
    )
    if rows:
        return rows, pitch, "window rows on " + ", ".join(walls)
    # Borrow proportions, never another building's absolute elevations.
    if ref := getattr(mod, "FACADE_REFERENCE", None):
        w, h, spacing = ref["width"], ref["height"], ref["pitch"]
        if not (0.48 <= w <= 2.4 and 0.65 <= h <= 2.8 and w + 0.45 <= spacing <= 6):
            raise ValueError("Check FACADE_REFERENCE dimensions in metres")
        return [(None, w, h)], spacing, f"reference {ref['source']}"
    for ref in context.get("references", []):
        rows, pitch, _ = window_rows(ref["windows"])
        if rows:
            return (
                [(None, median(r[1] for r in rows), median(r[2] for r in rows))],
                pitch,
                f"nearby building {ref['id']}",
            )
    return [], None, "no supported window pattern"


def unseen_span(w, a, b, depth, edges):
    """Require the full bay to match an outward, unsighted footprint segment."""
    matched = False
    for edge in edges:
        ends = np.array([edge["left"], edge["right"]]) - w.pt(0, 0, depth)[:2]
        start, stop = ends @ w.d[:2]
        if stop <= start or stop < a or start > b:
            continue
        offsets = ends @ w.n[:2]
        if abs(offsets[1] - offsets[0]) > 0.18 * (stop - start):
            continue
        if max(abs(np.interp([a, b], [start, stop], offsets))) > 0.85:
            continue
        if edge["visible"]:
            return False
        if start <= a and stop >= b:
            matched = True
    return matched


def storey_rows(mod, context, bottom, top, width, height):
    ground = getattr(mod, "GROUND", bottom + 0.3)
    levels = getattr(mod, "FACADE_LEVELS", None)
    if levels is None:
        count = context.get("floors")
        if not count or not 2.35 <= (top - ground) / count <= 5.2:
            return []
        levels = np.linspace(ground, top, count, endpoint=False)
    return [(float(z) + 0.9, width, height) for z in levels]


def add_window(w, mat, a, b, z, Z, depth, source):
    # A fully occluded building may have no authored joinery. Only create
    # these slots once a supported bay has passed the clearance tests.
    from . import textures
    from .palette import window_state

    if "glass" not in w.b.materials:
        w.b.material(
            "glass",
            (46, 56, 70),
            rough=0.12,
            metal=0.4,
            texture=textures.glass_dark(),
            uv="fit",
        )
    if "frame" not in w.b.materials and not w.b.f.get("frame_white"):
        w.b.material("frame", (44, 47, 52), rough=0.6)
    states = ["glass"] * 5 + [
        k for k in ("glass_curtain", "blind_half") if w.b.f.get(k)
    ]
    kind = window_state(a, round(z), states)
    frame = "frame_white" if w.b.f.get("frame_white") else "frame"
    w.window(
        a,
        b,
        z,
        Z,
        at=depth,
        wall_mat=mat,
        panes=1 if b - a < 0.75 else 2,
        kind=kind,
        frame_mat=frame,
    )
    w.b.openings[-1].update(evidence="inferred", source="Inferred from " + source)
    if w.b.lod != 3:
        trim = next(
            (m for m in ("stone_trim", "stone", "sill") if m in w.b.materials), mat
        )
        profiled(
            w, trim, a - 0.09, b + 0.09, z - 0.095, z, depth - 0.115, depth, ends="LRtu"
        )
        if w.b.lod < 2:
            profiled(
                w,
                trim,
                a - 0.075,
                b + 0.075,
                Z,
                Z + 0.085,
                depth - 0.05,
                depth,
                ends="LRtu",
            )


def build(mod, context):
    """Allow a building recipe to join surfaces after all deferred holes are cut."""
    builder, report = _completed(mod, context)
    callback = getattr(mod, "postprocess_geometry", None)
    if callback is not None:
        builder = callback(builder)
    return builder, report


def _completed(mod, context):
    """Defer plain exterior panels so inferred bays cut real holes in every LOD."""
    status = getattr(mod, "FACADE_STATUS", {})
    if not context and "unseen" not in status.values():
        return mod.build(), []
    panels = []

    def defer(w, mat, s, t, lo, hi, depth):
        state = status.get(w.name)
        if not w.name or t - s < 1.4 or hi - lo < 1.6:
            return False
        if state != "unseen":
            if state is not None or not context or w.name in getattr(mod, "SHEETS", {}):
                return False
            if any(
                k in w.name.lower()
                for k in (
                    "party",
                    "interior",
                    "shaft",
                    "pier",
                    "passage",
                    "parapet",
                    "blind",
                )
            ):
                return False
            if depth or not mat.startswith(
                ("plaster", "brick", "stone", "concrete", "facade", "wall")
            ):
                return False
        panels.append((w, mat, s, t, lo, hi, depth, state))
        return True

    token = defer_panel.set(defer)
    try:
        builder = mod.build()
    finally:
        defer_panel.reset(token)
    if not panels:
        return builder, []
    authored = {o["wall"] for o in builder.openings}
    pattern, pitch, source = style(mod, context, builder.openings)
    neighbours = [
        (shape(n["footprint"]), n.get("roof")) for n in context.get("neighbours", [])
    ]
    report = []

    def complete(w, mat, s, t, lo, hi, depth, state):
        def eligible(a, b):
            return state == "unseen" or unseen_span(w, a, b, depth, context["edges"])

        # Keep the hole list local to this panel, including when a wall has
        # several storey panels. Never recut an authored opening.
        original = w.holes
        w.holes = []
        rows = pattern
        if rows and rows[0][0] is None:
            rows = storey_rows(mod, context, lo, hi, *rows[0][1:])
        if (
            w.name not in authored
            and not original
            and rows
            and (
                state == "unseen"
                or (
                    "glass" in builder.materials
                    and ("frame" in builder.materials or builder.f.get("frame_white"))
                )
            )
        ):
            width = max(r[1] for r in rows)
            count = max(1, floor((t - s - width - 0.94) / pitch) + 1)
            for i in range(count):
                x = (s + t) / 2 + pitch * (i - (count - 1) / 2)
                for z, wide, high in rows:
                    a, b = x - wide / 2, x + wide / 2
                    if (
                        a < s + 0.45
                        or b > t - 0.45
                        or z < lo + 0.45
                        or z + high > hi - 0.35
                        or not eligible(a, b)
                    ):
                        continue
                    strip = Polygon(
                        [
                            w.pt(u, 0, depth + d)[:2]
                            for u, d in [
                                (a - 0.28, 0.12),
                                (b + 0.28, 0.12),
                                (b + 0.28, -1.1),
                                (a - 0.28, -1.1),
                            ]
                        ]
                    )
                    if any(
                        (roof is None or roof >= z - 0.4) and strip.intersects(g)
                        for g, roof in neighbours
                    ):
                        continue
                    add_window(w, mat, a, b, z, z + high, depth, source)
        if w.holes or state == "unseen" or eligible(s + 0.5, t - 0.5):
            reason = (
                source if w.holes or not pattern else "no clear fitting bays or levels"
            )
            report.append({"wall": w.name, "count": len(w.holes), "source": reason})
        w.panel(mat, s, t, lo, hi, depth, holes=w.holes)
        w.holes = original

    for panel in panels:
        complete(*panel)
    return builder, report
