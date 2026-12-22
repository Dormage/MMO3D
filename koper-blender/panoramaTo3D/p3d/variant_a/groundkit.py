"""Ground modelling kit: surfaces draped on the lidar terrain, kerbs, road markings and street props.

Author everything in the model's frame (a, b) like buildings. Surfaces are added in priority order and
never overlap: each new surface is cut by the ones before it, and fill() covers what is left of the extent.
Every point of the result lies on the terrain (plus a lift for markings), so nothing floats or sinks.
"""
from __future__ import annotations

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ..frame import Frame
from ..kit import Builder


class Ground(Builder):
    def __init__(self, frame: Frame, terrain, extent, cell=2.0):
        super().__init__(frame)
        import copy

        from scipy.ndimage import median_filter

        self.T = copy.copy(terrain)  # a 3 x 3 median removes the cm noise of the per-cell medians but keeps kerb steps
        self.T.z = median_filter(terrain.z, size=3)
        self.extent = box(extent[0], extent[2], extent[1], extent[3])
        self.cell = cell
        self.taken = Polygon()
        self.surfaces: list[tuple[str, object]] = []
        self.props: list[dict] = []
        self.kerb_lines: list[LineString] = []  # surfaces take each side's own height next to these
        self._tri_ab: list[np.ndarray] = []  # surface triangles (a, b, z), so markings can sit exactly on them
        self._tree = None

    # --- heights -----------------------------------------------------------------------------------
    def z(self, ab):
        ab = np.atleast_2d(np.asarray(ab, float))
        xy = self.frame.to_world(np.c_[ab, np.zeros(len(ab))])[:, :2]
        return self.T(xy)

    def surface_z(self, ab):
        """Height of the built surfaces at points (a, b): markings and props sit on the mesh, not the raw terrain."""
        from shapely import STRtree
        from shapely.geometry import Polygon as P_

        if self._tree is None:
            self._tree = STRtree([P_(t[:, :2]) for t in self._tri_ab])
        out = []
        for q in np.atleast_2d(ab):
            idx = self._tree.query(Point(q), predicate="intersects")
            if len(idx) == 0:
                out.append(float(self.z(q)[0]))
                continue
            t = self._tri_ab[int(idx[0])]
            (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = t
            det = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
            l1 = ((y2 - y3) * (q[0] - x3) + (x3 - x2) * (q[1] - y3)) / det
            l2 = ((y3 - y1) * (q[0] - x3) + (x1 - x3) * (q[1] - y3)) / det
            out.append(l1 * z1 + l2 * z2 + (1 - l1 - l2) * z3)
        return np.array(out)

    def _probe(self, p, centre, reach=0.35, off=0.3):
        """Where to read the terrain for each vertex. Away from kerbs: at the vertex itself, so neighbouring
        pieces share heights and the mesh has no cracks. Next to a kerb: a fixed point on this piece's side
        of it, so the road and the kerb top get their own levels (the same for every piece on that side)."""
        out = np.array(p, float)
        for k, q in enumerate(out):
            best = None
            for L in self.kerb_lines:
                dist = L.distance(Point(q))
                if dist < reach and (best is None or dist < best[0]):
                    best = (dist, L)
            if best is None:
                continue
            L = best[1]
            s = L.project(Point(q))
            if not L.is_closed and (s <= 1e-6 or s >= L.length - 1e-6):
                continue  # beyond the end of a kerb: the side is undefined there (read the terrain at the vertex, no spikes)
            foot = np.array(L.interpolate(s).coords[0])
            t = np.array(L.interpolate(min(L.length, s + 0.05)).coords[0]) - np.array(L.interpolate(max(0.0, s - 0.05)).coords[0])
            nrm = np.array([-t[1], t[0]]) / (np.linalg.norm(t) + 1e-12)
            side = 1.0 if np.dot(np.asarray(centre) - foot, nrm) >= 0 else -1.0
            out[k] = foot + nrm * side * off
        return out

    def _drape(self, mat, geom, lift=0.0, inward=0.25, on_surface=False):
        """Triangulate a polygon (cut into grid cells so it follows the terrain) and lay it on the terrain.

        Each vertex takes the terrain height a little inside its own piece, so the two sides of a kerb
        get their own levels instead of a smeared ramp.
        """
        a0, b0, a1, b1 = geom.bounds
        cs = self.cell
        for ga in np.arange(np.floor(a0 / cs) * cs, a1, cs):
            for gb in np.arange(np.floor(b0 / cs) * cs, b1, cs):
                piece = geom.intersection(box(ga, gb, ga + cs, gb + cs))
                if piece.is_empty or piece.area < 1e-5:
                    continue
                for poly in getattr(piece, "geoms", [piece]):
                    if not isinstance(poly, Polygon) or poly.area < 1e-5:
                        continue
                    c = np.array(poly.representative_point().coords[0])
                    tris = shapely.constrained_delaunay_triangles(poly)
                    for t in tris.geoms:
                        p = np.array(t.exterior.coords[:3])
                        if on_surface:
                            zz = self.surface_z(p) + lift
                        else:
                            zz = self.z(self._probe(p, c)) + lift
                            self._tri_ab.append(np.c_[p, zz])
                            self._tree = None
                        pts = self.W(np.c_[p, zz])
                        if np.cross(pts[1] - pts[0], pts[2] - pts[0])[2] < 0:
                            pts = pts[::-1]
                        self.poly3(mat, pts)

    # --- surfaces ------------------------------------------------------------------------------------
    def surface(self, mat, poly_ab, lift=0.0):
        """A ground surface (asphalt, grass, paving...). Parts already taken by earlier surfaces are cut off."""
        g = Polygon(poly_ab) if not hasattr(poly_ab, "geom_type") else poly_ab
        from .groundgen import clean

        g = clean(clean(g).intersection(self.extent).difference(self.taken))
        if g.is_empty:
            return
        self.taken = clean(unary_union([self.taken, g]))
        self.surfaces.append((mat, g))
        self._drape(mat, g, lift)

    def fill(self, mat):
        self.surface(mat, self.extent)

    def coverage(self) -> float:
        return float(self.taken.intersection(self.extent).area / self.extent.area)

    # --- kerbs ------------------------------------------------------------------------------------------
    def kerb(self, line_ab, side=1, width=0.15, mat="kerb", drop=(), _strip=True):
        """Kerb along a polyline: the raised side is to the left of the line's direction (side=1) or right (-1).

        Adds the kerb top as a surface strip (call before the surfaces next to it) and the vertical face
        from the low side's height up to the kerb top. drop = [(s0, s1), ...] lengths along the line where
        the kerb is lowered (crossings, driveways): no face there.
        """
        L = LineString(line_ab)
        self.kerb_lines.append(L)
        if _strip:
            self.surface(mat, L.buffer(side * width, single_sided=True))
        n_seg = max(2, int(L.length / 0.5))
        s = np.linspace(0, L.length, n_seg + 1)
        pts = np.array([L.interpolate(v).coords[0] for v in s])
        tang = np.gradient(pts, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
        left = np.c_[-tang[:, 1], tang[:, 0]] * side  # towards the raised side
        z_low = self.z(pts - left * 0.3)
        z_top = self.z(pts + left * 0.08)  # on the kerb strip itself
        for i in range(n_seg):
            mid = 0.5 * (s[i] + s[i + 1])
            if any(d0 <= mid <= d1 for d0, d1 in drop):
                continue
            if z_top[i] - z_low[i] < 0.02 and z_top[i + 1] - z_low[i + 1] < 0.02:
                continue
            p, q = pts[i], pts[i + 1]
            quad = [[*p, z_low[i] - 0.03], [*q, z_low[i + 1] - 0.03], [*q, z_top[i + 1]], [*p, z_top[i]]]
            self.poly3(mat, self.W(quad))

    def kerb_typed(self, line_ab, side=1, kind="barrier", sections=(), top_width=0.15, top_mat="kerb", face_mat="kerb_face",
                   face_width=0.0, strip=True, register=True):
        """Kerb with a measured type per stretch (variant A).

        kind / sections[i]["type"]: barrier (vertical face + top strip), low (same, a few cm), edging (narrow, flush-ish),
        mountable (bevelled face: the face leans over face_width towards the low side), sloped (the kerb ramps down over
        face_width: no face, the terrain carries the ramp), dropped (flush: no face). Only stretches with a face are
        registered as kerb lines, so the surfaces on either side of a sloped or dropped stretch share their heights
        (no cracks) while the two sides of a real step take their own levels.
        """
        L = LineString(line_ab)
        secs = sorted([(float(s["from_m"]), float(s["to_m"]), s["type"], float(s.get("face_width_m", face_width) or 0.0)) for s in sections])

        def at(sv):
            for s0, s1, t, fw in secs:
                if s0 <= sv <= s1:
                    return t, fw
            return kind, face_width

        n_seg = max(2, int(np.ceil(L.length / 0.5)))
        s = np.linspace(0, L.length, n_seg + 1)
        types = [at(0.5 * (s[i] + s[i + 1])) for i in range(n_seg)]
        step = [t in ("barrier", "low", "edging", "mountable") for t, _ in types]
        # register only the stepped stretches (merged runs) as kerb lines
        runs, i = [], 0
        while i < n_seg:
            if step[i]:
                j = i
                while j + 1 < n_seg and step[j + 1]:
                    j += 1
                runs.append((s[i], s[j + 1]))
                i = j + 1
            else:
                i += 1
        if register:
            for s0, s1 in runs:
                if s1 - s0 > 0.05:
                    self.kerb_lines.append(shapely.ops.substring(L, s0, s1))
        if strip and top_width > 0:  # (a closed ring's one-sided buffer fills the whole inside: keep only the band)
            if L.is_closed:
                P = Polygon(L.coords).buffer(0)
                c = np.asarray(L.coords, float)
                d = c[1] - c[0]
                probe = (c[0] + c[1]) / 2 + side * np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-12) * 0.05
                band = P.difference(P.buffer(-top_width)) if P.contains(Point(probe)) else P.buffer(top_width).difference(P)
            else:
                band = L.buffer(side * top_width, single_sided=True).intersection(L.buffer(top_width + 0.005))
            self.surface(top_mat, band)
        pts = np.array([L.interpolate(v).coords[0] for v in s])
        tang = np.gradient(pts, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-12
        left = np.c_[-tang[:, 1], tang[:, 0]] * side  # towards the raised side
        z_low = self.z(pts - left * 0.3)
        z_top = self.z(pts + left * min(0.08, max(top_width, 0.04) * 0.5))
        for i in range(n_seg):
            t, fw = types[i]
            if not step[i]:
                continue
            if z_top[i] - z_low[i] < 0.015 and z_top[i + 1] - z_low[i + 1] < 0.015:
                continue
            p, q = pts[i], pts[i + 1]
            if t == "mountable":  # bevel: bottom edge moved out over the low side
                off = max(fw, 0.15)
                pb, qb = p - left[i] * off, q - left[i + 1] * off
                quad = [[*pb, z_low[i] - 0.005], [*qb, z_low[i + 1] - 0.005], [*q, z_top[i + 1]], [*p, z_top[i]]]
            else:
                quad = [[*p, z_low[i] - 0.03], [*q, z_low[i + 1] - 0.03], [*q, z_top[i + 1]], [*p, z_top[i]]]
            self.poly3(face_mat, self.W(quad))

    def kerb_around(self, poly, width=0.15, mat="kerb"):
        """Kerb around a raised island (median, roundabout centre): strip inside the outline, faces outside."""
        g = Polygon(poly) if not hasattr(poly, "geom_type") else poly
        ring = g.exterior
        coords = list(ring.coords) if not ring.is_ccw else list(ring.coords)[::-1]  # clockwise: inside is on the right
        self.surface(mat, g.difference(g.buffer(-width)))
        self.kerb(coords, side=-1, width=0.0, mat=mat, _strip=False)

    # --- markings -----------------------------------------------------------------------------------------
    def mark(self, poly_ab, mat="paint", lift=0.025):
        """A marking polygon 2.5 cm above the surface mesh under it, cut finer so it follows the mesh's folds
        (add markings after all surfaces) (markings must not overlap each other)."""
        g = Polygon(poly_ab) if not hasattr(poly_ab, "geom_type") else poly_ab
        g = g.intersection(self.extent)
        if hasattr(self, "_marked"):  # markings never overlap each other
            g = g.difference(self._marked)
            self._marked = unary_union([self._marked, g])
        else:
            self._marked = g
        if not g.is_empty:
            cell, self.cell = self.cell, 0.5
            self._drape(mat, g, lift, on_surface=True)
            self.cell = cell

    def line(self, line_ab, width=0.12, dash=None, gap=None, phase=0.0, mat="paint"):
        """Solid line, or dashed with dash/gap lengths; phase shifts the first dash along the line."""
        L = LineString(line_ab)
        if dash is None:
            self.mark(L.buffer(width / 2, cap_style="flat"), mat)
            return
        s = phase % (dash + gap) - (dash + gap)
        while s < L.length:
            s0, s1 = max(0.0, s), min(L.length, s + dash)
            if s1 - s0 > 0.05:
                seg = shapely.ops.substring(L, s0, s1)
                self.mark(seg.buffer(width / 2, cap_style="flat"), mat)
            s += dash + gap

    def zebra(self, start_ab, end_ab, length, stripe=0.5, gap=0.5, mat="paint"):
        """Zebra crossing: stripes along the traffic, from start to end across the road; each stripe `length` long."""
        p0, p1 = np.asarray(start_ab, float), np.asarray(end_ab, float)
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        n = np.array([-d[1], d[0]])
        s = 0.0
        while s + stripe <= np.linalg.norm(p1 - p0) + 1e-6:
            q0, q1 = p0 + d * s, p0 + d * (s + stripe)
            self.mark([q0 - n * length / 2, q1 - n * length / 2, q1 + n * length / 2, q0 + n * length / 2], mat)
            s += stripe + gap

    def squares(self, start_ab, end_ab, size=0.5, gap=0.5, mat="paint"):
        """Row of squares (cycle crossings)."""
        p0, p1 = np.asarray(start_ab, float), np.asarray(end_ab, float)
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        n = np.array([-d[1], d[0]])
        s = 0.0
        while s + size <= np.linalg.norm(p1 - p0) + 1e-6:
            q = p0 + d * (s + size / 2)
            h = size / 2
            self.mark([q - d * h - n * h, q + d * h - n * h, q + d * h + n * h, q - d * h + n * h], mat)
            s += size + gap

    def arrow(self, tip_ab, direction_ab, length=5.0, kind="straight", mat="paint"):
        """Lane arrow (straight, left, right, straight_left, straight_right) with its tip at `tip`."""
        t = np.asarray(tip_ab, float)
        d = np.asarray(direction_ab, float) / np.linalg.norm(direction_ab)
        n = np.array([-d[1], d[0]])  # left of travel
        P = lambda along, across: t + d * along + n * across
        head, shaft_w = min(1.5, length * 0.3), 0.15
        polys = []
        if kind in ("straight", "straight_left", "straight_right"):
            polys.append([P(-length, -shaft_w), P(-head, -shaft_w), P(-head, shaft_w), P(-length, shaft_w)])
            polys.append([P(0, 0), P(-head, -0.45), P(-head, 0.45)])
        for k, sgn in (("left", 1), ("right", -1)):
            if kind.endswith(k):
                base = -length * 0.55
                polys.append([P(base - 0.15, 0), P(base + 0.15, 0), P(base + 0.15, sgn * 1.0), P(base - 0.15, sgn * 1.0)])
                polys.append([P(base, sgn * 1.6), P(base - 0.5, sgn * 0.9), P(base + 0.5, sgn * 0.9)])
                if kind == k:  # turn only: the shaft stops at the turn
                    polys.append([P(-length, -shaft_w), P(base + 0.15, -shaft_w), P(base + 0.15, shaft_w), P(-length, shaft_w)])
        self.mark(unary_union([Polygon(p) for p in polys]), mat)

    # --- props ----------------------------------------------------------------------------------------------
    def _cyl(self, mat, ab, z0, z1, r, sides=8):
        c = self.W([*ab, 0])
        ang = np.linspace(0, 2 * np.pi, sides + 1)
        ring = np.c_[np.cos(ang) * r, np.sin(ang) * r]
        for i in range(sides):
            p, q = c[:2] + ring[i], c[:2] + ring[i + 1]
            self.poly3(mat, [[*p, z0], [*q, z0], [*q, z1], [*p, z1]])
        self.poly3(mat, [[*(c[:2] + ring[i]), z1] for i in range(sides)])

    def lamp(self, ab, height=9.0, arm=1.5, facing_ab=(0, -1), name=None):
        g = float(self.z(ab)[0])
        self._cyl("steel", ab, g - 0.2, g + height - 0.08, 0.09)  # the arm sits on top
        d = np.asarray(facing_ab, float) / np.linalg.norm(facing_ab)
        tip = np.asarray(ab, float) + d * arm
        self.box_ab("steel", min(ab[0], tip[0]) - 0.04, max(ab[0], tip[0]) + 0.04, min(ab[1], tip[1]) - 0.04, max(ab[1], tip[1]) + 0.04,
                    g + height - 0.08, g + height)
        self.box_ab("lamp", tip[0] - 0.3, tip[0] + 0.3, tip[1] - 0.15, tip[1] + 0.15, g + height - 0.2, g + height - 0.02)
        self.props.append({"type": "lamp_post", "ab": list(map(float, ab)), "height": height, "name": name})

    def sign(self, ab, kind, facing_ab, size=0.6, plate_z=2.2, name=None):
        """Sign on a pole. facing = the direction the face looks to (towards the traffic it is meant for)."""
        g = float(self.z(ab)[0])
        top = plate_z + size
        self._cyl("steel", ab, g - 0.2, g + top, 0.03, sides=6)
        d = np.asarray(facing_ab, float) / np.linalg.norm(facing_ab)
        n = np.array([d[1], -d[0]])  # along the plate, left to right seen from the front
        c = np.asarray(ab, float) + d * 0.05
        zc = g + plate_z + size / 2
        mat = f"sign_{kind}"
        if kind == "give_way":
            corners = [(-0.5, 0.5), (0.5, 0.5), (0.0, -0.5)]
        elif kind == "delineator":  # tall narrow plate
            corners = [(-0.2, -0.5), (0.2, -0.5), (0.2, 0.5), (-0.2, 0.5)]
        else:
            ang = np.linspace(0, 2 * np.pi, 17)[:-1]
            corners = list(zip(np.cos(ang) * 0.5, np.sin(ang) * 0.5))
        pts = [[*(c + n * x * size), zc + y * size] for x, y in corners]
        uvs = [[x + 0.5, y + 0.5] for x, y in corners]
        self.poly3(mat, self.W(np.array(pts)), uvs)
        back = [[*(c - d * 0.01 + n * x * size), zc + y * size] for x, y in corners[::-1]]
        self.poly3("steel", self.W(np.array(back)))
        self.props.append({"type": "sign", "kind": kind, "ab": list(map(float, ab)), "facing_ab": d.tolist(), "plate_z": plate_z,
                           "size": size, "name": name})

    def dome(self, ab, radius=0.42, height=0.6, mat="bollard_white", band="bollard"):
        """Concrete half-dome traffic block, white with a red band (seen on the separator)."""
        g = float(self.z(ab)[0])
        c = self.W([*ab, 0])[:2]
        sides = 16
        ang = np.linspace(0, 2 * np.pi, sides + 1)
        # smooth half-dome: rings of a squashed sphere (variant A: no stepped cylinders)
        th = np.r_[0.0, np.linspace(0.0, np.pi / 2, 8)]
        rings = [(radius, g - 0.05)] + [(radius * np.cos(t), g + height * np.sin(t)) for t in th[1:]]
        for k in range(len(rings) - 1):
            (r0, z0), (r1, z1) = rings[k], rings[k + 1]
            zm = 0.5 * (z0 + z1) - g
            m = band if 0.22 <= zm <= 0.34 else mat
            for i in range(sides):
                p0, p1 = c + r0 * np.array([np.cos(ang[i]), np.sin(ang[i])]), c + r0 * np.array([np.cos(ang[i + 1]), np.sin(ang[i + 1])])
                q0, q1 = c + r1 * np.array([np.cos(ang[i]), np.sin(ang[i])]), c + r1 * np.array([np.cos(ang[i + 1]), np.sin(ang[i + 1])])
                if r1 < 1e-3:
                    self.poly3(m, [[*p0, z0], [*p1, z0], [*q0, z1]])
                else:
                    self.poly3(m, [[*p0, z0], [*p1, z0], [*q1, z1], [*q0, z1]])
        self.props.append({"type": "traffic_dome", "ab": list(map(float, ab)), "height": height})

    def bollard(self, ab, height=0.9, mat="bollard"):
        g = float(self.z(ab)[0])
        self._cyl(mat, ab, g - 0.1, g + height, 0.07, sides=8)
        self.props.append({"type": "bollard", "ab": list(map(float, ab)), "height": height})
