"""Bake the Second City road and plaza masks from the authored GLB in world space."""
import json
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


folder = Path(__file__).resolve().parents[1] / "assets/worlds/ruins2"
source = folder / "ruins2_terrain.glb"
with source.open("rb") as file:
    file.seek(12)
    size, _ = struct.unpack("<II", file.read(8))
    data = json.loads(file.read(size))
    start = file.tell() + 8


def read(key):
    a = data["accessors"][key]
    view = data["bufferViews"][a["bufferView"]]
    return np.memmap(source, mode="r", dtype={5126:"<f4",5125:"<u4",5123:"<u2"}[a["componentType"]],
                     offset=start+view.get("byteOffset",0)+a.get("byteOffset",0),
                     shape=(a["count"],3 if a["type"]=="VEC3" else 1))


N = 1536
masks = []
terrain = next(node for node in data["nodes"] if node["name"] == "Terrain_GT")
surfaces = data["meshes"][terrain["mesh"]]["primitives"]
for names in [{"GT_M_dirt_road"}, {"GT_M_paving","GT_M_gravel"}, {"GT_M_grass"}]:
    field = Image.new("L", (N,N))
    draw = ImageDraw.Draw(field)
    for p in surfaces:
        if data["materials"][p["material"]]["name"] not in names:
            continue
        v = (read(p["attributes"]["POSITION"])[:,::2]+205)*N/410
        for tri in read(p["indices"]).reshape(-1,3):
            draw.polygon(v[tri].flatten().tolist(),fill=255)
    masks.append(ndimage.gaussian_filter(np.asarray(field),3.7))
Image.fromarray(np.stack(masks,axis=2)).save(folder/"roads.png")
