"""Vegetation of area koper-p0b-a400700_46050_200x200: 200 x 200 m around Titov trg, Koper old town.

Frame: the area's local frame (x east, y north, metres from E 400800 N 46150). FRAME's a axis is east and its b axis
points south (p3d.frame: b is to the right of a), so every position here goes through ab(x, y) = (x, -y).

Where everything comes from:
- candidates: tools.vegfind on the area job (3dkp's 173 lidar trees + canopy-height blobs above 1 m that no 3dkp tree
  covers), contact sheets in out/a400700_46050_200x200_vegetation/find*/ (orthophoto, lidar side views, panorama crops);
- classification (my reading of those sheets): models/data/a400700_46050_200x200_vegetation_classify.py, frozen into
  models/data/a400700_46050_200x200_vegetation.json (seeds with a species label, rejected candidates with the reason,
  shrubs / scrub / climbers);
- here: seeds of one label closer than its merge distance are one tree (3dkp splits big crowns into several tops);
  every canopy cell (0.5 m CHM of the non-ground, non-building points, March 2025) goes to the nearest tree, relative to
  the tree's reach, and the tree's height (98th percentile of its points), crown widths (along the crown's main axis)
  and crown offset come from its cells. Deciduous crowns are widened (the lidar was flown leafless).
- the lidar is the truth for what exists and where; panoramas older than 2022 are used only for species and form
  (OLD_PHOTO_ONLY lists what rests on them).
Lawns, planters and planted beds are ground (out/a400700_46050_200x200_ground), not here.
"""
from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np
from shapely.geometry import box
from shapely.ops import unary_union

from p3d.frame import Frame
from p3d.plantgen import ShrubParams, TreeParams
from p3d.trees import Vegetation

AREA = "areas/a400700_46050_200x200"
ID = "koper-p0b-a400700_46050_200x200-vegetation"
KIND = "vegetation"
FRAME = Frame([0.0, 0.0], [1.0, 0.0])  # a = east, b = south
EXTENT = (-100.0, 100.0, -100.0, 100.0)  # a0, a1, b0, b1 (frame)
DATA = Path(__file__).parent / "data" / "a400700_46050_200x200_vegetation.json"
CELL = 0.5


def ab(x, y):
    return (float(x), -float(y))


