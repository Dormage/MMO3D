"""Phase 2 of the ground: generate the 3D ground from a feature description (phase 1).

Phase 1 is recognition only: the AI reads the sheets and writes FEATURES (surfaces, kerbs, markings,
details, props) in the model frame; tools/featurecheck.py draws them over the sheets to verify. Nothing in
phase 1 is 3D. This module turns FEATURES into geometry and baked, non-repeating textures.

FEATURES = {
  "surfaces": [{"id", "type", "outline": [[a, b], ...] | "geom": shapely, "holes": [...], "round": r, "wobble": amp,
                "variant": {...}, "note",            # in priority order; later ones are cut by earlier ones
                "below_kerbs": w, "above_kerbs": w,  # cut away the band w m on the raised / low side of every kerb
                "on_side": {"kerb": id, "raised": bool, "width": w}}],   # keep only that side of one kerb
  "grass_candidates" / "paved_candidates": [...],     # measured regions from tools.extract (after "surfaces")
  "late_surfaces": [...],                             # after the measured grass: roads drawn generously, cut at kerbs
  "fill": type,                                       # what covers the rest of the extent
  "kerbs": [{"id", "line": [...], "raised": "left"|"right", "drops": [[s0, s1]], "snap": bool, "note"}],
                                                      # snap: moved onto the lidar step, raised side measured (p3d/snap.py)
  "islands": [{"outline": [...] | "geom", "round": r, "type": surface type, "kerb": bool, "note"}],   # top priority
  "markings": [{"type": "line"|"dashed"|"zebra"|"squares"|"arrow"|"polygon"|"triangle_outline", ..., "wear": 0..1}],
  "details": [{"type": "manhole"|"valve"|"grate"|"patch"|"crack"|"worn", ...}],
  "props": [{"type": "lamp_post"|"sign"|"bollard", ...}],
  "context": {"trees": [[a, b, crown_radius], ...], "lanes": [[[a, b], ...], ...]},
}
"""
from __future__ import annotations

import numpy as np
import shapely
import shapely.ops
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union

from .. import textures as tx
from ..bake import Layer, bake
from .groundkit import Ground


# --- shapes ---------------------------------------------------------------------------------------------
def shape(s: dict) -> Polygon:
    if "centreline" in s:  # a path or road given by its centre and width
        g = LineString(s["centreline"]).buffer(s["width"] / 2, cap_style="flat", join_style="round")
    else:
        g = Polygon(s["outline"], s.get("holes", []))
    r = s.get("round", 0.0)
    if r:
        g = g.buffer(-r, join_style="round").buffer(r, join_style="round")   # round convex corners
        g = g.buffer(r, join_style="round").buffer(-r, join_style="round")   # and concave ones
    amp = s.get("wobble", 0.0)
    if amp:
        g = wobble(g, amp, s.get("wavelength", 3.0), seed=hash(s.get("id", "")) % 1000)
    return g.buffer(0)


def ext_box(e):
    """Box from an extent given as (a0, a1, b0, b1), the order EXTENT uses."""
    return box(e[0], e[2], e[1], e[3])


def clean(g):
    """Valid polygonal geometry on a 1 mm grid: keeps overlay operations robust on traced outlines."""
    import shapely

    g = shapely.make_valid(shapely.set_precision(g, 0.001))
    if g.geom_type == "GeometryCollection":
        g = unary_union([p for p in g.geoms if p.geom_type in ("Polygon", "MultiPolygon")])
    return g


def wobble_any(g, amp, wavelength=3.0):
    """wobble() for polygons and multipolygons."""
    return unary_union([wobble(p, amp, wavelength, seed=int(abs(p.centroid.x * 7 + p.centroid.y * 13)) % 1000)
                        for p in getattr(g, "geoms", [g]) if p.area > 0.5]).buffer(0)


def wobble(g: Polygon, amp, wavelength=3.0, seed=0) -> Polygon:
    """Natural, irregular edge: move the outline in and out by up to amp metres with a smooth noise."""
    rng = np.random.default_rng(seed)
    ring = LineString(g.exterior.coords)
    n = max(8, int(ring.length / 0.25))
    s = np.linspace(0, ring.length, n, endpoint=False)
    pts = np.array([ring.interpolate(v).coords[0] for v in s])
    k = np.arange(1, 6)
    ph = rng.uniform(0, 2 * np.pi, (len(k), 2))
    off = sum(np.sin(2 * np.pi * s * kk / (wavelength * kk * 0.8 + 1e-6) / kk + ph[i, 0]) / kk for i, kk in enumerate(k))
    off = off / np.abs(off).max() * amp
    tang = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
    nrm = np.c_[tang[:, 1], -tang[:, 0]]
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    return Polygon(pts + nrm * off[:, None]).buffer(0)


