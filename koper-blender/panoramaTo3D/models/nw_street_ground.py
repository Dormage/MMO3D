"""Ground of the street in front of building 100200000319077596 (Ferrarska ulica, Koper): test area.

Phase 1 (recognition): FEATURES below, read from the ground sheets (out/nw_street_ground/sheets: T*_street.jpg
for markings, kerbs and details, T*_ortho.jpg for layout, T*_lidar.jpg for kerb steps and grass) and lidar
profiles across the street; checked with tools/featurecheck.py. Phase 2 (3D): p3d/groundgen.py.
Frame: the building's frame (a along the north-west facade towards the north corner, b towards the
building; the facade is at b = 0.8), moved to the area origin.

Positions: the orthophoto and lidar decide where things are; the street sheets (panoramas projected on the
terrain) are sharper but place things near the path up to ~1 m too far from the cameras here, so they are
used for what and how, and for positions only close to the cameras (markings on the carriageway).

The extension (everything outside HAND, see EXT_* at the end) was first generated straight from the automatic
candidates and looked like debris; it is now described like the hand part: kerbs traced from lidar zoom sheets and
snapped to the step, islands and roads as outlines, markings as clean shapes through measured centres.
"""
from __future__ import annotations

from p3d.frame import Frame
from shapely.geometry import LineString, Point, box

from p3d.groundgen import generate

AREA = "areas/nw-street"
CAND = "models/data/nw_street_ground.candidates.json"
HAND = (-10.0, 70.0, -40.0, 0.0)      # the part described by hand (first version of this model)
HAND_K = (-14.5, 70.5, -40.5, 0.5)    # ... and the margin its hand-drawn kerbs reach into
RB_C, RB_R = (-34.02, -36.21), 18.51  # roundabout: grass kerb circle fitted to the lidar step (std 4 cm)
RB_APRON = 20.09                      # outer edge of the granite-sett apron: low kerb, 4.6 cm (lidar fit, same centre)
RB_DASH_C, RB_DASH_R = (-33.94, -36.32), 24.97  # dashed edge of the circulating carriageway (orthophoto dashes fitted)
ID = "koper-office-nw-street"
KIND = "ground"
FRAME = Frame([-3.86, -13.9], [44.33, 44.98])
EXTENT = (-62.0, 85.0, -70.0, 30.0)  # whole roundabout, up to building 100200000309443550, 15 m further east, and one 30 m row onto the office building's side
# Street View links that read well (from the user): checked in every tools.checkviews run, next to the per-tile views
VIEWS = [
    "https://www.google.com/maps/@45.5442301,13.7345054,4a,75y,118.71h,81.3t/data=!3m7!1e1!3m5!1szQeAXIqFkI35eD-NRqzi1A!2e0",
    "https://www.google.com/maps/@45.5442392,13.7342939,4a,75y,32.03h,76.19t/data=!3m7!1e1!3m5!1se3kWlmN9i7ac5s89pqpNSw!2e0",
    "https://www.google.com/maps/@45.5443908,13.7345397,4a,75y,255.42h,66.26t/data=!3m7!1e1!3m5!1sz5UPYcZh7DaGqGttyEQMBw!2e0",
    "https://www.google.com/maps/@45.5442878,13.7341807,4a,75y,65.08h,79.32t/data=!3m7!1e1!3m5!1sLXDXWc1EMHPK_M7J4Gxd3w!2e0",
]
INFERRED = ["west end (a < -3): side road edge and walk only partly seen", "grass pavers in the building's shadow",
            "gully grates between the two seen ones are not added"]

import numpy as np

RB_ROAD = None  # set below


