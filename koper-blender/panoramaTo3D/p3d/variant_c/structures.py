"""Raised structures of a ground model (structures layer: steps, walls, retaining walls, plinths, raised beds) built as
clean solids instead of draped ground (vocabulary and parameters: p3d/variant_c/vocab.py STRUCTURE_KINDS).

    cuts = terrain_cuts(layer, frame)        world rings for p3d.area.Terrain(cuts=...): the lidar on and round them
                                             is not ground, the terrain there is filled from the low ground around
    plan = Plan(layer)                       footprints cut out of the surfaces, zones whose regions lie on a top
    build(G, plan, colours, means)           the solids (GroundC), after the surfaces are draped

Worn stone (vocab.py header "Wear"): every top edge of a stone solid is rounded (quarter circle of radius `round_m`
in three facets; step nosings `nosing_m`), so no solid has a razor-sharp arris; the textures carry the rest.
"""
from __future__ import annotations

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from .kitb import lin
from .vocab import STRUCTURE_DEFAULTS, STRUCTURE_KINDS, STRUCTURE_MATERIALS

ROUND_M = {"limestone": 0.02, "limestone_tread": 0.025, "rubble_stone": 0.03, "plaster": 0.012, "concrete": 0.008,
           "granite": 0.012}  # worn arris radius per material (walls, plinths, copings)
TH = np.radians([0.0, 45.0, 90.0])  # facets of the rounded arris: from the top (0) to the face (90)


class StructureError(ValueError):
    pass


def items(layer, built=False):
    """The layer's items; built=True: only those this generator builds (not 'built_by' another model, e.g. a building
    model's own steps: those only cut the terrain, so the ground under them lies flat at the street level)."""
    return [it for it in (layer or {}).get("items", []) if it.get("kind") in STRUCTURE_KINDS
            and not (built and it.get("built_by"))]


def _poly(it):
    g = shapely.make_valid(Polygon(it["outline"])).buffer(0)
    if g.geom_type != "Polygon":
        g = max(getattr(g, "geoms", [g]), key=lambda q: q.area)
    return orient(g, 1.0)


def footprint(it):
    """The plan the structure takes (frame a, b)."""
    k = it["kind"]
    if k in ("wall", "retaining_wall"):
        t = float(it.get("thickness_m", 0.3))
        return orient(LineString(it["line"]).buffer(t / 2, cap_style="flat", join_style="mitre", mitre_limit=3.0), 1.0)
    return _poly(it)


def inner_of(it):
    """A raised bed's fill: the outline less its wall, opened (no slivers or wall parts thinner than 10 cm: those are
    all wall), parts under 0.05 m2 dropped."""
    fp = footprint(it)
    wm = float(it.get("wall_m", STRUCTURE_DEFAULTS["wall_m"]))
    g = fp.buffer(-wm, join_style="mitre").buffer(-0.05, join_style="mitre").buffer(0.05, join_style="mitre")
    ps = [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area >= 0.05]
    return unary_union(ps) if ps else Polygon()