# --- materials (variant A): measured daylight colours per surface (models/data/layers/surfaces.json) ---------
# Base textures are generated per colour and cached; each surface carries its own "colour" (daylight, sunlit look).
DEFAULT_COLOUR = {
    "asphalt_road": (140, 139, 138), "asphalt_path": (150, 147, 145), "grass": (100, 118, 62), "setts": (190, 185, 178),
    "concrete": (205, 205, 200), "concrete_steps": (200, 200, 195), "pavers": (190, 182, 160), "blocks": (191, 187, 169),
    "gravel": (123, 117, 96), "dirt": (165, 155, 135), "paving": (202, 121, 106), "planted_bed": (202, 121, 106),
    "kerb": (172, 172, 166), "under_building": (150, 150, 150),
}
_cache = {}


def _c(c, f=1.0, add=(0, 0, 0)):
    return tuple(int(np.clip(v * f + a, 0, 255)) for v, a in zip(c, add))


def base_tex(kind, colour, seed=0):
    key = (kind, tuple(colour), seed)
    if key not in _cache:
        c = tuple(int(v) for v in colour)
        _cache[key] = {
            "asphalt": lambda: tx.asphalt(c, seed=26 + seed, cracks=False),
            "turf": lambda: tx.turf(c, seed=33 + seed),
            "soil": lambda: tx.soil(base=c, seed=42 + seed),
            "litter": lambda: tx.litter(base=c, seed=43 + seed),
            "grime": lambda: tx.grain(c, low=0.05, fine=0.05, seed=50 + seed),
            "grain": lambda: tx.grain(c, low=0.03, fine=0.04, seed=32 + seed),
            "paving": lambda: tx.paving(c, slabs=2, seed=9 + seed),
            "setts": lambda: tx.setts(base=c, seed=45 + seed),
            "blocks": lambda: tx.setts(base=c, rows=10, seed=47 + seed),
            "pavers": lambda: tx.grass_pavers(concrete=c, grass=(84, 104, 62), rib=0.14, seed=25 + seed),
            "pavers_bare": lambda: tx.grass_pavers(concrete=c, grass=(110, 98, 74), seed=26 + seed),
        }[kind]()
    return _cache[key]


def base(name):  # kept for callers of the shared API
    return base_tex("grain", (128, 128, 128))


def _lines(feats, kind):
    return [LineString(k["line"]) for k in feats.get(kind, [])]


