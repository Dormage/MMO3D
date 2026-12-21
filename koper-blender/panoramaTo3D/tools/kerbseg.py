"""Kerbs from what the panoramas say the ground is: the edges between road, pavement and green.

    uv run python -m tools.kerbseg <model> [--apply | --replace]

Layer folders from the model file (tools.common.layer_dirs): compares with and --apply adds to its base kerbs layer
(BASE_LAYERS / SHARED / <LAYERS>/base), writes into its own LAYERS (nw-street: nw_street_ground_d, layers_d).

Every panorama was segmented (tools.panoseg: road, sidewalk, terrain, vegetation, ... in its own perspective views, where
the network works well) and the ground view render carries the label of the view that paints each spot
(out/groundview/<area>/edit/labels.png). A kerb is where road meets pavement or green, raised or dropped (a dropped
kerb at a crossing still separates road from pavement, so it is found too, unlike a lidar step); an edging is where
pavement meets green. The label map is cleaned (small specks out, gaps of a few dm bridged), its boundaries traced,
smoothed and then snapped onto the kerb stone's edge in the photo (tools.kerbimage). The lidar only says raised or flush.

Writes out/kerbseg/<area>/: kerbs_seg.json (all traced edges), compare.json (which are missing from the kerbs layer,
which kerbs of the layer no edge supports) and review tiles (labels tinted, layer kerbs yellow, traced edges cyan,
missing ones magenta). --apply adds the missing edges (>= 2 m) to the kerbs layer as kerbs (found_seg_*).
"""
from __future__ import annotations

import argparse
import importlib
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from p3d.area import Area
from tools.common import ROOT, layer_dirs
PX = 0.025
LABEL_REACH = 14.0  # m from the nearest camera
ROAD, SIDE, GREEN = 1, 2, 3
CLASS = {0: ROAD, 1: SIDE, 8: GREEN, 9: GREEN}  # Cityscapes ids -> ours; the rest is unknown (0)
TINT = {ROAD: (200, 60, 60), SIDE: (60, 120, 230), GREEN: (60, 200, 80)}


def colour_fix(cls, rgb, sigma=0.25):
    """Where the photo is plainly green (excess green over ~25 cm), it is green whatever the label: a shaded or
    blurred lawn is "road" to the network now and then."""
    f = cv2.GaussianBlur(rgb.astype(np.float32), (0, 0), sigma / PX)
    exg = (2 * f[..., 1] - f[..., 0] - f[..., 2]) / (f.sum(-1) + 1)
    out = cls.copy()
    out[np.isin(cls, [ROAD, SIDE]) & (exg > 0.08)] = GREEN
    return out


def clean(cls, seen):
    """Majority-filtered classes: specks under ~3 m2 out, small islands (< 6 m2) of one class inside another taken
    over by it, unknown gaps up to ~0.5 m filled from the nearest class."""
    out = np.zeros_like(cls)
    k = int(0.2 / PX) | 1
    for c in (ROAD, SIDE, GREEN):
        m = (cls == c).astype(np.uint8)
        m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((k, k), np.uint8)), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
        lab, n = ndi.label(m)
        if n:
            sizes = ndi.sum(m, lab, range(1, n + 1)) * PX * PX
            m = np.isin(lab, np.nonzero(sizes >= 3.0)[0] + 1)
        out[(m > 0) & (out == 0)] = c
    # mislabelled "road" in a lawn hangs on to the real road by thin necks: cut necks under ~0.8 m, so the patch
    # becomes an island of its own (and is absorbed below); real roads are wider than that
    r_ = int(0.4 / PX)
    road = out == ROAD
    opened = cv2.morphologyEx(road.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r_ + 1, 2 * r_ + 1))) > 0
    lab_r, n_r = ndi.label(opened)
    if n_r:
        sizes_r = ndi.sum(opened, lab_r, range(1, n_r + 1)) * PX * PX
        big = np.isin(lab_r, np.nonzero(sizes_r >= 80.0)[0] + 1)
        grown = ndi.binary_dilation(big, iterations=r_ + 2) & road  # the big roads back to their full outline
        stray = road & ~grown
        out[stray] = 0
        d2, (iy2, ix2) = ndi.distance_transform_edt(out == 0, return_indices=True)
        out[stray] = out[iy2[stray], ix2[stray]]
    # small islands of one class inside another (a patch of "road" on a traffic island): the surrounding class
    for c in (ROAD, SIDE, GREEN):
        lab, n = ndi.label(out == c)
        if not n:
            continue
        sizes = ndi.sum(out == c, lab, range(1, n + 1)) * PX * PX
        # "road" inside a lawn is far, blurred grass mislabelled (a real road reaches some other road); up to 80 m2
        limit = 80.0 if c == ROAD else 6.0
        for i in np.nonzero(sizes < limit)[0] + 1:
            comp = lab == i
            ring = ndi.binary_dilation(comp, iterations=6) & ~comp
            vals = out[ring]
            vals = vals[(vals != 0) & (vals != c)]
            if len(vals) and (out[ring] != c).mean() > 0.9:
                out[comp] = np.bincount(vals).argmax()
    unk = (out == 0) & seen
    d, (iy, ix) = ndi.distance_transform_edt(out == 0, return_indices=True)
    fill = unk & (d * PX < 0.5)
    out[fill] = out[iy[fill], ix[fill]]
    out[~seen] = 0
    return out


