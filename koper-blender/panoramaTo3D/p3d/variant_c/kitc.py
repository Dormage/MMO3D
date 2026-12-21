"""Version C ground kit: GroundB plus

- kerbs with continuous, simple rounded profiles (kerbs.json `profiles`): the height and profile change along the
  run through ramps (the layer's `transitions`, ~1 m; a 1 m ramp is also made where two sections meet without one),
  so high and low kerbs join smoothly; no steps or caps inside a run;
- sunken edging stones and dividers (raised "none"): a narrow flat stone centred on the line, 1-2 cm proud;
- raised zones (`lift_zones`: e.g. the roundabout island grass ~4 cm above its kerb);
- direct mesh appends (grass tufts, bush volumes) with their own normals and vertex colours;
- an export that merges extra scenes (street furniture), writes alpha-masked materials and tags paint materials
  with extras {"paint": true} (p3d.paint.tag_paint_glb).
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from ..kit import srgb_to_linear
from ..textures import surface_maps
from .kitb import GroundB, lin

# default profile parameters per kerb type: batter (horizontal run of the face), top-edge radius, top width
TYPE_DEFAULTS = {
    "barrier": dict(bat=0.02, r=0.02, tw=0.15),
    "barrier_granite": dict(bat=0.01, r=0.04, tw=0.18),
    "barrier_wide": dict(bat=0.02, r=0.03, tw=0.20),
    "mountable": dict(bat=0.12, r=0.03, tw=0.15),
    "low": dict(bat=0.02, r=0.02, tw=0.15),
    "sloped": dict(bat=0.5, r=0.04, tw=0.15),
    "dropped": dict(bat=0.03, r=0.01, tw=0.15),
    "flush": dict(bat=0.0, r=0.0, tw=0.15),
    "apron_edge": dict(bat=0.01, r=0.01, tw=0.25),
    "edging": dict(bat=0.0, r=0.01, tw=0.08),
    "divider": dict(bat=0.0, r=0.01, tw=0.10),
}
# lowered kerb stones at crossings (types low / dropped) are a different stone, not a barrier kerb sunk in: wider
# (~0.24 m in the ground view) with two inclines, a steeper front bevel from a ~1 cm lip at the road, then a shallower
# slope up to the footway (ground view: two tones across the row, the joint between the facets visible)
LOWERED = dict(lip=0.01, w1=0.09, w2=0.15, k1=0.65)  # lip, front facet width, back facet width, share of the rise
LOWERED_TYPES = ("low", "dropped")


def _num(v, default):
    return float(v) if isinstance(v, (int, float)) else default


def kerb_width(q):
    """Plan width of the kerb body at profile parameters q (barrier profile blended into the lowered stone)."""
    wb = q["o0"] + q["bat"] + max(q["tw"], min(q["r"], q["h"] * 0.45) + 0.02)
    return wb + (LOWERED["w1"] + LOWERED["w2"] - wb) * q.get("lw", 0.0)


class KerbRun:
    """Profile parameters along one kerb of the layer: P(s) -> dict(o0, bat, r, tw, h)."""

    def __init__(self, k, profiles, ramp=1.0):
        self.id = k["id"]
        self.raised = k["raised"]
        L = LineString(k["line"])
        self.length = L.length
        base_prof = k.get("profile", k["type"])
        secs = sorted(k.get("sections") or [], key=lambda q: q["from_m"])
        h0 = _num(k.get("height_m"), 0.12)
        out, cur = [], 0.0
        for q in secs:
            s0, s1 = max(q["from_m"], cur), min(q["to_m"], self.length)
            if s0 > cur + 1e-6:
                out.append(dict(s0=cur, s1=s0, typ=k["type"], h0=h0, h1=h0, fw=None))
            if s1 > s0:
                h = _num(q.get("height_m"), h0)
                out.append(dict(s0=s0, s1=s1, typ=q["type"], h0=h, h1=_num(q.get("height_end_m"), h), fw=q.get("face_width_m")))
                cur = s1
        if cur < self.length - 1e-6:
            out.append(dict(s0=cur, s1=self.length, typ=k["type"], h0=h0, h1=h0, fw=None))
        for q in out:
            prof = base_prof if q["typ"] == k["type"] else q["typ"]
            d = dict(TYPE_DEFAULTS.get(prof, TYPE_DEFAULTS.get(q["typ"], TYPE_DEFAULTS["barrier"])))
            pp = profiles.get(prof, {}) if isinstance(profiles.get(prof), dict) else {}
            d["bat"] = _num(pp.get("face_batter_m"), d["bat"])
            d["r"] = _num(pp.get("top_edge_radius_m"), d["r"])
            d["tw"] = _num(k.get("top_width_m"), _num(pp.get("top_width_m"), d["tw"]))
            d["o0"] = 0.0
            d["lw"] = 1.0 if prof in LOWERED_TYPES and self.raised != "none" else 0.0
            if q["typ"] == "sloped":  # a bevelled face of normal kerb width (the measured 0.4-1.1 m includes the camber)
                d["o0"], d["bat"] = 0.0, min(_num(q["fw"], 0.6) / 2, 0.12)
            if self.raised == "none":
                d["o0"], d["bat"] = -d["tw"] / 2, 0.0
            q.update(d)
        self.secs = out
        # ramps: the layer's transitions, plus a 1 m ramp wherever two sections differ and none is given
        tr = [(t["from_m"], t["to_m"]) for t in (k.get("transitions") or [])]
        for a, b in zip(out[:-1], out[1:]):
            at = a["s1"]
            if any(t0 - 1e-3 <= at <= t1 + 1e-3 for t0, t1 in tr):
                continue
            if abs(a["h1"] - b["h0"]) > 0.005 or abs(a["bat"] - b["bat"]) > 0.01 or abs(a["o0"] - b["o0"]) > 0.01 \
                    or abs(a["lw"] - b["lw"]) > 0.01:
                half = min(ramp / 2, (a["s1"] - a["s0"]) / 2, (b["s1"] - b["s0"]) / 2)
                tr.append((at - half, at + half))
        self.ramps = sorted((max(0.0, t0), min(self.length, t1)) for t0, t1 in tr if t1 > t0 + 1e-3)
        self.round_ends = (False, False)  # set by the generator: free ends get a rounded end stone
        self.end_r = 0.3
        self.end_drop = False  # round 2 lowered free ends over end_r (read as blades); now they keep their height
        # and end in a stone rounded in plan (GroundC._bullnose)

    def end_factor(self, s):
        """Height factor of a rounded free end: a quarter circle over the last end_r metres (1 elsewhere)."""
        f = 1.0
        if not self.end_drop:
            return f
        for at_start, x in ((self.round_ends[0], s), (self.round_ends[1], self.length - s)):
            if at_start and x < self.end_r:
                u = np.clip(x / self.end_r, 0, 1)
                f = min(f, 0.1 + 0.9 * float(np.sqrt(max(0.0, 1 - (1 - u) ** 2))))
        return f

    def _sec(self, s):
        for q in self.secs:
            if q["s0"] - 1e-9 <= s <= q["s1"] + 1e-9:
                return q
        return self.secs[-1] if s > 0 else self.secs[0]

    def _plain(self, s):
        q = self._sec(s)
        t = 0.0 if q["s1"] - q["s0"] < 1e-9 else (s - q["s0"]) / (q["s1"] - q["s0"])
        return dict(o0=q["o0"], bat=q["bat"], r=q["r"], tw=q["tw"], lw=q.get("lw", 0.0),
                    h=q["h0"] + (q["h1"] - q["h0"]) * np.clip(t, 0, 1), typ=q["typ"])

    def P(self, s):
        out = None
        for t0, t1 in self.ramps:
            if t0 < s < t1:
                a, b = self._plain(t0 - 1e-6), self._plain(t1 + 1e-6)
                f = (s - t0) / (t1 - t0)
                f = f * f * (3 - 2 * f)  # eased ramp: no kink where it starts and ends
                out = {k: a[k] + (b[k] - a[k]) * f for k in ("o0", "bat", "r", "tw", "h", "lw")}
                out["typ"] = a["typ"] if f < 0.5 else b["typ"]
                break
        if out is None:
            out = self._plain(s)
        ef = self.end_factor(s)
        if ef < 1.0:
            out = {**out, "h": out["h"] * ef}
        return out

    def breaks(self):
        """Lengths where stations must be: section ends, ramp ends, every 0.2 m inside ramps, every 5 cm on rounded
        ends."""
        b = {0.0, self.length}
        for q in self.secs:
            b |= {q["s0"], q["s1"]}
        for t0, t1 in self.ramps:
            b |= set(np.linspace(t0, t1, max(2, int((t1 - t0) / 0.2) + 1)).tolist())
        R = min(self.end_r, self.length / 2)
        if self.round_ends[0]:
            b |= set((R * (1 - np.cos(np.linspace(0, np.pi / 2, 6)))).tolist())
        if self.round_ends[1]:
            b |= set((self.length - R * (1 - np.cos(np.linspace(0, np.pi / 2, 6)))).tolist())
        return sorted(b)


class GroundC(GroundB):
    def __init__(self, frame, terrain, extent, cell=1.0):
        super().__init__(frame, terrain, extent, cell)
        self.lift_zones = []
        self.nrm = defaultdict(list)
        self.extra_scenes = []
        self.signs = []
        self.road_floor = True  # kitb.drape: road level (not the kerb top) round island noses and kerb ends
        # what each face is for: tag = (use, use_source, id key, id) or None, parallel to self.f[mat]; the export
        # splits a material's faces into nodes "<material>|<use>" (p3d.semantics)
        self.tag = None
        self.ftag = defaultdict(list)
        self.node_extras = {}
        self.material_table = {}

    def poly3(self, mat, pts, uvs=None, cols=None):
        n0 = len(self.f[mat])
        super().poly3(mat, pts, uvs, cols)
        self.ftag[mat].extend([self.tag] * (len(self.f[mat]) - n0))

    def _wdir(self, v_ab):
        """A direction in the frame (a, b) as a world (x, y) direction (the frame is mirrored: b is right of a)."""
        return np.asarray(v_ab, float)[0] * self.frame.u + np.asarray(v_ab, float)[1] * self.frame.v

    def _tri_out(self, mat, pts, uvs, cols, out):
        """One triangle whose front faces `out` (a world direction away from the solid): reversed if it does not.
        Kerbs are open shells on the ground; their outside is known from the profile, not from the vertex order."""
        P = np.asarray(pts, float)
        n = np.cross(P[1] - P[0], P[2] - P[0])
        if out is not None and float(np.dot(n, out)) < 0:
            pts, uvs, cols = list(pts)[::-1], list(uvs)[::-1], list(cols)[::-1]
        self.poly3(mat, pts, uvs, cols)

    # --- kerbs ----------------------------------------------------------------------------------------------
    def _run_stations(self, run, line, step=1.0):
        side = 1 if run.raised == "left" else -1  # 'none': normals to the left, profile centred
        secs = [(b, b) for b in run.breaks()]
        L, closed, s, pts, nrm = self._stations(line, side, secs, step)
        # normals from the tangent smoothed over +-0.15 m instead of per-segment / mitred ones: a station next to a
        # vertex no longer takes one segment's normal while its neighbour takes the other's (that crossed the
        # cross-sections into twisted wedges at island noses); corners turn the profile over ~0.3 m
        h = 0.15
        Lt = L.length

        def at(v):
            if closed:
                v = v % Lt
            return np.array(L.interpolate(float(np.clip(v, 0, Lt))).coords[0])

        tg = np.array([at(v + h) - at(v - h) for v in s])
        tg /= np.linalg.norm(tg, axis=1, keepdims=True) + 1e-12
        nrm = np.c_[-tg[:, 1], tg[:, 0]] * side
        # on the inside of a tight curve (an island nose) the cross-sections would cross each other: shrink the
        # profile there to 80 % of the local radius
        if run.raised != "none" and len(s) > 2:
            ang = np.unwrap(np.arctan2(nrm[:, 1], nrm[:, 0]))
            ds = np.gradient(s)
            dth = np.gradient(ang)
            R = np.where(np.abs(dth) > 1e-6, ds / np.maximum(np.abs(dth), 1e-6), np.inf)
            # the normal turns with the tangent: turning left (angle up) puts the centre on the left, which is the
            # raised side for side 1
            inner = (dth * side) > 0
            W = max(q["o0"] + q["bat"] + q["tw"] for q in run.secs)
            lim = np.where(inner, 0.8 * R, np.inf)
            lim = np.minimum.reduce([lim, np.r_[lim[1:], np.inf], np.r_[np.inf, lim[:-1]]])
            f = np.clip(lim / max(W, 1e-3), 0.25, 1.0)
            nrm = nrm * f[:, None]
        return L, closed, s, pts, nrm

    def _profile(self, run, p, n, s):
        """Cross-section at a station: [(offset, z)] from the low side's bottom to the back, all runs the same count."""
        q = run.P(s)
        Zp = lambda off: float(self.z(np.atleast_2d(p + n * off))[0] + self.lift_at(p + n * off)[0])
        if run.raised == "none":
            hw = q["tw"] / 2
            zl, zr = Zp(-hw), Zp(hw)
            zt = max(zl, zr) + q["h"]
            rr = min(q["r"], q["h"] * 0.5, 0.01)
            return [(-hw, zl - 0.03), (-hw, zt), (hw, zt), (hw, zr - 0.03)]
        o0, bat, h = q["o0"], q["bat"], max(q["h"], 0.003)
        r = min(q["r"], h * 0.45)
        zr = Zp(o0) if o0 < -0.35 else min(Zp(-0.3), Zp(-0.5), Zp(-0.7))  # road level, not a kerb-top lidar return
        zt = zr + h
        W = o0 + bat + max(q["tw"], r + 0.02)
        zb = Zp(W) if W > 0.35 else Zp(0.3)
        F = np.array([o0 + bat, zt - r])
        C = np.array([o0 + bat, zt])
        T = np.array([o0 + bat + r, zt])
        arc = [tuple(0.25 * F + 0.5 * C + 0.25 * T)]
        pts = [(o0, zr - 0.04), tuple(F), *arc, tuple(T), (W, zt), (W, zb)]
        lw = q.get("lw", 0.0)
        if lw > 0:  # the lowered stone, same point count: lip, front bevel, back slope (its middle), back
            Lw = LOWERED
            lip = min(Lw["lip"], h * 0.5)
            W2 = Lw["w1"] + Lw["w2"]
            z1 = zr + lip + (h - lip) * Lw["k1"]
            zb2 = Zp(W2) if W2 > 0.35 else Zp(0.3)
            low = [(0.0, zr - 0.04), (0.0, zr + lip), (Lw["w1"], z1), (Lw["w1"] + Lw["w2"] / 2, 0.5 * (z1 + zt)),
                   (W2, zt), (W2, min(zb2, zt) - 0.0)]
            pts = [tuple(np.add(np.multiply(a, 1 - lw), np.multiply(b, lw))) for a, b in zip(pts, low)]
        return pts

    def index_lowered_edges(self, runs):
        """Store the actual back edge of each ramp so adjoining paving meets the stone."""
        edges = []
        for item in runs:
            run = item["run"]
            if run.raised == "none" or not any(sec.get("lw") for sec in run.secs):
                continue
            _, _, stations, pts, normals = self._run_stations(run, item["line"])
            last = None
            for s, p, n in zip(stations, pts, normals):
                blend = run.P(s)["lw"]
                profile = self._profile(run, p, n, s)
                width, back = profile[-1]
                # Meet the lowered top, easing back to the existing pavement at the ramp ends.
                z = back + blend * (profile[-2][1] - back)
                point = [*(p + n * width), z]
                if last is not None and (last[1] or blend):
                    edges.append(LineString([last[0], point]))
                last = point, blend
        self.lowered_edges = shapely.STRtree(edges) if edges else None

    def kerb_strip_c(self, run, line, step=1.0):
        L, closed, s, pts, nrm = self._run_stations(run, line, step)
        quads = []
        for k in range(len(s) - 1):
            mid = 0.5 * (s[k] + s[k + 1])
            if not self.extent.buffer(1e-6).contains(L.interpolate(mid)):
                continue
            qa, qb = run.P(s[k]), run.P(s[k + 1])
            lo_a, lo_b = qa["o0"], qb["o0"]
            if run.raised == "none":
                hi_a, hi_b = qa["tw"] / 2, qb["tw"] / 2
            else:
                hi_a, hi_b = kerb_width(qa), kerb_width(qb)
            q = Polygon([pts[k] + nrm[k] * lo_a, pts[k + 1] + nrm[k + 1] * lo_b, pts[k + 1] + nrm[k + 1] * hi_b, pts[k] + nrm[k] * hi_a])
            q = shapely.make_valid(q) if not q.is_valid else q
            if q.area > 1e-6:
                quads.append(q.buffer(1e-4, join_style="mitre"))
        return unary_union(quads) if quads else Polygon()

    def kerb_ribbon_c(self, run, line, colour, mat, skip=None, step=1.0, tex_mean=(214, 211, 204)):
        L, closed, s, pts, nrm = self._run_stations(run, line, step)
        M = lin(colour) / lin(tex_mean)
        # colours per profile point: bottom, face, rounding, top, back
        if run.raised == "none":
            cols = [M * 0.55, M * 0.9, M * 0.9, M * 0.55]
        else:
            cols = [M * 0.5, M * 0.68, M * 0.8, np.minimum(M * 0.97, 1), M * 0.9, M * 0.6]
        cols = [np.clip(c, 0, 1) for c in cols]
        inside = [self.extent.buffer(1e-6).contains(L.interpolate(0.5 * (s[k] + s[k + 1]))) for k in range(len(s) - 1)]
        prof = [self._profile(run, pts[k], nrm[k], s[k]) for k in range(len(s))]

        def P3(k, off, z):
            q = pts[k] + nrm[k] * off
            return list(self.W([q[0], q[1], z]))

        made = 0
        tag0 = self.tag
        self.tag = ("other", "default", "kerb_ids", run.id)  # kerbs are not surfaces regions: use "other"

        def out_of(d, k0, k1):
            """World direction away from the kerb body for a profile step d = (d_offset, d_z) between stations k0, k1:
            the profile runs from the low side's bottom up the face, over the top, down the back, so the outside is
            to its left in the (offset, z) plane."""
            nw = self._wdir(0.5 * (nrm[k0] + nrm[k1]))
            return np.array([-d[1] * nw[0], -d[1] * nw[1], d[0]])

        for k in range(len(s) - 1):
            if not inside[k]:
                continue
            A, B = prof[k], prof[k + 1]
            n_pts = len(A)
            if skip is not None and not skip.is_empty:
                mp = np.array(L.interpolate(0.5 * (s[k] + s[k + 1])).coords[0])
                top_mid = mp + 0.5 * (nrm[k] + nrm[k + 1]) * (A[-1][0] * 0.6 + A[0][0] * 0.4)
                if skip.contains(Point(top_mid)):  # another kerb's top is here: only the face
                    n_pts = 2
            for j in range(n_pts - 1):
                q = [P3(k, *A[j]), P3(k + 1, *B[j]), P3(k + 1, *B[j + 1]), P3(k, *A[j + 1])]
                if abs(A[j][1] - A[j + 1][1]) < 1e-5 and abs(B[j][1] - B[j + 1][1]) < 1e-5 and abs(A[j][0] - A[j + 1][0]) < 1e-6:
                    continue  # zero-height vertical face
                cc = [cols[j], cols[j], cols[j + 1], cols[j + 1]]
                vv = lambda pr, jj: pr[jj][0] * 2 + pr[jj][1] * 2
                uv = [[s[k], vv(A, j)], [s[k + 1], vv(B, j)], [s[k + 1], vv(B, j + 1)], [s[k], vv(A, j + 1)]]
                da, db = A[j + 1][1] - A[j][1], B[j + 1][1] - B[j][1]
                dA, dB = np.subtract(A[j + 1], A[j]), np.subtract(B[j + 1], B[j])
                if abs(A[j][0] - A[j + 1][0]) < 1e-6 and da * db < 0:  # vertical face whose step changes sign
                    t = da / (da - db)
                    X = list(np.add(q[0], np.multiply(np.subtract(q[1], q[0]), t)))
                    uX = [s[k] + (s[k + 1] - s[k]) * t, uv[0][1]]
                    cX = list(cc[0])
                    self._tri_out(mat, [q[0], X, q[3]], [uv[0], uX, uv[3]], [cc[0], cX, cc[3]], out_of(dA, k, k + 1))
                    self._tri_out(mat, [X, q[1], q[2]], [uX, uv[1], uv[2]], [cX, cc[1], cc[2]], out_of(dB, k, k + 1))
                    made += 2
                    continue
                d = dA + dB if np.hypot(*(dA + dB)) > 1e-6 else (dA if np.hypot(*dA) >= np.hypot(*dB) else dB)
                o = out_of(d, k, k + 1)
                self._tri_out(mat, [q[0], q[1], q[2]], [uv[0], uv[1], uv[2]], [cc[0], cc[1], cc[2]], o)
                self._tri_out(mat, [q[0], q[2], q[3]], [uv[0], uv[2], uv[3]], [cc[0], cc[2], cc[3]], o)
                made += 2
        # end caps: where the run starts, stops, or leaves the extent; a free end inside the extent gets a rounded
        # end stone (round in plan, its face and top carried round: _bullnose), not a cut
        last = len(s) - 1
        for k in range(len(s)):
            before = inside[k - 1] if k > 0 else (closed and inside[-1])
            after = inside[k] if k < last else (closed and inside[0])
            if before != after:
                free = run.raised != "none" and ((k == 0 and run.round_ends[0]) or (k == last and run.round_ends[1]))
                if free and len(s) > 1:
                    j = 1 if k == 0 else last - 1
                    out = pts[k] - pts[j]
                    out = out / (np.linalg.norm(out) + 1e-12)
                    made += self._bullnose(prof[k], pts[k], nrm[k], out, mat, cols)
                else:
                    # the cap faces along the line, away from the run: backwards where the run starts, forwards where
                    # it stops
                    t = pts[min(k + 1, last)] - pts[max(k - 1, 0)]
                    tw = self._wdir(-t if after else t)
                    self._cap_c(k, prof[k], P3, mat, cols[1], out=np.array([tw[0], tw[1], 0.0]))
        self.tag = tag0
        return made

    def _bullnose(self, A, p, n, out, mat, cols, steps=10):
        """Rounded end stone: a half disc as wide as the kerb (axis at its middle c), whose radial section is the
        kerb's face at the rim and its flat top inside, turned from the face (theta 0) over the end (theta 90) to
        the back (theta 180)."""
        o0, W = A[0][0], A[-1][0]
        R = 0.5 * (W - o0)  # half-disc end stone, as wide as the kerb
        c = o0 + R
        zt = max(z for _, z in A)
        # radial section = the kerb's face (bottom, face, top rounding) at the rim, then the flat top to the centre;
        # a wide sloped face (mountable kerbs) is compressed to 60 % of the radius so the top stays flat, not a cone
        face = [(o - o0, z) for o, z in A[:-2]]  # bottom, face top, rounding, top-edge point
        d_top = max(face[-1][0], 1e-6)
        s = min(1.0, 0.6 * R / d_top)
        ring = [(R - d * s, z) for d, z in face]
        ring.append((0.0, zt))
        nl = np.linalg.norm(n)
        nu = n / (nl + 1e-12)
        # profile offsets are in units of the (possibly shrunk) normal: keep the plan radius in metres the same way
        th = np.linspace(0, np.pi, steps + 1)
        V = [[list(self.W([*(p + n * c - nu * nl * r * np.cos(t) + out * nl * r * np.sin(t)), z])) for t in th] for r, z in ring]
        cc = [cols[min(i, len(cols) - 2)] for i in range(len(ring))]
        # outside of the end stone: away from its axis foot (below the stone on the axis)
        foot = np.array(self.W([*(p + n * c), min(z for _, z in ring) - 0.05]))
        out = lambda tri: np.mean(np.asarray(tri, float), axis=0) - foot
        made = 0
        for i in range(len(ring) - 1):
            for j in range(steps):
                a, b, c2, d = V[i][j], V[i][j + 1], V[i + 1][j + 1], V[i + 1][j]
                uv = [[j * 0.05, i * 0.1], [(j + 1) * 0.05, i * 0.1], [(j + 1) * 0.05, (i + 1) * 0.1], [j * 0.05, (i + 1) * 0.1]]
                col = [cc[i], cc[i], cc[i + 1], cc[i + 1]]
                if i == len(ring) - 2:  # apex row: one triangle per step
                    self._tri_out(mat, [a, b, d], [uv[0], uv[1], uv[3]], [col[0], col[1], col[3]], out([a, b, d]))
                    made += 1
                else:
                    self._tri_out(mat, [a, b, c2], uv[:3], col[:3], out([a, b, c2]))
                    self._tri_out(mat, [a, c2, d], [uv[0], uv[2], uv[3]], [col[0], col[2], col[3]], out([a, c2, d]))
                    made += 2
        return made

    def _cap_c(self, k, A, P3, mat, colour, out=None):
        poly = [(o, z) for o, z in A]
        base = min(z for _, z in poly)
        ring = poly + [(poly[-1][0], base), (poly[0][0], base)]
        try:
            g = shapely.make_valid(Polygon(ring))
        except Exception:
            return
        for p in getattr(g, "geoms", [g]):
            if p.geom_type != "Polygon" or p.area < 1e-6:
                continue
            for t in shapely.constrained_delaunay_triangles(p).geoms:
                q = [P3(k, o, z) for o, z in t.exterior.coords[:3]]
                self._tri_out(mat, q, [[0, 0], [0.1, 0], [0, 0.1]], [colour] * 3, out)

    # --- direct meshes ----------------------------------------------------------------------------------------
    def add_mesh(self, mat, V, F, uv=None, uvw=None, col=None, normals=None):
        """Append a triangle mesh (world coordinates, z up) to material `mat`."""
        V = np.asarray(V, float)
        base = len(self.v[mat])
        self.v[mat].extend(V.tolist())
        self.uv[mat].extend((np.zeros((len(V), 2)) if uv is None else np.asarray(uv, float)).tolist())
        self.uvw[mat].extend((V[:, :2] if uvw is None else np.asarray(uvw, float)).tolist())
        self.col[mat].extend((np.ones((len(V), 3)) if col is None else np.asarray(col, float)).tolist())
        if normals is not None:
            self.nrm[mat].extend(np.asarray(normals, float).tolist())
        self.f[mat].extend((np.asarray(F, np.int64) + base).tolist())
        self.ftag[mat].extend([self.tag] * len(F))
        return len(F)

    # --- export ---------------------------------------------------------------------------------------------
    def export(self, path, extras=None):
        import trimesh

        from ..glb import dedupe_images, tag_semantics
        from ..paint import tag_paint_glb

        scene = trimesh.Scene()
        for mat, faces in self.f.items():
            if not faces:
                continue
            v = np.asarray(self.v[mat], float)
            v_gltf = np.c_[v[:, 0], v[:, 2], -v[:, 1]]
            spec = {"rgb": (200, 0, 200), "alpha": 1.0, "rough": 0.9, "metal": 0.0, "texture": None, "uv": "tile", "tile": (1.0, 1.0)}
            spec.update(self.materials.get(mat, {}))
            tex = spec["texture"]
            mode = spec.get("alpha_mode") or ("BLEND" if spec["alpha"] < 1 or (tex is not None and tex.mode == "RGBA") else "OPAQUE")
            rgba = [1.0, 1.0, 1.0, spec["alpha"]] if tex is not None else [*srgb_to_linear(spec["rgb"]).tolist(), spec["alpha"]]
            tile_for_maps = spec["tile"] if spec["uv"] in ("tile", "fit") else (1.0, 1.0)
            maps = surface_maps(tex, tile_for_maps, spec["rough"], spec["metal"]) if tex is not None and not spec.get("no_maps") else None
            extra = {}
            if maps:
                normal, orm, height = maps
                extra = {"normalTexture": normal, "occlusionTexture": orm, "metallicRoughnessTexture": orm}
                hdir = Path(path).parent / "textures"
                hdir.mkdir(exist_ok=True)
                height.save(hdir / f"{mat}_height.png")
                self.height_maps[mat] = {"file": f"textures/{mat}_height.png", "relief_m": tex.info["relief"], "uv": "same as baseColor"}
            kw = {}
            if mode == "MASK":
                kw["alphaCutoff"] = spec.get("alpha_cutoff", 0.5)
            pbr = trimesh.visual.material.PBRMaterial(
                name=mat, baseColorFactor=rgba, baseColorTexture=tex,
                metallicFactor=1.0 if maps else spec["metal"], roughnessFactor=1.0 if maps else spec["rough"],
                alphaMode=mode, doubleSided=spec.get("double", True), **kw, **extra)
            fit, metric = np.asarray(self.uv[mat], float), np.asarray(self.uvw[mat], float)
            tu, tv = spec["tile"]
            uv = fit if spec["uv"] == "fit" else np.c_[metric[:, 0] / tu, metric[:, 1] / tv]
            nr = np.asarray(self.nrm.get(mat, []), float)
            nr = np.c_[nr[:, 0], nr[:, 2], -nr[:, 1]] if len(nr) == len(v) else None
            col = np.asarray(self.col[mat], float)
            rgba8 = np.c_[np.clip(col, 0, 1) * 255, np.full(len(col), 255)].round().astype(np.uint8) if len(col) == len(v) else None
            # weld vertices that share position, uv, colour (and normal): draped triangles come with their own copies
            key = [np.round(v_gltf * 2e4), np.round(uv * 1e5)]
            if rgba8 is not None:
                key.append(rgba8[:, :3].astype(float))
            if nr is not None:
                key.append(np.round(nr * 1e3))
            _, first, inv = np.unique(np.hstack(key), axis=0, return_index=True, return_inverse=True)
            inv = inv.ravel()
            fa_all = inv[np.asarray(faces)]
            # one node per use: "<material>|<use>" with extras {use, use_source, region_ids / kerb_ids}; faces
            # without a tag (paint, decals, overlay, tufts) stay one node named after the material
            for node, sel, ex in self._groups(mat, len(faces)):
                fa = fa_all[sel]
                fa = fa[(fa[:, 0] != fa[:, 1]) & (fa[:, 1] != fa[:, 2]) & (fa[:, 0] != fa[:, 2])]
                if not len(fa):
                    continue
                used, fa = np.unique(fa, return_inverse=True)
                fa = fa.reshape(-1, 3)
                keep = first[used]
                if nr is not None:
                    mesh = trimesh.Trimesh(v_gltf[keep], fa, vertex_normals=nr[keep], process=False)
                else:
                    mesh = trimesh.Trimesh(v_gltf[keep], fa, process=False)
                mesh.visual = trimesh.visual.TextureVisuals(uv=uv[keep], material=pbr)
                if rgba8 is not None:
                    mesh.visual.vertex_attributes["color"] = rgba8[keep]
                scene.add_geometry(mesh, node_name=node, geom_name=node)
                if ex:
                    self.node_extras[node] = ex
        n_extra = 0
        sems = self.semantics()
        for sc in self.extra_scenes:  # shared meshes stay shared (one mesh, many nodes)
            sems.update(sc.metadata.get("material_semantics", {}))
            added = set()
            for node in sc.graph.nodes_geometry:
                T, gn = sc.graph[node]
                if gn not in added:
                    scene.add_geometry(sc.geometry[gn], node_name=f"F_{node}", geom_name=f"F_{gn}", transform=T)
                    added.add(gn)
                else:
                    scene.graph.update(frame_to=f"F_{node}", frame_from=scene.graph.base_frame, matrix=T, geometry=f"F_{gn}")
                n_extra += len(sc.geometry[gn].faces)
        if extras:
            scene.metadata["extras"] = extras
        scene.export(path)
        dedupe_images(path)
        tag_paint_glb(path)
        self.material_table = tag_semantics(path, sems, self.node_extras)
        self.extra_triangles = n_extra
        return sum(len(f) for f in self.f.values()) + n_extra

    def _groups(self, mat, n):
        """[(node name, face index array, node extras)] for a material's faces, split by use tag."""
        tags = self.ftag.get(mat, [])
        if len(tags) != n or all(t is None for t in tags):
            return [(mat, np.arange(n), None)]
        by = {}
        for i, t in enumerate(tags):
            by.setdefault(t[0] if t else None, []).append(i)
        out = []
        for use, idx in by.items():
            if use is None:
                out.append((mat, np.asarray(idx), None))
                continue
            ts = {tags[i] for i in idx}
            src = {t[1] for t in ts}
            ex = {"use": use, "use_source": src.pop() if len(src) == 1 else "mixed"}
            for key in sorted({t[2] for t in ts}):
                ex[key] = sorted({t[3] for t in ts if t[2] == key})
            out.append((f"{mat}|{use}", np.asarray(idx), ex))
        return out
