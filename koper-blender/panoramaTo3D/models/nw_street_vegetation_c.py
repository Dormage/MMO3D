"""Vegetation of the nw-street area (roundabout, Ferrarska ulica, the office and Hotel Vodišek fronts), version C.

Covers the ground model's whole EXTENT (models/nw_street_ground.py; same frame). Every plant comes from the
recognition layer models/data/layers/vegetation.json (32 trees, 5 shrub areas, no hedges): positions and heights from
the lidar, trunk length / crown base / crown widths / shape / lean read from the corrected panoramas; see the layer's
"notes" for sources, corrections to 3dkp's trees.json and rejected lidar objects.

Each tree is a p3d.plantgen TreeParams with its measured dimensions:
  stone pines   -> preset stone_pine_young (umbrella envelope for the mature ones, its own dome for the young), sunlit needles
  catalpas      -> preset catalpa (new: short trunk, few thick limbs, open round crown of big pale heart leaves)
  Judas trees   -> preset cercis (new: low branching, dense round crown, blue-green leaves with red-brown pods)
  poplar        -> preset poplar (new: three stems, upright oval crown)
Shrubs: the two cherry-laurel masses and the two spreading-juniper beds are leafy beds over their outlines
(plantgen.make_hedge fill=True, loose top), with a few laurel shrubs breaking the laurel masses' outline; the giant
reed clump is a ShrubParams "reed" (new). Lawns and beds' bare soil are ground, not here.

Variants and rotations are left open: p3d.trees.assign_variants gives neighbours that share a mesh different
variants, rotations well apart and different foliage tints. Elliptical crowns keep their measured axis.
"""
from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon

from models.nw_street_ground import EXTENT, FRAME  # noqa: F401  (same frame and extent as the ground)
from p3d.plantgen import ShrubParams, TreeParams
from p3d.trees import Vegetation

AREA = "areas/nw-street"
ID = "koper-office-nw-street-vegetation-c"
KIND = "vegetation"
LAYER = Path(__file__).parent / "data" / "layers" / "vegetation.json"
INFERRED = [
    "trunk positions of catalpas, Judas trees and pines are crown centres (+-0.5 m)",
    "catalpa / Judas / poplar crown widths from the September photos (lidar flown leafless in March)",
    "cat_83 and cat_64b: sparse lidar, partly hidden in the photos",
    "cat_y5 / cat_y10 species from leaf size only; juniper type from habit only",
    "laurel masses' height between the lidar 98th percentile and the photos; shape of the hidden back sides",
]

# per species: preset by crown shape in the layer, shape overrides (None: the preset's own), density by the layer's word
SPECIES = {
    # the mature pines read as a dense dome with a flattish top: the young preset (no open underside) with the umbrella envelope
    "Pinus": {"umbrella": ("stone_pine_young", "umbrella"), "round": ("stone_pine_young", None)},
    "Catalpa": {"oval": ("catalpa", "oval"), "round": ("catalpa", None), "irregular": ("catalpa", "irregular"),
                "umbrella": ("catalpa", "spreading")},
    "Cercis": {"round": ("cercis", None), "irregular": ("cercis", "irregular")},
    "Populus": {"oval": ("poplar", None)},
}
DENSITY = {"dense": 1.0, "medium": 1.0, "sparse": 0.75}


def world_angle(deg_ab: float) -> float:
    """Angle in the layer (degrees from +a towards +b) -> plantgen angle (degrees counter-clockwise from east)."""
    t = np.radians(deg_ab)
    d = np.cos(t) * FRAME.u + np.sin(t) * FRAME.v
    return float(np.degrees(np.arctan2(d[1], d[0])) % 360)


A_AXIS = world_angle(0.0)  # crown widths in the layer are [along a, along b]


# corrections to the layer after comparing renders with the photos (tools.vegcompare), with the reason
OVERRIDES = {
    # the lidar (March, leafless) and the layer give 4 x 7.6 m; every street view shows a broad two-lobed crown about as
    # wide as the tree is tall (two stems leaning apart)
    "poplar_site": {"crown_width_m": [8.0, 8.6]},
}


def tree_params(t: dict) -> TreeParams:
    t = {**t, **OVERRIDES.get(t["name"], {})}
    genus = t["species"].split()[0]
    pre, shape = SPECIES[genus][t["crown_shape"]]
    density = DENSITY.get(t.get("density"), 1.0) * (0.85 if pre == "cercis" else 1.0)  # Judas trees: sky through the crown
    H = float(t["height_m"])
    wa, wb = t["crown_width_m"]
    lean, lean_dir = 0.0, 0.0
    if t.get("lean_deg"):  # a leaning stem: the crown top sits tan(lean) * H over the base
        lean, lean_dir = float(np.tan(np.radians(t["lean_deg"])) * H), world_angle(t["lean_dir_deg"])
    else:  # a lopsided crown on a straight stem (crown centre off the trunk)
        da, db = t.get("crown_offset") or (0.0, 0.0)
        if np.hypot(da, db) >= 0.3:
            lean, lean_dir = float(1.3 * np.hypot(da, db)), world_angle(np.degrees(np.arctan2(db, da)))
    extra = {}
    if genus == "Pinus":
        extra["foliage"] = "pine_lit"
    if pre == "cercis" and t.get("stems", 1) > 1:
        extra["stems"] = int(t["stems"])
    if pre == "catalpa" and H < 4:  # the two saplings: thin stem, few limbs
        extra["limbs"] = 4
    return TreeParams(preset=pre, height=H, clear_trunk=float(t["trunk_m"]), crown_base=float(t["crown_base_m"]),
                      crown_width=(float(wa), float(wb)), crown_axis=A_AXIS, shape=shape, lean=round(lean, 2),
                      lean_dir=round(lean_dir, 1), density=density, **extra)