def smooth(pts, n=40):
    """Smooth curve through the points (Catmull-Rom), for curved lines and kerbs."""
    P = np.asarray(pts, float)
    P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, max(2, n // (len(P) - 3)), endpoint=False):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return np.round(out, 3).tolist()


def skewed_zebra(first, last, n, length, width, axis_deg):
    """Stripes whose centres run from `first` to `last`, each `length` long along axis_deg (from +a), `width` wide."""
    d = np.array([np.cos(np.radians(axis_deg)), np.sin(np.radians(axis_deg))])
    w = np.array([-d[1], d[0]])
    out = []
    for c in np.linspace(first, last, n):
        out.append([list(c - d * length / 2 - w * width / 2), list(c + d * length / 2 - w * width / 2),
                    list(c + d * length / 2 + w * width / 2), list(c - d * length / 2 + w * width / 2)])
    return out


K_NEAR, M_S, M_N, K_FAR, PATH_EDGE = -19.3, -26.4, -30.1, -39.0, -17.2
# west kerb of the side road at the building's north corner, curving south (street sheet T13, read with its context)
SIDE_KERB = [[56.0, -19.0], [57.3, -17.2], [59.6, -15.0], [62.4, -13.0], [64.4, -11.2], [65.5, -10.0], [66.6, -7.0], [67.2, -4.0],
             [67.5, -1.5], [67.6, 0.0]]
# ^ below b -10 the lidar step runs at a 67.5 (zoom L6), not 66.2; b -10..-3 is a dropped kerb: the emergency access
#   over the grass pavers (sign "intervencijska pot", check view T24 8Cp5NT)
# ^ west kerb of the side road: lidar kerb step (north-corner close-up, a 52-82) and the street sheet; 2.5 m further
#   east than the first version, which had followed the building's shadow edge in the orthophoto
# West corner, read from a close-up of the orthophoto + lidar (a -14..8, b -24..3) and the panorama zQeAXI
# looking south-east at it (heading 119 deg, from a -1, b -24).
STRIP1 = [[-14.0, -13.3], [-5.6, -17.6], [-5.0, -17.0], [-14.0, -10.6]]        # grass strip behind the roundabout-exit kerb
STRIP2 = [[-14.0, -4.8], [-3.3, -10.5], [-3.8, 0.0], [-14.0, 0.0]]             # lawn west of the walk
WEST_ASPHALT = [[-14.0, -10.6], [-5.0, -17.0], [-4.6, K_NEAR], [2.0, K_NEAR], [2.0, -13.8], [1.9, -9.5],
                [-3.3, -10.5], [-14.0, -4.8]]                                   # cycle path widening into a small plaza
WALK = [[-3.3, -10.5], [1.9, -9.5], [2.1, 0.0], [-3.8, 0.0]]                    # concrete walk to the entrance
RB_ROAD = Point(*RB_C).buffer(29.0, 96)  # circulating carriageway and the arms' mouths; islands and kerbs cut it
HATCH = [[66.5, -15.0], [71.5, -15.0], [70.3, -8.5]]  # hatched wedge between the two lanes (orthophoto close-up, check view T13)

FEATURES = {
    "context": {
        "trees": [[33.4, -11.7, 2.8], [40.2, -12.6, 3.1], [49.1, -11.4, 3.0], [58.2, -10.8, 3.7]],   # from the area's trees.json
        "lanes": [[[-10, -21.0], [70, -21.0]], [[-10, -24.6], [70, -24.6]],                           # lane centres, for wheel tracks
                  [[-10, -32.9], [70, -32.9]], [[-10, -37.6], [70, -37.6]]],
    },
    "kerbs": [
        {"line": [[-1.5, K_NEAR], [56.0, K_NEAR]], "raised": "left", "drops": [[0.0, 4.6]],
         "note": "path side; lidar step +0.15 m; dropped at the crossing (street sheet T00)"},
        {"id": "side_kerb", "line": SIDE_KERB, "raised": "left", "snap": True, "drops": [[13.2, 20.5]],
         "note": "west kerb of the side road, curving south past the building's north corner (T13); snapped to the lidar step"},
        {"id": "far_kerb", "line": [[2.0, -43.0], [5, -41.8], [8, -41.0], [14, -40.3], [20, -39.9], [30, -39.5], [40, -39.1], [50, -38.8],
                                    [60, -38.9], [70, -39.1], [85.5, -39.4]], "snap": True,
         "note": "far side: a gentle curve (lidar profiles: b -41.0 at a 8, -39.9 at 20, -38.8 at 50), snapped to the step; dropped at the crossing west of a 2"},
        {"line": [[-5.6, -17.6], [-10.0, -15.35], [-14.0, -13.3]], "raised": "right",
         "note": "kerb of the roundabout exit along grass strip 1 (lidar step, close-up)"},
    ],
    "islands": [
        {"id": "rb_apron", "geom": Point(*RB_C).buffer(RB_APRON, 96), "type": "setts",
         "note": "granite-sett truck apron r 18.51-20.09, low kerb outside, sloping up to the grass kerb (lidar profile; check views T00, T10)"},
        {"id": "rb_grass", "geom": Point(*RB_C).buffer(RB_R, 96), "type": "grass", "variant": {"dryness": 0.08},
         "note": "grass island, kerb 0.15 m (lidar circle fit); mown, bright green (check view T11 LXDXWc)"},
        {"outline": [[21.8, -28.75], [27.5, -27.2], [31.0, M_S], [70.5, M_S], [86.0, -26.7], [86.0, -31.1], [70.5, -30.4], [30.0, M_N], [25.0, -29.7]], "round": 0.5,
         "type": "grass", "variant": {"dryness": 0.7},
         "note": "grass median, pointed nose from a = 21.8 (orthophoto grass); lidar kerbs at -26.4 and -30.1; dry and weedy"},
        {"outline": [[-1.0, -29.2], [0.5, -29.0], [5.8, -31.3], [4.3, -34.3], [0.0, -34.5], [-1.0, -33.8]], "round": 0.6, "type": "grass",
         "variant": {"dryness": 0.5}, "note": "triangular grass island: lidar kerb ring and NDVI, orthophoto close-up (a -16..10, b -42..-24)"},
        {"outline": [[-9.0, -36.4], [-9.0, -28.5], [-5.9, -28.4], [-5.9, -36.4]], "round": 0.3, "type": "asphalt_path",
         "note": "paved island west of the crossing, kerbed (lidar L-shaped kerb step; check view T00 shows asphalt and a delineator)"},
        {"outline": [[0.3, -19.0], [3.0, -19.25], [10.6, -19.25], [11.6, -18.6], [10.6, -17.5], [3.0, -17.5], [1.0, -17.9]], "round": 0.4,
         "type": "grass", "variant": {"dryness": 0.4}, "note": "grass island behind the kerb: extent from lidar NDVI profiles (b -19.25..-17.5) and orthophoto; the photo shows it (its grid is ~1.5 m off at that range)"},
    ],
    "strips": [{"outline": [[-0.5, -30.8], [30.0, -30.8], [30.0, -30.4], [-0.5, -30.4]], "note": "narrow raised separator (lidar +0.1 m)"}],
    "surfaces": [
        {"id": "side_road", "type": "asphalt_road", "outline": [[56.0, K_NEAR], [70.0, K_NEAR], [70.0, 0.0]] + SIDE_KERB[::-1],
         "variant": {"tone": "light", "cracking": 0.4}, "note": "side road: lighter, older asphalt with long cracks (T13)"},
        {"id": "path", "type": "asphalt_path", "outline": [[-3.0, K_NEAR], [56.0, K_NEAR], [56.9, -18.4], [57.3, PATH_EDGE], [13.0, PATH_EDGE],
                                                         [10.0, -13.8], [2.0, -13.8], [2.0, K_NEAR]],
         "note": "shared path; grass edge at -17.2 east of a 13 (lidar NDVI, ortho); wider (to -13.5) by the corner: lidar NDVI profiles at a 3-9, panorama zQeAXI"},
        {"id": "walk_west", "type": "concrete", "outline": WALK, "note": "concrete walk to the entrance (ortho close-up, panorama zQeAXI)"},
        {"id": "strip1", "type": "grass", "outline": STRIP1, "variant": {"dryness": 0.5}, "note": "grass strip (ortho, lidar NDVI)"},
        {"id": "strip2", "type": "grass", "outline": STRIP2, "variant": {"dryness": 0.3}, "note": "lawn west of the walk"},
        {"id": "west_asphalt", "type": "asphalt_path", "outline": WEST_ASPHALT,
         "note": "cycle path between the grass strips, widening into the plaza at the crossing"},
        {"id": "side_walk", "type": "asphalt_path", "geom": LineString(SIDE_KERB).buffer(2.3, single_sided=True),
         "note": "footway round the corner and along the side road, 2.3 m inside the kerb (check view T24 8Cp5NT)"},
        {"id": "pavers", "type": "pavers", "outline": [[1.9, -9.5], [2.0, -13.8], [10.0, -13.8], [11.0, -12.0], [14.0, -6.3], [54.0, -6.3],
                                                      [57.0, -10.5], [62.0, -12.6], [64.4, -11.2], [65.3, -8.0], [65.8, -4.0], [66.2, 0.0], [2.1, 0.0]],
         "round": 0.6, "wobble": 0.15, "wavelength": 4.0,
         "note": "grass pavers along the facade; by the walk they reach the path (panorama zQeAXI)"},
        {"id": "lawn", "type": "grass", "outline": [[-10.0, PATH_EDGE], [70.0, PATH_EDGE], [70.0, 0.0], [-10.0, 0.0]],
         "variant": {"dryness": 0.25}, "note": "lawn with the pines (whatever the surfaces above leave of this box)"},
        {"id": "verge_far", "type": "grass", "outline": [[5.0, -40.0], [70.0, -40.0], [70.0, -37.5], [5.0, -37.5]], "wobble": 0.08,
         "on_side": {"kerb": "far_kerb", "raised": True, "width": 4.0},
         "variant": {"dryness": 0.6}, "note": "grass verge beyond the far kerb (orthophoto)"},
        {"id": "far_carriageway", "type": "asphalt_road", "outline": [[-10.0, -42.0], [70.0, -42.0], [70.0, M_N], [-10.0, M_N - 0.7]],
         "on_side": {"kerb": "far_kerb", "raised": False, "width": 12.0},
         "variant": {"tone": "light", "cracking": 0.15}, "note": "westbound, lighter and newer in the orthophoto"},
        {"id": "old_fill", "type": "asphalt_road", "geom": box(*HAND), "note": "the eastbound carriageway and the crossings (rest of the hand-described box)"},
    ],
    "fill": "asphalt_path",  # outside roads, grass and the hand-described part: footways and paved areas
    "details": [
        {"type": "patch", "outline": [[13.6, -26.3], [45.2, -26.3], [45.0, -19.45], [13.4, -19.45]], "material": "asphalt_dark",
         "note": "resurfaced stretch, darker in the orthophoto"},
        {"type": "crack", "line": [[19.0, -21.4], [19.6, -22.3], [20.1, -23.5], [21.0, -24.6]], "note": "T01"},
        {"type": "crack", "line": [[37.8, -21.9], [38.6, -23.2], [39.2, -24.4], [40.1, -26.0]], "note": "T01"},
        {"type": "crack", "line": [[16.3, -35.0], [16.8, -33.6], [17.4, -31.5]], "note": "T01"},
        {"type": "crack", "line": [[45.5, -24.6], [47.0, -24.1], [48.6, -24.5], [50.5, -24.0], [52.0, -24.4], [54.5, -23.9]], "note": "T02"},
        {"type": "manhole", "at": [32.8, -17.9], "note": "on the path (T01)"},
        {"type": "valve", "at": [33.9, -18.0], "note": "small cover next to it (T01)"},
        {"type": "manhole", "at": [-4.4, -37.4], "note": "T00, two covers side by side"},
        {"type": "manhole", "at": [-2.9, -37.0], "note": "T00"},
        {"type": "manhole", "at": [0.5, -19.9], "note": "T00, by the kerb at the crossing"},
        {"type": "grate", "at": [-4.2, -18.4], "size": 0.55, "note": "T00"},
        {"type": "manhole", "at": [30.6, -33.3], "note": "T01"},
        {"type": "grate", "at": [31.7, -19.55], "size": 0.45, "note": "gully at the kerb (T01)"},
        {"type": "grate", "at": [54.5, -19.55], "size": 0.45, "note": "gully at the kerb (T02)"},
        {"type": "manhole", "at": [61.5, -18.0], "note": "on the side-road zebra (corner close-up)"},
        {"type": "valve", "at": [57.6, -18.3], "note": "T13"},
        {"type": "grate", "at": [69.5, -15.6], "size": 0.5, "note": "gully at the hatch tip (corner close-up, check view T13)"},
        {"type": "grate", "at": [66.6, -12.5], "size": 0.8, "note": "square iron cover in the lane (corner close-up)"},
        {"type": "grate", "at": [64.0, -2.4], "size": 0.6, "note": "square cover by the kerb (corner close-up)"},
    ],
    # Measured, not drawn: every position below comes from the orthophoto candidates (tools.extract,
    # models/data/nw_street_ground.candidates.json; candidates are named by position, m<a><b>). Regular markings are written as clean
    # shapes through the measured ends; irregular ones (skewed zebra, give-way triangle) use the candidate outline.
    # --- the extension (outside HAND): see EXT_* below; grass from the lidar NDVI, cut back at the low side of kerbs
    "grass_candidates": [{"file": CAND, "outside": HAND, "exclude": ["g-033.9-036.1"], "variant": {"dryness": 0.4}, "above_kerbs": True}],
    "markings": [
        {"type": "line", "line": [[1.1, -23.4], [24.4, -23.0]], "width": 0.15, "note": "solid lane line after the crossing"},
        {"type": "dashed", "line": [[26.4, -22.92], [70.0, -22.5]], "dash": 3.0, "gap": 3.35, "phase": 0.0,
         "note": "then dashed:, dash 3.0, period 6.35"},
        {"type": "line", "line": [[5.3, -28.3], [30.4, -26.9]], "width": 0.2, "note": "edge line onto the median nose"},
        {"type": "line", "line": [[3.1, -37.75], [25.4, -35.5]], "width": 0.15, "note": "far side: solid lane line by the junction"},
        {"type": "dashed", "line": [[28.9, -35.5], [70.0, -35.0]], "dash": 2.5, "gap": 3.5, "phase": 0.0,
         "note": "far side dashes:, dash 2.5, period 6.0"},
        {"type": "arrow", "tip": [48.5, -24.36], "direction": [1, 0], "length": 4.8, "note": ""},
        {"type": "arrow", "tip": [48.3, -21.0], "direction": [1, 0], "length": 4.8, "note": ""},
        {"type": "arrow", "tip": [10.2, -35.05], "direction": [-1, 0], "length": 4.9, "note": ""},
        {"type": "arrow", "tip": [10.4, -38.7], "direction": [-1, 0], "length": 5.1, "kind": "straight_left", "note": ", wide: with a turn"},
        {"type": "arrow", "tip": [29.2, -33.77], "direction": [-1, 0], "length": 4.8, "note": ""},
        {"type": "arrow", "tip": [30.5, -37.5], "direction": [-1, 0], "length": 4.8, "kind": "straight_left", "note": ""},
        {"type": "arrow", "tip": [53.9, -33.23], "direction": [-1, 0], "length": 4.75, "note": ""},
        {"type": "arrow", "tip": [53.8, -37.03], "direction": [-1, 0], "length": 4.8, "kind": "straight_left", "note": ", wide"},
        {"type": "zebra", "start": [-1.15, -27.95], "end": [-1.15, -19.3], "length": 4.0, "stripe": 0.55, "gap": 0.45,
         "wear": 0.3, "note": "rows.. at pitch 1.0, stripes a -3.15..0.85"},
        {"type": "squares", "start": [-6.0, -27.75], "end": [-4.95, -18.1], "size": 0.65, "gap": 0.35,
         "note": "cycle crossing: column"},
        {"type": "hatch", "outline": HATCH, "spacing": 0.9, "angle_deg": 50.0, "width": 0.3, "border": 0.15,
         "note": "hatched wedge between the lanes (orthophoto close-up, check view T13)"},
        {"type": "line", "line": [[70.3, -8.5], [70.55, -4.0], [70.8, 0.0]], "width": 0.15, "note": "lane divider continuing from the wedge tip"},
        {"type": "polygon", "outline": [[71.5, -15.25], [75.0, -15.25], [75.0, -14.85], [71.5, -14.85]], "note": "stop line, exit lane (east of a 70: next area)"},
        {"type": "dashed", "line": [[-14.0, -8.3], [-11.5, -9.6], [-10.0, -10.4], [-8.6, -11.3], [-7.3, -12.1], [-6.0, -13.6], [-5.0, -15.3],
                                    [-4.3, -17.0], [-3.7, -19.0]], "dash": 0.9, "gap": 0.9, "width": 0.12, "note": "cycle path centre line (ortho close-up)"},
        {"type": "line", "line": smooth([[-6.2, -11.6], [-4.3, -13.0], [-3.2, -14.8], [-2.7, -16.6], [-2.5, -18.2], [-2.45, -19.2]]), "width": 0.15,
         "note": "curved edge line of the cycle path (ortho close-up, panorama zQeAXI)"},
        {"type": "zebra", "start": [56.1, -17.6], "end": [70.0, -17.6], "length": 3.0, "stripe": 0.6, "gap": 0.4,
         "wear": 0.5, "note": "over the side road:, pitch 1.0"},
        *[{"type": "polygon", "outline": q, "note": "far crossing: skewed zebra, stripes at 21 deg"}
          for q in skewed_zebra([-1.29, -35.69], [0.61, -39.29], 5, length=4.2, width=0.55, axis_deg=21.0)],
        {"type": "squares", "start": [-4.4, -39.9], "end": [-5.3, -36.9], "size": 0.55, "gap": 0.45, "note": ""},
        {"type": "squares", "start": [2.7, -39.7], "end": [1.25, -34.6], "size": 0.55, "gap": 0.45, "note": ""},
        {"type": "triangle_outline", "outline": [[4.73, -36.92], [4.23, -34.92], [8.53, -35.38]], "width": 0.3,
         "note": "give way, from the hull of"},
    ],
    "props": [
        {"type": "lamp_post", "at": [5.25, -18.75], "height": 9.6, "arm": 1.6, "facing": [0, -1], "note": "lidar"},
        {"type": "lamp_post", "at": [34.75, -17.25], "height": 9.6, "arm": 1.6, "facing": [0, -1], "note": "lidar"},
        {"type": "lamp_post", "at": [53.75, -17.0], "height": 9.6, "arm": 1.6, "facing": [0, -1], "note": "lidar"},
        {"type": "dome", "at": [5.19, -29.34], "note": "white concrete half-domes with a red band (T11 views); positions from the orthophoto"},
        {"type": "dome", "at": [10.24, -28.99], "note": ""},
        {"type": "dome", "at": [14.76, -28.64], "note": ""},
        {"type": "dome", "at": [21.45, -28.38], "note": ""},
        {"type": "bollard", "at": [70.0, -9.6], "material": "bollard_white", "note": "steel post at the wedge tip (check view T13)"},
        {"type": "sign", "at": [-8.0, -32.6], "kind": "delineator", "facing": [-1, 0], "size": 1.0, "plate_z": 0.4,
         "note": "yellow-black delineator on the paved island (check view T00; post shadow in the orthophoto)"},
        {"type": "sign", "at": [-4.6, -40.4], "kind": "give_way", "facing": [1, 0], "note": "OSM node/12252432884, SI:2101"},
        {"type": "sign", "at": [1.5, -1.2], "kind": "no_stopping", "facing": [0, -1], "note": "NW facade sheet, position approximate"},
    ],
}



# =================================================================================================================
# The extension (everything outside HAND): roundabout, its four arms, the north lawn and the 1987 building's front,
# the street east of a 70 with the side road, and the row south of b 0 by the office building.
# Read from zoom sheets (tools.zoom: orthophoto + lidar steps at 3-5 cm/px) and the check views; kerbs are drawn
# within ~0.5 m and snapped to the lidar step (p3d/snap.py: raised side and height measured, reported by the build);
# markings measured on the orthophoto (bar ends and centres at 1.6 cm/px crops, candidates for dash centres).
# =================================================================================================================
from shapely.geometry import LineString, Polygon

from p3d.groundgen import ext_box

_EXT = ext_box(EXTENT).buffer(-0.05)


def clip(poly):
    g = Polygon(poly).intersection(_EXT)
    return [g] if g.geom_type == "Polygon" and g.area > 0.01 else [q for q in getattr(g, "geoms", []) if q.area > 0.01]


def clip_line(pts):
    g = LineString(pts).intersection(_EXT)
    return [list(q.coords) for q in getattr(g, "geoms", [g]) if q.geom_type == "LineString" and q.length > 0.3]


def arc(c, r, a0, a1, step=1.5):
    t = np.radians(np.arange(a0, a1 + 1e-6, step))
    return [[round(c[0] + r * np.cos(v), 3), round(c[1] + r * np.sin(v), 3)] for v in t]


def zebra_bars(first, last, n, length, width, axis_deg, note):
    return [{"type": "polygon", "outline": g, "note": note} for q in skewed_zebra(first, last, n, length, width, axis_deg) for g in clip(q)]


def dashes(centres, length, width, note, along=None):
    """Dash polygons at measured centres; along = direction of the line (from neighbouring centres if None)."""
    C = np.asarray(centres, float)
    out = []
    for i, c in enumerate(C):
        d = np.asarray(along, float) if along is not None else C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]
        d = d / np.linalg.norm(d)
        w = np.array([-d[1], d[0]])
        q = [c - d * length / 2 - w * width / 2, c + d * length / 2 - w * width / 2, c + d * length / 2 + w * width / 2, c - d * length / 2 + w * width / 2]
        out += [{"type": "polygon", "outline": g, "note": note} for g in clip([list(map(float, v)) for v in q])]
    return out