def traces(cls, inner, outer, min_len=1.5):
    """Boundary runs of class `inner` where the other side (15 cm outwards) is one of `outer` classes:
    lists of (x, y) pixel points."""
    m = (cls == inner).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    off = 0.15 / PX
    runs = []
    for ctr in cs:
        p = ctr[:, 0, :].astype(float)
        if len(p) < min_len / PX:
            continue
        t = np.gradient(cv2.GaussianBlur(p[:, None, :], (1, 0), sigmaX=0, sigmaY=4)[:, 0, :], axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        n = np.c_[t[:, 1], -t[:, 0]]
        # which side is outside the region: test both normals
        q1 = np.round(p + off * n).astype(int)
        q2 = np.round(p - off * n).astype(int)
        H, W = cls.shape
        v = lambda q: cls[np.clip(q[:, 1], 0, H - 1), np.clip(q[:, 0], 0, W - 1)]
        o1, o2 = v(q1), v(q2)
        other = np.where(o1 != inner, o1, o2)
        good = np.isin(other, outer)
        # runs of consecutive good points
        idx = np.flatnonzero(good)
        if not len(idx):
            continue
        splits = np.flatnonzero(np.diff(idx) > 3) + 1
        for seg in np.split(idx, splits):
            if len(seg) * 1.0 >= min_len / PX:
                runs.append((p[seg], int(np.bincount(other[seg]).argmax())))
    return runs


def supported(sm, rgb, F, T, a0, b0, step=0.25, off=0.3):
    """Pieces (>= 1.5 m) of a traced edge where the two sides differ in the photo or in the lidar height."""
    L = LineString(sm)
    if L.length < 1.5:
        return []
    s = np.arange(0, L.length + 1e-9, step)
    pts = np.asarray([L.interpolate(x).coords[0] for x in s])
    tan = np.gradient(pts, axis=0)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    nl = np.c_[-tan[:, 1], tan[:, 0]]
    f = rgb.astype(np.float32)

    def side(o):
        q = pts + o * nl
        vals = []
        for t_ in (-0.15, 0.0, 0.15):
            qq = q + t_ * tan
            r = np.clip(((qq[:, 1] - b0) / PX).astype(int), 0, f.shape[0] - 1)
            c = np.clip(((qq[:, 0] - a0) / PX).astype(int), 0, f.shape[1] - 1)
            vals.append(f[r, c])
        v = np.mean(vals, 0)
        exg = (2 * v[:, 1] - v[:, 0] - v[:, 2]) / (v.sum(1) + 1)
        return v.mean(1), exg

    l1, g1 = side(off)
    l2, g2 = side(-off)
    w = lambda q: F.to_world(np.c_[q, np.zeros(len(q))])[:, :2]
    dz = np.abs(T(w(pts + off * nl)) - T(w(pts - off * nl)))
    ev = (np.abs(g1 - g2) > 0.06) | (np.abs(l1 - l2) > 18) | (dz > 0.04)
    ev = ndi.median_filter(ev.astype(np.uint8), size=5) > 0  # over ~1 m
    out = []
    idx = np.flatnonzero(ev)
    if not len(idx):
        return out
    for seg in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1):
        if (seg[-1] - seg[0]) * step >= 1.5:
            out.append(pts[seg[0]:seg[-1] + 1])
    return out


