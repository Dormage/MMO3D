"""Kerbs the kerbs layer does not have yet, found in the panorama ground view.

    uv run python -m tools.kerbfind [model] [--add ID ...] [--add-all]

The kerbs layer came from steps in the lidar, so a kerb without a step (dropped at a crossing, flush with the
pavement, an edging stone between paving and grass) is often missing. In the ground view (tools.groundedit render,
2.5 cm) a kerb stone is a long light band 8-25 cm wide. This finds such bands (Hessian ridge filter at kerb width,
thinned to centre lines), keeps the long smooth ones that are not paint (markings layer), not an existing kerb and
seen by panoramas (not the orthophoto fill), and reads the lidar across each only to tell raised from flush.

Writes out/kerbfind/<area>/candidates.json and review tiles (existing kerbs yellow, candidates magenta with their
number). --add puts chosen candidates into the model's own kerbs layer (LAYERS/kerbs.json; paint from its markings layer), --add-all all of them.
"""
from __future__ import annotations

import argparse
import importlib
import json
from collections import deque

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import unary_union

from p3d.area import Area
from tools.common import ROOT, layer_dirs, layer_file

PX = 0.025


def ridges(L, sigmas=(3.0, 4.5)):
    """Bright-ridge strength and direction (multi-scale Hessian, scale-normalised)."""
    best = np.zeros(L.shape, np.float32)
    ang = np.zeros(L.shape, np.float32)
    for s in sigmas:
        g = cv2.GaussianBlur(L, (0, 0), s)
        xx = cv2.Sobel(g, cv2.CV_32F, 2, 0, ksize=3)
        yy = cv2.Sobel(g, cv2.CV_32F, 0, 2, ksize=3)
        xy = cv2.Sobel(g, cv2.CV_32F, 1, 1, ksize=3)
        tmp = np.sqrt(((xx - yy) / 2) ** 2 + xy ** 2)
        l1 = (xx + yy) / 2 - tmp  # most negative eigenvalue: across a bright ridge
        r = np.clip(-l1, 0, None) * s * s
        a = 0.5 * np.arctan2(2 * xy, xx - yy)  # direction of largest curvature magnitude... across the ridge
        upd = r > best
        best[upd] = r[upd]
        ang[upd] = a[upd]
    return best, ang


def thin(R, ang, thr):
    """Non-maximum suppression across the ridge: one pixel wide centre lines."""
    # across-ridge direction: the eigenvector of l1; with l1 the smaller eigenvalue, it is ang + 90 deg
    ca, sa = np.cos(ang + np.pi / 2), np.sin(ang + np.pi / 2)
    H, W = R.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    n1 = cv2.remap(R, xx + ca, yy + sa, cv2.INTER_LINEAR)
    n2 = cv2.remap(R, xx - ca, yy - sa, cv2.INTER_LINEAR)
    return (R >= n1) & (R >= n2) & (R > thr)