def teeth(first, last, n, base, height, apex, note):
    """Give-way 'shark teeth': n triangles in a row, apex towards `apex` (unit vector)."""
    F, L, A = np.asarray(first, float), np.asarray(last, float), np.asarray(apex, float)
    d = (L - F) / np.linalg.norm(L - F)
    out = []
    for c in np.linspace(F, L, n):
        q = [c - d * base / 2 - A * height / 2, c + d * base / 2 - A * height / 2, c + A * height / 2]
        out += [{"type": "polygon", "outline": g, "note": note} for g in clip([list(map(float, v)) for v in q])]
    return out


def border(outline, offset, width, note):
    """Painted border line `offset` m outside an island outline."""
    P = Polygon(outline)
    ring = P.buffer(offset + width / 2, join_style="mitre").difference(P.buffer(offset - width / 2, join_style="mitre")).intersection(_EXT)
    return [{"type": "polygon", "outline": g, "note": note} for g in getattr(ring, "geoms", [ring]) if g.area > 0.01]


# --- kerbs: drawn from the lidar zoom sheets (L1-L6), snapped to the step -------------------------------------------
EXT_KERBS = [
    ("nw_road", [(-62, -62.0), (-61.2, -62.6), (-58, -64.3), (-55, -65.9), (-52, -67.3), (-49, -68.6), (-46, -69.9), (-43.5, -71.0)],
     "south kerb of the road north of the NW median: the path behind it is raised"),
    ("nw_median", [(-60.0, -57.3), (-56, -59.1), (-52, -60.8), (-48, -62.6), (-45, -64.1), (-42, -65.2), (-39, -65.9), (-35, -67.0),
                   (-32, -68.1), (-29.5, -69.4), (-27.5, -70.7)], "south kerb of the grass median between the NW road and the roundabout arm"),
    ("n_island", [(-22.6, -66.4), (-23.7, -65.8), (-18.1, -61.8), (-17.1, -65.1), (-17.0, -65.6)],
     "north arm splitter, south part: V-shaped kerb; open (at grade) where the zebras cross (check view T01 nEMOZl)"),
    ("n_wedge_w", [(-19.7, -69.1), (-18.6, -71.0), (-17.8, -72.5)], "north arm splitter beyond the crossing, west kerb"),
    ("n_wedge_e", [(-16.2, -68.6), (-15.2, -71.3), (-14.6, -72.5)], "north arm splitter beyond the crossing, east kerb"),
    ("ne", [(-8.25, -72), (-9.4, -69), (-10, -67), (-10.5, -63), (-10.3, -60), (-10, -57.5), (-9, -54.5), (-7.5, -52), (-5.5, -49), (-3, -46)],
     "east kerb of the north arm: grass strip and cycle path behind"),
    ("w_island", [(-61.9, -44.4), (-61.9, -46.3), (-57.9, -46.5), (-59.4, -40.2), (-60.6, -36.7), (-62, -37.9)],
     "triangular splitter island of the west arm (continues west of the area)"),
    ("sw_west", [(-62, -24.3), (-59, -18.9), (-55.8, -12.5)], "west kerb of the south-west arm's mouth: raised footway behind"),
    ("sw_head", [(-47.25, -8.0), (-45, -8.5), (-42.5, -7.75), (-42.25, -5.5)], "head of the south-west splitter island"),
    ("sw_head_w", [(-49.6, -2.6), (-47.25, -8.0)], "west side of the splitter head (check view T20 jwr64i: one long raised island)"),
    ("sw_head_e", [(-42.25, -5.5), (-45.1, -1.0)], "east side of the splitter head"),
    ("se_cycle", [(-37, -2), (-35, -3.5), (-30, -6), (-25, -8), (-20, -10), (-15, -12.8), (-14, -13.3)],
     "kerb between the roundabout and the grass strip along the cycle path (continues the hand kerb at the west corner)"),
    ("sw_exit_w", [(-55.75, -4.6), (-55.9, -2), (-58.5, 4), (-60.5, 9), (-62, 12.5)], "west kerb of the south-west exit carriageway"),
    ("sw_tail", [(-50, -1.5), (-53, 5.5), (-57, 15.25), (-56.2, 15.7), (-55.5, 15.25), (-52, 8), (-46.5, 0.5)],
     "narrow paver median between the two south-west carriageways (check view T20 z4Iub-)"),
    ("sw_median_w", [(-41.5, 3.25), (-45.5, 10), (-49, 15.5), (-53, 22), (-57, 29), (-58, 31)],
     "west kerb of the grass median between the entry carriageway and the cycle path"),
    ("s_path", [(-27.2, 14.5), (-28.5, 19), (-29.5, 21.5), (-32, 28), (-33, 31)], "west kerb of the footpath south past the office building"),
    ("s_walk", [(-22, 10), (-18, 8), (-14.5, 6)], "kerb along the walk by the office building's north-west side"),
    ("e_side_w", [(67.6, 0), (68.5, 10), (69.75, 20), (70.25, 27), (70.5, 31)], "west kerb of the side road south (grass strip behind)"),
    ("e_side_e", [(76.5, -17), (74.5, -14.5), (73.3, -12), (73, -8), (73, -5), (73.3, 0), (74, 5), (74.8, 10), (75.5, 15), (76, 20),
                  (76.5, 25), (76.75, 31)], "east kerb of the side road, curving into the main street's south kerb"),
    ("e_main_s", [(79.6, -19.7), (83, -19.9), (86, -20)], "main street, south kerb east of the side road (dropped at the zebra)"),
]
FEATURES["kerbs"] += [{"id": k, "line": [list(map(float, p)) for p in line], "snap": True, "note": note} for k, line, note in EXT_KERBS]

