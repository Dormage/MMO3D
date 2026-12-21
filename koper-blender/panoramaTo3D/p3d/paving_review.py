"""Measure possible misplaced light stone bands. A nearby stripe is evidence, not a snap target."""

import itertools

import numpy as np
from shapely.geometry import LineString


def candidate(points, intensity, start, end, width):
    """Fit one straight leg to a narrow ridge of bright ground returns."""
    delta = end - start
    length = np.linalg.norm(delta)
    if length < 3 or not 0.05 <= width <= 0.6:
        return None
    along = delta / length
    across = np.array([-along[1], along[0]])
    t, d = ((points - start) @ np.column_stack((along, across))).T
    inside = (t > 0.15) & (t < length - 0.15) & (abs(d) < 1.8)
    if inside.sum() < 60:
        return None
    t, d, values = t[inside], d[inside], intensity[inside].astype(float)
    median = np.median(values)
    mad = np.median(abs(values - median))
    bright = values > median + max(2.5 * mad, 0.04 * median)
    if bright.sum() < 12:
        return None
    # Prefer the authored run when two parallel bands are visible.
    radius = width / 2 + 0.08
    candidates = []
    for shift in np.arange(-1.4, 1.41, 0.05):
        selected = bright & (abs(d - shift) <= radius)
        if selected.sum() < 12:
            continue
        bins = np.unique((t[selected] * 6 / length).astype(int))
        if len(bins) < 4:
            continue
        # A uniformly pale apron is not a stripe. Check both flanks.
        left = (d < shift - radius) & (d > shift - radius - 0.3)
        right = (d > shift + radius) & (d < shift + radius + 0.3)
        if min(left.sum(), right.sum()) < 4:
            continue
        contrast = selected.sum() / max(1, (abs(d - shift) <= radius).sum())
        if contrast < max(0.23, 2 * bright[left].mean(), 2 * bright[right].mean()):
            continue
        candidates.append((selected.sum(), shift, selected))
    if not candidates:
        return None
    best = max(item[0] for item in candidates)
    _, _, keep = min(
        (item for item in candidates if item[0] >= best * 0.85), key=lambda v: abs(v[1])
    )
    slope, offset = np.polyfit(t[keep], d[keep], 1)
    ends = np.array([offset, offset + slope * length])
    if abs(slope) > 0.12 or np.max(abs(ends)) <= max(0.15, width * 0.65):
        return None
    return (np.array([start, end]) + ends[:, None] * across).round(3).tolist(), int(
        keep.sum()
    )


def inspect_bands(area, frame, surfaces):
    """Return local east/south suggestions for Studio's measured tile frame."""
    bands = [
        line for line in surfaces.get("lines", []) if line.get("type") == "stone_band"
    ]
    if not bands or not area.meta.get("studio_ground"):
        return []
    cloud = area.lidar
    if "intensity" not in cloud:
        return []
    mask = (cloud["cls"] == 2) & np.all(
        (cloud["xyz"][:, :2] >= area.lo - 2) & (cloud["xyz"][:, :2] <= area.hi + 2),
        axis=1,
    )
    points = frame.to_frame(cloud["xyz"][mask])[:, :2]
    values = cloud["intensity"][mask]
    warnings = []
    for line in bands:
        if len(line.get("line", [])) < 2:
            continue
        # Collapse redundant tracing vertices, keeping real bends separate.
        pts = np.array(LineString(line["line"]).simplify(0.025).coords)[:, :2]
        for a, b in itertools.pairwise(pts):
            result = candidate(points, values, a, b, float(line.get("width_m") or 0.24))
            if result:
                fit, count = result
                warnings.append(
                    {
                        "id": line.get("id", "band"),
                        "traced": [a.tolist(), b.tolist()],
                        "candidate": fit,
                        "returns": count,
                        "issue": f"Check a nearby bright strip from {fit[0]} to {fit[1]} ({count} LiDAR returns).",
                    }
                )
    return warnings
