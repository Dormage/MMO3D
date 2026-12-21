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
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import unary_union

from . import textures as tx
from .bake import Layer, bake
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


# --- materials of each surface type: base textures and recipes ---------------------------------------------
BASE = {
    "asphalt": lambda: tx.asphalt((96, 99, 103), seed=26, cracks=False),
    "asphalt_light": lambda: tx.asphalt((116, 118, 119), seed=27, cracks=False),
    "asphalt_dark": lambda: tx.asphalt((74, 78, 84), seed=28, cracks=False),
    "asphalt_polished": lambda: tx.asphalt((122, 124, 126), seed=29, cracks=False),
    "asphalt_path": lambda: tx.asphalt((108, 110, 113), seed=31, cracks=False),  # paths are lighter and greyer than the road (check views T11, T12)
    "grime": lambda: tx.grain((70, 70, 66), low=0.05, fine=0.05, seed=50),
    "grass": lambda: tx.turf((78, 104, 56), seed=33),
    "grass_lush": lambda: tx.turf((62, 98, 46), seed=35),
    "grass_dry": lambda: tx.turf((128, 126, 80), seed=34),
    "clover": lambda: tx.turf((58, 90, 54), seed=36),
    "soil": lambda: tx.soil(),
    "litter": lambda: tx.litter(),
    "pavers": lambda: tx.grass_pavers(concrete=(150, 150, 140), grass=(84, 104, 62), rib=0.18),
    "pavers_bare": lambda: tx.grass_pavers(grass=(110, 98, 74), seed=26),
    "concrete": lambda: tx.paving((178, 176, 168), slabs=2),
    "setts": lambda: tx.setts(),
    "concrete_stained": lambda: tx.paving((150, 146, 136), slabs=2, seed=9),
    "blocks": lambda: tx.setts(base=(148, 134, 118), rows=10, seed=47),        # interlocking concrete pavers on medians (check view T20)
    "blocks_dirty": lambda: tx.setts(base=(122, 112, 100), rows=10, seed=48),
    "gravel": lambda: tx.soil(base=(150, 140, 122), seed=44),                # building-site gravel and rubble
}
_cache = {}


def base(name):
    if name not in _cache:
        _cache[name] = BASE[name]()
    return _cache[name]


def _lines(feats, kind):
    return [LineString(k["line"]) for k in feats.get(kind, [])]


