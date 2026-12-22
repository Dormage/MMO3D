"""Road paint and ground decals as flat 2D meshes cut to the ground mesh (docs/integration.md, "Road markings").

Every marking polygon is clipped, in plan, against each ground triangle it overlaps; each piece is laid in the
plane of its triangle and raised `lift` (1 mm) along that triangle's normal. No thickness, no side walls. The
viewer (and 3dkp) give paint materials a depth offset, so 1 mm is enough. Paint materials are named `paint_*`,
decals `paint_decal_*`; after export `tag_paint_glb` writes `extras: {"paint": true[, "decal": true]}` on them.

Pieces:
    idx = GroundIndex(V, F)                      # ground mesh in the builder's world frame (x, y, z up)
    items = markings_from_layer(markings_json, extent=EXTENT)     # [{"id", "geom" (a, b), "material", ...}]
    pieces = drape(idx, F, [it["geom"] for it in items], frame=FRAME)   # one Piece per polygon

Whole layer into a Builder (kit.Builder or variant_b GroundB), after all ground surfaces are built:
    rep = add_paint(B, layers, extent=EXTENT, exclude=kerb_tops_ab)   # registers materials, drapes, appends
    B.export(glb); tag_paint_glb(glb)
    find_overlaps(overlap_view(B))      # the ground's overlap check without paint (paint is +1 mm on purpose)
    find_overlaps(paint_view(B))        # paint against paint: must be 0 (markings never overlap each other)

`python -m p3d.paint` runs the self-test.
"""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely
import shapely.affinity
from PIL import Image
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import substring, unary_union

from .textures import _img, _periodic_noise

# ================================================================================================ geometry
MIN_PIECE = 1e-7  # m², pieces smaller than this are dropped (clipping slivers)


def _polys(g):
    """The polygons of any geometry (Polygon, MultiPolygon, collections), non-empty only."""
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if hasattr(g, "geoms"):
        return [p for q in g.geoms for p in _polys(q)]
    return []


def _mp(g):
    p = _polys(g)
    return MultiPolygon(p) if len(p) != 1 else p[0]


class GroundIndex:
    """The ground mesh's triangles in plan, with planes and an STRtree, built once and reused for every drape.

    vertices (N, 3) and faces (M, 3) in the world frame of the builder (x, y horizontal, z up). Triangles that are
    (nearly) vertical (|n_z| < min_nz: kerb faces, walls) are left out: paint does not go on them.
    """

    def __init__(self, vertices, faces, min_nz=0.3):
        V = np.asarray(vertices, float)
        F = np.asarray(faces, np.int64).reshape(-1, 3)
        T = V[F]  # (M, 3, 3)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        L = np.linalg.norm(n, axis=1)
        ok = L > 1e-12
        n[ok] /= L[ok, None]
        n[n[:, 2] < 0] *= -1  # upward normals, whatever the winding
        keep = ok & (np.abs(n[:, 2]) >= min_nz)
        self.ids = np.nonzero(keep)[0]  # index into the caller's faces
        self.T, self.n = T[keep], n[keep]
        self.d = np.einsum("ij,ij->i", self.n, self.T[:, 0])
        rings = np.concatenate([self.T[:, :, :2], self.T[:, :1, :2]], axis=1)
        self.tris = shapely.polygons(rings)
        self.tree = shapely.STRtree(self.tris)
        self.zc = self.T[:, :, 2].mean(1)

    def z_on(self, k, xy):
        """Height of plan points xy on the plane of (local) triangle k."""
        nx, ny, nz = self.n[k]
        return (self.d[k] - nx * xy[:, 0] - ny * xy[:, 1]) / nz


@dataclass
class Piece:
    """A draped polygon: world vertices (already lifted), faces (wound so they face up), the ground triangle each
    face lies on (index into the faces given to GroundIndex) and the plan position of every vertex before the lift
    (world x, y: the metric UVs)."""
    xyz: np.ndarray
    faces: np.ndarray
    tri: np.ndarray
    xy: np.ndarray

    @property
    def area(self):
        p = self.xy[self.faces]
        e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
        return float(0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum())


def _to_world_geom(g, frame):
    if frame is None:
        return g
    o, u, v = frame.o, frame.u, frame.v
    # (a, b) -> x, y = o + a u + b v  (an affine map with determinant -1: the frame is mirrored)
    return shapely.affinity.affine_transform(g, [u[0], v[0], u[1], v[1], o[0], o[1]])


def drape(vertices, faces=None, polygons=(), lift=0.001, frame=None, topmost=None):
    """Cut every polygon along the ground triangles and lay each piece in its triangle's plane, `lift` metres
    above it along the triangle's normal.

    vertices/faces: the ground mesh (world frame), or pass a GroundIndex as `vertices` (faces ignored) to reuse it.
    polygons: shapely Polygons/MultiPolygons; in the model frame (a, b) when `frame` is given (converted as
    Frame.to_world does), else in world x, y. Returns one Piece per polygon (None where it misses the mesh).
    topmost: where ground triangles overlap in plan (two layers), paint goes only on the highest one; None
    detects it per polygon (areas of the pieces add up to more than the polygon), True/False forces it.
    """
    idx = vertices if isinstance(vertices, GroundIndex) else GroundIndex(vertices, faces)
    out = []
    for g in polygons:
        g = _to_world_geom(g, frame)
        g = shapely.make_valid(g) if not g.is_valid else g
        g = _mp(g)
        if g.is_empty or g.area < MIN_PIECE:
            out.append(None)
            continue
        cand = idx.tree.query(g, predicate="intersects")
        if len(cand) == 0:
            out.append(None)
            continue
        cuts = shapely.intersection(g, idx.tris[cand])
        areas = shapely.area(cuts)
        use_top = topmost if topmost is not None else areas.sum() > g.area * (1 + 1e-6) + 1e-9
        if use_top:  # resolve plan overlaps: highest triangle first, the rest only gets what is left
            order = np.argsort(-idx.zc[cand])
            rest, kept, cs = g, [], []
            for j in order:
                if rest.is_empty:
                    break
                c = rest.intersection(idx.tris[cand[j]])
                if c.area > MIN_PIECE:
                    kept.append(cand[j])
                    cs.append(c)
                    rest = rest.difference(idx.tris[cand[j]])
            cand, cuts, areas = np.array(kept, int), np.array(cs, object), np.array([c.area for c in cs])
        sel = areas > MIN_PIECE
        cand, cuts = cand[sel], cuts[sel]
        XYZ, FF, TT, XY = [], [], [], []
        base = 0
        for k, c in zip(cand, cuts):
            for p in _polys(c):
                if p.area < MIN_PIECE:
                    continue
                tri = shapely.constrained_delaunay_triangles(p)
                tl = [t for t in tri.geoms if t.area > 1e-12]
                if not tl:
                    continue
                P = np.array([t.exterior.coords[:3] for t in tl])  # (m, 3, 2)
                xy, inv = np.unique(P.reshape(-1, 2), axis=0, return_inverse=True)
                f = inv.reshape(-1, 3)
                z = idx.z_on(k, xy)
                xyz = np.c_[xy, z] + lift * idx.n[k]
                # wind so every face's normal points up (same side as the ground normal)
                a, b, cc = xyz[f[:, 0]], xyz[f[:, 1]], xyz[f[:, 2]]
                flip = np.cross(b - a, cc - a) @ idx.n[k] < 0
                f[flip] = f[flip][:, ::-1]
                XYZ.append(xyz), XY.append(xy), FF.append(f + base), TT.append(np.full(len(f), idx.ids[k]))
                base += len(xy)
        if not FF:
            out.append(None)
            continue
        out.append(Piece(np.concatenate(XYZ), np.concatenate(FF), np.concatenate(TT), np.concatenate(XY)))
    return out


