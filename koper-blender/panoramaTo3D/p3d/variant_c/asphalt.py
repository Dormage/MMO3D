"""Version C asphalt, round 3: the ASTRA colours the user liked, plus grime that sits where the layers say.

The user: "lets add more grime and stuff to the asphalt, it still looks pretty bad", and likes the warm asphalt of
models/nw_street_ground_astra.py. Three parts, all generated (never photo pixels), daylight colours:

1. asphalt_colours(layers)  -- ASTRA's warm gains on the asphalt_road / asphalt_patch regions (before generate).
2. grime_maps(frame, extent, layers, px)  -- a world-space RGBA overlay raster (model frame a, b) built from the
   layers: lane boundaries from kerbs + lane lines (markings), stop features (zebras, teeth, give-way
   triangles, stop lines), covers and grates (furniture + surfaces defects), patch outlines (surfaces), trees
   (vegetation). Soft things live here (>= ~5 cm): 1-10 m tone and bleached patches, wheel tracks, lane-centre
   oil drips, gutter grime, sand/dust and leaf litter at kerbs, soil washed onto unkerbed edges, stains round
   covers, silt fans at grates, tyre marks before stop lines and in the roundabout, wet-dark patch joints.
3. crisp_decals(layers, extent, maps)  -- things too thin or too sharp for the raster, as decal polygons like
   p3d.paint's: tar snakes (sealed cracks) along the layer's cracks, generated transverse and longitudinal
   sealed cracks in regions the layer calls cracked, alligator crack networks in old/ravelled regions,
   overband seals along patch edges, ravelled spots and small potholes.

apply(G, layers, frame, extent)  -- one call at the end of genc.generate: drapes the crisp decals onto the
asphalt triangles 1 mm up (never over existing paint/covers), then adds the grime overlay: material
"paint_grime", a copy of every asphalt triangle lifted 8 mm, alpha BLEND, its alpha cut to 30 % under paint and
decals. 8 mm is above all paint (1 mm) and more than the 5 mm p3d.zfight treats as coplanar, so both overlap
checks stay at 0; its name makes the viewer give it the paint depth offset. apply() wraps G.export so the
material stays BLEND (p3d.paint.tag_paint_glb would switch it to MASK). Returns a report.

    from . import asphalt as AS
    layers = AS.asphalt_colours(layers)            # model file / start of generate (ASTRA colours)
    G = generate(...)                               # as now
    rep["asphalt"] = AS.apply(G, layers, frame, extent, cache=cache)   # end of generate, after paint_pass

Raster layout (GrimeMaps): rgba[i, j] is the point a = a0 + (j + .5) px, b = b0 + (i + .5) px (row 0 at b0);
straight (not premultiplied) alpha, sRGB colours 0..1. uv(ab) gives trimesh-convention UVs (v up) for the
image from image() (flipped so its top row is b1).
"""
from __future__ import annotations

import copy
import json
import re
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import shapely
from PIL import Image
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

# ================================================================================================ 1. colours
ASTRA_EASTBOUND = (1.27, 1.15, 1.01)
ASTRA_LIGHT = (1.13, 1.06, 0.96)  # pale worn lanes / fresh light patches (mean > 150)
ASTRA_DARK = (1.04, 1.00, 0.95)  # darker binder


def astra_gain(region):
    """ASTRA's gain for one surfaces region (None: not asphalt road/patch)."""
    if region["id"].startswith("eastbound_"):
        return ASTRA_EASTBOUND
    if region["type"] in ("asphalt_road", "asphalt_patch"):
        return ASTRA_LIGHT if np.mean(region.get("colour", (150, 150, 150))) > 150 else ASTRA_DARK
    return None


def asphalt_colours(layers, copy_layers=True):
    """Layers with ASTRA's warm asphalt gains on asphalt_road / asphalt_patch regions (exactly as
    models/nw_street_ground_astra.py build() does for those types). Other regions are untouched."""
    out = copy.deepcopy(layers) if copy_layers else layers
    for r in out["surfaces"]["regions"]:
        g = astra_gain(r)
        if g is not None:
            r["colour"] = np.rint(np.asarray(r.get("colour", (150, 150, 150)), float) * g).astype(int).tolist()
    return out


# ================================================================================================ helpers
PRIORITY = ["setts", "concrete_steps", "concrete", "paving", "concrete_pavers", "kerb", "asphalt_patch", "bushes", "grass_pavers",
            "bare_soil", "grass_border", "grass", "dirt_grass", "dirt", "asphalt_path", "under_building", "asphalt_road"]
CARRIAGE = ("asphalt_road", "asphalt_patch")
GRASSY = ("grass", "grass_border", "dirt_grass", "grass_pavers", "bare_soil", "bushes", "dirt")
COVER_KINDS = ("manhole", "service_cover", "grate", "valve")

# overlay colours (daylight sRGB) and strengths
COL = {
    "dark": (40, 40, 41), "bleach": (196, 192, 184), "wheel": (44, 43, 42), "oil": (24, 23, 22), "joint": (36, 36, 37),
    "gutter": (60, 54, 47), "soil": (124, 106, 80), "stain": (34, 32, 30), "silt": (104, 92, 72), "tyre": (20, 20, 21),
    "sand": (178, 166, 142), "leaf": (116, 84, 50), "leaf2": (150, 122, 70), "ravel_halo": (48, 47, 46),
}


def _words(r):
    return " ".join(str(r.get(k, "")) for k in ("age", "condition", "roughness", "texture", "variation", "tone", "note")).lower()