def validate(it):
    """Problems of one item as strings (tools.layercheck errors)."""
    out, k, i = [], it.get("kind"), it.get("id")
    if k not in STRUCTURE_KINDS:
        return [f"structure {i}: kind {k!r} is not one of {', '.join(STRUCTURE_KINDS)}"]
    m = it.get("material", "limestone")
    if m not in STRUCTURE_MATERIALS:
        out.append(f"structure {i}: material {m!r} is not one of {', '.join(STRUCTURE_MATERIALS)}")
    for c in ("cap", "top_material"):
        if it.get(c) and it[c] not in STRUCTURE_MATERIALS:
            out.append(f"structure {i}: {c} {it[c]!r} is not a structure material")
    geo = "line" if k in ("wall", "retaining_wall") else "outline"
    if len(it.get(geo) or []) < (2 if geo == "line" else 3):
        return out + [f"structure {i}: no {geo}"]
    if k == "steps":
        if "up_deg" not in it or not it.get("risers"):
            out.append(f"structure {i}: steps need up_deg and risers")
        rh = rise(it) / max(int(it.get("risers") or 1), 1)
        if not 0.05 <= rh <= 0.25:
            out.append(f"structure {i}: riser {rh:.3f} m (0.05-0.25)")
    else:
        h = float(it.get("height_m") or 0)
        if not 0.05 <= h <= 4.0:
            out.append(f"structure {i}: height_m {h} (0.05-4)")
    if k == "retaining_wall" and it.get("raised") not in ("left", "right"):
        out.append(f"structure {i}: retaining_wall needs raised left / right")
    if k in ("wall", "retaining_wall") and not 0.08 <= float(it.get("thickness_m", 0.3)) <= 2.0:
        out.append(f"structure {i}: thickness_m {it.get('thickness_m')} (0.08-2)")
    if k == "raised_bed" and footprint(it).buffer(-float(it.get("wall_m", STRUCTURE_DEFAULTS["wall_m"]))).is_empty:
        out.append(f"structure {i}: raised_bed narrower than two walls")
    if not it.get("evidence"):
        out.append(f"structure {i}: no evidence")
    return out


def rise(it):
    if it.get("rise_m"):
        return float(it["rise_m"])
    return float(it.get("riser_m", 0.15)) * int(it.get("risers") or 1)


def _w(frame, g):
    xy = np.asarray(g.exterior.coords)[:, :2]
    return frame.to_world(np.c_[xy, np.zeros(len(xy))])[:, :2]


def terrain_cuts(layer, frame, margin=None):
    """[(world ring, world ring of ground not to fill from, or None)] for p3d.area.Terrain(cuts=...): every footprint
    with a margin (lidar returns on the edges and tops round it); a retaining wall only towards its low side, and the
    ground on its raised side (3 m) is not used to fill the cut (it would ramp the low side up to the wall top)."""
    m = STRUCTURE_DEFAULTS["cut_margin_m"] if margin is None else margin
    out = []
    for it in items(layer):
        fp = footprint(it)
        if it["kind"] == "retaining_wall":
            L = LineString(it["line"])
            t = float(it.get("thickness_m", 0.3))
            sgn = 1 if it["raised"] == "left" else -1
            low = L.buffer(-sgn * (t / 2 + m), single_sided=True, cap_style="flat")
            high = L.buffer(sgn * (t / 2 + 3.0), single_sided=True, cap_style="flat").difference(fp)
            cut = unary_union([fp, low])
            out.append((_w(frame, cut if cut.geom_type == "Polygon" else cut.convex_hull),
                        _w(frame, high if high.geom_type == "Polygon" else high.convex_hull)))
        else:
            g = fp.buffer(m, join_style="mitre")
            out.append((_w(frame, g), None))
    return out


def model_cuts(mod):
    """terrain_cuts of a model file's structures layer (none: [])."""
    try:
        L = mod.layers()
    except Exception:  # noqa: BLE001  (vegetation and building models)
        return []
    st = L.get("structures") if isinstance(L, dict) else None
    return terrain_cuts(st, mod.FRAME) if st else []


class Plan:
    """What the structures take from the surfaces: `cut` (built solids: regions removed there), `zones` [(polygon,
    item)] whose regions are laid on a raised top (raised bed fill, plinth with top 'surfaces'), `faces` lines of
    retaining walls' raised faces (the drape takes each side's own level next to them, as at kerbs)."""

    def __init__(self, layer):
        self.items = items(layer, built=True)
        cut, self.zones, self.faces = [], [], []
        for it in self.items:
            fp = footprint(it)
            k = it["kind"]
            if k == "raised_bed":
                inner = inner_of(it)
                cut.append(fp.difference(inner))
                self.zones.append((inner, it))
            elif k == "plinth" and it.get("top") == "surfaces":
                self.zones.append((fp, it))
            else:
                cut.append(fp)
            if k == "retaining_wall":
                L = LineString(it["line"])
                t = float(it.get("thickness_m", 0.3))
                self.faces.append(L.offset_curve((1 if it["raised"] == "left" else -1) * t / 2))
        self.cut = unary_union(cut) if cut else Polygon()


