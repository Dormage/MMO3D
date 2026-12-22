"""Shared ground-level arcade between the palace and east stair tower.

Survey cameras qusY_eET84WclVtxw6l9Cw (square) and RHRbtMQMxAAA4zCxvcTlHA
(street). Coordinates use the palace frame, +a west, +b toward the square.
The tower shares the axes and starts at (-8.739, 22.232). Keep the gallery
in the tower mesh and the four columns in the palace mesh.
"""

import itertools

import numpy as np
from p3d import textures as tx
from p3d.kit import Wall

TOWER_A, TOWER_B = -8.739, 22.232
LINTEL, DECK = 15.96, 17.58
POSTS = (10.45, 13.60, 16.75, 19.90)


def materials(B):
    for name, rgb, tex, tile, surface, phys in [
        ("arcade_lime", (135, 120, 101), tx.grain, (3, 3), "plaster", "concrete"),
        ("arcade_stone", (146, 137, 121), tx.grain, (2, 2), "stone_ashlar", "stone"),
        ("arcade_shade", (83, 73, 61), tx.grain, (2, 2), "plaster", "concrete"),
        ("arcade_oak", (62, 42, 28), tx.planks, (2, 1.6), "soffit", "wood"),
        ("arcade_boards", (43, 30, 24), tx.planks, (2, 1.5), "soffit", "wood"),
        ("arcade_paving", (99, 83, 68), tx.paving, (1.55, 1.55), "pavers", "stone"),
        ("arcade_curb", (74, 69, 63), tx.paving, (1.7, 1.7), "stone_band", "stone"),
    ]:
        B.material(name, rgb, texture=tex(rgb), tile=tile, sem=(surface, "base", phys))


