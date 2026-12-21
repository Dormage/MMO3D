"""Ground of area koper-p0b-a400700_46050_200x200: 200 x 200 m around Titov trg (Koper old town), version D way of
working (models/nw_street_ground_d.py): version C's generator (p3d/variant_c/genc.py) on layers read from the panorama
ground view.

Area: E 400700-400900, N 46050-46250 (EPSG:3794), origin E 400800 N 46150. Old town: mostly pedestrian stone paving,
narrow streets, the cathedral, the Praetorian Palace and the loggia on the square; traffic only on the roads round the
edge. The job has Google's poses only (no alignment.json): seeded from panoramas.json with tilt, roll and the grid
convergence (p3d.area.Area.google_poses), then fitted with tools.groundedit (lidar intensity,
panoramas made to agree, smooth warps) into models/data/poses/a400700_46050_200x200.json.

What the area looks like (step 1 of the build-ground skill; panoramas and check photos, Nov 2026 redo):
- kind: old-town pedestrian square (Titov trg, a -10..40 b -25..25) with the cathedral, loggia and Praetorian palace,
  narrow stone-paved lanes, and asphalt roads with parking round the east and south edge (a > 40, b > 60);
- surfaces: large worn limestone slabs in courses on the square (stone_slabs; west half 0.4-0.6 m courses of ~1.7:1
  slabs, east half wider courses of near-square slabs, course_deg tilted 5-10 deg in places), newer sawn slabs in the
  lanes (stone_slabs_sawn), light limestone bands and borders (stone_band region / line), granite sett lines in
  asphalt and slabs (sett_line), dished limestone gutters (drain_channel) and slots (slot_drain), asphalt roads,
  car parks and patches, concrete footways, lawns, planted beds and tree pits, steps;
- kerbs: stone and concrete barrier kerbs along the roads, kerbed tree pits and planted beds, lowered kerbs at
  crossings; the square itself has no kerbs (flush bands and gutters);
- markings: white and yellow parking bays and hatching, zebra crossings, lane lines, arrows, painted text (PRIVAT);
- furniture: lamp posts, flexible red-white bollards, stone bollards, traffic and parking signs, direction panels,
  bins, benches, manholes and gratings, cabinets; one-offs: the well head and monuments on the square.
Poses: refitted Nov 2026 (dense bundle + warps on reliable tiles, G1 judged on response >= 0.3 tiles: see
out/a400700_46050_200x200_ground/g1_report.md); Dec 2026 camera heights held at the rig height (tools.groundedit RIG_H) and
the 2024 road panoramas refit to the lidar with it (g1_report.md, top). PROVISIONAL for the square: redo when alignment.json or full newer
panoramas of the square arrive. Switched off in the ground view: POSES_OFF.

Frame: a = east, b = south (the usual mirrored frame, b to the right of a), metres from the area origin.

Layers: models/data/a400700_46050_200x200/ (kerbs, surfaces, markings, furniture), base layers in its base/; the
shared tools take both from this file (tools.common.layer_dirs): uv run python -m tools.<tool> a400700_46050_200x200_ground.
Surfaces use the shared old-town vocabulary (p3d/variant_c/vocab.py: stone_slabs, stone_slabs_sawn, stone_band,
sett_paving, planted_bed; lines sett_line, stone_band, drain_channel, slot_drain); no materials of its own. The
current layer (automatic passes, 'paving' + ground_material flag_lime for the stone) fails tools.layercheck and the
build until the layer agents redo it with those types.

Lidar: class 8 in this part of the old town is roofs (CLSS square 400_46): only class 2 makes the terrain, and class 8
counts as building / object, never as ground.
Photos: 46 panoramas of October 2024 (mostly the edge roads) and 104 of 2013-2020 (most of the square). The lidar and the
orthophoto (2025) decide geometry; what comes only from photos older than 2022 is listed in OLD_PHOTOS_ONLY (manifest
key "from_old_photos_only").
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from p3d.frame import Frame

AREA = "areas/a400700_46050_200x200"
ID = "koper-p0b-a400700_46050_200x200"
KIND = "ground"
FRAME = Frame([0.0, 0.0], [1.0, 0.0])  # a east, b south
EXTENT = (-100.0, 100.0, -100.0, 100.0)  # exactly the area bbox
ROOT = Path(__file__).resolve().parent.parent
LAYERS = ROOT / "models" / "data" / "a400700_46050_200x200"  # kerbs, surfaces, markings, furniture of this model
VIEWS: list[str] = []  # Street View links the user checks
INFERRED: list[str] = []  # filled from the layers' notes (see _inferred)
OLD_PHOTOS_ONLY: list[str] = []  # what only photos older than 2022 show (see _old_only)
REPORT: dict = {}
# panorama poses: provisional for the square (g1_report.md); panoramas switched off in the ground view (control.json)
POSES_STATUS = "provisional: redo when alignment.json or full newer panoramas of the square arrive"
POSES_OFF = ["Wv5FHfe-X2voLdepcUiheg", "u_Po8QHliMimgzue5dIaKQ", "LJTY5anuijY7q10gjxzEyQ", "dy5w1SWqsMd2227la4-jtQ"]  # LJTY5a: school zone ghosts; dy5w1S: ~6 m off the lidar / ortho in the NE car park (round 8), a refit stays in its local minimum
POSE_REPORT = {"file": "models/data/poses/a400700_46050_200x200.json", "status": POSES_STATUS, "switched_off": POSES_OFF,
         "fitted": 98, "panoramas": 150, "weak_zones": ["NE car park a 55-95 b -55..-30 (distant grazing views; lidar decides)", "school zone a 40-55 b -74..-60 (ghosted paint)"],
         "misalign": {"all_tiles": {"tiles": 95, "median_cm": 8.6, "p90_cm": 44.1},
                      "reliable_tiles_response_ge_0.3": {"tiles": 79, "median_cm": 6.1, "p90_cm": 19.0},
                      "camera_heights": {"rig_h_m": 2.48, "max_off_cm": 5.6, "before_rig_prior": "1.48-4.20 m, 73 of 125 more than 15 cm off"},
                      "before_redo_all_tiles": {"tiles": 118, "median_cm": 30.5, "p90_cm": 92.0}},
         "report": "out/a400700_46050_200x200_ground/g1_report.md"}

ASPHALT = {"strength": 1.25}
SURFSEG_DEFAULT = {"road": "stone_slabs", "side": "stone_slabs"}  # tools.surfseg: the panoramas' road / pavement on the
# pedestrian squares is stone slabs where the base layer has no kind that fits

# The ground view itself (Street View derived: local only), for engines that paint the ground with it
GROUND_PHOTO = {"image": f"out/groundview/{Path(AREA).name}/edit/groundview.jpg", "a0": EXTENT[0] - 5, "b0": EXTENT[2] - 5,
                "px": 0.025}


def layers(vegetation=False):
    names = ("kerbs", "surfaces", "markings", "furniture", "structures") + (("vegetation",) if vegetation else ())
    out = {}
    for k in names:
        f = LAYERS / f"{k}.json"
        out[k] = json.loads(f.read_text()) if f.exists() else ({"kerbs": []} if k == "kerbs" else {"markings": []} if k == "markings"
                                                                else {"items": []} if k in ("furniture",) else {})
    return out


def _notes(key):
    """Every layer's list `key` (strings), for the manifest."""
    out = []
    for k in ("kerbs", "surfaces", "markings", "furniture", "structures"):
        f = LAYERS / f"{k}.json"
        if f.exists():
            out += [f"{k}: {s}" for s in json.loads(f.read_text()).get(key, [])]
    return out


