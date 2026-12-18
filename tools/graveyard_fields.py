"""Bake the graveyard roads and wet soil from the authored GLB in world space."""
import json
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


folder = Path(__file__).resolve().parents[1] / "assets/worlds/graveyard"
source = folder / "gy_graveyard_250_textured.glb"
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


def bake():
    n = 2048
    scale = n/256
    paths = Image.new("L",(n,n))
    draw = ImageDraw.Draw(paths)
    def road(points,width=2.1):
        draw.line([((x+128)*scale,(z+128)*scale) for x,z in points],fill=255,width=int(width*scale),joint="curve")

    road([(-27,-22),(-27,-13),(-24,-8),(-17,-5),(-10,1),(0,0),(9,-3),(18,-4),(30,-9),(48,-6),(53,-1),(60,-1),(74,-1),(90,-8),(118,-8)])
    road([(0,-110),(-1,-55),(2,-29),(-2,-15),(0,0),(4,10),(17,22),(25,40),(29,63)])
    road([(0,0),(-8,6),(-16,14),(-25,17),(-33,23)])
    road([(30,-9),(33,-16),(40,-23),(43,-26)])
    draw.ellipse([(128-3.5)*scale]*2+[(128+3.5)*scale]*2,fill=255)
    for mesh in data["meshes"]:
        for p in mesh["primitives"]:
            if data['materials'][p['material']]['name']!='M_Path':
                continue
            v=read(p["attributes"]["POSITION"])
            xy=(v[:,::2]+128)*scale
            for tri in read(p["indices"]).reshape(-1,3):
                draw.polygon(xy[tri].flatten().tolist(),fill=255)
    rng=np.random.default_rng(1284)
    def field():
        return sum(ndimage.zoom(rng.random((m,m)),n/m)*weight for m,weight in [(32,.42),(128,.29),(512,.19),(1024,.10)])
    distance=ndimage.distance_transform_edt(np.asarray(paths)==0)/scale
    img=np.stack((1-distance/1.35,field(),field()),axis=2)
    Image.fromarray(np.uint8(np.clip(img,0,1)*255)).save(folder/"moor.png")


if __name__ == '__main__':
    bake()
