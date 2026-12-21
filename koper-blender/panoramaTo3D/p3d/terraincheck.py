"""Terrain sanity of a built ground model: lumps, ridges and peaks in the ground surfaces.

    report = check_glb(glb_path, frame)          # dict for manifest.json -> "terrain_check"
    uv run python -m p3d.terraincheck <model>   (an already built out/<model>/<model>.glb)

The ground surfaces (every node but furniture, kerbs, paint, vegetation, tufts and the backing sheet) are rasterised
at 1 m (highest vertex per cell). A grey opening of that raster (square window WINDOW_M) is the street ground with
everything narrower than the window cut off; a cell standing more than BUMP_M above it is a spike (lumps, ridges,
peaks: in the Titov trg area class 2 points on courtyard stairs, terraces and wall tops, spread through the streets by
the old hole fill). Kerbs (0.1-0.25 m) and sloping streets (the opening of a plane is the plane) do not count.
Faces steeper than STEEP_DEG (outside kerbs and steps) are counted too.
Surfaces under buildings and planting beds (use "planting": under the bush masses) are reported apart as "hidden":
buildings and bushes cover them, they do not fail the build.
Raised structures (nodes "struct_*": steps, walls, plinths, raised beds, p3d/variant_c/structures.py) are objects, not
ground: they are not rasterised, and the ground they stand in (their plan and 1 m round it, the inside of closed ones
included: a raised bed's fill, a plinth's paved top) does not count as a spike.
Unexplained steps (step_check): the ground surfaces rasterised at STEP_CELL_M (z of the triangles at each cell centre);
a cell where the surfaces rise more than STEP_RISE_M within STEP_WINDOW_M (max - min of the window), most of what they
rise within STEP_WIDE_M (a step, a ledge, a hump: not a steady bank or ramp), and no kerb or
structure lies within STEP_EXPLAIN_M is draped ground over something step-like the layers do not have (steps, a wall,
a plinth, a planter rim: the old Loggia steps, the apse plinth, the T02 planter): a warning with its places. Calibrated
on nw-street (Nov 2026: quiet, see STEP_* below) and Titov trg.
"""
from __future__ import annotations

import numpy as np

CELL_M = 1.0
WINDOW_M = 7.0
BUMP_M = 0.5
STEEP_DEG = 30.0
HIGH_M = 1.0
# the build fails above these (visible surfaces): a surface more than 1.5 m above the street ground around it (as
# p3d.area.RAISED_M: no ground the terrain keeps does that), or more than 10 m2 standing over 1 m above it. Real
# old-town steps and terrace edges (0.5-1.1 m, corners of wider plateaus) only warn, as do steep faces.
LIMITS = {"max_bump_m": 1.5, "high_m2": 10.0}
WARN = {"spike_m2": 4.0, "steep_m2": 25.0}
HIDDEN = ("|under_building", "|planting")  # node uses whose surfaces something else covers
SKIP = ("F_", "kerb", "paint", "veg", "ground_backing", "decal", "struct")
EXPLAIN = ("kerb", "struct")  # nodes that explain a step in the ground next to them
STEP_CELL_M = 0.25
STEP_WINDOW_M = 1.0  # a rise of more than STEP_RISE_M within this
STEP_RISE_M = 0.25  # (a 0.15-0.2 m kerb, a 10 % street: under it; a riser pair, a wall top, a plinth: over)
STEP_EXPLAIN_M = 1.0  # a kerb or structure this near explains it
STEP_MIN_M2 = 0.25  # places smaller than this are noise (a lone cell at a drape seam)
STEP_WIDE_M = 3.0  # step-like, not a slope: at least STEP_SHARP of the rise within STEP_WIDE_M happens within
STEP_SHARP = 0.6  # STEP_WINDOW_M (a bank or a sloping path keeps rising: nw-street's lawn banks and ramps, ~0.35-0.5)
STEPS = ("step", "stair")


def _hidden(name):
    return any(h in name for h in HIDDEN)


def _surfaces(glb_path, prefixes=None):
    """[(node name, V, F)] of the ground surfaces (prefixes None), or of the nodes whose names start with `prefixes`."""
    import trimesh

    sc = trimesh.load(glb_path)
    out = []
    for name in sc.graph.nodes_geometry:
        if (name.startswith(SKIP) if prefixes is None else not name.startswith(prefixes)):
            continue
        T, g = sc.graph[name]
        m = sc.geometry[g]
        if not isinstance(m, trimesh.Trimesh) or not len(m.faces):
            continue
        V = trimesh.transform_points(m.vertices, T)
        out.append((name, np.c_[V[:, 0], -V[:, 2], V[:, 1]], np.asarray(m.faces)))  # glTF -> x east, y north, z up
    return out


