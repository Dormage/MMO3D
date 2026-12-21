"""Version C ground generator: everything from the v2 recognition layers (models/data/layers/*.json).

    Vocabulary (which surface / line types exist, their priority, the old-town stone parameters):
    p3d/variant_c/vocab.py; a type it does not know is an error (mat_key), never a silent default.

    kerbs.json     -> kerb runs with simple rounded profiles per type (the layer's `profiles`), heights per section,
                      ~1 m ramps where the height changes (KerbRun), sunken edging stones and dividers, no kerb on
                      `no_kerb_edges`; the runs' strips are cut out of the surfaces
    surfaces.json  -> regions in a priority order, the small gaps left by outline smoothing given to their
                      neighbours (roads first: roads are generous and cut at the kerbs); asphalt as a patchwork
                      (every asphalt_patch its own colour and aggregate class, sealed joints along its cut edges),
                      paths, pavers, grass pavers, ragged grass borders, dirt, bushes as volumes over mulch; grass
                      with patchy vertex colour and 3D tufts (alpha-masked crossed cards), denser and leaning out
                      along its ragged edges; old-town stone (slabs, sawn slabs, bands, sett paving) laid in
                      courses along the region's course_deg; the layer's "lines" (sett lines, stone bands, drainage
                      channels, slot drains) cut out of the regions under them and laid along the line
    markings.json  -> flat paint draped on the ground triangles 1 mm up (p3d.paint), never on kerbs, grass or
                      footways (cycle markings stay on cycle paths); covers, grates, valves, cracks and patch joints
                      as decals
    furniture.json -> street furniture (p3d.furniture) on the built surface; signs.json instances

Colours are daylight colours from the layers; textures are generated.
"""
from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import substring, unary_union

from .. import paint as PT
from ..groundgen import clean, wobble
from ..semantics import region_use
from . import tex as T
from . import structures as ST
from .vocab import FOOTWAY_TYPES, GRASSY, HARD, LINE_TYPES, OLDTOWN, PRIORITY, STRUCTURE_MATERIALS, SURFACE_TYPES  # noqa: F401
from .gen import blob, brighten, polys
from .kitb import Noise, lin
from .kitc import GroundC, KerbRun

# --- materials: generator, tile size (m) ---------------------------------------------------------------------
MATS = {
    "asph_fine": (lambda: T.asphalt("fine", seed=41), 1.5),
    "worn_footway": (T.worn_footway, 2.4),
    "patch_seal": (T.patch_seal, (0.96, 0.06)),
    "asph_medium": (lambda: T.asphalt("medium", seed=43), 1.5),
    "asph_coarse": (lambda: T.asphalt("coarse", seed=45), 1.5),
    "asph_vcoarse": (lambda: T.asphalt("vcoarse", seed=47), 1.5),
    "grass_lawn": (lambda: T.blades(1024, 1.0, count=32000, ground=(66, 84, 40), seed=3, clover=0.2), 1.0),
    "grass_rough": (lambda: T.blades(1024, 1.5, count=34000, straw=0.22, clover=0.35, soil=0.04, seed=4), 1.5),
    "setts": (lambda: T.setts(rows=7, joint_mm=14, base=(196, 192, 188), joint=(58, 56, 58)), 1.0),
    "pavers": (lambda: T.pavers_grass(cells=8, rib_frac=0.36, concrete=(176, 170, 154), overgrow=0.0, cover=0.45), 1.2),
    "concrete": (lambda: T.concrete(), 2.0),
    "blocks": (lambda: T.blocks(), 1.2),
    "red": (lambda: T.granules(), 1.0),
    "gravel": (lambda: T.gravel(), 1.5),
    "dirtgrass": (lambda: T.dirt_grass(), 1.5),
    "soil": (lambda: T.soil(), 1.0),
    "mulch": (lambda: T.mulch(), 1.0),
    "flat": (lambda: T.flat((150, 150, 150)), 4.0),
    "kerb_concrete": (lambda: T.kerb(), 1.0),
    "kerb_granite": (lambda: T.granite(), 1.0),
    "veg_bush": (lambda: T.foliage(), 0.8),
    # old town (parameters: vocab.OLDTOWN, measured on Titov trg); tile (u, v) m where not square
    "stone_slabs": (lambda: T.stone_slabs(n=2048, tile_m=7.2, **_slab_args("stone_slabs"), base=(172, 167, 158), seed=81), 7.2),
    "stone_slabs_sawn": (lambda: T.stone_slabs(n=1024, tile_m=2.7, **_slab_args("stone_slabs_sawn"), base=(172, 174, 174),
                                               seed=83), 2.7),
    "stone_band": (lambda: T.stone_slabs(n=1024, tile_m=4.8, course_m=(0.22, 0.24, 0.26), length_m=OLDTOWN["stone_band"]["length_m"],
                                         joint_mm=8, base=(214, 212, 204), joint_dark=0.62, joint_light=1.0, light_joints=0.1,
                                         tone_sd=0.03, warm=0.1, cool=0.1, dark=0.0, spread=0.25, wobble_mm=4, split=0.04,
                                         crack=0.08, wear=0.4, patch=0.0, stains=0.05, seed=87), 4.8),
    "sett_paving": (lambda: T.sett_mortar(n=1024, tile_m=1.05, **_sett_args()), 1.05),
    "line_setts": (lambda: T.sett_mortar(n=128, tile_m=1.05, rows=OLDTOWN["sett_line"]["rows"], width_m=LINE_TYPES["sett_line"]["width"],
                                         **_sett_args()), (1.05, LINE_TYPES["sett_line"]["width"])),
    "line_setts1": (lambda: T.sett_mortar(n=96, tile_m=1.05, rows=1, width_m=LINE_TYPES["sett_line_single"]["width"],
                                          **_sett_args()), (1.05, LINE_TYPES["sett_line_single"]["width"])),
    "line_band": (lambda: T.stone_band(n=128, tile_m=4.0, width_m=LINE_TYPES["stone_band"]["width"],
                                       length_m=OLDTOWN["stone_band"]["length_m"]), (4.0, LINE_TYPES["stone_band"]["width"])),
    "line_drain": (lambda: T.drain_channel(n=256, tile_m=3.0, width_m=LINE_TYPES["drain_channel"]["width"],
                                           unit_m=OLDTOWN["drain_channel"]["unit_m"], slots=OLDTOWN["drain_channel"]["slots"],
                                           grate_every=OLDTOWN["drain_channel"]["grate_every"]),
                   (3.0, LINE_TYPES["drain_channel"]["width"])),
    "line_slot": (lambda: T.slot_drain(n=64, tile_m=2.0, width_m=LINE_TYPES["slot_drain"]["width"]), (2.0, LINE_TYPES["slot_drain"]["width"])),
}
# raised structures (structures layer, p3d/variant_c/structures.py; vocab.STRUCTURE_MATERIALS): only registered when a
# model has structures, so models without them build exactly as before
STRUCT_MATS = {
    "struct_ashlar": (lambda: T.stone_slabs(n=1024, tile_m=2.4, course_m=(0.24, 0.32, 0.42), length_m=(0.45, 0.8, 1.2),
                                            spread=0.25, joint_mm=6, base=(206, 202, 192), joint_dark=0.78, joint_light=1.06,
                                            light_joints=0.7, tone_sd=0.04, warm=0.3, cool=0.15, dark=0.0, wobble_mm=3,
                                            split=0.03, crack=0.06, wear=0.7, patch=0.0, stains=0.08, seed=93), 2.4),
    "struct_tread": (lambda: T.stone_slabs(n=1024, tile_m=2.4, course_m=(0.3, 0.4, 0.5), length_m=(0.7, 1.1, 1.5),
                                           spread=0.2, joint_mm=6, base=(204, 200, 190), joint_dark=0.7, joint_light=1.05,
                                           light_joints=0.5, tone_sd=0.04, warm=0.3, cool=0.15, dark=0.0, wobble_mm=3,
                                           split=0.05, crack=0.1, wear=1.0, patch=0.0, stains=0.12, seed=95), 2.4),
    "struct_rubble": (lambda: T.rubble(n=1024, tile_m=2.0, seed=97), 2.0),
    "struct_plaster": (lambda: T.plaster(n=512, tile_m=2.0, seed=99), 2.0),
    "struct_concrete": (lambda: T.concrete(broom=False, seed=101), 2.0),
    "struct_granite": (lambda: T.granite(), 1.0),
}
def _slab_args(kind):
    o = OLDTOWN[kind]
    return {k: v for k, v in o.items() if k != "colour"}


def _sett_args():
    o = OLDTOWN["sett_line"]
    return {k: o[k] for k in ("sett_m", "mortar_m", "granite", "mortar", "corner", "speckle", "corner_mm", "edge_mm",
                              "spalls", "tilt")}