# ================================================================================================ markings
WEAR_BUCKETS = ((0.25, ""), (0.45, "_worn"), (9.0, "_faded"))  # (upper wear, suffix): three textures per colour
CONDITION_WEAR = {"new": 0.05, "good": 0.1, "fair": 0.3, "worn": 0.5, "faded": 0.7, "ghost": 0.85, "poor": 0.6}
PAINT_COLOURS = {"white": (236, 236, 230), "yellow": (228, 182, 46), "red": (186, 58, 48), "blue": (40, 92, 168)}
DEFAULT_WEAR = 0.15


def wear_of(m, default=DEFAULT_WEAR):
    """Wear 0 (new) .. 1 (gone) from the layer: "wear" if given, else "condition" as a word or a number."""
    if m.get("wear") is not None:
        return float(m["wear"])
    c = m.get("condition")
    if isinstance(c, (int, float)):
        return float(c)
    if isinstance(c, str):
        for k, v in CONDITION_WEAR.items():
            if k in c.lower():
                return v
    return default


def colour_of(m):
    c = m.get("colour", m.get("color", "white"))
    if isinstance(c, str):
        return c.lower() if c.lower() in PAINT_COLOURS else "white"
    return "white"  # measured RGB on a marking is the shaded look; paint colour names only


def paint_material(colour, wear):
    """Material name for a paint colour and wear: paint_white, paint_white_worn, paint_white_faded, paint_yellow..."""
    for top, suf in WEAR_BUCKETS:
        if wear <= top:
            return f"paint_{colour}{suf}"


def _line(line, width, join="mitre"):
    return LineString(line).buffer(width / 2, cap_style="flat", join_style=join, mitre_limit=2.0)


def _dashed(line, width, dash, gap, phase=0.0):
    L = LineString(line)
    out, s = [], phase % (dash + gap) - (dash + gap)
    while s < L.length:
        s0, s1 = max(0.0, s), min(L.length, s + dash)
        if s1 - s0 > 0.05:
            out.append(substring(L, s0, s1).buffer(width / 2, cap_style="flat", join_style="mitre", mitre_limit=2.0))
        s += dash + gap
    return out


def _dashes_at(line, width, dash, centres):
    L = LineString(line)
    out = []
    for c in centres:
        s0, s1 = max(0.0, c - dash / 2), min(L.length, c + dash / 2)
        if s1 - s0 > 0.05:
            out.append(substring(L, s0, s1).buffer(width / 2, cap_style="flat", join_style="mitre", mitre_limit=2.0))
    return out


def _zebra(start, end, length, stripe=0.5, gap=0.5):
    p0, p1 = np.asarray(start, float), np.asarray(end, float)
    D = np.linalg.norm(p1 - p0)
    d = (p1 - p0) / D
    n = np.array([-d[1], d[0]])
    out, s = [], 0.0
    while s + stripe <= D + 1e-6:
        q0, q1 = p0 + d * s, p0 + d * (s + stripe)
        out.append(Polygon([q0 - n * length / 2, q1 - n * length / 2, q1 + n * length / 2, q0 + n * length / 2]))
        s += stripe + gap
    return out


def _squares(start, end, size=0.5, gap=0.5):
    p0, p1 = np.asarray(start, float), np.asarray(end, float)
    D = np.linalg.norm(p1 - p0)
    d = (p1 - p0) / D
    n = np.array([-d[1], d[0]])
    out, s, h = [], 0.0, size / 2
    while s + size <= D + 1e-6:
        q = p0 + d * (s + h)
        out.append(Polygon([q - d * h - n * h, q + d * h - n * h, q + d * h + n * h, q - d * h + n * h]))
        s += size + gap
    return out


def arrow_polygon(tip, direction, length=5.0, kind="straight", shaft_w=0.15, head_w=0.45):
    """Lane arrow as groundkit draws it (kind straight/left/right/straight_left/straight_right; 'left' is the +n
    side, n = (-d_b, d_a)), tip at `tip`. Scales down for short arrows (cycle-path arrows ~1.6 m)."""
    t = np.asarray(tip, float)
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    n = np.array([-d[1], d[0]])
    k = min(1.0, length / 4.0)
    shaft_w, head_w = shaft_w * max(k, 0.5), head_w * max(k, 0.4)
    P = lambda along, across: t + d * along + n * across
    head = min(1.5, length * 0.3)
    ps = []
    if kind in ("straight", "straight_left", "straight_right"):
        ps.append([P(-length, -shaft_w), P(-head, -shaft_w), P(-head, shaft_w), P(-length, shaft_w)])
        ps.append([P(0, 0), P(-head, -head_w), P(-head, head_w)])
    for kk, sgn in (("left", 1), ("right", -1)):
        if kind.endswith(kk):
            b = -length * 0.55
            ps.append([P(b - 0.15, 0), P(b + 0.15, 0), P(b + 0.15, sgn * 1.0), P(b - 0.15, sgn * 1.0)])
            ps.append([P(b, sgn * 1.6), P(b - 0.5, sgn * 0.9), P(b + 0.5, sgn * 0.9)])
            if kind == kk:
                ps.append([P(-length, -shaft_w), P(b + 0.15, -shaft_w), P(b + 0.15, shaft_w), P(-length, shaft_w)])
    return unary_union([Polygon(p).buffer(0) for p in ps])


