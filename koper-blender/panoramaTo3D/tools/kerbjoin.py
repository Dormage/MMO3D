"""Lowered kerb rows put onto their stones, and kerb runs continued along their stones in the photo, so a kerb does
not stop short of where its stones end.

    uv run python -m tools.kerbjoin [model] [--apply]

A kerb found from the labels (tools.kerbseg) or the lidar stops where its two sides look alike and the ground has no
step: exactly at crossings, where a lowered stone row runs between road asphalt and footway asphalt. Hand-traced
kerbs stop short in the same places. The stones are still there in the ground view: a band 0.12-0.35 m wide,
lighter than the ground on both sides (or, for a raised kerb, the edge of the stone).

First every lowered section (low / dropped) is fitted onto its stone row (fit_lowered: one robust straight trend
per section, kept only when most of the section agrees).

Then, from every free kerb end (no other kerb within 0.3 m, not at the model's edge) the band is followed in the ground
view (tools.groundedit render, white paint replaced by the road around it so zebra ends do not pull): steps of
0.2 m along the kerb's direction, the band searched +-0.35 m across, the direction turning gently with it. It stops
after 0.6 m without a band, at 10 m, where no panorama sees, or when it reaches another kerb (then the two meet).
Only raised kerbs are continued, never back onto their own line. It must be smooth (a parabola to 6 cm, under 35 degrees of turn). An extension is kept when it reaches another kerb
(a bridge longer than 0.5 m needs a band at 40 % of its steps), or as a free end of 1-2 m with a band at 80 % of its
steps, which is only listed for review (kerbjoin.json, layercheck), not applied: kerb rows end at another kerb, an island nose or the model edge, and a band running on for metres without
meeting one is an asphalt seam or a worn paint line (that test was tried with the panorama labels and failed: they
call footway asphalt road). The new
piece takes the type and height of the section it continues (a lowered row stays lowered).

Writes out/kerbjoin/<area>/kerbjoin.json and review crops (old red, added green); --apply writes the model's kerbs
layer. Run after tools.kerbimage; tools.layercheck reports free ends whose band continues.
"""
from __future__ import annotations

import argparse
import importlib
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates
from shapely.geometry import LineString, Point, box

from tools.common import ROOT

PX = 0.025
STEP = 0.2
Image.MAX_IMAGE_PIXELS = None