# what each material is (p3d.semantics): surface class, role, physical surface -> the GLB's material extras
SEM = {
    "asph_fine": ("asphalt", "base", "asphalt"), "asph_medium": ("asphalt", "base", "asphalt"),
    "worn_footway": ("asphalt", "base", "asphalt"), "patch_seal": ("asphalt", "base", "asphalt"),
    "asph_coarse": ("asphalt", "base", "asphalt"), "asph_vcoarse": ("asphalt", "base", "asphalt"),
    "grass_lawn": ("grass_lawn", "base", "grass"), "grass_rough": ("grass_rough", "base", "grass"),
    "setts": ("setts", "base", "stone"), "pavers": ("grass_pavers", "base", "concrete"), "concrete": ("concrete", "base", "concrete"),
    "blocks": ("pavers", "base", "concrete"), "red": ("paving_red", "base", "gravel"), "gravel": ("gravel", "base", "gravel"),
    "dirtgrass": ("grass_dirt", "base", "soil"), "soil": ("soil", "base", "soil"), "mulch": ("mulch", "base", "soil"),
    "flat": ("concrete", "base", "concrete"), "kerb_concrete": ("kerb_concrete", "base", "concrete"),
    "kerb_granite": ("kerb_granite", "base", "stone"), "veg_bush": ("foliage_mass", "object", "foliage"),
    "veg_tuft": ("grass_tuft", "object", "grass"),
    "stone_slabs": ("stone_slabs", "base", "stone"), "stone_slabs_sawn": ("stone_slabs_sawn", "base", "stone"),
    "stone_band": ("stone_band", "base", "stone"), "sett_paving": ("sett_mortar", "base", "stone"),
    "line_setts": ("sett_mortar", "base", "stone"), "line_setts1": ("sett_mortar", "base", "stone"),
    "line_band": ("stone_band", "base", "stone"),
    "line_drain": ("drain_channel", "base", "stone"), "line_slot": ("drain_channel", "base", "stone"),
    "struct_ashlar": ("stone_ashlar", "object", "stone"), "struct_tread": ("stone_steps", "base", "stone"),
    "struct_rubble": ("stone_wall", "object", "stone"), "struct_plaster": ("plaster", "object", "concrete"),
    "struct_concrete": ("concrete", "object", "concrete"), "struct_granite": ("stone_ashlar", "object", "stone"),
}
OLDTOWN_MATS = {"stone_slabs", "stone_slabs_sawn", "stone_band", "sett_paving", "line_setts", "line_setts1", "line_band",
                "line_drain", "line_slot"}
# materials laid with their own uv (course directions, along lines, round the roundabout), not the world grid
FIT_UV = {"setts", "kerb_concrete", "kerb_granite", "stone_slabs", "stone_slabs_sawn", "stone_band", "sett_paving",
          "line_setts", "line_setts1", "line_band", "line_drain", "line_slot", "patch_seal"} | set(STRUCT_MATS)
COURSED = ("setts", "stone_slabs", "stone_slabs_sawn", "stone_band", "sett_paving")  # laid in courses: course_deg
# old stone: worn but not glossy (round 1 at 0.62-0.72 caught a pale blue sky sheen over the whole square in the checks)
# Dec 2026: the worn grey limestone stays matte (little sheen even where it is polished by feet); the pale Istrian
# limestone of the bands, borders and pale (honed) zones is smoother and catches the light (HONED below).
ROUGH = {"kerb_granite": 0.75, "asph_fine": 0.82, "veg_bush": 0.8, "stone_slabs": 0.95, "stone_slabs_sawn": 0.92,
         "stone_band": 0.5, "line_band": 0.5, "sett_paving": 0.85, "line_setts": 0.85, "line_setts1": 0.85, "line_drain": 0.8, "line_slot": 0.6}
LUMA_ONLY = {"pavers", "mulch", "dirtgrass"}
CELL = {"asph_fine": 0.8, "asph_medium": 0.8, "asph_coarse": 0.8, "asph_vcoarse": 0.8, "grass_lawn": 1.2, "grass_rough": 1.2,
        "setts": 0.8, "flat": 4.0, "stone_slabs": 0.8, "stone_slabs_sawn": 0.8, "stone_band": 0.8, "sett_paving": 0.8}
ASPH = ("asph_fine", "asph_medium", "asph_coarse", "asph_vcoarse")
TONE = {"grass_lawn": [(0.035, 3.0), (0.02, 1.0), (0.012, 0.4)], "grass_rough": [(0.09, 2.2), (0.08, 0.8), (0.05, 0.35)],
        "worn_footway": [(0.02, 2.4), (0.029, 0.72)],
        "setts": [(0.04, 3.0)], "pavers": [(0.03, 2.0)], "dirtgrass": [(0.08, 1.2), (0.05, 0.4)], "flat": [],
        # old stone: broad weathering and damp patches (the slabs' own tones are in the texture)
        # (round 5: 0.07 / 0.04 made broad dark blotches the photos do not show; the sawn and band entries were lost
        # inside this comment before)
        "stone_slabs": [(0.03, 7.0), (0.02, 2.5)], "stone_slabs_sawn": [(0.03, 5.0)], "stone_band": [(0.03, 4.0)],
        "sett_paving": [(0.04, 3.0)]}
for _k in ASPH:
    TONE[_k] = [(0.03, 4.0), (0.02, 1.5)]
# priority (earlier types win where outlines overlap), GRASSY, HARD: p3d/variant_c/vocab.py
# sunlit asphalt against road paint in the photos is ~0.65 of the paint; the layer's samples render ~0.75
ASPH_SCALE = {"asphalt_road": 0.86, "asphalt_patch": 0.86, "asphalt_path": 0.92}


# Finish of a stone_slabs / stone_slabs_sawn region: "worn" (the grey, weathered old slabs: matte, laid proud of
# their joints as geometry, PROUD) or "honed" (pale Istrian limestone in front of the cathedral and the loggia:
# smoother, shinier, flatter joints). The region's "finish" decides, else its colour: honed from a mean of
# HONED_LUMA (Titov trg tiles: grey square 133-143, pale aprons 170-176).
HONED_LUMA = 160
HONED = {"wear": 0.3, "tilt": 0.05, "corner_mm": 10, "edge_mm": 1.5, "spalls": 0.3, "crack": 0.08, "stains": 0.06,
         "patch": 0.0, "relief_scale": 0.45}
HONED_ROUGH = 0.5
# Worn old slabs as geometry, like the campanile's ashlar (p3d/masonry.facing): each slab's top at the surveyed grade,
# its joints sunk `depth_m` below it, its arris rounded over `arris_m`, each slab a little off level (`tilt`).
PROUD = {"depth_m": 0.014, "arris_m": (0.022, 0.045), "tilt": 0.004, "offset_m": 0.0012}


def stone_finish(r):
    """"honed" or "worn" for a stone_slabs / stone_slabs_sawn region, else None."""
    if r.get("type") not in ("stone_slabs", "stone_slabs_sawn"):
        return None
    if r.get("finish") in ("honed", "worn"):
        return r["finish"]
    c = np.asarray(r.get("colour") or (150, 150, 150), float)
    return "honed" if float(c @ [0.299, 0.587, 0.114]) >= HONED_LUMA else "worn"


# Per-region slab sizes: a stone_slabs / stone_slabs_sawn region may carry "course_m" and / or "length_m" (min,
# median, max m, measured on the ground view) where its zone differs from vocab.OLDTOWN (Titov trg: west half
# 0.4-0.6 m courses of ~1.7:1 slabs, east half wider courses of near-square slabs). Each distinct set is its own
# material "<type>__<tag>" (same look, semantics and uv rules as the type, its own texture).
SLAB_SIZE_KEYS = ("course_m", "length_m")


def slab_variant(r):
    """The material key of a region's own slab sizes, or None."""
    if r.get("type") not in ("stone_slabs", "stone_slabs_sawn"):
        return None
    honed = stone_finish(r) == "honed"
    if not r.get("groove_mm") and not honed and not any(k in r for k in SLAB_SIZE_KEYS):
        return None
    o = {k: [round(float(x), 3) for x in r[k]] for k in SLAB_SIZE_KEYS if k in r}
    if r.get("groove_mm"):
        o["groove_mm"] = float(r["groove_mm"])
    if honed:
        o["finish"] = "honed"
    return r["type"] + "__" + format(zlib.crc32(json.dumps(o, sort_keys=True).encode()), "08x")


def add_slab_variants(regions, materials):
    """materials plus one entry per distinct per-region slab size set (registered in the lookup tables)."""
    global COURSED
    out = dict(materials)
    for r in regions:
        key = slab_variant(r)
        if key is None or key in out:
            continue
        base = r["type"]
        args = {**_slab_args(base), **{k: tuple(float(x) for x in r[k]) for k in SLAB_SIZE_KEYS if k in r}}
        args["groove_mm"] = float(r.get("groove_mm", 0))
        honed = stone_finish(r) == "honed"
        if honed:
            args.update(HONED)
        tile = MATS[base][1]
        b = (172, 167, 158) if base == "stone_slabs" else (172, 174, 174)
        seed = 81 if base == "stone_slabs" else 83
        n = 2048 if base == "stone_slabs" else 1024
        out[key] = ((lambda a=args, t=tile, b=b, sd=seed, n=n: T.stone_slabs(n=n, tile_m=t, **a, base=b, seed=sd)), tile)
        for table in (SEM, ROUGH, CELL, TONE):
            if base in table:
                table[key] = table[base]
        if honed:
            ROUGH[key] = HONED_ROUGH
            FINISH[key] = "honed"
        FIT_UV.add(key)
        OLDTOWN_MATS.add(key)
        COURSED = tuple(COURSED) + (key,)
    return out


# finish of a material variant ("honed"), for its GLB tags (p3d.ground_finishes)
FINISH = {}
TEX_REV = 7  # bump when an old-town / structure texture generator changes (round 5: worn edges, tex._worn)


def _param_tag(key):
    """Cache tag of the measured-parameter materials: changing vocab.OLDTOWN / LINE_TYPES or TEX_REV makes new
    textures."""
    if key not in OLDTOWN_MATS and key not in STRUCT_MATS:
        return ""
    return "_" + format(zlib.crc32(json.dumps([OLDTOWN, LINE_TYPES, TEX_REV], sort_keys=True, default=str).encode()), "08x")


