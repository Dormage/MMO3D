"""Vegetation candidates of an area job, measured in the lidar and cut out of the panoramas, as contact sheets.

    uv run python -m tools.vegfind <area_dir> --out out/<name>/find [--exclude-cls 8] [--per-sheet 8] [--views 3]

Steps (build-vegetation skill, steps 1-3):
  1. point classes, a 0.5 m canopy height model (CHM) of the points that are neither ground (2) nor building (6, plus
     --exclude-cls) and outside the building footprints, and an NDVI map of the same points;
  2. per candidate (3dkp's trees.json, plus CHM blobs above 1 m that no candidate covers: shrubs and missed trees):
     trunk position (lowest points under the crown), height (98th percentile above the terrain), crown base, crown
     widths along the two main axes, point count, NDVI, greyness, footprint area and the height profile, so poles,
     flagpoles, awnings and parasols can be told from trees;
  3. per candidate a row: orthophoto crop (top down, crown circle), the lidar points from the side (two directions,
     coloured by the lidar RGB, scale in metres) and crops from the panoramas that see it best (4-40 m away, least
     hidden by buildings in the lidar, most of the crop inside the tiles present, newest first on ties), labelled with
     the panorama date.

Output: candidates.json (all measures), overview.jpg (orthophoto with numbered candidates), sheet_<k>.jpg.
Panorama crops are Street View pixels: they stay local (never commit or publish them).
"""
from __future__ import annotations

import argparse
import json
import math
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MplPath
from PIL import Image, ImageDraw
from scipy import ndimage

from p3d.area import Area
from tools.common import ROOT, jobs
from tools.render import photo_crop

CELL = 0.5
_G: dict = {}


def _crops(pid):
    """All crops wanted from one panorama: [(job index, image)] (worker; state in _G, forked)."""
    p, W, H = _G["panos"][pid], _G["W"], _G["H"]
    img = p.image()
    pc = type("P", (), {"image": lambda self: img, "project": lambda self, *q: p.project(*q)})()
    return [(ci, photo_crop(pc, p.centre, tgt, fov_w, W, H)) for ci, tgt, fov_w in _G["by_pano"][pid]]


def grid_index(xy, lo, shape):
    ij = np.floor((xy - lo) / CELL).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < shape[1]) & (ij[:, 1] < shape[0])
    return ij, ok


def footprint_mask(area, lo, shape):
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]]
    pts = np.c_[lo[0] + (xx.ravel() + 0.5) * CELL, lo[1] + (yy.ravel() + 0.5) * CELL]
    m = np.zeros(len(pts), bool)
    for b in area.buildings:
        r = b["ring"]
        bl, bh = r.min(0), r.max(0)
        sel = (pts[:, 0] >= bl[0]) & (pts[:, 0] <= bh[0]) & (pts[:, 1] >= bl[1]) & (pts[:, 1] <= bh[1])
        if sel.any():
            m[np.nonzero(sel)[0][MplPath(r).contains_points(pts[sel])]] = True
    return m.reshape(shape)


