"""Version B ground kit: groundkit.Ground plus vertex colours (glTF COLOR_0), a fast kerb probe, draping with
per-vertex colour and UV functions, typed kerb profiles (barrier / low / edging / dropped / sloped / mountable)
built as ribbons from cross-sections, and an export that writes the vertex colours.

Vertex colours are LINEAR multipliers (0..1) of the material's tiling detail texture: the measured daylight colour
of each surface divided by the texture's mean colour, times slow tone noise, gutter grime and similar effects.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ..groundkit import Ground
from ..kit import srgb_to_linear
from ..textures import surface_maps


def lin(c):
    return srgb_to_linear(np.clip(c, 0, 255))


class Noise:
    """Smooth value noise in the model frame, about N(0, 1), evaluated at any points (deterministic)."""

    def __init__(self, extent, seed=0):
        self.e = extent
        self.seed = seed
        self._g = {}

    def __call__(self, ab, scale, seed=0):
        key = (scale, seed)
        a0, a1, b0, b1 = self.e
        if key not in self._g:
            rng = np.random.default_rng(self.seed * 7919 + seed * 31 + int(scale * 100))
            g = rng.normal(size=(int((b1 - b0) / scale) + 6, int((a1 - a0) / scale) + 6))
            self._g[key] = g / 0.6  # cubic interpolation lowers the spread
        ab = np.atleast_2d(ab)
        c = (ab[:, 0] - a0) / scale + 2
        r = (ab[:, 1] - b0) / scale + 2
        return map_coordinates(self._g[key], [r, c], order=3, mode="nearest")


class GroundB(Ground):
    def __init__(self, frame, terrain, extent, cell=1.0):
        super().__init__(frame, terrain, extent, cell)
        self.col = defaultdict(list)
        self._kd = None
        self.kerb_lines = []
        self._decal = Polygon()
        self.pieces = []  # (material, geometry) of every draped surface, for coverage

    # --- geometry with colours --------------------------------------------------------------------
    def poly3(self, mat, pts, uvs=None, cols=None):
        n0 = len(self.v[mat])
        super().poly3(mat, pts, uvs)
        k = len(self.v[mat]) - n0
        if k:
            self.col[mat].extend(np.asarray(cols, float).tolist() if cols is not None else [[1.0, 1.0, 1.0]] * k)

    # --- kerb probe (vectorised version of Ground._probe) --------------------------------------------
    def _kerb_index(self):
        if self._kd is None:
            P, N = [], []
            for L in self.kerb_lines:
                s = np.arange(0, L.length + 1e-9, 0.04)
                pts = np.array([L.interpolate(v).coords[0] for v in s])
                if len(pts) < 2:
                    continue
                t = np.gradient(pts, axis=0)
                t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
                P.append(pts)
                N.append(np.c_[-t[:, 1], t[:, 0]])
            self._kp = np.vstack(P) if P else np.zeros((1, 2)) + 1e9
            self._kn = np.vstack(N) if N else np.zeros((1, 2))
            self._kd = cKDTree(self._kp)
        return self._kd

    def lift_at(self, ab):
        """Extra height of the built surface at (a, b) (zones such as the roundabout island's raised grass)."""
        ab = np.atleast_2d(np.asarray(ab, float))
        out = np.zeros(len(ab))
        for g, dz in getattr(self, "lift_zones", []):
            out = np.maximum(out, np.where(shapely.contains_xy(g, ab[:, 0], ab[:, 1]), dz, 0.0))
        return out

    def kerb_dist(self, ab):
        d, _ = self._kerb_index().query(np.atleast_2d(ab))
        return d

    def probe(self, P, centre, reach=0.35, off=0.3):
        P = np.atleast_2d(np.asarray(P, float))
        d, i = self._kerb_index().query(P)
        out = P.copy()
        near = d < reach
        if near.any():
            foot, nrm = self._kp[i[near]], self._kn[i[near]]
            side = np.where(((np.asarray(centre) - foot) * nrm).sum(1) >= 0, 1.0, -1.0)
            out[near] = foot + nrm * side[:, None] * off
        return out

    # --- draping ----------------------------------------------------------------------------------------
    def drape(self, mat, geom, colour_fn=None, uv_fn=None, cell=None, lift=0.0, on_surface=False, record=True):
        """Cut geom into grid cells, triangulate, lay on the terrain (or on the built surfaces), colour per vertex."""
        if geom.is_empty:
            return
        if record and not on_surface:
            self.pieces.append((mat, geom))
        cs = cell or self.cell
        a0, b0, a1, b1 = geom.bounds
        tris_all, cent_all = [], []
        cells = [box(ga, gb, ga + cs, gb + cs) for ga in np.arange(np.floor(a0 / cs) * cs, a1, cs)
                 for gb in np.arange(np.floor(b0 / cs) * cs, b1, cs)]
        if not cells:
            return
        tree = shapely.STRtree(cells)
        for idx in tree.query(geom, predicate="intersects"):
            piece = geom.intersection(cells[int(idx)])
            if piece.is_empty or piece.area < 1e-5:
                continue
            for poly in getattr(piece, "geoms", [piece]):
                if not isinstance(poly, Polygon) or poly.area < 1e-5:
                    continue
                c = np.array(poly.representative_point().coords[0])
                for t in shapely.constrained_delaunay_triangles(poly).geoms:
                    tris_all.append(np.array(t.exterior.coords[:3]))
                    cent_all.append(c)
        if not tris_all:
            return
        T = np.array(tris_all)  # (n, 3, 2)
        C = np.repeat(np.array(cent_all), 3, axis=0)
        P = T.reshape(-1, 2)
        if on_surface:
            Z = self.surface_z(P) + lift
        else:
            # probe in one go: the side of each vertex is decided by its own piece's centre
            d, i = self._kerb_index().query(P)
            Q = P.copy()
            near = d < 0.35
            # past a kerb's end the nearest kerb point is the end itself and the offset runs along the kerb: no
            # side to take a level from there (the tip of an island would pull the road up)
            perp = np.abs(((P - self._kp[i]) * self._kn[i]).sum(1))
            near &= (perp > 0.7 * d) | (d < 0.02)
            if near.any():
                foot, nrm = self._kp[i[near]], self._kn[i[near]]
                side = np.where(((C[near] - foot) * nrm).sum(1) >= 0, 1.0, -1.0)
                Q[near] = foot + nrm * side[:, None] * 0.3
            faces = getattr(self, "face_lines", None)
            if faces:  # retaining walls' raised faces: each side reads its own ground 0.6 m out (past the terrain cut
                # and the 3 x 3 median that smears it), else the raised side droops into a crevice at the wall
                for Lf in faces:
                    d_ = shapely.distance(Lf, shapely.points(P))
                    nf = d_ < 0.65
                    if not nf.any():
                        continue
                    pp = P[nf]
                    s_ = shapely.line_locate_point(Lf, shapely.points(pp))
                    foot = shapely.get_coordinates(shapely.line_interpolate_point(Lf, s_))
                    a_ = shapely.get_coordinates(shapely.line_interpolate_point(Lf, np.maximum(s_ - 0.05, 0)))
                    b_ = shapely.get_coordinates(shapely.line_interpolate_point(Lf, np.minimum(s_ + 0.05, Lf.length)))
                    t_ = b_ - a_
                    t_ /= np.linalg.norm(t_, axis=1, keepdims=True) + 1e-12
                    n_ = np.c_[-t_[:, 1], t_[:, 0]]
                    sd = np.where(((C[nf] - foot) * n_).sum(1) >= 0, 1.0, -1.0)
                    Q[nf] = foot + n_ * sd[:, None] * 0.6
            Z = self.z(Q) + lift + self.lift_at(P)
            edges = getattr(self, "lowered_edges", None)
            if edges is not None and not getattr(self, "low_side", False):
                # Separate cuts of a kerb, repair and paving have different vertices.
                # Interpolate along the same edge instead of sampling noisy LiDAR there.
                points = shapely.points(P)
                (rows, ids), distances = edges.query_nearest(
                    points, max_distance=0.35, all_matches=False, return_distance=True)
                if len(rows):
                    segments = edges.geometries[ids]
                    along = shapely.line_locate_point(segments, points[rows])
                    target = shapely.get_z(shapely.line_interpolate_point(segments, along)) + lift
                    # Blend away from the contact line so a grid cut millimetres
                    # behind the kerb cannot create a vertical sliver of paving.
                    weight = np.clip((0.35 - distances) / 0.349, 0, 1)
                    Z[rows] += (target - Z[rows]) * weight
            if getattr(self, "road_floor", False) and getattr(self, "low_side", False):
                # a carriageway piece is always on the kerbs' low side: near any kerb, the lowest ground within
                # 0.45 m. The side test is unreliable at sharp island noses and kerb ends, where the raw lidar mixes
                # road and kerb top and tilted the road into blades and wedges. Depends only on the vertex, so
                # neighbouring pieces still share their edges
                lo = d < 0.7
                if lo.any():
                    R_ = P[lo]
                    zs = [self.z(R_)] + [self.z(R_ + 0.45 * np.array([np.cos(t), np.sin(t)]))
                                         for t in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
                    Z[lo] = np.min(zs, axis=0) + lift + self.lift_at(R_)
            for zg, zt in getattr(self, "top_zones", ()):
                # pieces inside a raised structure's top (raised bed fill, plinth terrace): flat at its level; decided
                # by the piece (split at the zone outline), so the pieces just outside stay on the ground
                inz = shapely.contains_xy(zg, C[:, 0], C[:, 1])
                if inz.any():
                    Z[inz] = zt + lift
        cols =colour_fn(P) if colour_fn is not None else np.ones((len(P), 3))
        uvs = uv_fn(P) if uv_fn is not None else None
        Z = Z.reshape(-1, 3)
        for k in range(len(T)):
            p = T[k]
            zz = Z[k]
            if not on_surface:
                self._tri_ab.append(np.c_[p, zz])
                self._tree = None
            pts = self.W(np.c_[p, zz])
            cc = cols[3 * k:3 * k + 3]
            uu = uvs[3 * k:3 * k + 3] if uvs is not None else None
            if np.cross(pts[1] - pts[0], pts[2] - pts[0])[2] < 0:
                pts, cc = pts[::-1], cc[::-1]
                uu = uu[::-1] if uu is not None else None
            self.poly3(mat, pts, None if uu is None else np.asarray(uu).tolist(), cc)

    def _drape(self, mat, geom, lift=0.0, inward=0.25, on_surface=False):  # used by Ground.mark
        self.drape(mat, geom, colour_fn=getattr(self, "_mark_colour", None), cell=self.cell, lift=lift, on_surface=on_surface, record=False)

    def mark(self, poly_ab, mat="paint", lift=0.012):
        super().mark(poly_ab, mat, lift)

    def decal(self, mat, geom, colour_fn=None, uv_fn=None, lift=0.006):
        """Flat decal (crack seal, cover, repaired patch) on the built surface; decals never overlap each other."""
        g = geom.intersection(self.extent).difference(self._decal)
        if hasattr(self, "_marked"):
            g = g.difference(self._marked)
        g = shapely.make_valid(g)
        if g.is_empty or g.area < 1e-4:
            return
        self._decal = unary_union([self._decal, g])
        self.drape(mat, g, colour_fn, uv_fn, cell=0.5, lift=lift, on_surface=True)

    # --- kerbs -------------------------------------------------------------------------------------------
    @staticmethod
    def clean_line(line):
        out = [tuple(map(float, line[0]))]
        for p in line[1:]:
            if np.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 0.002:
                out.append(tuple(map(float, p)))
        return out

    def _stations(self, line, side, sections, step=0.5):
        """Stations along a kerb line (every `step`, at its vertices, section ends and the extent edge) and the
        mitred normals there, pointing to the raised side."""
        line = self.clean_line(line)
        L = LineString(line)
        closed = np.allclose(line[0], line[-1])
        Ltot = L.length
        ss = set(np.arange(0, Ltot, step).tolist()) | {Ltot}
        for s0, s1, *_ in sections:
            ss |= {min(max(s0, 0), Ltot), min(max(s1, 0), Ltot)}
        cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.asarray(line, float), axis=0), axis=1))]
        ss |= set(cum.tolist())
        # where the line leaves the extent: cut exactly there
        inter = L.intersection(self.extent.boundary)
        for p in getattr(inter, "geoms", [inter]):
            if p.geom_type == "Point":
                ss.add(L.project(p))
        s = np.array(sorted(ss))
        keep = [0]
        for k in range(1, len(s)):  # stations closer than 4 cm make sliver quads that fold over at corners
            if s[k] - s[keep[-1]] > 0.04 or k == len(s) - 1:
                if k == len(s) - 1 and s[k] - s[keep[-1]] <= 0.04 and len(keep) > 1:
                    keep[-1] = k
                else:
                    keep.append(k)
        s = s[keep]
        pts = np.array([L.interpolate(v).coords[0] for v in s])
        # mitred normals towards the raised side
        seg = np.diff(np.asarray(line, float), axis=0)
        seg_t = seg / (np.linalg.norm(seg, axis=1, keepdims=True) + 1e-12)
        nrm = np.zeros_like(pts)
        for k, v in enumerate(s):
            j = int(np.clip(np.searchsorted(cum, v, side="right") - 1, 0, len(seg_t) - 1))
            t = seg_t[j]
            at_vertex = np.isclose(cum, v, atol=1e-6)
            if at_vertex.any():
                jv = int(np.argmax(at_vertex))
                t0 = seg_t[jv - 1] if jv > 0 else (seg_t[-1] if closed else seg_t[0])
                t1 = seg_t[jv] if jv < len(seg_t) else (seg_t[0] if closed else seg_t[-1])
                tm = t0 + t1
                if np.linalg.norm(tm) < 1e-6:
                    tm = t1
                tm = tm / np.linalg.norm(tm)
                cosh = max(0.5, float(np.dot(tm, t1)))
                nrm[k] = np.array([-tm[1], tm[0]]) / cosh
            else:
                nrm[k] = np.array([-t[1], t[0]])
        nrm *= side

        return L, closed, s, pts, nrm

    def kerb_strip(self, line, side, sections, step=0.5):
        """The ground a kerb takes in plan (the top for vertical kerbs, the whole ramp for sloped ones): the same
        quads the ribbon is built on, so the surfaces cut at it meet the kerb exactly."""
        L, closed, s, pts, nrm = self._stations(line, side, sections, step)
        quads = []
        for k in range(len(s) - 1):
            mid = 0.5 * (s[k] + s[k + 1])
            if not self.extent.buffer(1e-6).contains(L.interpolate(mid)):
                continue
            typ, h, fw, tw = next(((q[2], q[3], q[4], q[5]) for q in sections if q[0] - 1e-6 <= mid <= q[1] + 1e-6), sections[-1][2:])
            lo, hi = (-max(fw / 2, 0.05), max(fw / 2, 0.05)) if typ in ("sloped", "mountable") else (0.0, tw)
            q = Polygon([pts[k] + nrm[k] * lo, pts[k + 1] + nrm[k + 1] * lo, pts[k + 1] + nrm[k + 1] * hi, pts[k] + nrm[k] * hi])
            q = shapely.make_valid(q) if not q.is_valid else q
            if q.area > 1e-6:
                quads.append(q.buffer(1e-4, join_style="mitre"))
        return unary_union(quads) if quads else Polygon()

    def kerb_ribbon(self, line, side, sections, colour, mat, skip=None, unit=1.0, step=0.5, chamfer=0.02, tex_mean=(214, 211, 204)):
        """Kerb along `line` (face line; raised side left of the direction for side=1) with typed cross-sections.

        sections: [(s0, s1, type, height, face_width, top_width)]; types: barrier, low, edging, dropped (vertical
        face of `height` and a top `top_width` wide), sloped, mountable (a ramp `face_width` wide centred on the
        line). The top's back edge meets the raised surface; a back face closes any step to it. skip: polygon where
        the top is already built (another kerb); there only the face is built. Colour: daylight sRGB of the kerb.
        """
        L, closed, s, pts, nrm = self._stations(line, side, sections, step)
        line = list(L.coords)

        def sec_at(v):
            for s0, s1, typ, h, fw, tw in sections:
                if s0 - 1e-6 <= v <= s1 + 1e-6:
                    return typ, h, fw, tw
            return sections[-1][2:]

        Z = lambda q: self.z(np.atleast_2d(q))
        M = lin(colour) / lin(tex_mean)
        face_c, low_c, top_c, edge_c, back_c = M * 0.72, M * 0.5, M * 0.88, np.minimum(M * 0.95, 1), M * 0.65
        made = 0

        def profile(k, typ, h, fw, tw):
            """Cross-section at station k: list of (offset, z, colour), from the road up to the back edge."""
            p, n = pts[k], nrm[k]
            zr = float(Z(p - n * 0.3)[0])
            if typ in ("sloped", "mountable"):
                half = max(fw / 2, 0.05)
                zl = float(Z(p - n * half)[0]) if half > 0.35 else zr
                zb = float(Z(p + n * half)[0]) if half > 0.35 else float(Z(p + n * 0.3)[0])
                ztop = max(zl + h, zl + 0.01)
                pr = [(-half, zl, low_c), (half, ztop, top_c)]
                pr.append((half, zb, back_c))  # back face (zero height where the ramp meets the surface)
                return pr
            zt = zr + h
            zb = float(Z(p + n * 0.3)[0])
            ch = min(chamfer, h * 0.4) if h > 0.03 else 0.0
            pr = [(0.0, zr - 0.03, low_c), (0.0, zt - ch, face_c)]
            if ch:
                pr.append((ch, zt, edge_c))
            pr.append((tw, zt, top_c))
            pr.append((tw, zb, back_c))
            return pr

        def P3(k, off, z):
            q = pts[k] + nrm[k] * off
            return [*self.W([q[0], q[1], z])]

        prev = None
        for k in range(len(s) - 1):
            mid = 0.5 * (s[k] + s[k + 1])
            mp = L.interpolate(mid)
            if not self.extent.buffer(1e-6).contains(mp):
                prev = None
                continue
            typ, h, fw, tw = sec_at(mid)
            A, B = profile(k, typ, h, fw, tw), profile(k + 1, typ, h, fw, tw)
            if skip is not None and not skip.is_empty:
                top_mid = np.array(mp.coords[0]) + 0.5 * (nrm[k] + nrm[k + 1]) * max(tw * 0.5, 0.05)
                if skip.contains(Point(top_mid)):  # another kerb's top is here: only the face
                    A, B = A[:2], B[:2]
            for j in range(min(len(A), len(B)) - 1):
                q = [P3(k, A[j][0], A[j][1]), P3(k + 1, B[j][0], B[j][1]), P3(k + 1, B[j + 1][0], B[j + 1][1]), P3(k, A[j + 1][0], A[j + 1][1])]
                cc = [A[j][2], B[j][2], B[j + 1][2], A[j + 1][2]]
                du = [s[k] / unit, s[k + 1] / unit]
                vv = lambda pr, jj: pr[jj][0] * 2 + pr[jj][1] * 2
                uv = [[du[0], vv(A, j)], [du[1], vv(B, j)], [du[1], vv(B, j + 1)], [du[0], vv(A, j + 1)]]
                if np.linalg.norm(np.cross(np.subtract(q[1], q[0]), np.subtract(q[3], q[0]))) < 1e-9 and \
                        np.linalg.norm(np.cross(np.subtract(q[2], q[1]), np.subtract(q[3], q[1]))) < 1e-9:
                    continue
                da, db = A[j + 1][1] - A[j][1], B[j + 1][1] - B[j][1]
                if A[j][0] == A[j + 1][0] and da * db < 0:  # vertical face whose step changes sign: no bow-tie
                    t = da / (da - db)
                    X = list(np.add(q[0], np.multiply(np.subtract(q[1], q[0]), t)))
                    uX = [du[0] + (du[1] - du[0]) * t, uv[0][1]]
                    cX = list(np.add(cc[0], np.multiply(np.subtract(cc[1], cc[0]), t)))
                    self.poly3(mat, [q[0], X, q[3]], [uv[0], uX, uv[3]], [cc[0], cX, cc[3]])
                    self.poly3(mat, [X, q[1], q[2]], [uX, uv[1], uv[2]], [cX, cc[1], cc[2]])
                    made += 2
                    continue
                if abs(da) < 1e-4 and abs(db) < 1e-4 and A[j][0] == A[j + 1][0]:
                    continue  # zero-height back face
                self.poly3(mat, [q[0], q[1], q[2]], [uv[0], uv[1], uv[2]], [cc[0], cc[1], cc[2]])
                self.poly3(mat, [q[0], q[2], q[3]], [uv[0], uv[2], uv[3]], [cc[0], cc[2], cc[3]])
                made += 2
            # caps where the section changes or the kerb starts / stops
            if prev is None:
                if not (closed and k == 0):
                    self._cap(k, A, P3, mat, face_c)
            elif prev[0] != (typ, h, fw, tw):
                self._cap(k, prev[1], P3, mat, face_c, other=A)
            prev = ((typ, h, fw, tw), B, k + 1)
            nxt_mid = 0.5 * (s[k + 1] + s[k + 2]) if k + 2 < len(s) else None
            if nxt_mid is None or not self.extent.buffer(1e-6).contains(L.interpolate(nxt_mid)):
                if not (closed and nxt_mid is None):
                    self._cap(k + 1, B, P3, mat, face_c)
        return made

    def _cap(self, k, A, P3, mat, colour, other=None):
        """Vertical end face of a kerb section at station k: between its profile and the ground (or another profile)."""
        poly = [(o, z) for o, z, _ in A]
        if other is None:
            base_z = min(z for _, z in poly) if poly else 0
            ring = poly + [(poly[-1][0], base_z), (poly[0][0], base_z)]
        else:
            ring = poly + [(o, z) for o, z, _ in other][::-1]
        try:
            g = shapely.make_valid(Polygon(ring))
        except Exception:
            return
        for p in getattr(g, "geoms", [g]):
            if p.geom_type != "Polygon" or p.area < 1e-5:
                continue
            for t in shapely.constrained_delaunay_triangles(p).geoms:
                q = [P3(k, o, z) for o, z in t.exterior.coords[:3]]
                self.poly3(mat, q, [[0, 0], [0.1, 0], [0, 0.1]], [colour] * 3)

    def drop_overlaps(self, only=("kerb",)):
        """Remove the smaller face of each coplanar overlapping pair inside kerb ribbons (folds at sharp island
        corners, a few cm²); returns how many were removed."""
        from ..zfight import find_overlaps

        index = []
        for mat, faces in self.f.items():
            index += [(mat, k) for k in range(len(faces))]
        gone = set()
        for o in find_overlaps(self):
            i, j = o["tris"]
            (mi, ki), (mj, kj) = index[i], index[j]
            if not (mi.startswith(only) and mj.startswith(only)):
                continue
            area = lambda m, k: np.linalg.norm(np.cross(*(np.asarray(self.v[m])[list(self.f[m][k])][1:] - np.asarray(self.v[m])[self.f[m][k][0]])))
            gone.add((mi, ki) if area(mi, ki) <= area(mj, kj) else (mj, kj))
        for mat in {m for m, _ in gone}:
            ks = {k for m, k in gone if m == mat}
            tags = getattr(self, "ftag", {}).get(mat)
            if tags is not None and len(tags) == len(self.f[mat]):  # GroundC's per-face use tags stay in step
                self.ftag[mat] = [t for k, t in enumerate(tags) if k not in ks]
            self.f[mat] = [f for k, f in enumerate(self.f[mat]) if k not in ks]
        return len(gone)

    # --- export ---------------------------------------------------------------------------------------------
    def coverage(self) -> float:
        u = unary_union([g for _, g in self.pieces] + [self.strips])
        return float(u.intersection(self.extent).area / self.extent.area)

    def export(self, path, extras=None):
        import trimesh

        from ..glb import dedupe_images

        scene = trimesh.Scene()
        for mat, faces in self.f.items():
            if not faces:
                continue
            v = np.asarray(self.v[mat], float)
            v_gltf = np.c_[v[:, 0], v[:, 2], -v[:, 1]]
            spec = {"rgb": (200, 0, 200), "alpha": 1.0, "rough": 0.9, "metal": 0.0, "texture": None, "uv": "tile", "tile": (1.0, 1.0)}
            spec.update(self.materials.get(mat, {}))
            tex = spec["texture"]
            blend = spec["alpha"] < 1 or (tex is not None and tex.mode == "RGBA")
            rgba = [1.0, 1.0, 1.0, spec["alpha"]] if tex is not None else [*srgb_to_linear(spec["rgb"]).tolist(), spec["alpha"]]
            tile_for_maps = spec["tile"] if spec["uv"] in ("tile", "fit") else spec["box"][2:] if spec["uv"] == "planar" else (1.0, 1.0)
            maps = surface_maps(tex, tile_for_maps, spec["rough"], spec["metal"]) if tex is not None else None
            extra = {}
            if maps:
                normal, orm, height = maps
                extra = {"normalTexture": normal, "occlusionTexture": orm, "metallicRoughnessTexture": orm}
                hdir = Path(path).parent / "textures"
                hdir.mkdir(exist_ok=True)
                height.save(hdir / f"{mat}_height.png")
                self.height_maps[mat] = {"file": f"textures/{mat}_height.png", "relief_m": tex.info["relief"], "uv": "same as baseColor"}
            pbr = trimesh.visual.material.PBRMaterial(
                name=mat, baseColorFactor=rgba, baseColorTexture=tex,
                metallicFactor=1.0 if maps else spec["metal"], roughnessFactor=1.0 if maps else spec["rough"],
                alphaMode="BLEND" if blend else "OPAQUE", doubleSided=True, **extra)
            fit, metric = np.asarray(self.uv[mat], float), np.asarray(self.uvw[mat], float)
            tu, tv = spec["tile"]
            if spec["uv"] == "fit":
                uv = fit
            else:
                uv = np.c_[metric[:, 0] / tu, metric[:, 1] / tv]
            mesh = trimesh.Trimesh(v_gltf, np.asarray(faces), process=False)
            mesh.visual = trimesh.visual.TextureVisuals(uv=uv, material=pbr)
            col = np.asarray(self.col[mat], float)
            if len(col) == len(v):
                rgba8 = np.c_[np.clip(col, 0, 1) * 255, np.full(len(col), 255)].round().astype(np.uint8)
                mesh.visual.vertex_attributes["color"] = rgba8
            scene.add_geometry(mesh, node_name=mat, geom_name=mat)
        if extras:
            scene.metadata["extras"] = extras
        scene.export(path)
        dedupe_images(path)
        return sum(len(f) for f in self.f.values())