def load_tex(key, cache: Path, materials=MATS):
    cache.mkdir(parents=True, exist_ok=True)
    name = key + _param_tag(key)
    jp, hp, mp = cache / f"{name}.jpg", cache / f"{name}_h.npy", cache / f"{name}.json"
    if jp.exists() and hp.exists() and mp.exists():
        im = Image.open(jp)
        im.load()
        im.info["height"] = np.load(hp).astype(np.float32)
        meta = json.loads(mp.read_text())
        im.info["relief"] = meta["relief"]
        if "slabs" in meta:
            im.info["slabs"] = meta["slabs"]
        return im
    im = materials[key][0]()
    im.convert("RGB").save(jp, quality=90)
    np.save(hp, np.asarray(im.info["height"], np.float16))
    meta = {"relief": im.info["relief"]}
    if "slabs" in im.info:
        meta["slabs"] = im.info["slabs"]
    mp.write_text(json.dumps(meta))
    return load_tex(key, cache, materials)


def asph_class(r):
    """Aggregate class from the layer's words: the region's 'roughness', else the first keyword in its texture."""
    txt = str(r.get("roughness") or r.get("texture") or "").lower()
    keys = [("vcoarse", ("very coarse", "11-16", "open-graded")), ("coarse", ("coarse", "8-11", "ravelled")),
            ("medium", ("fine-medium", "medium", "6-8", "8 mm", "dense")), ("fine", ("fine", "4-6", "smooth", "fresh"))]
    best, at = "medium", 10 ** 6
    for cls, words in keys:
        for w in words:
            i = txt.find(w)
            if 0 <= i < at:
                best, at = cls, i
    return best


class UnknownSurface(ValueError):
    pass


def mat_key(r):
    """The material of a surfaces.json region from its type (p3d/variant_c/vocab.py SURFACE_TYPES). An unknown type
    raises UnknownSurface (it used to become fine asphalt silently)."""
    t, c = r["type"], r.get("colour", (150, 150, 150))
    if t in ("asphalt_road", "asphalt_patch"):
        return "asph_" + asph_class(r)
    if t == "asphalt_path":
        return "asph_fine"
    if t == "grass":
        return "grass_lawn" if c[1] - (c[0] + c[2]) / 2 > 30 else "grass_rough"
    if t in ("concrete", "concrete_steps", "kerb"):
        return "concrete"
    if t == "paving":
        return "red"
    if t in ("grass_border", "dirt_grass"):
        return "dirtgrass"
    if t == "dirt":
        return "gravel"
    if t == "bare_soil":
        return "soil"
    if t == "grass_pavers":
        return "pavers"
    if t == "concrete_pavers":
        return "blocks"
    if t == "setts":
        return "setts"
    if t == "bushes":
        return "mulch"
    if t == "under_building":
        return "flat"
    if t == "planted_bed":
        return "soil"
    if t in ("stone_slabs", "stone_slabs_sawn", "stone_band", "sett_paving"):
        return t
    raise UnknownSurface(f"surface {r.get('id')}: type {t!r} is not in the generator's vocabulary "
                         f"(p3d/variant_c/vocab.py SURFACE_TYPES: {', '.join(SURFACE_TYPES)})")


def region_material(r, materials=None):
    """The region's material key: its ground_material if set (must be a generator material), else mat_key."""
    m = r.get("ground_material")
    v = slab_variant(r)
    if v and not m and v in (materials or MATS):
        return v
    if m:
        if m not in (materials or MATS):
            raise UnknownSurface(f"surface {r.get('id')}: ground_material {m!r} is not a generator material "
                                 f"(genc.MATS: {', '.join(materials or MATS)})")
        return m
    return mat_key(r)


def course_deg(r, layer=None, geom=None):
    """Direction the courses of a stone region run (degrees from the frame's a axis towards b): the region's
    course_deg, else the layer's top-level course_deg, else the long side of the region's minimum rectangle."""
    if r.get("course_deg") is not None:
        return float(r["course_deg"])
    if layer is not None and layer.get("course_deg") is not None:
        return float(layer["course_deg"])
    g = geom if geom is not None else Polygon(r["outline"])
    q = np.asarray(g.minimum_rotated_rectangle.exterior.coords)[:3]
    e0, e1 = q[1] - q[0], q[2] - q[1]
    e = e0 if np.hypot(*e0) >= np.hypot(*e1) else e1
    return float(np.degrees(np.arctan2(e[1], e[0])) % 180.0)


def course_uv(deg, tile, origin=(0.0, 0.0)):
    """uv in texture repeats for a region laid in courses running along `deg` (frame degrees)."""
    t = np.radians(deg)
    d, n = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
    tu, tv = (tile, tile) if np.isscalar(tile) else tile
    o = np.asarray(origin, float)

    def f(P):
        Q = np.asarray(P, float) - o
        return np.c_[Q @ d / tu, Q @ n / tv]
    return f


def line_uv(L, width, tile):
    """uv of a line feature: u along the line (texture repeats; the along scale follows the width so setts stay
    square), v across 0..1 over the full width (the texture's nominal width)."""
    tu, tv = tile
    tu_eff = tu * width / tv

    def f(P):
        P = np.asarray(P, float)
        pts = shapely.points(P)
        s = shapely.line_locate_point(L, pts)
        foot = shapely.get_coordinates(shapely.line_interpolate_point(L, s))
        a = shapely.get_coordinates(shapely.line_interpolate_point(L, np.maximum(s - 0.02, 0)))
        b = shapely.get_coordinates(shapely.line_interpolate_point(L, np.minimum(s + 0.02, L.length)))
        t = b - a
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
        d = t[:, 0] * (P[:, 1] - foot[:, 1]) - t[:, 1] * (P[:, 0] - foot[:, 0])
        return np.c_[s / tu_eff, np.clip(0.5 + d / width, 0.0, 1.0)]
    return f


def through_edge(line, width, extent):
    """Continue an inlay's construction line only where it reaches a tile cut.

    A flat cap through an oblique endpoint leaves a triangle of bare pavement.
    The original centreline remains authoritative for texture phase and review.
    """
    pts = np.array(line.coords)
    if line.is_closed:
        return line
    for end, other in [(0, 1), (-1, -2)]:
        outward = pts[end] - pts[other]
        length = np.linalg.norm(outward)
        if length < 1e-8:
            continue
        outward /= length
        for edge, bound in enumerate(extent.bounds):
            axis = edge % 2
            component = outward[axis] * (-1 if edge < 2 else 1)
            if component > 0.1 and abs(pts[end, axis] - bound) < 0.001:
                pts[end] += outward * (width / 2 + 0.001) / component
                break
    return LineString(pts)


def line_strips(sf, E, strips):
    """The surfaces layer's lines as strips (flat ends, mitred corners): [(line item, LineString, width, strip)],
    earlier LINE_TYPES first; each minus the kerb strips and the lines before it."""
    out, taken = [], strips
    items = sorted(sf.get("lines", []), key=lambda ln: list(LINE_TYPES).index(ln["type"]) if ln["type"] in LINE_TYPES else -1)
    for ln in items:
        if ln["type"] not in LINE_TYPES:
            raise UnknownSurface(f"line {ln.get('id')}: type {ln['type']!r} is not a line type (p3d/variant_c/vocab.py "
                                 f"LINE_TYPES: {', '.join(LINE_TYPES)})")
        spec = LINE_TYPES[ln["type"]]
        w = float(ln.get("width_m") or spec["width"])
        L = LineString([tuple(map(float, p[:2])) for p in ln["line"]])
        band = ln["type"] == "stone_band"
        if L.length < (0.01 if band else 0.2):
            continue
        path = through_edge(L, w, E) if band else L
        g = clean(path.buffer(w / 2, cap_style="flat", join_style="mitre", mitre_limit=3.0)).intersection(E)
        g = clean(g.difference(taken))
        if g.is_empty or g.area < 1e-3:
            continue
        out.append((ln, L, w, g))
        taken = clean(unary_union([taken, g]))
    return out


def seed_of(s):
    return zlib.crc32(str(s).encode()) % 997


def _mp(g):
    ps = polys(g)
    return MultiPolygon(ps) if len(ps) != 1 else ps[0]


# ================================================================================================================
SPIKE_W = 0.16  # m: surface parts narrower than this are given to their neighbours


