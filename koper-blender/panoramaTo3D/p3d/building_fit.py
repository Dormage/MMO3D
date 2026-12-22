"""Measure the completed Studio mesh in the job's local east, north, up frame.

Compare walls to vertical returns in both directions. Roof returns have a
separate test and never establish a wall. The report never transforms a mesh.
"""

import hashlib
import json
from collections import defaultdict

import numpy as np
import shapely as sh
from shapely.geometry import Polygon, shape

from . import building_joints
from .building_points import building_mask


def _metres(x):
    return round(float(x), 3)


def _ground(gr, p, q):
    """Sample the outside of a threshold, independent of the buried skirt."""
    axis = q[:2] - p[:2]
    width = np.linalg.norm(axis)
    if width < 0.24 or not len(gr):
        return None
    axis /= width
    delta = gr[:, :2] - p[:2]
    u, v = delta @ axis, delta @ (axis[::-1] * [1, -1])
    samples = gr[(u >= -0.1) & (u <= width + 0.1) & (v > 0.15) & (v < 1.0), 2]
    if len(samples) < 5:
        return None
    low, grade, high = np.percentile(samples, [15, 50, 85])
    return {
        "grade_m": _metres(grade),
        "delta_m": _metres(p[2] - grade),
        "spread_m": _metres(high - low),
        "samples": len(samples),
    }


def _planes(builder):
    # Combine stacked plinth, lower and upper panels at the same line. Record
    # the lowest base only, so an upper panel isn't reported as floating.
    panels = {}
    for name, mat, p, q in builder.wall_panels:
        key = (*p[:2].round(3), *q[:2].round(3))
        if key in panels:
            _, _, lo, hi = panels[key]
            p = p.copy()
            q = q.copy()
            p[2] = min(p[2], lo[2])
            q[2] = max(q[2], hi[2])
        panels[key] = (name, mat, p, q)
    yield from panels.values()
    # Hand-built envelopes can consist only of poly3 faces. Recover large
    # vertical planes, excluding joinery, glazing and horizontal roof returns.
    groups = defaultdict(list)
    for slot, faces in builder.f.items():
        spec = builder.materials.get(slot, {})
        if (
            not faces
            or (spec.get("sem") or {}).get("role") in ("object", "decal", "overlay")
            or slot.startswith("render_")
        ):
            continue
        tris = np.asarray(builder.v[slot], float)[np.asarray(faces)]
        normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        areas = np.linalg.norm(normals, axis=1)
        for t, n, a in zip(tris, normals, areas):
            if a < 0.8 or abs(n[2]) > 0.002 * a:
                continue
            n = n[:2] / a
            groups[
                slot,
                round(float(np.arctan2(n[1], n[0])), 5),
                round(float(t[0, :2] @ n), 2),
            ].append((t, a))
    for (slot, angle, dist), group in groups.items():
        if sum(a for _, a in group) < 12:
            continue
        n = np.array([np.cos(angle), np.sin(angle)])
        axis = n[::-1] * [-1, 1]
        points = np.vstack([t for t, _ in group])
        along = points[:, :2] @ axis
        if any(
            abs(p[:2] @ n - dist) < 0.04
            and abs(q[:2] @ n - dist) < 0.04
            and min(p[:2] @ axis, q[:2] @ axis) < along.max()
            and max(p[:2] @ axis, q[:2] @ axis) > along.min()
            for _, _, p, q in panels.values()
        ):
            continue
        yield (
            "",
            slot,
            np.r_[n * dist + axis * along.min(), points[:, 2].min()],
            np.r_[n * dist + axis * along.max(), points[:, 2].max()],
        )