# species label -> how it is built. preset / shape: p3d.plantgen; cb: crown base (lowest live foliage) as a fraction of the
# height, read in the photos per species (the lidar's lowest returns under a crown are trunks, cars and understorey); widen: factor on the lidar crown width (leafless deciduous crowns in March);
# merge: seeds of this label closer than this (m) are one tree; reach: (k, lo, hi) the partition reach k*h clipped (m)
SPECIES = {
    "cedar_ne": dict(preset="cedar", shape="spreading", species="Cedrus sp. (atlantica / libani type)", conf=0.7, leaf="evergreen",
                     cb=0.25, widen=1.0, merge=9.0, reach=(0.8, 4, 10), form="broad tiered cedar, short trunk forking into big limbs",
                     clear=2.6),
    "cedar_se": dict(preset="cedar", shape=None, species="Cedrus deodara (likely)", conf=0.6, leaf="evergreen", cb=0.22,
                     widen=1.0, merge=4.0, reach=(0.45, 4, 8), form="tall tiered cedar, drooping tips"),
    "conifer_court": dict(preset="cedar", shape=None, species=None, conf=None, leaf="evergreen", cb=0.25, widen=1.0,
                          merge=2.6, reach=(0.4, 2.5, 4.5), form="tiered conifer (courtyard, hidden)"),
    "stone_pine": dict(preset="stone_pine", shape="umbrella", species="Pinus pinea (stone pine)", conf=0.9, leaf="evergreen",
                       cb=0.55, widen=1.0, merge=4.0, reach=(0.55, 4, 8), form="umbrella"),
    "cypress": dict(preset="cypress", shape=None, species="Cupressus sempervirens (Italian cypress)", conf=0.95, leaf="evergreen",
                    cb=0.04, widen=1.0, merge=1.5, reach=(0.1, 1.4, 2.0), form="columnar"),
    "holm_oak": dict(preset="holm_oak", shape=None, species="Quercus ilex (holm oak)", conf=0.85, leaf="evergreen", cb=0.28,
                     widen=1.0, merge=4.0, reach=(0.45, 3, 6.5), form="round, dense"),
    "evergreen_garden": dict(preset="holm_oak", shape=None, species="Quercus ilex (holm oak), likely", conf=0.5, leaf="evergreen",
                             cb=0.25, widen=1.0, merge=3.5, reach=(0.45, 3, 6), form="round, dense"),
    "magnolia": dict(preset="holm_oak", shape="ovoid", species="Magnolia grandiflora (likely)", conf=0.5, leaf="evergreen",
                     cb=0.2, widen=1.0, merge=6.0, reach=(0.45, 3, 6.5), form="dense ovoid, big glossy leaves",
                     colour=(0.9, 0.97, 0.9)),
    "olive": dict(preset="olive", shape=None, species="Olea europaea (olive)", conf=0.95, leaf="evergreen", cb=0.3, widen=1.0,
                  merge=1.8, reach=(0.4, 1.6, 2.6), form="irregular, gnarled", h_cap=4.8),
    "palm": dict(preset="palm", shape=None, species="Trachycarpus fortunei (Chinese fan palm)", conf=0.8, leaf="evergreen",
                 cb=None, widen=1.0, merge=1.0, reach=None, form="palm"),
    "young_lime": dict(preset="young_street", shape=None, species="young planted deciduous tree (lime-like)", conf=0.3,
                       leaf="deciduous", cb=0.4, widen=1.0, merge=1.5, reach=(0.3, 1.6, 2.4), form="young, oval",
                       w_cap=0.6),
    "ailanthus": dict(preset="ash", shape="irregular", species="Ailanthus altissima (tree of heaven), with other self-sown growth",
                      conf=0.5, leaf="deciduous", cb=0.3, widen=1.15, merge=3.0, reach=(0.45, 2.5, 5), form="open, irregular"),
    "lime_big": dict(preset="lime", shape=None, species="large deciduous tree (lime or ash, unclear)", conf=0.3, leaf="deciduous", cb=0.25,
                     widen=1.15, merge=3.0, reach=(0.4, 3, 7), form="broad dense oval"),
    "broadleaf_square": dict(preset="broadleaf", shape="round", species=None, conf=None, leaf="deciduous", cb=0.25, widen=1.1,
                             merge=4.5, reach=(0.45, 3, 7), form="round"),
    "broadleaf_big": dict(preset="broadleaf", shape="round", species="Aesculus hippocastanum (horse chestnut)", conf=0.75, leaf="deciduous", cb=0.18, widen=1.1,
                          merge=3.0, reach=(0.45, 3, 7), form="round"),
    "garden_broadleaf": dict(preset="broadleaf", shape="spreading", species=None, conf=None, leaf="deciduous", cb=0.3,
                             widen=1.15, merge=3.2, reach=(0.45, 2.5, 5.5), form="open, spreading"),
    "broadleaf_small": dict(preset="broadleaf", shape="round", species=None, conf=None, leaf="deciduous", cb=0.35, widen=1.1,
                            merge=2.6, reach=(0.45, 2, 4.5), form="round (inferred)"),
    "fig": dict(preset="broadleaf", shape="spreading", species="Ficus carica (fig), likely", conf=0.4, leaf="deciduous",
                cb=0.2, widen=1.15, merge=3.2, reach=(0.5, 2.5, 4.5), form="low spreading", foliage="plane"),
    "celtis": dict(preset="broadleaf", shape="spreading", species="Celtis australis (hackberry), possibly", conf=0.35,
                   leaf="deciduous", cb=0.3, widen=1.3, merge=2.6, reach=(0.5, 2, 3.5), form="low dense spreading"),
}

