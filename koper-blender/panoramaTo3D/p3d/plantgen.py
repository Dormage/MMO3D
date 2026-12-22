"""Parametric plants: trees, shrubs and hedges that can be shaped per instance.

Builds on p3d.treegen (skeleton of tapered bark tubes, crown of alpha leaf-card clumps with "volume" normals,
generated leaf atlases and bark textures). Every treegen form is a preset here, next to new ones.

API
---
TreeParams(preset, height=None, clear_trunk=None, crown_base=None, crown_height=None, crown_width=None,
           crown_axis=0.0, shape=None, lean=0.0, lean_dir=0.0, stems=None, limbs=None, density=1.0,
           foliage=None, bark=None, colour=None, seed=0)
    All lengths in metres, angles in degrees counter-clockwise from +x (east), z up. None = the preset's default,
    scaled with the height. clear_trunk: bare trunk up to where it splits / the first limb leaves it.
    crown_base: lowest foliage (or give crown_height = height - crown_base). crown_width: diameter, or (x, y)
    along crown_axis and across it. shape: a name of SHAPES or a (t, e) envelope table (crown radius / half width
    at t = height fraction of the crown). lean: horizontal offset of the crown top over the trunk base (m),
    towards lean_dir. density: clump count factor. colour: RGB factor on the foliage (e.g. (0.9, 1.0, 0.85)).
make_tree(p)  -> plant dict (below), a tree at exactly these dimensions; deterministic per (params, seed).
ShrubParams(preset="mound", height=None, width=None, axis=0.0, shape=None, density=1.0, stems=None, foliage=None,
            colour=None, clipped=None, seed=0)
make_shrub(p) -> plant dict: multi-stem leaf-card mass, or for clipped shrubs ("ball", clipped=True) a leafy mass.
make_hedge(line_or_outline, height, width=0.8, top="flat", clipped=True, closed=False, fill=False,
           foliage="laurel", seed=0, ground=None, density=1.0)
    -> plant dict of a continuous leafy mass (not a box): an open polyline hedge, a closed ring hedge
    (closed=True) or a filled bed of bushes over a polygon (fill=True; width unused). top: flat | round
    (clipped) or loose (unclipped, mounded). Coordinates as given (x, y), z from ground(xy) if given, else 0.

plant dict: {"parts": {name: (v, uv, f, n)}, "materials": {name: (kind, texture kind)}, "ref": {"height", "crown_base",
"clear_trunk", "wx", "wy"}, "tags": {...}} with material kinds "bark" (treegen.bark_texture), "leaves"
(treegen.leaf_atlas, alpha mask) and "mass" (mass_texture, opaque with relief).

Big-leaf kinds (CLUMP_LEAVES: catalpa, cercis, poplar) get clump_atlas instead of the generic sprays (treegen.leaf_atlas
hands them over): whole leaf shapes on a fan of shoots, filled to a coverage so sky shows between leaves, brightness by
position (front, top and clump edge lit; back and inside dark) instead of per-leaf noise; cells 0, 1 sunlit, cells 2, 3
shaded. Their cards stand upright (twigs down) and take a sunlit or shaded cell by where they sit in the crown.

Mesh reuse rule (plan())
------------------------
A forest of exact meshes would be heavy, so instances share meshes and differ by node transform: per-instance
rotation about z and non-uniform scale (x, y crown width, z height). Scaling a mesh keeps its proportions in z,
so it is only right while the instance's proportions are near the mesh's. plan(params) compares them:
  shared mesh  (family "<preset>", 3 variants at the preset's reference size) when
      |crown_base/height - ref| <= 0.06, |clear_trunk/height - ref| <= 0.08, |ln(crown aspect / ref)| <= 0.25
      (crown aspect = mean crown width / crown height), |ln(width x / width y)| <= 0.12, lean <= 3 % of the height,
      and shape, stems, limbs, foliage, bark and density (within 0.12) are the preset's;
  dedicated mesh (family "<preset>~<quantised proportions>", 2 variants) otherwise, generated at the instance's
      height (to 0.5 m) with crown base and clear trunk fractions rounded to 0.05, aspect and x/y ratio to steps of
      0.2 in ln, lean to 4 % of the height, density to 0.25. Many trees with similar proportions share it.
The remaining difference is scaled. An elliptical crown fixes the rotation to its axis (or + 180 deg); a leaning
tree's mesh leans along +x and is rotated to lean_dir. Otherwise the rotation is free and p3d.trees picks
variants and well-separated rotations for neighbours.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass, field, replace

import numpy as np
from PIL import Image, ImageDraw

from . import textures as tx
from .treegen import FORMS, LEAF_COLOURS, BROADLEAF, Form, _bezier, _col, _leaf_poly, _merge, tube

# ---------------------------------------------------------------- crown envelopes: (t, e), crown radius / half width at height fraction t

SHAPES = {
    "umbrella": FORMS["stone_pine"].env,  # flat-topped dome on a bare stem (stone pine)
    "dome": FORMS["stone_pine_young"].env,
    "round": ((0, .45), (.15, .85), (.45, 1.0), (.75, .88), (.92, .55), (1, 0)),
    "oval": ((0, .35), (.12, .72), (.4, .98), (.6, 1.0), (.82, .8), (.95, .45), (1, 0)),
    "ovoid": ((0, .55), (.1, .88), (.3, 1.0), (.6, .88), (.85, .52), (1, 0)),  # widest low, pointed dome (lime)
    "vase": ((0, .22), (.2, .55), (.5, .85), (.75, 1.0), (.92, .72), (1, 0)),  # widest high (zelkova, young elm)
    "spreading": ((0, .62), (.18, .95), (.42, 1.0), (.68, .86), (.88, .5), (1, 0)),
    "conical": FORMS["cedar"].env,
    "narrow_conical": ((0, 1.0), (.08, .95), (.35, .68), (.65, .4), (.88, .16), (1, 0)),
    "columnar": FORMS["cypress"].env,
    "irregular": FORMS["irregular_pine"].env,
    "weeping": ((0, .9), (.15, 1.0), (.45, .96), (.75, .74), (.93, .38), (1, 0)),
    "mound": ((0, .82), (.2, 1.0), (.5, .93), (.8, .62), (1, 0)),
    "upright": ((0, .45), (.2, .72), (.55, 1.0), (.85, .82), (1, 0)),
    "mat": ((0, .95), (.4, 1.0), (.8, .72), (1, 0)),
}

# ---------------------------------------------------------------- presets


@dataclass
class Preset:
    kind: str  # tree | palm | shrub | clipped (leafy mass)
    form: Form  # growth rules; H, R, CB are the default size
    shape: str | None = None  # default envelope name (None: the form's own)
    clear: float | None = None  # default clear trunk / height (None: split at crown base + 15 % of the crown, leader at the crown base)
    twig_share: float = 0.5  # share of clumps that get a visible twig
    desc: str = ""


def _F(H, R, CB, shape, foliage, bark, **kw):
    return Form(H, R, CB, SHAPES[shape], foliage, bark, **kw)


PRESETS = {
    # the office-map forms (p3d.treegen.FORMS)
    "stone_pine": Preset("tree", FORMS["stone_pine"], "umbrella", twig_share=0.6, desc="Pinus pinea, mature: flat umbrella on a bare trunk"),
    "stone_pine_young": Preset("tree", FORMS["stone_pine_young"], "dome", twig_share=0.6, desc="young stone pine: rounder, denser dome"),
    "cedar": Preset("tree", FORMS["cedar"], "conical", twig_share=0.35, desc="Cedrus: leader, tiered drooping limbs"),
    "plane": Preset("tree", FORMS["plane"], "round", twig_share=0.45, desc="Platanus: open round crown, mottled trunk"),
    "holm_oak": Preset("tree", FORMS["holm_oak"], "round", twig_share=0.3, desc="Quercus ilex: dense dark round crown"),
    "cypress": Preset("tree", FORMS["cypress"], "columnar", twig_share=0.0, desc="Cupressus sempervirens: narrow column"),
    "street_small": Preset("tree", FORMS["street_small"], twig_share=0.5, desc="small grey-green lollipop street tree"),
    "irregular_pine": Preset("tree", FORMS["irregular_pine"], "irregular", twig_share=0.45, desc="Pinus nigra / halepensis: crooked, clumpy"),
    "shrub_tree": Preset("tree", FORMS["shrub_tree"], twig_share=0.3, desc="multi-stem shrub-tree"),
    # new tree forms
    "lime": Preset("tree", _F(12.0, 3.6, 2.6, "ovoid", "lime", "grey", trunk="leader", trunk_r=0.2, limbs=9, limb_t=(0.0, 0.6),
                              limb_reach=0.66, limb_rise=0.32, clumps=80, cards=6, clump_r=0.85, clump_flat=0.85, card=1.35, shell=0.9,
                              orient="out", lean=0.15, jitter=0.1,
                              tags={"species": "Tilia sp.", "leaf": "deciduous", "form": "oval-dense"}),
                   twig_share=0.3, desc="lime / linden: dense broad oval, central stem"),
    "broadleaf": Preset("tree", _F(10.0, 3.8, 2.4, "round", "maple", "grey", trunk="split", trunk_r=0.18, limbs=6, limb_reach=0.66,
                                   limb_rise=0.45, clumps=78, cards=6, clump_r=0.85, clump_flat=0.8, card=1.35, shell=0.95,
                                   orient="out", lean=0.2, jitter=0.14,
                                   tags={"leaf": "deciduous", "form": "round"}),
                        twig_share=0.35, desc="maple / hackberry-like round broadleaf"),
    "ash": Preset("tree", _F(11.0, 3.3, 3.0, "oval", "ash", "grey", trunk="split", trunk_r=0.17, limbs=7, limb_reach=0.72,
                             limb_rise=0.55, clumps=58, cards=6, clump_r=0.8, clump_flat=0.85, card=1.3, shell=0.9, orient="out",
                             lean=0.2, jitter=0.14, tags={"leaf": "deciduous", "form": "oval-open"}),
                  twig_share=0.6, desc="ash-like: open oval crown of fine pinnate leaves, branches showing"),
    "conifer": Preset("tree", _F(14.0, 2.6, 0.8, "narrow_conical", "fir", "dark", trunk="leader", trunk_r=0.22, limbs=16,
                                 limb_t=(0.0, 0.9), limb_reach=0.85, limb_rise=0.04, clumps=110, cards=6, clump_r=0.75, clump_flat=0.45,
                                 card=1.35, shell=0.8, orient="spray", lean=0.05, jitter=0.06, twig_r=0.03,
                                 tags={"leaf": "evergreen", "form": "conical"}),
                      twig_share=0.2, desc="spruce / fir-like cone, crown to the ground"),
    "olive": Preset("tree", _F(5.5, 2.6, 1.6, "irregular", "olive", "grey", trunk="split", stems=2, trunk_r=0.16, limbs=5,
                               limb_reach=0.6, limb_rise=0.5, clumps=52, cards=6, clump_r=0.65, clump_flat=0.8, card=1.0, shell=0.7,
                               orient="out", lean=0.5, jitter=0.24, twig_r=0.02,
                               tags={"species": "Olea europaea", "leaf": "evergreen", "form": "irregular"}),
                    twig_share=0.6, desc="olive: gnarled twin trunk, irregular silver-green head"),
    "young_street": Preset("tree", _F(5.0, 1.3, 2.2, "oval", "small_leaf", "grey", trunk="split", trunk_r=0.07, limbs=4,
                                      limb_reach=0.55, limb_rise=0.55, clumps=30, cards=6, clump_r=0.45, clump_flat=0.9, card=0.85,
                                      shell=0.55, orient="out", lean=0.05, twig_r=0.015,
                                      tags={"leaf": "deciduous", "form": "young-street"}),
                           twig_share=0.6, desc="newly planted street tree: thin stem, small oval head"),
    "palm": Preset("palm", _F(6.5, 2.4, 4.7, "round", "palm", "palm", trunk="leader", trunk_r=0.2, limbs=24, lean=0.3,
                              tags={"leaf": "evergreen", "form": "palm"}), desc="palm (Phoenix / Trachycarpus-like): fronds on a bare stem"),
    # nw-street species (models/nw_street_vegetation_c.py), from the September panoramas
    "catalpa": Preset("tree", _F(9.5, 3.2, 2.5, "round", "catalpa", "grey", trunk="split", trunk_r=0.22, limbs=5, limb_reach=0.72,
                                 limb_rise=0.5, clumps=50, cards=6, clump_r=1.0, clump_flat=0.75, card=1.25, shell=1.1, orient="out",
                                 lean=0.25, jitter=0.2, twig_r=0.03,
                                 tags={"species": "Catalpa bignonioides", "leaf": "deciduous", "form": "round-open"}),
                      clear=0.24, twig_share=0.6, desc="Indian bean tree: short trunk, few thick limbs, open round crown of big pale leaves"),
    "cercis": Preset("tree", _F(4.0, 1.8, 1.45, "round", "cercis", "dark", trunk="split", trunk_r=0.1, limbs=5, limb_reach=0.66,
                                limb_rise=0.45, clumps=40, cards=6, clump_r=0.6, clump_flat=0.85, card=0.85, shell=0.75, orient="out",
                                lean=0.3, jitter=0.1, twig_r=0.018,
                                tags={"species": "Cercis siliquastrum", "leaf": "deciduous", "form": "round-low"}),
                     clear=0.3, twig_share=0.45, desc="Judas tree: low-branching small tree, dense round crown, red-brown pods"),
    "poplar": Preset("tree", _F(10.0, 2.6, 1.5, "round", "poplar", "grey", trunk="split", stems=3, trunk_r=0.18, limbs=6,
                                limb_reach=0.66, limb_rise=0.7, clumps=80, cards=6, clump_r=0.8, clump_flat=1.0, card=1.1, shell=0.9,
                                orient="out", lean=0.25, jitter=0.18,
                                tags={"species": "Populus sp.", "leaf": "deciduous", "form": "oval-multistem"}),
                     clear=0.1, twig_share=0.4, desc="self-sown poplar: several stems, upright oval crown"),
    # shrubs: foliage from (nearly) the ground, several stems
    "mound": Preset("shrub", _F(1.5, 1.1, 0.1, "mound", "pittosporum", "grey", trunk="multi", stems=4, trunk_r=0.03, limbs=0,
                                clumps=26, cards=5, clump_r=0.42, clump_flat=0.8, card=0.62, shell=0.45, orient="out", lean=0.0,
                                jitter=0.12, twig_r=0.01, tags={"leaf": "evergreen", "form": "mound"}),
                    twig_share=0.0, desc="pittosporum-like rounded mound"),
    "upright": Preset("shrub", _F(2.6, 1.1, 0.4, "upright", "oleander", "grey", trunk="multi", stems=6, trunk_r=0.035, limbs=0,
                                  clumps=30, cards=5, clump_r=0.42, clump_flat=1.2, card=0.68, shell=0.5, orient="out", lean=0.0,
                                  jitter=0.14, twig_r=0.01, tags={"species": "Nerium oleander", "leaf": "evergreen", "form": "upright"}),
                      twig_share=0.0, desc="oleander-like upright multi-stem shrub"),
    "laurel": Preset("shrub", _F(2.4, 1.4, 0.15, "round", "laurel", "grey", trunk="multi", stems=5, trunk_r=0.04, limbs=0,
                                 clumps=32, cards=5, clump_r=0.5, clump_flat=0.9, card=0.78, shell=0.5, orient="out", lean=0.0,
                                 jitter=0.12, twig_r=0.01, tags={"leaf": "evergreen", "form": "round-shrub"}),
                     twig_share=0.0, desc="cherry laurel-like large dense shrub"),
    "spreading": Preset("shrub", _F(0.6, 1.6, 0.0, "mat", "juniper", "dark", trunk="multi", stems=5, trunk_r=0.025, limbs=0,
                                    clumps=26, cards=5, clump_r=0.45, clump_flat=0.4, card=0.72, shell=0.3, orient="pad", lean=0.0,
                                    jitter=0.15, twig_r=0.01, tags={"leaf": "evergreen", "form": "spreading-mat"}),
                        twig_share=0.0, desc="juniper-like low spreading mat"),
    "reed": Preset("shrub", _F(3.0, 1.8, 0.0, "upright", "reed", "grey", trunk="multi", stems=12, trunk_r=0.012, limbs=0,
                               clumps=34, cards=5, clump_r=0.5, clump_flat=1.6, card=1.1, shell=0.6, orient="up", lean=0.0,
                               jitter=0.15, twig_r=0.008, tags={"species": "Arundo donax", "leaf": "evergreen", "form": "reed-clump"}),
                   twig_share=0.0, desc="giant reed clump: canes with arching strap leaves"),
    "ball": Preset("clipped", _F(0.9, 0.5, 0.0, "mound", "box", "grey"), desc="clipped box ball (leafy mass)"),
}
# aliases by form name
ALIASES = {"umbrella": "stone_pine", "columnar": "cypress", "maple": "broadleaf", "irregular": "olive", "street": "young_street",
           "oleander": "upright", "pittosporum": "mound", "juniper": "spreading", "box_ball": "ball",
           "judas": "cercis", "indian_bean": "catalpa", "giant_reed": "reed"}


def preset(name: str) -> Preset:
    return PRESETS[ALIASES.get(name, name)]


# ---------------------------------------------------------------- parameters


@dataclass
class TreeParams:
    preset: str = "broadleaf"
    height: float | None = None
    clear_trunk: float | None = None
    crown_base: float | None = None
    crown_height: float | None = None
    crown_width: float | tuple | None = None
    crown_axis: float = 0.0
    shape: str | tuple | None = None
    lean: float = 0.0
    lean_dir: float = 0.0
    stems: int | None = None
    limbs: int | None = None
    density: float = 1.0
    foliage: str | None = None
    bark: str | None = None
    colour: tuple | None = None
    seed: int = 0


@dataclass
class ShrubParams:
    preset: str = "mound"
    height: float | None = None
    width: float | tuple | None = None
    axis: float = 0.0
    shape: str | tuple | None = None
    density: float = 1.0
    stems: int | None = None
    foliage: str | None = None
    colour: tuple | None = None
    clipped: bool | None = None
    seed: int = 0


@dataclass
class Resolved:
    preset: str
    P: Preset
    H: float
    CB: float
    T: float
    wx: float
    wy: float
    axis: float
    shape: str | tuple
    lean: float
    lean_dir: float
    stems: int
    limbs: int
    density: float
    foliage: str
    bark: str
    colour: tuple | None
    seed: int
    clipped: bool = False
    tags: dict = field(default_factory=dict)


def _pair(w):
    if w is None:
        return None
    if np.ndim(w) == 0:
        return float(w), float(w)
    return float(w[0]), float(w[1])


def resolve(p: TreeParams | ShrubParams) -> Resolved:
    """Fill every None from the preset, scaled with the height."""
    name = ALIASES.get(p.preset, p.preset)
    P = PRESETS[name]
    F = P.form
    H = float(p.height or F.H)
    k = H / F.H
    if isinstance(p, ShrubParams):
        w = _pair(p.width) or (2 * F.R * k,) * 2
        CB = F.CB * k
        return Resolved(name, P, H, CB, 0.0, w[0], w[1], p.axis, p.shape or _shape_name(P), 0.0, 0.0, p.stems or F.stems, 0,
                        p.density, p.foliage or F.foliage, F.bark, p.colour, p.seed,
                        clipped=bool(p.clipped) if p.clipped is not None else P.kind == "clipped", tags=dict(F.tags))
    if p.crown_base is not None:
        CB = float(p.crown_base)
    elif p.crown_height is not None:
        CB = H - float(p.crown_height)
    else:
        CB = F.CB * k
    CB = float(np.clip(CB, 0.0, H * 0.92))
    w = _pair(p.crown_width) or (2 * F.R * k,) * 2
    if p.clear_trunk is not None:
        T = float(p.clear_trunk)
    elif P.clear is not None:
        T = P.clear * H
    elif F.trunk == "split":
        T = CB + 0.15 * (H - CB)
    elif F.trunk == "leader":
        T = CB
    else:
        T = 0.0
    T = float(np.clip(T, 0.0, H * 0.9))
    return Resolved(name, P, H, CB, T, w[0], w[1], p.crown_axis, p.shape or _shape_name(P), float(p.lean), float(p.lean_dir),
                    p.stems or F.stems, F.limbs if p.limbs is None else p.limbs, p.density, p.foliage or F.foliage,
                    p.bark or F.bark, p.colour, p.seed, tags=dict(F.tags))


def _shape_name(P: Preset):
    if P.shape:
        return P.shape
    env = tuple(map(tuple, P.form.env))
    return next((k for k, v in SHAPES.items() if tuple(map(tuple, v)) == env), P.form.env)


def _env_table(shape):
    return SHAPES[shape] if isinstance(shape, str) else tuple(shape)


# ---------------------------------------------------------------- trees and shrubs


def _grow(r: Resolved, lean_vec=(0.0, 0.0), twig_share=None):
    """Branches and leaf-card clumps at exactly r's dimensions (crown axis along +x). Returns a plant dict."""
    P, F = r.P, r.P.form
    rng = np.random.default_rng(zlib.crc32(f"{r.preset}/{r.seed}".encode()))
    H, CB, T = r.H, r.CB, r.T
    depth = max(H - CB, 0.2)
    Rx, Ry = r.wx / 2, r.wy / 2
    Rm = (Rx + Ry) / 2
    et, ee = np.array(_env_table(r.shape)).T
    # dimensions of clumps and cards follow the crown size relative to the form's reference
    ks = float(np.sqrt(Rm / F.R * depth / (F.H - F.CB)))
    ks = float(np.clip(ks, 0.35, 2.5))
    clump_r, card, shell, twig_r = F.clump_r * ks, F.card * ks, F.shell * ks, F.twig_r * ks
    trunk_r = F.trunk_r * float(np.sqrt(H / F.H * Rm / F.R))
    n_clumps = max(6, int(round(F.clumps * r.density)))
    twig_share = P.twig_share if twig_share is None else twig_share

    k_az = rng.normal(0, 1, 3) * F.jitter
    ph = rng.uniform(0, 2 * np.pi, 3)
    off = rng.normal(0, 0.12, 2) * (F.jitter / 0.12) * np.array([Rx, Ry])  # lopsided crown
    L = np.asarray(lean_vec, float) + rng.normal(0, F.lean * 0.5, 2) * (H / F.H)  # crown top over the trunk base

    def axis_off(z):
        return L * (np.clip(np.asarray(z) / H, 0, 1) ** 1.4)[..., None]

    def centre(z):
        return axis_off(z) + off * np.clip((np.asarray(z) - CB) / depth, 0, 1)[..., None]

    def env(z, az):
        t = np.clip((z - CB) / depth, 0, 1)
        e = np.interp(t, et, ee)
        bump = 1 + k_az[0] * np.sin(az + ph[0]) + k_az[1] * np.sin(2 * az + ph[1]) + k_az[2] * np.sin(3 * az + 5 * t + ph[2])
        return e * bump

    def edge(z, az):  # point on the envelope surface at height z, azimuth az (of the unit circle before the ellipse)
        e = env(z, az)
        return centre(z) + np.stack([np.cos(az) * Rx * e, np.sin(az) * Ry * e], -1)

    def inside(p, shrink=0.0):
        q = (p[..., :2] - centre(p[..., 2])) / np.array([Rx, Ry])
        rr = np.hypot(q[..., 0], q[..., 1])
        az = np.arctan2(q[..., 1], q[..., 0])
        ok = (p[..., 2] >= CB - 0.1 * depth) & (p[..., 2] <= H)
        e = env(p[..., 2], az)
        return ok & (rr <= e - np.minimum(shrink / Rm, 0.5 * e))

    zc = CB + 0.45 * depth
    bark_parts, leaf_parts = [], []

    # trunk / stems
    stems = []
    if F.trunk == "multi":
        n = max(1, r.stems)
        for s in range(n):
            a = 2 * np.pi * s / n + rng.uniform(-0.3, 0.3)
            base = np.array([np.cos(a) * 0.1 * Rm / 1.0 * 0.5, np.sin(a) * 0.1 * Rm * 0.5, 0.0])
            zt = CB + depth * rng.uniform(0.45, 0.65)
            top = np.array([*(centre(zt) + [np.cos(a) * Rx * 0.45, np.sin(a) * Ry * 0.45]), zt])
            mid = (base + top) / 2 + [0, 0, 0.15 * depth]
            pts = _bezier(base, mid, top, 5 if H < 3 else 7)
            r0 = trunk_r * rng.uniform(0.8, 1.15)
            radii = np.linspace(r0 * 1.15, r0 * 0.5, len(pts))
            stems.append((pts, radii))
            bark_parts.append(tube(pts, radii, sides=4 if r0 < 0.05 else 6))
    else:
        n = max(1, r.stems)
        leader = F.trunk == "leader"
        for s in range(n):
            a = 2 * np.pi * s / n + rng.uniform(-0.4, 0.4)
            spread = 0.0 if n == 1 else 1.0
            base = np.array([np.cos(a), np.sin(a), 0.0]) * 0.12 * spread
            top_z = H * 0.93 if leader else max(T, 0.4)
            top = np.array([*(axis_off(top_z) + spread * np.array([np.cos(a) * Rx, np.sin(a) * Ry]) * 0.22), top_z])
            bend = np.array([*(axis_off(top_z * 0.5) + rng.normal(0, F.lean * 0.4 * H / F.H, 2)), top_z * 0.5])
            pts = _bezier(base, bend, top, 9 if leader else 7)
            r0 = trunk_r / np.sqrt(n) * (1.1 if n > 1 else 1.0)
            radii = np.linspace(r0 * 1.15, r0 * (0.18 if leader else 0.7), len(pts))
            radii[0] *= 1.3  # root flare
            stems.append((pts, radii))
            bark_parts.append(tube(pts, radii, sides=8 if r0 > 0.1 else 6))

    limbs = list(stems)
    if r.limbs and F.trunk != "multi":
        golden = np.pi * (3 - np.sqrt(5))
        az0 = rng.uniform(0, 2 * np.pi)
        for k in range(r.limbs):
            spts, srad = stems[k % len(stems)]
            tz = spts[:, 2]
            if F.trunk == "leader":
                t0 = F.limb_t[0] + (F.limb_t[1] - F.limb_t[0]) * (k + rng.uniform(0, 1)) / r.limbs
                z0 = T + t0 * (H - T)
            else:
                z0 = spts[-1, 2] - rng.uniform(0, min(0.5, 0.12 * max(T, 0.5)))
            i = int(np.clip(np.searchsorted(tz, z0), 1, len(tz) - 1))
            p0 = spts[i]
            az = az0 + k * golden + rng.uniform(-0.3, 0.3)
            if F.trunk == "leader":
                z1 = min(z0 + F.limb_rise * depth * rng.uniform(0.7, 1.2), H - 0.12 * depth)
            else:  # split: limbs climb from the split into the crown (a low split gives long bare limbs)
                z1 = min(max(z0, CB) + F.limb_rise * depth * rng.uniform(0.7, 1.2), H - 0.15 * depth)
            tip = edge(z1, az)
            c1 = centre(z1)
            p2 = np.array([*(c1 + (tip - c1) * F.limb_reach * rng.uniform(0.8, 1.1) + (p0[:2] - c1) * 0.3), z1])
            if F.orient == "spray":  # limbs go out level, the tips droop
                p2[2] = z0 + rng.uniform(-0.3, 0.4)
                p1 = p0 + (p2 - p0) * 0.5 + [0, 0, 0.35]
            else:
                p1 = p0 + (p2 - p0) * np.array([0.35, 0.35, 0.75])
            pts = _bezier(p0, p1, p2, 5)
            r_start = float(srad[i]) * (0.55 if F.trunk == "split" else 0.45)
            radii = np.linspace(r_start, max(r_start * 0.3, 0.015), len(pts))
            limbs.append((pts, radii))
            bark_parts.append(tube(pts, radii, sides=5 if r_start > 0.06 else 4))

    # clumps in the shell under the envelope
    span = np.abs(L).max() + 1.5 * max(Rx, Ry)
    lo = np.array([-span, -span, CB - 0.1 * depth])
    hi = np.array([span, span, H])
    centres = []
    tries = 0
    d = shell
    min_gap = clump_r * 0.7 / max(r.density, 0.5) ** 0.5
    while len(centres) < n_clumps and tries < 30000:
        tries += 1
        p = lo + rng.random(3) * (hi - lo)
        if not inside(p, 0.35 * card):  # cards stick out of their clump: keep the silhouette on the envelope
            continue
        radial = p[:2] - centre(p[2])
        radial = radial / (np.linalg.norm(radial) + 1e-9)
        at_shell = not inside(p + np.r_[radial * d, 0]) or not inside(p + [0, 0, d * 0.8]) or not inside(p - [0, 0, d * 0.8])
        if not at_shell and rng.random() > 0.2:  # a few inside so the crown is not hollow
            continue
        if F.upper_bias and rng.random() < F.upper_bias * 0.35 and inside(p + [0, 0, d * 0.8]):
            continue  # umbrella: open underside
        if centres and np.min(np.linalg.norm(np.array(centres) - p, axis=1)) < min_gap:
            continue
        centres.append(p)
    centres = np.array(centres).reshape(-1, 3)

    # twigs to a share of the clumps
    if twig_share > 0 and len(centres):
        lp = np.vstack([p for p, _ in limbs])
        lr = np.concatenate([rr for _, rr in limbs])
        for c in centres:
            if rng.random() > twig_share:
                continue
            j = int(np.argmin(np.linalg.norm(lp - c, axis=1) + 0.3 * (lp[:, 2] > c[2])))
            a = lp[j]
            if np.linalg.norm(c - a) < 0.3:
                continue
            tip = c - (c - a) * 0.15
            mid = (a + tip) / 2 + [0, 0, 0.15 if F.orient != "spray" else 0.25]
            r0 = min(float(lr[j]) * 0.6, twig_r * 1.6)
            bark_parts.append(tube(_bezier(a, mid, tip, 3), np.linspace(r0, twig_r * 0.4, 3), sides=3))

    # leaf cards
    up = np.array([0, 0, 1.0])
    norm = np.array([Rx, Ry, depth * 0.5])
    clumpy = r.foliage in CLUMP_LEAVES and F.orient == "out"
    for ci, c in enumerate(centres):
        for k in range(F.cards):
            p = c + rng.normal(0, 1, 3) * clump_r * np.array([0.5, 0.5, 0.5 * F.clump_flat])
            if not inside(p, 0.3 * card):
                p = c + (p - c) * 0.3
            o = (p - np.array([*centre(zc), zc])) / norm * Rm  # ellipsoidal crown normal
            o /= np.linalg.norm(o) + 1e-9
            if F.orient == "pad":
                nn = up * 1.0 + o * 0.6 + rng.normal(0, 0.35, 3)
            elif F.orient == "spray":
                nn = up * 1.0 + o * 0.35 + rng.normal(0, 0.25, 3)
            elif F.orient == "up":
                nn = o * 1.0 + rng.normal(0, 0.4, 3)
                nn[2] *= 0.3
            elif clumpy:  # big-leaved clumps: cards mostly face out, so few show edge-on as slivers
                nn = o * 0.85 + up * 0.15 + rng.normal(0, 0.42, 3)
                nn /= np.linalg.norm(nn)
                if abs(nn[2]) > 0.6:  # top cards tilt to the side: seen from the street as leaves, not as a flat cap
                    h2 = np.hypot(nn[0], nn[1])
                    hd = nn[:2] / h2 if h2 > 1e-3 else np.array([np.cos(ci), np.sin(ci)])
                    nn = np.r_[hd * 0.8, np.sign(nn[2]) * 0.6]
            else:
                nn = o * 0.8 + rng.normal(0, 0.6, 3)
            nn /= np.linalg.norm(nn)
            if np.dot(nn, o) < 0:
                nn = -nn
            cell = None
            if clumpy:
                # upright cards (the rosettes' twigs at the bottom of the cell, lit tops up) and a sunlit or a shaded
                # cell by where the card sits in the crown: inner and underside cards shaded, outer and top cards lit
                ay = up - nn * nn[2]
                if np.linalg.norm(ay) < 0.25:
                    ay = np.array([np.cos(ci), np.sin(ci), 0.0]) - nn * (np.cos(ci) * nn[0] + np.sin(ci) * nn[1])
                ay /= np.linalg.norm(ay)
                ax = np.cross(ay, nn)
                rot = rng.uniform(-0.45, 0.45)
                ax, ay = ax * np.cos(rot) + ay * np.sin(rot), -ax * np.sin(rot) + ay * np.cos(rot)
                qq = (p[:2] - centre(p[2])) / np.array([Rx, Ry])
                rel = float(np.hypot(*qq) / max(env(p[2], np.arctan2(qq[1], qq[0])), 1e-3))
                tz = float(np.clip((p[2] - CB) / depth, 0, 1))
                lit = np.clip((rel - 0.5) / 0.35, 0, 1) * (0.45 + 0.55 * np.clip(tz / 0.35, 0, 1)) + 0.5 * max(tz - 0.75, 0)
                cell = int(rng.integers(2)) + (0 if rng.random() < lit else 2)
            else:
                ref = up if abs(nn[2]) < 0.9 else np.array([np.cos(ci), np.sin(ci), 0])
                ax = np.cross(nn, ref)
                ax /= np.linalg.norm(ax)
                ay = np.cross(nn, ax)
                rot = rng.uniform(-0.6, 0.6) if F.orient == "up" else rng.uniform(0, 2 * np.pi)
                ax, ay = ax * np.cos(rot) + ay * np.sin(rot), -ax * np.sin(rot) + ay * np.cos(rot)
            s = card * rng.uniform(0.75, 1.25)
            w, h = s, s * (1.4 if F.orient == "up" else 1.0)
            q = np.array([p - ax * w / 2 - ay * h / 2, p + ax * w / 2 - ay * h / 2, p + ax * w / 2 + ay * h / 2, p - ax * w / 2 + ay * h / 2])
            if F.orient == "spray":
                q[[1, 2], 2] -= 0.25 * s
            q[:, 2] = np.maximum(q[:, 2], 0.02)  # shrubs: no card under the ground
            leaf_parts.append(_card_uv_normals(q, nn, o, up, rng, cell=cell))

    parts = {"bark": _merge(bark_parts), "leaves": _merge(leaf_parts)}
    return {"parts": parts, "materials": {"bark": ("bark", r.bark), "leaves": ("leaves", r.foliage)},
            "ref": {"height": H, "crown_base": CB, "clear_trunk": T, "wx": r.wx, "wy": r.wy}, "tags": r.tags}