# The elongated lane arrow stencil (Slovenia, ~5 m), metres; u forward from the tail, v toward the turn side.
# Fitted to all straight+turn arrows of nw-street at once by tools.arrowfit; head / shaft also used for straight ones.
TURN_ARROW_SHAPE = {
    "head_len": 1.782, "head_w": 0.859, "shaft_w": 0.169,  # straight part: head triangle and shaft
    "band_u0": 0.0, "band_len": 1.259, "band_fwd": 0.594, "band_v": 0.625,  # band from the shaft at the tail, diagonal
    "th_back_u": 0.174, "th_top_u": 1.345, "th_top_v": 1.024, "th_tip_u": 2.575, "th_tip_v": 0.765,  # the turn head
}


def straight_arrow_polygon(tip, direction, length, shape=None):
    """Straight lane arrow: head triangle + shaft, sizes from the stencil."""
    s = {**TURN_ARROW_SHAPE, **(shape or {})}
    t = np.asarray(tip, float)
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    n = np.array([-d[1], d[0]])
    P = lambda u, v: t + d * (u - length) + n * v  # u from the tail
    hl, hw, sw = s["head_len"], s["head_w"] / 2, s["shaft_w"] / 2
    return unary_union([Polygon([P(0, -sw), P(length - hl + 0.02, -sw), P(length - hl + 0.02, sw), P(0, sw)]),
                        Polygon([P(length, 0), P(length - hl, -hw), P(length - hl, hw)])]).buffer(0)


def turn_arrow_polygon(tip, direction, length, side="right", shape=None):
    """Straight + turn lane arrow, the elongated stencil: straight arrow plus a band rising diagonally from the
    tail to the turn side, ending in a turn head that points forward-outward. side 'right' is n = (-d_b, d_a)
    (right of travel in the model frame, which is mirrored), 'left' the other."""
    s = {**TURN_ARROW_SHAPE, **(shape or {})}
    t = np.asarray(tip, float)
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    n = np.array([-d[1], d[0]]) * (1 if side == "right" else -1)
    P = lambda u, v: t + d * (u - length) + n * v
    u0, bl, bf, bv = s["band_u0"], s["band_len"], s["band_fwd"], s["band_v"]
    band = Polygon([P(u0, 0), P(u0 + bl, 0), P(u0 + bl + bf, bv + 0.02), P(u0 + bf, bv + 0.02)])
    head = Polygon([P(s["th_back_u"], bv), P(s["th_top_u"], s["th_top_v"]), P(s["th_tip_u"], s["th_tip_v"]),
                    P(u0 + bl + bf, bv)])
    g = unary_union([straight_arrow_polygon(tip, direction, length, s), band.buffer(0), head.buffer(0)]).buffer(0.002).buffer(-0.002)
    return max(getattr(g, "geoms", [g]), key=lambda p: p.area)


def bicycle_polygon(centre, direction, size=(1.0, 1.6), stroke=0.06):
    """Bicycle pictogram (side view) lying on the ground: `size` = (across, along) the path, the bicycle's front
    toward `direction`. Two wheel rings and the frame as strokes."""
    c = np.asarray(centre, float)
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    n = np.array([-d[1], d[0]])
    W, H = size[1], size[0]  # bicycle length along the path, height across it
    r = 0.3 * W * 0.62
    P = lambda x, y: c + d * (x * W) + n * (y * H)  # x -0.5..0.5 along, y -0.5..0.5 across ("up" = +n)
    rear, front = P(-0.31, -0.18), P(0.31, -0.18)
    crank, seat, bar_l, bar_r = P(-0.02, -0.18), P(-0.12, 0.22), P(0.2, 0.2), P(0.24, 0.32)
    seat_top, saddle0, saddle1 = P(-0.14, 0.3), P(-0.24, 0.3), P(-0.05, 0.3)
    parts = [Point(rear).buffer(r, 24).difference(Point(rear).buffer(r - stroke, 24)),
             Point(front).buffer(r, 24).difference(Point(front).buffer(r - stroke, 24))]
    for a, b in ((rear, crank), (crank, seat), (seat, rear), (seat, bar_l), (crank, bar_l), (bar_l, front),
                 (bar_l, bar_r), (seat, seat_top), (saddle0, saddle1)):
        parts.append(LineString([a, b]).buffer(stroke / 2, cap_style="round", quad_segs=3))
    return unary_union(parts)


def hatch_polygons(outline, angle_deg=45.0, spacing=1.0, width=0.3, border=0.0):
    """Hatched island: border band inside the outline plus parallel bars at angle_deg (from +a) clipped to the
    inside of the border."""
    P = Polygon(outline).buffer(0)
    out = []
    inner = P.buffer(-border, join_style="mitre") if border else P
    if border:
        out.append(P.difference(inner))
    ang = np.radians(angle_deg)
    dv, nv = np.array([np.cos(ang), np.sin(ang)]), np.array([-np.sin(ang), np.cos(ang)])
    c = np.array(P.centroid.coords[0])
    R = np.hypot(*(np.array(P.bounds[2:]) - P.bounds[:2]))
    for k in np.arange(-R, R, spacing):
        bar = LineString([c + nv * k - dv * R, c + nv * k + dv * R]).buffer(width / 2, cap_style="flat")
        g = bar.intersection(inner)
        if not g.is_empty and g.area > 0.02:
            out.append(g)
    return out


def marking_geom(m):
    """Shapely geometry (model frame a, b) of one marking of markings.json, or None for unknown types."""
    t = m["type"]
    w = m.get("width", 0.12)
    if t == "line":
        return _line(m["line"], w)
    if t == "dashed":
        return unary_union(_dashed(m["line"], w, m["dash"], m["gap"], m.get("phase", 0.0)))
    if t == "dashes":  # measured dash centres along one fitted line
        if m.get("line") and m.get("centres_s") and m.get("dash"):
            return unary_union(_dashes_at(m["line"], w, m["dash"], m["centres_s"]))
        return unary_union([Polygon(p).buffer(0) for p in m.get("dashes", [])])
    if t == "zebra":
        return unary_union(_zebra(m["start"], m["end"], m["length"], m.get("stripe", 0.5), m.get("gap", 0.5)))
    if t == "squares":
        return unary_union(_squares(m["start"], m["end"], m.get("size", 0.5), m.get("gap", 0.5)))
    if t == "arrow":
        return arrow_polygon(m["tip"], m["direction"], m.get("length", 5.0), m.get("kind", "straight"))
    if t == "polygon":
        sym = m.get("symbol") or {}
        if sym.get("kind", "").startswith("bicycle"):  # pictogram instead of its hull
            bk = sym.get("bicycle", {})
            g = [bicycle_polygon(bk.get("centre", sym.get("centre")), sym.get("path_direction", [1, 0]),
                                 bk.get("size_m", (1.0, 1.6)))]
            if sym.get("arrow"):
                a = sym["arrow"]
                g.append(arrow_polygon(a["tip"], a["direction"], a.get("length", 1.6), a.get("kind", "straight")))
            return unary_union(g)
        return Polygon(m["outline"]).buffer(0)
    if t == "hatch":
        return unary_union(hatch_polygons(m["outline"], m.get("angle_deg", 45.0), m.get("spacing", 1.0),
                                          m.get("width", 0.3), m.get("border", 0.0)))
    if t == "triangle_outline":
        o = Polygon(m["outline"]).buffer(0)
        return o.difference(o.buffer(-m.get("width", 0.3), join_style="mitre"))
    return None