def edges_from_piece(sm, kind, inner, other, cls, F, T, a0, b0, edges):
    line = LineString(sm).simplify(0.03)
    if line.length < 1.5:
        return
    w = lambda q_: F.to_world(np.c_[q_, np.zeros(len(q_))])[:, :2]
    q = np.asarray(line.coords)
    pts = np.asarray([line.interpolate(x).coords[0] for x in np.linspace(0, line.length, max(3, int(line.length / 0.25)))])
    tan = np.gradient(pts, axis=0)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    nl = np.c_[-tan[:, 1], tan[:, 0]]
    zl, zr = T(w(pts + 0.3 * nl)).mean(), T(w(pts - 0.3 * nl)).mean()
    # which side is the road / lower class: the left side's class
    ql = pts + 0.3 * nl
    cl = cls[np.clip(((ql[:, 1] - b0) / PX).astype(int), 0, cls.shape[0] - 1), np.clip(((ql[:, 0] - a0) / PX).astype(int), 0, cls.shape[1] - 1)]
    low_left = np.mean(cl == inner) > 0.5
    step = float(zr - zl) if low_left else float(zl - zr)  # how much higher the pavement / green side is
    raised = ("right" if low_left else "left") if step > 0.05 else "none"
    typ = ("barrier" if step > 0.08 else "low" if step > 0.05 else ("dropped" if kind == "kerb" else "edging"))
    closed = line.length > 5 and np.hypot(*(q[0] - q[-1])) < 0.3
    if closed:
        q = np.r_[q[:-1], q[:1]] if np.hypot(*(q[0] - q[-1])) > 1e-6 else q
    edges.append({"kind": kind, "between": ["road" if inner == ROAD else "sidewalk", {SIDE: "sidewalk", GREEN: "green"}[other]],
                  "line": np.round(q, 3).tolist(), "length_m": round(line.length, 2), "step_m": round(step, 3),
                  "raised": raised, "type": typ, "high_side": "right" if low_left else "left", "closed": bool(closed)})


def sections_along(line, high_side, kind, F, T, step=0.5, smooth=2.0, min_len=1.5, absolute=False):
    """Kerb type and height along a traced edge from the lidar (how much higher the high side is, 0.3 m either side):
    barrier > 8 cm, low 4-8 cm, below that dropped (road kerbs) or edging; short pieces merged into their neighbours."""
    L = LineString(line)
    s = np.arange(0, L.length + 1e-9, step)
    pts = np.asarray([L.interpolate(x).coords[0] for x in s])
    tan = np.gradient(pts, axis=0)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    nl = np.c_[-tan[:, 1], tan[:, 0]]
    up = nl if high_side == "left" else -nl
    w = lambda q: F.to_world(np.c_[q, np.zeros(len(q))])[:, :2]
    dz = T(w(pts + 0.3 * up)) - T(w(pts - 0.3 * up))
    if absolute:  # the side is the old layer's word; the size of the step is what is measured here
        dz = np.abs(dz)
    k = max(1, int(smooth / step))
    dz = np.array([np.median(dz[max(0, i - k):i + k + 1]) for i in range(len(dz))])
    flat = "dropped" if kind == "kerb" else "edging"
    typ = np.where(dz > 0.08, "barrier", np.where(dz > 0.04, "low", flat))
    secs = []
    for i, t in enumerate(typ):
        if secs and secs[-1]["type"] == t:
            secs[-1]["to_m"] = float(s[i])
            secs[-1]["dz"].append(dz[i])
        else:
            secs.append({"from_m": float(s[i]), "to_m": float(s[i]), "type": str(t), "dz": [dz[i]]})
    changed = True
    while changed and len(secs) > 1:  # merge short pieces into the longer neighbour
        changed = False
        for i, q in enumerate(secs):
            if q["to_m"] - q["from_m"] < min_len:
                j = i - 1 if i == len(secs) - 1 or (i > 0 and secs[i - 1]["to_m"] - secs[i - 1]["from_m"] >= secs[i + 1]["to_m"] - secs[i + 1]["from_m"]) else i + 1
                a, b = sorted((i, j))
                keep = secs[a] if secs[a]["to_m"] - secs[a]["from_m"] >= secs[b]["to_m"] - secs[b]["from_m"] else secs[b]
                secs[a] = {"from_m": secs[a]["from_m"], "to_m": secs[b]["to_m"], "type": keep["type"], "dz": secs[a]["dz"] + secs[b]["dz"]}
                del secs[b]
                changed = True
                break
    secs[-1]["to_m"] = float(L.length)
    out = []
    for q in secs:
        h = float(np.clip(np.median(q["dz"]), 0.005, 0.25)) if q["type"] != "edging" else 0.02
        out.append({"from_m": round(q["from_m"], 2), "to_m": round(q["to_m"], 2), "type": q["type"], "height_m": round(h, 3)})
    return out