def _card_uv_normals(q, n, o, up, rng, cell=None, flip=None):
    cell = rng.integers(4) if cell is None else cell
    u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
    flip = rng.random() < 0.5 if flip is None else flip
    us =[u0 + 0.5, u0, u0, u0 + 0.5] if flip else [u0, u0 + 0.5, u0 + 0.5, u0]
    uv = np.array([[us[0], v0], [us[1], v0], [us[2], v0 + 0.5], [us[3], v0 + 0.5]])
    sn = 0.25 * n + 0.6 * o + 0.35 * up  # sky light from above: undersides not black
    sn /= np.linalg.norm(sn)
    return q, uv, np.array([[0, 1, 2], [0, 2, 3]]), np.repeat(sn[None], 4, 0)


def _palm(r: Resolved, lean_vec=(0.0, 0.0)):
    """Bare stem with a head of V-folded frond strips (palm leaf atlas: one pinnate frond per cell)."""
    F = r.P.form
    rng = np.random.default_rng(zlib.crc32(f"{r.preset}/{r.seed}".encode()))
    H = r.H
    Rx, Ry = r.wx / 2, r.wy / 2
    L = np.asarray(lean_vec, float) + rng.normal(0, F.lean * 0.5, 2) * (H / F.H)
    top = np.array([*L, H - 0.35 * (H - r.CB)])
    pts = _bezier(np.zeros(3), np.array([*(L * 0.25 + rng.normal(0, 0.1, 2)), top[2] * 0.5]), top, 9)
    r0 = F.trunk_r * np.sqrt(H / F.H)
    radii = np.linspace(r0 * 1.25, r0 * 0.9, len(pts))
    bark = [tube(pts, radii, sides=7)]
    leaves = []
    up = np.array([0, 0, 1.0])
    n = max(6, int(round(r.limbs * r.density)))
    golden = np.pi * (3 - np.sqrt(5))
    for k in range(n):
        az = k * golden + rng.uniform(-0.2, 0.2)
        age = (k + 0.5) / n  # older fronds lower and drooping
        elev = np.radians(65 - 95 * age + rng.uniform(-8, 8))
        d = np.array([np.cos(az), np.sin(az)])
        length = np.hypot(d[0] * Rx, d[1] * Ry) * rng.uniform(1.0, 1.2)
        p0 = top + [0, 0, 0.15 * (1 - age)]
        dirh = np.array([*d, 0.0])
        p1 = p0 + dirh * length * 0.45 * np.cos(elev) + up * length * 0.45 * np.sin(elev)
        p2 = p0 + dirh * length * 0.95 * np.cos(elev) + up * (length * 0.9 * np.sin(elev) - 0.35 * length * (0.5 + age))
        spine = _bezier(p0, p1, p2, 4)
        side = np.cross(up, dirh)
        cell = rng.integers(4)
        u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
        v, uv = [], []
        for i, s in enumerate(spine):
            t = i / (len(spine) - 1)
            w = length * 0.42 * (1 - 0.55 * t) + 0.05
            fold = up * w * 0.28
            for j, a in enumerate((-1, 0, 1)):
                v.append(s + side * a * w / 2 + (fold if a else 0))
                uv.append([u0 + 0.25 + a * 0.25, v0 + 0.5 * t])
        f = []
        for i in range(len(spine) - 1):
            for j in range(2):
                a0, a1, b0, b1 = i * 3 + j, i * 3 + j + 1, (i + 1) * 3 + j, (i + 1) * 3 + j + 1
                f += [[a0, a1, b1], [a0, b1, b0]]
        o = np.r_[d * 0.8, 0.3]
        sn = (0.5 * up + 0.6 * o) / np.linalg.norm(0.5 * up + 0.6 * o)
        leaves.append((np.array(v), np.array(uv), np.array(f), np.repeat(sn[None], len(v), 0)))
    return {"parts": {"bark": _merge(bark), "leaves": _merge(leaves)},
            "materials": {"bark": ("bark", r.bark), "leaves": ("leaves", r.foliage)},
            "ref": {"height": H, "crown_base": r.CB, "clear_trunk": float(top[2]), "wx": r.wx, "wy": r.wy}, "tags": r.tags}