def measure(xyz, rgb, ndvi, cls, ground, centre, radius):
    """Measures of the points in a cylinder (radius) around centre: dict or None when there are too few."""
    d = np.hypot(xyz[:, 0] - centre[0], xyz[:, 1] - centre[1])
    s = d <= radius
    if s.sum() < 5:
        return None
    P, C = xyz[s], rgb[s]
    g = ground(P[:, :2])
    hz = P[:, 2] - g
    up = hz > 1.0
    if up.sum() < 5:
        return None
    P, C, hz, nd, cl = P[up], C[up], hz[up], ndvi[s][up], cls[s][up]
    h98 = float(np.percentile(hz, 98))
    low = hz < np.percentile(hz, 10) + 0.6
    trunk = P[low, :2].mean(0) if low.sum() >= 3 else P[:, :2].mean(0)
    crown = hz > 0.5 * h98
    Q = P[crown, :2] if crown.sum() >= 5 else P[:, :2]
    cc = Q.mean(0)
    if len(Q) >= 5:
        w, v = np.linalg.eigh(np.cov((Q - cc).T))
        ax = v[:, 1]
        pa, pb = (Q - cc) @ ax, (Q - cc) @ v[:, 0]
        wa = float(np.percentile(pa, 97) - np.percentile(pa, 3))
        wb = float(np.percentile(pb, 97) - np.percentile(pb, 3))
        axis = float(np.degrees(np.arctan2(ax[1], ax[0])) % 180)
    else:
        wa = wb = 0.0
        axis = 0.0
    cells = np.unique(np.floor(P[:, :2] / CELL).astype(int), axis=0)
    # height profile: point counts per 1 m band above the terrain (thin poles: points all along, nothing wide)
    bands = np.bincount(np.clip(hz.astype(int), 0, 40), minlength=41)[: int(h98) + 2]
    width_by_band = []
    for k in range(int(h98) + 1):
        sel = (hz >= k) & (hz < k + 1)
        width_by_band.append(round(float(np.ptp(P[sel, 0]) + np.ptp(P[sel, 1])) / 2, 1) if sel.sum() > 2 else 0.0)
    grey = float(np.median(np.max(C, 1) - np.min(C, 1)))
    # crown base: the lowest 1 m band (above 1 m) at least 40 % as wide as the widest band (trunks and poles are narrow)
    wb = np.array(width_by_band)
    wide = np.nonzero(wb >= 0.4 * wb.max())[0] if len(wb) and wb.max() > 0 else []
    cb = float(max(1, wide[wide >= 1].min())) if len(wide) and (wide >= 1).any() else 0.0
    return {"n": int(len(P)), "h98": round(h98, 2), "crown_base_lidar": round(cb, 2),
            "trunk_xy": np.round(trunk, 2).tolist(), "crown_centre": np.round(cc, 2).tolist(), "width_a": round(wa, 2), "width_b": round(wb, 2),
            "axis_deg": round(axis, 1), "area_m2": round(len(cells) * CELL * CELL, 2), "ndvi_med": round(float(np.median(nd)), 3),
            "ndvi_p80": round(float(np.percentile(nd, 80)), 3), "rgb_med": np.round(np.median(C, 0) * 255).astype(int).tolist(),
            "chroma_med": round(grey, 3), "classes": {str(int(k)): int(v) for k, v in zip(*np.unique(cl, return_counts=True))},
            "band_counts": bands.tolist(), "band_width_m": width_by_band, "ground_z": round(float(np.median(g)), 2)}