# --- islands (surfaces only; their kerbs are the snapped lines above) ------------------------------------------------
N_ISLAND = [(-23.7, -65.8), (-18.1, -61.8), (-17.1, -65.1), (-17.2, -65.9), (-22.6, -66.6)]
W_ISLAND = [(-62.0, -46.3), (-57.9, -46.5), (-59.4, -40.2), (-60.6, -36.7), (-62.0, -37.9)]
SW_HEAD = [(-47.25, -8.0), (-45, -8.5), (-42.5, -7.75), (-42.25, -5.5), (-45.3, -1.2), (-49.4, -2.9)]   # one island with the tail
SW_TAIL = [(-49.4, -2.9), (-50, -1.5), (-53, 5.5), (-57, 15.25), (-56.2, 15.7), (-55.5, 15.25), (-52, 8), (-46.5, 0.5), (-45.3, -1.2)]
FEATURES["islands"] += [
    {"id": "n_island", "outline": N_ISLAND, "kerb": False, "type": "asphalt_path", "note": "raised asphalt (check view T01 nEMOZl)"},
    {"id": "n_wedge", "outline": [(-19.7, -69.1), (-16.2, -68.6), (-14.6, -72.5), (-17.8, -72.5)], "kerb": False, "type": "concrete",
     "note": "light in the orthophoto"},
    {"id": "w_island", "outline": W_ISLAND, "kerb": False, "type": "asphalt_path", "note": "dark grey with weeds in the orthophoto; inside not seen up close"},
    {"id": "sw_head", "outline": SW_HEAD, "kerb": False, "type": "asphalt_path", "note": "raised asphalt inside a painted border"},
    {"id": "sw_tail", "outline": SW_TAIL, "kerb": False, "type": "blocks", "note": "interlocking concrete pavers (check view T20 z4Iub-)"},
]