# ------------------------------------------------------------------------------------------------- geometry
def _offset_ring(R, d):
    """Ring R (n, 2), solid on the left of each edge, every edge moved left by d[e]; vertices at the intersections
    of the moved edges (mitre, clamped at 3x)."""
    n = len(R)
    out = np.zeros_like(R)
    for i in range(n):
        p0, p1, p2 = R[i - 1], R[i], R[(i + 1) % n]
        t0 = (p1 - p0) / (np.linalg.norm(p1 - p0) + 1e-12)
        t1 = (p2 - p1) / (np.linalg.norm(p2 - p1) + 1e-12)
        n0, n1 = np.array([-t0[1], t0[0]]), np.array([-t1[1], t1[0]])
        a, b = p1 + n0 * d[i - 1], p1 + n1 * d[i]
        den = t0[0] * t1[1] - t0[1] * t1[0]
        if abs(den) < 1e-6:
            out[i] = 0.5 * (a + b)
            continue
        s = ((b - a)[0] * t1[1] - (b - a)[1] * t1[0]) / den
        q = a + t0 * s
        lim = 3 * max(d[i - 1], d[i]) + 1e-9
        out[i] = q if np.linalg.norm(q - p1) <= lim else p1 + (q - p1) / np.linalg.norm(q - p1) * lim
    return out


def _densify(R, step):
    out = []
    n = len(R)
    for i in range(n):
        p, q = R[i], R[(i + 1) % n]
        k = max(1, int(np.ceil(np.linalg.norm(q - p) / step)))
        out += [p + (q - p) * t for t in np.arange(k) / k]
    return np.asarray(out)


