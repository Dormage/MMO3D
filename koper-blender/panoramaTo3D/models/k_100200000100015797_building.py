"""Reconstructed town house on the sloping Koper street, built from survey only.

There are no target panoramas in the handoff. Walls and floor levels are placed
on the cadastral/LiDAR lines; the five roof planes, the broad street-side
cross-gable, chimney top and roof lights come from the LiDAR surface fitted
against the registered orthophoto. The roof slope system is a main north/south
gable hipped at the low-a end and cut by the party skew at the high-a end.
All facade finish, inferred windows, joinery and small detail follow the
documented LiDAR + orthophoto route.
"""

import numpy as np
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon
from shapely.ops import unary_union

from models.b100200000100014667 import roof_tiles
from p3d import architecture, textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

ID = "100200000100015797"
KIND = "building"
JOB = "captures/k_100200000100015797_building"
FRAME = Frame([-3.48, 8.23], [0.916358268451052, -0.40035924348188834])

# A (17.133,4.246), B (17.209,0), C (0,0), D (0.150,8.086), E (16.580,11.472)
RING = [(17.133, 4.246), (17.209, 0.0), (0.0, 0.0), (0.150, 8.086), (16.580, 11.472)]
A, B, C, D, E = RING

GROUND = 8.70
WALL_BOTTOM = GROUND - 0.30
PANEL_TOP = 18.60
FACADE_LEVELS = [10.70, 14.30, 17.40]
FACADE_STATUS = {"N": "unseen", "W": "unseen", "S": "unseen", "E": "unseen", "P": "party"}
FACADE_REFERENCE = {
    "source": "100200000100015698 west row, Titov trg: same three-storey pre-1900 masonry type",
    "width": 0.85,
    "height": 1.32,
    "pitch": 2.95,
}

INFERRED = [
    "No target panorama exists in the handoff. Every facade is therefore treated as unseen; "
    "window rhythm, bay widths, sills, reveals and the two-pane joinery use the registered "
    "three-storey masonry reference 100200000100015698. The reference is a type match, not a photo of this house.",
    "Finish and colour are inferred: lime plaster with a weathered base and stone sills/heads. "
    "The cadastre says the structure is stone (kamen); exposed stone and the exact render colour are unverified.",
    "Ground floor level is undetermined by the survey. The lowest adjacent ground and the cadastral roof "
    "elevation were used together with the measured string-course band at about 14.3 m to choose the floor levels.",
    "The LiDAR roof fit gives a hipped low-a end, an east skew gable at the party wall, a broad cross-gable on the "
    "street side and a ridge about 20.6 m. Tile module, ridge/hip cap profiles, eave returns and the chimney construction "
    "are inferred. The four roof-light positions are read from the orthophoto; their low glazed curbs, painted frames "
    "and the precise mullion detail are inferred.",
    "The party wall with 100200000100015805 is left blank; its visible gable above the neighbour is inferred to be "
    "plain masonry. Interior floors, stairs and rooms are outside the survey-only building model.",
]

MATERIAL_TAGS = {
    "plaster": dict(key="plaster.painted", component="facade", evidence="inferred"),
    "base": dict(key="plaster.lime", component="plinth", condition="weathered", evidence="inferred"),
    "stone": dict(key="stone.limestone", component="surround", finish="cut", evidence="inferred"),
    "frame": dict(key="wood.painted", component="window_frame", evidence="inferred"),
    "tile": dict(key="roof.clay_tile", component="roof", finish="terracotta", evidence="observed"),
    "tile_hip": dict(key="roof.clay_tile", component="roof", finish="terracotta", evidence="observed"),
    "skylight": dict(key="glass.window", component="roof_light", finish="dark", evidence="inferred"),
}

SHOTS = [
    dict(name="north_front", eye=(8.5, -14.0, 15.2), target=(8.5, 3.5, 15.0), fov_deg=52),
    dict(name="west_oblique", eye=(-9.0, -7.0, 17.0), target=(7.5, 4.5, 15.0), fov_deg=58),
    dict(name="east_party", eye=(26.5, 4.0, 17.0), target=(14.5, 6.0, 15.5), fov_deg=58),
    dict(name="aerial", eye=(8.5, -7.0, 30.0), target=(8.5, 5.0, 15.5), fov_deg=50),
]

# Roof planes fitted to LiDAR (z = ca*a + cb*b + c).  Keeping these as data
# means the wall-head profiles and the clipped roof facets use one surface.
PLANES = {
    "N": (-0.0170, 0.3144, 19.1253),
    "S": (0.0460, -0.2985, 21.5378),
    "W": (0.3530, 0.0070, 18.8446),
    "XW": (0.2960, 0.0159, 17.9422),
    "XE": (-0.3570, -0.0400, 23.7676),
}