def markings_from_layer(markings_json, extent=None, drop=(), min_confidence=0.4, exclude=None, text=True,
                        no_overlap=True):
    """Every marking of markings.json (dict or path) as shapely polygons in the model frame (a, b).

    Returns a list of {"id", "type", "geom", "material", "colour", "wear"}; geom is clipped to `extent`
    (a0, a1, b0, b1), minus `exclude` (e.g. kerb tops and footways: paint never runs onto them), and, with
    no_overlap, minus every marking before it (so paint never overlaps paint). Items whose id or group is in
    `drop`, or whose confidence is below min_confidence (the bicycle hull at 0.35), are left out. Road text
    (markings_json["text"]) is added with `text` (letters from p3d.variant_b.gen.text_polys).
    """
    mk = json.loads(Path(markings_json).read_text()) if isinstance(markings_json, (str, Path)) else markings_json
    drop = set(drop)
    clip = box(extent[0], extent[2], extent[1], extent[3]) if extent is not None else None
    out, used = [], Polygon()
    items = list(mk.get("markings", []))
    if text:
        for i, tx in enumerate(mk.get("text", [])):
            items.append({**tx, "type": "text", "id": tx.get("id", f"text_{i}_{tx['text']}")})
    for m in items:
        if m.get("id") in drop or m.get("group") in drop:
            continue
        if m.get("confidence") is not None and m["confidence"] < min_confidence:
            continue
        if m["type"] == "text":
            from .variant_b.gen import text_polys

            g = unary_union(text_polys(m["text"], m["at"], m["direction"], m.get("size", (1.8, 1.6))))
        else:
            g = marking_geom(m)
        if g is None or g.is_empty:
            continue
        if clip is not None:
            g = g.intersection(clip)
        if exclude is not None:
            g = g.difference(exclude)
        if no_overlap and not used.is_empty:
            g = g.difference(used)
        g = _mp(g)
        if g.is_empty or g.area < 1e-4:
            continue
        if no_overlap:
            used = unary_union([used, g])
        wear, col = wear_of(m), colour_of(m)
        out.append({"id": m.get("id"), "type": m["type"], "group": m.get("group"), "geom": g,
                    "material": paint_material(col, wear), "colour": col, "wear": wear})
    return out


# ================================================================================================ decals
COVER_KINDS = ("manhole", "service_cover", "grate", "valve")


def _decal_material(it):
    kind, shape = it.get("kind"), it.get("shape", "round")
    mat = str(it.get("material", ""))
    if kind == "grate":
        return "paint_decal_five" if mat == "five_holes" else "paint_decal_grate"
    if kind == "valve":
        return "paint_decal_valve"
    if "white" in mat:
        ring = "_whitering"
    elif "concrete" in mat:
        ring = "_ring"
    else:
        ring = ""
    grated = "_grated" if "grated" in mat else ""
    k = "manhole" if kind == "manhole" else "cover"
    return f"paint_decal_{k}_{'round' if shape == 'round' else 'square' if shape == 'square' else 'rect'}{ring}{grated}"


SURROUND = {"": 0.04, "_ring": 0.12, "_whitering": 0.12}  # surround width, metres beyond the iron


def cover_decals(furniture_json, extent=None):
    """Manholes, service covers, grates and valves of furniture.json as decal footprints in the model frame.

    Returns [{"id", "kind", "geom", "material", "centre", "axes" (u, v unit vectors), "half" (hu, hv)}]; the
    footprint includes the frame and concrete surround; "fit" UVs come from decal_uv(item). Rect/square covers
    are aligned with the a axis unless the item has "heading_deg" (0 = +a).
    """
    fj = json.loads(Path(furniture_json).read_text()) if isinstance(furniture_json, (str, Path)) else furniture_json
    clip = box(extent[0], extent[2], extent[1], extent[3]) if extent is not None else None
    out = []
    for it in fj.get("items", []):
        if it.get("kind") not in COVER_KINDS:
            continue
        mat = _decal_material(it)
        ring = next((r for r in ("_whitering", "_ring") if r in mat), "")
        s = it.get("size_m", 0.6)
        sw, sh = (float(s[0]), float(s[1])) if isinstance(s, (list, tuple)) else (float(s), float(s))
        sur = SURROUND[ring] if it["kind"] not in ("grate",) else 0.05
        hu, hv = sw / 2 + sur, sh / 2 + sur
        ang = np.radians(it.get("heading_deg", 0.0))
        u = np.array([np.cos(ang), np.sin(ang)])
        v = np.array([-u[1], u[0]])
        c = np.asarray(it["at"], float)
        if it.get("shape", "round") == "round" and it["kind"] != "grate":
            g = Point(c).buffer(hu, 24)
            hv = hu
        else:
            g = Polygon([c - u * hu - v * hv, c + u * hu - v * hv, c + u * hu + v * hv, c - u * hu + v * hv])
        if clip is not None:
            g = g.intersection(clip)
        if g.is_empty:
            continue
        out.append({"id": it.get("id"), "kind": it["kind"], "geom": g, "material": mat, "centre": c, "axes": (u, v),
                    "half": (hu, hv), "iron": (sw / 2, sh / 2), "colour": it.get("colour", (90, 85, 80))})
    return out


def defect_decals(surfaces_json, extent=None, kinds=("crack", "crack_network", "pothole"), width=0.03):
    """Sealed cracks (thin dark bands that wander a few cm, networks branch) and repaired potholes (dark patches)
    from surfaces.json "defects", as decal footprints in the model frame (material paint_decal_crack / _patch)."""
    from .variant_b.gen import blob, crack_geom

    sj = json.loads(Path(surfaces_json).read_text()) if isinstance(surfaces_json, (str, Path)) else surfaces_json
    clip = box(extent[0], extent[2], extent[1], extent[3]) if extent is not None else None
    out = []
    for i, d in enumerate(sj.get("defects", [])):
        t = d.get("type") or d.get("kind")
        if t not in kinds:
            continue
        if t in ("crack", "crack_network") and d.get("line"):
            g = crack_geom(d["line"], width, seed=100 + i, network=(t == "crack_network"))
            mat = "paint_decal_crack"
        elif t == "pothole" and d.get("at"):
            r = float(d.get("size", 0.4)) / 2 if not isinstance(d.get("size"), str) else 0.2
            g = blob(d["at"], r * 1.2, r, seed=200 + i, amp=0.12)
            mat = "paint_decal_patch"
        else:
            continue
        if clip is not None:
            g = g.intersection(clip)
        g = _mp(g)
        if not g.is_empty:
            out.append({"id": f"defect_{i}_{t}", "kind": t, "geom": g, "material": mat})
    return out