def side_view(xyz, rgb, ground_z, centre, radius, h, size=(220, 260), axis=0):
    """Points within radius + 1 m of centre seen from the side (axis 0: looking north, 1: looking east)."""
    W, H = size
    im = Image.new("RGB", size, (20, 20, 26))
    dr = ImageDraw.Draw(im)
    span = max(h + 2.0, 2 * radius + 3.0, 6.0)
    sc = (H - 20) / span
    d = np.hypot(xyz[:, 0] - centre[0], xyz[:, 1] - centre[1])
    s = d <= radius + 1.0
    P, C = xyz[s], rgb[s]
    hz = P[:, 2] - ground_z
    x = (P[:, axis] - centre[axis]) * sc + W / 2
    y = H - 10 - hz * sc
    order = np.argsort(P[:, 1 - axis] * (1 if axis == 0 else -1))
    for i in order[::-1] if len(order) < 20000 else order[::-1][:: len(order) // 20000 + 1]:
        c = tuple(int(255 * min(1.0, v * 1.4)) for v in C[i])
        dr.point((x[i], y[i]), fill=c)
    for m in range(0, int(span) + 1, 2):
        yy = H - 10 - m * sc
        dr.line([(0, yy), (6, yy)], fill=(200, 200, 200))
        dr.text((8, yy - 6), f"{m}", fill=(160, 160, 160))
    dr.line([(0, H - 10), (W, H - 10)], fill=(120, 90, 60))
    dr.text((W - 70, 2), "look N" if axis == 0 else "look E", fill=(200, 200, 200))
    return im


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("area_dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--exclude-cls", default="", help="extra lidar classes that are not vegetation (e.g. 8 = roofs)")
    ap.add_argument("--per-sheet", type=int, default=8)
    ap.add_argument("--views", type=int, default=3)
    ap.add_argument("--max-dist", type=float, default=40.0)
    ap.add_argument("--only", default="", help="comma-separated candidate ids or numbers")
    ap.add_argument("--keep-footprints", action="store_true", help="measure points inside building footprints too "
                    "(trees on decks and garage roofs that the footprints cover)")
    ap.add_argument("--extra", default="", help="JSON file of extra candidates [{id, x, y, r}] (local frame)")
    a = ap.parse_args(argv)
    area = Area(Path(a.area_dir) if Path(a.area_dir).is_absolute() else ROOT / a.area_dir)
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    L = area.lidar
    xyz, cls, rgb, ndvi = L["xyz"], L["cls"], L["rgb"], L["ndvi"]
    T = area.terrain
    ex = {2, 6, 7, 9, 18} | {int(c) for c in a.exclude_cls.split(",") if c}
    cl_u, cl_n = np.unique(cls, return_counts=True)
    stats = {"points": int(len(cls)), "classes": {str(int(c)): int(n) for c, n in zip(cl_u, cl_n)}, "excluded": sorted(ex)}
    print(stats)
    lo = area.lo - 10
    hi = area.hi + 10
    shape = tuple((np.ceil((hi - lo) / CELL).astype(int))[::-1])
    keep = ~np.isin(cls, list(ex))
    V, Vrgb, Vnd, Vcl = xyz[keep], rgb[keep], ndvi[keep], cls[keep]
    hz = V[:, 2] - T(V[:, :2])
    ij, ok = grid_index(V[:, :2], lo, shape)
    fp = footprint_mask(area, lo, shape)
    if not a.keep_footprints:
        ok &= ~fp[np.clip(ij[:, 1], 0, shape[0] - 1), np.clip(ij[:, 0], 0, shape[1] - 1)]
    chm = np.zeros(shape, np.float32)
    np.maximum.at(chm, (ij[ok, 1], ij[ok, 0]), np.maximum(hz[ok], 0).astype(np.float32))
    ndv = np.full(shape, np.nan, np.float32)
    s_nd = np.zeros(shape, np.float64)
    c_nd = np.zeros(shape, np.float64)
    hi_ok = ok & (hz > 0.5)
    np.add.at(s_nd, (ij[hi_ok, 1], ij[hi_ok, 0]), Vnd[hi_ok])
    np.add.at(c_nd, (ij[hi_ok, 1], ij[hi_ok, 0]), 1)
    ndv[c_nd > 0] = (s_nd / np.maximum(c_nd, 1))[c_nd > 0]
    np.save(out / "chm.npy", chm)
    np.save(out / "ndvi.npy", ndv)
    np.save(out / "footprints.npy", fp)
    Vok = V[ok]
    Vrgb_ok, Vnd_ok, Vcl_ok = Vrgb[ok], Vnd[ok], Vcl[ok]
    # building DSM for occlusion (building classes and footprints, max z per cell)
    B = np.isin(cls, [6] + [int(c) for c in a.exclude_cls.split(",") if c])
    bij, bok = grid_index(xyz[B, :2], lo, shape)
    dsm = np.full(shape, -1e9, np.float32)
    np.maximum.at(dsm, (bij[bok, 1], bij[bok, 0]), xyz[B][bok, 2].astype(np.float32))
    dsm = ndimage.grey_dilation(dsm, size=3)

    cands = []
    for t in area.trees:
        cands.append({"id": t["id"], "src": "3dkp", "xy": t["xy"], "r": float(t["crown_radius_m"]), "3dkp": {k: t[k] for k in ("height_m", "crown_radius_m", "crown_base_m", "evergreen")}})
    # CHM blobs above 1 m that no 3dkp candidate covers (shrubs, small or missed trees)
    lab, n = ndimage.label(chm > 1.0)
    covered = np.zeros(shape, bool)
    for c in cands:
        i, j = int((c["xy"][1] - lo[1]) / CELL), int((c["xy"][0] - lo[0]) / CELL)
        rr = int(math.ceil(max(c["r"], 1.0) / CELL)) + 1
        yy, xx = np.ogrid[-rr : rr + 1, -rr : rr + 1]
        m = (yy ** 2 + xx ** 2) <= rr ** 2
        y0, x0 = i - rr, j - rr
        ys, xs = slice(max(0, y0), min(shape[0], i + rr + 1)), slice(max(0, x0), min(shape[1], j + rr + 1))
        covered[ys, xs] |= m[ys.start - y0 : ys.stop - y0, xs.start - x0 : xs.stop - x0]
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        blob = lab[sl] == k
        free = blob & ~covered[sl]
        if free.sum() * CELL * CELL < 1.0:
            continue
        yy, xx = np.nonzero(free)
        cx = lo[0] + (sl[1].start + xx.mean() + 0.5) * CELL
        cy = lo[1] + (sl[0].start + yy.mean() + 0.5) * CELL
        if not (area.lo[0] - 3 <= cx <= area.hi[0] + 3 and area.lo[1] - 3 <= cy <= area.hi[1] + 3):
            continue
        nd = np.nanmedian(ndv[sl][free]) if np.isfinite(ndv[sl][free]).any() else np.nan
        r = math.sqrt(free.sum() * CELL * CELL / math.pi)
        cands.append({"id": f"blob_{int(round((cx + area.origin[0]) * 10))}_{int(round((cy + area.origin[1]) * 10))}", "src": "chm",
                      "xy": [round(cx, 2), round(cy, 2)], "r": round(max(r, 0.8), 2), "blob_ndvi": None if np.isnan(nd) else round(float(nd), 3),
                      "blob_hmax": round(float(chm[sl][free].max()), 2)})
    if a.extra:
        for e in json.loads(Path(a.extra).read_text()):
            cands.append({"id": e["id"], "src": "extra", "xy": [e["x"], e["y"]], "r": e.get("r", 2.0)})
    inside = lambda xy: area.lo[0] <= xy[0] <= area.hi[0] and area.lo[1] <= xy[1] <= area.hi[1]
    for k, c in enumerate(cands):
        c["n"] = k
        c["in_area"] = bool(inside(c["xy"]))
        c["m"] = measure(Vok, Vrgb_ok, Vnd_ok, Vcl_ok, T, c["xy"], max(c["r"], 1.0) + 0.3)
        i, j = int((c["xy"][1] - lo[1]) / CELL), int((c["xy"][0] - lo[0]) / CELL)
        c["on_footprint"] = bool(fp[np.clip(i, 0, shape[0] - 1), np.clip(j, 0, shape[1] - 1)])
    # CHM blobs that are not plants: too small, or low and grey (cars, parasols, awnings, street furniture)
    for c in cands:
        m = c["m"]
        if c["src"] != "chm":
            continue
        why = None
        if m is None:
            why = "no points above 1 m"
        elif not c["in_area"] and not inside(np.array(c["xy"]) * 0.97):
            why = "outside the area"
        elif m["area_m2"] < 1.0:
            why = "under 1 m2"
        elif m["ndvi_p80"] < 0.12 and m["h98"] < 3.0:
            why = "low and not green (car, parasol, furniture)"
        if why:
            c["filtered"] = why

    # overview
    ortho, meta = area.ortho
    ov = Image.fromarray(ortho).copy()
    dr = ImageDraw.Draw(ov)
    for c in cands:
        if "filtered" in c:
            continue
        u, v = area.ortho_px(np.array(c["xy"]))
        rp = max(c["r"], 0.8) / meta["pixel_m"]
        col = (255, 230, 0) if c["src"] == "3dkp" else (0, 220, 255)
        dr.ellipse([u - rp, v - rp, u + rp, v + rp], outline=col, width=2)
        dr.text((u + 3, v - 6), str(c["n"]), fill=col)
    ov.save(out / "overview.jpg", quality=90)

    (out / "stats.json").write_text(json.dumps(stats, indent=1))
    (out / "candidates.json").write_text(json.dumps(cands, indent=1))
    print(f"{len(cands)} candidates, {sum('filtered' in c for c in cands)} blobs filtered", flush=True)
    if a.only:
        keep_ids = set(a.only.split(","))
        cands_g = [c for c in cands if c["id"] in keep_ids or str(c["n"]) in keep_ids]
    else:
        cands_g = [c for c in cands if "filtered" not in c]
    cands_g = sorted(cands_g, key=lambda c: (-(c["xy"][1] // 40), c["xy"][0]))  # bands north to south, west to east
    panos = area.panos
    dates = {m["pano_id"]: m.get("date", "") for m in json.loads((area.dir / "panoramas.json").read_text())}
    partial = {pid: (area.dir / "panoramas" / f"{pid}_medium.json").exists() for pid in panos}

    def hidden(eye, tgt):
        """Fraction of a sight line eye -> tgt (last 1.5 m excluded) that runs below the building DSM."""
        dvec = tgt - eye
        L2 = float(np.hypot(*dvec[:2]))
        n = max(4, int(L2 / 0.5))
        f = np.linspace(0.05, max(0.06, 1 - 1.5 / max(L2, 1.6)), n)
        q = eye[None] + f[:, None] * dvec[None]
        ii = np.clip(((q[:, 1] - lo[1]) / CELL).astype(int), 0, shape[0] - 1)
        jj = np.clip(((q[:, 0] - lo[0]) / CELL).astype(int), 0, shape[1] - 1)
        return float(np.mean(dsm[ii, jj] > q[:, 2] + 0.3))

    jobsl = []
    W, H = 300, 340
    for c in cands_g:
        m = c["m"]
        if m is None:
            continue
        xy = np.array(m["trunk_xy"])
        g = m["ground_z"]
        h = max(m["h98"], 1.5)
        opts = []
        for pid, p in panos.items():
            dist = float(np.hypot(*(p.centre[:2] - xy)))
            if not (3.0 <= dist <= a.max_dist):
                continue
            hid = np.mean([hidden(p.centre, np.array([*xy, g + f * h])) for f in (0.15, 0.5, 0.85)])
            opts.append((hid, dist, pid))
        opts = sorted(opts, key=lambda o: (o[0] > 0.34, o[1]))[:10]
        wmax = max(m["width_a"], m["width_b"], 2 * c["r"], 1.5)
        span = max(h * 1.3, wmax * 1.3 * H / W) + 1.0
        tgt = np.array([*xy, g + span / 2 - 0.6])
        jobsl.append((c, opts, tgt, span))
    # crops, one panorama at a time, in parallel over panoramas
    by_pano = {}
    for ci, (c, opts, tgt, span) in enumerate(jobsl):
        for hid, dist, pid in opts:
            fov = float(np.clip(np.degrees(2 * np.arctan(span / 2 / dist)), 20, 100))
            fov_w = min(110.0, float(np.degrees(2 * np.arctan(np.tan(np.radians(fov) / 2) * W / H))))
            by_pano.setdefault(pid, []).append((ci, tgt, fov_w))
    _G.update(panos=panos, by_pano=by_pano, W=W, H=H)
    n_jobs = min(jobs(), 6)
    if n_jobs > 1:
        with get_context("fork").Pool(n_jobs) as pool:
            res = pool.map(_crops, list(by_pano), chunksize=1)
    else:
        res = [_crops(pid) for pid in by_pano]
    crops = {}
    for pid, lst in zip(by_pano, res):
        for ci, crop in lst:
            crops[(ci, pid)] = crop
    print(f"{len(crops)} crops from {len(by_pano)} panoramas", flush=True)

    rows = []
    for ci, (c, opts, tgt, span) in enumerate(jobsl):
        m = c["m"]
        xy = np.array(m["trunk_xy"])
        g = m["ground_z"]
        h = max(m["h98"], 1.5)
        wmax = max(m["width_a"], m["width_b"], 2 * c["r"], 1.5)
        scored = []
        for hid, dist, pid in opts:
            crop = crops[(ci, pid)]
            black = float(np.mean(crop.max(2) < 6))
            d = dates.get(pid, "")
            score = hid * 2 + black * 1.2 + abs(dist - 12) / 30 + (0.0 if d >= "2022" else 0.15)
            scored.append((score, pid, dist, hid, black, d, crop))
        scored.sort(key=lambda s: s[0])
        chosen = []
        for s in scored:
            az = math.degrees(math.atan2(*(xy - panos[s[1]].centre[:2])[::-1]))
            if all(min(abs(az - o[0]) % 360, 360 - abs(az - o[0]) % 360) > 35 for o in chosen):
                chosen.append((az, s))
            if len(chosen) == a.views:
                break
        c["views"] = [{"pano": s[1], "date": s[5], "dist": round(s[2], 1), "hidden": round(s[3], 2), "black": round(s[4], 2)} for _, s in chosen]
        # row image
        oc = 0.16
        rr = max(wmax / 2 + 4, 6)
        u, v = area.ortho_px(xy)
        R = rr / oc
        oimg = Image.fromarray(ortho).crop((int(u - R), int(v - R), int(u + R), int(v + R))).resize((H, H))
        od = ImageDraw.Draw(oimg)
        s = H / (2 * R)
        rp = c["r"] / oc * s
        od.ellipse([H / 2 - rp, H / 2 - rp, H / 2 + rp, H / 2 + rp], outline=(255, 230, 0), width=1)
        cu, cv_ = area.ortho_px(np.array(m["crown_centre"]))
        od.ellipse([H / 2 + (cu - u) * s - 3, H / 2 + (cv_ - v) * s - 3, H / 2 + (cu - u) * s + 3, H / 2 + (cv_ - v) * s + 3], fill=(255, 60, 60))
        od.text((4, H - 14), f"ortho {2 * rr:.0f} m", fill=(255, 255, 255))
        sv1 = side_view(Vok, Vrgb_ok, g, xy, max(c["r"], 1.0) + 0.3, h, (200, H), 0)
        sv2 = side_view(Vok, Vrgb_ok, g, xy, max(c["r"], 1.0) + 0.3, h, (200, H), 1)
        row = Image.new("RGB", (H + 400 + a.views * W + 8, H + 34), (30, 30, 30))
        row.paste(oimg, (0, 32))
        row.paste(sv1, (H + 2, 32))
        row.paste(sv2, (H + 204, 32))
        rd = ImageDraw.Draw(row)
        e3 = c.get("3dkp", {})
        rd.text((4, 2), f"#{c['n']} {c['id']} [{c['src']}] {'IN' if c['in_area'] else 'out'}{' FOOTPRINT' if c['on_footprint'] else ''}  "
                        f"h98 {m['h98']} cb {m['crown_base_lidar']} w {m['width_a']}x{m['width_b']} area {m['area_m2']} m2 n {m['n']}  "
                        f"ndvi {m['ndvi_med']}/{m['ndvi_p80']} chroma {m['chroma_med']} rgb {m['rgb_med']}  3dkp E={e3.get('evergreen')}", fill=(255, 220, 80))
        rd.text((4, 16), f"band widths {m['band_width_m'][:16]}  cls {m['classes']}  local ({xy[0]:.1f}, {xy[1]:.1f})", fill=(190, 190, 190))
        for k, (_, sc) in enumerate(chosen):
            x0 = H + 404 + k * W
            row.paste(Image.fromarray(sc[6]), (x0, 32))
            rd.text((x0 + 3, 34), f"{sc[1][:6]} {sc[5]} {sc[2]:.0f} m hid {sc[3]:.1f}", fill=(255, 255, 0) if sc[5] >= "2022" else (255, 150, 150))
        rows.append(row)
        print("row", c["n"], flush=True)
    for s in range(0, len(rows), a.per_sheet):
        grp = rows[s : s + a.per_sheet]
        sh = Image.new("RGB", (max(r.width for r in grp), sum(r.height + 4 for r in grp)), (10, 10, 10))
        y = 0
        for r in grp:
            sh.paste(r, (0, y))
            y += r.height + 4
        sh.save(out / f"sheet_{s // a.per_sheet:02d}.jpg", quality=86)
    for c in cands:
        c.pop("views", None) if "views" not in c else None
    (out / "candidates.json").write_text(json.dumps(cands, indent=1))
    print(f"{len(cands)} candidates ({sum(c['src'] == '3dkp' for c in cands)} 3dkp, {sum(c['src'] == 'chm' for c in cands)} CHM blobs), "
          f"{len(rows)} rows -> {out}")


if __name__ == "__main__":
    main()