def _opening(Z, k):
    from scipy.ndimage import maximum_filter, minimum_filter

    ok = np.isfinite(Z)
    ero = minimum_filter(np.where(ok, Z, np.inf), size=k, mode="constant", cval=np.inf)
    return maximum_filter(np.where(np.isfinite(ero), ero, -np.inf), size=k, mode="constant", cval=-np.inf)


def raster_z(parts, lo, shape, cell):
    """Highest z of the triangles at each cell centre (NaN where none): parts [(name, V, F)], grid lo (x, y), shape
    (rows = y, cols = x)."""
    Z = np.full(shape, -np.inf)
    for _, V, F in parts:
        T = V[F]  # (m, 3, 3)
        if not len(T):
            continue
        c0 = np.floor((T[:, :, :2].min(1) - lo) / cell - 0.5).astype(int) + 1  # first centre inside the bbox
        c1 = np.floor((T[:, :, :2].max(1) - lo) / cell - 0.5).astype(int)
        span = np.maximum(c1 - c0 + 1, 0)
        for w in np.unique(span, axis=0):
            sel = np.all(span == w, axis=1)
            if w[0] <= 0 or w[1] <= 0:
                continue
            ox, oy = np.meshgrid(np.arange(w[0]), np.arange(w[1]))
            ox, oy = ox.ravel(), oy.ravel()
            t = T[sel]
            cx = c0[sel, 0][:, None] + ox[None, :]
            cy = c0[sel, 1][:, None] + oy[None, :]
            px, py = lo[0] + (cx + 0.5) * cell, lo[1] + (cy + 0.5) * cell
            (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = [t[:, k, :].T[:, :, None] for k in range(3)]
            det = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
            ok_d = np.abs(det) > 1e-12
            det = np.where(ok_d, det, 1.0)
            l1 = ((y2 - y3) * (px - x3) + (x3 - x2) * (py - y3)) / det
            l2 = ((y3 - y1) * (px - x3) + (x1 - x3) * (py - y3)) / det
            l3 = 1 - l1 - l2
            ins = ok_d & (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            ins &= (cx >= 0) & (cy >= 0) & (cx < shape[1]) & (cy < shape[0])
            z = l1 * z1 + l2 * z2 + l3 * z3
            np.maximum.at(Z, (cy[ins], cx[ins]), z[ins])
    return np.where(np.isfinite(Z), Z, np.nan)


def explained_mask(explain, lo, shape, cell, reach, fill=True):
    """Cells within `reach` of a kerb / structure triangle (the inside of closed structures included)."""
    from scipy.ndimage import binary_dilation, binary_fill_holes

    m = np.zeros(shape, bool)
    for _, V, F in explain:
        # every vertex and the triangle centres (side faces are vertical: their plan is a line)
        P = np.vstack([V[:, :2], V[F].mean(1)[:, :2]])
        ij = np.floor((P - lo) / cell).astype(int)
        ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0])
        m[ij[ok, 1], ij[ok, 0]] = True
    r = int(np.ceil(reach / cell))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    m = binary_dilation(m, structure=(xx ** 2 + yy ** 2) <= r * r)
    return binary_fill_holes(m) if fill else m