# --- surfaces ---------------------------------------------------------------------------------------------------------
FEATURES["surfaces"] += [
    {"id": "site", "type": "dirt", "outline": [(82.0, -8.5), (86, -10), (86, 31), (84.5, 31), (83.0, 20), (82.0, 10), (81.0, 2), (81.2, -4)],
     "note": "building site east of the side road: gravel and earth (orthophoto)"},
    {"id": "entrance_red", "type": "paving", "variant": {"colour": (158, 72, 62)}, "outline": [(50.7, -50.0), (52.8, -50.0), (52.8, -44.0), (50.7, -44.0)],
     "note": "red strip on the 1987 building's entrance walk (orthophoto)"},
    {"id": "entrance_walk", "type": "concrete", "outline": [(48.8, -52.2), (55.0, -52.2), (55.0, -38.0), (48.8, -38.0)],
     "on_side": {"kerb": "far_kerb", "raised": True, "width": 15.0}, "note": "entrance walk from the street to the 1987 building"},
    {"id": "bench_pad", "type": "concrete", "outline": [(35.2, -50.6), (40.0, -50.6), (40.0, -49.6), (35.2, -49.6)], "note": "orthophoto"},
    {"id": "bench_walk", "type": "concrete", "outline": [(37.3, -53.0), (38.2, -53.0), (38.2, -50.6), (37.3, -50.6)], "note": "orthophoto"},
    {"id": "plaza_w", "type": "concrete", "outline": [(-36, 4.0), (-33, 4.0), (-31, 7.3), (-27.3, 7.1), (-24.6, 10.3), (-24.3, 16.8), (-27.6, 17.4),
                                                       (-31, 14.8), (-36, 14.5)], "note": "light paving west of the office building (orthophoto)"},
    {"id": "walk_nw", "type": "concrete", "outline": [(-24.6, 10.3), (-21, 9.2), (-14.4, 6.0), (-11, 4.6), (-10.4, 5.6), (-14, 7.6), (-20.5, 10.9), (-24.3, 12.4)],
     "note": "walk along the office building's north-west side"},
    {"id": "path_s", "type": "concrete", "outline": [(-27.6, 17.4), (-24.6, 17.0), (-27.5, 24), (-30.0, 31), (-33, 31), (-29.8, 21)],
     "note": "footpath south past the office building"},
]
ROAD = {"type": "asphalt_road", "below_kerbs": 1.2}
FEATURES["late_surfaces"] = [
    {**ROAD, "id": "circulating", "geom": RB_ROAD, "variant": {"cracking": 0.2},
     "note": "circulating carriageway (apron and grass island take the middle) and the mouths of the arms"},
    {**ROAD, "id": "nw_road", "outline": [(-62, -61.4), (-61.2, -62.0), (-58, -63.7), (-55, -65.3), (-52, -66.7), (-49, -68.0), (-46, -69.3),
                                          (-43.5, -70.4), (-41, -72), (-62, -72)], "note": "road north of the NW median"},
    {**ROAD, "id": "north", "variant": {"cracking": 0.15},
     "outline": [(-62, -56.5), (-56, -58.6), (-48, -62.1), (-42, -64.7), (-35, -66.5), (-29.5, -68.9), (-27.3, -70.0), (-26.5, -72), (-8.0, -72),
                 (-9.0, -69), (-9.6, -67), (-10.0, -63), (-9.8, -60), (-9.5, -57.5), (-8.4, -54.6), (-7.0, -52), (-5.0, -49), (-2.6, -46.4),
                 (-3, -40), (-34, -40), (-62, -46.0)], "note": "the NW arm, the north arm either side of its splitter, and the ring between"},
    {**ROAD, "id": "west", "outline": [(-62, -46.0), (-34, -40), (-34, -30), (-50, -14), (-55.0, -12.7), (-58.6, -19.0), (-61.6, -24.4), (-62, -24.6)],
     "note": "west arm around its splitter island"},
    {**ROAD, "id": "south_west", "variant": {"cracking": 0.1},
     "outline": [(-55.0, -12.7), (-50, -14), (-40, -12), (-38, -6), (-37, -2.5), (-41, 2.8), (-45.0, 9.6), (-48.6, 15.2), (-52.6, 21.7), (-56.6, 28.7),
                 (-57.6, 31), (-62, 31), (-62, 13.2), (-60.0, 9.2), (-58.0, 4.2), (-55.4, -2.0), (-55.3, -4.6)],
     "note": "south-west arm: exit and entry carriageways either side of the paver median"},
    {**ROAD, "id": "main_east", "outline": [(70, -41.5), (86, -41.5), (86, -19.4), (78, -19.2), (77.5, -19.3), (70, -19.3)],
     "on_side": {"kerb": "far_kerb", "raised": False, "width": 25.0}, "note": "the main street east of a 70"},
    {**ROAD, "id": "side_south", "variant": {"tone": "light", "cracking": 0.3},
     "outline": [(70, -19.3), (77.5, -19.3), (75.0, -14.5), (73.8, -12), (73.5, -5), (73.8, 0), (75.3, 10), (76.5, 20), (77.2, 31), (68, 31), (67.0, 0), (70, -1)],
     "note": "side road south (continues the hand side road)"},
]