def decal_uv(item, frame=None):
    """UV function for a cover decal: world (or frame) x, y -> 0..1 over the decal's box (u along its first axis)."""
    c, (u, v), (hu, hv) = item["centre"], item["axes"], item["half"]

    def f(xy):
        ab = frame.to_frame(np.c_[xy, np.zeros(len(xy))])[:, :2] if frame is not None else np.asarray(xy)
        q = ab - c
        return np.c_[(q @ u) / (2 * hu) + 0.5, (q @ v) / (2 * hv) + 0.5]

    return f


# ================================================================================================ textures
def paint_texture(colour=(236, 236, 230), wear=0.15, n=512, seed=27):
    """Tiling RGBA paint texture (world-space UVs; the material's tile sets metres per repeat). Alpha is the paint
    left on the asphalt: worn paint loses its film first on the aggregate tops (fine speckle), then in blotches
    (wheel scuffs). RGB is the daylight paint colour with a slight bead/grime mottle."""
    rng = np.random.default_rng(seed + int(wear * 100))
    blot = _periodic_noise(n, 1.6, seed)  # blotches ~ tile size / 4
    fine = _periodic_noise(n, 0.4, seed + 1)  # aggregate-scale speckle
    m = 0.55 * blot + 0.45 * fine
    thr = np.quantile(m, np.clip(wear * 0.9, 0.0, 0.95))  # wear = share of the area where the film is gone
    a = np.clip((m - thr) / 0.25, 0, 1)
    alpha = (a * 255).astype(np.uint8)
    mott = 1 + 0.025 * _periodic_noise(n, 1.2, seed + 2) - 0.05 * np.clip(-blot, 0, 2) * wear
    rgb = np.clip(np.asarray(colour, float)[None, None, :] * mott[..., None], 0, 255)
    rgb = np.round(rgb / 2) * 2  # coarse steps keep the PNG small
    im = _img(np.dstack([rgb, alpha]).astype(np.uint8), relief=0.0012, height=0.5 + 0.5 * a + 0.03 * rng.normal(size=(n, n)))
    return im


def cover_texture(material, colour=(90, 85, 80), n=256, seed=31):
    """Opaque texture over the decal's box for a cover material name (see _decal_material): cast iron lid with
    its pattern (waffle for manholes, chequer for covers, bars for grates, small lid with grip for valves), a
    raised iron frame, and the surround (dark asphalt joint, concrete ring or white concrete ring)."""
    rng = np.random.default_rng(seed + sum(map(ord, material)))
    yy, xx = (np.mgrid[0:n, 0:n] + 0.5) / n - 0.5  # -0.5..0.5 over the box
    iron = np.asarray(colour, float)
    ring = "_whitering" if "_whitering" in material else "_ring" if "_ring" in material else ""
    round_ = "_round" in material or material.endswith("valve")
    sur = 0.05 if material.endswith("grate") else SURROUND[ring]
    # iron fraction of the half box (approx.: sizes 0.35-0.7 m)
    size = 0.35 if material.endswith("valve") else 0.6
    k = (size / 2) / (size / 2 + sur)
    if round_:
        r = np.hypot(xx, yy) * 2  # 0 at centre, 1 at the box edge
        lid, frame_ = r < k * 0.9, (r >= k * 0.9) & (r < k)
        inside = r < k
    else:
        q = np.maximum(np.abs(xx), np.abs(yy)) * 2
        lid, frame_ = q < k * 0.92, (q >= k * 0.92) & (q < k)
        inside = q < k
    h = np.full((n, n), 0.4)
    img = np.empty((n, n, 3))
    surround = {"": (62, 62, 63), "_ring": (150, 147, 140), "_whitering": (214, 212, 204)}[ring]
    img[:] = surround
    img *= (1 + 0.05 * rng.normal(size=(n, n, 1)))
    if material.endswith("grate"):
        bars = (np.abs(xx) * 2 < k * 0.86) & ((xx * 11 % 1) < 0.45)
        slot = lid & ~bars
        img[inside] = iron * 1.05
        img[slot] = (18, 18, 18)
        h[inside], h[slot] = 0.8, 0.0
    else:
        if "_grated" in material or "manhole" in material:
            pat = (np.abs(((xx + yy) * 16) % 1 - 0.5) < 0.18) | (np.abs(((xx - yy) * 16) % 1 - 0.5) < 0.18)
        elif material.endswith("valve"):
            pat = np.abs(yy) < 0.05
        else:
            pat = ((np.floor(xx * 22) + np.floor(yy * 22)) % 2 == 0) & ((xx * 22 % 1 + yy * 22 % 1) % 1 < 0.5)
        img[lid] = iron * np.where(pat[lid], 1.16, 0.9)[:, None]
        h[lid] = np.where(pat[lid], 0.75, 0.55)
        if "manhole" in material:  # two pick holes
            for cx in (-0.22 * k, 0.22 * k):
                hole = np.hypot(xx - cx, yy) < 0.018
                img[hole], h[hole] = 15, 0.0
        img[frame_] = iron * 1.25
        h[frame_] = 0.9
    if material.endswith("_five"):
        img[:] = (132, 130, 123)
        h[:] = .6
        img[frame_] *= .79
        for u, v in [(0, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)]:
            hole = np.hypot(xx-.18*u, yy-.18*v) < .055
            img[hole], h[hole] = 24, 0
    # Keep the material boundaries in registration with the authored relief.
    # Traffic polishes the raised tread while oxide collects in recesses.
    solid = inside & (h > 0) & (not material.endswith("_five"))
    raised = h >= 0.75
    grain = _periodic_noise(n, 0.45, seed + 1)
    weather = _periodic_noise(n, 1.8, seed) + 0.25 * grain
    oxide = np.clip((weather - np.where(raised, 1.15, 0.42)) * 2, 0, 1)
    bare = 100 + 0.6 * img[solid]
    img[solid] = bare + oxide[solid, None] * (np.array([107, 73, 52]) - bare)
    img *= (1 + 0.05 * rng.normal(size=(n, n, 1)))
    tex = _img(img, relief=0.01, height=h)
    clean = np.where(raised, 0.38, 0.58)
    rough = clean + (0.86 - clean) * oxide + 0.025 * grain
    tex.info["roughness_map"] = np.where(solid, np.clip(rough, 0.3, 0.95), 0.88)
    tex.info["metallic_map"] = np.where(solid, 0.95 * (1 - oxide), 0.0)
    return tex