def palace(B, north, south, arch, curve, turn):
    materials(B)

    def portal(w, center, radius, spring):
        arc = curve(center - radius, center + radius, spring, 24)
        arch(w, arc, 11.85, 0.36, kind="arch", trim=(0.22, 0.12))
        # Short masonry reveal with an inside face. No vault between portals.
        for (x, z), (y, h) in itertools.pairwise(arc):
            B.poly3_out(
                "arcade_lime",
                [
                    w.pt(s, k, 0.36)
                    for s, k in [(x, z), (y, h), (y, DECK + 0.06), (x, DECK + 0.06)]
                ],
                -w.n,
            )
        return [
            B.frame.to_frame(w.pt(s, 0, 0.36))[:2]
            for s in (center - radius, center + radius)
        ]

    _left, right = portal(north, 2.52, 2.45, 14.98)
    back, end = portal(south, 12.96, 2.73, 14.85)
    west = Wall(B, back, right)
    west.rect("arcade_lime", 0, west.length, 11.8, DECK)
    # Shoulder of the rear arch where the wider gallery terminates.
    return_wall = Wall(B, [-0.62, 9.48], end)
    return_wall.box("arcade_lime", 0, return_wall.length, 11.8, DECK, 0, 0.15)
    for w, x in [(north, 2.52), (south, 12.96)]:
        radius = 2.45 if w is north else 2.73
        for s in (x - radius, x + radius):
            w.box("stone_trim", s - 0.12, s + 0.12, 14.84, 14.94, -0.18, 0.34)
            w.box("stone_trim", s - 0.15, s + 0.15, 14.94, 15, -0.21, 0.35, "fbLRt")

    # Ground flank, stone shaft, necking and stepped capital at each beam.
    cross = Wall(B, (0, 0), (1, 0))

    def block(m, a, c, b, d, z, h, faces="fbLRtu"):
        cross.box(m, a, c, z, h, -d, -b, faces)

    block("arcade_lime", -0.24, 0.24, 9.04, 21.81, LINTEL, DECK, "fbLRu")
    for b in POSTS:
        block(
            "arcade_curb", -0.205, 0.205, b - 0.205, b + 0.205, 12.125, 12.26, "fbLRt"
        )
        block(
            "arcade_stone", -0.166, 0.166, b - 0.166, b + 0.166, 12.26, 13.36, "fbLRt"
        )
        turn(
            B,
            "arcade_stone",
            0,
            b,
            [
                (0.178, 13.35),
                (0.174, 13.41),
                (0.136, 13.45),
                (0.151, 13.49),
                (0.116, 13.55),
                (0.105, 15.59),
                (0.132, 15.63),
                (0.128, 15.68),
                (0.170, 15.78),
                (0.192, 15.83),
                (0.186, 15.88),
            ],
            16,
        )
        block(
            "arcade_stone", -0.214, 0.214, b - 0.214, b + 0.214, 15.87, LINTEL, "fbLRu"
        )

    # The far portal is skew to the front, as is the adjoining plaster wall.
    block("arcade_boards", -0.21, 5.29, 8.93, 21.84, DECK, DECK + 0.15)
    for a in np.linspace(0.4, 4.82, 10):
        block(
            "arcade_oak",
            a - 0.073,
            a + 0.073,
            9.01 + 0.044 * a,
            21.8,
            17.16,
            DECK,
            "LRu",
        )
    for b in POSTS:
        width = 4.97 + 0.3 * (21.8 - b) / 12.6
        block("arcade_oak", 0.19, width, b - 0.145, b + 0.145, 16.82, 17.16, "fbu")
        for a in (0.21, width - 0.53):
            block("arcade_oak", a, a + 0.5, b - 0.132, b + 0.132, 16.65, 16.82, "fbLRu")
            block("arcade_oak", a, a + 0.5, b - 0.087, b + 0.087, 16.58, 16.65, "fbLRu")

    # Lanterns and stone plaques, restrained relief with no invented lettering.
    B.material("iron", (46, 40, 33), metal=0.6, sem=("ironwork", "object", "metal"))
    B.material(
        "lantern_glass",
        (145, 128, 95),
        rough=0.34,
        sem=("lamp_lens", "object", "glass"),
    )
    for s in (1.3, 4.12, 7.31, 10.45):
        west.box("iron", s - 0.03, s + 0.03, 15.35, 15.39, -0.54, 0)
        west.box("iron", s - 0.018, s + 0.018, 15.21, 15.35, -0.435, -0.405, "fbLR")
        west.box("iron", s - 0.127, s + 0.127, 15.14, 15.21, -0.55, -0.29, "fbLRtu")
        west.box(
            "lantern_glass", s - 0.094, s + 0.094, 14.84, 15.14, -0.514, -0.326, "fbLR"
        )
        for dx in (-0.099, 0.099):
            for d in (-0.518, -0.322):
                west.box(
                    "iron",
                    s + dx - 0.012,
                    s + dx + 0.012,
                    14.84,
                    15.14,
                    d - 0.012,
                    d + 0.012,
                    "fbLR",
                )
        west.box("iron", s - 0.11, s + 0.11, 14.8, 14.84, -0.53, -0.31)
    for s in (3.85, 7.15):
        west.box("arcade_stone", s - 0.42, s + 0.42, 15.48, 16.1, -0.055, 0, "fLRtu")
        west.box(
            "arcade_lime", s - 0.36, s + 0.36, 15.54, 16.04, -0.073, -0.055, "fLRtu"
        )

    # The street and its stone dividers belong to the continuous ground tile.
    # This raised plinth supports the colonnade and the separate east gallery.
    block("arcade_curb", -0.25, 0.25, 9.04, 21.94, 11.89, 12.13, "fbLRt")


def gallery(B, arch):
    """Tower frame. Two dark rear recesses are visible, their depth is estimated."""
    materials(B)
    x = -TOWER_A - 0.25
    rear = 9.48 - TOWER_B
    b = Wall(B, (0, rear), (x, rear), "Gallery", "arcade_shade")
    for s in (2.51, 6.05):
        arch(
            b,
            s - 1.42,
            s + 1.42,
            12.11,
            13.55,
            14.97,
            0.55,
            reveal_mat="arcade_shade",
            back="arcade_boards",
            kind="arch",
            nseg=16,
        )
    b.panel("arcade_shade", 0, x, 12.11, LINTEL)
    Wall(B, (0.32, -0.33), (0.32, rear - 0.02)).box(
        "arcade_shade", 0, -rear - 0.31, 11.9, LINTEL + 0.05, 0, 0.16
    )
    Wall(B, (0, 0), (1, 0)).box(
        "arcade_boards", 0.30, x, LINTEL, LINTEL + 0.16, 0.34, -rear + 0.02
    )
    # Slope the paving toward the colonnade, over the terrain under the stair.
    B.flat(
        "arcade_paving",
        [(0.30, rear - 0.025), (x, rear - 0.025), (x, -0.34), (0.30, -0.34)],
        [12.52, 12.13, 12.13, 12.52],
        up=True,
    )
    for a in np.arange(0.55, x, 0.48):
        Wall(B, (a, -0.36), (a + 1, -0.36)).box(
            "arcade_oak", 0, 0.1, 15.85, 15.96, 0, -rear - 0.36, "LRu"
        )