class Solid:
    """Faces of one structure, appended to the ground builder G (world coordinates via G.W)."""

    def __init__(self, G, colour_of, tile_of, it):
        self.G, self.colour_of, self.tile_of, self.it = G, colour_of, tile_of, it
        self.made = 0

    def _col(self, mat, z, zb):
        """Vertex colour: the item's daylight colour over the texture mean, a little darker at the foot."""
        c = self.colour_of(mat)
        ao = 0.78 + 0.22 * np.clip((np.asarray(z) - zb) / 0.35, 0, 1)
        return np.clip(c[None, :] * ao[:, None], 0, 1)

    def tri(self, mat, P_ab_z, uv, out_ab_z, zb):
        """One triangle (frame a, b, z), front towards out (frame direction a, b, z)."""
        G = self.G
        W = G.W(np.asarray(P_ab_z, float))
        o = G._wdir(np.asarray(out_ab_z, float)[:2])
        o = np.array([o[0], o[1], float(out_ab_z[2])])
        cols = self._col(mat, np.asarray(P_ab_z)[:, 2], zb)
        G._tri_out(mat, [list(p) for p in W], [list(u) for u in uv], [list(c) for c in cols], o)
        self.made += 1

    def quad(self, mat, P, uv, out, zb):
        self.tri(mat, [P[0], P[1], P[2]], [uv[0], uv[1], uv[2]], out, zb)
        self.tri(mat, [P[0], P[2], P[3]], [uv[0], uv[2], uv[3]], out, zb)

    def top(self, mat, poly, z, zb, deg=0.0):
        """Flat (or per-vertex z(a, b)) top face of a polygon (holes allowed); uv along deg."""
        tu, tv = self.tile_of(mat)
        t = np.radians(deg)
        d, nn = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
        for tr in shapely.constrained_delaunay_triangles(poly).geoms:
            q = np.asarray(tr.exterior.coords)[:3]
            zz = np.array([z(p) if callable(z) else z for p in q])
            self.tri(mat, np.c_[q, zz], np.c_[q @ d / tu, q @ nn / tv], (0, 0, 1), zb)

    def side(self, mat, p, q, z0p, z0q, z1p, z1q, s0, zb):
        """Vertical face along edge p -> q (solid on its left), from z0 up to z1 at each end; u along the edge from s0.
        Where the ground is above the top (a planter against higher ground) the face has no height there."""
        z0p, z0q = min(z0p, z1p), min(z0q, z1q)
        if max(z1p - z0p, z1q - z0q) < 1e-4:
            return
        tu, tv = self.tile_of(mat)
        t = q - p
        L = np.linalg.norm(t)
        out = (t[1] / (L + 1e-12), -t[0] / (L + 1e-12), 0.0)
        P = [[*p, z0p], [*q, z0q], [*q, z1q], [*p, z1p]]
        uv = [[s0 / tu, z0p / tv], [(s0 + L) / tu, z0q / tv], [(s0 + L) / tu, z1q / tv], [s0 / tu, z1p / tv]]
        self.quad(mat, P, uv, out, zb)

    def ring_solid(self, top_mat, side_mat, poly, ztop, zbot, r_edge=None, bottom=None, skip=None, top_face=True,
                   deg=0.0, z_top_fn=None):
        """A prism of polygon `poly` (holes allowed: their faces look into the hole) with worn rounded top edges.
        ztop: flat top z (or z_top_fn(a, b) per vertex), zbot(a, b): the ground under each vertex. r_edge(ring, e):
        rounding radius of edge e of ring (default the material's), bottom(ring, e): bottom z of that edge's face (or
        None: the ground), skip(ring, e): no face on that edge (a neighbouring solid covers it)."""
        rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(h.coords)[:-1] for h in poly.interiors]
        others = getattr(self, "others", None)
        if others is not None and not others.is_empty:  # faces against a neighbouring structure are not built
            near = others.buffer(0.01)
            inner = skip
            skip = lambda ri, e, inner=inner: (bool(inner(ri, e)) if inner else False) or near.contains(
                shapely.Point(0.5 * (rings[ri][e] + rings[ri][(e + 1) % len(rings[ri])])))
        zt = (lambda p: z_top_fn(p)) if z_top_fn else (lambda p: ztop)
        zb_all = min(zbot(R[i]) for R in rings for i in range(len(R)))
        insets = []
        for ri, R in enumerate(rings):
            n = len(R)
            r = np.array([(r_edge(ri, e) if r_edge else ROUND_M.get(self.it.get("material", "limestone"), 0.02)) for e in range(n)])
            if skip:
                r = np.where([skip(ri, e) for e in range(n)], 0.0, r)
            lv = [_offset_ring(R, r * (1 - np.sin(th))) for th in TH]  # level k: inset by r(1 - sin th)
            insets.append(lv[0])
            s = 0.0
            for e in range(n):
                p, q = R[e], R[(e + 1) % n]
                L = float(np.linalg.norm(q - p))
                if skip and skip(ri, e):
                    s += L
                    continue
                zp, zq = zt(p), zt(q)
                if r[e] > 0:  # the rounded arris: three facets from the top to the face
                    t = (q - p) / (L + 1e-12)
                    out_h = np.array([t[1], -t[0]])
                    for k in range(len(TH) - 1):
                        dz0, dz1 = r[e] * (1 - np.cos(TH[k])), r[e] * (1 - np.cos(TH[k + 1]))
                        a0, b0 = lv[k][e], lv[k][(e + 1) % n]
                        a1, b1 = lv[k + 1][e], lv[k + 1][(e + 1) % n]
                        P = [[*a0, zp - dz0], [*b0, zq - dz0], [*b1, zq - dz1], [*a1, zp - dz1]]
                        mid = 0.5 * (TH[k] + TH[k + 1])
                        tu, tv = self.tile_of(top_mat)
                        uv = [[s / tu, k * 0.01], [(s + L) / tu, k * 0.01], [(s + L) / tu, (k + 1) * 0.01], [s / tu, (k + 1) * 0.01]]
                        self.quad(top_mat, P, uv, (np.sin(mid) * out_h[0], np.sin(mid) * out_h[1], np.cos(mid)), zb_all)
                b = bottom(ri, e) if bottom else None
                if callable(b):
                    z0p, z0q = b(p), b(q)
                else:
                    z0p, z0q = (b, b) if b is not None else (zbot(p) - 0.05, zbot(q) - 0.05)
                self.side(side_mat, p, q, z0p, z0q, zp - r[e], zq - r[e], s, zb_all)
                s += L
        if top_face:
            tp = Polygon(insets[0], [h for h in insets[1:]])
            if not tp.is_valid:
                tp = shapely.make_valid(tp)
            pts = np.vstack(insets)
            src = np.vstack(rings)

            def zf(p):
                j = int(np.argmin(np.hypot(*(pts - p).T)))
                return zt(src[j])
            for g in getattr(tp, "geoms", [tp]):
                if g.geom_type == "Polygon" and g.area > 1e-5:
                    self.top(top_mat, g, zf, zb_all, deg)