def step_check(parts, explain, frame=None):
    """Unexplained step-like rises in the draped ground (module docstring). Returns the report dict."""
    from scipy.ndimage import label, maximum_filter, minimum_filter

    allV = np.vstack([V for _, V, _ in parts])
    lo = allV[:, :2].min(0)
    c = STEP_CELL_M
    shape = (np.ceil((allV[:, :2].max(0) - lo) / c).astype(int) + 1)[::-1]
    out = {"cell_m": c, "window_m": STEP_WINDOW_M, "rise_m": STEP_RISE_M, "explain_m": STEP_EXPLAIN_M}
    k = int(round(STEP_WINDOW_M / c))
    ex = explained_mask(explain, lo, shape, c, STEP_EXPLAIN_M) if explain else np.zeros(shape, bool)
    for under, key in ((False, "surfaces"), (True, "hidden")):
        sub = [p for p in parts if _hidden(p[0]) == under]
        Zp = [raster_z([p], lo, shape, c) for p in sub]
        if not Zp:
            out[key] = {"places": 0, "step_m2": 0.0, "worst": []}
            continue
        St = np.stack([np.where(np.isfinite(z), z, -np.inf) for z in Zp])
        top = np.argmax(St, axis=0)  # which node is the surface at each cell
        Z = np.max(St, axis=0)
        Z = np.where(np.isfinite(Z), Z, np.nan)
        ok = np.isfinite(Z)
        hi = maximum_filter(np.where(ok, Z, -np.inf), size=k, mode="constant", cval=-np.inf)
        lw = minimum_filter(np.where(ok, Z, np.inf), size=k, mode="constant", cval=np.inf)
        rel = np.where(ok & np.isfinite(hi) & np.isfinite(lw), hi - lw, 0.0)
        kw = int(round(STEP_WIDE_M / c))
        hw = maximum_filter(np.where(ok, Z, -np.inf), size=kw, mode="constant", cval=-np.inf)
        lww = minimum_filter(np.where(ok, Z, np.inf), size=kw, mode="constant", cval=np.inf)
        wide = np.where(ok & np.isfinite(hw) & np.isfinite(lww), hw - lww, 0.0)
        bad = (rel > STEP_RISE_M) & (rel >= STEP_SHARP * wide) & ~ex
        # never the model's own edge (half a window in)
        bad[:k, :] = bad[-k:, :] = False
        bad[:, :k] = bad[:, -k:] = False
        lab, n = label(bad, structure=np.ones((3, 3)))
        places = []
        for i in range(1, n + 1):
            yy, xx = np.nonzero(lab == i)
            m2 = len(yy) * c * c
            if m2 < STEP_MIN_M2:
                continue
            j = int(np.argmax(rel[yy, xx]))
            xy = lo + (np.array([xx[j], yy[j]]) + 0.5) * c
            ab = frame.to_frame(np.array([[*xy, 0.0]]))[0, :2] if frame is not None else xy
            nodes = np.bincount(top[yy, xx], minlength=len(sub))
            places.append({"ab" if frame is not None else "xy": np.round(ab, 1).tolist(), "m2": round(m2, 2),
                           "rise_m": round(float(rel[yy[j], xx[j]]), 2), "node": sub[int(np.argmax(nodes))][0]})
        places.sort(key=lambda w: -w["m2"] * w["rise_m"])
        out[key] = {"places": len(places), "step_m2": round(sum(p["m2"] for p in places), 2), "worst": places[:20]}
    return out