def generate(frame, terrain, extent, layers, cache, report=None, furniture=True, tufts=True, bushes=True, tuft_budget=26000,
             materials=MATS, asphalt=None):
    """asphalt: None, or the keyword arguments of p3d.variant_c.asphalt.apply (e.g. {"strength": 1.4}): ASTRA's warm
    asphalt colours on the asphalt road/patch regions and the asphalt grime pass (overlay + crisp decals) at the end."""
    from . import asphalt as AS

    if asphalt is not None:
        layers = AS.asphalt_colours(layers)
    kb, sf, mk = layers["kerbs"], layers["surfaces"], layers["markings"]
    fu = layers.get("furniture")
    G = GroundC(frame, terrain, extent)
    G.mirrored = float(frame.u[0] * frame.v[1] - frame.u[1] * frame.v[0]) < 0  # b to the right of a: (a, b) windings flip in the world
    E = G.extent
    noise = Noise(extent, seed=5)
    rep = report if report is not None else {}
    materials = add_slab_variants(sf.get("regions", []), materials)
    plan = ST.Plan(layers.get("structures"))
    if plan.items:
        materials = {**materials, **STRUCT_MATS}
    texs = {k: load_tex(k, cache, materials) for k in materials}

    # --- kerb runs -------------------------------------------------------------------------------------------
    runs, strips = [], Polygon()
    order = sorted(kb["kerbs"], key=lambda k: k["raised"] == "none")  # raised kerbs first, then edging stones
    all_lines = {k["id"]: LineString(k["line"]) for k in kb["kerbs"] if len(k["line"]) > 1}
    for k in order:
        line = [tuple(map(float, p)) for p in k["line"]]
        L = LineString(line)
        if L.length < 0.3 or not L.intersects(E):
            continue
        run = KerbRun(k, kb.get("profiles", {}))
        if run.raised != "none" and not np.allclose(line[0], line[-1]):
            # a free end (inside the extent, no other kerb within 0.3 m) ends in a rounded end stone, not a cut
            ends = []
            for p in (line[0], line[-1]):
                P_ = Point(p)
                free = E.exterior.distance(P_) > 0.3 and all(
                    g.distance(P_) > 0.3 for i, g in all_lines.items() if i != k["id"])
                ends.append(free)
            run.round_ends = tuple(ends)
            run.end_r = min(0.35, L.length / 3)
        sp = clean(G.kerb_strip_c(run, line)).intersection(E)
        runs.append({"id": k["id"], "run": run, "line": line, "colour": k.get("colour", (172, 172, 166)),
                     "mat": "kerb_granite" if k.get("material") == "granite" else "kerb_concrete", "skip": strips, "strip": sp})
        strips = clean(unary_union([strips, sp]))
        if run.raised != "none":
            G.kerb_lines.append(L)
    if plan.items:  # raised structures: their built footprints are taken out of the surfaces like kerb strips
        strips = clean(unary_union([strips, clean(plan.cut).intersection(E)]))
        rep["structures_cut_m2"] = round(plan.cut.area, 2)
    G.strips = strips
    lines = line_strips(sf, E, strips)  # flush stone lines: cut out of the regions under them, laid along the line
    line_cut = clean(unary_union([g for *_, g in lines])) if lines else Polygon()
    rep["lines"] = len(lines)
    rep["kerb_runs"] = len(runs)
    rep["kerb_ramps"] = sum(len(r["run"].ramps) for r in runs)

    # raised zones: the roundabout island grass sits ~4 cm above its kerb top
    rbk = next((k for k in kb["kerbs"] if k["id"] == "rb_grass"), None)
    if rbk is not None:
        run = next(r["run"] for r in runs if r["id"] == "rb_grass")
        G.lift_zones.append((Polygon(rbk["line"]).buffer(-(run.secs[0]["tw"] - 0.006)), 0.04))
    G.index_lowered_edges(runs)

    # --- regions: priority, gaps, kerbs ------------------------------------------------------------------------
    regs = []
    for r in sf["regions"]:
        g = clean(shapely.make_valid(Polygon(r["outline"], r.get("holes") or [])).buffer(0)).intersection(E)
        if r["type"] == "kerb" and not r["id"].startswith("separator"):
            continue  # kerb tops are built from the kerbs layer; the gap goes to the neighbours
        if g.is_empty:
            continue
        use, use_src = region_use(r)  # the layer's "use", else a default from the type (p3d.semantics)
        regs.append({**r, "geom": clean(g), "use": use, "use_source": use_src, "src_id": r["id"]})
    regs.sort(key=lambda r: PRIORITY.index(r["type"]) if r["type"] in PRIORITY else len(PRIORITY))
    taken = Polygon()
    for r in regs:
        r["geom"] = clean(r["geom"].difference(taken))
        taken = clean(unary_union([taken, r["geom"]]))
    regs = [r for r in regs if not r["geom"].is_empty]
    merge = [p for r in regs if r["geom"].area < 0.05 for p in polys(r["geom"])]
    regs = [r for r in regs if r["geom"].area >= 0.05]
    gaps = clean(E.difference(unary_union([r["geom"] for r in regs] + [strips])))
    merge += polys(gaps)
    rep["gap_m2"] = round(sum(p.area for p in merge), 2)

    def give(piece, exclude=None):
        near = clean(piece.buffer(0.05))

        def overlap(g):
            try:
                return g.intersection(near).area
            except Exception:  # GEOS topology error on a near-degenerate ring: on a coarser grid
                import shapely
                return shapely.set_precision(g, 0.005).intersection(shapely.set_precision(near, 0.005)).area

        cand = [(r, overlap(r["geom"])) for r in regs if r is not exclude and r["geom"].intersects(near)]
        cand = [(r, a) for r, a in cand if a > 1e-6]
        if not cand:
            best = min((r for r in regs if r is not exclude), key=lambda r: r["geom"].distance(piece))
        else:
            roads = [(r, a) for r, a in cand if r["type"] == "asphalt_road"]
            best = max(roads or cand, key=lambda t: t[1])[0]
        best["geom"] = clean(unary_union([best["geom"], piece]))

    for piece in sorted(merge, key=lambda p: -p.area):
        if piece.area > 1e-6:
            give(piece)
    # each side of a raised kerb belongs to one surface: bands of 0.4 m either side take the dominant region
    moved = 0.0
    for L in G.kerb_lines:
        for s0 in np.arange(0, L.length, 2.0):
            sub = substring(L, s0, min(L.length, s0 + 2.0))
            if sub.length < 0.05:
                continue
            for sgn in (1, -1):
                band = clean(sub.buffer(sgn * 0.4, single_sided=True, cap_style="flat")).intersection(E)
                if band.area < 0.05:
                    continue
                inside = [(r, r["geom"].intersection(band).area) for r in regs if r["geom"].intersects(band)]
                inside = [(r, a) for r, a in inside if a > 1e-4]
                if len(inside) < 2:
                    continue
                best, ba = max(inside, key=lambda t: t[1])
                if ba < 0.6 * band.area:
                    continue  # a real boundary meets the kerb here (patch edge, crossing): keep it
                taken_band = band.intersection(unary_union([r["geom"] for r, _ in inside]))
                for r, a in inside:
                    if r is not best:
                        moved += a
                        r["geom"] = clean(r["geom"].difference(band))
                best["geom"] = clean(unary_union([best["geom"], taken_band]))
    rep["kerb_band_reassigned_m2"] = round(moved, 2)
    # road surface never lies on the raised side of a kerb: where the ground 0.5-1.2 m behind a kerb is one non-road
    # surface (footway, lawn ...), the road asphalt in the first 0.5 m behind it is given to that surface. Outlines
    # traced before a kerb was continued (tools.kerbjoin) or moved otherwise leave a road-level wedge behind the
    # kerb, built as a dark cliff against the lawn or footway.
    ROADS = ("asphalt_road", "asphalt_patch")
    behind = 0.0
    for kr in runs:
        if kr["run"].raised not in ("left", "right"):
            continue
        L = LineString(kr["line"])
        sgn = 1 if kr["run"].raised == "left" else -1
        for s0 in np.arange(0, L.length, 1.0):
            sub = substring(L, s0, min(L.length, s0 + 1.0))
            if sub.length < 0.05:
                continue
            try:
                near = clean(sub.buffer(sgn * 0.5, single_sided=True, cap_style="flat")).intersection(E)
                far = clean(sub.buffer(sgn * 1.2, single_sided=True, cap_style="flat").difference(
                    sub.buffer(sgn * 0.5, single_sided=True, cap_style="flat"))).intersection(E)
            except Exception:
                continue
            if far.area < 0.05:
                continue
            inside = [(r, r["geom"].intersection(far).area) for r in regs if r["geom"].intersects(far)]
            inside = [(r, a) for r, a in inside if a > 1e-4]
            if not inside:
                continue
            best, ba = max(inside, key=lambda t: t[1])
            if best["type"] in ROADS or best["type"] == "under_building" or ba < 0.6 * far.area:
                continue
            for r in regs:
                if r is best or r["type"] not in ROADS or not r["geom"].intersects(near):
                    continue
                part = clean(r["geom"].intersection(near))
                if part.area < 1e-4:
                    continue
                behind += part.area
                r["geom"] = clean(r["geom"].difference(near))
                best["geom"] = clean(unary_union([best["geom"], part]))
    rep["road_behind_kerbs_m2"] = round(behind, 2)
    for r in regs:
        r["geom"] = clean(r["geom"].difference(strips))
        if lines:
            r["geom"] = clean(r["geom"].difference(line_cut))
    # spikes and slivers: no surface keeps a point or a strip narrower than SPIKE_W (traced outlines, priority cuts
    # and kerb strips leave acute wedges where three things meet, e.g. lawn, road and a kerb end at an island nose;
    # built, they are sharp needles with dark gaps around them). An opening (shrink, grow back with mitred corners
    # up to ~70 degrees) finds them; each goes to the neighbour it touches most.
    spiked = 0.0
    for r in list(regs):
        g = r["geom"]
        if g.is_empty or g.area < 0.05:
            continue
        opened = clean(g.buffer(-SPIKE_W / 2, join_style="mitre").buffer(SPIKE_W / 2, join_style="mitre", mitre_limit=1.8))
        cut = clean(g.difference(opened))
        if cut.is_empty or cut.area < 1e-4:
            continue
        r["geom"] = clean(g.intersection(opened)) if not opened.is_empty else g
        for piece in polys(cut):
            if piece.area > 1e-5:
                spiked += piece.area
                give(piece, exclude=r)
    taken = Polygon()
    for r in regs:  # (a spike given to a neighbour never covers a kerb, nor another region)
        r["geom"] = clean((r["geom"].difference(line_cut) if lines else r["geom"]).difference(strips).difference(taken))
        taken = clean(unary_union([taken, r["geom"]]))
    rep["spikes_m2"] = round(spiked, 2)
    tot = sum(r["geom"].area for r in regs)
    rep["region_overlap_m2"] = round(tot - taken.area, 3)

    # --- pieces, defect splits ------------------------------------------------------------------------------------
    pieces = []
    for r in regs:
        r["mat"] = region_material(r, materials)
        if not r.get("colour") and "colour" in OLDTOWN.get(r["type"], {}):
            r["colour"] = OLDTOWN[r["type"]]["colour"]  # the measured default of an old-town stone kind
        if r["type"] in ASPH_SCALE:
            r["colour"] = tuple(np.asarray(r.get("colour", (150, 150, 150)), float) * ASPH_SCALE[r["type"]])
        if r["type"] in ("asphalt_road", "asphalt_patch"):
            r["asph"] = True
        if not r["geom"].is_empty and r["geom"].area > 1e-4:
            pieces.append((r, r["geom"]))

    def split(geom_cut, attrs, types):
        nonlocal pieces
        out = []
        for r, g in pieces:
            if r["type"] in types and g.intersects(geom_cut):
                inner, outer = clean(g.intersection(geom_cut)), clean(g.difference(geom_cut))
                if inner.area > 0.01:
                    out.append(({**r, **attrs}, inner))
                if outer.area > 0.001:
                    out.append((r, outer))
            else:
                out.append((r, g))
        pieces = out

    defects = sf.get("defects", [])
    for i, d in enumerate(defects):
        t = d["type"]
        if t == "bare_soil":
            if "outline" in d:
                a0, b0, a1, b1 = Polygon(d["outline"]).bounds
                g = blob(((a0 + a1) / 2, (b0 + b1) / 2), (a1 - a0) / 2 * 0.9, (b1 - b0) / 2 * 0.9, seed=i)
            else:
                g = wobble(LineString(d["line"]).buffer(0.22), 0.08, 1.0, seed=i)
            split(clean(g), {"colour": d["colour"], "mat": "soil", "id": f"soil{i}", "type": "bare_soil"}, ("grass",))
        elif t == "stain" and "outline" in d:
            a0, b0, a1, b1 = Polygon(d["outline"]).bounds
            g = blob(((a0 + a1) / 2, (b0 + b1) / 2), (a1 - a0) / 2 * 0.85, (b1 - b0) / 2 * 0.85, seed=i, amp=0.25)
            split(clean(g), {"colour": (110, 92, 66), "mat": "soil", "id": f"litter{i}", "type": "bare_soil"}, ("grass",))
    # mowing stripes on the roundabout's lawn
    stripes = []
    for r, g in pieces:
        if r["id"] == "rb_grass" and g.area > 1.0:
            ang = np.radians(35)
            d = np.array([np.cos(ang), np.sin(ang)])
            n = np.array([-d[1], d[0]])
            for k, o in enumerate(np.arange(-80, 80, 1.6)):
                c = np.array(g.centroid.coords[0]) + n * o
                band = Polygon([c - d * 60, c + d * 60, c + d * 60 + n * 1.6, c - d * 60 + n * 1.6])
                q = clean(g.intersection(band))
                if q.area > 0.01:
                    stripes.append(({**r, "stripe": 1.012 if k % 2 else 0.988}, q))
        else:
            stripes.append((r, g))
    pieces = stripes
    for ln, L, w, g in lines:
        spec = LINE_TYPES[ln["type"]]
        use = ln.get("use") or ("drainage" if "drain" in ln["type"] else "paving_detail")
        pieces.append(({**ln, "id": ln.get("id") or f"{ln['type']}_{len(pieces)}", "src_id": ln.get("id", ln["type"]),
                        "mat": spec["mat"], "colour": tuple(ln.get("colour") or spec["colour"]), "use": use,
                        "use_source": "layer" if ln.get("use") else "default", "line_geom": L, "width_m": w}, g))
    # bands along kerbs so the vertex colours can fade (gutter grime, dry grass at kerbs)
    band = clean(unary_union([L.buffer(0.4, cap_style="flat") for L in G.kerb_lines])).intersection(E)
    out = []
    for r, g in pieces:
        if (r["mat"] in ASPH or r["mat"].startswith("grass")) and g.intersects(band):
            for q in (clean(g.intersection(band)), clean(g.difference(band))):
                if q.area > 0.001:
                    out.append((r, q))
        else:
            out.append((r, g))
    pieces = out

    # --- materials -------------------------------------------------------------------------------------------------
    need = {}
    for r, g in pieces:
        need.setdefault(r["mat"], []).append(r.get("colour", (150, 150, 150)))
    need.setdefault("veg_bush", []).extend([r["colour"] for r in regs if r["type"] == "bushes"])
    for it in plan.items:  # structure colours: the item's for its material, the defaults for treads and caps
        for m in {it.get("material", "limestone"), it.get("cap"), it.get("top_material"),
                  "limestone_tread" if it["kind"] == "steps" else None} - {None}:
            c = it.get("colour") if m == it.get("material", "limestone") and it.get("colour") else STRUCTURE_MATERIALS[m]["colour"]
            need.setdefault(STRUCTURE_MATERIALS[m]["mat"], []).append(c)
    means = {}
    for key, cols in need.items():
        if not cols:  # e.g. no bushes in the area: nothing to match
            continue
        M = T.mean_srgb(texs[key])
        k = float(np.max(lin(np.array(cols, float) * 1.15) / lin(M)))
        if k > 1.0 and key != "flat":
            texs[key] = brighten(texs[key], k)
        means[key] = T.mean_srgb(texs[key]) if key != "flat" else np.array([150.0, 150, 150])
    for key in materials:
        means.setdefault(key, T.mean_srgb(texs[key]))
    for key, (fn, tile) in materials.items():
        uv = "fit" if key in FIT_UV else "tile"
        G.material(key, (128, 128, 128), texture=texs[key], uv=uv, tile=tuple(tile) if not np.isscalar(tile) else (tile, tile),
                   rough=ROUGH.get(key, 0.9), sem=SEM.get(key))
        if key in FINISH:
            G.materials[key]["finish"] = FINISH[key]
    rep["texture_means"] = {k: np.round(v).tolist() for k, v in means.items()}

    gfield = colour_field([(r, g) for r, g in pieces if r["type"] == "grass"], extent)

    def colour_fn(r):
        C = np.asarray(r.get("colour", (150, 150, 150)), float) * r.get("stripe", 1.0)
        use_field = r["type"] == "grass"
        stripe = r.get("stripe", 1.0)
        M = means[r["mat"]]
        kind = r["mat"]
        tone = TONE.get(kind, [(0.04, 2.0)])
        seed = seed_of(r["id"])
        grassy = kind.startswith("grass")

        def f(P):
            v = np.ones(len(P))
            for j, (amp, sc) in enumerate(tone):
                v += amp * np.clip(noise(P, sc, seed + j), -2.5, 2.5)
            col = (gfield(P, C / stripe) * stripe if use_field else C[None, :]) * v[:, None]
            if kind in ASPH:
                d = G.kerb_dist(P)
                col *= (1 - 0.1 * np.clip(1 - d / 0.3, 0, 1))[:, None]  # gutter grime
            elif grassy:
                # dry and lush patches, a dry strip along kerbs; a mown lawn stays even (photos: a fine bright sward)
                even = kind == "grass_lawn"
                dry = np.clip(noise(P, 1.4, seed + 11) - 0.6, 0, 1.2)[:, None] * (0.12 if even else 0.45)
                d = G.kerb_dist(P)
                dry = np.maximum(dry, (0.18 if even else 0.3) * np.clip(1 - d / 0.4, 0, 1)[:, None])
                col = col * (1 - dry) + np.array([150, 140, 92])[None, :] * dry
                lush = np.clip(-noise(P, 2.0, seed + 13) - 0.8, 0, 1)[:, None] * (0.08 if even else 0.25)
                col = col * (1 - lush) + col * np.array([0.82, 1.0, 0.72])[None, :] * lush
            m = lin(col) / lin(M)[None, :]
            if kind in LUMA_ONLY:  # textures with their own colours: match brightness only
                y = (m * np.array([0.2126, 0.7152, 0.0722])).sum(1, keepdims=True)
                m = np.repeat(y, 3, 1)
            return np.clip(m, 0, 1)

        return f

    # --- raised tops: regions inside a raised bed or on a plinth with top 'surfaces' lie on its top ------------------
    if plan.zones:
        G.top_zones = [(z, ST.zone_top(G, it)) for z, it in plan.zones]
        zall = unary_union([z for z, _ in G.top_zones])
        out = []
        for r, g in pieces:
            if g.intersects(zall):
                for q in [clean(g.intersection(z)) for z, _ in G.top_zones] + [clean(g.difference(zall))]:
                    if q.area > 1e-4:
                        out.append((r, q))
            else:
                out.append((r, g))
        pieces = out
    if plan.faces:  # retaining walls' raised faces: each side takes its own level next to them (kitb.drape)
        G.face_lines = plan.faces

    # --- drape the surfaces --------------------------------------------------------------------------------------
    rb = next((r for r in runs if r["id"] == "rb_grass"), None)
    if rb is not None:
        R = np.array(rb["line"])
        A_ = np.c_[2 * R[:, 0], 2 * R[:, 1], np.ones(len(R))]
        cx, cy, c0 = np.linalg.lstsq(A_, (R ** 2).sum(1), rcond=None)[0]
        rb_c, rb_r = np.array([cx, cy]), float(np.sqrt(c0 + cx ** 2 + cy ** 2))
        n_around = int(round(2 * np.pi * (rb_r + 0.8) / 1.0))
    proud = []
    for r, g in pieces:
        key = r["mat"]
        cf = colour_fn(r)
        G.tag = (r["use"], r["use_source"], "region_ids", r["src_id"])  # the export's node "<material>|<use>"
        sink = (r["type"] == "stone_slabs" and stone_finish(r) == "worn" and "line_geom" not in r
                and key in COURSED and texs[key].info.get("slabs"))
        n0 = len(G.v[key])
        G.low_side = r["type"] in ("asphalt_road", "asphalt_patch")  # kitb.drape: road level next to every kerb
        if "line_geom" in r:
            dish = OLDTOWN.get(r["type"], {}).get("dish_m") if r["type"] == "drain_channel" else None
            if dish:  # a flush channel with a shallow dish: its centre lowered, its rims at the paving's level
                def dz(P, L=r["line_geom"], hw=r["width_m"] / 2, depth=float(dish)):
                    d = shapely.distance(L, shapely.points(np.asarray(P, float))) / hw
                    return -depth * np.clip(1 - d ** 2, 0, 1)
                G.z_offset = dz
            G.drape(key, g, cf, line_uv(r["line_geom"], r["width_m"], materials[key][1]), cell=0.08 if dish else 0.5)
            G.z_offset = None
        elif key in COURSED and not (key == "setts" and rb is not None):
            tile = materials[key][1]
            deg = course_deg(r, sf, r.get("geom"))
            uvf = course_uv(deg, tile, r.get("course_origin", (0.0, 0.0)))
            G.drape(key, g, cf, uvf, cell=CELL.get(key, 1.0))
            if sink:
                # the joints' floor: PROUD depth below the grade; surface_z keeps the grade (slab tops)
                for v in G.v[key][n0:]:
                    v[2] -= PROUD["depth_m"]
                proud.append((r, g, key, cf, uvf, deg))
        elif key == "setts" and rb is not None:
            def uvf(P, c=rb_c, R0=rb_r):
                d = P - c
                th = np.arctan2(d[:, 1], d[:, 0])
                return np.c_[th / (2 * np.pi) * n_around, (np.hypot(d[:, 0], d[:, 1]) - R0) / 1.0]
            for half in (box(-1e4, rb_c[1], 1e4, 1e4), box(-1e4, -1e4, 1e4, rb_c[1])):
                q = clean(g.intersection(half))
                if q.area > 1e-4:
                    G.drape(key, q, cf, uvf, cell=CELL.get(key, 1.0))
        else:
            G.drape(key, g, cf, cell=CELL.get(key, 1.0))
    G.low_side = False
    if proud:
        rep["proud_slabs"] = proud_slabs(G, proud, texs, materials, E)
    G.tag = None
    rep["surface_triangles"] = sum(len(f) for f in G.f.values())

    # --- kerbs -------------------------------------------------------------------------------------------------------
    nk = 0
    for kk in runs:
        nk += G.kerb_ribbon_c(kk["run"], kk["line"], kk["colour"], kk["mat"], skip=kk["skip"].buffer(-0.01), tex_mean=means[kk["mat"]])
    rep["kerb_triangles"] = nk
    rep["kerb_folds_removed"] = G.drop_overlaps()

    # --- raised structures: solids (steps, walls, plinths, raised beds) ----------------------------------------------
    if plan.items:
        def s_colour(key, it):
            m = next(k for k, v in STRUCTURE_MATERIALS.items() if v["mat"] == key)
            c = it.get("colour") if m == it.get("material", "limestone") and it.get("colour") else STRUCTURE_MATERIALS[m]["colour"]
            return np.clip(lin(np.asarray(c, float)) / lin(means[key]), 0, 1)

        def s_tile(key):
            t = materials[key][1]
            return (t, t) if np.isscalar(t) else tuple(t)
        rep["structure_triangles"] = ST.build(G, plan, s_colour, s_tile, rep)

    # --- paint and decals ---------------------------------------------------------------------------------------------
    grassy = unary_union([g for r, g in pieces if r["type"] in GRASSY or r["type"] in ("bushes", "dirt")])
    footways = unary_union([g for r, g in pieces if r["type"] in FOOTWAY_TYPES
                            and "cycle" not in r["id"] and r["id"] not in ("footway_2", "west_asphalt")])
    joints = patch_joints(pieces, strips, E)
    rep["paint"] = paint_pass(G, layers, frame, extent, exclude=unary_union([strips, grassy]), footways=footways, joints=joints)

    # --- bushes, grass tufts ----------------------------------------------------------------------------------------
    rng = np.random.default_rng(7)
    if bushes:
        rep["bush_triangles"] = 0
        for r, g in pieces:
            if r["type"] == "bushes":
                G.tag = (r["use"], r["use_source"], "region_ids", r["src_id"])
                rep["bush_triangles"] += build_bushes(G, g, r, means["veg_bush"], rng)
        G.tag = None
    if tufts:
        rep["tufts"] = build_tufts(G, pieces, defects, noise, rng, budget=tuft_budget)

    # --- furniture ------------------------------------------------------------------------------------------------------
    if furniture and fu is not None:
        from ..furniture import build_furniture, furniture_instances

        items = fu["items"]

        def ground(xy):
            ab = frame.to_frame(np.c_[np.atleast_2d(xy), np.zeros(len(np.atleast_2d(xy)))])[:, :2]
            return G.surface_z(ab)

        frep = {}
        fsc = build_furniture(items, frame, ground, y_up=True, report=frep)
        G.extra_scenes.append(fsc)
        G.signs = furniture_instances(items, frame, ground)
        # instances.json entries: node names as GroundC.export writes them (furniture nodes get an "F_" prefix)
        G.instances = [{**e, "nodes": ["F_" + n for n in e["nodes"]]} for e in fsc.metadata.get("instances", [])]
        G.furniture_protos = frep.pop("prototypes_built", {})
        G.furniture_world = frep.pop("world_buf", None)
        rep["furniture"] = {k: v for k, v in frep.items() if not isinstance(v, (list, dict))}
    rep["pieces"] = len(pieces)
    G.regions = regs
    if asphalt is not None:
        rep["asphalt"] = AS.apply(G, layers, frame, extent, **asphalt)
    return G