def low_ground(G, poly, step=0.25):
    """Lowest terrain along a polygon's outline (the street level the structure stands on)."""
    R = _densify(np.asarray(poly.exterior.coords)[:-1], step)
    return float(np.min(G.z(R)))


def zone_top(G, it, poly=None):
    """The z of the regions laid on a structure's top (raised bed fill, plinth top)."""
    fp = footprint(it)
    z = low_ground(G, fp) + float(it["height_m"])
    if it["kind"] == "raised_bed":
        z -= float(it.get("fill_drop_m", STRUCTURE_DEFAULTS["fill_drop_m"]))
    return z


def build(G, plan, colour_of, tile_of, report=None):
    """All structures of the plan as solids. colour_of(material key, item) -> linear vertex colour factor (3,);
    tile_of(material key) -> (tu, tv) m. Returns triangles made."""
    rep = report if report is not None else {}
    made = 0
    zground = lambda p: float(G.z(np.atleast_2d(p))[0])
    taken = Polygon()
    eff = {}
    for it in plan.items:  # where footprints overlap (walls meeting at an angle), the earlier item keeps the overlap
        g = footprint(it)
        if not taken.is_empty and g.intersection(taken).area > 1e-5:
            q = g.difference(taken)
            q = max(getattr(q, "geoms", [q]), key=lambda x: x.area) if not q.is_empty else g
            g = orient(q, 1.0) if q.geom_type == "Polygon" else g
        eff[it["id"]] = g
        taken = unary_union([taken, footprint(it)])
    for it in plan.items:
        k = it["kind"]
        mat_key = lambda m: STRUCTURE_MATERIALS[m]["mat"]
        material = it.get("material", "limestone")
        side_mat = mat_key(material)
        S = Solid(G, lambda key, it=it: colour_of(key, it), tile_of, it)
        G.tag = ("steps" if k == "steps" else "structure", "layer", "structure_ids", it["id"])
        fp = eff[it["id"]]
        S.others = unary_union([eff[o["id"]] for o in plan.items if o is not it and eff[o["id"]].distance(fp) < 0.05])
        base = low_ground(G, fp)
        if k == "steps":
            n = int(it["risers"])
            rh = rise(it) / n
            nose = float(it.get("nosing_m", STRUCTURE_DEFAULTS["nosing_m"]))
            tread_mat = mat_key(it.get("top_material") or ("limestone_tread" if material == "limestone" else material))
            t = np.radians(float(it["up_deg"]))
            u = np.array([np.cos(t), np.sin(t)])
            R = np.asarray(fp.exterior.coords)[:-1]
            s = R @ u
            s0, s1 = float(s.min()), float(s.max())
            edges = np.linspace(s0, s1, n + 1)
            for j in range(n):
                band = Polygon([u * edges[j] + np.array([-u[1], u[0]]) * 1e4 * sg for sg in (-1, 1)] +
                               [u * edges[j + 1] + np.array([-u[1], u[0]]) * 1e4 * sg for sg in (1, -1)])
                g = fp.intersection(band)
                for piece in getattr(g, "geoms", [g]):
                    if piece.geom_type != "Polygon" or piece.area < 1e-4:
                        continue
                    piece = orient(piece, 1.0)
                    PR = np.asarray(piece.exterior.coords)[:-1]
                    ps = PR @ u
                    ztop = base + (j + 1) * rh

                    def kind_of(ri, e, PR=PR, ps=ps, j=j):
                        a_, b_ = ps[e], ps[(e + 1) % len(PR)]
                        if abs(a_ - edges[j]) < 1e-3 and abs(b_ - edges[j]) < 1e-3:
                            return "front"
                        if abs(a_ - edges[j + 1]) < 1e-3 and abs(b_ - edges[j + 1]) < 1e-3:
                            return "back"
                        return "side"
                    last = j == n - 1
                    S.ring_solid(tread_mat, side_mat, piece, ztop, zground,
                                 r_edge=lambda ri, e: nose if kind_of(ri, e) == "front" else nose * 0.6,
                                 bottom=lambda ri, e, j=j: (base + j * rh) if (kind_of(ri, e) == "front" and j > 0) else None,
                                 skip=lambda ri, e, last=last: kind_of(ri, e) == "back" and not last,
                                 deg=float(it["up_deg"]) + 90.0)
        elif k in ("wall", "retaining_wall"):
            h = float(it["height_m"])
            cap = it.get("cap")
            cap_m = STRUCTURE_DEFAULTS["cap_m"] if cap else 0.0
            # top follows the ground along the wall (sloping streets), from the low side
            Lw = LineString(it["line"])

            def ztop_fn(p, Lw=Lw, h=h):
                f = Lw.interpolate(Lw.project(shapely.Point(p)))
                return float(np.min(G.z(np.array([[f.x, f.y]]) + np.array([[0, 0], [0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]])))) + h
            fp2 = orient(Polygon(_densify(np.asarray(fp.simplify(0.002).exterior.coords)[:-1], 1.0)), 1.0)
            if cap:
                S.ring_solid(side_mat, side_mat, fp2, None, zground, r_edge=lambda ri, e: 0.0, top_face=False,
                             z_top_fn=lambda p: ztop_fn(p) - cap_m)
                cm = mat_key(cap)
                S.ring_solid(cm, cm, fp2, None, zground, r_edge=lambda ri, e: ROUND_M.get(cap, 0.02),
                             bottom=lambda ri, e: (lambda p: ztop_fn(p) - cap_m), z_top_fn=ztop_fn)
            else:
                S.ring_solid(side_mat, side_mat, fp2, None, zground, z_top_fn=ztop_fn)
        elif k == "plinth":
            h = float(it["height_m"])
            if it.get("top") == "surfaces":
                S.ring_solid(side_mat, side_mat, fp, base + h, zground, r_edge=lambda ri, e: 0.0, top_face=False)
            else:
                tm = mat_key(it.get("top_material") or material)
                S.ring_solid(tm, side_mat, fp, base + h, zground)
        elif k == "raised_bed":
            h = float(it["height_m"])
            inner = inner_of(it)
            ring = fp.difference(inner)
            fill = base + h - float(it.get("fill_drop_m", STRUCTURE_DEFAULTS["fill_drop_m"]))
            cap = it.get("cap")
            for g in getattr(ring, "geoms", [ring]):
                if g.geom_type != "Polygon" or g.area < 1e-3:
                    continue
                g = orient(g, 1.0)
                tm = mat_key(cap) if cap else side_mat
                S.ring_solid(tm, side_mat, g, base + h, zground,
                             bottom=lambda ri, e: (fill - 0.03) if ri > 0 else None)
        made += S.made
        rep.setdefault("structures", {})[it["id"]] = {"kind": k, "triangles": S.made, "base_z": round(base, 2)}
    G.tag = None
    return made