def wall_spans(points, p, q, neighbours):
    """Find sustained vertical stacks in consecutive metres, nearest plane first."""
    axis = q[:2] - p[:2]
    length = np.linalg.norm(axis)
    if length < 3 or q[2] - p[2] < 2.5:
        return
    axis /= length
    outward = axis[::-1] * [1, -1]
    d = points[:, :2] - p[:2]
    u, v = d @ axis, d @ outward
    take = (
        (u >= 0)
        & (u < length)
        & (abs(v) < 6)
        & (points[:, 2] > p[2] + 0.35)
        & (points[:, 2] < q[2] - 0.22)
    )
    if take.sum() < 12:
        return
    u, v, z = u[take], v[take], points[take, 2]
    hits = {}
    for shift in (0, 0.15):
        cells = u.astype(int) * 48 + np.floor((v + 6 + shift) / 0.30).astype(int)
        counts = np.bincount(cells)
        lo = np.full(len(counts), np.inf)
        hi = -lo
        np.minimum.at(lo, cells, z)
        np.maximum.at(hi, cells, z)
        for cell in np.flatnonzero((counts >= 4) & (hi - lo >= 2.3)):
            i = int(cell // 48)
            mask = cells == cell
            if len(np.unique(np.floor(z[mask]))) < 3:
                continue
            offset = float(np.median(v[mask]))
            if i in hits and abs(hits[i]) <= abs(offset):
                continue
            # A row across a narrow street cannot provide evidence through
            # an intervening building. Exclude a shared party line as well.
            if neighbours is not None:
                centre = p[:2] + axis * (i + 0.5)
                line = sh.LineString(
                    [centre, centre + outward * (offset + np.copysign(0.1, offset))]
                )
                if neighbours.intersects(line):
                    continue
            hits[i] = offset
    # Split at a step or gap instead of moving a whole facade for one wing.
    spans = []
    for i in sorted(hits):
        if not spans or spans[-1][-1] + 1 != i or abs(hits[i] - hits[i - 1]) > 0.32:
            spans.append([])
        spans[-1].append(i)
    for span in spans:
        if len(span) < 3:
            continue
        offsets = [hits[i] for i in span]
        yield {
            "along_m": [span[0], min(span[-1] + 1, _metres(length))],
            "offset_m": _metres(np.median(offsets)),
            "offsets_m": [_metres(x) for x in offsets],
        }


def _roof_domain(outline, edges):
    """Include contiguous roof leads beyond the register, never a distant row."""
    domain = outline.buffer(-0.35)
    for edge in edges:
        for lead in edge.get("roof_beyond_outline", []):
            left = np.asarray(edge["left"], float)
            axis = np.asarray(edge["right"], float) - left
            axis /= np.linalg.norm(axis)
            a, b = (left + axis * t for t in lead["along_m"])
            across = axis[::-1] * [1, -1] * (lead["median_roof_reach_m"] - 0.25)
            domain = domain.union(Polygon([a, b, b + across, a + across]))
    return domain


def roof_fit(builder, points, outline, ground, edges):
    """Compare upper building returns to the mesh directly above each XY.

    A single spire, antenna or outlying return must not set the datum.
    """
    inside = _roof_domain(outline, edges)
    pts = points[sh.contains_xy(inside, *points[:, :2].T)]
    if not len(pts):
        return None
    _, cell, counts = np.unique(
        np.floor(pts[:, :2]), axis=0, return_inverse=True, return_counts=True
    )
    cell = cell.ravel()
    order = np.argsort(pts[:, 2])[::-1]
    _, first = np.unique(cell[order], return_index=True)
    pts = pts[order[first[counts >= 3]]]
    if len(pts) < 6:
        return None
    pieces = [
        np.asarray(builder.v[m], float)[np.asarray(f)]
        for m, f in builder.f.items()
        if f and not m.startswith("render_")
    ]
    if not pieces:
        return None
    tri = np.concatenate(pieces)
    norm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    keep = abs(norm[:, 2]) > 0.005
    tri, norm = tri[keep], norm[keep]
    if not len(tri):
        return None
    tree = sh.STRtree(sh.polygons(tri[:, :, :2]))
    i, j = tree.query(sh.points(pts[:, :2]), predicate="intersects")
    heights = np.full(len(pts), -np.inf)
    v = tri[j, 0]
    h = v[:, 2] - np.sum((pts[i, :2] - v[:, :2]) * norm[j, :2], axis=1) / norm[j, 2]
    np.maximum.at(heights, i, h)
    valid = np.isfinite(heights)
    error = heights[valid] - pts[valid, 2]
    result = {"sample_cells": len(pts), "matched_cells": len(error)}
    # Ground continuing under a model roof with no nearby building returns
    # can indicate excess coverage. Arcades also do this, so only warn.
    if len(ground):
        from scipy.spatial import cKDTree

        xy = ground[:, :2]
        xy = xy[
            np.all(
                (xy >= tri[:, :, :2].min((0, 1))) & (xy <= tri[:, :, :2].max((0, 1))),
                axis=1,
            )
        ]
        if len(xy):
            cells, n = np.unique(np.floor(xy), axis=0, return_counts=True)
            centres = cells[n >= 3] + 0.5
            distances, _ = cKDTree(points[:, :2]).query(centres)
            tests = centres[distances > 1.0]
            indices, _ = tree.query(sh.points(tests), predicate="intersects")
            unsupported = tests[np.unique(indices)]
            if len(unsupported) >= 6:
                result["ground_only_cells"] = len(unsupported)
                result["ground_only_examples"] = unsupported[:5].tolist()
    if (~valid).sum() >= 6:
        result["uncovered_examples"] = pts[~valid, :2][:5].round(2).tolist()
    if len(error) >= 6:
        median = np.median(error)
        result.update(
            delta_m=_metres(median), mad_m=_metres(np.median(abs(error - median)))
        )
    return result


def _party_gaps(builder, context, buildings, ground):
    """Flag roof returns seen through a gap between two registered buildings.

    Check before masking the neighbour's cadastral footprint. A narrow joint
    can fall wholly on either side of that line. Never move a wall on this test.
    """
    contacts = [
        row
        for row in context.get("adjoining_walls", [])
        if row.get("clearance_m", float("inf")) <= 0.12
    ]
    if not contacts or len(buildings) < 12:
        return
    planes = list(_planes(builder))
    panels = [
        np.asarray(builder.v[m], float)[np.asarray(f)]
        for m, f in builder.f.items()
        if f and not m.startswith("render_")
    ]
    if not panels or not planes:
        return
    yield from building_joints.roof_gaps(
        planes, np.concatenate(panels), contacts, buildings, ground
    )


def assess(builder, xyz, classes, outline, context=None, review=None):
    """Signed deltas in metres. Only well supported discrepancies require review."""
    context = context or {}
    review = review or {}
    gr = xyz[classes == 2]
    pc = xyz[classes == 6]
    gaps = _party_gaps(builder, context, pc, gr)
    nearby = [shape(n["footprint"]) for n in context.get("neighbours", [])]
    neighbours = sh.union_all(nearby).buffer(0.06) if nearby else None
    footprint_core = neighbours.buffer(-0.26) if neighbours is not None else None
    if neighbours is not None:
        pc = pc[~sh.contains_xy(neighbours, *pc[:, :2].T)]
        gr = gr[~sh.contains_xy(neighbours, *gr[:, :2].T)]
    issues = []
    openings = []
    walls = []

    def flag(key, kind, required, **data):
        # A reviewed exception applies only to this measurement. A changed
        # recipe, wall or survey must not inherit a stale acceptance by index.
        evidence = json.dumps([kind, data], sort_keys=True).encode()
        key += "-" + hashlib.sha256(evidence).hexdigest()[:8]
        reason = review.get(key)
        status = (
            "reviewed"
            if isinstance(reason, str) and reason.strip()
            else "action"
            if required
            else "warning"
        )
        issues.append(
            dict(
                id=key,
                kind=kind,
                status=status,
                **data,
                **({"reason": reason} if status == "reviewed" else {}),
            )
        )

    if not len(gr):
        flag("ground", "missing_ground", False)
    if not len(pc):
        flag("walls", "missing_building_returns", False)
    for gap in gaps:
        flag("joint", "open_roof_joint", building_joints.needs_review(gap), **gap)
    for i, o in enumerate(builder.openings):
        if o["kind"] not in (
            "window",
            "door",
            "arch",
            "shopfront",
            "entrance",
            "loggia",
        ):
            continue
        p, q = np.asarray([o["p0"], o["p1"]], float)
        label = {"wall": o.get("wall", ""), "opening": i, "feature": o["kind"]}
        if not np.isfinite([p, q]).all() or p[2] >= q[2]:
            raise ValueError(f"Invalid opening corners {label}")
        sample = _ground(gr, p, q)
        label["p0"] = p.round(3).tolist()
        if not sample:
            continue
        delta = sample["delta_m"]
        if delta > 1.5:
            continue
        openings.append(dict(**label, **sample))
        if delta < -0.06:
            flag(
                f"opening-{i}",
                "buried_opening",
                delta < -0.10 and sample["spread_m"] < 0.18,
                **label,
                **sample,
            )
        elif o["kind"] in ("door", "entrance", "shopfront") and delta > 0.4:
            flag(f"opening-{i}", "raised_entry", False, **label, **sample)
    for name, mat, p, q in _planes(builder):
        if q[2] - p[2] < 1.6 or np.linalg.norm(q[:2] - p[:2]) < 2:
            continue
        state = context.get("wall_status", {}).get(name)
        if state == "party" or any(
            w in name.lower() for w in ("party", "interior", "shaft")
        ):
            continue
        i = len(walls)
        wall = {
            "wall": name,
            "material": mat,
            "p0": p.round(3).tolist(),
            "p1": q.round(3).tolist(),
        }
        if footprint_core is not None and not footprint_core.is_empty:
            overlap = footprint_core.intersection(sh.LineString([p[:2], q[:2]])).length
            if overlap > 1.0:
                flag(
                    f"overlap-{i}",
                    "wall_inside_neighbour",
                    False,
                    wall=name,
                    length_m=_metres(overlap),
                )
        sample = _ground(gr, p, q)
        if sample:
            wall["base"] = sample
            if 0.1 < sample["delta_m"] < 1.6:
                flag(f"base-{i}", "floating_base", False, wall=name, **sample)
        spans = list(wall_spans(pc, p, q, neighbours))
        wall["spans"] = spans
        walls.append(wall)
        for span in spans:
            off = span["offset_m"]
            if abs(off) < 0.25:
                continue
            stable = np.ptp(span["offsets_m"]) < 0.30
            # A balcony screen or secondary wall in front of a recessed panel
            # can produce strong vertical stacks. Keep this as review evidence.
            recessed = any(
                x in name.lower() for x in ("back", "recess", "loggia", "balcony")
            )
            if off > 0 and not recessed:
                axis = q[:2] - p[:2]
                axis /= np.linalg.norm(axis)
                n = axis[::-1] * [1, -1]
                for opening in builder.openings:
                    if opening["kind"] not in ("balcony", "loggia"):
                        continue
                    delta = np.array([opening["p0"], opening["p1"]])[:, :2] - p[:2]
                    u = delta @ axis
                    if (
                        min(u) < span["along_m"][1]
                        and max(u) > span["along_m"][0]
                        and np.max(abs(delta @ n - off)) < 0.45
                    ):
                        recessed = True
                        break
            flag(
                f"wall-{i}-{span['along_m'][0]}",
                "wall_too_far_in" if off > 0 else "wall_too_far_out",
                bool(name and abs(off) > 0.35 and stable and not recessed),
                wall=name,
                p0=wall["p0"],
                recessed=recessed,
                **span,
            )
    if len(pc) and not any(w["spans"] for w in walls):
        flag("vertical", "insufficient_vertical_returns", False)
    roof = roof_fit(
        builder,
        pc,
        Polygon(outline) if not hasattr(outline, "buffer") else outline,
        gr,
        context.get("edges", []),
    )
    if not roof or "delta_m" not in roof:
        flag("roof", "insufficient_roof_returns", False)
    elif abs(roof["delta_m"]) > 0.35:
        flag(
            "roof",
            "roof_too_low" if roof["delta_m"] < 0 else "roof_too_high",
            abs(roof["delta_m"]) > 0.55
            and roof["mad_m"] < 0.22
            and roof["matched_cells"] >= 12,
            **roof,
        )
    if roof and roof.get("ground_only_cells"):
        flag(
            "overhang",
            "roof_over_open_ground",
            False,
            cells=roof["ground_only_cells"],
            examples=roof["ground_only_examples"],
        )
    if roof and roof["sample_cells"] - roof["matched_cells"] >= max(
        6, 0.12 * roof["sample_cells"]
    ):
        flag("coverage", "uncovered_building_returns", False, **roof)
    return {
        "ground_points": len(gr),
        "building_points": len(pc),
        "walls": walls,
        "adjoining_revisions": {
            item["id"]: item["revision"]
            for item in context.get("adjoining_walls", [])
            if item.get("revision")
        },
        "openings": openings,
        "roof": roof,
        "issues": issues,
        "failed": any(x["status"] == "action" for x in issues),
    }


def setback_issues(outline, setbacks):
    """Test the exported, rounded cuts in survey coordinates, including courtyards."""
    for level, ring in setbacks.items():
        cut = Polygon(ring)
        if (
            outline.geom_type != "Polygon"
            or cut.is_empty
            or not cut.is_valid
            or not cut.intersects(outline.exterior)
        ):
            problem = (
                "Trace a valid exclusion from the measured wall across the exterior."
            )
        else:
            kept = outline.difference(cut)
            if (
                not kept.is_empty
                and kept.geom_type == "Polygon"
                and kept.area < outline.area
                and len(kept.interiors) == len(outline.interiors)
            ):
                continue
            problem = (
                "Keep a single connected floor with its original courtyards. "
                "Check for detached strips along rounded cadastral edges. "
                "Extend only the outer exclusion vertices past the boundary."
            )
        yield dict(
            id=f"setback-{level}",
            kind="invalid_floor_setback",
            status="action",
            level=level,
            reason=problem,
        )


def floor_issues(job, building_id, rings):
    """Check joins and ownership before an isolated recipe leaves its workspace."""
    if not rings:
        return
    source = json.loads((job / "lidar/outline.geojson").read_text())
    outline = shape(source["features"][0]["geometry"])
    setbacks = rings.get("floor_setbacks_en", {})
    cuts = list(setback_issues(outline, setbacks))
    yield from cuts
    additions = rings.get("floor_extensions_en", {})
    if not additions:
        return
    nearby = job / "buildings.geojson"
    neighbours = {}
    if nearby.is_file():
        for item in json.loads(nearby.read_text())["features"]:
            key = str(item["properties"].get("id", ""))
            if key and key != str(building_id):
                neighbours[key] = shape(item["geometry"])
    for level, ring in additions.items():
        if any(cut["level"] == level for cut in cuts):
            continue
        base = outline
        if level in setbacks:
            base = outline.difference(Polygon(setbacks[level]))
        extra = Polygon(ring)
        problems = []
        if extra.is_empty or not extra.is_valid:
            problems.append("Trace a valid enclosed floor extension.")
        else:
            gap = base.distance(extra)
            if gap > 0.002:
                problems.append(f"Extension misses this floor by {gap:.4f} m.")
            elif sh.union_all([base, extra], grid_size=0.001).geom_type != "Polygon":
                problems.append("Extension needs a shared wall.")
            if any(Polygon(h).intersection(extra).area > 0.001 for h in base.interiors):
                problems.append("Extension crosses a courtyard.")
            for key, other in neighbours.items():
                area = other.intersection(extra).area
                if area > 0.001:
                    problems.append(f"Extension overlaps {key} by {area:.4f} m².")
        if problems:
            yield {
                "id": f"extension-{level}",
                "kind": "invalid_floor_extension",
                "status": "action",
                "level": level,
                "reason": " ".join(problems),
            }


def check(m, builder, context):
    import laspy

    clouds = sorted((m.job.dir / "lidar").glob("*.laz"))
    if not clouds:
        return {
            "issues": [{"id": "lidar", "kind": "missing_lidar", "status": "warning"}],
            "failed": False,
        }
    las = laspy.read(clouds[0])
    xyz = las.xyz
    classes = np.asarray(las.classification)
    buildings = building_mask(xyz, classes)
    result = assess(
        builder,
        xyz - m.job.origin,
        np.where(buildings, 6, classes),
        m.job.outline,
        {**context, "wall_status": getattr(m.mod, "FACADE_STATUS", {})},
        getattr(m.mod, "FIT_REVIEW", {}),
    )
    result["class_8_candidates"] = int(np.count_nonzero(buildings & (classes == 8)))
    return result