def recipe(stype, s, feats, others):
    """Layers for one surface (variant A). Real ground has few, sharp changes: the variations here are subtle
    (+-4-6 %) and the strong ones come from measured defects (patches, gutter grime, stains, bare soil)."""
    v = s.get("variant", {})
    col = tuple(s.get("colour") or v.get("colour") or DEFAULT_COLOUR.get(stype, (140, 140, 140)))
    trees = [Point(t[0], t[1]).buffer(t[2] * 0.75) for t in feats.get("context", {}).get("trees", [])]
    tree_zone = unary_union(trees) if trees else None
    road_kerbs = MultiLineString(feats.get("_road_kerb_lines", []) or [[(0, 0), (0, 0.01)]])
    lanes = feats.get("context", {}).get("lanes", [])
    D = feats.get("details", [])
    inside = lambda P, e=0.03: (lambda f: 1 - f.soft(f.dist(P), 0.0, e))

    if stype.startswith("asphalt_road"):
        L = [Layer("base", base_tex("asphalt", col), 4.0, 1.0),
             Layer("mottle", base_tex("asphalt", _c(col, 1.05), 1), 4.0, lambda f: 0.6 * f.soft(f.noise(6, 1), 0.55, 0.75)),
             Layer("ravel", base_tex("asphalt", _c(col, 0.93), 2), 4.0, lambda f: 0.5 * f.soft(f.noise(3, 3), 0.6, 0.78)),
             Layer("gutter", base_tex("grime", _c(col, 0.68, (0, 0, -2))), 2.0,
                   lambda f: 2.0 * (1 - f.soft(f.dist(road_kerbs), 0.12, 0.38)) * (0.6 + 0.8 * f.noise(2, 2)))]
        for ln in lanes:  # slightly polished wheel tracks either side of each lane centre, faint oil down the middle
            c = LineString(ln)
            tracks = MultiLineString([c.parallel_offset(0.85, "left"), c.parallel_offset(0.85, "right")])
            L.append(Layer("tracks", base_tex("asphalt", _c(col, 1.06), 3), 4.0, lambda f, t=tracks: 0.5 * (1 - f.soft(f.dist(t), 0.15, 0.45))))
            L.append(Layer("oil", base_tex("asphalt", _c(col, 0.86), 4), 4.0,
                           lambda f, c=c: 0.5 * (1 - f.soft(f.dist(c), 0.2, 0.5)) * f.soft(f.noise(1.5, 5), 0.55, 0.7)))
        for d in D:
            if d["type"] == "patch":
                P = Polygon(d["outline"])
                L.append(Layer("patch", base_tex("asphalt", tuple(d.get("colour", _c(col, 0.85))), 5), 4.0,
                               lambda f, P=P: 12.0 * (1 - f.soft(f.dist(P), 0.0, 0.04))))
            elif d["type"] == "pothole":
                P = Point(d["at"]).buffer(d.get("size", 0.3) / 2, 12)
                L.append(Layer("pothole", base_tex("grime", tuple(d.get("colour", (80, 80, 82)))), 1.0,
                               lambda f, P=P: 60.0 * (1 - f.soft(f.dist(P), 0.0, 0.03))))
            elif d["type"] == "stain" and "line" in d:
                g = LineString(d["line"])
                L.append(Layer("stain", base_tex("grime", tuple(d.get("colour", (95, 95, 95)))), 2.0,
                               lambda f, g=g: 1.2 * (1 - f.soft(f.dist(g), 0.1, 0.35)) * (0.5 + f.noise(1.5, 23))))
        return L
    if stype == "asphalt_path":
        L = [Layer("base", base_tex("asphalt", col, 5), 3.0, 1.0),
             Layer("mottle", base_tex("asphalt", _c(col, 0.95), 6), 3.0, lambda f: 0.6 * f.soft(f.noise(2.5, 3), 0.55, 0.75))]
        if "grass" in others:
            L.append(Layer("overgrowth", base_tex("turf", (96, 112, 64)), 2.0,
                           lambda f: 3.0 * (1 - f.soft(f.dist(others["grass"].boundary), 0.02, 0.08 + 0.08 * f.noise(0.8, 4)))))
        if tree_zone is not None:
            L.append(Layer("needles", base_tex("litter", (120, 92, 62)), 1.5,
                           lambda f: 0.6 * (1 - f.soft(f.dist(tree_zone), 0.0, 1.5)) * f.soft(f.noise(1.0, 6), 0.5, 0.62)))
        for d in D:
            if d["type"] == "stain" and "outline" in d:
                P = Polygon(d["outline"])
                L.append(Layer("stain", base_tex("litter", tuple(d.get("colour", (120, 92, 62)))), 1.5,
                               lambda f, P=P: 0.8 * inside(P, 0.8)(f) * f.soft(f.noise(1.0, 24), 0.45, 0.6)))
        return L
    if stype.startswith("grass"):
        dry = v.get("dryness", 0.2)
        straw = _c(col, 1.0, (30, 10, -5))
        L = [Layer("grass", base_tex("turf", col), 2.5, 1.0),
             Layer("lush", base_tex("turf", _c(col, 0.9, (-4, 2, -4)), 1), 2.5, lambda f: 0.4 * f.soft(f.noise(4, 7), 0.5, 0.7)),
             Layer("dry", base_tex("turf", straw, 2), 2.5, lambda f: 1.6 * dry * f.soft(f.noise(3, 8), 0.58, 0.72))]
        if v.get("stripes"):  # mowing stripes (roundabout island): alternate bands about 1 m wide
            ang = np.radians(v.get("stripe_deg", 30.0))
            L.append(Layer("stripes", base_tex("turf", _c(col, 1.08, (4, 4, 0)), 3), 2.5,
                           lambda f: 0.7 * f.soft(np.sin(np.pi * (f.a * np.cos(ang) + f.b * np.sin(ang)) / v.get("stripe_w", 1.1)), -0.15, 0.15)))
        if v.get("dry_edges"):
            kerbs = MultiLineString(feats.get("_kerb_lines", []) or [[(0, 0), (0, 0.01)]])
            L.append(Layer("kerbside", base_tex("turf", straw, 4), 2.5, lambda f: 0.9 * (1 - f.soft(f.dist(kerbs), 0.05, 0.35))))
        if tree_zone is not None:
            L.append(Layer("under_trees", base_tex("litter", (120, 92, 62)), 1.5,
                           lambda f: 0.8 * (1 - f.soft(f.dist(tree_zone), 0.0, 0.8)) * f.soft(f.noise(1.0, 11), 0.45, 0.6)))
        for d in D:
            if d["type"] == "bare_soil":
                g = Polygon(d["outline"]) if "outline" in d else LineString(d["line"]).buffer(0.2)
                L.append(Layer("bare", base_tex("soil", tuple(d.get("colour", (140, 120, 80)))), 1.5,
                               lambda f, g=g: 2.0 * (1 - f.soft(f.dist(g), 0.0, 0.25 + 0.2 * f.noise(0.6, 25)))))
            elif d["type"] == "stain" and "outline" in d:
                P = Polygon(d["outline"])
                L.append(Layer("litter", base_tex("litter", tuple(d.get("colour", (120, 92, 62)))), 1.5,
                               lambda f, P=P: 1.2 * inside(P, 1.0)(f) * f.soft(f.noise(1.0, 26), 0.4, 0.55)))
            elif d["type"] == "worn":
                g = LineString(d["line"])
                w = d.get("width", 0.6)
                L.append(Layer("worn", base_tex("soil", (118, 98, 76)), 1.5, lambda f, g=g, w=w: 4.0 * (1 - f.soft(f.dist(g), w * 0.3, w * (0.7 + 0.4 * f.noise(0.7, 12))))))
        return L
    if stype == "pavers":
        return [Layer("pavers", base_tex("pavers", col), 1.2, 1.0),
                Layer("bare", base_tex("pavers_bare", col), 1.2, lambda f: 0.8 * f.soft(f.noise(4, 13), 0.62, 0.78)),
                Layer("grassy", base_tex("turf", (90, 110, 60)), 2.5, lambda f: 0.5 + 1.0 * f.soft(f.noise(3, 14), 0.45, 0.7))]
    if stype == "setts":
        return [Layer("setts", base_tex("setts", _c(col, 0.92)), 1.0, 1.0),
                Layer("dirty", base_tex("grime", _c(col, 0.7)), 2.0, lambda f: 0.4 * f.soft(f.noise(3, 16), 0.55, 0.75))]
    if stype in ("concrete", "concrete_steps"):
        return [Layer("concrete", base_tex("paving", col), 1.2, 1.0),
                Layer("stains", base_tex("paving", _c(col, 0.9), 1), 1.2, lambda f: 0.5 * f.soft(f.noise(2.5, 15), 0.6, 0.78))]
    if stype == "blocks":
        return [Layer("blocks", base_tex("blocks", _c(col, 0.92)), 1.4, 1.0),
                Layer("dirty", base_tex("blocks", _c(col, 0.8), 1), 1.4, lambda f: 0.7 * f.soft(f.noise(3, 17), 0.55, 0.75)),
                Layer("weeds", base_tex("turf", (128, 126, 80)), 1.5,
                      lambda f: 0.6 * (1 - f.soft(f.dist(road_kerbs), 0.05, 0.3)) * f.soft(f.noise(4, 18), 0.5, 0.7))]
    if stype in ("dirt", "gravel"):
        L = [Layer("gravel", base_tex("soil", col), 2.0, 1.0),
             Layer("weeds", base_tex("turf", (128, 126, 80)), 2.5, lambda f: 1.0 * f.soft(f.noise(3, 20), 0.6, 0.75))]
        if stype == "dirt":
            L.append(Layer("earth", base_tex("soil", (130, 108, 82), 1), 2.0, lambda f: 1.0 * f.soft(f.noise(6, 19), 0.5, 0.7)))
        return L
    if stype in ("paving", "planted_bed"):  # crushed brick / mulch, with shrub clumps in beds
        L = [Layer("ground", base_tex("soil", col, 2), 1.5, 1.0)]
        if stype == "planted_bed":
            L.append(Layer("shrubs", base_tex("turf", (58, 76, 44), 5), 1.5, lambda f: 3.0 * f.soft(f.noise(1.2, 27), 0.5, 0.62)))
        return L
    if stype in ("kerb", "under_building"):
        return [Layer("base", base_tex("grain", col), 1.5, 1.0)]
    raise ValueError(f"no recipe for surface type {stype}")


