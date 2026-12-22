"""One Titov trg façade across the palace and its separately surveyed east tower."""

import numpy as np

from p3d import textures as tx
from p3d.kit import Builder
from p3d.palette import standard_materials

# Daylight values from the central façade. The square is in shadow on the
# survey sheets, so leave the darkening to the renderer.
WALL = (210, 204, 192)
LIMESTONE = (222, 218, 208)
RELIEF = (212, 207, 196)


def materials(B: Builder, *, wall: str, trim: str):
    # The two original models use "stone" for different parts of the building.
    standard_materials(B, {wall: WALL})
    B.finish(wall, "plaster.painted", "facade", finish="matte", evidence="observed")
    B.finish(trim, "stone.limestone", "surround", finish="cut")
    B.finish("relief", "stone.limestone", "relief", finish="carved")
    B.material(trim, LIMESTONE, texture=tx.grain(LIMESTONE, low=0.03, fine=0.02, seed=62),
               tile=(2, 2), sem=("plaster", "object", "stone"))
    B.material("relief", RELIEF, texture=tx.grain(RELIEF, low=0.024, fine=0.018, seed=63),
               tile=(1.5, 1.5), sem=("other", "object", "stone"))


def align_east_front(B: Builder):
    """Continue the central model's metric texture coordinates across the parcel line."""
    # The east job origin is 20 m east and 10 m south of the central job.
    # Both use the same height datum. Preserve the kit projection on returns,
    # soffits and treads rather than stretching the front over those faces.
    along = np.array([-0.9815356763448685, 0.19127915741716736])
    outward = np.array([along[1], -along[0], 0])
    for material in ("stone", "stone_trim", "relief"):
        points = np.asarray(B.v[material])
        faces = np.asarray(B.f[material])
        a, b, c = points[faces].transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        front = normals @ outward > 0.9999 * np.linalg.norm(normals, axis=1)
        for i in np.unique(faces[front]):
            B.uvw[material][i][0] = float((points[i, :2] + [20, -10]) @ along)