def recipe(stype, s, feats, others):
    """Layers for one surface. others = {type: union of the other surfaces of that type} for edge effects."""
    v = s.get("variant", {})
    trees = [Point(t[0], t[1]).buffer(t[2] * 0.75) for t in feats.get("context", {}).get("trees", [])]
    tree_zone = unary_union(trees) if trees else None
    kerbs = MultiLineString([k["line"] for k in feats.get("kerbs", [])]
                            + [list((i["geom"] if "geom" in i else Polygon(i["outline"])).exterior.coords) for i in feats.get("islands", [])]
                            + feats.get("_kerb_lines", []))
    lanes = feats.get("context", {}).get("lanes", [])
    near = lambda geom, lo, hi: (lambda f: 1 - f.soft(f.dist(geom), lo, hi))

    if stype.startswith("asphalt_road"):
        tone = {"light": "asphalt_light", "dark": "asphalt_dark"}.get(v.get("tone"), "asphalt")
        L = [Layer("base", base(tone), 4.0, 1.0),
             Layer("mottle", base("asphalt_light" if tone != "asphalt_light" else "asphalt"), 4.0,
                   lambda f: 0.7 * f.soft(f.noise(9, 1), 0.5, 0.75)),
             Layer("grime", base("grime"), 2.0, lambda f: 0.9 * (1 - f.soft(f.dist(kerbs), 0.05, 0.45)) * (0.5 + f.noise(2, 2)))]
        for ln in lanes:  # polished wheel tracks either side of each lane centre, oil down the middle
            c = LineString(ln)
            tracks = MultiLineString([c.parallel_offset(0.85, "left"), c.parallel_offset(0.85, "right")])
            L.append(Layer("tracks", base("asphalt_polished"), 4.0, lambda f, t=tracks: 0.55 * (1 - f.soft(f.dist(t), 0.15, 0.45))))
            L.append(Layer("oil", base("asphalt_dark"), 4.0, lambda f, c=c: 0.8 * (1 - f.soft(f.dist(c), 0.2, 0.55)) * f.soft(f.noise(1.5, 5), 0.55, 0.7)))
        for d in feats.get("details", []):
            if d["type"] == "patch":
                P = Polygon(d["outline"])
                L.append(Layer("patch", base(d.get("material", "asphalt_dark")), 4.0, lambda f, P=P: 8.0 * (1 - f.soft(f.dist(P), 0.0, 0.06))))
        return L
    if stype == "asphalt_path":
        L = [Layer("base", base("asphalt_path"), 4.0, 1.0),
             Layer("mottle", base("asphalt"), 4.0, lambda f: 0.5 * f.soft(f.noise(6, 3), 0.5, 0.75))]
        if "grass" in others:
            L.append(Layer("overgrowth", base("grass"), 2.0, lambda f: 3.0 * (1 - f.soft(f.dist(others["grass"].boundary), 0.02, 0.18 + 0.12 * f.noise(0.8, 4)))))
        if tree_zone is not None:
            L.append(Layer("needles", base("litter"), 1.5, lambda f: 0.9 * (1 - f.soft(f.dist(tree_zone), 0.0, 2.0)) * f.soft(f.noise(1.0, 6), 0.45, 0.6)))
        return L
    if stype.startswith("grass"):
        dry = v.get("dryness", 0.3)
        L = [Layer("grass", base("grass"), 2.5, 1.0),
             Layer("lush", base("grass_lush"), 2.5, lambda f: 0.8 * f.soft(f.noise(7, 7), 0.45, 0.65)),
             Layer("dry", base("grass_dry"), 2.5, lambda f: (0.4 + 2.0 * dry) * f.soft(f.noise(5, 8), 0.62 - 0.25 * dry, 0.78 - 0.25 * dry)),
             Layer("clover", base("clover"), 2.0, lambda f: 0.6 * f.soft(f.noise(1.2, 9), 0.62, 0.72)),
             Layer("bare", base("soil"), 1.5, lambda f: 1.6 * f.soft(f.noise(2.2, 10), 0.74 - 0.1 * dry, 0.82 - 0.1 * dry)),
             Layer("kerbside", base("grass_dry"), 2.5, lambda f: 1.2 * (1 - f.soft(f.dist(kerbs), 0.1, 0.6)))]
        if tree_zone is not None:
            L.append(Layer("under_trees", base("litter"), 1.5, lambda f: 2.5 * (1 - f.soft(f.dist(tree_zone), 0.0, 1.2)) * (0.6 + f.noise(1.0, 11))))
        for d in feats.get("details", []):
            if d["type"] == "worn":  # desire lines and trampled edges
                g = LineString(d["line"])
                w = d.get("width", 0.6)
                L.append(Layer("worn", base("soil"), 1.5, lambda f, g=g, w=w: 4.0 * (1 - f.soft(f.dist(g), w * 0.3, w * (0.7 + 0.4 * f.noise(0.7, 12))))))
        return L
    if stype == "pavers":
        return [Layer("pavers", base("pavers"), 1.2, 1.0),   # in the photos the grass has mostly grown over the grid
                Layer("bare", base("pavers_bare"), 1.2, lambda f: 0.8 * f.soft(f.noise(4, 13), 0.62, 0.78)),
                Layer("grassy", base("grass"), 2.5, lambda f: 1.4 * f.soft(f.noise(3, 14), 0.4, 0.7))]
    if stype == "setts":
        return [Layer("setts", base("setts"), 1.0, 1.0),
                Layer("dirty", base("grime"), 2.0, lambda f: 0.5 * f.soft(f.noise(3, 16), 0.5, 0.75))]
    if stype == "concrete":
        return [Layer("concrete", base("concrete"), 1.2, 1.0),
                Layer("stains", base("concrete_stained"), 1.2, lambda f: 0.8 * f.soft(f.noise(2.5, 15), 0.55, 0.75))]
    if stype == "blocks":
        return [Layer("blocks", base("blocks"), 1.4, 1.0),
                Layer("dirty", base("blocks_dirty"), 1.4, lambda f: 0.9 * f.soft(f.noise(3, 17), 0.5, 0.75)),
                Layer("weeds", base("grass_dry"), 1.5, lambda f: 0.7 * (1 - f.soft(f.dist(kerbs), 0.05, 0.3)) * f.soft(f.noise(4, 18), 0.5, 0.7))]
    if stype == "dirt":  # building site: gravel, bare earth, weeds
        return [Layer("gravel", base("gravel"), 2.0, 1.0),
                Layer("earth", base("soil"), 2.0, lambda f: 1.2 * f.soft(f.noise(6, 19), 0.45, 0.7)),
                Layer("weeds", base("grass_dry"), 2.5, lambda f: 1.4 * f.soft(f.noise(3, 20), 0.6, 0.75)),
                Layer("green", base("grass"), 2.5, lambda f: 1.0 * f.soft(f.noise(2, 21), 0.7, 0.82))]
    if stype == "paving":  # coloured concrete slabs; variant colour (daylight)
        key = "paving_" + "_".join(map(str, v.get("colour", (178, 176, 168))))
        if key not in BASE:
            BASE[key] = lambda c=tuple(v.get("colour", (178, 176, 168))): tx.paving(c, slabs=4, seed=11)
        return [Layer("paving", base(key), v.get("tile", 1.6), 1.0),
                Layer("stains", base("grime"), 2.0, lambda f: 0.4 * f.soft(f.noise(3, 22), 0.55, 0.75))]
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