def paths(mask, min_px):
    """Ordered pixel paths (longest path of each 8-connected component)."""
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    objs = ndi.find_objects(lab)
    out = []
    for i, sl in enumerate(objs, 1):
        if sl is None:
            continue
        sub = lab[sl] == i
        ys, xs = np.nonzero(sub)
        if len(ys) < min_px:
            continue
        idx = {(y, x): k for k, (y, x) in enumerate(zip(ys, xs))}
        nb = [[idx[(y + dy, x + dx)] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
               if (dy or dx) and (y + dy, x + dx) in idx] for y, x in zip(ys, xs)]

        def far(s):
            dist = {s: 0}
            prev = {s: -1}
            q = deque([s])
            while q:
                u = q.popleft()
                for v in nb[u]:
                    if v not in dist:
                        dist[v] = dist[u] + 1
                        prev[v] = u
                        q.append(v)
            e = max(dist, key=dist.get)
            return e, prev

        a, _ = far(0)
        b, prev = far(a)
        path = []
        u = b
        while u != -1:
            path.append(u)
            u = prev[u]
        if len(path) < min_px:
            continue
        out.append(np.c_[ys[path] + sl[0].start, xs[path] + sl[1].start])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py)")
    ap.add_argument("--add", nargs="*", type=int, default=[])
    ap.add_argument("--add-all", action="store_true")
    ap.add_argument("--min-length", type=float, default=1.5)
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    own = layer_dirs(mod, write=bool(a.add or a.add_all))[0]  # its own kerbs layer (nw-street D: layers_d)
    area = Area(ROOT / mod.AREA)
    F = mod.FRAME
    A0, A1, B0, B1 = mod.EXTENT
    a0, b0 = A0 - 5, B0 - 5
    gv = ROOT / "out" / "groundview" / area.dir.name / "edit"
    rgb = np.asarray(Image.open(gv / "groundview.jpg").convert("RGB"))
    seen = np.asarray(Image.open(gv / "winner.png").convert("RGB")).sum(-1) > 0
    out = ROOT / "out" / "kerbfind" / area.dir.name
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    cand_file = out / "candidates.json"
    K = json.loads((own / "kerbs.json").read_text())
    if a.add or a.add_all:
        C = json.loads(cand_file.read_text())
        pick = [c for c in C if a.add_all or c["n"] in a.add]
        for c in pick:
            K["kerbs"].append({"id": f"found_{c['n']}", "type": c["type"], "profile": c["type"], "raised": c["raised"],
                               "height_m": c["step_m"], "line": c["line"], "length_m": c["length_m"],
                               "sections": [{"from_m": 0.0, "to_m": c["length_m"], "type": c["type"], "height_m": c["step_m"]}],
                               "material": "concrete", "colour": c["colour"], "confidence": c["confidence"],
                               "evidence": "tools.kerbfind: kerb stone seen as a light band in the panorama ground view; "
                                           "lidar step across it only for raised / flush"})
        (own / "kerbs.json").write_text(json.dumps(K, indent=1, ensure_ascii=False))
        print(f"added {len(pick)} kerbs to {own / 'kerbs.json'}")
        return
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32)
    sat = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
    R, ang = ridges(L)
    thr = np.percentile(R[seen], 97)
    sk = thin(R, ang, thr) & seen & (sat < 70)  # grey stone, not grass
    # not paint and not known kerbs
    toimg = lambda g: g  # geometry in frame metres
    lines = []
    for k in K["kerbs"]:
        if len(k["line"]) > 1:
            lines.append(LineString(k["line"]))
    known = unary_union(lines).buffer(0.35) if lines else None
    paint = []
    for m in json.loads(layer_file(mod, "markings", prefer="base").read_text())["markings"]:
        g = m.get("outline") or m.get("line")
        if g and len(g) > 1:
            paint.append((LineString(g) if "line" in m and "outline" not in m else LineString(list(g) + [g[0]])).buffer(0.2 + float(m.get("width") or 0.12)))
    paint = unary_union(paint) if paint else None
    P = paths(sk, int(a.min_length / PX * 0.6))
    T = area.terrain
    C = []
    for p in P:
        ab = np.c_[a0 + (p[:, 1] + 0.5) * PX, b0 + (p[:, 0] + 0.5) * PX]
        line = LineString(ab).simplify(0.03)
        for pre, geom in (("known", known), ("paint", paint)):
            if geom is not None:
                line = line.difference(geom)
        parts = [line] if isinstance(line, LineString) else list(getattr(line, "geoms", []))
        for seg in parts:
            if not isinstance(seg, LineString) or seg.length < a.min_length:
                continue
            q = np.asarray(seg.coords)
            # smooth enough: direction changes over 1 m
            d = np.diff(q, axis=0)
            hd = np.degrees(np.arctan2(d[:, 1], d[:, 0]))
            turn = np.abs((np.diff(hd) + 180) % 360 - 180)
            if len(turn) and turn.max() > 50:
                continue
            pts = np.asarray([seg.interpolate(x).coords[0] for x in np.linspace(0, seg.length, max(3, int(seg.length / 0.25)))])
            tan = np.gradient(pts, axis=0)
            tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
            nl = np.c_[-tan[:, 1], tan[:, 0]]
            # a kerb stone is lighter than the ground on BOTH sides; a shadow edge or the sunny side of a step is not
            def lum(off):
                q2 = pts + off * nl
                return L[np.clip(((q2[:, 1] - b0) / PX).astype(int), 0, L.shape[0] - 1),
                         np.clip(((q2[:, 0] - a0) / PX).astype(int), 0, L.shape[1] - 1)]
            mid = lum(0.0)
            two_sided = np.median(np.minimum(mid - lum(0.2), mid - lum(-0.2)))
            if two_sided < 6:
                continue
            # lidar across: raised / flush
            w = lambda x: F.to_world(np.c_[x, np.zeros(len(x))])[:, :2]
            zl = T(w(pts + 0.3 * nl)).mean()
            zr = T(w(pts - 0.3 * nl)).mean()
            step = float(zl - zr)
            raised = "left" if step > 0.06 else "right" if step < -0.06 else "none"
            typ = "barrier" if abs(step) > 0.08 else "low" if abs(step) > 0.04 else "edging"
            px = ((pts[:, 1] - b0) / PX).astype(int), ((pts[:, 0] - a0) / PX).astype(int)
            col = rgb[np.clip(px[0], 0, rgb.shape[0] - 1), np.clip(px[1], 0, rgb.shape[1] - 1)].mean(0)
            strength = float(np.median(R[np.clip(px[0], 0, R.shape[0] - 1), np.clip(px[1], 0, R.shape[1] - 1)]) / thr)
            C.append({"line": np.round(pts, 3).tolist(), "length_m": round(seg.length, 2), "step_m": round(abs(step), 3),
                      "raised": raised, "type": typ, "colour": [int(c) for c in col],
                      "confidence": round(min(0.9, 0.4 + 0.1 * strength + 0.05 * seg.length), 2)})
    C.sort(key=lambda c: -c["length_m"])
    for i, c in enumerate(C):
        c["n"] = i + 1
    cand_file.write_text(json.dumps(C, indent=0))
    # review tiles
    im = Image.fromarray(rgb)
    dr = ImageDraw.Draw(im)
    Q = lambda line: [((x - a0) / PX, (y - b0) / PX) for x, y in line]
    for k in K["kerbs"]:
        if len(k["line"]) > 1:
            dr.line(Q(k["line"]), fill=(255, 220, 0), width=2)
    for c in C:
        dr.line(Q(c["line"]), fill=(255, 0, 200), width=3)
        x, y = Q(c["line"])[len(c["line"]) // 2]
        dr.rectangle([x - 2, y - 2, x + 26, y + 14], fill=(0, 0, 0))
        dr.text((x + 1, y), str(c["n"]), fill=(255, 0, 200))
    tp = int(20 / PX)
    for y in range(0, im.height, tp):
        for x in range(0, im.width, tp):
            ta, tb = a0 + x * PX, b0 + y * PX
            if any(any(ta <= p[0] < ta + 20 and tb <= p[1] < tb + 20 for p in c["line"]) for c in C):
                im.crop((x, y, x + tp, y + tp)).save(out / "tiles" / f"{ta:+.0f}_{tb:+.0f}.jpg", quality=88)
    print(f"{len(C)} candidate kerbs ({sum(c['length_m'] for c in C):.0f} m); {out}")
    for c in C[:40]:
        print(f"  #{c['n']:3d} {c['length_m']:5.1f} m  {c['type']:8s} step {c['step_m'] * 100:4.1f} cm  at {np.round(c['line'][len(c['line']) // 2], 1)}")


if __name__ == "__main__":
    main()