INFERRED = _notes("inferred")
OLD_PHOTOS_ONLY = _notes("old_photos_only")
INFERRED += [f"from photos older than 2022 only (2025 lidar/orthophoto agree on geometry; look may have changed): {s}"
             for s in OLD_PHOTOS_ONLY]


def backing(G, terrain, step=1.5, below=0.03, low=1.5):
    """One continuous sheet under all surfaces (as nw_street_ground_d.backing): the surface pieces do not share border
    vertices, so hairline cracks would show the sky; the sheet follows the lowest ground within `low` m, `below` down."""
    from scipy.ndimage import minimum_filter

    from p3d.semantics import sem

    A0, A1, B0, B1 = EXTENT
    a = np.arange(A0, A1 + 1e-9, step)
    b = np.arange(B0, B1 + 1e-9, step)
    aa, bb = np.meshgrid(a, b)
    xy = FRAME.to_world(np.c_[aa.ravel(), bb.ravel(), np.zeros(aa.size)])[:, :2]
    k = int(round(low / 0.25)) | 1
    T = terrain.__class__.__new__(terrain.__class__)
    T.__dict__.update(terrain.__dict__)
    T.z = minimum_filter(terrain.z, size=k)
    from p3d.variant_c.genc import backing_depth

    zz = T(xy) - backing_depth(G, np.c_[aa.ravel(), bb.ravel()], below)
    G.material("ground_backing", (118, 118, 112), rough=0.95, sem=sem("ground_backing", "base", "asphalt"))
    mat = "ground_backing"
    base = len(G.v[mat])
    V = np.c_[xy, zz]
    G.v[mat].extend(V.tolist())
    G.uv[mat].extend(np.zeros((len(V), 2)).tolist())
    G.uvw[mat].extend(xy.tolist())
    H, W = aa.shape
    idx = np.arange(H * W).reshape(H, W) + base
    q00, q01, q10, q11 = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    tris = np.r_[np.c_[q00, q01, q11], np.c_[q00, q11, q10]]
    t0 = V[tris[:, 0] - base]
    t1 = V[tris[:, 1] - base]
    t2 = V[tris[:, 2] - base]
    up = np.cross(t1 - t0, t2 - t0)[:, 2] > 0
    tris[~up] = tris[~up][:, [0, 2, 1]]
    G.f[mat].extend(map(tuple, tris.tolist()))
    return len(tris)


def build(terrain):
    from p3d.variant_c.genc import generate

    G = generate(FRAME, terrain, EXTENT, layers(), cache=ROOT / "out" / "a400700_46050_200x200_ground" / "texcache",
                 report=REPORT, asphalt=ASPHALT)
    REPORT["backing_triangles"] = backing(G, terrain)
    print("build report:", json.dumps(REPORT, default=str)[:4000])
    return G


# Raised class-2 features (p3d.area.raised_cells) are not ground from 0.8 m up here (default 1.5 m, kept for nw-street's
# hedges): the cathedral's apse plinth, planter and cafe walls, the loggia's raised edge stood 0.6-1.1 m as terrain
# spikes in the build's terrain check and check round 1 (out/a400700_46050_200x200_ground/checks/round1.md).
TERRAIN_RAISED = {"rise": 0.8, "low": 0.4}