def age_of(r):
    """0.4 = fresh/new, 1 = average, 2 = old/ravelled. Only the region's age/roughness/tone words count (a
    road's general texture note like "ravelled near the kerb" must not turn the whole carriageway old)."""
    w = " ".join(str(r.get(k, "")) for k in ("age", "roughness", "tone")).lower()
    if any(k in w for k in ("ravel", "original surface", "old surface", "open-graded", "older", "old,")):
        return 2.0
    if any(k in w for k in ("newest", "fresh", "resurfaced, a few", "recent", "newer")):
        return 0.4
    if "resurfaced" in w:
        return 0.7
    return 1.0


def ravelled_edge(r):
    """The layer says the surface is open/ravelled along its kerb only."""
    w = _words(r)
    return "ravel" in w and "kerb" in w and age_of(r) < 2


def cracked(r):
    w = _words(r)
    return ("crack" in w) and ("no crack" not in w)


def _seed(s):
    return zlib.crc32(str(s).encode()) % 100000


def _line_of(m):
    """Centre line of a marking (list of points) or None."""
    ln = m.get("line")
    if isinstance(ln, str):
        try:
            ln = json.loads(ln)
        except Exception:
            return None
    return ln


@dataclass
class GrimeMaps:
    extent: tuple  # (a0, a1, b0, b1) of the raster
    px: float
    rgba: np.ndarray  # (H, W, 4) float32, straight alpha
    masks: dict = field(default_factory=dict)  # name -> (H, W) float32 0..1 strength of each grime layer
    label: np.ndarray | None = None  # (H, W) int region index (-1 none)
    regions: list = field(default_factory=list)
    carriage: np.ndarray | None = None  # bool
    asph: np.ndarray | None = None  # bool
    lane_d: np.ndarray | None = None  # metres to the nearest lane boundary (carriage only)
    tangent: np.ndarray | None = None  # (H, W, 2) travel direction (a, b), unit

    def ij(self, ab):
        ab = np.atleast_2d(np.asarray(ab, float))
        a0, a1, b0, b1 = self.extent
        return (ab[:, 1] - b0) / self.px - 0.5, (ab[:, 0] - a0) / self.px - 0.5

    def sample(self, ab, what="rgba"):
        """Bilinear sample of rgba (or a mask name) at frame points (N, 2)."""
        from scipy.ndimage import map_coordinates

        i, j = self.ij(ab)
        arr = self.rgba if what == "rgba" else self.masks[what]
        if arr.ndim == 2:
            return map_coordinates(arr, [i, j], order=1, mode="nearest")
        return np.stack([map_coordinates(arr[..., c], [i, j], order=1, mode="nearest") for c in range(arr.shape[2])], -1)

    def uv(self, ab):
        ab = np.atleast_2d(np.asarray(ab, float))
        a0, a1, b0, b1 = self.extent
        H, W = self.rgba.shape[:2]
        return np.c_[(ab[:, 0] - a0) / (W * self.px), (ab[:, 1] - b0) / (H * self.px)]

    def image(self, quant=4):
        """RGBA PIL image (top row = b1), colours quantised to `quant` levels so the PNG stays small."""
        a = np.clip(self.rgba, 0, 1)
        rgb = np.round(a[..., :3] * 255 / quant) * quant
        al = np.round(a[..., 3] * 255 / 2) * 2
        rgb[al == 0] = 128  # no colour noise where nothing shows
        return Image.fromarray(np.flipud(np.dstack([rgb, al])).clip(0, 255).astype(np.uint8), "RGBA")


# --- raster tools -----------------------------------------------------------------------------------------------
class _R:
    def __init__(self, extent, px):
        self.a0, self.a1, self.b0, self.b1 = extent
        self.px = px
        self.W = int(np.ceil((self.a1 - self.a0) / px))
        self.H = int(np.ceil((self.b1 - self.b0) / px))
        jj, ii = np.meshgrid(np.arange(self.W), np.arange(self.H))
        self._ij = (ii, jj)

    def pts(self, coords):
        c = np.asarray(coords, float)[:, :2]
        return np.round(np.c_[(c[:, 0] - self.a0) / self.px - 0.5, (c[:, 1] - self.b0) / self.px - 0.5] * 16).astype(np.int32)

    def fill(self, geom, val=1.0, out=None):
        out = np.zeros((self.H, self.W), np.float32) if out is None else out
        for p in getattr(geom, "geoms", [geom]):
            if p.geom_type != "Polygon" or p.is_empty:
                continue
            cv2.fillPoly(out, [self.pts(p.exterior.coords)], float(val), cv2.LINE_8, 4)
            for h in p.interiors:
                cv2.fillPoly(out, [self.pts(h.coords)], 0.0, cv2.LINE_8, 4)
        return out

    def line(self, coords, out, width_m=None, val=1.0):
        t = max(1, int(round((width_m or self.px) / self.px)))
        cv2.polylines(out, [self.pts(coords)], False, float(val), t, cv2.LINE_AA, 4)
        return out

    def noise(self, scale_m, seed, octaves=1):
        """Smooth value noise, ~unit std, features ~scale_m."""
        rng = np.random.default_rng(seed)
        out = np.zeros((self.H, self.W), np.float32)
        amp, tot = 1.0, 0.0
        for o in range(octaves):
            s = scale_m / (2 ** o)
            gw, gh = max(2, int((self.a1 - self.a0) / s) + 3), max(2, int((self.b1 - self.b0) / s) + 3)
            g = rng.normal(size=(gh, gw)).astype(np.float32)
            out += amp * cv2.resize(g, (self.W, self.H), interpolation=cv2.INTER_CUBIC)
            tot += amp ** 2
            amp *= 0.5
        return out / np.sqrt(tot) / max(1e-6, out.std() / np.sqrt(tot)) * 1.0 if out.std() > 0 else out

    def coords(self):
        ii, jj = self._ij
        return self.a0 + (jj + 0.5) * self.px, self.b0 + (ii + 0.5) * self.px