FEATURES["details"] += [
    {"type": "manhole", "at": at, "d": 0.9, "note": "round covers in concrete rings on the roundabout's grass (white rings in the orthophoto)"}
    for at in ((-43.0, -45.5), (-34.75, -40.25), (-27.5, -50.0))
]

# --- markings ---------------------------------------------------------------------------------------------------------
EXT_MARKS = []
# roundabout: dashed edge of the circulating carriageway, with the lane lines that leave it into the arms
RB_DASH = dict(type="dashed", width=0.15, dash=1.0, gap=0.95, note="dashed circle r 24.97 (orthophoto dashes, fitted)")
for pts in (
    [(-62, -50.8), (-58, -52.4), (-55, -53.4), (-53.43, -54.14), (-51.77, -55.01), (-50.21, -55.85)] + [tuple(p) for p in arc(RB_DASH_C, RB_DASH_R, -127, -36)]
    + [(-13.46, -50.72), (-11.6, -48.4), (-9.73, -46.07), (-8.6, -44.75), (-7.17, -43.25), (-5.73, -41.97), (-4.6, -41.0)],
    [(-14.69, -18.68), (-18.02, -16.51), (-19.86, -15.33)] + [tuple(p) for p in arc(RB_DASH_C, RB_DASH_R, 57, 148)]
    + [(-56.93, -25.23), (-58.19, -26.89), (-61.0, -30.6), (-62, -31.8)],
):
    for part in clip_line(pts):
        EXT_MARKS.append({**RB_DASH, "line": [list(map(float, p)) for p in part]})
