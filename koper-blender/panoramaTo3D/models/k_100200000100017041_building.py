"""Koper 100200000100017041. Lidar roof slopes and steps, ortho plant footprint,
south stair and windows from street imagery. North hip and 7.5 m projecting wing measured from lidar. The upper floor
continues over recessed open parking, separate from the western utility building.
West stair and east service openings documented by 2014/2024 panoramas.
INFERRED parking depth, glazing
modules, stair depth, roof junctions and passage behind the landing.
Survey notes: long east wall runs NNE (4.32 E, 29.77 N in building axes
a and -b), perpendicular to SE entry. West wall follows +b toward SSW,
about 9 degrees skew to east. Lower transverse wing runs along a. No curves.
"""

import numpy as np
from p3d import architecture, textures as tx
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials

ID = "100200000100017041"
KIND = "building"
JOB = "captures/k_100200000100017041_building"
FRAME = Frame([-5.26, 19.92], [15.22, -4.01])
MATERIAL_TAGS = {
    "base": dict(key="concrete", component="plinth"),
    "tile": dict(key="roof.clay_tile", component="roof", finish="terracotta"),
    "roof": dict(key="roof.membrane", component="flat_roof"),
    "copper": dict(key="metal.copper", component="flashing"),
    "drain": dict(key="metal.painted", component="drainpipe"),
    "ochre": dict(key="plaster.painted", component="facade", variant="ochre"),
    "trim": dict(key="plaster.painted", component="trim"),
    "band": dict(key="plaster.painted", component="band"),
    "service": dict(key="metal.painted", component="service_door"),
}
INFERRED = [
    "Parking recess depth and clearance, west stair details and obscured south return openings",
    "East curtain wall divisions and entrance extent",
    "Stair depth and upper passage",
    "Roof intersections, coping, service pipes and plant details",
]
A = (3.5, 28.44)
C = (14.5, 30.255)
SHEETS = {"SE": {"left": A, "right": C, "z0": 12, "z1": 25}}
SWATCHES = {
    "tile": [("ROOF", 8, 12, 8, 14), ("ROOF", 1, 5, 25, 29)],
    "plaster": [("SE", 5.5, 6.8, 15.4, 16.9), ("SE", 8.4, 10.6, 15.2, 16.3)],
    "glass": [("SE", 5.2, 5.9, 17.4, 18.3), ("SE", 9.6, 10.5, 17.4, 18.3)],
    "roof": [("ROOF", 9, 12, 25, 28), ("ROOF", 15, 16, 12, 16)],
}
SHOTS = []
G = 12.8 - 0.3

# Local a runs east along the cadastral line, b points south. The measured
# upper wall is set back about 1 m from the eave. The parking recess below
# is visible in Voe6YCtMeVq7COrCBSt0rw and y099csqgFd5KJ3zULHjDrw.
NW = (-0.29, -7.34)
NE = (15.52, -7.79)
SW = (0, 0)
SE = (15.74, 0)
RECESS = 3.8  # estimate from parked cars, end walls and painted stalls
SOFFIT = 15.53
FLOOR_EXTENSIONS = {
    0: [(0, 0.02), (-0.137, NW[1] + RECESS), (15.634, NE[1] + RECESS), (15.74, 0.02)],
    1: [(0, 0.02), NW, NE, (15.74, 0.02)],
}