def crack_texture(n=128, seed=29):
    """Bitumen crack seal: dark, slightly glossy, a little sand (world-space tiling)."""
    rng = np.random.default_rng(seed)
    img = np.full((n, n, 3), (52, 52, 54), float) * (1 + 0.08 * rng.normal(size=(n, n, 1)))
    return _img(img, relief=0.0015, height=0.5 + 0.1 * rng.normal(size=(n, n)))


def patch_texture(n=256, seed=33):
    """Repaired pothole: fresher, darker asphalt with fine aggregate."""
    rng = np.random.default_rng(seed)
    v = 1 + 0.06 * _periodic_noise(n, 0.6, seed) + 0.05 * rng.normal(size=(n, n))
    img = np.asarray((74, 74, 76), float)[None, None, :] * v[..., None]
    return _img(img, relief=0.003)


def material_specs(names, colours=None):
    """kit.Builder.material keyword arguments for every paint/decal material name used."""
    from .semantics import sem

    specs = {}
    for name in sorted(set(names)):
        if name.startswith("paint_decal_crack"):
            specs[name] = dict(rgb=(52, 52, 54), texture=crack_texture(), uv="tile", tile=(0.5, 0.5), rough=0.45,
                               sem=sem("grime_decal", "decal", "asphalt"))
        elif name.startswith("paint_decal_patch"):
            specs[name] = dict(rgb=(74, 74, 76), texture=patch_texture(), uv="tile", tile=(1.0, 1.0), rough=0.85,
                               sem=sem("grime_decal", "decal", "asphalt"))
        elif name.startswith("paint_decal_"):  # covers, grates, valves: cast iron in a surround
            col = (colours or {}).get(name, (90, 85, 80))
            specs[name] = dict(rgb=tuple(col), texture=cover_texture(name, col), uv="fit", rough=0.55,
                               sem=sem("ironwork", "decal", "metal"))
        elif name.startswith("paint_"):
            rest = name[len("paint_"):]
            col = rest.split("_")[0]
            wear = 0.15 if rest == col else 0.35 if rest.endswith("_worn") else 0.6
            specs[name] = dict(rgb=PAINT_COLOURS.get(col, PAINT_COLOURS["white"]),
                               texture=paint_texture(PAINT_COLOURS.get(col, PAINT_COLOURS["white"]), wear,
                                                     seed=27 + 7 * ["", "_worn", "_faded"].index(rest[len(col):])),
                               uv="tile", tile=(2.0, 2.0), rough=0.6, sem=sem("road_paint", "paint", "asphalt"))
    return specs


# ================================================================================================ builder glue
def add_piece(B, material, piece, uv=None, colour=(1.0, 1.0, 1.0)):
    """Append a Piece to a kit.Builder (or GroundB) under `material`: vertices, faces, metric UVs (world x, y:
    the "tile" mode), "fit" UVs from uv(xy) (decals), and vertex colours when the builder keeps them."""
    if piece is None or len(piece.faces) == 0:
        return 0
    base = len(B.v[material])
    B.v[material].extend(piece.xyz.tolist())
    B.uvw[material].extend(piece.xy.tolist())
    B.uv[material].extend((uv(piece.xy) if uv is not None else np.zeros((len(piece.xy), 2))).tolist())
    if hasattr(B, "col"):
        B.col[material].extend([list(colour)] * len(piece.xyz))
    B.f[material].extend((piece.faces + base).tolist())
    return len(piece.faces)


def ground_index_from_builder(B, skip=("paint",), skip_names=(), min_nz=0.3):
    """GroundIndex over every non-paint face of a builder (kerb sides and other steep faces drop out by min_nz).
    `skip_names`: further materials (prefixes) to leave out, e.g. ("kerb",) so paint never lands on kerb tops."""
    V, F, off = [], [], 0
    for mat, faces in B.f.items():
        if not faces or mat.startswith(tuple(skip)) or (skip_names and mat.startswith(tuple(skip_names))):
            continue
        v = np.asarray(B.v[mat], float)
        V.append(v)
        F.append(np.asarray(faces, np.int64) + off)
        off += len(v)
    return GroundIndex(np.concatenate(V), np.concatenate(F), min_nz=min_nz)


def add_paint(B, layers, extent=None, frame=None, drop=(), min_confidence=0.4, exclude=None, decals=True,
              defects=True, lift=0.001, skip_names=()):
    """Markings, cover decals and crack decals of the layers into builder B (after all ground surfaces).

    layers: {"markings": dict|path, "furniture": dict|path, "surfaces": dict|path} (furniture/surfaces optional).
    Decals give way to paint (a lane line over a cover keeps the line) and to each other. Returns a report.
    """
    frame = frame or B.frame
    idx = ground_index_from_builder(B, skip_names=skip_names)
    marks = markings_from_layer(layers["markings"], extent=extent, drop=drop, min_confidence=min_confidence,
                                exclude=exclude)
    painted = unary_union([m["geom"] for m in marks]) if marks else Polygon()
    dec = []
    if decals and layers.get("furniture") is not None:
        dec += cover_decals(layers["furniture"], extent)
    if defects and layers.get("surfaces") is not None:
        dec += defect_decals(layers["surfaces"], extent)
    used = painted
    for d in dec:
        g = d["geom"].difference(used)
        if exclude is not None and d["material"] in ("paint_decal_crack", "paint_decal_patch"):
            g = g.difference(exclude)
        d["geom"] = _mp(g)
        used = unary_union([used, d["geom"]])
    dec = [d for d in dec if not d["geom"].is_empty and d["geom"].area > 1e-4]
    colours = {d["material"]: d["colour"] for d in dec if "colour" in d}
    for name, spec in material_specs([m["material"] for m in marks] + [d["material"] for d in dec], colours).items():
        B.material(name, **spec)
    rep = {"markings": 0, "marking_faces": 0, "decals": 0, "decal_faces": 0, "missed": []}
    for m, p in zip(marks, drape(idx, None, [m["geom"] for m in marks], lift=lift, frame=frame)):
        if p is None:
            rep["missed"].append(m["id"])
            continue
        tone = 1.0 - 0.12 * min(m["wear"], 1.0)  # worn paint is a little greyer (vertex colour multiplier)
        rep["marking_faces"] += add_piece(B, m["material"], p, colour=(tone, tone, tone))
        rep["markings"] += 1
    for d, p in zip(dec, drape(idx, None, [d["geom"] for d in dec], lift=lift, frame=frame)):
        if p is None:
            rep["missed"].append(d["id"])
            continue
        uv = decal_uv(d, frame) if "centre" in d else None
        rep["decal_faces"] += add_piece(B, d["material"], p, uv=uv)
        rep["decals"] += 1
    return rep