def shrink(outline, frac):
    """The outline shrunk inwards to cover frac of its area (a bed whose plants leave gaps at the edge)."""
    P = Polygon(outline)
    if frac >= 0.99:
        return outline
    lo, hi = 0.0, 2.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if P.buffer(-m, join_style=1).area > frac * P.area else (lo, m)
    Q = P.buffer(-lo, join_style=1).simplify(0.08)
    return [list(c) for c in Q.exterior.coords]


def bed_height_over_terrain(area, outline, height):
    o = np.asarray(outline, float)
    ring = Polygon(o).buffer(0.8).exterior
    edge = np.array([ring.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, 60, endpoint=False)])
    w = lambda ab: np.array([FRAME.to_world(np.array([a, b, 0.0]))[:2] for a, b in ab])
    base = float(np.percentile(area.terrain(w(edge)), 25))
    c = o.mean(0)
    inner = np.array([c + (q - c) * f for q in o for f in (0.0, 0.4, 0.7)])
    return round(max(0.4, base + height - float(np.median(area.terrain(w(inner))))), 2)


# laurel masses: a few unclipped laurel shrubs on top of the bed so the top edge reads as separate bushes
# (a, b, height, width) read from the close-ups (QIBgEt, HmiSOK); the bed is a little lower than the shrubs' tops
LAUREL_TOPS = {
    "laurel_w": [(68.2, -50.0, 3.9, 3.0), (70.8, -49.6, 4.1, 3.2), (71.6, -51.9, 3.6, 2.6), (67.6, -52.1, 3.5, 2.6)],
    "laurel_e": [(79.6, -50.4, 3.8, 3.2), (82.2, -51.6, 4.0, 3.0), (77.6, -51.4, 3.4, 2.4)],
}


def build(area) -> Vegetation:
    L = json.loads(LAYER.read_text())
    V = Vegetation(FRAME, area.terrain)
    for t in L["trees"]:
        p = tree_params(t)
        if t["name"] in OVERRIDES:
            t = {**t, "overrides": OVERRIDES[t["name"]]}
        V.add_tree(t["id"], tuple(t["at"]), p, name=t["name"], species=t["species"], species_confidence=t.get("species_confidence"),
                   leaf=t["leaf"], form=t["crown_shape"], in_extent=t["in_extent"], source=t.get("source", "lidar+photo"),
                   replaces_3dkp=t.get("lidar", {}).get("3dkp_ids", []), note=t.get("note") or t.get("condition"),
                   **({"corrected": t["overrides"]} if "overrides" in t else {}))
    for s in L["shrubs"]:
        info = dict(name=s["name"], species=s["species"], species_confidence=s.get("species_confidence"), leaf=s["leaf"],
                    source="lidar+photo", note=s.get("condition"), answers_comment=s.get("answers_comment"))
        info = {k: v for k, v in info.items() if v is not None}
        if s["name"].startswith("laurel"):
            V.add_hedge(s["id"], s["outline"], height=round(s["height_m"] - 0.4, 2), top="loose", clipped=False, fill=True,
                        foliage="laurel", seed=zlib.crc32(s["name"].encode()) % 7, form="free-growing laurel mass", **info)
            for k, (a, b, h, w) in enumerate(LAUREL_TOPS[s["name"]]):
                V.add_shrub(f"{s['id']}_{k}", (a, b), ShrubParams(preset="laurel", height=h, width=w, density=1.2),
                            part_of=s["id"], name=f"{s['name']}_{k}", species=s["species"], leaf="evergreen", source="photo")
        elif s["name"].startswith("juniper"):
            # the lidar "ground" under the beds is the junipers themselves (0.5-0.9 m up, and the ground models' mulch with
            # it): keep the bed's top where the photos put it (edge ground + height), at least 0.4 m over that terrain
            h = bed_height_over_terrain(area, s["outline"], s["height_m"])
            V.add_hedge(s["id"], shrink(s["outline"], s.get("cover_fraction", 1.0)), height=h, top="loose", clipped=False,
                        fill=True, foliage="juniper", height_photo_m=s["height_m"], seed=zlib.crc32(s["name"].encode()) % 7, form="spreading juniper bed", **info)
        else:  # the giant reed clump
            wa, wb = s["width_m"]
            V.add_shrub(s["id"], tuple(s["at"]), ShrubParams(preset="reed", height=s["height_m"], width=(wa, wb), axis=A_AXIS),
                        form="reed clump", **info)
    return V