def _pillow(G, part, depth, arris, tilt, offset, rng):
    """One worn slab (a, b polygon) as a pillow: arris rounded over `arris` m from the joint floor (`depth` below the
    grade) to its top, the top a little off level. (a, b, dz) vertices and triangles, or None."""
    rc = min(0.025, 0.2 * np.sqrt(part.area))
    out = part.buffer(-rc, quad_segs=2).buffer(rc, quad_segs=2).simplify(0.002)
    if out.is_empty or out.area < 0.004 or out.geom_type != "Polygon":
        return None
    rings = [out]
    for f in (0.3, 1.0):
        q = out.buffer(-f * arris, quad_segs=2).simplify(0.002)
        if q.is_empty:
            break
        rings.append(q)
    pts = np.unique(np.round(np.vstack([shapely.get_coordinates(q) for q in rings]), 6), axis=0)
    if len(pts) < 3:
        return None
    tris = shapely.get_parts(shapely.delaunay_triangles(shapely.multipoints(pts)))
    keep = shapely.contains_xy(out.buffer(1e-5), *shapely.get_coordinates(shapely.centroid(tris)).T)
    index = {tuple(p): i for i, p in enumerate(pts)}
    F = np.array([[index[tuple(c)] for c in np.round(shapely.get_coordinates(t)[:3], 6)] for t in tris[keep]], np.int64)
    if not len(F):
        return None
    s = np.clip(shapely.distance(out.exterior, shapely.points(pts)) / arris, 0, 1)
    prof = 0.1 + 0.9 * np.sqrt(1 - (1 - s) ** 2)  # quarter round, like the campanile's ashlar arris
    c = np.array(out.centroid.coords[0])
    plane = rng.normal(0, offset) + (pts - c) @ rng.normal(0, tilt, 2)
    dz = -depth * (1 - prof) + np.minimum(plane, 0.0015) * prof
    return pts, dz, F