def is_paint(name, spec=None):
    return name.startswith("paint") or bool((spec or {}).get("extras", {}).get("paint"))


def overlap_view(B):
    """B without its paint materials, for p3d.zfight.find_overlaps (paint is coplanar + 1 mm on purpose)."""
    return SimpleNamespace(f={m: f for m, f in B.f.items() if not is_paint(m, B.materials.get(m))}, v=B.v)


def paint_view(B):
    """Only B's paint materials: paint against paint must not overlap (find_overlaps(paint_view(B)) == [])."""
    return SimpleNamespace(f={m: f for m, f in B.f.items() if is_paint(m, B.materials.get(m))}, v=B.v)


def tag_paint_glb(path, alpha_mask=0.5):
    """Write extras {"paint": true} (+ "decal": true for paint_decal_*) on every paint material of a GLB, and switch
    paint textures with alpha from BLEND to MASK (alphaCutoff alpha_mask; None keeps BLEND) so they need no
    sorting. Returns the names tagged."""
    path = Path(path)
    data = path.read_bytes()
    jlen = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + jlen])
    rest = data[20 + jlen:]
    tagged = []
    for m in j.get("materials", []):
        name = m.get("name", "")
        if not name.startswith("paint"):
            continue
        ex = m.setdefault("extras", {})
        ex["paint"] = True
        if name.startswith("paint_decal"):
            ex["decal"] = True
        if alpha_mask is not None and m.get("alphaMode") == "BLEND":
            m["alphaMode"], m["alphaCutoff"] = "MASK", alpha_mask
        tagged.append(name)
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + len(rest)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest)
    return tagged


# ================================================================================================ self-test
def _bumpy_mesh(a0, a1, b0, b1, step, seed=0):
    """Irregular triangulated test terrain: jittered grid, mixed diagonals, bumps of ~0.3 m and a 0.12 m step."""
    rng = np.random.default_rng(seed)
    xs, ys = np.arange(a0, a1 + 1e-9, step), np.arange(b0, b1 + 1e-9, step)
    X, Y = np.meshgrid(xs, ys)
    J = rng.uniform(-0.3, 0.3, X.shape + (2,)) * step
    J[0, :, 1] = J[-1, :, 1] = J[:, 0, 0] = J[:, -1, 0] = 0
    X, Y = X + J[..., 0], Y + J[..., 1]
    Z = 0.3 * np.sin(X / 3.1) * np.cos(Y / 2.3) + 0.05 * np.sin(X * 1.7 + Y) + 0.12 * (Y > (b0 + b1) / 2) + 0.02 * X
    V = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    nx = len(xs)
    F = []
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            p, q, r, s = j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i
            F += [(p, q, r), (p, r, s)] if rng.random() < 0.5 else [(p, q, s), (q, r, s)]
    return V, np.array(F)


def _check(idx, pieces, polys, lift, label):
    """Every vertex `lift` above its triangle's plane, inside its triangle (projected along the normal), and the
    plan area of each polygon preserved (inside the mesh)."""
    pos = {g: k for k, g in enumerate(idx.ids)}
    worst_d = worst_out = worst_a = 0.0
    nfaces = 0
    for g, p in zip(polys, pieces):
        if p is None:
            continue
        nfaces += len(p.faces)
        for t in np.unique(p.tri):
            k = pos[t]
            vs = np.unique(p.faces[p.tri == t])
            P = p.xyz[vs]
            dist = P @ idx.n[k] - idx.d[k]
            worst_d = max(worst_d, np.abs(dist - lift).max())
            Q = P - dist[:, None] * idx.n[k]  # back onto the plane
            A, Bv, C = idx.T[k]
            v0, v1, v2 = Bv - A, C - A, Q - A
            d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
            d20, d21 = v2 @ v0, v2 @ v1
            den = d00 * d11 - d01 * d01
            bv = (d11 * d20 - d01 * d21) / den
            bw = (d00 * d21 - d01 * d20) / den
            bu = 1 - bv - bw
            scale = np.sqrt(den) ** 0.5
            worst_out = max(worst_out, -min(bu.min(), bv.min(), bw.min()) * scale)
        ref = g.area
        worst_a = max(worst_a, abs(p.area - ref) / max(ref, 1e-9))
    print(f"[{label}] faces {nfaces}: max |dist to plane - lift| {worst_d:.2e} m, max outside triangle "
          f"{max(worst_out, 0):.2e} m, max relative area error {worst_a:.2e}")
    return worst_d, worst_out, worst_a


