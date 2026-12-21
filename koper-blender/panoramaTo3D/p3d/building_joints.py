"""Look for an open joint underneath measured roof returns in local ENH.

Shared by the model builder and Studio. Only survey arrays and triangles are
required, so a registration check never has to execute a building recipe.
"""

from collections import defaultdict

import numpy as np
import shapely as sh
from shapely.geometry import Polygon, shape

MAX_SKEW = np.tan(np.deg2rad(6))


def _metres(x):
    return round(float(x), 3)


def _party_strip(p, q, other):
    """Portion between two nearly parallel panels with common height."""
    lo, hi = other["height_range"]
    if min(hi, q[2]) - max(lo, p[2]) < 2:
        return
    axis = q[:2] - p[:2]
    length = np.linalg.norm(axis)
    if length < 2:
        return
    axis /= length
    normal = axis[::-1] * [1, -1]
    a, b = np.asarray([other["a"], other["b"]]) - p[:2]
    u, v = a @ axis, b @ axis
    start, end = max(0, min(u, v)), min(length, max(u, v))
    if end - start < 2 or abs((b - a) @ normal) > MAX_SKEW * abs(v - u):
        return
    along = np.array([start, end])
    near = along[:, None] * axis
    far = a + ((along - u) / (v - u))[:, None] * (b - a)
    widths = far @ normal
    if min(widths) < 0.04 or max(widths) > 1 or widths.mean() < 0.10:
        return
    return near + p[:2], far + p[:2], widths


def _candidates(planes, triangles, contacts, buildings, ground):
    t = triangles
    normal = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    t = t[normal[:, 2] > 0.001]
    cover = sh.STRtree(sh.polygons(t[:, :, :2]))
    for row in contacts:
        opposite = shape(row["overhead_cover"]) if row.get("overhead_cover") else None
        for name, _, p, q in planes:
            if any(k in name.lower() for k in ("interior", "shaft")):
                continue
            for other in row["walls"]:
                strip = _party_strip(p, q, other)
                if strip is None:
                    continue
                near, far, widths = strip
                slot = Polygon([*near, *far[::-1]])
                if opposite is not None:
                    slot = slot.difference(opposite)
                if slot.is_empty or slot.area < 0.20:
                    continue
                hits = buildings[sh.contains_xy(slot, *buildings[:, :2].T)]
                eaves = min(q[2], other["height_range"][1])
                hits = hits[hits[:, 2] >= eaves - 0.85]
                if len(hits) < 12:
                    continue
                # Exclude returns already under the target's roof or flashing.
                hit, face = cover.query(sh.points(hits[:, :2]), predicate="intersects")
                covered = t[face, :, 2].min(axis=1) > p[2] + 1.25
                hits = np.delete(hits, np.unique(hit[covered]), axis=0)
                if len(hits) < 12:
                    continue
                span = near[1] - near[0]
                u = (hits[:, :2] - near[0]) @ span / (span @ span)
                bins = len(np.unique(np.clip(np.floor(5 * u), 0, 4)))
                if bins < 4:
                    continue
                low = ground[sh.contains_xy(slot, *ground[:, :2].T)]
                grade = len(low)
                if grade >= max(3, 0.05 * len(hits)):
                    continue
                # The last few cm may include pavement around the building corner.
                # Preserve the return and distinguish it from a clear path below.
                corner = {}
                if grade == 1:
                    along = (low[0, :2] - near[0]) @ span / np.linalg.norm(span)
                    end = min(along, np.linalg.norm(span) - along)
                    corner["ground_from_end_m"] = _metres(max(0, end))
                yield {
                    "wall": name,
                    "neighbour": row["id"],
                    "segment": near.round(3).tolist(),
                    "facing_segment": far.round(3).tolist(),
                    "offset_m": _metres(widths.mean()),
                    "upper_returns": len(hits),
                    "ground_returns": grade,
                    "roof_m": _metres(np.median(hits[:, 2])),
                    **corner,
                }


def roof_gaps(planes, triangles, contacts, buildings, ground):
    """Deduplicate stacked panels that expose the same gap at several heights."""
    contacts = [row for row in contacts if row.get("clearance_m", float("inf")) <= 0.12]
    if not contacts or not len(triangles) or len(buildings) < 12:
        return
    candidates = _candidates(list(planes), triangles, contacts, buildings, ground)
    seen = defaultdict(list)
    for gap in sorted(candidates, key=lambda g: -g["upper_returns"]):
        edge = sh.LineString(gap["facing_segment"])
        key = (gap["neighbour"], gap["wall"])
        if any(s.covers(edge) for s in seen[key]):
            continue
        seen[key].append(edge.buffer(0.025))
        yield gap


def needs_review(gap):
    corner_only = (
        gap["ground_returns"] == 1
        and gap.get("ground_from_end_m", float("inf")) <= 0.10
        and gap["upper_returns"] >= 24
    )
    return gap["offset_m"] >= 0.18 and (gap["ground_returns"] == 0 or corner_only)
