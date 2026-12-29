"""First City market layout, shared by the town mesh, Blender and navigation."""
from math import pi, radians

# Centres and long axes in Godot XZ. The east rows follow the north house
# (1.5 degrees), with the two sets of counters facing the well.
HOUSE = radians(1.5)
STALLS = [
    (-6.15, 7.07, 1.2217), (-11.47, 6.14, 2.269),
    (30.92, 4.05, HOUSE + pi), (26.86, 3.95, HOUSE + pi),
    (30.92, -6.95, HOUSE), (26.86, -7.05, HOUSE),
]

# Flowering trees in the paved square. Match the grass to the stone edging.
TREE_BEDS = [(-3.1, -3.7, 1.65), (6.1, -4.6, 1.66), (19.6, -5.1, 1.68)]