def proud_slabs(G, proud, texs, materials, E):
    """Worn old slabs laid proud of their sunk joint floor (genc.PROUD), on the texture's own slab outlines
    (tex.stone_slabs info["slabs"]) so geometry and texture joints agree; skirts close the floor's step where it
    meets other surfaces. Returns the triangle count."""
    rng = np.random.default_rng(23)
    depth, (a0, a1) = PROUD["depth_m"], PROUD["arris_m"]
    union = unary_union([g for _, g, *_ in proud])
    edge = E.exterior.buffer(0.01)
    n = 0
    for r, g, key, cf, uvf, deg in proud:
        G.tag = (r["use"], r["use_source"], "region_ids", r["src_id"])
        tile = materials[key][1]
        t = np.radians(deg)
        d, nn = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
        o = np.asarray(r.get("course_origin", (0.0, 0.0)), float)
        Q = shapely.get_coordinates(g) - o
        su, sv = Q @ d, Q @ nn
        # texture rows run down from v = 1 (the glTF export flips v): outline v is tile - row
        outlines = [np.asarray(q, float) * [1, -1] + [0, tile] for q in texs[key].info["slabs"]]
        cand = []
        for i in range(int(np.floor(su.min() / tile)) - 1, int(np.floor(su.max() / tile)) + 1):
            for j in range(int(np.floor(sv.min() / tile)) - 1, int(np.floor(sv.max() / tile)) + 1):
                for q in outlines:
                    cand.append(Polygon(o + np.outer(q[:, 0] + i * tile, d) + np.outer(q[:, 1] + j * tile, nn)))
        tree = shapely.STRtree(cand)
        for k in tree.query(g, predicate="intersects"):
            for part in polys(clean(cand[int(k)].intersection(g))):
                got = _pillow(G, part, depth, rng.uniform(a0, a1), PROUD["tilt"], PROUD["offset_m"], rng)
                if got is None:
                    continue
                pts, dz, F = got
                V = G.W(np.c_[pts, G.surface_z(pts) + dz])
                up = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
                F[up] = F[up][:, ::-1]
                n += G.add_mesh(key, V, F, uv=uvf(pts), uvw=pts, col=cf(pts))
        # skirts: where the sunk floor meets a surface at the grade (bands, other paving), not the extent's edge
        others = unary_union([q for _, q, *_ in proud if q is not g])
        line = g.boundary.difference(edge)
        if not others.is_empty:
            line = line.difference(others.buffer(0.005))
        for L in shapely.get_parts(shapely.line_merge(line) if line.geom_type == "MultiLineString" else line):
            if L.length < 0.01:
                continue
            P = shapely.get_coordinates(shapely.segmentize(L, 0.4))
            top = G.surface_z(P)
            V = G.W(np.r_[np.c_[P, top], np.c_[P, top - depth]])
            m = len(P)
            F = np.array([[i, i + 1, m + i + 1] for i in range(m - 1)] + [[i, m + i + 1, m + i] for i in range(m - 1)])
            n += G.add_mesh(key, V, F, uv=uvf(np.r_[P, P]), uvw=np.r_[P, P], col=cf(np.r_[P, P]) * 0.8)
    for _, _, key, *_ in proud:
        G.materials[key]["relief"] = "geometry"
    return n