def _lean_vec(r: Resolved):
    a = np.radians(r.lean_dir - r.axis)
    return (r.lean * np.cos(a), r.lean * np.sin(a))


def make_tree(p: TreeParams):
    """A tree at exactly p's dimensions, in its crown-axis frame (crown_axis along +x; rotate the instance by
    crown_axis). Lean is towards lean_dir measured in the same world frame."""
    r = resolve(p)
    if r.P.kind == "palm":
        return _palm(r, _lean_vec(r))
    if r.P.kind == "clipped":
        return _clipped_shrub(r)
    return _grow(r, _lean_vec(r))


def make_shrub(p: ShrubParams):
    """A shrub: multi-stem leaf-card mass, or a clipped leafy mass (preset 'ball' or clipped=True)."""
    r = resolve(p)
    if r.clipped or r.P.kind == "clipped":
        return _clipped_shrub(r)
    return _grow(r)


def _clipped_shrub(r: Resolved):
    from shapely.geometry import Point
    from shapely import affinity

    poly = affinity.scale(Point(0, 0).buffer(1.0, quad_segs=12), r.wx / 2, r.wy / 2)
    top = "round" if (r.shape in ("mound", "dome", "round") or r.preset == "ball") else "flat"
    out = make_hedge(poly, r.H, top=top, clipped=True, fill=True, foliage=r.foliage, seed=r.seed, density=r.density)
    out["ref"] = {"height": r.H, "crown_base": 0.0, "clear_trunk": 0.0, "wx": r.wx, "wy": r.wy}
    out["tags"] = r.tags
    return out


