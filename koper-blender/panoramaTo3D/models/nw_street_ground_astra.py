"""ASTRA ground for Ferrarska ulica, on the corrected nw-street survey and cameras.

T30_mThUJU shows a warm, weathered interlocking divider. T11_LXDXWc shows
short yellow-green turf behind the curved apron of coarse, light granite.
T14_0wQVYv shows warm old aggregate beside the neutral resurfaced asphalt.
The stone layout and the material colour corrections are inferred from those views.
"""
from __future__ import annotations

import numpy as np

from models import nw_street_ground_c as survey
from models.nw_street_ground_c import AREA, EXTENT, FRAME, KIND, VIEWS
from p3d.textures import _img, _periodic_noise
from p3d.variant_c import genc, tex

ID = "koper-office-nw-street-astra"
INFERRED = [*survey.INFERRED, "paver joint pattern and sett distribution within the measured islands",
            "daylight material calibration from T11, T14 and T30"]


def divider_blocks(n=1024):
    """1.2 m seamless tile of stepped, 20 × 10 cm blocks with recessed sand joints."""
    rng = np.random.default_rng(29)
    y, x = (np.indices((n, n), dtype=np.float32) + 0.5) / n * 1.2
    # Opposite edges share the same shoulders, including where the tile repeats.
    shoulder = np.interp(x % 0.1, [0, .015, .035, .065, .085, .1],
                         [0, 0, .014, .014, 0, 0])
    row_y = (y - shoulder) / .1
    row = np.floor(row_y).astype(int)
    col_x = x / .2 + (row % 2) * .5
    col = np.floor(col_x).astype(int)
    dy = np.abs(row_y - np.rint(row_y)) * .1
    dx = np.abs(col_x - np.rint(col_x)) * .2
    distance = np.minimum(dx, dy)
    face = np.clip((distance - .0015) / .003, 0, 1)
    grain = _periodic_noise(n, .75, 31)
    tones = rng.uniform(.84, 1.09, (12, 6))[row % 12, col % 6]
    stone = np.array([181, 168, 145]) * (tones + .045 * grain)[..., None]
    sand = np.array([87, 79, 60]) * (1 + .12 * grain)[..., None]
    height = .75 * face + .12 * np.clip(grain, -1, 1) + .07 * tones
    return _img(sand + (stone - sand) * face[..., None], relief=.006, height=height)


def build(terrain):
    layers = survey.layers()
    # Keep separate gains for pale worn lanes and fresh binder. The photos
    # show the strongest blue cast on the lawn and the old concrete blocks.
    for region in layers["surfaces"]["regions"]:
        kind = region["type"]
        colour = np.asarray(region["colour"])
        if kind == "concrete_pavers":
            gain = (.70, .65, .55)
        elif kind == "setts":
            gain = (1.04, 1.0, .90)
        elif kind == "grass":
            # Classify the survey swatch before tinting so rough verges keep
            # their long grass and soil texture even when their hue shifts.
            region["ground_material"] = genc.mat_key(region)
            gain = (.70, .85, .28) if region["id"] == "rb_grass" else (.91, .96, .69)
        elif region["id"].startswith("eastbound_"):
            gain = (1.27, 1.15, 1.01)
        elif kind in ("asphalt_road", "asphalt_patch"):
            gain = (1.13, 1.06, .96) if colour.mean() > 150 else (1.04, 1.00, .95)
        else:
            continue
        region["colour"] = np.rint(colour * gain).astype(int).tolist()

    materials = {
        **genc.MATS,
        "blocks": (divider_blocks, 1.2),
        "setts": (lambda: tex.setts(rows=10, joint_mm=12, base=(205, 196, 180),
                                    joint=(75, 69, 65), seed=71), 1.0),
        "grass_lawn": (lambda: tex.blades(tile_m=1, ground=(54, 75, 30), len_mm=(8, 25),
                                          count=42000, clover=.12, seed=53, relief=.006), 1.0),
    }
    cache = survey.ROOT / "out" / "nw_street_ground_astra" / "texcache"
    return genc.generate(FRAME, terrain, EXTENT, layers, cache=cache, materials=materials)