def backing_depth(G, ab, below=0.03, hidden=0.15):
    """How far a backing sheet (the models' backing(): one sheet under all surfaces against hairline cracks) lies
    under the ground at frame points ab: `below`, and `hidden` in and 1 m around under-building regions, whose coarse
    4 m triangles cut chords under a convex terrain and met the sheet (z-fighting faces under a building)."""
    import shapely

    ub = [r["geom"] for r in getattr(G, "regions", []) if r["type"] == "under_building"]
    if not ub:
        return np.full(len(ab), below)
    zone = unary_union(ub).buffer(1.0)
    return np.where(shapely.contains_xy(zone, ab[:, 0], ab[:, 1]), hidden, below)


# ================================================================================================================
def colour_field(items, extent, res=0.25, sigma=1.0):
    """Colour of the grass regions blurred across their seams (sigma metres): neighbouring lawns of different
    measured colour fade into each other instead of meeting on a hard polygon edge. Returns f(P, fallback)."""
    import cv2
    from scipy.ndimage import gaussian_filter, map_coordinates

    a0, a1, b0, b1 = extent
    W, H = int((a1 - a0) / res) + 2, int((b1 - b0) / res) + 2
    acc = np.zeros((H, W, 3), np.float32)
    wsum = np.zeros((H, W), np.float32)
    for r, g in items:
        m = np.zeros((H, W), np.uint8)
        for p in polys(g):
            ring = lambda c: np.round((np.asarray(c)[:, :2] - [a0, b0]) / res).astype(np.int32)
            cv2.fillPoly(m, [ring(p.exterior.coords)], 1)
            for h in p.interiors:
                cv2.fillPoly(m, [ring(h.coords)], 0)
        acc += m[..., None] * np.asarray(r.get("colour", (100, 118, 62)), np.float32)[None, None, :]
        wsum += m
    sg = sigma / res
    accb = np.stack([gaussian_filter(acc[..., c], sg) for c in range(3)], -1)
    wb = gaussian_filter(wsum, sg)

    def f(P, fallback):
        P = np.atleast_2d(P)
        rr, cc = (P[:, 1] - b0) / res, (P[:, 0] - a0) / res
        w = map_coordinates(wb, [rr, cc], order=1, mode="nearest")
        c = np.stack([map_coordinates(accb[..., k], [rr, cc], order=1, mode="nearest") for k in range(3)], -1)
        out = np.repeat(np.asarray(fallback, float)[None, :], len(P), 0)
        ok = w > 0.05
        out[ok] = c[ok] / w[ok, None]
        return out

    return f


def straight_runs(edge, min_len=0.6, turn_deg=15.0):
    """The parts of a boundary that are straight runs of at least min_len (consecutive segments turning less than
    turn_deg merged). A patch is cut with a saw: its joints are straight; the short zigzags of a traced or cut outline
    are not joints."""
    from shapely.geometry import MultiLineString
    out = []
    for ln in getattr(edge, "geoms", [edge]):
        if not isinstance(ln, LineString) or ln.length < min_len:
            continue
        q = np.asarray(ln.simplify(0.02).coords)
        run = [q[0]]
        for i in range(1, len(q)):
            run.append(q[i])
            if i + 1 < len(q):
                d0, d1 = q[i] - q[i - 1], q[i + 1] - q[i]
                c = np.dot(d0, d1) / max(np.linalg.norm(d0) * np.linalg.norm(d1), 1e-12)
                if c > np.cos(np.radians(turn_deg)):
                    continue
            if LineString(run).length >= min_len:
                out.append(LineString(run))
            run = [q[i]]
    return MultiLineString(out) if out else LineString()


def patch_joints(pieces, strips, E, width=0.02):
    """Sealed joints along the straight cut edges of asphalt patches (only where a patch meets other asphalt)."""
    asph = [(r, g) for r, g in pieces if r.get("asph")]
    by_id = {}
    for r, g in asph:
        by_id.setdefault(r["id"], []).append(g)
    out = []
    patches = {i: unary_union(gs) for i, gs in by_id.items() if any(r["type"] == "asphalt_patch" and r["id"] == i for r, _ in asph)}
    allasph = {i: unary_union(gs) for i, gs in by_id.items()}
    for pid, pg in patches.items():
        others = unary_union([g for i, g in allasph.items() if i != pid])
        edge = pg.boundary.intersection(others.buffer(0.03))
        edge = edge.difference(strips.buffer(0.05)).difference(E.exterior.buffer(0.05))
        edge = straight_runs(edge)  # saw cuts are straight: no joint along a staircase or a needle of the outline
        if edge.is_empty or edge.length < 0.3:
            continue
        g = edge.buffer(width / 2, cap_style="flat", join_style="mitre").intersection(E)
        if g.area > 1e-4:
            out.append({"id": f"joint_{pid}", "material": "paint_decal_crack", "geom": _mp(g)})
    return out


def paint_pass(G, layers, frame, extent, exclude, footways, joints, lift=0.001):
    """p3d.paint.add_paint with version C's rules: no paint on kerbs, grass or footways (cycle markings stay on the
    cycle paths and the shared path), decals (covers, grates, valves, cracks, patch joints) give way to paint."""
    idx = PT.ground_index_from_builder(G, skip_names=("kerb", "veg"))
    marks = PT.markings_from_layer(layers["markings"], extent=extent, exclude=exclude)
    for m in marks:
        if not str(m["id"]).startswith(("cycle", "zebra_n_cycle")):
            m["geom"] = _mp(m["geom"].difference(footways))
    marks = [m for m in marks if not m["geom"].is_empty and m["geom"].area > 1e-4]
    painted = unary_union([m["geom"] for m in marks]) if marks else Polygon()
    dec = []
    if layers.get("furniture") is not None:
        dec += PT.cover_decals(layers["furniture"], extent)
    dec += PT.defect_decals(layers["surfaces"], extent)
    dec += joints
    used = painted
    for d in dec:
        g = d["geom"].difference(used)
        if d["material"] in ("paint_decal_crack", "paint_decal_patch"):
            g = g.difference(exclude).difference(footways)
        d["geom"] = _mp(g)
        used = unary_union([used, d["geom"]])
    dec = [d for d in dec if not d["geom"].is_empty and d["geom"].area > 1e-4]
    colours = {d["material"]: d["colour"] for d in dec if "colour" in d}
    for name, spec in PT.material_specs([m["material"] for m in marks] + [d["material"] for d in dec], colours).items():
        if name.startswith("paint_") and not name.startswith("paint_decal"):
            rest = name[len("paint_"):]
            col = rest.split("_")[0]
            w = {"": 0.05, "_worn": 0.2, "_faded": 0.4}.get(rest[len(col):], 0.05)
            spec["texture"] = PT.paint_texture(PT.PAINT_COLOURS.get(col, PT.PAINT_COLOURS["white"]), w, seed=31)
        G.material(name, **spec)
    rep = {"markings": 0, "marking_faces": 0, "decals": 0, "decal_faces": 0, "joints": len(joints), "missed": [], "paint_m2": round(painted.area, 2)}
    for m, p in zip(marks, PT.drape(idx, None, [m["geom"] for m in marks], lift=lift, frame=frame)):
        if p is None:
            rep["missed"].append(m["id"])
            continue
        tone = 1.0 - 0.12 * min(m["wear"], 1.0)
        rep["marking_faces"] += PT.add_piece(G, m["material"], p, colour=(tone, tone, tone))
        rep["markings"] += 1
    for d, p in zip(dec, PT.drape(idx, None, [d["geom"] for d in dec], lift=lift, frame=frame)):
        if p is None:
            rep["missed"].append(d["id"])
            continue
        uv = PT.decal_uv(d, frame) if "centre" in d else None
        rep["decal_faces"] += PT.add_piece(G, d["material"], p, uv=uv)
        rep["decals"] += 1
    return rep


# ================================================================================================================
def _ico():
    import trimesh

    m = trimesh.creation.icosphere(subdivisions=1)
    return np.asarray(m.vertices), np.asarray(m.faces)


def build_bushes(G, geom, r, tex_mean, rng):
    """Clipped shrubs as a mass of overlapping lumpy clumps over the region (height from the layer)."""
    H = float(r.get("height_m") or 0.7)
    C = np.asarray(r.get("colour", (70, 92, 50)), float)
    Vs, Fs = _ico()
    inner = geom.buffer(-0.25)
    if inner.is_empty:
        inner = geom
    a0, b0, a1, b1 = inner.bounds
    sp = 0.8
    pts = []
    for j, b in enumerate(np.arange(b0, b1 + sp, sp * 0.866)):
        for a in np.arange(a0 + (sp / 2 if j % 2 else 0), a1 + sp, sp):
            q = np.array([a, b]) + rng.normal(0, 0.12, 2)
            if inner.contains(Point(q)):
                pts.append(q)
    if not pts:
        pts = [np.array(geom.representative_point().coords[0])]
    pts = np.array(pts)
    edge_d = np.array([geom.exterior.distance(Point(p)) if geom.geom_type == "Polygon" else 1.0 for p in pts])
    z0 = G.z(pts)
    made = 0
    for p, z, ed in zip(pts, z0, edge_d):
        rad = rng.uniform(0.48, 0.62)
        h = H * (0.75 + 0.25 * min(1, ed / 0.8)) * rng.uniform(0.9, 1.08)  # lower towards the edge
        rz = h * 0.62
        V = Vs.copy()
        bump = 1 + 0.12 * np.sin(V @ rng.normal(0, 3.5, 3) + rng.uniform(0, 6)) + 0.06 * rng.normal(size=len(V))
        V = V * bump[:, None]
        nrm = Vs / np.linalg.norm(Vs, axis=1, keepdims=True)
        P = np.c_[p[0] + V[:, 0] * rad, p[1] + V[:, 1] * rad, z + h - rz + V[:, 2] * rz]
        W = G.W(P)
        nw = G.W(np.c_[p[0] + nrm[:, 0], p[1] + nrm[:, 1], nrm[:, 2]]) - G.W(np.array([p[0], p[1], 0.0]))
        up = np.clip((P[:, 2] - z) / max(h, 0.1), 0, 1)
        shade = 0.68 + 0.32 * up ** 0.8
        tone = rng.uniform(0.9, 1.15) * 1.25  # the layer's samples are from shaded foliage
        col = np.clip(lin(C * tone)[None, :] / lin(tex_mean)[None, :] * shade[:, None], 0, 1)
        uvw = np.c_[W[:, 0] + 0.7 * W[:, 2], W[:, 1] - 0.7 * W[:, 2]]
        made += G.add_mesh("veg_bush", W, Fs[:, ::-1] if G.mirrored else Fs, uvw=uvw, col=col, normals=nw)
    return made