# ---------------------------------------------------------------- hedges and leafy masses


def _waves(rng, n, scale_m):
    k = rng.normal(0, 1, (n, 3))
    k /= np.linalg.norm(k, axis=1, keepdims=True)
    k *= (2 * np.pi / scale_m) * rng.uniform(0.7, 1.4, (n, 1))
    ph = rng.uniform(0, 2 * np.pi, n)

    def f(p):
        return np.sin(np.asarray(p) @ k.T + ph).sum(-1) / np.sqrt(n / 2)
    return f


def _ring_points(ring, step):
    """Points along a closed ring every <= step metres, keeping its corners."""
    c = np.asarray(ring.coords)[:-1]
    out = []
    for a, b in zip(c, np.roll(c, -1, 0)):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        out.append(a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None])
    return np.vstack(out)


def make_hedge(line_or_outline, height, width=0.8, top="flat", clipped=True, closed=False, fill=False, foliage="laurel",
               seed=0, ground=None, density=1.0):
    """Continuous leafy mass: an open or closed hedge along a line, or a filled bed (see module doc).

    The outline is sampled (corners kept) and offset inwards ring by ring along a wall profile (clipped: slight
    batter, rounded top edge; round: full round top; loose: dome); rings are joined by quad strips and the top is
    capped by a triangulation of the last rings and a jittered grid. Walls bulge with low-frequency noise, the top
    has small dips (clipped) or shrub mounds (loose), and leaf cards stick out of the surface to break the outline."""
    import shapely
    from scipy.spatial import Delaunay
    from shapely.geometry import LinearRing, LineString, Polygon
    import trimesh

    g = line_or_outline
    if isinstance(g, Polygon):
        poly = g
    else:
        pts = np.asarray(g, float)[:, :2]
        if fill:
            poly = Polygon(pts)
        else:
            base = LinearRing(pts) if closed else LineString(pts)
            poly = base.buffer(width / 2, cap_style="flat", join_style="mitre" if clipped else "round", mitre_limit=2.0)
    poly = poly.buffer(0)
    rng = np.random.default_rng(zlib.crc32(f"hedge/{foliage}/{seed}/{round(poly.area, 2)}".encode()))
    h = float(height)
    lo_d, hi_d = 0.0, max(poly.bounds[2] - poly.bounds[0], poly.bounds[3] - poly.bounds[1])
    for _ in range(18):  # half: largest inward distance
        m = (lo_d + hi_d) / 2
        lo_d, hi_d = (m, hi_d) if not poly.buffer(-m).is_empty else (lo_d, m)
    half = lo_d
    loose = not clipped or top == "loose"
    if loose:
        Rr = min(half * 0.9, 0.7 * h + 0.1)
        a = np.linspace(0, np.pi / 2, 5)
        ds, zs = Rr * (1 - np.cos(a)), h * np.sin(a)
    else:
        rc = half * 0.9 if top == "round" else min(0.2, 0.3 * half, 0.25 * h)
        b = min(0.06 * h, 0.2 * half)
        nw = max(1, int(np.ceil((h - rc) / 0.5)))
        a = np.linspace(0, np.pi / 2, 4 if top == "round" else 3)[1:]
        ds = np.r_[np.linspace(0, b, nw + 1), b + rc * (1 - np.cos(a))]
        zs = np.r_[np.linspace(0, h - rc, nw + 1), h - rc + rc * np.sin(a)]
    zs[0] = -0.05
    step = float(np.clip(h / 4, 0.22, 0.4))
    V, NO, F, top_ids, last_rings = [], [], [], [], []
    nv = 0
    parts = getattr(poly, "geoms", [poly])
    for part in parts:
        ext_last, holes_last = None, []
        for ri, ring in enumerate([part.exterior, *part.interiors]):
            rp = _ring_points(ring, step)
            n = len(rp)
            t = np.roll(rp, -1, 0) - np.roll(rp, 1, 0)
            nout = np.c_[t[:, 1], -t[:, 0]]
            nout /= np.linalg.norm(nout, axis=1, keepdims=True) + 1e-12
            inside_side = shapely.contains_xy(part, *(rp + nout * 0.02).T)
            nout[inside_side] *= -1
            base = nv
            for k, (d, z) in enumerate(zip(ds, zs)):
                V.append(np.c_[rp - nout * d, np.full(n, z)])
                NO.append(nout * (z > 0))
                nv += n
            L = len(ds)
            idx = base + np.arange(L * n).reshape(L, n)
            q0, q1 = idx[:-1], np.roll(idx[:-1], -1, 1)
            q2, q3 = np.roll(idx[1:], -1, 1), idx[1:]
            quads = np.c_[q0.ravel(), q1.ravel(), q2.ravel(), q3.ravel()]
            tris = np.r_[quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]
            # wind outwards: test the first wall quad against the ring's outward normal
            P = np.vstack(V)
            fn = np.cross(P[tris[0, 1]] - P[tris[0, 0]], P[tris[0, 2]] - P[tris[0, 0]])
            if np.dot(fn[:2], nout[0]) < 0:
                tris = tris[:, ::-1]
            F.append(tris)
            top_ids.append(idx[-1])
            last = rp - nout * ds[-1]
            if ri == 0:
                ext_last = last
            else:
                holes_last.append(last)
        last_rings.append(Polygon(ext_last, holes_last).buffer(0))
    P = np.vstack(V)
    NO = np.vstack(NO)
    # cap: last rings + a jittered grid inside them
    cap_poly = shapely.union_all(last_rings)
    gstep = step * 1.4
    inner = cap_poly.buffer(-gstep * 0.45)
    gp = np.zeros((0, 2))
    if not inner.is_empty:
        x0, y0, x1, y1 = inner.bounds
        gx, gy = np.meshgrid(np.arange(x0, x1 + gstep, gstep), np.arange(y0, y1 + gstep, gstep))
        gp = np.c_[gx.ravel(), gy.ravel()] + rng.uniform(-0.25, 0.25, (gx.size, 2)) * gstep
        gp = gp[shapely.contains_xy(inner, *gp.T)]
    cap_ids = np.concatenate([np.concatenate(top_ids), nv + np.arange(len(gp))])
    P = np.vstack([P, np.c_[gp, np.full(len(gp), zs[-1])]])
    NO = np.vstack([NO, np.zeros((len(gp), 2))])
    xy_cap = P[cap_ids, :2]
    tri = Delaunay(xy_cap).simplices
    cen = xy_cap[tri].mean(1)
    tri = tri[shapely.contains_xy(cap_poly.buffer(1e-3), *cen.T)]
    e1, e2 = xy_cap[tri[:, 1]] - xy_cap[tri[:, 0]], xy_cap[tri[:, 2]] - xy_cap[tri[:, 0]]
    flip = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0
    tri[flip] = tri[flip][:, ::-1]
    F.append(cap_ids[tri])
    f = np.vstack(F)
    # where the inward-offset rings of a jagged outline fold over, a few cap / wall triangles end up wound against
    # their neighbours (they draw inside-out where back faces are culled): turn them to agree with the larger part
    from .orient import _orientation_groups, _weld

    roots, signs = _orientation_groups(_weld(P, f))
    T3 = P[f]
    ar = 0.5 * np.linalg.norm(np.cross(T3[:, 1] - T3[:, 0], T3[:, 2] - T3[:, 0]), axis=1)
    maj1 = np.bincount(roots, weights=ar * (signs == 1), minlength=len(f)) > np.bincount(roots, weights=ar * (signs == 0), minlength=len(f))
    wrong = (signs == 1) != maj1[roots]
    f[wrong] = f[wrong][:, ::-1]
    # relief
    top_noise = _waves(rng, 6, 1.6 if loose else 2.4)
    fine = _waves(rng, 8, 0.6)
    xy, z = P[:, :2].copy(), P[:, 2].copy()
    if loose:
        x0, y0, x1, y1 = poly.bounds
        cl = rng.uniform([x0, y0], [x1, y1], (int(poly.area / 0.4) + 3, 2))
        cl = cl[shapely.contains_xy(poly, *cl.T)]
        if len(cl):
            dd = np.linalg.norm(xy[:, None] - cl[None], axis=2)
            bump = np.exp(-(dd / 0.5) ** 2).max(1)
            z = np.where(z > 0, z * (0.7 + 0.35 * bump) + 0.04 * fine(P), z)
    else:
        z = np.where(z > 0, z * (1 + 0.02 * top_noise(P)) + 0.012 * fine(P), z)
    lat = (0.1 if loose else 0.035) * top_noise(P * [1, 1, 1.5]) + (0.03 if loose else 0.012) * fine(P)
    xy = xy + NO * lat[:, None]
    gz = np.zeros(len(xy)) if ground is None else np.asarray(ground(xy), float)
    v = np.c_[xy, z + gz]
    from .orient import inward_solid

    turn = inward_solid(v, f)  # the odd triangle the relief folds (joined to the rest only at a corner): face it out
    f[turn] = f[turn][:, ::-1]
    m = trimesh.Trimesh(v, f, process=False)
    vn = m.vertex_normals.copy()
    fn = m.face_normals
    # box mapping per face, unshared corners (seams only where the dominant axis changes)
    cv, cn = v[f.reshape(-1)], vn[f.reshape(-1)]
    an = np.abs(np.repeat(fn, 3, 0))
    zl = z[f.reshape(-1)]
    u = np.where(an[:, 2] > 0.6, cv[:, 0], np.where(an[:, 0] > an[:, 1], cv[:, 1], cv[:, 0]))
    w = np.where(an[:, 2] > 0.6, cv[:, 1], zl)
    mass = (cv, np.c_[u, w] / MASS_TILE_M, np.arange(len(cv)).reshape(-1, 3), cn)
    # fringe cards
    area = m.area_faces
    weight = area * (0.6 + 0.4 * np.clip(fn[:, 2], 0, 1)) * (v[f, 2].mean(1) - gz[f].mean(1) > 0.05)
    per_m2 = (2.2 if loose else 1.0) * density
    nc = int(min(6000, max(4, per_m2 * area.sum())))
    pick = rng.choice(len(f), nc, p=weight / weight.sum())
    bc = rng.dirichlet([1, 1, 1], nc)
    up = np.array([0, 0, 1.0])
    cards = []
    size0 = 0.45 if loose else 0.3
    for fi, bb in zip(pick, bc):
        p = bb @ v[f[fi]]
        n0 = fn[fi]
        p = p + n0 * rng.uniform(0.0, 0.05)
        nn = n0 + rng.normal(0, 0.7 if loose else 0.45, 3)
        nn /= np.linalg.norm(nn)
        if np.dot(nn, n0) < 0:
            nn = -nn
        ref = up if abs(nn[2]) < 0.9 else np.array([1.0, 0, 0])
        ax = np.cross(nn, ref)
        ax /= np.linalg.norm(ax)
        ay = np.cross(nn, ax)
        rot = rng.uniform(0, 2 * np.pi)
        ax, ay = ax * np.cos(rot) + ay * np.sin(rot), -ax * np.sin(rot) + ay * np.cos(rot)
        s = size0 * rng.uniform(0.75, 1.25)
        q = np.array([p - ax * s / 2 - ay * s / 2, p + ax * s / 2 - ay * s / 2, p + ax * s / 2 + ay * s / 2, p - ax * s / 2 + ay * s / 2])
        cards.append(_card_uv_normals(q, nn, n0, up, rng))
    x0, y0, x1, y1 = poly.bounds
    return {"parts": {"mass": mass, "leaves": _merge(cards)}, "materials": {"mass": ("mass", foliage), "leaves": ("leaves", foliage)},
            "ref": {"height": h, "crown_base": 0.0, "clear_trunk": 0.0, "wx": x1 - x0, "wy": y1 - y0},
            "tags": {"form": "hedge" if not fill else "bed", "clipped": not loose}, "footprint_m2": round(poly.area, 2)}