# north arm
EXT_MARKS += zebra_bars((-16.5, -66.5), (-10.8, -65.35), 7, 4.2, 0.55, 90.0, "north arm exit zebra: bar ends at 1.6 cm/px")
EXT_MARKS += zebra_bars((-24.88, -71.56), (-21.44, -68.09), 6, 4.0, 0.55, -44.0, "north arm entry zebra (mostly north of the area)")
EXT_MARKS.append({"type": "line", "width": 0.15, "line": [[-24.4, -65.0], [-18.0, -61.0], [-16.8, -61.3], [-16.8, -64.3]],
                  "note": "edge line round the splitter's south part"})
EXT_MARKS.append({"type": "dashed", "width": 0.12, "dash": 1.0, "gap": 1.0, "note": "cycle path centre line east of the north arm (dash centres)",
                  "line": [[-6.18, -72], [-6.5, -70], [-6.77, -68.05], [-6.85, -66.6]]})
EXT_MARKS.append({"type": "dashed", "width": 0.12, "dash": 1.0, "gap": 1.0, "note": "the same line south of the zebra",
                  "line": [[-6.9, -62.6], [-6.85, -61.02], [-6.53, -59], [-6.09, -57],
                           [-5.54, -55.24], [-4.69, -53.28], [-3.7, -51.56], [-2.45, -49.95], [-1.25, -48.4]]})