def plane(name, a, b):
    ca, cb, c = PLANES[name]
    return ca * a + cb * b + c


def ridge_b(a):
    """Plan line of the main N/S ridge."""
    # N and S intersect where 19.1253 - 0.017a + 0.3144b = 21.5378 + 0.046a - 0.2985b.
    return (2.4125 + 0.0630 * a) / 0.6129


def roof_z(a, b):
    """Final roof height: base hipped roof, with the cross-gable where it rises above it."""
    base = min(plane("N", a, b), plane("S", a, b), plane("W", a, b))
    if b <= ridge_b(a) + 1e-9:
        cross = min(plane("XW", a, b), plane("XE", a, b))
        if cross > base + 1e-9:
            return cross
    return base


def _clip_halfplane(poly, f, R=1000.0):
    """Clip a convex polygon to f(a,b) >= 0 with Sutherland-Hodgman."""
    pts = list(poly.exterior.coords)[:-1] if isinstance(poly, Polygon) else list(poly)
    out = []
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        fp, fq = f(*p), f(*q)
        if fp >= 0:
            out.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    if len(out) < 3:
        return Polygon()
    return Polygon(out)


def _hp(f):
    """A large half-plane f(a,b)>=0, used through shapely intersections."""
    return _clip_halfplane(Polygon([(-1000, -1000), (1000, -1000), (1000, 1000), (-1000, 1000)]), f)