MASS_TILE_M = 1.0
LEAF_M = {"laurel": 0.13, "pittosporum": 0.07, "box": 0.022, "small_leaf": 0.045, "oak": 0.05, "olive": 0.06, "oleander": 0.15,
          "lime": 0.1, "maple": 0.1, "plane": 0.16, "ash": 0.06}


def mass_texture(kind: str, n: int = 512, seed: int = 0) -> Image.Image:
    """Opaque, tiling surface of densely packed leaves (or scale/needle tufts) of a foliage kind, 1 m per tile,
    with a height field (light outer leaves high, dark gaps low) for the normal map."""
    rng = np.random.default_rng(zlib.crc32(f"mass/{kind}/{seed}".encode()))
    dk = np.array(LEAF_COLOURS[kind][0], float)
    S = n * 2
    im = Image.new("RGB", (S, S), tuple(int(c) for c in dk * 0.45))
    dr = ImageDraw.Draw(im)
    if kind in LEAF_M or kind in BROADLEAF:
        Lm = LEAF_M.get(kind, 0.06)
        width = BROADLEAF.get(kind, (0, 0.5, 0, 0))[1]
        lobes = BROADLEAF.get(kind, (0, 0, 0, 0))[3]
        L = Lm * S / MASS_TILE_M
        N = int(2.4 * S * S / (0.6 * L * L * max(width, 0.25) + 1))
        for i in range(N):
            x, y = rng.uniform(0, S, 2)
            light = (i / N) ** 0.7 * rng.uniform(0.5, 1.0)  # later (outer) leaves lighter
            col = _col(rng, kind, light)
            a = rng.uniform(0, 2 * np.pi)
            Li = L * rng.uniform(0.7, 1.2)
            for ox in (-S, 0, S):
                for oy in (-S, 0, S):
                    if -Li < x + ox < S + Li and -Li < y + oy < S + Li:
                        dr.polygon(_leaf_poly(x + ox, y + oy, Li, Li * width, a, lobes), fill=col)
    else:  # needles / scales: short strokes in tufts
        N = int(S * S / 90)
        for i in range(N):
            x, y = rng.uniform(0, S, 2)
            light = (i / N) ** 0.7 * rng.uniform(0.5, 1.0)
            a = rng.uniform(0, 2 * np.pi)
            Li = S * 0.012 * rng.uniform(0.7, 1.3)
            for ox in (-S, 0, S):
                for oy in (-S, 0, S):
                    if -Li < x + ox < S + Li and -Li < y + oy < S + Li:
                        dr.line([(x + ox, y + oy), (x + ox + np.cos(a) * Li, y + oy + np.sin(a) * Li)], fill=_col(rng, kind, light), width=4)
    im = im.resize((n, n), Image.LANCZOS)
    a = np.asarray(im, float)
    return tx._img(a, relief=0.035)


