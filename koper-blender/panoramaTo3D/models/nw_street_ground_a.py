"""Ground of the street in front of building 100200000319077596 (Ferrarska ulica, Koper): VERSION A.

Version A = the approach of models/nw_street_ground.py (FEATURES -> p3d groundgen), corrected with the measured layers
of the specialist pass (models/data/layers/):
  - kerbs.json     34 kerb face lines snapped to the raw lidar, each with its type per stretch (barrier, low, edging,
                   mountable, sloped, dropped), height, top width and colour; replaces every kerb of the old model.
                   Built by p3d/variant_a/groundkit.py: Ground.kerb_typed.
  - surfaces.json  234 regions tiling the extent, with type and daylight colour (the old model's layout with the
                   old_fill bug fixed: box(*HAND) -> ext_box(HAND), the south footway widened, the side-road corner,
                   the beds by the 1987 building, footways along the side road south); 58 real defects.
  - markings.json  every marking re-measured on the orthophoto (255 items; the two bicycle hulls at confidence 0.35 dropped).
Islands are rebuilt from the measured kerb rings (median nose at a 28.1, triangle island, separator, paved island with
kerbs on W and S only, raised entrance walk); where an old region and a new kerb disagree, the region is cut at the
kerb and the generous road / path passes at the end fill what is left (see p3d/groundgen.py: below_kerbs/above_kerbs).

Frame: the building's frame (a along the north-west facade, b towards the building), moved to the area origin.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from p3d.frame import Frame
from p3d.variant_a.groundgen import ext_box, generate

AREA = "areas/nw-street"
CAND = "models/data/nw_street_ground.candidates.json"
HAND = (-10.0, 70.0, -40.0, 0.0)      # the part described by hand in the first version (kept for tools that read it)
RB_C, RB_R = (-34.02, -36.21), 18.51
ID = "koper-office-nw-street"
KIND = "ground"
FRAME = Frame([-3.86, -13.9], [44.33, 44.98])
EXTENT = (-62.0, 85.0, -70.0, 30.0)
INFERRED = ["paver/gravel extent along the office facade west of a 54 (building shadow)",
            "cycle path edge under the two pines west of the office building",
            "inside of the west island (only seen from above)",
            "gaps between the separator pieces are not mapped: built as one continuous raised strip",
            "far-side lamp posts except the one at a 43.6", "face of the keep-right sign on the paver median nose (seen from behind)",
            "STOP text on the side road exit lane is not modelled"]

LAYERS = Path(__file__).resolve().parent / "data" / "layers"
KL = json.loads((LAYERS / "kerbs.json").read_text())
SL = json.loads((LAYERS / "surfaces.json").read_text())
ML = json.loads((LAYERS / "markings.json").read_text())
KB = {k["id"]: k for k in KL["kerbs"]}
RG = {r["id"]: r for r in SL["regions"]}

# --- kerbs: all from the measured layer (already snapped; no snapping here) -------------------------------------------
NOT_ROAD = {"s_path", "s_walk", "walk_w", "walk_e", "e_foot_grass", "rb_grass"}   # low side is not carriageway
NO_STRIP = {"sep_n", "sep_s"}                                                        # the separator's top is its own island
KERBS = []
for k in KL["kerbs"]:
    q = {key: k[key] for key in ("id", "line", "raised", "type", "sections", "top_width_m", "face_width_m", "colour") if key in k}
    q["road"] = k["id"] not in NOT_ROAD
    q["cut"] = q["road"] and k["id"] not in NO_STRIP  # the 0.45 m separator: a 1.2 m cut band would cross it
    q["strip"] = k["id"] not in NO_STRIP
    q["note"] = f"{k.get('note', '')} | {k.get('evidence', '')} (conf {k.get('confidence')})"
    KERBS.append(q)


def ring(kid):
    return Polygon(KB[kid]["line"]).buffer(0)


def region(rid):
    r = RG[rid]
    return Polygon(r["outline"], r.get("holes", [])).buffer(0)


# --- islands (top priority; later ones first). Their kerbs are the typed kerb lines above. ----------------------------
APRON = ring("rb_apron_edge")
RB_GRASS = ring("rb_grass")
MEDIAN = ring("median")
SEPARATOR = Polygon([[5.88, -31.95]] + KB["sep_n"]["line"] + KB["sep_s"]["line"]).buffer(0)  # joined to the triangle island tip (no road gap)
TRI = ring("tri_island")
PAVED_W = Polygon(KB["paved_w"]["line"] + [[-5.95, -36.45]]).buffer(0)
WALK = Polygon(KB["walk_w"]["line"] + KB["walk_e"]["line"] + [[1.9, -9.6], [-2.8, -10.0]]).buffer(0)
ISLANDS = [
    {"id": "rb_apron", "geom": APRON.difference(RB_GRASS), "kerb": False, "type": "setts", "colour": RG["rb_apron"]["colour"],
     "note": "granite-sett truck apron; its outer edge is the 4 cm low kerb rb_apron_edge with a 0.25 m flat band; the setts slope up"
             " ~12 cm to the grass kerb (terrain carries it)"},
    {"id": "rb_grass", "geom": RB_GRASS, "kerb": False, "type": "grass", "colour": RG["rb_grass"]["colour"],
     "variant": {"dryness": 0.05, "stripes": True, "stripe_deg": 20.0, "stripe_w": 1.2},
     "note": "mown bright yellow-green island with mowing stripes (check views T10/T11)"},
    {"id": "median", "cut_low": ['median'], "geom": MEDIAN, "kerb": False, "type": "grass", "colour": RG["median"]["colour"],
     "variant": {"dryness": 0.5, "dry_edges": True},
     "note": "raised cambered grass median, rounded nose at a 28.1 (kerbs.json median: the old pointed nose from a 21.8 does not exist)"},
    {"id": "separator", "geom": SEPARATOR, "kerb": False, "type": "kerb", "colour": [172, 172, 166],
     "note": "0.45 m raised concrete separator from the triangle island tip to the median nose (sep_n/sep_s faces)"},
    {"id": "tri_island", "cut_low": ['tri_island'], "geom": TRI, "kerb": False, "type": "grass", "colour": RG["tri_island"]["colour"],
     "variant": {"dryness": 0.4, "dry_edges": True}, "note": "triangle grass island from its measured kerb ring (bevelled W face)"},
    {"id": "paved_island", "cut_low": ['paved_w'], "geom": PAVED_W, "kerb": False, "type": "asphalt_path", "colour": RG["paved_island"]["colour"],
     "note": "paved island W of the crossing: kerbed on W and S only (granite bullnose), ramps on N and E"},
    {"id": "kerb_island", "cut_low": ['near_kerb'], "geom": region("kerb_island"), "kerb": False, "type": "grass", "colour": RG["kerb_island"]["colour"],
     "variant": {"dryness": 0.4}, "note": "grass behind the near kerb: flush with the path on its other sides"},
    {"id": "walk", "cut_low": ['walk_w', 'walk_e'], "geom": WALK, "kerb": False, "type": "concrete", "colour": RG["walk_west"]["colour"],
     "note": "concrete walk to the entrance, raised 25 cm over the lawn between walk_w and walk_e (b -6..0.6)"},
    {"id": "n_island", "cut_low": ['n_island'], "geom": region("n_island_0"), "kerb": False, "type": "asphalt_path", "colour": RG["n_island_0"]["colour"]},
    {"id": "n_wedge", "cut_low": ['n_wedge_w', 'n_wedge_e'], "geom": region("n_wedge"), "kerb": False, "type": "concrete", "colour": RG["n_wedge"]["colour"]},
    {"id": "w_island", "cut_low": ['w_island'], "geom": region("w_island"), "kerb": False, "type": "asphalt_path", "colour": RG["w_island"]["colour"]},
    {"id": "sw_head", "cut_low": ['sw_head', 'sw_head_w', 'sw_head_e'], "geom": region("sw_head_0"), "kerb": False, "type": "asphalt_path", "colour": RG["sw_head_0"]["colour"]},
    {"id": "sw_tail", "cut_low": ['sw_tail'], "geom": region("sw_tail"), "kerb": False, "type": "blocks", "colour": RG["sw_tail"]["colour"]},
]
ISLAND_REGIONS = {"rb_apron", "rb_grass", "median", "tri_island", "paved_island", "kerb_island", "walk_west", "n_island_0",
                  "n_wedge", "w_island", "sw_head_0", "sw_tail"}

# --- surfaces: the measured regions (type + daylight colour), cut at the kerbs they must not cross ---------------------
GRASS_VARIANT = {"lawn": {"dryness": 0.15}, "sw_lawn": {"dryness": 0.15}, "strip": {"dryness": 0.3, "dry_edges": True},
                 "verge_far": {"dryness": 0.45, "dry_edges": True}, "grass_measured": {"dryness": 0.3, "dry_edges": True}}
ROAD_TYPES = {"asphalt_road"}


def family(rid):
    return rid.rsplit("_", 1)[0] if rid.rsplit("_", 1)[-1].isdigit() else rid


SURFACES = []
for r in SL["regions"]:
    if r["type"] == "kerb" or r["id"] in ISLAND_REGIONS or r.get("area_m2", 1) < 0.005:
        continue  # kerb tops are built by the kerbs; islands above
    s = {"id": r["id"], "type": r["type"], "outline": r["outline"], "holes": r.get("holes", []), "colour": r["colour"],
         "note": f"{r.get('condition', '')} | {r.get('evidence', '')} (conf {r.get('confidence')})"}
    if r["type"] in ROAD_TYPES:
        s["below_kerbs"] = 1.2
    elif r["type"] != "under_building":
        s["above_kerbs"] = 1.2
    if r["type"] == "under_building":
        s["px"] = 0.3
    if r["type"] == "grass":
        s["variant"] = GRASS_VARIANT.get(family(r["id"]), {"dryness": 0.25})
    SURFACES.append(s)
# what the islands no longer take: old median nose (a 21.8-28), the old triangle island's margin, the old walk's margin
SURFACES += [
    {"id": "nose_rest", "type": "asphalt_road", "geom": region("median").union(region("tri_island")).union(region("paved_island")).buffer(0.3),
     "colour": RG["eastbound_0"]["colour"], "below_kerbs": 1.2, "note": "road where the old islands were too large"},
    {"id": "walk_rest", "type": "grass", "geom": region("walk_west").buffer(0.3), "colour": RG["strip2"]["colour"],
     "variant": {"dryness": 0.2}, "above_kerbs": 1.2, "note": "lawn beside the narrower walk"},
]
ROADS = unary_union([region(r["id"]) for r in SL["regions"] if r["type"] == "asphalt_road"])
PATHS = unary_union([region(r["id"]) for r in SL["regions"] if r["type"] == "asphalt_path" and r["id"] not in ISLAND_REGIONS])
GRASSES = unary_union([region(r["id"]) for r in SL["regions"] if r["type"] == "grass" and r["id"] not in ISLAND_REGIONS])
LATE = [
    {"id": "road_rest", "type": "asphalt_road", "geom": ROADS.buffer(3.0), "colour": (140, 139, 138), "below_kerbs": 1.2,
     "note": "carriageway up to the kerbs where a region stopped short of a moved kerb"},
    {"id": "path_rest", "type": "asphalt_path", "geom": PATHS.buffer(1.6), "colour": (152, 148, 145), "above_kerbs": 1.2,
     "note": "footway up to the kerbs where a region stopped short of a moved kerb"},
    {"id": "grass_rest", "type": "grass", "geom": GRASSES.buffer(1.6), "colour": (100, 116, 64), "above_kerbs": 1.2,
     "variant": {"dryness": 0.3}, "note": "grass up to the kerbs where a grass region stopped short of a moved kerb"},
]

# --- details: the real defects (surfaces.json "defects") ---------------------------------------------------------------
DETAILS = []
for d in SL["defects"]:
    q = {k: v for k, v in d.items() if k != "size" or isinstance(v, (int, float))}
    q["note"] = f"{d.get('size', '')} | {d.get('evidence', '')}"
    if d["type"] == "crack":
        q["darkness"] = float(np.clip(0.5 * (1 - np.mean(d.get("colour", (60, 60, 62))) / 150), 0.12, 0.3))  # bake px 4.5 cm: a crack is one texel, keep it faint
    if d["type"] in ("manhole", "valve") and isinstance(d.get("size"), (int, float)):
        q["d"] = d["size"]
    DETAILS.append(q)

# --- markings: re-measured layer (drop the unconfirmed bicycle hulls) ---------------------------------------------------
MARKINGS = []
for m in ML["markings"]:
    if m.get("confidence", 1) < 0.4:
        continue
    MARKINGS.append({k: v for k, v in m.items() if k not in ("evidence", "group")})

FEATURES = {
    "context": {
        "trees": [[33.4, -11.7, 2.8], [40.2, -12.6, 3.1], [49.1, -11.4, 3.0], [58.2, -10.8, 3.7]],
        "lanes": [[[-10, -21.0], [70, -21.0]], [[-10, -24.6], [70, -24.6]], [[-10, -32.9], [70, -32.9]], [[-10, -37.6], [70, -37.6]]],
    },
    "kerbs": KERBS,
    "islands": ISLANDS,
    "surfaces": SURFACES,
    "late_surfaces": LATE,
    "fill": "asphalt_path",
    "fill_colour": (150, 147, 145),
    "details": DETAILS,
    "markings": MARKINGS,
    "props": [
        {"type": "lamp_post", "at": [5.25, -18.75], "height": 9.6, "arm": 1.6, "facing": [0, -1], "note": "lidar"},
        {"type": "lamp_post", "at": [34.75, -17.25], "height": 9.6, "arm": 1.6, "facing": [0, -1], "note": "lidar"},
        {"type": "lamp_post", "at": [53.75, -17.0], "height": 9.6, "arm": 1.6, "facing": [0, -1], "note": "lidar"},
        {"type": "lamp_post", "at": [43.6, -40.9], "height": 9.6, "arm": 1.6, "facing": [0, 1], "note": "shadow in the orthophoto"},
        {"type": "dome", "at": [5.19, -29.34], "note": "white concrete half-domes with a red band (T11 views)"},
        {"type": "dome", "at": [10.24, -28.99]},
        {"type": "dome", "at": [14.76, -28.64]},
        {"type": "dome", "at": [21.45, -28.38]},
        {"type": "bollard", "at": [70.0, -9.6], "material": "bollard_white", "note": "steel post at the wedge tip (check view T13)"},
        {"type": "sign", "at": [-6.5, -29.3], "kind": "delineator", "facing": [-0.6, 0.8], "size": 1.0, "plate_z": 0.4,
         "note": "yellow-black delineator by the paved island's south-east corner, facing the roundabout exit (check view T12 jC42yv)"},
        {"type": "sign", "at": [1.0, -31.6], "kind": "give_way", "facing": [1, 0],
         "note": "give-way sign at the triangle island nose (review: check views show it there, not at the OSM node (-4.6,-40.4))"},
        {"type": "sign", "at": [1.5, -1.2], "kind": "no_stopping", "facing": [0, -1], "note": "NW facade sheet, position approximate"},
        {"type": "sign", "at": [-56.0, 15.0], "kind": "keep_right", "facing": [-0.354, 0.935], "size": 0.6, "plate_z": 1.6,
         "note": "keep-right sign on the nose of the paver median (check view T30 mThUJU)"},
        *[{"type": "sign", "at": at, "kind": "right", "facing": f, "size": 0.6, "plate_z": 1.0, "note": n} for at, f, n in (
            ((-50.8, -31.8), (-0.97, 0.24), "on the roundabout island facing the west arm (check view T10 3VmhtD)"),
            ((-43.5, -49.8), (0.55, -0.83), "facing the north arm (check view T00 Xqd0Vz)"),
            ((-50.5, -44.5), (0.1, 1.0), "review: the face is seen from the south-west arm side (was (-0.85,-0.53), edge-on)"),
            ((-18.0, -32.2), (0.97, 0.24), "facing the east arm (check view T11 LXDXWc)"))],
    ],
}



# --- colour calibration (round 2) ---------------------------------------------------------------------------------------
# The layer colours are street-photo samples (sunlit, camera exposure lifted). Rendered with the check-view lighting they
# came out much paler than the same photos (asphalt rendered ~200 grey where photo T12 z5UPYc / T24 8Cp5NT shows ~120-130,
# warm mid grey). The hue is kept; the value is scaled per material so the render matches the photos.
CAL = {"asphalt_road": 0.72, "asphalt_path": 0.75, "concrete": 0.85, "concrete_steps": 0.85, "setts": 0.85, "blocks": 0.85,
       "kerb": 0.85, "gravel": 0.95, "dirt": 0.9, "under_building": 0.8, "pavers": 0.8}


def _cal(t, c):
    f = CAL.get(t, 1.0)
    return [int(round(v * f)) for v in c] if c is not None else None


for _s in FEATURES["surfaces"] + FEATURES["late_surfaces"] + FEATURES["islands"]:
    if _s.get("colour") is not None:
        _s["colour"] = _cal(_s["type"], _s["colour"])
FEATURES["fill_colour"] = _cal("asphalt_path", FEATURES["fill_colour"])
for _k in FEATURES["kerbs"]:
    if "colour" in _k:
        _k["colour"] = _cal("kerb", _k["colour"])
for _d in FEATURES["details"]:
    if _d["type"] in ("patch", "pothole") and "colour" in _d:
        _d["colour"] = _cal("asphalt_road", _d["colour"])


def chaikin(pts, n=2):
    """Corner cutting: smooths the 0.4-0.7 m jogs that a per-station snap leaves in a curved kerb (ends kept)."""
    P = np.asarray(pts, float)
    for _ in range(n):
        Q = [P[0]]
        for p, q in zip(P[:-1], P[1:]):
            Q += [0.75 * p + 0.25 * q, 0.25 * p + 0.75 * q]
        Q.append(P[-1])
        P = np.asarray(Q)
    return np.round(P, 3).tolist()


def _rescale(sections, old_len, new_len):
    f = new_len / old_len
    return [{**q, "from_m": q["from_m"] * f, "to_m": q["to_m"] * f} for q in sections]


# rb_exit_strip1 and se_cycle end 0.6 m apart at (-14, -13): one continuous kerb in the photo (check view T22 m2EFcF)
for _k in FEATURES["kerbs"]:
    if _k["id"] == "rb_exit_strip1":
        _k["line"] = _k["line"] + [KB["se_cycle"]["line"][-1]]

# side_w: the photo (T24 8Cp5NT) shows one smooth curve; the measured line has jogs at b -9 and -5.5
for _k in FEATURES["kerbs"]:
    if _k["id"] in ("side_w",):
        L0 = LineString(_k["line"]).length
        _k["line"] = chaikin(_k["line"])
        _k["sections"] = _rescale(_k.get("sections", []), L0, LineString(_k["line"]).length)



# long measured lines (points every ~2 m, +-5 cm scatter) read as wavy in the street views (T13 KaLWgF): light smoothing
def _smooth_pts(pts, k=2):
    P = np.asarray(pts, float)
    for _ in range(k):
        P[1:-1] = 0.25 * P[:-2] + 0.5 * P[1:-1] + 0.25 * P[2:]
    return np.round(P, 3).tolist()


for _m in FEATURES["markings"]:
    if _m["type"] == "line" and len(_m["line"]) >= 6 and LineString(_m["line"]).length > 10:
        _m["line"] = _smooth_pts(_m["line"])


def build(terrain):
    return generate(FRAME, terrain, EXTENT, FEATURES)