EXT_MARKS += dashes([(-5.9, -65.4), (-5.9, -64.47), (-5.9, -63.55)], 4.0, 0.5, "zebra over the cycle path: three bars (candidates, check view T02 _Ilykm)",
                    along=(1, 0))
EXT_MARKS += zebra_bars((0.38, -41.5), (0.65, -42.45), 2, 4.2, 0.55, 21.0, "far crossing: the two bars north of the hand part")
# west and north-west arms
EXT_MARKS += zebra_bars((-62.9, -55.55), (-62.9, -46.7), 10, 4.0, 0.5, 0.0, "west arm zebra (just inside the area's west edge)")
EXT_MARKS += zebra_bars((-60.25, -71.1), (-61.45, -62.55), 10, 3.9, 0.55, -8.0, "north-west road zebra")
EXT_MARKS += border(W_ISLAND, 0.6, 0.15, "painted border round the west island")
# south-west arm
EXT_MARKS += zebra_bars((-55.1, -6.41), (-49.79, -3.52), 7, 4.2, 0.6, 112.0, "south-west exit zebra: bars at 1.6 cm/px")
EXT_MARKS += zebra_bars((-45.12, -0.85), (-40.6, 1.63), 6, 4.16, 0.6, -52.0, "south-west entry zebra")
EXT_MARKS.append({"type": "squares", "start": [-55.0, -11.76], "end": [-47.88, -7.76], "size": 0.56, "gap": 0.46, "note": "cycle crossing over the exit"})
EXT_MARKS.append({"type": "squares", "start": [-42.28, -4.64], "end": [-37.6, -2.0], "size": 0.56, "gap": 0.5, "note": "cycle crossing over the entry"})
EXT_MARKS += teeth((-46.24, 1.6), (-42.72, 3.52), 5, 0.55, 0.6, (-0.484, 0.875), "give-way teeth before the entry zebra")
EXT_MARKS.append({"type": "triangle_outline", "outline": [[-47.04, 4.16], [-44.96, 5.2], [-47.76, 8.0]], "width": 0.3, "note": "give-way triangle"})
EXT_MARKS.append({"type": "arrow", "tip": [-48.4, 9.2], "direction": [0.537, -0.844], "length": 5.2, "kind": "straight_left",
                  "note": "straight-and-left arrow, entry carriageway (check view T30 mThUJU)"})
EXT_MARKS.append({"type": "hatch", "outline": [(-57.4, 16.0), (-56.0, 16.4), (-61.0, 26.0), (-62.0, 25.2)], "spacing": 0.8, "angle_deg": 30.0,
                  "width": 0.3, "border": 0.15, "note": "hatched continuation of the paver median"})
EXT_MARKS.append({"type": "dashed", "width": 0.12, "dash": 1.0, "gap": 1.0, "note": "cycle path centre line, continuing the hand one west and south (dash centres)",
                  "line": [[-14.0, -8.3], [-14.96, -7.31], [-16.66, -6.27], [-18.41, -5.34], [-20.23, -4.53], [-22.09, -3.77], [-24.0, -3.0], [-26.0, -2.2],
                           [-27.7, -1.6], [-29.43, -0.99], [-31.24, -0.24], [-33.0, 0.7], [-34.65, 1.82], [-36.19, 3.19], [-37.54, 4.69], [-38.67, 6.35],
                           [-39.73, 8.05], [-40.76, 9.81], [-41.78, 11.46], [-42.77, 13.17], [-43.77, 14.9], [-44.82, 16.63], [-45.83, 18.36],
                           [-46.84, 20.09], [-47.84, 21.78], [-48.87, 23.54], [-49.9, 25.31], [-50.91, 27.06], [-51.85, 28.74], [-52.84, 30.5]]})
# main street east of a 70, side road
EXT_MARKS += dashes([(71.72, -22.79), (78.28, -23.05), (84.83, -23.3)], 2.7, 0.15, "lane dashes east of a 70 (candidate centres)", along=(1, -0.04))
EXT_MARKS += dashes([(72.15, -35.22), (78.3, -35.47), (84.5, -35.79)], 2.6, 0.15, "far lane dashes east of a 70", along=(1, -0.05))
EXT_MARKS.append({"type": "zebra", "start": [70.1, -17.6], "end": [79.1, -17.6], "length": 3.0, "stripe": 0.6, "gap": 0.4, "wear": 0.5,
                  "note": "side-road zebra east of a 70 (to a 79.6 in the orthophoto)"})
EXT_MARKS += dashes([(71.4, 4.8), (72.0, 10.2), (72.4, 15.6), (72.9, 21.0), (73.3, 26.4)], 2.6, 0.12,
                    "side road centre dashes (faint in the building's shadow; midway between the kerbs)", along=(0.08, 1))
FEATURES["markings"] += EXT_MARKS

FEATURES["props"] += [
    {"type": "sign", "at": [-56.0, 15.0], "kind": "keep_right", "facing": [-0.354, 0.935], "size": 0.6, "plate_z": 1.6,
     "note": "keep-right sign on the nose of the paver median (check view T30 mThUJU)"},
    *[{"type": "sign", "at": at, "kind": "right", "facing": f, "size": 0.6, "plate_z": 1.0, "note": n} for at, f, n in (
        ((-50.8, -31.8), (-0.97, 0.24), "on the roundabout island facing the west arm (check view T10 3VmhtD)"),
        ((-43.5, -49.8), (0.55, -0.83), "facing the north arm (check view T00 Xqd0Vz)"),
        ((-50.5, -44.5), (-0.85, -0.53), "facing the north-west arm (check view T10 l6Mh0p)"),
        ((-18.0, -32.2), (0.97, 0.24), "facing the east arm (check view T11 LXDXWc)"))],
    {"type": "lamp_post", "at": [43.6, -40.9], "height": 9.6, "arm": 1.6, "facing": [0, 1], "note": "shadow in the orthophoto"},
]

def build(terrain):
    return generate(FRAME, terrain, EXTENT, FEATURES)