# trees whose dimensions the lidar gets wrong, with the reason (seed n -> overrides)
OVERRIDES = {
    125: {"height": 4.5, "why": "fan palm under the cedar: the lidar heights there are the cedar's (11.7 m); photo 2024 ~4.5 m"},
}
# plants not found as separate lidar candidates, from the photos
EXTRA_TREES = [
    # (name, label, x, y, height, width, source, note)
    ("palm_se2", "palm", 59.8, -53.1, 5.0, 3.0, "lidar+photo",
     "fan palm in front of the cedar trunk (2024, 5ofo2v); lidar points at 4-8 m under the cedar crown, position +-1.5 m"),
]
# shrubs (from the candidate list; heights lidar, kind from the photos where seen)
SHRUBS = [
    # (name, candidate n, x, y, height, width, preset, species, source, note)
    ("shrub_nw_planter", 328, -66.7, 97.9, 3.0, (2.2, 1.6), "mound", None, "lidar+photo", "planted shrub on the new square (2024)"),
    ("shrub_nw_low", 331, -62.4, 99.3, 1.3, 1.4, "mound", None, "lidar+photo", "low shrub at the new square's edge (2024)"),
    ("shrub_court_dark", 316, -37.4, 78.0, 3.0, 2.4, "laurel", None, "lidar+photo",
     "dark evergreen shrub in the courtyard (2024 BBXe74, partly)"),
    ("shrub_court_small", 315, -29.9, 74.3, 2.2, 1.4, "mound", None, "lidar", "small shrub in the same courtyard"),
    ("shrub_walled_garden", 299, 75.6, 57.3, 3.4, (3.0, 2.2), "laurel", None, "lidar",
     "shrub in the walled garden behind the ivy wall (#170, #302, #299)"),
    ("shrub_fig_parking", None, 93.6, 37.0, 2.0, 2.0, "mound", "Ficus carica (young fig), likely", "photo",
     "big-lobed shrub at the no-entry sign in the E parking bed (2024 gPLMPH); position +-1 m"),
    ("shrub_garden_se", 201, 82.4, -71.1, 1.8, 1.2, "mound", None, "lidar", "shrub in a lawn (SE garden)"),
    ("shrub_garden_se2", 199, 96.0, -72.7, 3.4, (2.4, 1.7), "laurel", None, "lidar", "shrub in a yard (SE)"),
    ("shrub_garden_sw", 186, -64.8, -88.7, 2.2, (3.7, 1.7), "mound", None, "lidar", "low growth in a garden (SW)"),
]
# ivy / climbers hanging over the stone garden wall at the E parking (2024 photos yLHmVT, gPLMPH, S4l2RO, TqvB4H): a loose
# leafy mass along the wall top, 3.5-4.2 m, lidar candidates #146 #139 #142 #153 #151 #169 #141
CLIMBER_WALL = [(73.4, 52.7), (76.0, 51.8), (78.6, 50.9), (80.0, 51.5), (80.9, 53.6), (81.6, 56.0), (82.0, 58.0)]
SCRUB_CENTRE, SCRUB_R = (-47.2, 47.3), 5.5  # overgrown vacant plot (#290), lidar only

INFERRED = [
    "positions: trunk = lowest points under each crown (+-0.5 m); crowns split between neighbours by nearest-tree partition",
    "deciduous crown widths widened 10-30 % over the March (leafless) lidar extents",
    "crown base: a per-species fraction of the height read in the photos (hidden trees: their kind's value); clear trunk from "
    "the preset (cedar NE: 2.6 m, where the photos show the fork)",
    "merged trees (3dkp splits big crowns): trunk at the mean of the merged tops' trunk points",
    "broadleaf_small (24 courtyard and garden trees, no panorama sees them): form and species unknown, round broadleaf assumed",
    "conifer_court (W courtyard): tiered conifer assumed from one 2014 photo and the layered lidar profile",
    "evergreen_garden (SE gardens behind the wall): holm oak assumed from crowns seen over the wall",
    "magnolia / celtis / fig / lime species: low confidence (see species_confidence in trees.json)",
    "palm_se2 position and both palm heights under the cedars",
    "the climber mass on the E garden wall and the scrub on the vacant plot (W) are leafy masses on their outlines",
]
OLD_PHOTO_ONLY = [
    "ailanthus thicket (NW garden edge, 1 tree group of 3dkp tree_4007044/7047/7078/7080/7081/7087/7111): species and form "
    "from 2014 photos only",
    "olive grove (N): olives seen in 2013/2014 photos, some trees also in 2024 crops; the 2025 lidar confirms all 14 positions",
    "lime_big (3 big trees on the SW parking square) and broadleaf_square (tree over the cafe terrace): form from 2014/2020 photos",
    "garden_broadleaf (SW gardens behind the pink walls): open deciduous crowns seen over the walls in 2014",
    "conifer_court (W courtyard): one 2014 photo over the awnings",
]


