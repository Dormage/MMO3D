"""Bake the island trail and shore mask from the authored GLB in world space."""
import json
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


folder = Path(__file__).resolve().parents[1] / "assets/worlds/island"
source = folder / "island_godot_moved.glb"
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


def ground(index):
    p = data["meshes"][2]["primitives"][index]
    return read(p["attributes"]["POSITION"]), read(p["indices"]).reshape(-1,3)


vertices, _ = ground(3)



# R is distance from the existing trail. G is river proximity. B is broad
# meadow variation, shared with the water and rock materials.
N = 1536
ppm = N / 100
paths = Image.new("L", (N,N))
draw = ImageDraw.Draw(paths)
v, triangles = ground(7)
xy = (v[:,[0,2]] + 50)*ppm
for tri in triangles:
    draw.polygon(xy[tri].flatten().tolist(), fill=255)

# Divert the southern track through the actual crossing and join the two
# gaps in the eastern road. Keep the northern ruins on a small spur.
def route(points, width=0.78, value=255):
    draw.line([((x+50)*ppm,(z+50)*ppm) for x,z in points], fill=value,
              width=round(width*ppm),joint="curve")


route([(-32,16),(-18,17),(0,19),(10,24)],6,0)
route([(-36.3,15),(-32,17),(-28,21),(-26,25),(-22,27.75),
       (-18,27.75),(1,27.75),(6,26),(10,24),(15,28)])
route([(-36,10),(-36,20)])
route([(-35,-19),(-35,-3)])
route([(18,-14),(22,-12),(25,-9)])
route([(25,20),(26,27),(30.5,32.2)])
# Follow the graded trail through the gap west of the ruined arch.
route([(-32,-16),(-31,-22),(-30,-27)],6,0)
route([(-35,-17),(-35,-27),(-34,-30),(-33,-32),(-31,-35)],1.05)
route([(-1,0),(2,-2),(5,-2)])
route([(-16,-18),(-9,-16),(-4,-15)])
route([(7,12),(11,16),(15,19),(18,21),(24,21)])
route([(10,24),(12,25),(16,30)])
route([(-34,17),(-28,17)],1.2,0)
route([(-36.3,15),(-32,17),(-28,21)])
route([(-7,-3),(-4,-1),(0,0),(6,2),(12,4)])
grid = np.zeros((261,261))
x,z = np.rint((vertices[:,[0,2]]+48)*260/96).astype(int).T
grid[z,x] = vertices[:,1]
y,x = np.indices((N,N), dtype=np.float32)
height = ndimage.map_coordinates(grid, [(y/ppm-2)*260/96,(x/ppm-2)*260/96], order=1, mode="nearest")
wet = height < -0.15
shore = ndimage.distance_transform_edt(~wet)/ppm
trail = ndimage.distance_transform_edt(np.asarray(paths)==0)/ppm
rng = np.random.default_rng(358)
noise = sum(weight*ndimage.zoom(rng.random((n,n)),N/n) for n, weight in [(12,.35),(32,.32),(128,.21),(384,.12)])
maps = np.stack((1-trail/1.3,1-shore/3,noise),axis=2)
Image.fromarray(np.uint8(np.clip(maps,0,1)*255)).save(folder/"meadow.png")