def north_wing(B):
    B.material(
        "ochre",
        (223, 167, 107),
        texture=tx.grain((223, 167, 107), low=0.018, seed=41),
        tile=(4, 4),
    )
    B.material("band", (231, 199, 161))
    B.material("drain", (71, 49, 42), metal=0.42)
    B.material("copper", (137, 64, 46), rough=0.52)
    B.material("service", (53, 66, 74), rough=0.56)
    B.material(
        "base",
        (172, 161, 146),
        texture=tx.grain((172, 161, 146), low=0.032, seed=52),
        tile=(2, 2),
    )
    west = Wall(B, NW, SW, "NW stair")
    east = Wall(B, SE, NE, "NE service")
    north = Wall(B, NE, NW, "North parking")
    west.window(3.43, 4.46, 15.25, 17.36, "service", panes=1)
    B.openings[-1]["kind"] = "door"
    for w in (west, north, east):
        w.panel("ochre", 0, w.length, SOFFIT, 21.98)
        for z in np.arange(15.91, 21.31, 0.45):
            w.panel("band", 0, w.length, z, z + 0.034, -0.009)
        w.box("trim", 0, w.length, 21.31, 21.61, -0.12, 0, faces="fLRu")
        w.box("trim", 0, w.length, 21.61, 21.78, -0.29, 0, faces="fLRtu")
    # Recessed ground wall, two end supports and exposed underside.
    north.rect("plaster", 0.30, north.length - 0.30, G, SOFFIT, RECESS)
    north.rect("base", 0.30, north.length - 0.30, G, 13.63, RECESS - 0.015)
    north.hquad("trim", 0.30, north.length - 0.30, 0, RECESS, SOFFIT, face=-1)
    for s, side in [(0, 1), (north.length, -1)]:
        lip = s + side * 0.30
        north.rect("base", min(s, lip), max(s, lip), G, SOFFIT)
        north.side("base", lip, 0, RECESS, G, SOFFIT, face=side)
    # Ground service openings in the east return and external stair on the west.
    east.window(0.35, 1.31, 13.11, 15.38, "service", panes=1, wall_mat="base")
    B.openings[-1]["kind"] = "door"
    east.window(2.06, 3.55, 13.68, 15.38, "glass", panes=1, wall_mat="base")
    east.box("trim", 2, 3.61, 13.58, 13.68, -0.08, 0, faces="fLRtu")
    for w in (east, west):
        w.panel("base", 0, w.length, G, SOFFIT)
        for z in (13.55, 14.04, 14.53, 15.02):
            w.panel("concrete", 0, w.length, z, z + 0.022, -0.012)
        for s in (0.13, w.length - 0.13):
            w.box("drain", s - 0.047, s + 0.047, 14.24, 21.74, -0.205, -0.105)
            w.box("copper", s - 0.063, s + 0.063, 13.08, 14.26, -0.22, -0.09)
    # Wall light beside the west door.
    west.box("trim", 2.93, 3.13, 17.51, 17.85, -0.13, 0, faces="fLRtu")
    west.box("concrete", 3.24, 4.83, 15.03, 15.25, -1.14, -0.01, faces="fLRtu")
    for i in range(13):
        r = 3.24 - 0.24 * i
        z = 15.25 - (i + 1) * 0.164
        west.box("concrete", r - 0.24, r, z - 0.25, z, -1.14, -0.02, faces="fLtu")
    for s in [0.15, 1.17, 2.21, 3.24, 4.79]:
        z = 15.25 - max(0, 3.24 - s) * 0.164 / 0.24
        west.box("steel", s - 0.021, s + 0.021, z - 0.14, z + 0.98, -1.118, -1.076)
    for h in (0.22, 0.48, 0.74, 0.98):
        west.box("steel", 3.24, 4.81, 15.25 + h, 15.28 + h, -1.12, -1.075)
        for depth in (-1.12, -1.075):
            B.poly3_out(
                "steel",
                [
                    west.pt(s, z + h, depth)
                    for s, z in [
                        (0.12, 13.118),
                        (3.24, 15.25),
                        (3.24, 15.28),
                        (0.12, 13.148),
                    ]
                ],
                west.n if depth < -1.1 else -west.n,
            )
    # Surveyed hip over the entire north wing, continuing the old ridge.
    L = (-1.34, -8.33)
    R = (16.41, -8.65)
    H = (7.85, 0.29)
    P = (-0.84, 5.55)
    Q = (16.85, 6.25)
    end = (8, 5.85)
    B.flat("tile", [L, R, H], [21.86, 21.86, 24.57], up=True)
    B.flat("tile", [L, H, end, P], [21.86, 24.57, 24.62, 21.92], up=True)
    B.flat("tile", [H, R, Q, end], [24.57, 21.86, 21.76, 24.62], up=True)
    B.flat("trim", [L, R, Q, P], 21.79, up=False)
    for p, q in [(L, P), (R, L), (Q, R)]:
        edge = Wall(B, p, q)
        edge.box("drain", 0.09, edge.length - 0.09, 21.76, 21.94, -0.06, 0.08)
    for p, q, h0, h1 in [(P, end, 21.92, 24.62), (end, Q, 24.62, 21.76)]:
        B.poly3_out(
            "plaster",
            B.W([[*p, 21.72], [*q, 21.72], [*q, h1], [*p, h0]]),
            Wall(B, p, q).n,
        )
    B.flat("roof", [SW, NW, NE, SE], 20.27, up=True)