def canopy(area, deck_xy):
    """0.5 m canopy height model of the vegetation points (not ground, not building/roof classes) and the points' heights."""
    L = area.lidar
    keep = ~np.isin(L["cls"], [2, 6, 7, 8, 9, 18])
    P = L["xyz"][keep]
    hz = P[:, 2] - area.terrain(P[:, :2])
    lo = area.lo - 12.0
    shape = tuple((np.ceil((area.hi + 12.0 - lo) / CELL).astype(int))[::-1])
    ij = np.floor((P[:, :2] - lo) / CELL).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0]) & (hz > 0.3)
    # building footprints: the points inside are roof clutter, except on the garage-roof square (deck trees)
    from matplotlib.path import Path as MplPath
    cxy = np.c_[lo[0] + (ij[ok, 0] + 0.5) * CELL, lo[1] + (ij[ok, 1] + 0.5) * CELL]
    inb = np.zeros(len(cxy), bool)
    for b in area.buildings:
        r = b["ring"]
        s = (cxy[:, 0] >= r[:, 0].min()) & (cxy[:, 0] <= r[:, 0].max()) & (cxy[:, 1] >= r[:, 1].min()) & (cxy[:, 1] <= r[:, 1].max())
        if s.any():
            inb[np.nonzero(s)[0][MplPath(r).contains_points(cxy[s])]] = True
    if len(deck_xy):
        d = np.min(np.linalg.norm(cxy[:, None] - np.asarray(deck_xy)[None], axis=2), axis=1)
        inb &= d > 3.0
    idx = np.nonzero(ok)[0][~inb]
    chm = np.zeros(shape, np.float32)
    np.maximum.at(chm, (ij[idx, 1], ij[idx, 0]), hz[idx].astype(np.float32))
    return chm, lo, (ij[idx], hz[idx])


# groups read off the canopy height model where distance alone groups wrongly (seed numbers)
FORCE_GROUPS = {
    # one L-shaped canopy: a big crown peaking at 13.3 m (86.7, 64.8) and a lower east lobe at 10-11 m over (93, 60.5)
    "magnolia": [[26, 31, 53, 40, 29], [36]],
}


def merge_seeds(seeds):
    """Seeds of one label chained closer than its merge distance (single linkage) -> one tree."""
    trees = []
    by = {}
    for s in seeds:
        by.setdefault(s["label"], []).append(s)
    for lab, ss in by.items():
        d = SPECIES[lab]["merge"]
        comp = list(range(len(ss)))

        def root(i):
            while comp[i] != i:
                i = comp[i]
            return i

        for i in range(len(ss)):
            for j in range(i + 1, len(ss)):
                if np.hypot(*(np.subtract(ss[j]["xy"], ss[i]["xy"]))) < d:
                    comp[root(j)] = root(i)
        groups = {}
        for i, s in enumerate(ss):
            groups.setdefault(root(i), []).append(s)
        if lab in FORCE_GROUPS:
            byn = {s["n"]: s for s in ss}
            groups = {k: [byn[n] for n in g] for k, g in enumerate(FORCE_GROUPS[lab])}
        for grp in groups.values():
            real = [g for g in grp if g["h98"] is not None]
            if not real:  # a hint without points of its own and nothing to join: dropped
                continue
            grp = sorted(grp, key=lambda g: -(g["h98"] or 0))
            trees.append({"label": lab, "xy": np.mean([g["xy"] for g in real], axis=0), "seeds": grp,
                          "h_seed": max(g["h98"] for g in real), "cb_lidar": None})
    return trees