TUFT = {  # kind weights (0 lush, 1 verge, 2 straw, 3 weedy), density per m2, height range (m)
    "lawn": ([1.0, 0.0, 0, 0], 0.5, (0.025, 0.045)),  # mown: few low tufts inside, the fringe does the edges
    "verge": ([0.5, 0.45, 0.05, 0.0], 1.8, (0.04, 0.08)),  # mown verges: fewer, shorter, greener tufts
    "rough": ([0, 0.4, 0.3, 0.3], 3.4, (0.07, 0.17)),
    "shade": ([0.35, 0.55, 0.05, 0.05], 3.0, (0.04, 0.08)),
    "border": ([0, 0.35, 0.45, 0.2], 4.0, (0.05, 0.12)),
    "dirt": ([0, 0.2, 0.5, 0.3], 1.2, (0.05, 0.1)),
    "pavers": ([0.6, 0.4, 0.0, 0], 0.35, (0.03, 0.06)),  # the texture's grass does most; few, not dark
}


def _tuft_class(r):
    t = r["type"]
    if t == "grass_border":
        return "border"
    if t in ("dirt_grass", "bare_soil"):
        return "dirt"
    if t == "grass_pavers":
        return "pavers"
    lush = str(r.get("lushness") or r.get("variation") or "").lower()
    if r["id"].startswith("rb_grass") or "lush" in lush:
        return "lawn"
    if any(w in lush for w in ("rough", "weedy", "tall")):
        return "rough"
    if any(w in lush for w in ("shade", "pine", "thin")):
        return "shade"
    return "verge"


def build_tufts(G, pieces, defects, noise, rng, budget=21000):
    """3D grass: crossed alpha-masked cards (two quads each) scattered over grassy regions with patchy density and
    colour, plus a ragged fringe of taller tufts leaning out over the hard surface along every grass edge."""
    atlas = T.tuft_atlas()
    G.material("veg_tuft", (128, 128, 128), texture=atlas, uv="fit", rough=0.95, sem=SEM["veg_tuft"])
    G.materials["veg_tuft"].update(alpha_mode="MASK", alpha_cutoff=0.45, no_maps=True, double=False)
    a = np.asarray(atlas, float)
    kmeans = [np.mean(a[:, i * 256:(i + 1) * 256][a[:, i * 256:(i + 1) * 256, 3] > 128][:, :3], 0) for i in range(4)]
    grass = [(r, g) for r, g in pieces if r["type"] in GRASSY]
    # candidates: interior scatter + edge fringe
    items = []  # (ab, class, region colour, lean dir or None, region id)
    for r, g in grass:
        cls = _tuft_class(r)
        dens = TUFT[cls][1]
        n = rng.poisson(g.area * dens)
        if n == 0:
            continue
        a0, b0, a1, b1 = g.bounds
        P = np.c_[rng.uniform(a0, a1, n * 3), rng.uniform(b0, b1, n * 3)]
        P = P[shapely.contains_xy(g, P[:, 0], P[:, 1])][:n]
        # patchy: thin out where the noise is low (clumps and bare-ish spots); a lawn's few tufts sit near its edge
        keep = noise(P, 1.1, seed_of(r["id"]) + 3) > -0.6 if len(P) else np.zeros(0, bool)
        if cls == "lawn" and len(P):
            ed = shapely.distance(g.boundary, shapely.points(P))
            keep &= rng.random(len(P)) < np.clip(1.4 - ed / 1.5, 0.15, 1.0)
        for p in P[keep]:
            items.append((p, cls, r.get("colour", (100, 118, 62)), None))
    edge_zone = G.strips.buffer(0.12) if not G.strips.is_empty else None  # kerbs and edging stones
    allg = unary_union([g for _, g in grass]).buffer(0)
    for r, g in grass:
        cls = "border" if r["type"] in ("grass_border", "dirt_grass") else _tuft_class(r)
        for ring in [p.exterior for p in polys(g)]:
            L = LineString(ring)
            keep_p = 0.7 if cls in ("border", "rough", "dirt") else 0.35  # mown lawns and verges: a light fringe
            for s in np.arange(rng.uniform(0, 0.2), L.length, 0.2):
                if rng.random() > keep_p:
                    continue
                p = np.array(L.interpolate(s).coords[0])
                t = np.array(L.interpolate(min(L.length, s + 0.05)).coords[0]) - np.array(L.interpolate(max(0, s - 0.05)).coords[0])
                nrm = np.array([-t[1], t[0]]) / (np.linalg.norm(t) + 1e-9)
                if g.contains(Point(p + nrm * 0.05)):
                    nrm = -nrm  # outward
                if allg.contains(Point(p + nrm * 0.12)):
                    continue  # grass on both sides (internal seam)
                if G.extent.exterior.distance(Point(p)) < 0.05:
                    continue
                edged = edge_zone is not None and edge_zone.contains(Point(p))
                if edged and rng.random() > 0.3:
                    continue
                q = p - nrm * rng.uniform(0.0, 0.12)
                fcls = "border" if cls in ("border", "rough", "dirt") else "verge"
                items.append((q, fcls, r.get("colour", (100, 118, 62)), nrm * (0.4 if edged else 1.0)))
    # weeds in kerb joints
    for d in defects:
        if d["type"] == "weeds":
            L = LineString(d["line"])
            G._kerb_index()
            for s in np.arange(0.5, L.length, 1.0):
                p = np.array(L.interpolate(s).coords[0])
                dd, j = G._kd.query(p)
                if dd > 0.6:
                    continue
                items.append((G._kp[j] - G._kn[j] * 0.04, "rough", d.get("colour", (90, 110, 60)), None))
    if len(items) > budget:
        sel = rng.choice(len(items), budget, replace=False)
        items = [items[i] for i in sorted(sel)]
    if not items:
        return {"clumps": 0}
    P = np.array([it[0] for it in items])
    Z = G.z(P) + G.lift_at(P)
    V, F, UV, C, N = [], [], [], [], []
    for (p, cls, colr, lean), z in zip(items, Z):
        wts, _, (h0, h1) = TUFT[cls]
        kind = int(rng.choice(4, p=np.asarray(wts) / np.sum(wts)))
        h = rng.uniform(h0, h1) * (1.25 if lean is not None else 1.0)
        w = h * rng.uniform(1.3, 2.1)
        yaw = rng.uniform(0, np.pi)
        lv = (lean * rng.uniform(0.25, 0.6) * h) if lean is not None else rng.normal(0, 0.12, 2) * h
        tint = lin(np.asarray(colr, float) * rng.uniform(1.0, 1.2) * (1.12 if cls == "lawn" else 1.0)) / lin(np.maximum(kmeans[kind], 1))
        tint = np.clip(tint / max(1.0, tint.max()), 0.3, 1.0)
        if kind == 2:
            tint = np.clip(tint * np.array([1.15, 1.05, 1.1]), 0, 1)
        for dy in ((0.0, np.pi / 2) if lean is not None else (0.0,)):
            # a card and its back (turned 8 deg, reversed winding: the material is single-sided, so each side is
            # drawn once with its normals tilted up towards that side; not coplanar, so nothing can flicker)
            for back in (False, True):
                ang = yaw + dy + (0.14 if back else 0.0)
                d = np.array([np.cos(ang), np.sin(ang)])
                q0, q1 = p - d * w / 2, p + d * w / 2
                quad = np.array([[*q0, z - 0.015], [*q1, z - 0.015], [*(q1 + lv), z + h], [*(q0 + lv), z + h]])
                base = sum(len(x) for x in V)
                V.append(G.W(quad))
                fr = [[base, base + 1, base + 2], [base, base + 2, base + 3]]
                F += [f[::-1] for f in fr] if back else fr
                u0, u1 = kind / 4 + 0.004, (kind + 1) / 4 - 0.004
                UV.append([[u0, 0.0], [u1, 0.0], [u1, 1.0], [u0, 1.0]])
                C.append([tint * 0.86, tint * 0.86, tint, tint])
                wq = V[-1]
                gn = np.cross(wq[1] - wq[0], wq[3] - wq[0])
                gn[2] = 0.0
                gn /= np.linalg.norm(gn) + 1e-12
                if back:
                    gn = -gn
                nn = np.array([0, 0, 1.0]) + 0.3 * gn
                N.append([nn / np.linalg.norm(nn)] * 4)
    V = np.concatenate(V)
    G.add_mesh("veg_tuft", V, np.asarray(F), uv=np.concatenate(UV), col=np.concatenate(C), normals=np.concatenate(N))
    return {"clumps": len(items), "triangles": len(F), "fringe": int(sum(it[3] is not None for it in items))}