def random_cracks(poly: Polygon, density, seed):
    """Crack lines for old asphalt: wandering longitudinal and transverse cracks, about `density` per 10 m²."""
    rng = np.random.default_rng(seed)
    a0, b0, a1, b1 = poly.bounds
    out = []
    for _ in range(int(poly.area / 10 * density)):
        p = np.array([rng.uniform(a0, a1), rng.uniform(b0, b1)])
        if not poly.contains(Point(p)):
            continue
        ang = rng.choice([0.0, np.pi / 2]) + rng.normal(0, 0.3)
        pts = [p]
        for _ in range(rng.integers(6, 20)):
            ang += rng.normal(0, 0.35)
            p = p + 0.25 * np.array([np.cos(ang), np.sin(ang)])
            pts.append(p)
        out.append((LineString(pts), 0.012, rng.uniform(0.5, 1.0)))
    return out


def _kerb_face(c, n=256):
    """Kerb face: concrete a little darker than the top (it faces sideways and gathers grime), a dark joint every metre
    (the texture tiles 1 m along the face), grime towards the bottom."""
    rng = np.random.default_rng(61)
    h = n // 4
    v = 1 + 0.04 * rng.normal(size=(h, n))
    v *= np.linspace(0.92, 0.72, h)[:, None]  # top lit, bottom grimy
    v[:, :3] *= 0.55
    from ..textures import _img
    return _img(np.asarray(c, float)[None, None, :] * 0.9 * v[..., None], relief=0.003)