def partition(trees, chm, lo, pts):
    """Every canopy cell (> 1.2 m) to the nearest tree within its reach (distance / reach); per tree its cells' extents."""
    rows, cols = np.nonzero(chm > 1.2)
    cxy = np.c_[lo[0] + (cols + 0.5) * CELL, lo[1] + (rows + 0.5) * CELL]
    T = [t for t in trees if SPECIES[t["label"]]["reach"] is not None]
    reach = np.array([float(np.clip(SPECIES[t["label"]]["reach"][0] * t["h_seed"], *SPECIES[t["label"]]["reach"][1:])) for t in T])
    txy = np.array([t["xy"] for t in T])
    D = np.linalg.norm(cxy[:, None] - txy[None], axis=2) / reach[None]
    own = np.argmin(D, axis=1)
    near = D[np.arange(len(own)), own] <= 1.0
    # points' heights per cell
    pij, phz = pts
    cell_of = {}
    lab = -np.ones(chm.shape, int)
    lab[rows[near], cols[near]] = own[near]
    pl = lab[pij[:, 1], pij[:, 0]]
    for k, t in enumerate(T):
        sel = near & (own == k)
        Q = cxy[sel]
        h = phz[pl == k]
        if len(Q) < 2 or len(h) < 5:
            t["cells"] = None
            continue
        t["h98"] = float(np.percentile(h, 98))
        w = chm[rows[sel], cols[sel]]
        c = (Q * w[:, None]).sum(0) / w.sum()
        if len(Q) >= 4:
            ev, V = np.linalg.eigh(np.cov((Q - c).T))
            ax = V[:, 1]
        else:
            ax = np.array([1.0, 0.0])
        pa, pb = (Q - c) @ ax, (Q - c) @ np.array([-ax[1], ax[0]])
        t["width"] = (float(np.ptp(pa) + CELL), float(np.ptp(pb) + CELL))
        t["axis"] = float(np.degrees(np.arctan2(ax[1], ax[0])) % 180)
        t["centre"] = c
        t["cells"] = int(sel.sum())
        cell_of[k] = sel
    return T


def tree_params(t):
    S = SPECIES[t["label"]]
    ov = OVERRIDES.get(t["seeds"][0]["n"], {})
    H = float(ov.get("height", min(t.get("h98", t["h_seed"]), t["h_seed"] + 2.0)))  # partition cells can reach a taller neighbour
    if S.get("h_cap"):  # olives: the 98th percentile catches lamp posts standing in the crowns
        H = min(H, S["h_cap"])
    if t["label"] == "palm":
        return TreeParams(preset="palm", height=round(H, 2), crown_width=3.0 if H < 5.5 else 3.4), H
    wa, wb = t.get("width", (2.0, 2.0))
    k = S["widen"]
    wa, wb = max(1.2, wa * k), max(1.2, wb * k)
    if t["label"] == "cypress":  # a column: the lidar extent of a cypress is its width, cap the partition's ragged edge
        wa, wb = min(wa, 3.4), min(wb, 3.4)
    cap = S.get("w_cap", 1.4) * H
    wa, wb = min(wa, cap), min(wb, cap)
    CB = S["cb"] * H
    lean, lean_dir = 0.0, 0.0
    if t.get("centre") is not None and t["label"] not in ("cypress",):
        off = np.asarray(t["centre"]) - t["xy"]
        r = float(np.hypot(*off))
        if r >= 1.0:  # a lopsided crown: its centre is off the trunk
            lean = float(min(0.8 * r, 0.15 * H))
            lean_dir = float(np.degrees(np.arctan2(off[1], off[0])) % 360)
    extra = {}
    if S.get("foliage"):
        extra["foliage"] = S["foliage"]
    if S.get("colour"):
        extra["colour"] = S["colour"]
    if S.get("clear"):
        extra["clear_trunk"] = S["clear"]
    return TreeParams(preset=S["preset"], height=round(H, 2), crown_base=round(CB, 2), crown_width=(round(wa, 2), round(wb, 2)),
                      crown_axis=round(t.get("axis", 0.0), 1), shape=S["shape"], lean=round(lean, 2), lean_dir=round(lean_dir, 1),
                      **extra), H


def scrub_outline(chm, lo):
    """Outline of the scrub on the vacant plot: canopy cells 0.6-3.5 m within SCRUB_R of its centre."""
    rows, cols = np.nonzero((chm > 0.6) & (chm < 3.5))
    cxy = np.c_[lo[0] + (cols + 0.5) * CELL, lo[1] + (rows + 0.5) * CELL]
    sel = np.hypot(*(cxy - np.array(SCRUB_CENTRE)).T) < SCRUB_R
    hs = chm[rows[sel], cols[sel]]
    poly = unary_union([box(x - CELL / 2, y - CELL / 2, x + CELL / 2, y + CELL / 2) for x, y in cxy[sel]]).buffer(0.3).buffer(-0.5)
    if poly.geom_type != "Polygon":
        poly = max(poly.geoms, key=lambda g: g.area)
    poly = poly.simplify(0.3)
    return [list(c) for c in poly.exterior.coords], float(np.median(hs)), float(poly.area)