def _selftest():
    import time

    from .frame import Frame

    ok = True
    # 1. bumpy mesh, polygons with holes, curves, thin lines, crossing many triangles
    V, F = _bumpy_mesh(-20, 20, -20, 20, 0.5)
    t0 = time.time()
    idx = GroundIndex(V, F)
    polys = [Point(0, 0).buffer(6).difference(Point(0, 0).buffer(5.5)),
             _line([(-18, -10), (-5, -12), (10, -8), (18, 3)], 0.15),
             unary_union(_dashed([(-15, 15), (15, 12)], 0.12, 3.0, 3.0)),
             Polygon([(2, 2), (9, 3), (6, 9)]).difference(Polygon([(2, 2), (9, 3), (6, 9)]).buffer(-0.3)),
             unary_union(hatch_polygons([(-15, 0), (-8, 1), (-9, 6), (-16, 5)], 45, 1.0, 0.3, 0.2)),
             bicycle_polygon((12, 12), (0, 1))]
    pieces = drape(idx, None, polys)
    print(f"bumpy mesh {len(F)} triangles, {len(polys)} polygons: {time.time() - t0:.2f} s")
    d, o, a = _check(idx, pieces, polys, 0.001, "bumpy")
    ok &= d < 1e-6 and o < 1e-6 and a < 1e-6
    # no thickness: every face lies in its ground triangle's plane + lift (checked above); faces face up
    up = all((np.cross(p.xyz[p.faces[:, 1]] - p.xyz[p.faces[:, 0]], p.xyz[p.faces[:, 2]] - p.xyz[p.faces[:, 0]])[:, 2] > 0).all()
             for p in pieces if p is not None)
    print(f"[bumpy] all faces wound upward: {up}")
    ok &= up

    # 2. two layers overlapping in plan (a raised slab over the terrain): paint only on the top one
    V2, F2 = _bumpy_mesh(-2, 2, -2, 2, 0.5, seed=3)
    V2 = V2.copy()
    V2[:, 2] += 1.0
    VV, FF = np.r_[V, V2], np.r_[F, F2 + len(V)]
    idx2 = GroundIndex(VV, FF)
    sq = [box(-3, -3, 3, 3)]
    p2 = drape(idx2, None, sq)[0]
    top = np.isin(p2.tri, np.arange(len(F), len(FF)))
    print(f"[layers] area {p2.area:.4f} (polygon 36), on the top layer {top.mean():.0%} of faces; "
          f"top area {Piece(p2.xyz, p2.faces[top], p2.tri[top], p2.xy).area:.4f} (expect 16)")
    ok &= abs(p2.area - 36) < 1e-6 and abs(Piece(p2.xyz, p2.faces[top], p2.tri[top], p2.xy).area - 16) < 1e-6

    # 3. the real markings layer on a synthetic terrain over the nw-street extent, ~120k triangles, via the frame
    root = Path(__file__).resolve().parent.parent
    lay = root / "models" / "data" / "layers"
    extent = (-62.0, 85.0, -70.0, 30.0)
    frame = Frame([-3.86, -13.9], [44.33, 44.98])
    t0 = time.time()
    marks = markings_from_layer(lay / "markings.json", extent=extent)
    t1 = time.time()
    ab = np.array([[extent[0], extent[2]], [extent[1], extent[2]], [extent[1], extent[3]], [extent[0], extent[3]]])
    w = frame.to_world(np.c_[ab, np.zeros(4)])
    Vg, Fg = _bumpy_mesh(w[:, 0].min() - 1, w[:, 0].max() + 1, w[:, 1].min() - 1, w[:, 1].max() + 1, 0.6, seed=5)
    idx3 = GroundIndex(Vg, Fg)
    t2 = time.time()
    pk = drape(idx3, None, [m["geom"] for m in marks], frame=frame)
    t3 = time.time()
    dec = cover_decals(lay / "furniture.json", extent) + defect_decals(lay / "surfaces.json", extent)
    pd = drape(idx3, None, [x["geom"] for x in dec], frame=frame)
    t4 = time.time()
    from collections import Counter

    print(f"markings.json: {len(marks)} markings {dict(Counter(m['type'] for m in marks))}, "
          f"materials {dict(Counter(m['material'] for m in marks))}")
    print(f"timing: layer {t1 - t0:.2f} s, index {len(Fg)} triangles {t2 - t1:.2f} s, drape markings {t3 - t2:.2f} s "
          f"({sum(len(p.faces) for p in pk if p is not None)} faces), {len(dec)} decals {t4 - t3:.2f} s")
    wg = [_to_world_geom(m["geom"], frame) for m in marks]
    d, o, a = _check(idx3, pk, wg, 0.001, "markings")
    ok &= d < 1e-6 and o < 1e-6 and a < 1e-6
    d, o, a = _check(idx3, pd, [_to_world_geom(x["geom"], frame) for x in dec], 0.001, "decals")
    ok &= d < 1e-6 and o < 1e-6 and a < 1e-6
    # paint never overlaps paint
    tot = sum(m["geom"].area for m in marks)
    uni = unary_union([m["geom"] for m in marks]).area
    print(f"[markings] sum of areas {tot:.3f} m2, union {uni:.3f} m2 (no paint over paint)")
    ok &= abs(tot - uni) < 1e-3

    # 4. builder round trip: materials, GLB extras, overlap check without paint
    from .kit import Builder
    from .zfight import find_overlaps

    B = Builder(frame)
    Vs, Fs = _bumpy_mesh(-10, 10, -10, 10, 0.5, seed=9)
    B.material("asphalt", (90, 90, 92))
    B.v["asphalt"].extend(Vs.tolist())
    B.uv["asphalt"].extend([[0, 0]] * len(Vs))
    B.uvw["asphalt"].extend(Vs[:, :2].tolist())
    B.f["asphalt"].extend(Fs.tolist())
    a0b0 = frame.to_frame(np.array([[-8.0, -8.0, 0]]))[0, :2]
    sub = {"markings": [{"type": "line", "id": "l1", "line": [a0b0.tolist(), (a0b0 + [10, 3]).tolist()], "width": 0.15},
                        {"type": "dashed", "id": "l2", "line": [(a0b0 + [0, 2]).tolist(), (a0b0 + [12, 6]).tolist()],
                         "width": 0.12, "dash": 1, "gap": 1, "wear": 0.5}],
           "text": []}
    furn = {"items": [{"id": "mh", "kind": "manhole", "at": (a0b0 + [5, 1.5]).tolist(), "shape": "round", "size_m": 0.65,
                       "material": "cast iron in white concrete ring", "colour": [90, 85, 80]},
                      {"id": "gr", "kind": "grate", "at": (a0b0 + [8, 8]).tolist(), "shape": "rect", "size_m": [0.5, 0.35],
                       "material": "cast iron", "colour": [90, 85, 80]}]}
    rep = add_paint(B, {"markings": sub, "furniture": furn}, frame=frame)
    print(f"[builder] {rep}")
    import os
    import tempfile

    out = Path(os.environ.get("PAINT_SELFTEST_DIR") or tempfile.mkdtemp(prefix="paint_selftest_"))
    out.mkdir(parents=True, exist_ok=True)
    glb = out / "paint_selftest.glb"
    B.export(glb)
    tagged = tag_paint_glb(glb)
    j = json.loads(glb.read_bytes()[20:20 + struct.unpack("<I", glb.read_bytes()[12:16])[0]])
    mats = {m["name"]: (m.get("extras"), m.get("alphaMode")) for m in j["materials"]}
    print(f"[builder] GLB {glb.stat().st_size / 1e3:.0f} kB, tagged {tagged}: {mats}")
    ov_all, ov_ground, ov_paint = find_overlaps(B), find_overlaps(overlap_view(B)), find_overlaps(paint_view(B))
    print(f"[builder] overlaps: all {len(ov_all)} (paint vs ground, on purpose), without paint {len(ov_ground)}, "
          f"paint vs paint {len(ov_paint)}")
    ok &= len(ov_ground) == 0 and len(ov_paint) == 0 and all(mats[t][0].get("paint") for t in tagged)
    print("SELF-TEST", "PASSED" if ok else "FAILED")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if _selftest() else 1)
