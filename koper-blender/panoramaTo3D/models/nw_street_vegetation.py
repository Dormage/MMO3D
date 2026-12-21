"""Trees of the street in front of building 100200000319077596 (Ferrarska ulica, Koper): test area.

Positions, heights and crown radii from 3dkp's lidar trees (trees.json in the area job); form and species read
from the gallery (out/nw_street_vegetation/gallery), following .claude/skills/build-vegetation/SKILL.md.
All four are young stone pines (Pinus pinea) on the lawn: single reddish trunk, clear to about 45 % of the
height in the September photos (the lidar's crown base is the lowest point of the crown, about 0.8 m higher),
a rounded, beginning-to-flatten crown of dense mid-green needle clumps.
"""
from __future__ import annotations

from p3d.frame import Frame
from p3d.trees import Vegetation

AREA = "areas/nw-street"
ID = "koper-office-nw-street-vegetation"
KIND = "vegetation"
FRAME = Frame([-3.86, -13.9], [44.33, 44.98])
EXTENT = (-10.0, 70.0, -40.0, 0.0)
INFERRED = []

# id, a, b, height (lidar), crown radius (lidar), crown base (photo), variant, notes from the photos
TREES = [
    ("tree_4012112_457181", 33.4, -11.7, 6.6, 2.8, 3.0, 0, "slim crown, trunk slightly leaning"),
    ("tree_4012154_457235", 40.2, -12.6, 6.6, 3.1, 2.9, 1, "trunk leans towards the street, wide crown"),
    ("tree_4012225_457290", 49.1, -11.4, 6.2, 3.0, 2.8, 2, "regular round crown"),
    ("tree_4012293_457352", 58.2, -10.8, 7.8, 3.7, 3.4, 3, "largest, dense dome, lowest branches at 3 m"),
]


def build(area) -> Vegetation:
    V = Vegetation(FRAME, area.terrain)
    for tid, a, b, h, r, cb, var, note in TREES:
        # p3d.treegen "stone_pine_young" (branches + needle-pad leaf cards); the lidar radius is a little small for the
        # September crowns, as on the office map
        V.add(tid, (a, b), h, round(r * 1.1, 2), cb, archetype="stone_pine_young", variant=var % 3, foliage="pine",
              species="Pinus pinea", form="umbrella", leaf="evergreen", source="lidar+photo", note=note)
    return V