def tidy(line, extent, corner=45.0, cut=0.2):
    """Kerb lines the generator can build: no sharp corners (a vertex turning more than `corner` degrees is cut off `cut` m either side:
    a kerb bends there, it does not fold). Returns a list of lines (the extent can split one)."""
    # (lines that run out of the model are left to the generator, which cuts them at its edge cleanly; cutting them
    # here first left slivers of end caps on the edge)
    g = LineString(line)
    out = []
    for part in getattr(g, "geoms", [g]):
        if not isinstance(part, LineString) or part.length < 1.0:
            continue
        q = np.asarray(part.coords)
        closed = np.allclose(q[0], q[-1])
        res = [q[0]]
        for i in range(1, len(q) - 1):
            a, b, c = q[i - 1], q[i], q[i + 1]
            u, v = b - a, c - b
            nu, nv = np.linalg.norm(u), np.linalg.norm(v)
            if nu < 1e-6 or nv < 1e-6:
                continue
            ang = np.degrees(np.arccos(np.clip(u @ v / (nu * nv), -1, 1)))
            if ang > corner:
                res += [b - u / nu * min(cut, nu / 2), b + v / nv * min(cut, nv / 2)]
            else:
                res.append(b)
        res.append(q[-1] if not closed else res[0])
        res = np.asarray(res)
        if not closed and extent is not None:  # an end just inside the model's edge: run it out past the edge, so
            E0, E1, F0, F1 = extent             # the generator cuts it cleanly (an end cap on the edge is a sliver)
            for i_end, i_in in ((0, 1), (-1, -2)):
                p_ = res[i_end]
                inside = min(p_[0] - E0, E1 - p_[0], p_[1] - F0, F1 - p_[1])
                if -0.05 < inside < 0.3:
                    d_ = p_ - res[i_in]
                    res[i_end] = p_ + d_ / max(np.linalg.norm(d_), 1e-9) * 0.5
        out.append(np.round(res, 3).tolist())
    return out