def build():
    B = Builder(FRAME)
    standard_materials(
        B, {"plaster": (230, 216, 194), "trim": (235, 230, 217)}, blind=(154, 150, 142)
    )
    y, x = np.mgrid[:512, :512]
    h = 0.5 + 0.36 * np.cos(x * np.pi / 16) + 0.14 * (y % 64) / 64
    rgb = np.array([182, 116, 94]) * (0.84 + 0.28 * h[:, :, None])
    rgb[y % 64 < 3] *= 0.68
    B.material(
        "tile",
        (182, 116, 94),
        texture=tx._img(rgb, relief=0.032, height=h),
        tile=(3.2, 2.8),
    )
    ring = [
        (0, 0),
        (0, 23.2),
        (-1.75, 23.2),
        (-1.3, 30.85),
        (3.1, 30.85),
        A,
        C,
        (18.82, 0.49),
        (15.74, 0),
    ]
    for i, l in enumerate(ring):
        w = Wall(
            B, l, ring[(i + 1) % len(ring)], {5: "SE", 6: "E"}.get(i, "return" + str(i))
        )
        if i == 5:
            front = w
            for s, t in [(5.10, 6.56), (7.31, 8.71), (9.4, 10.72)]:
                w.window(s, t, 17.18, 18.43)
                w.box(
                    "concrete",
                    s - 0.04,
                    t + 0.04,
                    17.09,
                    17.18,
                    -0.09,
                    0,
                    faces="fLRtu",
                )
            for s in [8.52, 9.36, 10.2]:
                w.window(s, s + 0.79, 13.30, 14.69, "blind", panes=1)
            for s, z in [(0.4, 12.86), (2.47, 16.32)]:
                w.window(s, s + 1.36, z, z + 2.18, "glass", reveal=0.3, panes=1)
                B.openings[-1]["kind"] = "door"
        if i == 6:
            # INFERRED spacing along oblique curtain wall
            w.glazing(0.08, 3.8, 12.84, 15.55, transom=15.04)
            w.box("steel", -0.1, 3.95, 15.6, 15.72, -1.45, 0, faces="fLRtu")
            for s in np.linspace(4, 27.7, 9):
                w.glazing(s, s + 2.78, 13, 19.94, module=0.94, transom=16.48)
                w.box("frame", s - 0.075, s, 12.84, 20.18, -0.075, 0, faces="fLRtu")
        if i == 8:
            continue  # open junction with the surveyed north wing
        if i == 7:
            w.window(0.35, 1.42, 13.07, 15.37, "service", panes=1)
            B.openings[-1]["kind"] = "door"
            w.panel("base", 0, w.length, G, SOFFIT)
            w.panel("plaster", 0, w.length, SOFFIT, 20.27)
        else:
            w.panel("plaster", 0, w.length, G, 20.27)
    north_wing(B)
    B.flat("roof", ring, 20.27, up=True)

    # Pitched shells with vertical closures to the lower membrane
    def pitch(poly, levels, skip=()):
        B.flat("tile", poly, levels, up=True)
        for k, p in enumerate(poly):
            if k in skip:
                continue
            j = (k + 1) % len(poly)
            q = poly[j]
            wall = Wall(B, p, q)
            B.poly3_out(
                "plaster",
                B.W([[*p, 20.25], [*q, 20.25], [*q, levels[j]], [*p, levels[k]]]),
                wall.n,
            )

    # clockwise in a,b seen on paper with b up (world CCW)
    pitch(
        [(5, 5.86), (5, 14.8), (7.8, 15), (8.2, 6)], [24.15, 23.95, 24.86, 25.22], [2]
    )
    pitch(
        [(0.15, 14.81), (0.15, 23.18), (7.4, 23.4), (7.8, 15.01)],
        [22.48, 22.48, 24.7, 24.86],
        [2],
    )
    pitch(
        [(8.2, 6), (7.8, 15), (7.4, 23.4), (13.05, 23.85), (16, 6.4)],
        [25.22, 24.86, 24.7, 22.43, 22.54],
        [0, 1],
    )
    pitch(
        [(-1.65, 23.3), (-1.39, 26.6), (6.95, 26.6), (6.95, 23.4)],
        [20.56, 21.98, 21.98, 20.56],
        [1],
    )
    pitch(
        [(-1.39, 26.6), (-1.27, 30.78), (6.93, 30.78), (6.95, 26.6)],
        [21.98, 20.32, 20.32, 21.98],
        [3],
    )
    for a, b in [((8.2,6,25.22), (7.8,15,24.86)), ((7.8,15,24.86), (7.4,23.4,24.7)),
                 ((-1.39,26.6,21.98), (6.95,26.6,21.98))]:
        architecture.ridge(B, "tile", np.array(a)-[0,0,0.045], np.array(b)-[0,0,0.045])
    B.box_ab("roof", 0.02, 4.99, 5.6, 14.8, 20.26, 22)
    B.box_ab("trim", 1.45, 3.48, 7.4, 11.94, 22.01, 24.03)

    def cylinder(x, y, r, z, t, mat):
        poly = [
            (x + r * np.cos(a), y + r * np.sin(a)) for a in np.arange(24) * np.pi / 12
        ]
        B.prism(mat, poly, z, t)

    for x in [2.05, 2.9]:
        for y in [8.1, 8.88, 9.66, 10.44]:
            cylinder(x, y, 0.31, 24.04, 24.11, "steel")
    for x in [0.68, 4.3]:
        B.box_ab("trim", x, x + 0.29, 10.8, 13.85, 22.14, 22.59)
    B.box_ab("trim", 1, 4.29, 13.55, 13.84, 22.15, 22.61)
    w = front
    w.box("trim", 0.02, 10, 20.45, 20.77, -1.95, 0.1)
    for s in [0.33, 4.64, 8.39]:
        x, y, _ = FRAME.to_frame(w.pt(s, 12.8, -1.71))
        cylinder(x, y, 0.18, 12.65, 20.48, "trim")
    w.box("concrete", 0.1, 3.78, 16.09, 16.32, -1.55, 0, faces="fLRtu")
    for i in range(20):
        s = 3.78 + i * 0.27
        z = 16.32 - (i + 1) * 0.172
        w.box("concrete", s, s + 0.27, z - 0.23, z, -1.55, -0.02, faces="fRtu")
    for i in range(7):
        s = 3.78 + i * 0.9
        z = 16.32 - i * 0.172 * 20 / 6
        w.box("steel", s - 0.025, s + 0.025, z - 0.2, z + 1, -1.51, -1.46)
    for h in np.linspace(0.18, 1, 6):
        w.box("steel", 0.12, 3.77, 16.32 + h, 16.35 + h, -1.51, -1.46)
        for d in [-1.52, -1.45]:
            B.poly3_out(
                "steel",
                [
                    w.pt(s, z + h, d)
                    for s, z in [
                        (3.78, 16.32),
                        (9.18, 12.88),
                        (9.18, 12.916),
                        (3.78, 16.356),
                    ]
                ],
                w.n if d < -1.5 else -w.n,
            )
    # Equipment under the upper windows and the narrow vertical sign.
    for s in (7.55, 9.16):
        w.box("trim", s, s + 1, 16.56, 17.05, -0.38, -0.04)
        w.rect("steel", s + 0.06, s + 0.49, 16.61, 17, -0.395)
        for k in range(10):
            z = 16.62 + 0.038 * k
            w.rect("concrete", s + 0.06, s + 0.49, z, z + 0.012, -0.407)
    e = Wall(B, C, ring[7])
    e.box("frame", 0.22, 1.14, 15.95, 19.1, -0.13, 0, faces="fLRtu")
    e.rect("panel_grey", 0.28, 1.08, 16.02, 19.03, -0.15)
    for s in (0.13, 1.29, 2.52, 3.72):
        w.box("steel", s - 0.021, s + 0.021, 16.32, 17.36, -1.535, -1.49)
    for d in (-1.54, -0.04):
        B.poly3_out(
            "concrete",
            [
                w.pt(s, z, d)
                for s, z in [(3.78, 16.13), (9.18, 12.69), (9.18, 12.43), (3.78, 15.87)]
            ],
            w.n if d < -1 else -w.n,
        )
    return B