def _delineator(n=256):
    """Yellow-black delineator plate with horizontal bands (RGBA, the plate fills the image)."""
    from PIL import Image
    a = np.zeros((n, n, 4), np.uint8)
    rows = (np.arange(n) // (n // 8)) % 2
    a[..., 3] = 255
    a[rows == 0, :, :3] = (230, 190, 30)
    a[rows == 1, :, :3] = (25, 25, 25)
    return Image.fromarray(a, "RGBA")


# --- generation ------------------------------------------------------------------------------------------
def generate(frame, terrain, extent, feats, px=0.045) -> Ground:
    G = Ground(frame, terrain, extent)
    G.material("kerb", (176, 174, 166), texture=tx.grain((176, 174, 166), low=0.03, fine=0.04, seed=32), tile=(1, 1))
    kerb_mats = {}

    def kmat(colour):
        """Top and face materials of a kerb colour: weathered concrete top, darker face with a joint every metre."""
        c = tuple(int(v) for v in (colour or (172, 172, 166)))
        if c not in kerb_mats:
            top, face = "kerb_%d_%d_%d" % c, "kerbface_%d_%d_%d" % c
            G.material(top, c, texture=tx.grain(c, low=0.04, fine=0.05, seed=32), tile=(1, 1))
            G.material(face, c, texture=_kerb_face(c), tile=(1.0, 0.25))
            kerb_mats[c] = (top, face)
        return kerb_mats[c]
    G.kmat = kmat
    G.material("paint", (232, 232, 226), rough=0.6, texture=tx.paint(), tile=(1, 1))
    G.material("paint_worn", (196, 198, 194), rough=0.7, texture=tx.paint(base=(196, 198, 194), seed=28), tile=(1, 1))
    G.material("steel", (120, 124, 128), rough=0.5, metal=0.6)
    G.material("lamp", (210, 212, 214), rough=0.3)
    G.material("bollard", (220, 60, 50), rough=0.6)
    G.material("bollard_white", (232, 232, 228), rough=0.5)
    for k in ("give_way", "no_stopping", "no_parking", "delineator", "keep_right", "roundabout", "right"):
        G.material(f"sign_{k}", (230, 230, 230), rough=0.4, texture=_delineator() if k == "delineator" else tx.sign_face(k), uv="fit")

    # kerbs and islands first: their strips take priority
    from ..snap import snap_line
    G.kerb_by_id = {}
    G.kerb_sides = []  # (line, side): which side of each kerb is raised, for cutting surfaces at kerbs
    report = []
    for k in feats.get("kerbs", []):
        line, raised = k["line"], k.get("raised", "left")
        if k.get("snap"):  # drawn within ~0.5 m; moved onto the lidar step, raised side measured
            line, measured, h, found = snap_line(frame, terrain, line, search=k.get("search", 0.8), min_h=k.get("min_h", 0.05),
                                                 closed=k.get("closed", False))
            report.append((k.get("id", "?"), measured, round(h, 3), round(found, 2)))
            if measured is None:
                continue
            raised = k.get("raised", measured)
            k["_snapped"] = line
        side = 1 if raised == "left" else -1
        full = LineString(line)
        clipped = full.intersection(G.extent)  # snapped lines and generous drawings end at the area's edge
        parts = [q for q in getattr(clipped, "geoms", [clipped]) if q.geom_type in ("LineString", "LinearRing") and q.length > 0.2]
        if clipped.geom_type == "MultiLineString" and full.is_closed:
            parts = [shapely.ops.linemerge(clipped)] if shapely.ops.linemerge(clipped).geom_type == "LineString" else parts
        if not parts:
            continue
        part = max(parts, key=lambda q: q.length)
        line = list(part.coords)
        shift = full.project(Point(line[0])) if not (full.is_closed and part.length > full.length - 0.01) else 0.0
        if k.get("cut", True):
            G.kerb_sides.append((LineString(line), side))
        if k.get("road", True):
            feats.setdefault("_road_kerb_lines", []).append(line)
        if "id" in k:
            G.kerb_by_id[k["id"]] = (LineString(line), side)
        if "type" in k:  # measured kerb type and profile (variant A)
            top, face = kmat(k.get("colour"))
            secs = [{**q, "from_m": q["from_m"] - shift, "to_m": q["to_m"] - shift} for q in k.get("sections", [])]
            G.kerb_typed(line, side=side, kind=k["type"], sections=secs, top_width=k.get("top_width_m", 0.15), top_mat=top,
                         face_mat=face, face_width=k.get("face_width_m", 0.0) or 0.0, strip=k.get("strip", True))
        else:
            G.kerb(line, side=side, drop=[tuple(d) for d in k.get("drops", [])], _strip=k.get("strip", True))
    if report:
        print("snapped kerbs (id, raised, height m, found):", *report, sep="\n  ")
    feats["_kerb_lines"] = feats.get("_kerb_lines", []) + [list(L.coords) for L, _ in G.kerb_sides]

    def kerb_side(raised: bool, width: float):
        """Band along every kerb on its raised (or low) side: surfaces of the other level are cut there."""
        parts = [L.buffer(sd * width * (1 if raised else -1), single_sided=True) for L, sd in G.kerb_sides]
        return clean(unary_union(parts)) if parts else Polygon()
    surfaces = list(feats.get("surfaces", []))
    import json as _json
    from pathlib import Path as _P
    _root = _P(__file__).resolve().parent.parent.parent
    cand_cache = {}

    def cands(path):
        if path not in cand_cache:
            cand_cache[path] = _json.loads((_root / path).read_text())
        return cand_cache[path]

    island_surfaces = []
    for i, isl in enumerate(feats.get("islands", [])):
        g = isl["geom"] if "geom" in isl else shape({"outline": isl["outline"], "round": isl.get("round", 0.0), "id": f"island{i}"})
        for kid in isl.get("cut_low", []):  # an island never reaches over the low side of its own kerbs (variant A)
            if kid in G.kerb_by_id:
                L, sd = G.kerb_by_id[kid]
                g = clean(clean(g).difference(L.buffer(-sd * 1.5, single_sided=True)))
        if isl.get("kerb", True):
            G.kerb_around(g)
            g = g.buffer(-0.15)
        island_surfaces.append({"id": isl.get("id", f"island{i}"), "type": isl.get("type", "grass"), "geom": g, "variant": isl.get("variant", {}),
                                "colour": isl.get("colour"), "px": isl.get("px")})
    # islands take priority over everything else; later islands (inner parts) over earlier ones
    surfaces = island_surfaces[::-1] + surfaces

    # measured kerbs from the lidar (tools.extract), outside a box already described by hand
    for kc in feats.get("kerb_candidates", []):
        data = cands(kc["file"])
        done = ext_box(kc["outside"]) if "outside" in kc else Polygon()
        for k in data["kerbs"]:
            L = LineString(k["line"])
            if k["id"] in kc.get("exclude", []) or L.length < kc.get("min_length", 2.5):
                continue
            L = L.intersection(ext_box(extent)).difference(done)  # candidates reach into the context margin
            for part in getattr(L, "geoms", [L]):
                if part.geom_type == "LineString" and part.length >= kc.get("min_length", 2.5):  # measured kerbs: the face only, no top strip
                    G.kerb(list(part.coords), side=1 if k["raised"] == "left" else -1, _strip=False)
    # grass areas measured in the lidar (NDVI of the ground points)
    for gc in feats.get("grass_candidates", []):
        data = cands(gc["file"])
        done = ext_box(gc["outside"]) if "outside" in gc else Polygon()
        for g in data["grass"]:
            if g["id"] in gc.get("exclude", []):
                continue
            P = Polygon(g["outline"], g.get("holes", [])).buffer(0).difference(done)
            if P.area > 2.0:
                surfaces.append({"id": f"grass_{g['id']}", "type": "grass", "geom": wobble_any(P, 0.06),
                                 "variant": gc.get("variant", {"dryness": 0.35}), "above_kerbs": gc.get("above_kerbs", False)})
    # surfaces that yield to the measured grass (roads drawn generously up to their kerbs)
    surfaces += feats.get("late_surfaces", [])
    # paved regions measured from lidar kerbs, grass and paint (tools.extract): roads and paths
    for pc in feats.get("paved_candidates", []):
        data = cands(pc["file"])
        done = ext_box(pc["outside"]) if "outside" in pc else Polygon()
        for r in data.get("paved", []):
            kind = pc.get("retype", {}).get(r["id"], r["kind"])
            P = clean(Polygon(r["outline"]).difference(done))
            if P.area > 2.0:
                surfaces.append({"id": f"paved_{r['id']}", "type": "asphalt_road" if kind == "road" else "asphalt_path", "geom": P,
                                 "variant": pc.get("variant", {}) if kind == "road" else {}})
    # roads from OSM centrelines (not used: OSM positions are metres off; kept for areas without lidar) (tone of the surface only: kerbs and grass come from the lidar)
    for rc in feats.get("roads_from_osm", []):
        osm = _json.loads((_root / rc["file"]).read_text())
        done = ext_box(rc["outside"]) if "outside" in rc else Polygon()
        from shapely.affinity import translate as _tr

        parts = []
        for f in osm["features"]:
            hw = f["properties"].get("highway")
            if f["geometry"]["type"] != "LineString" or hw not in rc["widths"]:
                continue
            c = np.asarray(f["geometry"]["coordinates"], float) - np.asarray(rc["origin"])[:2]
            ab = frame.to_frame(np.c_[c, np.zeros(len(c))])[:, :2]
            lanes = float(f["properties"].get("lanes", 0) or 0)
            w = rc["widths"][hw] if not lanes else max(rc["widths"][hw], 3.3 * lanes)
            parts.append(LineString(ab).buffer(w / 2, cap_style="flat", join_style="round"))
        road = unary_union(parts).difference(done)
        for k, P in enumerate(getattr(road, "geoms", [road])):
            if P.area > 2.0:
                surfaces.append({"id": f"osmroad{k}", "type": "asphalt_road", "geom": P, "variant": rc.get("variant", {})})
    for st in feats.get("strips", []):  # variant A: separators are islands with typed kerbs; this stays for old models
        G.surface("kerb", Polygon(st["outline"]))

    # surfaces in priority order, each cut by the ones before; the fill takes the rest
    geoms = []
    cuts = {}
    for s in surfaces:
        g = s["geom"] if "geom" in s else shape(s)
        for key, raised in (("below_kerbs", True), ("above_kerbs", False)):  # e.g. a road drawn generously stops at its kerbs
            if s.get(key):
                w = s[key] if isinstance(s[key], (int, float)) and not isinstance(s[key], bool) else 1.2
                if (raised, w) not in cuts:
                    cuts[(raised, w)] = kerb_side(raised, w)
                g = clean(g).difference(cuts[(raised, w)])
        if "on_side" in s:  # keep only what lies on one side of a named kerb: {"kerb": id, "raised": bool, "width": m}
            L, sd = G.kerb_by_id[s["on_side"]["kerb"]]
            w = s["on_side"].get("width", 6.0) * (1 if s["on_side"].get("raised", True) else -1)
            g = clean(g).intersection(L.buffer(sd * w, single_sided=True))
        g = clean(g).intersection(G.extent)
        g = clean(clean(g).difference(G.taken))
        if not g.is_empty:
            G.taken = clean(unary_union([G.taken, g]))
            geoms.append((s, g))
    rest = G.extent.difference(G.taken)
    if not rest.is_empty:
        geoms.append(({"id": "fill", "type": feats.get("fill", "asphalt_road"), "colour": feats.get("fill_colour")}, rest))
        G.taken = unary_union([G.taken, rest])
    by_type = {}
    for s, g in geoms:
        key = "grass" if s["type"].startswith("grass") else s["type"]
        by_type[key] = unary_union([by_type.get(key, Polygon()), g])
    decals = []
    for d in feats.get("details", []):
        if d["type"] in ("manhole", "valve"):
            iron = tuple(d.get("colour", (62, 60, 58)))
            size = d.get("d", d.get("size", 0.65 if d["type"] == "manhole" else 0.25))
            decals.append((tx.manhole(iron=iron) if d["type"] == "manhole" else tx.manhole(n=64, iron=iron), tuple(d["at"]), size, d.get("rot", 0.0)))
        elif d["type"] == "grate":
            decals.append((tx.grate(iron=tuple(d.get("colour", (46, 46, 46)))), tuple(d["at"]), d.get("size", 0.5), d.get("rot", 0.0)))
    # measured cracks only (variant A): thin (1-1.5 cm) and low contrast, as sealed cracks look from the street
    crack_lines = [(LineString(d["line"]), d.get("width", 0.012), d.get("darkness", 0.45)) for d in feats.get("details", []) if d["type"] == "crack"]
    for idx, (s, g) in enumerate(geoms):
        stype = s["type"]
        others = {k: v for k, v in by_type.items() if k != ("grass" if stype.startswith("grass") else stype)}
        layers = recipe(stype, s, feats, others)
        cr = [c for c in crack_lines if c[0].intersects(g)]
        polys = [p for p in getattr(g, "geoms", [g]) if p.area > 0.01]
        for j, p in enumerate(polys):
            dec = [d for d in decals if p.buffer(0.3).contains(Point(d[1]))]
            ppx = s.get("px") or (px * 2 if p.area < 3.0 else px)  # slivers: coarser bake (fewer, smaller images)
            img, bbox_ = bake(frame, p, layers, px=ppx, seed=idx * 10 + j, decals=dec, cracks=cr)
            mat = f"{s['id']}_{j}" if len(polys) > 1 else s["id"]
            G.material(mat, (128, 128, 128), texture=img, uv="planar", box=bbox_, rough=0.9 if not stype.startswith("asphalt") else 0.85)
            G.surfaces.append((mat, p))
            G._drape(mat, p)

    # markings extracted from the orthophoto (phase 1a), filtered by surface and by the review in FEATURES
    expanded = []
    for m in feats.get("markings", []):
        if m["type"] != "candidates":
            expanded.append(m)
            continue
        import json as _json
        from pathlib import Path as _P

        cand = _json.loads((_P(__file__).resolve().parent.parent.parent / m["file"]).read_text())["markings"]
        allowed = unary_union([g for s_, g in geoms if s_["type"] in m.get("on", ["asphalt_road", "asphalt_path"])])
        if "outside" in m:
            allowed = allowed.difference(ext_box(m["outside"]))
        max_w = m.get("max_width", {})
        reject, retype = set(m.get("reject", [])), m.get("retype", {})
        only = set(m.get("ids", []))
        for c in cand:
            if only:
                if c["id"] not in only:
                    continue
                geom = Polygon(c["outline"]).buffer(0.05).buffer(-0.05).simplify(0.03)
                expanded.append({"type": "polygon", "outline": geom, "wear": m.get("wear", 0.3)})
                continue
            if c["id"] in reject or c["guess"] in m.get("drop_guesses", ["other"]) and c["id"] not in retype:
                continue
            if c["width"] > max_w.get(c["guess"], 99.0):
                continue
            kind = retype.get(c["id"], c["guess"])
            if kind == "bollard":
                G.bollard(c["centre"], height=0.8, mat="bollard_white")
                continue
            if kind in ("dash", "line", "stripe", "square", "rect"):
                geom = Polygon(c["rect"])
            else:
                geom = Polygon(c["outline"]).buffer(0.05).buffer(-0.05).simplify(0.03)
            geom = geom.intersection(allowed.buffer(-0.03))
            if geom.is_empty or geom.area < m.get("min_area", 0.05):
                continue
            expanded.append({"type": "polygon", "outline": geom, "wear": m.get("wear", 0.2)})

    # markings on the finished surfaces
    for m in expanded:
        mat = "paint_worn" if m.get("wear", 0) > 0.4 else "paint"
        t = m["type"]
        if t == "line":
            G.line(m["line"], width=m.get("width", 0.12), mat=mat)
        elif t == "dashed":
            G.line(m["line"], width=m.get("width", 0.12), dash=m["dash"], gap=m["gap"], phase=m.get("phase", 0.0), mat=mat)
        elif t == "zebra":
            G.zebra(m["start"], m["end"], m["length"], stripe=m.get("stripe", 0.5), gap=m.get("gap", 0.5), mat=mat)
        elif t == "squares":
            G.squares(m["start"], m["end"], size=m.get("size", 0.5), gap=m.get("gap", 0.5), mat=mat)
        elif t == "arrow":
            G.arrow(m["tip"], m["direction"], length=m.get("length", 5.0), kind=m.get("kind", "straight"), mat=mat)
        elif t == "polygon":
            G.mark(m["outline"], mat=mat)  # a list of points or a shapely polygon
        elif t == "hatch":  # painted island: border line and parallel diagonal stripes
            P_ = Polygon(m["outline"])
            if m.get("border"):
                G.mark(P_.difference(P_.buffer(-m["border"])), mat=mat)
            inner = P_.buffer(-m.get("border", 0.0))
            ang = np.radians(m.get("angle_deg", 45.0))
            d, nrm = np.array([np.cos(ang), np.sin(ang)]), np.array([-np.sin(ang), np.cos(ang)])
            c = np.array(P_.centroid.coords[0])
            R = np.hypot(*(np.array(P_.bounds[2:]) - P_.bounds[:2]))
            for k in np.arange(-R, R, m.get("spacing", 1.0)):
                stripe = LineString([c + nrm * k - d * R, c + nrm * k + d * R]).buffer(m.get("width", 0.3) / 2, cap_style="flat")
                g = stripe.intersection(inner)
                if not g.is_empty and g.area > 0.02:
                    G.mark(g, mat=mat)
        elif t == "triangle_outline":
            outer = Polygon(m["outline"])
            G.mark(outer.difference(outer.buffer(-m.get("width", 0.3))), mat=mat)

    for p in feats.get("props", []):
        if p["type"] == "lamp_post":
            G.lamp(p["at"], height=p.get("height", 9.0), arm=p.get("arm", 1.5), facing_ab=p.get("facing", (0, -1)), name=p.get("note"))
        elif p["type"] == "sign":
            G.sign(p["at"], p["kind"], facing_ab=p["facing"], size=p.get("size", 0.6), plate_z=p.get("plate_z", 2.2), name=p.get("note"))
        elif p["type"] == "dome":
            G.dome(p["at"])
        elif p["type"] == "bollard":
            G.bollard(p["at"], height=p.get("height", 0.9), mat=p.get("material", "bollard"))
    return G