def check_surfaces(parts, frame=None, limits=None, explain=None):
    """parts: [(node name, V (n, 3) x east / y north / z up, F (m, 3))]; explain: the kerb and structure nodes (same
    form). Returns the report dict."""
    limits = {**LIMITS, **(limits or {})}
    allV = np.vstack([V for _, V, _ in parts])
    lo = allV[:, :2].min(0) - CELL_M
    shape = (np.ceil((allV[:, :2].max(0) - lo) / CELL_M).astype(int) + 2)[::-1]
    rep = {"cell_m": CELL_M, "window_m": WINDOW_M, "bump_m": BUMP_M, "high_m": HIGH_M, "steep_deg": STEEP_DEG, "limits": limits,
           "warn_over": WARN}
    Zs = {}
    for under in (False, True):
        Z = np.full(shape, -np.inf)
        for name, V, F in parts:
            if _hidden(name) != under:
                continue
            ij = ((V[:, :2] - lo) / CELL_M).astype(int)
            np.maximum.at(Z, (ij[:, 1], ij[:, 0]), V[:, 2])
        Zs[under] = np.where(np.isfinite(Z), Z, np.nan)
    # the opening sees all ground (a terrace under a building edge is still compared with the street)
    both = np.fmax(Zs[False], Zs[True])
    opn = _opening(both, int(round(WINDOW_M / CELL_M)) | 1)
    structs = [p for p in (explain or []) if p[0].startswith("struct")]
    sx = explained_mask(structs, lo, shape, CELL_M, 1.0) if structs else np.zeros(shape, bool)
    for under, key in ((False, "surfaces"), (True, "hidden")):
        Z = Zs[under]
        bump = np.where(np.isfinite(Z) & np.isfinite(opn) & ~sx, Z - opn, 0.0)
        sp = bump > BUMP_M
        r = {"cells": int(np.isfinite(Z).sum()), "spike_m2": round(float(sp.sum() * CELL_M ** 2), 1),
             "high_m2": round(float((bump > HIGH_M).sum() * CELL_M ** 2), 1),
             "max_bump_m": round(float(bump.max()), 2) if sp.any() or bump.size else 0.0}
        worst = []
        if sp.any():
            from scipy.ndimage import label

            lab, n = label(sp, structure=np.ones((3, 3)))
            for i in range(1, n + 1):
                yy, xx = np.nonzero(lab == i)
                j = np.argmax(bump[yy, xx])
                xy = lo + (np.array([xx[j], yy[j]]) + 0.5) * CELL_M
                ab = frame.to_frame(np.array([[*xy, 0.0]]))[0, :2] if frame is not None else xy
                worst.append({"ab" if frame is not None else "xy": np.round(ab, 1).tolist(), "m2": float(len(yy) * CELL_M ** 2),
                              "bump_m": round(float(bump[yy[j], xx[j]]), 2), "z": round(float(Z[yy[j], xx[j]]), 2)})
            worst.sort(key=lambda w: -w["bump_m"] * w["m2"])
        r["spikes"] = len(worst)
        r["worst"] = worst[:12]
        # steep faces
        steep, by = 0.0, {}
        for name, V, F in parts:
            if _hidden(name) != under or any(s in name for s in STEPS):
                continue
            t = V[F]
            n_ = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            ln = np.linalg.norm(n_, axis=1)
            ok = ln > 1e-9
            ang = np.degrees(np.arccos(np.clip(np.abs(n_[ok, 2]) / ln[ok], 0, 1)))
            a = float((0.5 * ln[ok])[ang > STEEP_DEG].sum())
            if a > 0.01:
                by[name] = round(a, 2)
                steep += a
        r["steep_m2"] = round(steep, 2)
        r["steep_by_node"] = dict(sorted(by.items(), key=lambda t: -t[1])[:8])
        rep[key] = r
    s = rep["surfaces"]
    rep["z_range_surfaces"] = [round(float(np.nanmin(Zs[False])), 2), round(float(np.nanmax(Zs[False])), 2)]
    rep["failed"] = [k for k in limits if s[k] > limits[k]]
    rep["warnings"] = [k for k in WARN if s[k] > WARN[k]]
    rep["steps"] = step_check(parts, explain, frame)
    if rep["steps"]["surfaces"]["places"]:
        rep["warnings"].append("unexplained_steps")
    return rep


def check_glb(glb_path, frame=None, limits=None):
    return check_surfaces(_surfaces(glb_path), frame, limits, explain=_surfaces(glb_path, EXPLAIN))


def summary(rep):
    s, u = rep["surfaces"], rep["hidden"]
    return (f"terrain: spikes {s['spikes']} ({s['spike_m2']} m2 over {BUMP_M} m, {s['high_m2']} m2 over {HIGH_M} m, max "
            f"{s['max_bump_m']} m above the street ground), "
            f"steep {s['steep_m2']} m2; hidden (under buildings, planting): spikes {u['spikes']} ({u['spike_m2']} m2, max {u['max_bump_m']} m)"
            + (f"; unexplained steps {rep['steps']['surfaces']['places']} places ({rep['steps']['surfaces']['step_m2']} m2"
               f" rising > {STEP_RISE_M} m within {STEP_WINDOW_M} m, no kerb / structure near): "
               + ", ".join(f"{w.get('ab', w.get('xy'))} {w['rise_m']} m" for w in rep["steps"]["surfaces"]["worst"][:10])
               if rep.get("steps", {}).get("surfaces", {}).get("places") else "")
            + (f"; warnings {rep['warnings']}" if rep["warnings"] else "") + (f"; FAILED {rep['failed']}" if rep["failed"] else ""))


if __name__ == "__main__":
    import importlib
    import json
    import sys

    from tools.common import ROOT

    name = sys.argv[1]
    mod = importlib.import_module(f"models.{name}")
    rep = check_glb(ROOT / "out" / name / f"{name}.glb", mod.FRAME, getattr(mod, "TERRAIN_LIMITS", None))
    print(json.dumps(rep, indent=1))
    print(summary(rep))