def _gauss(x, mu, s):
    return np.exp(-0.5 * ((x - mu) / s) ** 2)


def _over(acc, col, alpha):
    """'over' compositing of colour col (sRGB 0..255) with per-pixel alpha onto acc (premultiplied RGB + A)."""
    a = np.clip(alpha, 0, 1).astype(np.float32)
    c = np.asarray(col, np.float32) / 255
    acc[..., :3] = c[None, None, :] * a[..., None] + acc[..., :3] * (1 - a[..., None])
    acc[..., 3] = a + acc[..., 3] * (1 - a)


def _lic(R, field_, tangent, length_m=1.5, steps=10):
    """Smear a field along the tangent field (line integral convolution): streaks along the traffic."""
    from scipy.ndimage import map_coordinates

    ii, jj = R._ij
    acc = field_.copy()
    h = length_m / R.px / steps
    for sgn in (1, -1):
        pi, pj = ii.astype(np.float32), jj.astype(np.float32)
        for _ in range(steps):
            ti = map_coordinates(tangent[..., 1], [pi, pj], order=0, mode="nearest")
            tj = map_coordinates(tangent[..., 0], [pi, pj], order=0, mode="nearest")
            pi, pj = pi + sgn * h * ti, pj + sgn * h * tj
            acc += map_coordinates(field_, [pi, pj], order=1, mode="nearest")
    return acc / (2 * steps + 1)


# ================================================================================================ 2. grime maps
def _regions_geoms(layers, extent):
    E = box(extent[0], extent[2], extent[1], extent[3])
    regs = []
    for r in layers["surfaces"]["regions"]:
        try:
            g = shapely.make_valid(Polygon(r["outline"], r.get("holes") or [])).buffer(0).intersection(E)
        except Exception:
            continue
        if not g.is_empty:
            regs.append((r, g))
    return regs


def _features(layers, with_defects=False):
    """Covers / grates (centre, radius, kind) from furniture (what genc draws as cover decals); with_defects adds
    the surfaces layer's cover defects (their positions can be ~1 m off the furniture ones: stains beside, not round)."""
    items = []
    for it in (layers.get("furniture") or {}).get("items", []):
        if it.get("kind") in COVER_KINDS:
            s = it.get("size_m", 0.6)
            s = max(s) if isinstance(s, (list, tuple)) else float(s)
            items.append((np.asarray(it["at"], float), s / 2, it["kind"]))
    for d in (layers["surfaces"].get("defects", []) if with_defects else []):
        if d.get("type") in ("manhole", "grate", "valve") and d.get("at"):
            c = np.asarray(d["at"], float)
            if all(np.hypot(*(c - q)) > 0.6 for q, _, _ in items):
                s = d.get("size", 0.6)
                items.append((c, (float(s) if not isinstance(s, str) else 0.6) / 2, d["type"]))
    return items


def _stop_features(layers):
    """Centres and lines of the features traffic brakes for: zebra bars, give-way teeth/triangles, stop lines."""
    from .. import paint as PT

    out = []
    for m in layers["markings"].get("markings", []):
        mid = str(m.get("id", ""))
        if mid.startswith(("zebra", "teeth", "stop_line", "giveway")) and not mid.startswith("zebra_n_cycle"):
            try:
                g = PT.marking_geom(m)
            except Exception:
                g = None
            if g is not None and not g.is_empty:
                out.append(g)
    return unary_union(out) if out else Polygon()