def replace_layer(K, edges, F, T, extent=None):
    """A new kerbs layer from the traced edges (the old one stays in git)."""
    from shapely.geometry import Polygon

    # join traced pieces that meet end to end (a contour split where a car or a post interrupted it)
    edges = [dict(e) for e in edges]
    joined = True
    while joined:
        joined = False
        for i in range(len(edges)):
            for j in range(len(edges)):
                ei, ej = edges[i], edges[j]
                if i == j or ei.get("closed") or ej.get("closed") or ei["between"] != ej["between"]:
                    continue
                a, b = np.asarray(ei["line"]), np.asarray(ej["line"])
                if np.hypot(*(a[-1] - b[0])) < 0.6:
                    line = np.r_[a, b[1:]]
                    closed = np.hypot(*(line[0] - line[-1])) < 0.6 and LineString(line).length > 5
                    if closed:
                        line[-1] = line[0]
                    edges[i] = {**ei, "line": np.round(line, 3).tolist(), "length_m": round(LineString(line).length, 2), "closed": bool(closed)}
                    del edges[j]
                    joined = True
                    break
            if joined:
                break
    for e in edges:  # nearly closed loops (a gap under a metre where a post interrupted the contour): closed
        q = e["line"]
        if not e.get("closed") and LineString(q).length > 20 and np.hypot(q[0][0] - q[-1][0], q[0][1] - q[-1][1]) < 1.0:
            e["line"] = q + [q[0]]
            e["closed"] = True
    old_rb = next((k for k in K["kerbs"] if k["id"] == "rb_grass"), None)
    rb_c = Polygon(old_rb["line"]).centroid if old_rb else None
    new = []
    for i, e in enumerate(edges):
        secs = sections_along(e["line"], e["high_side"], e["kind"], F, T)
        main = max(secs, key=lambda q: q["to_m"] - q["from_m"])
        raised = "none" if e["kind"] == "edging" and all(q["type"] == "edging" for q in secs) else e["high_side"]
        kid = f"seg_{i + 1}"
        if (rb_c is not None and e.get("closed") and e["between"][1] == "green" and Polygon(e["line"]).area > 100
                and Polygon(e["line"]).centroid.distance(rb_c) < 5):
            kid = "rb_grass"  # the roundabout island (the generator lifts the grass inside it)
        new.append({"id": kid, "type": main["type"], "profile": main["type"], "raised": raised,
                    "height_m": main["height_m"], "line": e["line"], "length_m": e["length_m"], "sections": secs,
                    "material": "concrete", "colour": [172, 172, 166], "confidence": 0.7,
                    "between": e["between"],
                    "evidence": f"tools.kerbseg: edge between {e['between'][0]} and {e['between'][1]} in the panoramas "
                                "(SegFormer-B5 per view, voted over the best views), snapped onto the photo's edge "
                                "(tools.kerbimage); type and height along it from the lidar"})
    # what the segmentation cannot see: raised kerbs between two surfaces it calls the same (a paved traffic island
    # or a cycle path kerb is "road" on both sides). The old layer's kerbs are kept there, but only where no traced
    # edge is within 0.8 m and the lidar shows a real step along them
    traced = unary_union([LineString(e["line"]) for e in edges]).buffer(0.8)
    kept = 0
    for k in K["kerbs"]:
        if len(k["line"]) < 2 or k.get("raised", "none") == "none":
            continue
        rest = LineString(k["line"]).difference(traced)
        for j, part in enumerate(getattr(rest, "geoms", [rest])):
            if not isinstance(part, LineString) or part.length < 2.0:
                continue
            line = np.round(np.asarray(part.coords), 3).tolist()
            secs = sections_along(line, k["raised"], "kerb", F, T, absolute=True)
            if max(q["height_m"] for q in secs) < 0.03:
                continue  # no step in the lidar either: nothing there
            main = max(secs, key=lambda q: q["to_m"] - q["from_m"])
            new.append({**{x: k[x] for x in ("type", "profile", "material", "colour") if x in k}, "id": f"{k['id']}_kept{j + 1}",
                        "raised": k["raised"], "height_m": main["height_m"], "line": line, "length_m": round(part.length, 2),
                        "sections": secs, "confidence": 0.6,
                        "evidence": "kept from the lidar-stepped layer: raised in the lidar where the segmented panoramas see "
                                    "the same surface on both sides (paved island, cycle path kerb)"})
            kept += 1
    if old_rb is not None and not any(k["id"] == "rb_grass" for k in new):
        # the roundabout island's edge was traced only in pieces: keep the old closed ring (the generator lifts the
        # grass inside it) and drop the traced pieces along it
        ring = LineString(old_rb["line"]).buffer(0.8)
        new = [k for k in new if LineString(k["line"]).intersection(ring).length < 0.5 * LineString(k["line"]).length]
        new.append(old_rb)
    if extent is not None:
        tidied = []
        for k in new:
            parts = tidy(k["line"], extent)
            for j, ln in enumerate(parts):
                L_ = LineString(ln)
                q_ = {**k, "line": ln, "length_m": round(L_.length, 2)}
                if len(parts) > 1:
                    q_["id"] = f"{k['id']}_{j + 1}"
                if q_.get("sections"):  # the sections were measured along the whole line: keep those that fit
                    q_["sections"] = [dict(x, to_m=min(x["to_m"], L_.length)) for x in k["sections"] if x["from_m"] < L_.length]
                tidied.append(q_)
        new = tidied
    K["kerbs"] = new
    K["kept_from_lidar_layer"] = kept
    K["source"] = ("traced from the panorama ground view: road / pavement / green edges of the segmented panoramas "
                   "(tools.kerbseg --replace); the lidar-stepped layer it replaces is in git history")
    return K


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py); its LAYERS are written")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--replace", action="store_true", help="make the kerbs layer from the traced edges alone")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    OUT_LAYERS, LAYERS = layer_dirs(mod, write=a.apply or a.replace)  # own (written), base (the lidar-stepped kerbs)
    area = Area(ROOT / mod.AREA)
    F = mod.FRAME
    A0, A1, B0, B1 = mod.EXTENT
    a0, b0 = A0 - 5, B0 - 5
    gv = ROOT / "out" / "groundview" / area.dir.name / "edit"
    lab = np.asarray(Image.open(gv / "labels.png"))
    rgb = np.asarray(Image.open(gv / "groundview.jpg").convert("RGB"))
    seen = lab != 255
    # labels are only trusted near a camera: from far away a shaded lawn is "road" to the network
    from scipy.spatial import cKDTree
    cams = F.to_frame(np.asarray([p.centre for p in area.panos.values()]))[:, :2]
    s10 = 4
    gy, gx = np.mgrid[0:lab.shape[0]:s10, 0:lab.shape[1]:s10]
    dist, _ = cKDTree(cams).query(np.c_[a0 + (gx.ravel() + 0.5) * PX, b0 + (gy.ravel() + 0.5) * PX])
    near = cv2.resize((dist.reshape(gx.shape) < LABEL_REACH).astype(np.uint8), (lab.shape[1], lab.shape[0]),
                      interpolation=cv2.INTER_NEAREST) > 0
    seen &= near
    raw = np.zeros(lab.shape, np.uint8)
    for k, v in CLASS.items():
        raw[lab == k] = v
    # inside the model only (the edge of the model is no kerb)
    yy, xx = np.ogrid[0:lab.shape[0], 0:lab.shape[1]]
    A, B = a0 + (xx + 0.5) * PX, b0 + (yy + 0.5) * PX
    seen &= (A > A0 + 0.3) & (A < A1 - 0.3) & (B > B0 + 0.3) & (B < B1 - 0.3)
    cls = clean(colour_fix(raw, rgb), seen)
    out = ROOT / "out" / "kerbseg" / area.dir.name
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    T = area.terrain
    w = lambda q: F.to_world(np.c_[q, np.zeros(len(q))])[:, :2]
    edges = []
    for inner, outer, kind in ((ROAD, [SIDE, GREEN], "kerb"), (SIDE, [GREEN], "edging")):
        for p, other in traces(cls, inner, outer):
            ab = np.c_[a0 + (p[:, 0] + 0.5) * PX, b0 + (p[:, 1] + 0.5) * PX]
            g = np.exp(-0.5 * (np.arange(-60, 61) / 20.0) ** 2)  # smooth over ~0.5 m: label edges wiggle by a few dm
            g /= g.sum()
            sm = np.c_[np.convolve(np.pad(ab[:, 0], 60, mode="edge"), g, "valid"), np.convolve(np.pad(ab[:, 1], 60, mode="edge"), g, "valid")]
            # keep only where the photo itself shows two different surfaces either side (colour / brightness) or
            # the lidar a step: a label edge across a uniform lawn or asphalt is the network's, not the ground's
            pieces = supported(sm, rgb, F, T, a0, b0)
            for piece in pieces:
                edges_from_piece(piece, kind, inner, other, cls, F, T, a0, b0, edges)
            continue
    (out / "kerbs_seg.json").write_text(json.dumps(edges, indent=0))
    # compare with the kerbs layer
    K = json.loads((LAYERS / "kerbs.json").read_text())
    layer = unary_union([LineString(k["line"]) for k in K["kerbs"] if len(k["line"]) > 1])
    found = unary_union([LineString(e["line"]) for e in edges]) if edges else None
    missing = []
    for e in edges:
        rest = LineString(e["line"]).difference(layer.buffer(0.6))
        for part in getattr(rest, "geoms", [rest]):
            if isinstance(part, LineString) and part.length >= 2.0:
                missing.append({**e, "line": np.round(np.asarray(part.coords), 3).tolist(), "length_m": round(part.length, 2)})
    seen_poly = None
    unsupported = []
    for k in K["kerbs"]:
        if len(k["line"]) < 2 or found is None:
            continue
        L = LineString(k["line"])
        far = L.difference(found.buffer(0.8))
        lost = sum(p.length for p in getattr(far, "geoms", [far]) if isinstance(p, LineString))
        if lost > 0.5 * L.length and L.length > 2:
            unsupported.append({"id": k["id"], "type": k["type"], "length_m": round(L.length, 1), "unsupported_m": round(lost, 1)})
    (out / "compare.json").write_text(json.dumps({"missing": missing, "unsupported": unsupported}, indent=1))
    # review tiles
    im = rgb.copy().astype(np.float32)
    for c, col in TINT.items():
        m = cls == c
        im[m] = im[m] * 0.65 + np.array(col) * 0.35
    im = Image.fromarray(im.astype(np.uint8))
    dr = ImageDraw.Draw(im)
    Q = lambda line: [((x - a0) / PX, (y - b0) / PX) for x, y in line]
    for k in K["kerbs"]:
        if len(k["line"]) > 1:
            dr.line(Q(k["line"]), fill=(255, 220, 0), width=3)
    for e in edges:
        dr.line(Q(e["line"]), fill=(0, 255, 255), width=2)
    for e in missing:
        dr.line(Q(e["line"]), fill=(255, 0, 220), width=4)
    tp = int(20 / PX)
    for y in range(0, im.height, tp):
        for x in range(0, im.width, tp):
            if seen[y:y + tp, x:x + tp].mean() > 0.05:
                im.crop((x, y, x + tp, y + tp)).save(out / "tiles" / f"{a0 + x * PX:+.0f}_{b0 + y * PX:+.0f}.jpg", quality=85)
    print(f"{len(edges)} edges traced ({sum(e['length_m'] for e in edges):.0f} m); missing from the layer: {len(missing)} "
          f"({sum(e['length_m'] for e in missing):.0f} m); layer kerbs no edge supports: {len(unsupported)}; {out}")
    for u in unsupported:
        print("  unsupported:", u)
    if a.replace:
        K = replace_layer(K, edges, F, T, extent=(A0, A1, B0, B1))
        OUT_LAYERS.mkdir(parents=True, exist_ok=True)
        (OUT_LAYERS / "kerbs.json").write_text(json.dumps(K, indent=1, ensure_ascii=False))
        print(f"kerbs layer replaced: {len(K['kerbs'])} kerbs, {sum(k['length_m'] for k in K['kerbs']):.0f} m")
        return
    if a.apply:
        for i, e in enumerate(missing):
            K["kerbs"].append({"id": f"found_seg_{i + 1}", "type": e["type"], "profile": e["type"], "raised": e["raised"],
                               "height_m": e["step_m"], "line": e["line"], "length_m": e["length_m"],
                               "sections": [{"from_m": 0.0, "to_m": e["length_m"], "type": e["type"], "height_m": e["step_m"]}],
                               "material": "concrete", "colour": [172, 172, 166], "confidence": 0.6,
                               "evidence": f"tools.kerbseg: edge between {e['between'][0]} and {e['between'][1]} in the "
                                           "segmented panoramas; lidar only for raised / flush"})
        (OUT_LAYERS / "kerbs.json").write_text(json.dumps(K, indent=1, ensure_ascii=False))
        print(f"added {len(missing)} kerbs to the layer")


if __name__ == "__main__":
    main()