# ---------------------------------------------------------------- big-leaf clump atlases (catalpa, Judas tree, poplar)

# leaf outline (right half, tip along +x: (x / length, y / half width), base notch at 0), width / length, leaf length as a
# fraction of the card, leaves per node (whorl), node spacing (in leaf lengths), leaves at a shoot tip, droop (how much
# leaves hang), petiole (in leaf lengths), coverage of the cell's clump area to fill to, leaf colours dark / sunlit (from the
# September panoramas, as they render under the check-render sun) and light contrast between leaves
CLUMP_LEAVES = {
    # Catalpa: big cordate leaves with a drawn-out tip, in whorls of three, hanging off the shoots in loose layers
    "catalpa": dict(outline=((0, 0), (-.08, .35), (-.03, .8), (.14, .98), (.34, 1.0), (.55, .82), (.74, .5), (.88, .22), (1.0, 0)),
                    wl=0.85, leaf=0.19, whorl=3, node=0.55, tip=4, droop=0.6, petiole=0.22, cover=0.58,
                    dk=(78, 100, 34), lt=(192, 198, 80), contrast=1.0),
    # Judas tree: round kidney-shaped leaves with a blunt tip, alternate, dense
    "cercis": dict(outline=((0, 0), (-.1, .45), (-.04, .88), (.16, 1.0), (.42, .98), (.66, .78), (.86, .46), (.97, .16), (1.0, 0)),
                   wl=1.0, leaf=0.105, whorl=1, node=0.26, tip=3, droop=0.35, petiole=0.25, cover=0.66,
                   dk=(48, 76, 38), lt=(138, 162, 84), contrast=0.9, acc=(128, 58, 44), acc_share=0.32),  # red-brown pods/leaves
    # poplar: triangular (deltoid) leaves on long flat stalks, alternate, small and many, turned every way
    "poplar": dict(outline=((0, 0), (.0, .55), (.06, .95), (.2, 1.0), (.42, .78), (.66, .45), (.86, .17), (1.0, 0)),
                   wl=0.9, leaf=0.085, whorl=1, node=0.3, tip=3, droop=0.15, petiole=0.45, cover=0.7,
                   dk=(64, 92, 40), lt=(166, 184, 90), contrast=0.65),
}
SHADE_CELLS = (2, 3)  # atlas cells drawn as shaded (inner, underside) foliage; cells 0, 1 are sunlit