def _parts(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    if geom.geom_type in ("MultiPolygon", "GeometryCollection"):
        out = []
        for g in geom.geoms:
            out.extend(_parts(g))
        return out
    return []


def _roof_facets():
    """Clip the five fitted planes into non-overlapping roof facets."""
    foot = Polygon(RING)
    n = foot.intersection(_hp(lambda a, b: plane("S", a, b) - plane("N", a, b)))
    n = n.intersection(_hp(lambda a, b: plane("W", a, b) - plane("N", a, b)))
    s = foot.intersection(_hp(lambda a, b: plane("N", a, b) - plane("S", a, b)))
    s = s.intersection(_hp(lambda a, b: plane("W", a, b) - plane("S", a, b)))
    w = foot.intersection(_hp(lambda a, b: plane("N", a, b) - plane("W", a, b)))
    w = w.intersection(_hp(lambda a, b: plane("S", a, b) - plane("W", a, b)))

    cross_w = foot.intersection(_hp(lambda a, b: ridge_b(a) - b))
    cross_w = cross_w.intersection(_hp(lambda a, b: plane("XE", a, b) - plane("XW", a, b)))
    cross_w = cross_w.intersection(_hp(lambda a, b: plane("XW", a, b) - plane("N", a, b)))
    cross_e = foot.intersection(_hp(lambda a, b: ridge_b(a) - b))
    cross_e = cross_e.intersection(_hp(lambda a, b: plane("XW", a, b) - plane("XE", a, b)))
    cross_e = cross_e.intersection(_hp(lambda a, b: plane("XE", a, b) - plane("N", a, b)))
    cross = unary_union([cross_w, cross_e])

    for base in (n, s, w):
        base = base.difference(cross)
    facets = [
        (n.difference(cross), "N", "tile"),
        (s.difference(cross), "S", "tile"),
        (w.difference(cross), "W", "tile_hip"),
        (cross_w, "XW", "tile_hip"),
        (cross_e, "XE", "tile_hip"),
    ]
    return facets


def _roof_line(eq):
    """Endpoints of a plan line A*a+B*b=C clipped to the building footprint."""
    A_, B_, C_ = eq
    if abs(B_) > abs(A_):
        p0 = (0.0, C_ / B_)
        p1 = (18.0, (C_ - A_ * 18.0) / B_)
    else:
        p0 = (C_ / A_, 0.0)
        p1 = ((C_ - B_ * 14.0) / A_, 14.0)
    inter = Polygon(RING).intersection(LineString([p0, p1]))
    if inter.is_empty:
        return []
    if inter.geom_type == "LineString":
        return [inter.coords[0], inter.coords[-1]]
    if inter.geom_type == "MultiLineString":
        longest = max(inter.geoms, key=lambda g: g.length)
        return [longest.coords[0], longest.coords[-1]]
    return []


def _line_intersection(eq1, eq2):
    A1, B1, C1 = eq1
    A2, B2, C2 = eq2
    M = np.array([[A1, B1], [A2, B2]], float)
    if abs(np.linalg.det(M)) < 1e-9:
        return None
    a, b = np.linalg.solve(M, np.array([C1, C2], float))
    return float(a), float(b)


def _ridge_segments():
    """Main ridge, west hips and the street cross-gable ridge, in world coordinates."""
    # Plan equations A*a + B*b = C for the roof seams.
    N, S, W = PLANES["N"], PLANES["S"], PLANES["W"]
    XW, XE = PLANES["XW"], PLANES["XE"]
    main_eq = (N[0] - S[0], N[1] - S[1], S[2] - N[2])
    wn_eq = (W[0] - N[0], W[1] - N[1], N[2] - W[2])
    ws_eq = (W[0] - S[0], W[1] - S[1], S[2] - W[2])
    cross_eq = (XW[0] - XE[0], XW[1] - XE[1], XE[2] - XW[2])
    main = _roof_line(main_eq)
    if len(main) < 2:
        return []
    east = max(main, key=lambda p: p[0])
    hip = _line_intersection(main_eq, wn_eq)
    if hip is None:
        return []
    # hip lines W/N and W/S: the outer, eave-side endpoint
    wn = _roof_line(wn_eq)
    ws = _roof_line(ws_eq)
    wn_out = min(wn, key=lambda p: p[1]) if wn else (0.759, 0.0)
    ws_out = max(ws, key=lambda p: p[1]) if ws else (0.625, 8.186)
    # street cross-gable ridge: from the N wall to its junction with the main ridge
    cross = _roof_line(cross_eq)
    cross_n = min(cross, key=lambda p: p[1]) if cross else (8.921, 0.0)
    cross_junction = _line_intersection(main_eq, cross_eq)
    if cross_junction is None:
        return []
    segs = [
        ("main", hip, (east[0], east[1])),
        ("hip_wn", hip, (wn_out[0], wn_out[1])),
        ("hip_ws", hip, (ws_out[0], ws_out[1])),
        ("cross", cross_junction, (cross_n[0], cross_n[1])),
    ]
    return segs


def materials(B):
    standard_materials(B, {"plaster": (213, 202, 184)}, floor_pitch=3.6)
    for name, rgb, seed in (
        ("base", (158, 146, 124), 41),
        ("stone", (194, 183, 163), 42),
    ):
        B.material(name, rgb, texture=tx.grain(rgb, low=0.046, fine=0.042, seed=seed), tile=(2, 2))
    B.material("frame", (73, 63, 52), rough=0.62)
    tile = (183, 136, 131)
    coppi = roof_tiles(tile)
    B.material("tile", tile, texture=coppi, tile=(1.0, 1.0), sem=("roof", "base", "concrete"))
    hip = coppi.rotate(90)
    hip.info["height"] = np.rot90(coppi.info["height"]).copy()
    B.material("tile_hip", tile, texture=hip, tile=(1.0, 1.0), sem=("roof", "base", "concrete"))
    B.material("skylight", (55, 68, 82), rough=0.16, metal=0.30, sem=("glass", "object", "glass"))


def wall_top(w, left, right, s_values):
    """Close the wall above PANEL_TOP with the surveyed roof line.

    Built as one quad per head segment: this keeps the polygon winding common
    and avoids an n-gon whose first three corners all lie on the horizontal
    panel head (which would make the first normal zero).
    """
    L = w.length
    pts = []
    for s in s_values:
        t = s / L
        a = left[0] + t * (right[0] - left[0])
        b = left[1] + t * (right[1] - left[1])
        z = roof_z(a, b)
        if z < PANEL_TOP - 0.02:
            raise ValueError(f"wall {w.name}: roof {z:.3f} below panel top at s={s:.3f}")
        pts.append((s, z))
    for (s0, z0), (s1, z1) in zip(pts, pts[1:]):
        w.b.poly3_out("plaster",
                      [w.pt(s0, PANEL_TOP), w.pt(s1, PANEL_TOP), w.pt(s1, z1), w.pt(s0, z0)],
                      w.n)


def build():
    b = Builder(FRAME)
    materials(b)

    walls = {
        "N": (Wall(b, B, C, "N", mat="plaster"), B, C),
        "W": (Wall(b, C, D, "W", mat="plaster"), C, D),
        "S": (Wall(b, D, E, "S", mat="plaster"), D, E),
        "E": (Wall(b, A, B, "E", mat="plaster"), A, B),
        "P": (Wall(b, E, A, "P", mat="plaster"), E, A),
    }
    for name, (w, left, right) in walls.items():
        w.check_outward((8.0, 5.0))
        w.panel("plaster", 0, w.length, WALL_BOTTOM, PANEL_TOP)

    # Inferred stone base and the measured frieze/string-course band at about
    # 14.3 m.  The bands stop at the party wall and step 5 mm at the corners so
    # their horizontal ledges do not land in coplanar pairs.
    for name in ("N", "W", "S", "E"):
        w = walls[name][0]
        dz = 0.005 if name in ("W", "E") else 0.0
        w.box("base", 0.0, w.length, WALL_BOTTOM, 10.50 + dz, -0.055, 0.0, faces="fLRtu")
        w.box("stone", 0.0, w.length, 14.22 + dz, 14.40 + dz, -0.055, 0.0, faces="fLRtu")

    # Wall-head closures.  These follow the fitted roofs, including the broad
    # street gable and the skew gable ends.
    w, left, right = walls["N"]
    # this run is s=0 at B (a=17.209) and s=L at C (a=0)
    n_s = [left[0] - a for a in (17.209, 13.65, 8.921, 3.78, 0.759, 0.0)]
    wall_top(w, left, right, sorted(n_s))
    w, left, right = walls["W"]
    wall_top(w, left, right, [0.0, w.length])
    w, left, right = walls["S"]
    wall_top(w, left, right, [0.0, w.length])
    w, left, right = walls["E"]
    wall_top(w, left, right, [0.0, w.length])
    w, left, right = walls["P"]
    # party-edge crossing of the main ridge
    a0, b0 = left
    a1, b1 = right
    num = b0 - (2.4125 + 0.0630 * a0) / 0.6129
    den = (b1 - b0) - 0.0630 * (a1 - a0) / 0.6129
    tr = -num / den
    wall_top(w, left, right, sorted({0.0, tr * w.length, w.length}))

    for geom, plane_name, mat in _roof_facets():
        for part in _parts(geom):
            if part.interiors:
                raise RuntimeError(f"roof facet {plane_name} has a hole")
            coords = list(part.exterior.coords)[:-1]
            zs = [plane(plane_name, a, b) for a, b in coords]
            b.flat(mat, coords, zs, up=True)

    # Ridge and hip caps; all roof heads meet on the fitted planes.
    for name, (a0, b0), (a1, b1) in _ridge_segments():
        architecture.ridge(b, "tile", (a0, b0, roof_z(a0, b0)), (a1, b1, roof_z(a1, b1)),
                           radius=0.070 if name == "main" else 0.056)

    # Measured chimney above the cross-gable: cluster a 7.07..8.14, b 1.14..2.28,
    # top 21.77.  The stack is sunk below the fitted roof; construction is inferred.
    b.box_ab("plaster", 7.07, 8.00, 1.25, 2.18, 20.00, 21.54)
    b.box_ab("stone", 6.99, 8.08, 1.17, 2.26, 21.54, 21.73)

    # Orthophoto roof-light patches, converted to the building frame.  They are
    # observed positions but their glazing is inferred; six are not claimed
    # because the eave-side grey patches could also be flashing or vents.
    for aa, bb, wa, wb in ((11.91, 0.76, 0.78, 0.80), (14.48, 0.99, 0.95, 0.90),
                           (11.65, 9.57, 0.80, 0.82), (14.11, 10.17, 0.86, 0.90)):
        # A low glazed curb: the glass is flush with the painted frame ring, and
        # the ring returns to the roof surface.  That keeps the assembly attached
        # rather than floating a few centimetres over the tiles.
        outer = [(aa - wa / 2 - 0.07, bb - wb / 2 - 0.07), (aa + wa / 2 + 0.07, bb - wb / 2 - 0.07),
                 (aa + wa / 2 + 0.07, bb + wb / 2 + 0.07), (aa - wa / 2 - 0.07, bb + wb / 2 + 0.07)]
        inner = [(aa - wa / 2, bb - wb / 2), (aa + wa / 2, bb - wb / 2),
                 (aa + wa / 2, bb + wb / 2), (aa - wa / 2, bb + wb / 2)]
        lift = 0.050
        outer_top_z = [roof_z(x, y) + lift for x, y in outer]
        inner_top_z = [roof_z(x, y) + lift for x, y in inner]
        for i in range(4):
            j = (i + 1) % 4
            b.flat("frame", [outer[i], outer[j], inner[j], inner[i]],
                   [outer_top_z[i], outer_top_z[j], inner_top_z[j], inner_top_z[i]], up=True)
        b.flat("skylight", inner, inner_top_z, up=True)
        center = b.W([aa, bb, roof_z(aa, bb) + lift])
        for i in range(4):
            j = (i + 1) % 4
            low_i = b.W([outer[i][0], outer[i][1], roof_z(*outer[i])])
            low_j = b.W([outer[j][0], outer[j][1], roof_z(*outer[j])])
            top_i = b.W([outer[i][0], outer[i][1], outer_top_z[i]])
            top_j = b.W([outer[j][0], outer[j][1], outer_top_z[j]])
            edge_mid = (low_i + low_j) / 2.0
            out = edge_mid - center
            out[2] = 0.0
            b.poly3_out("frame", [low_i, low_j, top_j, top_i], out)

    return b