def build(area) -> Vegetation:
    D = json.loads(DATA.read_text())
    seeds = D["seeds"]
    deck = [s["xy"] for s in seeds if s.get("deck")]
    chm, lo, pts = canopy(area, deck)
    trees = merge_seeds(seeds)
    partition(trees, chm, lo, pts)
    V = Vegetation(FRAME, area.terrain)
    V.notes = {"rejected": D["rejected"], "outside_area": D["outside_area"], "filtered_blobs": D["filtered_blobs"]}
    named = {}
    for t in sorted(trees, key=lambda t: (-t["xy"][1], t["xy"][0])):
        if t["label"] != "palm" and t.get("cells") is None:
            continue
        S = SPECIES[t["label"]]
        p, H = tree_params(t)
        if H < 3.0:  # its cells went to a taller neighbour: the same crown, counted there
            continue
        named[t["label"]] = named.get(t["label"], 0) + 1
        name = f"{t['label']}_{named[t['label']]:02d}"
        x, y = t["xy"]
        tid = f"veg_{int(round((x + area.origin[0]) * 10))}_{int(round((y + area.origin[1]) * 10))}"
        ov = OVERRIDES.get(t["seeds"][0]["n"])
        info = dict(name=name, species=S["species"], species_confidence=S["conf"], leaf=S["leaf"], form=S["form"],
                    source="lidar+photo" if t["label"] not in ("broadleaf_small",) else "lidar",
                    lidar={"candidates": [g["n"] for g in t["seeds"]], "3dkp_ids": [g["id"] for g in t["seeds"] if g["src"] == "3dkp"],
                           "blob_ids": [g["id"] for g in t["seeds"] if g["src"] != "3dkp"], "h98": round(t.get("h98", t["h_seed"]), 2),
                           "crown_cells": t.get("cells")},
                    evidence=D["evidence"][t["label"]])
        info = {k: v for k, v in info.items() if v is not None}
        if ov:
            info["corrected"] = ov
        V.add_tree(tid, ab(x, y), p, **info)
    for name, lab, x, y, h, w, src, note in EXTRA_TREES:
        S = SPECIES[lab]
        V.add_tree(f"veg_{int(round((x + area.origin[0]) * 10))}_{int(round((y + area.origin[1]) * 10))}", ab(x, y),
                   TreeParams(preset=S["preset"], height=h, crown_width=w), name=name, species=S["species"],
                   species_confidence=S["conf"], leaf=S["leaf"], form=S["form"], source=src, note=note)
    for name, n, x, y, h, w, pre, sp, src, note in SHRUBS:
        info = dict(name=name, species=sp, leaf="evergreen" if pre == "laurel" else None, source=src, note=note,
                    lidar={"candidate": n} if n is not None else None)
        V.add_shrub(f"shr_{int(round((x + area.origin[0]) * 10))}_{int(round((y + area.origin[1]) * 10))}", ab(x, y),
                    ShrubParams(preset=pre, height=h, width=w), form=pre, **{k: v for k, v in info.items() if v is not None})
    V.add_hedge("climber_wall_e", [ab(*q) for q in CLIMBER_WALL], height=4.0, width=1.1, top="loose", clipped=False, foliage="laurel",
                seed=3, name="climber_wall_e", species="Hedera helix / climbers (ivy-like)", species_confidence=0.6, leaf="evergreen",
                form="climber mass over a stone wall", source="lidar+photo",
                lidar={"candidates": [146, 139, 142, 153, 151, 169, 141]},
                note="leafy mass along the garden wall top (2024 photos); the wall itself is not part of this model")
    outline, hm, area_m2 = scrub_outline(chm, lo)
    V.add_hedge("scrub_plot_w", [ab(*q[:2]) for q in outline], height=round(max(1.2, hm), 2), top="loose", clipped=False, fill=True,
                foliage="pittosporum", seed=zlib.crc32(b"scrub") % 7, name="scrub_plot_w", species=None, leaf="mixed",
                form="scrub on an overgrown vacant plot", source="lidar", lidar={"candidates": [290], "area_m2": round(area_m2, 1)},
                note="no panorama sees it (walls); height = median of its canopy cells")
    return V
