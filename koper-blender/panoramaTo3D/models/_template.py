"""Building <ID> (<place>), described from the facade sheets and the lidar.

Copy to models/<name>.py and fill in step by step (see .claude/skills/build-building/SKILL.md).
Coordinates: building frame (a, b, z); a along the main facade, b into the building, z absolute height.
Mark everything not visible in any sheet with an INFERRED comment.
"""
from __future__ import annotations

from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.palette import standard_materials, window_state

JOB = "<job folder, relative to the project root>"
ID = "<cadastre building ID>"
# tools.build applies the detail pass and writes building-fit.json at every build.
# Keep the defaults unless a custom feature replaces one of these treatments.
# DETAIL_FEATURES = ("eaves", "ridges", "fittings")
FIT_REVIEW = {}  # Exact issue ID -> evidence for an intentional discrepancy.
# Assign a library key by material slot. Keep finishes independent of display names.
MATERIAL_TAGS = {
    # "plaster": dict(key="plaster.painted", component="facade", finish="matte", evidence="observed"),
}
# Split partially visible walls into named spans. Only use "unseen" on exposed walls.
FACADE_STATUS = {
    # "N": "observed", "courtyard": "unseen", "E": "party", "blind gable": "blank",
}
# FACADE_LEVELS = [GROUND, *F[:-1]]  # set below after measuring floors, for nearby references
INFERRED = []  # short list of parts not seen in any panorama, copied into manifest.json
FRAME = Frame([0.0, 0.0], [1.0, 0.0])  # from tools.inspect, adjusted so the main walls are axis-aligned

# wall name -> left and right end as seen from outside, in (a, b); optional z0, z1, margin, texel
SHEETS = {
    # "N": {"left": (40.0, 0.0), "right": (0.0, 0.0)},
}

# Materials pass: photo patches each material should look like, (WALL, S0, S1, Z0, Z1). tools/swatches.py
SWATCHES = {
    # "plaster": [("N", 5.0, 7.0, 8.0, 10.0), ("N", 20.0, 22.0, 12.0, 14.0)],
}

SHOTS = []  # optional close-ups: {"name", "eye": (a, b, z), "target": (a, b, z), "fov_deg"}

# --- levels (lidar: tools.probe levels / hist z) ----------------------------------------------------------
GROUND = 0.0                              # ground next to the walls (lidar)
G = GROUND - 0.3                          # walls start 0.3 m below ground so the model sits into the terrain
PITCH = 3.0                               # floor to floor, from repeated sills on the sheets
F = [GROUND + 4.0 + PITCH * i for i in range(4)]  # floor levels above the ground floor
ROOF = F[-1]
PAR = ROOF + 0.5                          # parapet top

# --- wall lines (lidar: tools.probe wall) -------------------------------------------------------------------


def build() -> Builder:
    B = Builder(FRAME)
    standard_materials(B, {"plaster": (224, 221, 214)}, floor_pitch=PITCH)

    # One block per facade: create the Wall, add openings and projecting parts, and only then the
    # panel(), which cuts the registered openings out of the wall surface.
    # w = Wall(B, SHEETS["N"]["left"], SHEETS["N"]["right"], "N")
    # w.check_outward((20, 10))
    # for k, f in enumerate(F):
    #     w.window(2.0, 3.5, f + 0.9, f + 2.3, kind=window_state(2.0, k))
    # w.panel("plaster", 0, w.length, G, PAR)

    # Roof: B.flat("roof", outline_ab, ROOF)
    # No ground plane: terrain belongs to the ground model (build-ground); renders add their own.
    return B