def grime_maps(frame, extent, layers, px=0.04, seed=11, strength=1.0, regions=None):
    """World-space grime overlay of the asphalt (see module doc). frame is unused for the raster (layers are in
    the model frame) but kept for symmetry with the other passes. regions: optional [(region, geom)] already
    clipped by priority (genc's G.regions as (r, r["geom"])); else the layers' outlines in genc's priority."""
    R = _R(extent, px)
    regs = regions if regions is not None else _regions_geoms(layers, extent)
    regs = sorted(regs, key=lambda t: -(PRIORITY.index(t[0]["type"]) if t[0]["type"] in PRIORITY else len(PRIORITY)))
    label = np.full((R.H, R.W), -1, np.int32)
    for k, (r, g) in enumerate(regs):  # lowest priority first, the winners paint over
        m = R.fill(g) > 0.5
        label[m] = k
    types = np.array([r["type"] for r, _ in regs] + ["none"])
    tl = types[label]
    carriage = np.isin(tl, CARRIAGE)
    path = tl == "asphalt_path"
    asph = carriage | path
    grassy = np.isin(tl, GRASSY)
    ages = np.array([age_of(r) for r, _ in regs] + [1.0], np.float32)[label]

    # --- lane boundaries: carriage edge + raised kerbs + lane lines (not cycle lines) ------------------------
    lines = np.zeros((R.H, R.W), np.float32)
    for m in layers["markings"].get("markings", []):
        mid = str(m.get("id", ""))
        if m.get("type") in ("line", "dashes", "dashed") and not mid.startswith("cycle"):
            ln = _line_of(m)
            if ln and len(ln) > 1:
                R.line(ln, lines, 0.12)
    kerbl = np.zeros((R.H, R.W), np.float32)
    for k in layers["kerbs"]["kerbs"]:
        ln = _line_of(k)
        if ln and len(ln) > 1 and k.get("raised") != "none":
            R.line(ln, kerbl, 0.08)
    free = carriage & (lines < 0.3)
    lane_d = cv2.distanceTransform(free.astype(np.uint8), cv2.DIST_L2, 5) * px
    ds = cv2.GaussianBlur(lane_d, (0, 0), 0.25 / px)
    gy, gx = np.gradient(ds)
    gn = np.hypot(gx, gy) + 1e-9
    tangent = np.dstack([-gy / gn, gx / gn]).astype(np.float32)  # (a, b): along the lanes
    kerb_d = cv2.distanceTransform((kerbl < 0.3).astype(np.uint8), cv2.DIST_L2, 5) * px
    grass_d = cv2.distanceTransform((~grassy).astype(np.uint8), cv2.DIST_L2, 5) * px
    patch_lab = np.where(asph, label, -1)
    # joints between different asphalt regions (patch edges, resurfacing joints)
    cols = np.array([np.mean(r.get("colour", (0, 0, 0))) for r, _ in regs] + [0.0])
    edge = np.zeros((R.H, R.W), bool)
    for ax in (0, 1):  # joints only between asphalt regions that look different (not splits of one surface)
        b_ = np.roll(patch_lab, 1, axis=ax)
        edge |= (patch_lab != b_) & (patch_lab >= 0) & (b_ >= 0) & (np.abs(cols[patch_lab] - cols[b_]) >= 2)
    joint_d = cv2.distanceTransform((~edge).astype(np.uint8), cv2.DIST_L2, 5) * px

    # --- coarse grid for the streaky (LIC) layers -------------------------------------------------------------
    rng = np.random.default_rng(seed)
    acc = np.zeros((R.H, R.W, 4), np.float32)
    masks = {}
    S = strength

    # 1. tone at 1-10 m and bleached patches (stronger on old surfaces)
    tone = 0.55 * R.noise(9.0, seed + 1) + 0.35 * R.noise(3.5, seed + 2) + 0.25 * R.noise(1.2, seed + 3)
    amp = np.clip(0.6 + 0.35 * ages, 0.6, 1.4)
    darkm = np.clip(tone, 0, None) * 0.10 * amp * S
    # fine mottle at 0.25-0.6 m: the worn, patchy binder the photos show between the wheel tracks
    mott = np.clip(0.6 * R.noise(0.6, seed + 21) + 0.4 * R.noise(0.25, seed + 22) - 0.25, 0, None) * 0.07 * amp * S
    darkm = np.clip(darkm + mott * carriage, 0, 0.5)
    bleach = np.clip(np.clip(R.noise(6.0, seed + 4) - 0.4, 0, 1) * 0.10 * np.clip(ages - 0.3, 0, None), 0, 0.12) * carriage * S
    masks["tone_dark"], masks["bleach"] = darkm, bleach
    _over(acc, COL["dark"], darkm)
    _over(acc, COL["bleach"], bleach)

    # 2. wheel tracks (dark, streaky) and 3. lane-centre oil (spotty drips on a faint band)
    small = cv2.resize(rng.normal(size=(R.H // 2 + 1, R.W // 2 + 1)).astype(np.float32), (R.W, R.H), interpolation=cv2.INTER_LINEAR)
    streak = _lic(R, small, tangent, 2.0, 8)
    streak = (streak - streak.mean()) / (streak.std() + 1e-6)
    stops = _stop_features(layers)
    stop_m = R.fill(stops.buffer(0.3)) if not stops.is_empty else np.zeros((R.H, R.W), np.float32)
    stop_d = cv2.distanceTransform((stop_m < 0.5).astype(np.uint8), cv2.DIST_L2, 5) * px
    brake = np.clip(1 - stop_d / 14.0, 0, 1) ** 1.5
    track = _gauss(lane_d, 0.95, 0.3) + 0.6 * _gauss(lane_d, 2.6, 0.35)
    wheel = track * np.clip(0.21 + 0.08 * np.clip(streak, -2, 2), 0.03, None) * (1 + 0.9 * brake) * carriage * S
    masks["wheel"] = wheel
    _over(acc, COL["wheel"], wheel)
    drip_n = _lic(R, cv2.resize(rng.normal(size=(R.H // 3 + 1, R.W // 3 + 1)).astype(np.float32), (R.W, R.H)), tangent, 0.25, 4)
    drip_n = (drip_n - drip_n.mean()) / (drip_n.std() + 1e-6)
    centre = _gauss(lane_d, 1.75, 0.32) * (lane_d < 2.4)
    drips = cv2.GaussianBlur(np.clip((drip_n - 1.4) * 0.5, 0, 0.3), (0, 0), 1.0) * centre
    oil = (0.07 * centre * (1 + 0.6 * brake) + drips) * carriage * S
    masks["oil"] = oil
    _over(acc, COL["oil"], oil)

    # 4. wet-dark joints between asphalt regions
    joint = 0.28 * np.exp(-0.5 * (joint_d / 0.06) ** 2) * (0.7 + 0.3 * np.clip(streak, -1, 1)) * asph * S
    masks["joint"] = joint
    _over(acc, COL["joint"], joint)

    # 5. gutter grime along raised kerbs (road side mostly), soil wash at unkerbed grass edges
    gn1 = R.noise(0.8, seed + 5)
    gut = 0.45 * np.clip(1 - kerb_d / 0.6, 0, 1) ** 1.3 * (0.75 + 0.3 * gn1) * np.where(carriage, 1.0, 0.45) * asph * S
    soil = 0.32 * np.clip(1 - grass_d / 0.35, 0, 1) ** 1.3 * np.clip(0.6 + 0.5 * R.noise(0.6, seed + 6), 0, 1.2) * (kerb_d > 0.3) * asph * S
    masks["gutter"], masks["soil"] = gut, soil
    _over(acc, COL["gutter"], gut)
    _over(acc, COL["soil"], soil)

    # 6. stains round covers, silt fans at grates
    stain = np.zeros((R.H, R.W), np.float32)
    silt = np.zeros((R.H, R.W), np.float32)
    A, B = R.coords()
    for c, rad, kind in _features(layers):
        j0, i0 = int((c[0] - R.a0) / px), int((c[1] - R.b0) / px)
        w = int((rad + 1.6) / px)
        sl = (slice(max(0, i0 - w), min(R.H, i0 + w)), slice(max(0, j0 - w), min(R.W, j0 + w)))
        if sl[0].stop <= sl[0].start or sl[1].stop <= sl[1].start:
            continue
        rr = np.hypot(A[sl] - c[0], B[sl] - c[1])
        k_ = 0.24 if kind in ("manhole", "service_cover") else 0.16 if kind == "valve" else 0.30
        ring = np.clip(1 - (rr - rad) / (0.32 if kind != "valve" else 0.15), 0, 1) ** 1.4 * (rr > rad * 0.8)
        stain[sl] = np.maximum(stain[sl], k_ * ring)
        if kind == "grate":
            t = tangent[min(R.H - 1, max(0, i0)), min(R.W - 1, max(0, j0))]
            q = np.stack([A[sl] - c[0], B[sl] - c[1]], -1)
            along, across = q @ t, q @ np.array([-t[1], t[0]])
            fan = np.clip(1 - (along / 1.4) ** 2 - (across / 0.45) ** 2, 0, 1)
            silt[sl] = np.maximum(silt[sl], 0.45 * fan)
    sn = np.clip(0.75 + 0.35 * R.noise(0.25, seed + 7), 0.2, 1.3)
    stain, silt = stain * sn * np.where(carriage, 1.0, 0.5) * asph * S, silt * sn * asph * S
    masks["stain"], masks["silt"] = stain, silt
    _over(acc, COL["silt"], silt)
    _over(acc, COL["stain"], stain)

    # 7. tyre marks: dark streak pairs along the tangent field before stop features and in the roundabout ring
    tyre = np.zeros((R.H, R.W), np.float32)
    circ = np.isin(np.array([r["id"].split("_")[0] for r, _ in regs] + ["none"])[label], ["circulating"])
    cand = np.argwhere(carriage & ((brake > 0.2) | circ) & (np.abs(lane_d - 0.95) < 0.25))
    n_marks = int(min(160, len(cand) * px * px / 14.0))  # ~1 mark pair per 14 m2 of eligible wheel track
    for k in range(n_marks):
        i, j = cand[rng.integers(len(cand))]
        L = rng.uniform(1.2, 5.0)
        p = np.array([R.a0 + (j + .5) * px, R.b0 + (i + .5) * px])
        pts = [p]
        sgn = 1 if rng.random() < 0.5 else -1
        drift = rng.normal(0, 0.012)  # a mark curves a little off the lane line (steering while braking)
        for _ in range(int(L / 0.05)):
            ii_, jj_ = int((p[1] - R.b0) / px), int((p[0] - R.a0) / px)
            if not (0 <= ii_ < R.H and 0 <= jj_ < R.W) or not carriage[ii_, jj_]:
                break
            t = tangent[ii_, jj_]
            p = p + sgn * 0.05 * (t + drift * len(pts) * np.array([-t[1], t[0]]) * 0.05)
            pts.append(p)
        if len(pts) < 10:
            continue
        P = np.array(pts)
        t0 = tangent[i, j]
        nrm = np.array([-t0[1], t0[0]])
        val = rng.uniform(0.12, 0.35)
        wid = rng.uniform(0.14, 0.22)
        fade = np.sin(np.linspace(0, np.pi, len(P))) ** 0.5
        for off in (0.0, 1.5 if lane_d[i, j] < 1.5 else -1.5):
            if rng.random() < 0.25:
                continue  # often only one wheel left a mark
            seg = np.round(np.c_[(P[:, 0] + nrm[0] * off - R.a0) / px - .5, (P[:, 1] + nrm[1] * off - R.b0) / px - .5] * 16).astype(np.int32)
            for q in range(0, len(seg) - 1, 2):
                cv2.line(tyre, tuple(seg[q]), tuple(seg[min(q + 2, len(seg) - 1)]), float(val * fade[q]), max(1, int(wid / px)), cv2.LINE_8, 4)
    tyre = cv2.GaussianBlur(tyre, (0, 0), 0.6) * np.clip(0.6 + 0.5 * streak, 0.1, 1.2) * carriage * S
    masks["tyre"] = tyre
    _over(acc, COL["tyre"], tyre)

    # 8. sand/dust and leaf litter against kerbs, litter under tree crowns
    sand = 0.5 * np.clip(1 - kerb_d / 0.22, 0, 1) * np.clip((R.noise(0.5, seed + 8) + 0.3) * 1.2, 0, 1) * asph * S
    masks["sand"] = sand
    _over(acc, COL["sand"], sand)
    under = np.zeros((R.H, R.W), np.float32)
    for t in (layers.get("vegetation") or {}).get("trees", []):
        cw = t.get("crown_width_m", [5, 5])
        rad = float(np.mean(cw)) / 2 if isinstance(cw, (list, tuple)) else float(cw) / 2
        cv2.circle(under, tuple(int(v) for v in R.pts([t["at"]])[0]), int(rad / px * 16), 1.0, -1, cv2.LINE_AA, 4)
    under = cv2.GaussianBlur(under, (0, 0), 0.8 / px)
    p_leaf = (0.004 * np.clip(1 - kerb_d / 0.35, 0, 1) + 0.006 * under) * asph * S
    speck = rng.random((R.H, R.W)) < p_leaf
    leaf = cv2.dilate(speck.astype(np.uint8), np.ones((2, 2), np.uint8)).astype(np.float32) * 0.75
    alt = rng.random((R.H, R.W)) < 0.4
    masks["leaf"] = leaf
    _over(acc, COL["leaf"], leaf * ~alt)
    _over(acc, COL["leaf2"], leaf * alt)
    under_stain = 0.10 * under * asph * S
    masks["under_tree"] = under_stain
    _over(acc, COL["gutter"], under_stain)

    # straight alpha out
    al = np.clip(acc[..., 3], 0, 0.9) * asph
    rgb = np.where(acc[..., 3:4] > 1e-4, acc[..., :3] / np.maximum(acc[..., 3:4], 1e-4), 0.5)
    rgba = np.dstack([rgb, al]).astype(np.float32)
    return GrimeMaps(tuple(extent), px, rgba, masks, label, [r for r, _ in regs], carriage, asph, lane_d, tangent)


# ================================================================================================ 3. crisp decals
def _snake(coords, w0, seed, wob=0.015, step=0.08):
    """Variable-width wobbly band along a polyline (tar snake / overband): polygon from left/right offsets."""
    L = LineString(coords)
    if L.length < 0.05:
        return Polygon()
    s = np.arange(0, L.length + step, step)
    P = np.array([L.interpolate(min(x, L.length)).coords[0] for x in s])
    d = np.gradient(P, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    n = np.c_[-d[:, 1], d[:, 0]]
    rng = np.random.default_rng(seed)

    def smooth(k, sig):
        x = rng.normal(size=len(s) + 40)
        x = np.convolve(x, np.exp(-0.5 * (np.arange(-20, 21) / sig) ** 2), "same")[20:-20]
        return x / (x.std() + 1e-9)

    P = P + n * (wob * smooth(1, 6))[:, None]
    w = w0 * np.clip(1 + 0.35 * smooth(2, 3) + 0.15 * rng.normal(size=len(s)), 0.35, 2.0)
    taper = np.clip(np.minimum(s, L.length - s) / 0.15, 0.3, 1)
    w = w * taper
    left, right = P + n * (w / 2)[:, None], P - n * (w / 2)[:, None]
    g = shapely.make_valid(Polygon(np.r_[left, right[::-1]]))
    return g.buffer(0).simplify(min(0.004, w0 * 0.15))


def _crack_walk(p, direction, length, rng, step=0.12, jitter=0.35):
    pts = [np.asarray(p, float)]
    d = np.asarray(direction, float) / (np.linalg.norm(direction) + 1e-9)
    ang = np.arctan2(d[1], d[0])
    for _ in range(max(2, int(length / step))):
        ang += rng.normal(0, jitter) - 0.25 * (ang - np.arctan2(d[1], d[0]))
        pts.append(pts[-1] + step * np.array([np.cos(ang), np.sin(ang)]))
    return np.array(pts)


def _tangent_at(maps, p):
    i, j = maps.ij(p)
    i, j = int(np.clip(i[0], 0, maps.rgba.shape[0] - 1)), int(np.clip(j[0], 0, maps.rgba.shape[1] - 1))
    return maps.tangent[i, j]


def crisp_decals(layers, extent, maps, seed=23, density=1.0):
    """Decal polygons (model frame) for the asphalt: [{"id", "kind", "geom", "material"}].
    Materials: paint_decal_tar (sealed cracks, tar snakes, overband seals), paint_decal_ravel (ravelled spots),
    paint_decal_pothole (small cold-patched potholes). Clipped to the carriageway (road + patch regions)."""
    rng = np.random.default_rng(seed)
    regs = _regions_geoms(layers, extent)
    carr = unary_union([g for r, g in regs if r["type"] in CARRIAGE]).buffer(0)
    pths = unary_union([g for r, g in regs if r["type"] == "asphalt_path"]).buffer(0)
    out = []

    def add(kind, g, mat, clip=carr):
        g = g.intersection(clip) if clip is not None else g
        if not g.is_empty and g.area > 1e-4:
            out.append({"id": f"asph_{kind}_{len(out)}", "kind": kind, "geom": g, "material": mat})

    # tar snakes over the layer's cracks (wider, blobby seal on top of the 3 cm crack decal)
    for i, d in enumerate(layers["surfaces"].get("defects", [])):
        if d.get("type") in ("crack", "crack_network") and d.get("line"):
            add("snake", _snake(d["line"], rng.uniform(0.03, 0.05), seed + i), "paint_decal_tar", carr.union(pths))
    # overband seals along patch edges that meet other asphalt
    for r, g in regs:
        if r["type"] != "asphalt_patch":
            continue
        others = unary_union([q for rr, q in regs if rr["type"] in CARRIAGE and rr["id"] != r["id"]]).buffer(0.05)
        edge = g.boundary.intersection(others)
        for seg in getattr(edge, "geoms", [edge]):
            if seg.geom_type == "LineString" and seg.length > 0.4:
                add("seal", _snake(list(seg.coords), rng.uniform(0.035, 0.06), _seed(r["id"]) + int(seg.length * 10), wob=0.008), "paint_decal_tar")
    # generated cracks per region: transverse (across the lane), longitudinal (along it), networks, ravel, potholes
    for r, g in regs:
        if r["type"] not in CARRIAGE or g.area < 4:
            continue
        rs = np.random.default_rng(_seed(r["id"]) + seed)
        age = age_of(r)
        a0, b0, a1, b1 = g.bounds

        def pts_in(n, where=None):
            P = np.c_[rs.uniform(a0, a1, n * 6), rs.uniform(b0, b1, n * 6)]
            P = P[shapely.contains_xy(g, P[:, 0], P[:, 1])]
            if where is not None and len(P):
                P = P[where(P)]
            return P[:n]

        if cracked(r) or age >= 2:
            n_tr = int(g.area / 30 * density * (1.5 if age >= 2 else 1))
            for p in pts_in(n_tr):
                t = _tangent_at(maps, p)
                nrm = np.array([-t[1], t[0]])
                L = rs.uniform(1.2, 3.5)
                P = _crack_walk(p - nrm * L / 2, nrm, L, rs)
                add("transverse", _snake(P, rs.uniform(0.018, 0.035), int(rs.integers(1e6)), wob=0.01), "paint_decal_tar", g)
            if "longitud" in _words(r) or age >= 2:
                for p in pts_in(int(g.area / 60 * density) + 1):
                    t = _tangent_at(maps, p)
                    P = _crack_walk(p, t, rs.uniform(3, 9), rs, step=0.2, jitter=0.12)
                    add("longitudinal", _snake(P, rs.uniform(0.02, 0.04), int(rs.integers(1e6)), wob=0.012), "paint_decal_tar", g)
        if age >= 2 or "network" in _words(r):
            # alligator networks in the wheel tracks: Voronoi-ish cells of a 1-2.5 m blob
            wt = lambda P: maps.sample(P, "wheel") > 0.05
            for p in pts_in(max(1, int(g.area / 150 * density)), wt):
                rad = rs.uniform(0.6, 1.3)
                k = int(rad * rad * 30)  # 15-25 cm cells like real fatigue cracking, not a 0.5 m honeycomb
                pts = p + rs.normal(0, rad * 0.5, (k, 2))
                try:
                    vor = shapely.voronoi_polygons(shapely.MultiPoint(pts), extend_to=Point(p).buffer(rad * 2))
                except Exception:
                    continue
                blob = Point(p).buffer(rad).intersection(g)
                lines = []
                for cell in vor.geoms:
                    e = cell.exterior.intersection(blob)
                    for s_ in getattr(e, "geoms", [e]):
                        if s_.geom_type == "LineString" and s_.length > 0.05:
                            lines.append(s_)
                for s_ in lines:
                    # fade out towards the blob edge, leave some cell walls open, and let every wall wander
                    dc = Point(s_.interpolate(0.5, normalized=True)).distance(Point(p)) / rad
                    if rs.random() < 0.25 + 0.6 * dc:
                        continue
                    n_ = max(3, int(s_.length / 0.03))
                    q = np.array([s_.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, n_)])
                    tt = q[-1] - q[0]
                    nn = np.array([-tt[1], tt[0]]) / (np.linalg.norm(tt) + 1e-9)
                    wig = np.cumsum(rs.normal(0, 0.006, n_))
                    wig -= np.linspace(wig[0], wig[-1], n_)  # ends stay on the cell corners
                    q = q + nn * wig[:, None]
                    add("network", _snake(q.tolist(), rs.uniform(0.006, 0.012), int(rs.integers(1e6)), wob=0.003, step=0.04), "paint_decal_tar", g)
        if age >= 2 or ravelled_edge(r):
            # ravelled spots and a few small potholes (only within ~1.2 m of a kerb where the layer says so)
            near = (lambda P: maps.sample(P, "gutter") > 0.02) if age < 2 else None
            for p in pts_in(max(1, int(g.area / (35 if age >= 2 else 25) * density)), near):
                rx, ry = rs.uniform(0.15, 0.6), rs.uniform(0.1, 0.4)
                add("ravel", _blob(p, rx, ry, rs), "paint_decal_ravel", g)
            for p in pts_in(int(g.area / 400 * density), near):
                rr = rs.uniform(0.07, 0.15)
                add("pothole", _blob(p, rr * 1.2, rr, rs, amp=0.25), "paint_decal_pothole", g)
    # overlapping decals: one material per spot, tar wins, then potholes, then ravel
    used = Polygon()
    order = {"paint_decal_tar": 0, "paint_decal_pothole": 1, "paint_decal_ravel": 2}
    res = []
    for mat in sorted(order, key=order.get):
        gs = [d["geom"] for d in out if d["material"] == mat]
        if not gs:
            continue
        u = unary_union(gs).buffer(0).difference(used)
        used = unary_union([used, u])
        if not u.is_empty:
            res.append({"id": f"asph_{mat[len('paint_decal_'):]}", "kind": mat, "geom": u, "material": mat})
    return res


def _blob(c, rx, ry, rng, amp=0.35, n=28):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    k = 1 + amp * (0.6 * np.sin(2 * th + rng.uniform(0, 6)) + 0.4 * np.sin(3 * th + rng.uniform(0, 6))) + 0.08 * rng.normal(size=n)
    ang = rng.uniform(0, np.pi)
    x, y = rx * k * np.cos(th), ry * k * np.sin(th)
    P = np.c_[x * np.cos(ang) - y * np.sin(ang), x * np.sin(ang) + y * np.cos(ang)] + c
    return shapely.make_valid(Polygon(P)).buffer(0)


def decal_specs():
    """G.material keyword arguments for the crisp decal materials."""
    from . import tex as T

    from ..semantics import sem

    d = sem("grime_decal", "decal", "asphalt")  # sealed cracks, ravelled patches, filled potholes on the asphalt
    return {
        "paint_decal_tar": dict(rgb=(46, 45, 44), texture=T.tar_seal(), uv="tile", tile=(0.5, 0.5), rough=0.35, sem=d),
        "paint_decal_ravel": dict(rgb=(96, 94, 91), texture=T.ravelled(), uv="tile", tile=(1.0, 1.0), rough=0.95, sem=d),
        "paint_decal_pothole": dict(rgb=(56, 55, 54), texture=T.pothole_fill(), uv="tile", tile=(0.6, 0.6), rough=0.9, sem=d),
    }


# ================================================================================================ apply to a GroundC
ASPH_MATS = ("asph_fine", "asph_medium", "asph_coarse", "asph_vcoarse")


def _tris(G, prefix):
    V, F = [], []
    off = 0
    for mat, faces in G.f.items():
        if not faces or not (mat.startswith(prefix) if isinstance(prefix, str) else mat in prefix):
            continue
        v = np.asarray(G.v[mat], float)
        V.append(v)
        F.append(np.asarray(faces, np.int64) + off)
        off += len(v)
    if not V:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    return np.concatenate(V), np.concatenate(F)


def _keep_blend(path, names):
    """Undo p3d.paint.tag_paint_glb's BLEND -> MASK switch for the overlay materials (soft alpha)."""
    import struct

    path = Path(path)
    data = path.read_bytes()
    jlen = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + jlen])
    rest = data[20 + jlen:]
    for m in j.get("materials", []):
        if m.get("name") in names:
            m["alphaMode"] = "BLEND"
            m.pop("alphaCutoff", None)
            m.setdefault("extras", {}).update({"paint": True, "overlay": True})
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + len(rest)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest)


def _diff(a, b):
    """a - b, robust against invalid unions of many tiny paint triangles."""
    try:
        return a.difference(b)
    except shapely.errors.GEOSException:
        return shapely.make_valid(a).buffer(0).difference(shapely.make_valid(b).buffer(0))


def _union(gs):
    try:
        return unary_union(gs).buffer(0)
    except shapely.errors.GEOSException:
        return unary_union([shapely.make_valid(g).buffer(0) for g in gs]).buffer(0)


def apply(G, layers, frame, extent, px=0.04, seed=11, overlay=True, decals=True, cache=None, lift=0.008, strength=1.0):
    """Grime overlay + crisp decals onto a built GroundC (after genc's paint pass). Returns a report."""
    from .. import paint as PT

    rep = {}
    regions = [(r, r["geom"]) for r in getattr(G, "regions", [])] or None
    maps = grime_maps(frame, extent, layers, px=px, seed=seed, strength=strength, regions=regions)
    G.grime = maps
    V, F = _tris(G, ASPH_MATS)
    if len(F) == 0:
        return {"asphalt_triangles": 0}
    idx = PT.GroundIndex(V, F)
    # existing paint/decals in plan (world), to keep clear of
    PV, PF = _tris(G, "paint")
    ptris = shapely.polygons(np.concatenate([PV[PF][:, :, :2], PV[PF][:, :1, :2]], 1)) if len(PF) else np.array([], object)
    ptree = shapely.STRtree(ptris) if len(ptris) else None

    def clear_of_paint(gw):
        if ptree is None or gw.is_empty:
            return gw
        hit = ptree.query(gw, predicate="intersects")
        return gw if len(hit) == 0 else _diff(gw, _union(list(ptris[hit])).buffer(0.002))

    added = []
    if decals:
        dec = crisp_decals(layers, extent, maps, seed=seed + 12)
        specs = decal_specs()
        for d in dec:
            gw = clear_of_paint(PT._to_world_geom(d["geom"], frame))
            d["geom_w"] = gw
        for d, p in zip(dec, PT.drape(idx, None, [d["geom_w"] for d in dec], lift=0.001)):
            if p is None:
                continue
            if d["material"] not in G.materials:
                G.material(d["material"], **specs[d["material"]])
            rep[d["material"]] = rep.get(d["material"], 0) + PT.add_piece(G, d["material"], p)
            added.append(d["geom_w"])
    if overlay:
        # The overlay is a copy of every asphalt triangle lifted `lift` (8 mm) along its normal: above paint and
        # decals (1 mm), so nothing needs cutting, and more than the 5 mm gap p3d.zfight counts as coplanar, so
        # neither overlap check (ground vs ground, paint vs paint) sees it. Under paint and covers its alpha drops
        # to 30 % (paint gets a little dirty, stays readable).
        PV, PF = _tris(G, "paint")
        R = _R(maps.extent, maps.px)
        pm = np.zeros((R.H, R.W), np.float32)
        if len(PF):
            PT_ab = frame.to_frame(PV)[:, :2][PF]
            pts = np.round(np.c_[(PT_ab[..., 0].ravel() - R.a0) / R.px - .5, (PT_ab[..., 1].ravel() - R.b0) / R.px - .5] * 16).astype(np.int32).reshape(-1, 3, 2)
            cv2.fillPoly(pm, list(pts), 1.0, cv2.LINE_AA, 4)
        pm = np.clip(pm, 0, 1)
        maps.rgba[..., 3] *= 1 - 0.7 * pm
        maps.masks["paint"] = pm
        T = V[F]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        ok = np.linalg.norm(n, axis=1) > 1e-12
        T, n = T[ok], n[ok]
        n = n / np.linalg.norm(n, axis=1, keepdims=True)
        up = n[:, 2] >= 0
        Vo = (T + lift * np.where(up[:, None], n, -n)[:, None, :]).reshape(-1, 3)
        Fo = np.arange(len(Vo)).reshape(-1, 3)
        uv = maps.uv(frame.to_frame(Vo)[:, :2])
        img = maps.image()
        G.material("paint_grime", (128, 128, 128), texture=img, uv="fit", tile=(1.0, 1.0), rough=0.9,
                   sem=("grime_decal", "overlay", "asphalt"))
        G.materials["paint_grime"].update(alpha_mode="BLEND", no_maps=True, double=True)
        rep["overlay_faces"] = G.add_mesh("paint_grime", Vo, Fo, uv=uv, col=np.ones((len(Vo), 3)))
        rep["overlay_px"] = list(img.size)
        orig = G.export

        def export(path, extras=None, _orig=orig):
            nfaces = _orig(path, extras)
            _keep_blend(path, ("paint_grime",))
            return nfaces

        G.export = export
    rep["asphalt_triangles"] = int(len(F))
    return rep