def ground_luminance(rgb):
    """L of the ground view with white paint replaced by the local median (zebra stripes end at lowered kerbs)."""
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[..., 0]
    sm = cv2.resize(L, (L.shape[1] // 4, L.shape[0] // 4), interpolation=cv2.INTER_AREA)
    med = cv2.resize(cv2.medianBlur(sm, 31), (L.shape[1], L.shape[0]), interpolation=cv2.INTER_LINEAR)
    sat = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 1]
    paint = (L.astype(np.int16) - med > 35) & (sat < 60)
    paint = cv2.dilate(paint.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    out = cv2.GaussianBlur(L, (3, 3), 0).astype(np.float32)
    out[paint] = med[paint]
    return out


class Band:
    def __init__(self, L, seen, a0, b0, labels=None):
        self.L, self.seen, self.a0, self.b0, self.labels = L, seen, a0, b0, labels

    def road_at(self, p):
        """True / False whether the panorama labels call p road (None: no label)."""
        if self.labels is None:
            return None
        r, c = int((p[1] - self.b0) / PX), int((p[0] - self.a0) / PX)
        if not (0 <= r < self.labels.shape[0] and 0 <= c < self.labels.shape[1]) or self.labels[r, c] == 255:
            return None
        return int(self.labels[r, c]) == 0  # Cityscapes road

    def sample(self, P):
        rr, cc = (P[..., 1] - self.b0) / PX - 0.5, (P[..., 0] - self.a0) / PX - 0.5
        return map_coordinates(self.L, [rr, cc], order=1, mode="nearest")

    def seen_at(self, p):
        r, c = int((p[1] - self.b0) / PX), int((p[0] - self.a0) / PX)
        return 0 <= r < self.seen.shape[0] and 0 <= c < self.seen.shape[1] and self.seen[r, c]

    def find(self, p, d, up, reach=0.35):
        """Best stone band across the line at p: (face offset towards `up`, width, contrast) or None. The band is
        lighter than both sides; the face is its road-side edge (offset of the band centre minus half its width)."""
        along = np.linspace(-0.1, 0.1, 5)
        offs = np.arange(-reach - 0.3, reach + 0.3 + 1e-9, 0.02)
        P = p[None, None, :] + offs[:, None, None] * up[None, None, :] + along[None, :, None] * d[None, None, :]
        prof = self.sample(P).mean(1)  # brightness across, 2 cm steps
        best = None
        for w in (0.14, 0.2, 0.26, 0.32):
            k = int(round(w / 0.02))
            s = 6  # 12 cm side strips, 2 cm away
            for i in range(s + 1, len(offs) - k - s - 1):
                c = offs[i] + w / 2
                if abs(c - w / 2) > reach:
                    continue
                band = prof[i:i + k].mean()
                left, right = prof[i - s - 1:i - 1].mean(), prof[i + k + 1:i + k + s + 1].mean()
                con = band - max(left, right)
                if best is None or con > best[2]:
                    best = (offs[i], w, con)
        return best if best and best[2] > 4.0 else None


LOWERED = ("low", "dropped")


def fit_lowered(band, k):
    """The lowered sections of kerb k put onto their stone row: per section, the band's face offset at every 0.2 m,
    fitted by ONE straight trend along the section (robust: the trend most samples agree with to 5 cm), applied
    when at least 60 % of the section agree, faded over 1 m into the raised sections around it. Per-sample offsets
    wandered onto zebra gaps and seams; a lowered row is one straight or gently curved line of stones.
    Returns the new line or None."""
    from tools.kerbimage import normals, resample
    secs = [s for s in (k.get("sections") or []) if s["type"] in LOWERED]
    if k.get("raised") not in ("left", "right") or not secs or len(k["line"]) < 2:
        return None
    pts, t = resample(k["line"], STEP)
    if len(pts) < 4:
        return None
    tan, nl = normals(pts)
    up = nl if k["raised"] == "left" else -nl
    total = np.zeros(len(t))
    fits = []
    for s in secs:
        a, b = s["from_m"], min(s["to_m"], t[-1])
        m = np.nonzero((t >= a) & (t <= b))[0]
        if len(m) < 8:
            continue
        o = np.full(len(m), np.nan)
        for j, i in enumerate(m):
            if band.seen_at(pts[i]):
                f = band.find(pts[i], tan[i], up[i], reach=0.45)
                if f is not None:
                    o[j] = f[0]
        ok = ~np.isnan(o)
        if ok.sum() < 8:
            continue
        tt, oo = t[m][ok], o[ok]
        best = None
        for i0 in range(len(tt)):  # robust line through pairs of samples
            for i1 in range(i0 + 3, len(tt), 2):
                sl = (oo[i1] - oo[i0]) / (tt[i1] - tt[i0])
                if abs(sl) > 0.15:
                    continue
                inl = np.abs(oo - (oo[i0] + sl * (tt - tt[i0]))) < 0.05
                if best is None or inl.sum() > best.sum():
                    best = inl
        if best is None or best.sum() < 0.6 * len(m):
            continue
        A = np.c_[np.ones(best.sum()), tt[best]]
        c = np.linalg.lstsq(A, oo[best], rcond=None)[0]
        fa = 0.0 if a <= 0.05 else 1.0  # fade only into a neighbouring section, not at the line's own end
        fb = 0.0 if b >= t[-1] - 0.05 else 1.0
        w = np.clip(np.minimum((t - a + fa) / fa if fa else np.where(t >= a, 1.0, 0.0),
                               (b + fb - t) / fb if fb else np.where(t <= b, 1.0, 0.0)), 0, 1)
        tc = np.clip(t, a, b)
        total += w * (c[0] + c[1] * tc)
        fits.append({"from_m": a, "to_m": b, "offset_m": [round(float(c[0] + c[1] * a), 3), round(float(c[0] + c[1] * b), 3)],
                     "agree": round(float(best.sum() / len(m)), 2)})
    if not fits or np.abs(total).max() < 0.04:
        return None
    q = LineString(pts + total[:, None] * up).simplify(0.005)
    return {"line": np.round(np.asarray(q.coords), 3).tolist(), "sections": fits}


def extend(band, line, at_start, others, E, raised, own=None, lowered=False):
    q = np.asarray(line, float)
    if at_start:
        q = q[::-1]
    p = q[-1].copy()
    # direction from the last ~1 m
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    j = np.searchsorted(s, s[-1] - 1.0)
    d = q[-1] - q[max(0, min(j, len(q) - 2))]
    d /= max(np.linalg.norm(d), 1e-9)
    side = 1 if raised == "left" else -1
    if at_start:
        side = -side  # the line runs the other way from this end
    pts, hits, miss, joined = [], [], 0, None
    behind = []  # the raised side: road (True) or not, per step
    end_s = 0.0 if at_start else (own.length if own is not None else 0.0)
    for _ in range(int(10 / STEP)):
        up = np.array([-d[1], d[0]]) * side
        nxt = p + d * STEP
        if not E.contains(Point(nxt)) or not band.seen_at(nxt):
            break
        f = band.find(nxt, d, up)
        fo = None if f is None else f[0]  # (the light band starts at the face: measured over the lowered rows)
        if fo is not None and abs(fo) < (0.45 if len(pts) < 2 else 0.12 + 0.05 * miss):  # lock on in the first steps
            nxt = nxt + up * (fo if len(pts) < 2 else np.clip(fo, -0.06, 0.06))
            miss = 0
            hits.append(True)
        else:
            miss += 1
            hits.append(False)
        nd = nxt - p
        d = 0.7 * d + 0.3 * nd / max(np.linalg.norm(nd), 1e-9)
        d /= np.linalg.norm(d)
        p = nxt
        pts.append(p.copy())
        behind.append(band.road_at(p + up * 0.6))
        if own is not None and own.distance(Point(p)) < 0.25 and abs(own.project(Point(p)) - end_s) > 2.0:
            break  # back onto its own line (a ring that was not closed): stop, do not run along itself
        near = [(o.distance(Point(p)), i, o) for i, o in others.items()]
        if near:
            dist, oid, o = min(near, key=lambda t: t[0])
            if dist < 0.25:
                pp = o.interpolate(o.project(Point(p)))
                pts[-1] = np.array(pp.coords[0])
                joined = oid
                break
        if miss >= 3:
            break
    while hits and not hits[-1] and joined is None:
        hits.pop()
        pts.pop()
    if not pts:
        return None
    length = STEP * len(pts)
    rate = float(np.mean(hits)) if hits else 0.0
    if joined is None and (length < 1.0 or rate < 0.8):
        return None
    if joined is None and length > 2.0:
        # (a band running on for metres without meeting a kerb is an asphalt seam or a worn paint line: kerb rows
        # end at another kerb, an island nose or the model edge; a free end may grow by 2 m at most)
        keep = int(2.0 / STEP)
        pts, hits, length = pts[:keep], hits[:keep], 2.0
    if joined is not None and length > 0.5 and rate < 0.4:
        return None  # a long bridge to another kerb with no stones seen on the way
    # a kerb row is straight or gently curved: the extension (from the end it continues; the last snap onto the
    # other kerb left out) must fit a parabola to 6 cm and turn less than 35 degrees, or it wandered (zebra stripe
    # sides, shadows)
    X = np.vstack([q[-1], np.asarray(pts[:-1] if joined is not None and len(pts) > 2 else pts)])
    d0 = X[min(len(X) - 1, 2)] - X[0]
    if len(X) >= 4 and np.linalg.norm(d0) > 1e-6:
        d0 = d0 / np.linalg.norm(d0)
        u, v = (X - X[0]) @ d0, (X - X[0]) @ np.array([-d0[1], d0[0]])
        c = np.polyfit(u, v, 2)
        if np.abs(np.polyval(c, u) - v).max() > 0.06:
            return None
        ang = np.unwrap(np.arctan2(*np.diff(X, axis=0).T[::-1]))
        if np.ptp(ang) > np.radians(35):
            return None

    return {"points": np.round(pts, 3).tolist(), "length_m": round(length, 2), "band_rate": round(rate, 2), "joined": joined}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="ground model (models/<model>.py); its LAYERS/kerbs.json")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    mod = importlib.import_module(f"models.{a.model}")
    A0, A1, B0, B1 = mod.EXTENT
    a0, b0 = A0 - 5, B0 - 5
    E = box(A0 + 0.3, B0 + 0.3, A1 - 0.3, B1 - 0.3)
    gv = ROOT / "out" / "groundview" / mod.AREA.split("/")[-1] / "edit"
    rgb = np.asarray(Image.open(gv / "groundview.jpg").convert("RGB"))
    seen = np.asarray(Image.open(gv / "winner.png").convert("RGB")).sum(-1) > 0
    band = Band(ground_luminance(rgb), seen, a0, b0, np.asarray(Image.open(gv / "labels.png")))
    path = mod.LAYERS / "kerbs.json"
    K = json.loads(path.read_text())
    moved = []
    for k in K["kerbs"]:
        r = fit_lowered(band, k)
        if r:
            ratio = LineString(r["line"]).length / LineString(k["line"]).length
            k["line"] = r["line"]
            for sct in k.get("sections") or []:
                sct["from_m"], sct["to_m"] = round(sct["from_m"] * ratio, 3), round(sct["to_m"] * ratio, 3)
            for tr in k.get("transitions") or []:
                for key in ("at_m", "from_m", "to_m"):
                    if key in tr:
                        tr[key] = round(tr[key] * ratio, 3)
            k["lowered_fit"] = {"sections": r["sections"], "source": "tools.kerbjoin: lowered rows onto their stones"}
            moved.append(k["id"])
            print(f"  {k['id']:24s} lowered rows onto their stones: " + ", ".join(
                f"{f['from_m']:.0f}-{f['to_m']:.0f} m by {f['offset_m'][0] * 100:+.0f}..{f['offset_m'][1] * 100:+.0f} cm "
                f"({f['agree']:.0%} agree)" for f in r["sections"]))
    lines = {k["id"]: LineString(k["line"]) for k in K["kerbs"] if len(k["line"]) > 1}
    res = []
    for k in K["kerbs"]:
        q = k["line"]
        if len(q) < 2 or np.allclose(q[0], q[-1]) or k.get("raised") not in ("left", "right"):
            continue  # (edging stones end where the lawn or paving ends; only raised kerbs are continued)
        for at_start in (True, False):
            p = Point(q[0] if at_start else q[-1])
            others = {i: g for i, g in lines.items() if i != k["id"]}
            if not E.contains(p) or any(g.distance(p) < 0.3 for g in others.values()):
                continue
            secs = k.get("sections") or []
            sec = (secs[0] if at_start else secs[-1]) if secs else {"type": k["type"]}
            r = extend(band, q, at_start, others, E, k.get("raised", "left"), LineString(q), sec["type"] in LOWERED)
            if r:
                r.update(id=k["id"], end="start" if at_start else "end")
                res.append(r)
                print(f"  {k['id']:24s} {r['end']:5s} +{r['length_m']:.1f} m, band {r['band_rate']:.0%}"
                      + (f", meets {r['joined']}" if r["joined"] else ""))
    out = ROOT / "out" / "kerbjoin" / mod.AREA.split("/")[-1]
    out.mkdir(parents=True, exist_ok=True)
    (out / "kerbjoin.json").write_text(json.dumps(res, indent=1))
    for i, r in enumerate(res):  # review crops
        k = next(k for k in K["kerbs"] if k["id"] == r["id"])
        c = np.asarray(r["points"]).mean(0)
        x0, y0 = int((c[0] - 4 - a0) / PX), int((c[1] - 4 - b0) / PX)
        im = Image.fromarray(rgb[y0:y0 + 320, x0:x0 + 320].copy()).resize((640, 640))
        dr = ImageDraw.Draw(im)
        P = lambda pts: [(((x - a0) / PX - x0) * 2, ((y - b0) / PX - y0) * 2) for x, y in pts]
        dr.line(P(k["line"]), fill=(255, 40, 40), width=3)
        dr.line(P(([k["line"][0]] if r["end"] == "start" else [k["line"][-1]]) + r["points"]), fill=(40, 255, 80), width=3)
        dr.text((4, 4), f"{r['id']} {r['end']} +{r['length_m']} m", fill=(255, 255, 0))
        im.save(out / f"{i:02d}_{r['id']}_{r['end']}.jpg", quality=88)
    joins = []
    for r in sorted([r for r in res if r["joined"]], key=lambda r: -r["band_rate"]):
        if any(j["id"] == r["joined"] and j["joined"] == r["id"] for j in joins):
            continue  # two runs whose ends reach each other: one bridge is enough
        joins.append(r)
    print(f"{len(joins)} kerb ends joined to the kerb their stones run to; {len(res) - len(joins)} free ends whose band "
          f"runs on (listed for review, not applied: a seam or paint line looks the same); review {out}")
    if a.apply and (joins or moved):
        for r in joins:
            k = next(k for k in K["kerbs"] if k["id"] == r["id"])
            ext = r["points"]
            n = r["length_m"]
            secs = k.get("sections") or []
            if r["end"] == "start":
                k["line"] = ext[::-1] + k["line"]
                L = LineString(k["line"]).length
                n = L - LineString(k["line"][len(ext):]).length
                for s in secs:
                    s["from_m"] = round(s["from_m"] + n if s["from_m"] > 0 else 0.0, 3)
                    s["to_m"] = round(s["to_m"] + n, 3)
                for t in k.get("transitions") or []:
                    for key in ("at_m", "from_m", "to_m"):
                        if key in t:
                            t[key] = round(t[key] + n, 3)
            else:
                k["line"] = k["line"] + ext
                if secs:
                    secs[-1]["to_m"] = round(LineString(k["line"]).length, 3)
            k["length_m"] = round(LineString(k["line"]).length, 2)
            k.setdefault("joined", []).append({"end": r["end"], "added_m": r["length_m"], "band_rate": r["band_rate"],
                                               "meets": r["joined"], "source": "tools.kerbjoin: stone band followed "
                                                                               "in the panorama ground view"})
        path.write_text(json.dumps(K, indent=1, ensure_ascii=False))
        print("applied to", path)


if __name__ == "__main__":
    main()