# --- generation ------------------------------------------------------------------------------------------
def generate(frame, terrain, extent, feats, px=0.045) -> Ground:
    G = Ground(frame, terrain, extent)
    G.material("kerb", (176, 174, 166), texture=tx.grain((176, 174, 166), low=0.03, fine=0.04, seed=32), tile=(1, 1))
    G.material("paint", (232, 232, 226), rough=0.6, texture=tx.paint(), tile=(1, 1))
    G.material("paint_worn", (196, 198, 194), rough=0.7, texture=tx.paint(base=(196, 198, 194), seed=28), tile=(1, 1))
    G.material("steel", (120, 124, 128), rough=0.5, metal=0.6)
    G.material("lamp", (210, 212, 214), rough=0.3)
    G.material("bollard", (220, 60, 50), rough=0.6)
    G.material("bollard_white", (232, 232, 228), rough=0.5)
    for k in ("give_way", "no_stopping", "no_parking", "delineator", "keep_right", "roundabout", "right"):
        G.material(f"sign_{k}", (230, 230, 230), rough=0.4, texture=tx.sign_face(k), uv="fit")

    # kerbs and islands first: their strips take priority
    from .snap import snap_line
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
        clipped = LineString(line).intersection(G.extent)  # snapped lines and generous drawings end at the area's edge
        parts = [q for q in getattr(clipped, "geoms", [clipped]) if q.geom_type == "LineString" and q.length > 0.2]
        if not parts:
            continue
        line = list(max(parts, key=lambda q: q.length).coords)
        G.kerb_sides.append((LineString(line), side))
        if "id" in k:
            G.kerb_by_id[k["id"]] = (LineString(line), side)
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
    _root = _P(__file__).resolve().parent.parent
    cand_cache = {}

    def cands(path):
        if path not in cand_cache:
            cand_cache[path] = _json.loads((_root / path).read_text())
        return cand_cache[path]

    island_surfaces = []
    for i, isl in enumerate(feats.get("islands", [])):
        g = isl["geom"] if "geom" in isl else shape({"outline": isl["outline"], "round": isl.get("round", 0.0), "id": f"island{i}"})
        if isl.get("kerb", True):
            G.kerb_around(g)
            g = g.buffer(-0.15)
        island_surfaces.append({"id": isl.get("id", f"island{i}"), "type": isl.get("type", "grass"), "geom": g, "variant": isl.get("variant", {})})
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
    for st in feats.get("strips", []):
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
        geoms.append(({"id": "fill", "type": feats.get("fill", "asphalt_road")}, rest))
        G.taken = unary_union([G.taken, rest])
    by_type = {}
    for s, g in geoms:
        key = "grass" if s["type"].startswith("grass") else s["type"]
        by_type[key] = unary_union([by_type.get(key, Polygon()), g])
    decals = []
    for d in feats.get("details", []):
        if d["type"] in ("manhole", "valve"):
            decals.append((tx.manhole() if d["type"] == "manhole" else tx.manhole(n=64), tuple(d["at"]), d.get("d", 0.65 if d["type"] == "manhole" else 0.25), d.get("rot", 0.0)))
        elif d["type"] == "grate":
            decals.append((tx.grate(), tuple(d["at"]), d.get("size", 0.5), d.get("rot", 0.0)))
    crack_lines = [(LineString(d["line"]), d.get("width", 0.015), 1.0) for d in feats.get("details", []) if d["type"] == "crack"]
    for idx, (s, g) in enumerate(geoms):
        stype = s["type"]
        others = {k: v for k, v in by_type.items() if k != ("grass" if stype.startswith("grass") else stype)}
        layers = recipe(stype, s, feats, others)
        cr = [c for c in crack_lines if c[0].intersects(g)]
        if stype.startswith("asphalt") and s.get("variant", {}).get("cracking", 0):
            cr += random_cracks(g, s["variant"]["cracking"], seed=idx)
        polys = [p for p in getattr(g, "geoms", [g]) if p.area > 0.01]
        for j, p in enumerate(polys):
            dec = [d for d in decals if p.buffer(0.3).contains(Point(d[1]))]
            img, bbox_ = bake(frame, p, layers, px=px, seed=idx * 10 + j, decals=dec, cracks=cr)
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

        cand = _json.loads((_P(__file__).resolve().parent.parent / m["file"]).read_text())["markings"]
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
