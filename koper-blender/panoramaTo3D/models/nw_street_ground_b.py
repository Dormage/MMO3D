"""Ground of the nw-street area, version B: built only from the measured layers (models/data/layers/*.json).

kerbs.json (typed kerbs snapped to the raw lidar), surfaces.json (regions with daylight colours, defects,
materials) and markings.json (paint measured on the orthophoto) are turned into geometry by p3d/variant_b/gen.py:
regions draped on the lidar terrain with fine tiling textures (aggregate, blades, setts) and vertex colours for
their measured colour and tone; kerbs as typed cross-sections; defects as decals and surface splits.

Written here only what the layers lack:
- island outlines where a kerb ring decides them (the surfaces layer still had the old median nose at a 21.8, the
  old roundabout radii and an over-large triangle island): the ring from kerbs.json is the island;
- markings to drop (the two bicycle hulls at confidence 0.35, as markings.json advises);
- props (lamp posts, signs, domes, bollard) taken from the current model (models/nw_street_ground.py).
"""
from __future__ import annotations

import json
from pathlib import Path

from shapely.geometry import Polygon

from models.nw_street_ground import AREA, EXTENT, FEATURES as _OLD, FRAME  # noqa: F401  (same frame and extent)

ID = "koper-office-nw-street-b"
KIND = "ground"
ROOT = Path(__file__).resolve().parent.parent
LAYERS = ROOT / "models" / "data" / "layers"
INFERRED = ["west island interior (not seen up close)", "paver/gravel extent along the office facade west of a 54",
            "cycle path under the two pines west of the office building", "side-road centre dashes (deep shadow)",
            "props taken over from models/nw_street_ground.py"]


def _layers():
    return {k: json.loads((LAYERS / f"{k}.json").read_text()) for k in ("kerbs", "surfaces", "markings")}


def _overrides(kb):
    k = {x["id"]: x for x in kb["kerbs"]}
    med = k["median"]["line"]
    median = Polygon(med + [[90.0, med[-1][1]], [90.0, med[0][1]]]).buffer(0)
    grass = Polygon(k["rb_grass"]["line"]).buffer(0)
    apron = Polygon(k["rb_apron_edge"]["line"]).buffer(0).difference(grass)
    tri = Polygon(k["tri_island"]["line"]).buffer(0)
    return [
        {"from": "rb_apron", "id": "rb_apron", "geom": apron},
        {"from": "rb_grass", "id": "rb_grass", "geom": grass},
        {"from": "median", "id": "median", "geom": median},
        {"from": "tri_island", "id": "tri_island", "geom": tri},
    ]


def _props():
    """Props of the current model; the delineator stands at the east end of the paved island (check view T12 jC42yv)."""
    out = []
    for p in _OLD["props"]:
        p = dict(p)
        if p.get("kind") == "delineator":
            p["at"], p["facing"] = [-6.3, -30.6], [-1, 0]
        out.append(p)
    return out


REPORT = {}


def build(terrain):
    from p3d.variant_b.gen import generate

    L = _layers()
    G = generate(FRAME, terrain, EXTENT, L, overrides=_overrides(L["kerbs"]), drop_markings=["cycle_symbol_n", "cycle_symbol_sw"],
                 props=_props(), cache=ROOT / "out" / "nw_street_ground_b" / "texcache", report=REPORT)
    print("build report:", json.dumps(REPORT))
    return G
