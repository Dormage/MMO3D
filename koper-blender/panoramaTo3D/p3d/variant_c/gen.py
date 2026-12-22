"""Version B ground generator: builds the ground straight from the three measured layers.

    kerbs.json    -> typed kerb ribbons (barrier / low / edging / dropped / sloped / mountable), measured heights,
                     colours; their strips are cut out of the surfaces; their lines drive the drape (each side of a
                     kerb gets its own level) and the gutter grime
    surfaces.json -> regions (type, daylight colour) draped on the terrain, each with a fine tiling texture of its
                     material and vertex colours for the measured colour and slow tone; defects become surface splits
                     (resurfaced patches, bare soil, needle litter) and decals (crack seal, covers, repaired potholes)
    markings.json -> paint in the groundgen formats, plus the road text

The model file supplies only what the layers lack: island outlines where a kerb ring decides them (`overrides`),
markings to drop, props.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import shapely
import shapely.affinity
from PIL import Image
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import substring, unary_union

from ..groundgen import clean, wobble
from ..textures import sign_face
from . import tex as T
from .kitb import GroundB, Noise, lin

# --- materials: generator, tile size (m) ---------------------------------------------------------------------
MATS = {
    "asph_road": (lambda: T.stones(1024, 2.0, (2, 11), 0.62, (70, 69, 68), seed=1), 2.0),
    "asph_path": (lambda: T.stones(1024, 1.5, (1.5, 6), 0.6, (78, 77, 76), seed=2), 1.5),
    "grass_lawn": (lambda: T.blades(1024, 1.0, count=32000, ground=(66, 84, 40), seed=3, clover=0.2), 1.0),
    "grass_rough": (lambda: T.blades(1024, 1.5, count=34000, straw=0.22, clover=0.35, soil=0.04, seed=4), 1.5),
    "setts": (lambda: T.setts(rows=7, joint_mm=14, base=(196, 192, 188), joint=(58, 56, 58)), 1.0),
    "pavers": (lambda: T.pavers_grass(cells=4, rib_frac=0.3, concrete=(196, 190, 172)), 1.2),
    "concrete": (lambda: T.concrete(), 2.0),
    "blocks": (lambda: T.blocks(), 1.2),
    "red": (lambda: T.granules(), 1.0),
    "shrubs": (lambda: T.foliage_bed(), 1.5),
    "gravel": (lambda: T.gravel(), 1.5),
    "litter": (lambda: T.litter(), 1.0),
    "soil": (lambda: T.soil(), 1.0),
    "flat": (lambda: T.flat((150, 150, 150)), 4.0),
    "kerb_concrete": (lambda: T.kerb(), 1.0),
    "kerb_granite": (lambda: T.granite(), 1.0),
    "paint": (lambda: T.paint(wear=0.1), 1.0),
    "paint_worn": (lambda: T.paint(base=(226, 226, 220), wear=0.45, seed=28), 1.0),
    "seal": (lambda: T.seal(), 0.5),
    "cover_manhole": (lambda: T.cover("manhole", (150, 150, 150)), 1.0),
    "cover_valve": (lambda: T.cover("valve", (150, 150, 150), seed=32), 1.0),
    "cover_grate": (lambda: T.cover("grate", (150, 150, 150), seed=33), 1.0),
    "cover_square": (lambda: T.cover("square", (150, 150, 150), seed=34), 1.0),
}
LUMA_ONLY = {"pavers", "shrubs", "litter"}
CELL = {"asph_road": 0.8, "asph_path": 1.0, "grass_lawn": 1.2, "grass_rough": 1.2, "setts": 0.8, "flat": 4.0}
# tone variation per material: (amplitude, scale m) pairs of slow noise
TONE = {"asph_road": [(0.035, 4.0), (0.02, 1.6)], "asph_path": [(0.03, 2.5), (0.015, 1.0)], "grass_lawn": [(0.05, 3.0), (0.04, 1.2)],
        "grass_rough": [(0.08, 2.0), (0.06, 0.9)], "setts": [(0.04, 3.0)], "pavers": [(0.06, 2.0)], "flat": []}


def load_tex(key, cache: Path):
    """Generate a tiling texture once and keep it (JPEG + height) in the cache folder."""
    cache.mkdir(parents=True, exist_ok=True)
    jp, hp, mp = cache / f"{key}.jpg", cache / f"{key}_h.npy", cache / f"{key}.json"
    if jp.exists() and hp.exists() and mp.exists():
        im = Image.open(jp)
        im.load()
        im.info["height"] = np.load(hp).astype(np.float32)
        im.info["relief"] = json.loads(mp.read_text())["relief"]
        return im
    im = MATS[key][0]()
    im.convert("RGB").save(jp, quality=90)
    np.save(hp, np.asarray(im.info["height"], np.float16))
    mp.write_text(json.dumps({"relief": im.info["relief"]}))
    return load_tex(key, cache)


def brighten(im, k):
    """Scale a texture in linear light by k (gives vertex colours headroom); keeps its height field."""
    a = lin(np.asarray(im.convert("RGB"), float)) * k
    s = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - 0.055) * 255
    buf = io.BytesIO()
    Image.fromarray(np.clip(s, 0, 255).astype(np.uint8)).save(buf, "JPEG", quality=90)
    buf.seek(0)
    out = Image.open(buf)
    out.load()
    out.info["height"], out.info["relief"] = im.info["height"], im.info["relief"]
    if "slabs" in im.info:
        out.info["slabs"] = im.info["slabs"]
    return out


def mat_key(r):
    t, c = r["type"], r.get("colour", (150, 150, 150))
    if t == "asphalt_road":
        return "asph_road"
    if t == "asphalt_path":
        return "asph_path"
    if t == "grass":
        return "grass_lawn" if c[1] - (c[0] + c[2]) / 2 > 30 else "grass_rough"
    if t in ("concrete", "concrete_steps"):
        return "concrete"
    if t == "planted_bed":
        return "red" if c[0] > c[1] + 30 else "shrubs"
    if t == "paving":
        return "red"
    if t in ("gravel", "dirt"):
        return "gravel"
    if t in ("pavers", "blocks", "setts", "litter", "soil"):
        return t
    if t == "under_building":
        return "flat"
    return "asph_path"


def smooth_line(line, window=1.5, corner_deg=55.0):
    """Take the cm jitter of a snapped kerb line out: resample at 0.25 m and average over `window` metres, keeping
    true corners (turns sharper than corner_deg within 1 m) and the end points fixed."""
    P = np.asarray(line, float)
    closed = np.allclose(P[0], P[-1])
    L = LineString(P)
    if L.length < 1.0:
        return [tuple(p) for p in P]
    n = max(3, int(L.length / 0.25) + 1)
    s = np.linspace(0, L.length, n)
    Q = np.array([L.interpolate(v).coords[0] for v in s])
    # corners: heading change over +-0.5 m
    fixed = np.zeros(n, bool)
    fixed[[0, -1]] = not closed
    for k in range(n):
        a, b = Q[max(0, k - 2)], Q[min(n - 1, k + 2)]
        if k - 2 < 0 or k + 2 >= n:
            continue
        d0, d1 = Q[k] - a, b - Q[k]
        c = np.dot(d0, d1) / (np.linalg.norm(d0) * np.linalg.norm(d1) + 1e-9)
        if np.degrees(np.arccos(np.clip(c, -1, 1))) > corner_deg:
            fixed[max(0, k - 1):k + 2] = True
    w = max(1, int(round(window / 0.25 / 2)))
    out = Q.copy()
    for k in range(n):
        if fixed[k]:
            continue
        idx = np.arange(k - w, k + w + 1)
        idx = idx % (n - 1) if closed else np.clip(idx, 0, n - 1)
        # stop the window at corners
        out[k] = Q[idx].mean(0)
    if closed:
        out[-1] = out[0]
    return [tuple(p) for p in LineString(out).simplify(0.008).coords]


def polys(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def blob(c, rx, ry, seed, amp=0.15):
    """Irregular rounded patch (ellipse with a wobbled edge)."""
    e = shapely.affinity.scale(Point(c).buffer(1.0, 24), rx, ry)
    return wobble(e, amp * min(rx, ry), max(0.3, min(rx, ry)), seed=seed)


def crack_geom(line, width, seed, network=False):
    """Sealed crack: the measured polyline made to wander a few cm, with short branches for networks."""
    rng = np.random.default_rng(seed)
    L = LineString(line)
    n = max(4, int(L.length / 0.08))
    s = np.linspace(0, L.length, n)
    pts = np.array([L.interpolate(v).coords[0] for v in s])
    t = np.gradient(pts, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    nrm = np.c_[-t[:, 1], t[:, 0]]
    off = np.cumsum(rng.normal(0, 0.012, n))
    off -= np.linspace(off[0], off[-1], n)
    off += 0.02 * np.sin(s / rng.uniform(0.3, 0.7) + rng.uniform(0, 6))
    main = LineString(pts + nrm * off[:, None])
    parts = [main.buffer(width / 2, cap_style="round", quad_segs=2)]
    nb = rng.integers(3, 7) if network else rng.integers(0, 3)
    for _ in range(nb):
        p0 = np.array(main.interpolate(rng.uniform(0.1, 0.9) * main.length).coords[0])
        ang = rng.uniform(0, 2 * np.pi)
        q = [p0]
        for _ in range(rng.integers(4, 14)):
            ang += rng.normal(0, 0.35)
            q.append(q[-1] + 0.1 * np.array([np.cos(ang), np.sin(ang)]))
        parts.append(LineString(q).buffer(width * 0.3, cap_style="round", quad_segs=2))
    return unary_union(parts).simplify(0.003)


def text_polys(text, centre, direction, size, font=None):
    """Road text as polygons: letters `size`=(width across, letter length along) and readable for a driver
    heading `direction`. The model frame is mirrored (b is to the right of a), so the driver's right is +90 deg."""
    import cv2
    from PIL import ImageDraw, ImageFont

    from p3d.fonts import bold_font

    f = ImageFont.truetype(font or bold_font(), 200)
    l, t, r, b = f.getbbox(text)
    im = Image.new("L", (r - l + 20, b - t + 20), 0)
    ImageDraw.Draw(im).text((10 - l, 10 - t), text, fill=255, font=f)
    m = np.asarray(im)
    cs, hier = cv2.findContours((m > 127).astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    H, W = m.shape
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    right = np.array([-d[1], d[0]])
    out = []
    for i, c in enumerate(cs):
        if hier[0][i][3] != -1:
            continue
        ring = c[:, 0, :].astype(float)
        holes = [cs[j][:, 0, :].astype(float) for j in range(len(cs)) if hier[0][j][3] == i]

        def tr(q):
            x = (q[:, 0] - W / 2) / W * size[0]
            y = (H / 2 - q[:, 1]) / H * size[1]
            return np.asarray(centre) + x[:, None] * right + y[:, None] * d

        if len(ring) >= 3:
            p = Polygon(tr(ring), [tr(h) for h in holes if len(h) >= 3]).buffer(0)
            out += polys(p)
    return out


# ================================================================================================================
def generate(frame, terrain, extent, layers, overrides=(), drop_markings=(), props=(), cache=None, report=None):
    kb, sf, mk = layers["kerbs"], layers["surfaces"], layers["markings"]
    G = GroundB(frame, terrain, extent)
    E = G.extent
    noise = Noise(extent, seed=5)
    rep = report if report is not None else {}

    # --- textures ---------------------------------------------------------------------------------------------
    texs = {k: load_tex(k, cache) for k in MATS}

    # --- kerbs: lines for the drape, strips, ribbons later --------------------------------------------------
    kerbs = []
    strips = Polygon()
    for k in kb["kerbs"]:
        line = smooth_line([tuple(map(float, p)) for p in k["line"]])
        L = LineString(line)
        if L.length < 0.3 or not L.intersects(E):
            continue
        side = 1 if k["raised"] == "left" else -1
        tw0, fw0, h0 = k.get("top_width_m", 0.15), k.get("face_width_m", 0.0), k.get("height_m", 0.12)
        secs = sorted(k.get("sections") or [], key=lambda q: q["from_m"])
        sections = []
        cur = 0.0
        for q in secs:
            s0, s1 = max(q["from_m"], cur), min(q["to_m"], L.length)
            if s0 > cur + 1e-6:
                sections.append([cur, s0, k["type"], h0, fw0, tw0])
            if s1 > s0:
                sections.append([s0, s1, q["type"], q.get("height_m", h0), q.get("face_width_m", fw0), tw0])
                cur = s1
        if cur < L.length - 1e-6:
            sections.append([cur, L.length, k["type"], h0, fw0, tw0])
        for q in sections:
            q[3] = max(float(q[3]), 0.012)
            if q[2] in ("sloped", "mountable") and q[4] < 0.1:
                q[4] = 0.8 if q[2] == "sloped" else 0.3
            if q[2] == "sloped":
                q[4] = min(q[4], 0.5)  # lowered stones: the measured 0.8-1.1 m includes the blur of the 0.25 m grid
        sp = clean(G.kerb_strip(line, side, sections)).intersection(E)
        kerbs.append({"id": k["id"], "line": line, "side": side, "sections": sections, "colour": k.get("colour", (172, 172, 166)),
                      "mat": "kerb_granite" if k.get("material") == "granite" else "kerb_concrete", "skip": strips, "strip": sp})
        strips = clean(unary_union([strips, sp]))
        G.kerb_lines.append(L)
    G.strips = strips

    # --- regions: reconcile with the kerbs ------------------------------------------------------------------
    regs = []
    for r in sf["regions"]:
        g = clean(Polygon(r["outline"], r.get("holes") or []))
        if g.is_empty:
            continue
        regs.append({**r, "geom": g})
    byid = {r["id"]: r for r in regs}
    merge = []  # pieces to hand to their neighbours
    for ov in overrides:  # island outlines decided by a kerb ring
        g = clean(ov["geom"]).intersection(E)
        src = byid[ov["from"]]
        new = {**src, **{k: v for k, v in ov.items() if k not in ("geom", "from")}, "geom": g}
        new["id"] = ov.get("id", src["id"] + "_kerbed")
        new["_kerbed"] = True  # its outline is the kerb ring: it never takes leftovers
        for r in regs:
            r["geom"] = clean(r["geom"].difference(g))
        if ov.get("replace", True):
            merge += polys(src["geom"])
            src["geom"] = Polygon()
        regs.append(new)
    for r in regs:
        if r["type"] == "kerb":
            merge += polys(r["geom"])
            r["geom"] = Polygon()
        elif r["geom"].area < 0.05:
            merge += polys(r["geom"])
            r["geom"] = Polygon()
    regs = [r for r in regs if not r["geom"].is_empty]

    def give(piece):
        best, bw = None, 0.0
        tree_c = piece.buffer(0.05)
        for r in regs:
            if r.get("_kerbed") or not r["geom"].intersects(tree_c):
                continue
            w = r["geom"].intersection(tree_c).area
            if w > bw:
                best, bw = r, w
        if best is None:
            best = min((r for r in regs if not r.get("_kerbed")), key=lambda r: r["geom"].distance(piece))
        best["geom"] = clean(unary_union([best["geom"], piece]))

    for piece in sorted(merge, key=lambda p: -p.area):
        if piece.area > 1e-4:
            give(piece)
    # each side of a kerb belongs to one surface: bands of 0.4 m either side take the dominant region there
    moved = 0.0
    tree = None
    for kk in kerbs:
        L = LineString(kk["line"])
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
                best = max(inside, key=lambda t: t[1])[0]
                for r, a in inside:
                    if r is not best:
                        moved += a
                        r["geom"] = clean(r["geom"].difference(band))
                best["geom"] = clean(unary_union([best["geom"], band]))
    rep["kerb_band_reassigned_m2"] = round(moved, 2)
    # kerb strips are built as kerbs
    for r in regs:
        r["geom"] = clean(r["geom"].difference(strips))

    # --- material headroom and pieces ----------------------------------------------------------------------
    defects = sf.get("defects", [])
    pieces = []  # (region-like dict, geom)
    for r in regs:
        r["mat"] = mat_key(r)
        if not r["geom"].is_empty and r["geom"].area > 1e-4:
            pieces.append((r, r["geom"]))

    def split(geom_cut, attrs, types):
        nonlocal pieces
        out = []
        for r, g in pieces:
            if r["type"] in types and g.intersects(geom_cut):
                inner = clean(g.intersection(geom_cut))
                outer = clean(g.difference(geom_cut))
                if inner.area > 0.01:
                    out.append(({**r, **attrs}, inner))
                if outer.area > 0.001:
                    out.append((r, outer))
            else:
                out.append((r, g))
        pieces = out

    for i, d in enumerate(defects):
        t = d["type"]
        if t == "patch":
            split(clean(Polygon(d["outline"])), {"colour": d["colour"], "id": f"patch{i}", "patch": True}, ("asphalt_road",))
        elif t == "bare_soil":
            if "outline" in d:
                P = Polygon(d["outline"])
                a0, b0, a1, b1 = P.bounds
                g = blob(((a0 + a1) / 2, (b0 + b1) / 2), (a1 - a0) / 2 * 0.9, (b1 - b0) / 2 * 0.9, seed=i)
            else:
                g = wobble(LineString(d["line"]).buffer(0.22), 0.08, 1.0, seed=i)
            split(clean(g), {"colour": d["colour"], "mat": "soil", "id": f"soil{i}", "type": "grass"}, ("grass",))
        elif t == "stain" and "outline" in d:
            P = Polygon(d["outline"])
            a0, b0, a1, b1 = P.bounds
            g = blob(((a0 + a1) / 2, (b0 + b1) / 2), (a1 - a0) / 2 * 0.85, (b1 - b0) / 2 * 0.85, seed=i, amp=0.25)
            split(clean(g), {"colour": (128, 102, 70), "mat": "litter", "id": f"litter{i}", "type": "grass"}, ("grass", "asphalt_path"))
    # mowing stripes on the roundabout's grass island
    stripes = []
    for r, g in pieces:
        if "rb_grass" in r["id"] and g.area > 1.0:
            a0, b0, a1, b1 = g.bounds
            ang = np.radians(35)
            for k, o in enumerate(np.arange(-80, 80, 1.6)):
                d = np.array([np.cos(ang), np.sin(ang)])
                n = np.array([-d[1], d[0]])
                c = np.array(g.centroid.coords[0]) + n * o
                band = Polygon([c - d * 60, c + d * 60, c + d * 60 + n * 1.6, c - d * 60 + n * 1.6])
                q = clean(g.intersection(band))
                if q.area > 0.01:
                    stripes.append(({**r, "stripe": 1.04 if k % 2 else 0.96}, q))
        else:
            stripes.append((r, g))
    pieces = stripes
    # bands along kerbs so the vertex colours can fade (gutter grime, dry grass at kerbs)
    band = clean(unary_union([L.buffer(0.4, cap_style="flat") for L in G.kerb_lines])).intersection(E)
    out = []
    for r, g in pieces:
        if r["mat"] in ("asph_road", "grass_lawn", "grass_rough") and g.intersects(band):
            for q in (clean(g.intersection(band)), clean(g.difference(band))):
                if q.area > 0.001:
                    out.append((r, q))
        else:
            out.append((r, g))
    pieces = out

    # brighten each texture so every colour it must show is reachable by a vertex colour <= 1
    need = {}
    for r, g in pieces:
        need.setdefault(r["mat"], []).append(r.get("colour", (150, 150, 150)))
    means = {}
    for key, cols in need.items():
        M = T.mean_srgb(texs[key])
        k = float(np.max(lin(np.array(cols, float) * 1.12) / lin(M)))
        if k > 1.0 and key != "flat":
            texs[key] = brighten(texs[key], k)
        means[key] = T.mean_srgb(texs[key]) if key != "flat" else np.array([150.0, 150, 150])
    for key in MATS:
        means.setdefault(key, T.mean_srgb(texs[key]))
    for key, (fn, tile) in MATS.items():
        uv = "fit" if key in ("setts", "kerb_concrete", "kerb_granite") or key.startswith("cover_") else "tile"
        rough = {"paint": 0.7, "seal": 0.55, "kerb_granite": 0.75}.get(key, 0.9)
        G.material(key, (128, 128, 128), texture=texs[key], uv=uv, tile=(tile, tile), rough=rough)
    rep["texture_means"] = {k: np.round(v).tolist() for k, v in means.items()}

    def colour_fn(r):
        C = np.asarray(r.get("colour", (150, 150, 150)), float) * r.get("stripe", 1.0)
        M = means[r["mat"]]
        tone = TONE.get(r["mat"], [(0.04, 2.0)])
        seed = hash(r["mat"]) % 97 + (7 if r.get("patch") else 0)
        kind = r["mat"]

        def f(P):
            v = np.ones(len(P))
            for j, (amp, sc) in enumerate(tone):
                v += amp * np.clip(noise(P, sc, seed + j), -2.5, 2.5)
            col = C[None, :] * v[:, None]
            if kind == "asph_road":
                d = G.kerb_dist(P)
                col *= (1 - 0.3 * np.clip(1 - d / 0.4, 0, 1))[:, None]
            elif kind.startswith("grass"):
                d = G.kerb_dist(P)
                w = 0.3 * np.clip(1 - d / 0.4, 0, 1)[:, None]
                col = col * (1 - w) + col * np.array([1.12, 1.02, 0.8]) * w
            m = lin(col) / lin(M)[None, :]
            if kind in LUMA_ONLY:  # textures with their own colours (grass in pavers, shrubs): match brightness only
                y = (m * np.array([0.2126, 0.7152, 0.0722])).sum(1, keepdims=True)
                m = np.repeat(y, 3, 1)
            return np.clip(m, 0, 1)

        return f

    # --- drape the surfaces --------------------------------------------------------------------------------
    rb = next((k for k in kerbs if k["id"] == "rb_grass"), None)
    if rb is not None:
        R = np.array(rb["line"])
        A_ = np.c_[2 * R[:, 0], 2 * R[:, 1], np.ones(len(R))]
        cx, cy, c0 = np.linalg.lstsq(A_, (R ** 2).sum(1), rcond=None)[0]
        rb_c, rb_r = np.array([cx, cy]), float(np.sqrt(c0 + cx ** 2 + cy ** 2))
        n_around = int(round(2 * np.pi * (rb_r + 0.8) / 1.0))
    for r, g in pieces:
        key = r["mat"]
        cf = colour_fn(r)
        if key == "setts" and rb is not None:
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

    # --- kerb ribbons ----------------------------------------------------------------------------------------
    nk = 0
    for kk in kerbs:
        nk += G.kerb_ribbon(kk["line"], kk["side"], kk["sections"], kk["colour"], kk["mat"], skip=kk["skip"].buffer(-0.01),
                            tex_mean=means[kk["mat"]])
    rep["kerb_triangles"] = nk

    # --- decals: covers, crack seal, repaired potholes, splashes, weeds --------------------------------------
    def const_colour(c, key):
        m = np.clip(lin(np.asarray(c, float)) / lin(means[key]), 0, 1)
        return lambda P: np.repeat(m[None, :], len(P), 0)

    def fit_uv(c, size):
        return lambda P: np.c_[(P[:, 0] - c[0]) / size + 0.5, (P[:, 1] - c[1]) / size + 0.5]

    ndec = {}
    for i, d in enumerate(defects):
        t = d["type"]
        if t in ("manhole", "valve", "grate"):
            c, size, col = d["at"], float(d.get("size", 0.6)), d.get("colour", (70, 62, 56))
            if t == "grate":
                rusty = col[0] - col[2] > 30 or size >= 0.6
                key = "cover_square" if rusty else "cover_grate"
                geom = box(c[0] - size / 2, c[1] - size / 2, c[0] + size / 2, c[1] + size / 2)
            else:
                key = "cover_manhole" if t == "manhole" else "cover_valve"
                size = size + (0.12 if t == "manhole" else 0.06)  # concrete collar
                geom = Point(c).buffer(size / 2, 16)
            G.decal(key, geom, const_colour(col, key), fit_uv(c, size))
        elif t == "crack":
            g = crack_geom(d["line"], 0.022, seed=i, network="network" in d.get("size", ""))
            G.decal("seal", g, const_colour(d.get("colour", (60, 60, 62)), "seal"))
        elif t == "pothole":
            g = blob(d["at"], d["size"] * 0.75, d["size"] * 0.6, seed=i)
            G.decal("asph_road", g, const_colour(d.get("colour", (80, 80, 82)), "asph_road"))
        elif t == "stain" and "at" in d:
            g = blob(d["at"], d["size"] / 2, d["size"] / 2.6, seed=i, amp=0.35)
            G.decal("paint_worn", g, const_colour(d["colour"], "paint_worn"))
        elif t == "weeds":
            L = LineString(d["line"])
            G._kerb_index()
            for s in np.arange(0.5, L.length, 1.0):
                p = np.array(L.interpolate(s).coords[0])
                dd, j = G._kd.query(p)
                if dd > 0.6:
                    continue
                foot, n = G._kp[j], G._kn[j]
                for sg in (1, -1):
                    c = foot + n * sg * 0.06
                    if not strips.contains(Point(c)):
                        G.decal("grass_rough", blob(c, 0.09, 0.05, seed=int(s * 10)), const_colour((96, 112, 58), "grass_rough"))
                        break
        else:
            continue
        ndec[t] = ndec.get(t, 0) + 1
    rep["decals"] = ndec

    # --- markings --------------------------------------------------------------------------------------------
    drop = set(drop_markings)
    nm = 0
    for m in mk["markings"]:
        if m.get("id") in drop or m.get("group") in drop:
            continue
        mat = "paint_worn" if m.get("wear", 0) > 0.4 else "paint"
        t = m["type"]
        if t == "line":
            G.line(m["line"], width=m.get("width", 0.12), mat=mat)
        elif t == "dashed":
            G.line(m["line"], width=m.get("width", 0.12), dash=m["dash"], gap=m["gap"], phase=m.get("phase", 0.0), mat=mat)
        elif t == "zebra":
            G.zebra(m["start"], m["end"], m["length"], stripe=m.get("stripe", 0.5), gap=m.get("gap", 0.5), mat=mat)
        elif t == "squares":
            G.squares(m["start"], m["end"], size=m.get("size", 0.5), gap=m.get("gap", 0.5), mat=mat)
        elif t == "arrow":
            G.arrow(m["tip"], m["direction"], length=m.get("length", 5.0), kind=m.get("kind", "straight"), mat=mat)
        elif t == "polygon":
            G.mark(Polygon(m["outline"]).buffer(0), mat=mat)
        elif t == "hatch":
            P_ = Polygon(m["outline"]).buffer(0)
            if m.get("border"):
                G.mark(P_.difference(P_.buffer(-m["border"])), mat=mat)
            inner = P_.buffer(-m.get("border", 0.0))
            ang = np.radians(m.get("angle_deg", 45.0))
            dvec, nvec = np.array([np.cos(ang), np.sin(ang)]), np.array([-np.sin(ang), np.cos(ang)])
            c = np.array(P_.centroid.coords[0])
            Rr = np.hypot(*(np.array(P_.bounds[2:]) - P_.bounds[:2]))
            for k in np.arange(-Rr, Rr, m.get("spacing", 1.0)):
                st = LineString([c + nvec * k - dvec * Rr, c + nvec * k + dvec * Rr]).buffer(m.get("width", 0.3) / 2, cap_style="flat")
                g = st.intersection(inner)
                if not g.is_empty and g.area > 0.02:
                    G.mark(g, mat=mat)
        elif t == "triangle_outline":
            outer = Polygon(m["outline"])
            G.mark(outer.difference(outer.buffer(-m.get("width", 0.3))), mat=mat)
        else:
            continue
        nm += 1
    for tx_ in mk.get("text", []):
        for p in text_polys(tx_["text"], tx_["at"], tx_["direction"], tx_.get("size", (1.8, 1.6))):
            G.mark(p, mat="paint")
        nm += 1
    rep["markings"] = nm

    # --- props -----------------------------------------------------------------------------------------------
    G.material("steel", (120, 124, 128), rough=0.5, metal=0.6)
    G.material("lamp", (210, 212, 214), rough=0.3)
    G.material("bollard", (220, 60, 50), rough=0.6)
    G.material("bollard_white", (232, 232, 228), rough=0.5)
    for k in ("give_way", "no_stopping", "no_parking", "delineator", "keep_right", "roundabout", "right"):
        G.material(f"sign_{k}", (230, 230, 230), rough=0.4, texture=sign_face(k), uv="fit")
    for p in props:
        if p["type"] == "lamp_post":
            G.lamp(p["at"], height=p.get("height", 9.0), arm=p.get("arm", 1.5), facing_ab=p.get("facing", (0, -1)), name=p.get("note"))
        elif p["type"] == "sign":
            G.sign(p["at"], p["kind"], facing_ab=p["facing"], size=p.get("size", 0.6), plate_z=p.get("plate_z", 2.2), name=p.get("note"))
        elif p["type"] == "dome":
            G.dome(p["at"])
        elif p["type"] == "bollard":
            G.bollard(p["at"], height=p.get("height", 0.9), mat=p.get("material", "bollard"))
    rep["pieces"] = len(pieces)
    rep["kerb_folds_removed"] = G.drop_overlaps()
    return G