def _chaikin(p, it=2):
    for _ in range(it):
        q = np.empty((2 * len(p), 2))
        q[0::2] = 0.75 * p + 0.25 * np.roll(p, -1, 0)
        q[1::2] = 0.25 * p + 0.75 * np.roll(p, -1, 0)
        p = q
    return p


def _leaf_shape(kind):
    """Closed outline of one leaf in units (x / length, y / width), base at 0, tip at x = 1."""
    o = np.array(CLUMP_LEAVES[kind]["outline"], float)
    half = np.c_[o[:, 0], o[:, 1] * 0.5]
    full = np.vstack([half, half[-2:0:-1] * [1, -1]])
    return _chaikin(full, 2)


def _clump_cell(kind, seed, shaded, S=1024):
    """One card: a fan of shoots with whorls of big leaves, drawn back to front at 2x, returned RGBA S/2.

    Leaves are whole shapes (not dots), filled to a coverage so sky shows between them; brightness follows where a leaf sits, not
    per-leaf noise: front and upper leaves and the rosette's outer leaves lit, back and inner ones dark. Shaded cells
    are the same at lower light (inside and under the crown)."""
    rng = np.random.default_rng(zlib.crc32(f"clump/{kind}/{seed}".encode()))
    C = CLUMP_LEAVES[kind]
    dk, lt, acc, share = (np.array(c, float) if i < 3 else c for i, c in enumerate(LEAF_COLOURS[kind]))
    dk, lt, acc = (np.array(C.get(k, v), float) for k, v in (("dk", dk), ("lt", lt), ("acc", acc)))  # sunlit leaves yellow-green, not pale
    shape = _leaf_shape(kind)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    twig = (82, 70, 54, 255)
    L0 = C["leaf"] * S
    margin = 0.03 * S
    base = np.array([S * 0.5, S * 0.985])
    # shoots: a fan of twigs from the bottom of the card, each with a side shoot or two
    shoots = []
    nb = int(rng.integers(4, 7))
    for b in range(nb):
        a = -np.pi / 2 + (b / (nb - 1) - 0.5) * 1.7 + rng.uniform(-0.12, 0.12)
        Ls = S * rng.uniform(0.55, 0.8)
        p1 = np.clip(base + [np.cos(a) * Ls, np.sin(a) * Ls], 0.12 * S, 0.88 * S)  # twigs end inside the cell
        pm = (base + p1) / 2 + rng.normal(0, 0.04 * S, 2)
        main = _bezier(np.r_[base, 0], np.r_[pm, 0], np.r_[p1, 0], 12)[:, :2]
        shoots.append(main)
        for _ in range(int(rng.integers(1, 3))):
            t0 = rng.uniform(0.35, 0.7)
            q0 = main[int(t0 * 11)]
            sa = a + rng.choice([-1, 1]) * rng.uniform(0.5, 1.0)
            q1 = np.clip(q0 + [np.cos(sa) * Ls * 0.4, np.sin(sa) * Ls * 0.4], 0.12 * S, 0.88 * S)
            shoots.append(_bezier(np.r_[q0, 0], np.r_[(q0 + q1) / 2 + rng.normal(0, 0.02 * S, 2), 0], np.r_[q1, 0], 6)[:, :2])
    # candidate leaves: whorls at nodes along each shoot (outer part) and a rosette at its tip
    cand = []
    for si, sh in enumerate(shoots):
        seg = np.linalg.norm(np.diff(sh, axis=0), axis=1)
        s_acc = np.r_[0, np.cumsum(seg)]
        tint = rng.random() < C.get("acc_share", share * 0.6)  # yellowing / pods: whole shoots, not single leaves
        pos = s_acc[-1] * rng.uniform(0.3, 0.45)
        k = 0
        while pos < s_acc[-1]:
            i = int(np.clip(np.searchsorted(s_acc, pos), 1, len(sh) - 1))
            pt = sh[i - 1] + (sh[i] - sh[i - 1]) * (pos - s_acc[i - 1]) / max(seg[i - 1], 1e-6)
            td = (sh[i] - sh[i - 1]) / max(seg[i - 1], 1e-6)
            n = C["whorl"]
            for j in range(n):
                side = (-1) ** (k + j) if n < 3 else 1
                ang = np.arctan2(td[1], td[0]) + (side * rng.uniform(0.7, 1.5) if n < 3 else 2 * np.pi * j / n + k + rng.normal(0, 0.3))
                cand.append((pt, ang, tint))
            k += 1
            pos += C["node"] * L0 * rng.uniform(0.8, 1.2)
        ang0 = np.arctan2(*(sh[-1] - sh[-2])[::-1])
        for j in range(C["tip"]):
            cand.append((sh[-1], ang0 + (j - (C["tip"] - 1) / 2) * 1.1 + rng.normal(0, 0.2), tint))
    for sh in shoots:  # twigs behind the leaves
        dr.line([tuple(p) for p in sh], fill=twig, width=4)
    # take candidates in random order until the clump area is covered to C["cover"]
    m = 4
    cov = Image.new("L", (S // m, S // m), 0)
    cdr = ImageDraw.Draw(cov)
    yy, xx = np.mgrid[0:S // m, 0:S // m] * m
    area = ((xx - S * 0.5) / (0.42 * S)) ** 2 + ((yy - S * 0.47) / (0.42 * S)) ** 2 < 1
    leaves = []
    for ci in rng.permutation(len(cand)):
        c, ang, tint = cand[ci]
        d = np.array([np.cos(ang), np.sin(ang)]) + [0, C["droop"]]  # image y down: leaves hang
        d /= np.linalg.norm(d)
        L = L0 * rng.uniform(0.75, 1.15)
        W = L * C["wl"] * rng.uniform(0.6, 1.0)  # tilted leaves look narrower
        stalk = c + d * L * C["petiole"] * rng.uniform(0.6, 1.2)
        tip = stalk + d * L
        lo, hi = np.minimum(stalk, tip) - W / 2, np.maximum(stalk, tip) + W / 2
        if (lo < margin).any() or (hi > S - margin).any():  # keep every leaf inside the cell (no straight cut edges)
            continue
        R = np.array([[d[0], -d[1]], [d[1], d[0]]])
        pts = stalk + (shape * [L, W]) @ R.T
        cdr.polygon([tuple(p / m) for p in pts], fill=255)
        leaves.append((rng.random(), c, stalk, d, L, W, 0, tint))
        if (np.asarray(cov)[area] > 127).mean() >= C["cover"]:
            break
    leaves.sort(key=lambda t: t[0])
    centre_all = np.array([S * 0.5, S * 0.5])
    for z, c, stalk, d, L, W, ri, tint in leaves:
        dr.line([tuple(c), tuple(stalk)], fill=twig, width=3)
        mid = stalk + d * L * 0.5
        height = 1 - mid[1] / S  # higher in the card: lighter
        outer = np.clip(np.linalg.norm(mid - centre_all) / (0.4 * S), 0, 1) ** 1.5  # the clump's edge: lighter
        light = 0.52 + C["contrast"] * (0.34 * (z - 0.5) + 0.22 * (height - 0.5) + 0.16 * (outer - 0.5)) + rng.normal(0, 0.035)
        light = float(np.clip(light * (0.68 if shaded else 1.0), 0, 0.88))
        col = dk + (lt - dk) * light
        if tint:
            col = col * 0.55 + acc * 0.45
        if shaded:
            col = col * [0.9, 0.95, 1.0]  # sky-lit shade is a little bluer
        R = np.array([[d[0], -d[1]], [d[1], d[0]]])
        pts = stalk + (shape * [L, W]) @ R.T
        dr.polygon([tuple(p) for p in pts], fill=tuple(int(x) for x in np.clip(col, 0, 255)) + (255,))
        # the half turned to the light a little lighter, a pale midrib: low contrast, so it reads as a leaf, not noise
        side = 1.0 if d[0] < 0 else -1.0  # half facing up
        hs = shape[shape[:, 1] * side >= -0.02]
        lit_col = np.clip(col * 1.08 + 6, 0, 255)
        dr.polygon([tuple(p) for p in stalk + (np.r_[hs, [[1.0, 0.0], [0.0, 0.0]]] * [L * 0.97, W * 0.97]) @ R.T],
                   fill=tuple(int(x) for x in lit_col) + (255,))
        rib = np.clip(col * 1.12 + 10, 0, 255)
        dr.line([tuple(stalk + d * L * 0.04), tuple(stalk + d * L * 0.85)], fill=tuple(int(x) for x in rib) + (255,), width=3)
    im = im.resize((S // 2, S // 2), Image.LANCZOS)
    a = np.asarray(im).astype(float)
    # bleed colour into transparent pixels so mip-maps don't fringe dark
    from PIL import ImageFilter
    rgb, al = a[..., :3], a[..., 3:] / 255
    blur_rgb = np.asarray(Image.fromarray((rgb * al).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float)
    blur_a = np.asarray(Image.fromarray((al[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), float)[..., None] / 255
    fill = blur_rgb / np.maximum(blur_a, 1e-3)
    rgb = np.where(al > 0.5, rgb, fill)
    return np.dstack([np.clip(rgb, 0, 255), a[..., 3]]).astype(np.uint8)


def clump_atlas(kind: str, seed: int = 0) -> Image.Image:
    """2x2 leaf atlas for the big-leaf kinds (CLUMP_LEAVES): cells 0, 1 sunlit clumps, cells 2, 3 shaded clumps.
    Same layout as treegen.leaf_atlas (cells 0, 1 in the bottom row of the image: card v runs upwards)."""
    cells = [_clump_cell(kind, seed * 10 + k, k in SHADE_CELLS) for k in range(4)]
    return Image.fromarray(np.vstack([np.hstack(cells[2:]), np.hstack(cells[:2])]), "RGBA")


# ---------------------------------------------------------------- mesh reuse plan

TOL = {"cb": 0.06, "clear": 0.08, "aspect": 0.25, "xy": 0.12, "lean": 0.03, "density": 0.12}
QUANT = {"cb": 0.05, "clear": 0.05, "aspect": 0.2, "xy": 0.2, "lean": 0.04, "density": 0.25, "height": 0.5}


@dataclass
class Plan:
    family: str  # mesh family; mesh key = f"{family}/v{variant}"
    nvar: int
    params: object  # TreeParams / ShrubParams of variant 0 (seed = variant)
    dims: dict  # the instance's own height, wx, wy (scale = dims / mesh ref)
    rot_free: bool
    rot_choices: tuple  # when not free: allowed rotations (deg)
    shared: bool

    def params_for(self, variant):
        return replace(self.params, seed=int(variant))


def _q(x, step):
    return round(round(x / step) * step, 4)


def plan(p: TreeParams | ShrubParams) -> Plan:
    """Which mesh an instance uses (module doc: shared preset mesh or dedicated quantised one)."""
    r = resolve(p)
    F = r.P.form
    ref = resolve(type(p)(preset=p.preset))
    dims = {"height": r.H, "wx": r.wx, "wy": r.wy}
    shrub = isinstance(p, ShrubParams)
    crown, crown0 = (r.H, ref.H) if shrub else (max(r.H - r.CB, 0.2), max(ref.H - ref.CB, 0.2))
    aspect = (r.wx + r.wy) / 2 / crown
    aspect0 = (ref.wx + ref.wy) / 2 / crown0
    lxy = np.log(r.wx / r.wy)
    same_discrete = (r.shape == ref.shape and r.stems == ref.stems and r.limbs == ref.limbs and r.foliage == ref.foliage
                     and r.bark == ref.bark and abs(r.density - 1) <= TOL["density"] and r.clipped == ref.clipped)
    shared = (same_discrete and abs(np.log(aspect / aspect0)) <= TOL["aspect"] and abs(lxy) <= TOL["xy"]
              and (shrub or (abs(r.CB / r.H - ref.CB / ref.H) <= TOL["cb"] and abs(r.T / r.H - ref.T / ref.H) <= TOL["clear"]
                             and r.lean / r.H <= TOL["lean"])))
    if shared:
        base = type(p)(preset=p.preset)
        return Plan(r.preset, 3, base, dims, True, (), True)
    # dedicated: quantised proportions at the instance's height
    Hq = max(QUANT["height"], _q(r.H, QUANT["height"]))
    a_q = float(np.exp(_q(np.log(aspect / aspect0), QUANT["aspect"]))) * aspect0
    lxy_q = _q(lxy, QUANT["xy"])
    dens = max(0.25, _q(r.density, QUANT["density"]))
    if shrub:
        w = a_q * Hq
        wx, wy = w * np.exp(lxy_q / 2), w * np.exp(-lxy_q / 2)
        gp = replace(p, height=Hq, width=(round(wx, 3), round(wy, 3)), axis=0.0, density=dens, colour=None, seed=0)
        lean_q = 0.0
        tag = f"a{a_q:.2f}_q{lxy_q:.1f}_d{dens:.2f}_s{r.stems}_{_shape_tag(r.shape)}_{r.foliage}_{'c' if r.clipped else 'n'}_h{Hq}"
    else:
        cbf = _q(r.CB / r.H, QUANT["cb"])
        ctf = _q(r.T / r.H, QUANT["clear"])
        crown_q = Hq * (1 - cbf)
        w = a_q * crown_q
        wx, wy = w * np.exp(lxy_q / 2), w * np.exp(-lxy_q / 2)
        lean_q = _q(r.lean / r.H, QUANT["lean"]) * Hq
        # lean direction relative to the crown axis, to 45 deg (elliptical crown) or along +x (round crown)
        rel = _q((r.lean_dir - r.axis) % 360, 45) % 360 if abs(lxy_q) > 0 and lean_q > 0 else 0.0
        gp = replace(p, height=Hq, crown_base=round(cbf * Hq, 3), crown_height=None, clear_trunk=round(ctf * Hq, 3),
                     crown_width=(round(wx, 3), round(wy, 3)), crown_axis=0.0, lean=round(lean_q, 3), lean_dir=rel, density=dens,
                     colour=None, seed=0)
        tag = (f"cb{cbf:.2f}_ct{ctf:.2f}_a{a_q:.2f}_q{lxy_q:.1f}_l{lean_q / Hq:.2f}r{rel:.0f}_d{dens:.2f}_s{r.stems}_L{r.limbs}_"
               f"{_shape_tag(r.shape)}_{r.foliage}_{r.bark}_h{Hq}")
    if abs(lxy_q) > 0:
        rot_free, choices = False, (r.axis % 360, (r.axis + 180) % 360)
    elif lean_q > 0:
        rot_free, choices = False, (r.lean_dir % 360,)
    else:
        rot_free, choices = True, ()
    return Plan(f"{r.preset}~{tag}", 2, gp, dims, rot_free, choices, False)


def _shape_tag(shape):
    return shape if isinstance(shape, str) else f"env{zlib.crc32(repr(shape).encode()) % 10000}"


def make(params):
    """make_tree or make_shrub by parameter type."""
    return make_shrub(params) if isinstance(params, ShrubParams) else make_tree(params)


def triangles(plant) -> dict:
    return {k: len(v[2]) for k, v in plant["parts"].items()}
