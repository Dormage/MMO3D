"""Bake the wetland banks from the authored GLB in world space.

art/wetlands/roads.json holds the road lines and clearings [x, z, radius].
marsh.png gets their paint. Then run tools/reedwater_fields.py, tools/plant_marsh.py
and reedwater_fields.py once more for the plants' shade, and
tools/build_reedwater.py for new bridges."""
import json
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


folder = Path(__file__).resolve().parents[1] / "assets/worlds/wetlands"
source = folder / "living_wetlands.glb"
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


from scipy.spatial import cKDTree

# The final ribbon in SM_Ground is separate from the height mesh. Bake it
# into the ground so the road follows every dip without a second surface.
p = data["meshes"][2]["primitives"][0]
v = read(p["attributes"]["POSITION"])
tri = read(p["indices"]).reshape(-1,3)
first = 216479
assert np.allclose(v[first-1,::2],[125,-125]) and len(v)==221011
N = 1536
ppm = N/256
xy = (v[:,::2]+128)*ppm
paths = Image.new("L",(N,N))
draw = ImageDraw.Draw(paths)
for t in tri[tri.min(1)>=first]:
    draw.polygon(xy[t].flatten().tolist(),fill=255)
for route in [[(-29,12),(-21,6),(-14,1),(-6,3),(0,0),(7,6),(15,13),(41,12)],
              [(-82,-45),(-66,-52)],[(-21,-34),(-16,-21)]]:
    draw.line([((x+128)*ppm,(z+128)*ppm) for x,z in route],width=13,fill=255,joint="curve")
layout = json.loads((folder.parents[2]/"art/wetlands/roads.json").read_text())
for route in layout["roads"].values():
    draw.line([((x+128)*ppm,(z+128)*ppm) for x,z in route],width=13,fill=255,joint="curve")
tree=cKDTree(v[:first,::2])
y,x=np.indices((N,N),dtype=np.float32)
height=v[tree.query(np.stack([x/ppm-128,y/ppm-128],axis=2))[1],1]
margin=ndimage.distance_transform_edt(height>0.04)/ppm
trail=ndimage.distance_transform_edt(np.asarray(paths)==0)/ppm
rng=np.random.default_rng(815)
noise=sum(w*ndimage.zoom(rng.random((m,m)),N/m) for m,w in [(24,.36),(72,.29),(192,.23),(512,.12)])
fields=np.stack([ndimage.gaussian_filter(1-np.minimum(trail/1.1,1),2.1),
                 ndimage.gaussian_filter(np.maximum(0,1-margin/3),2),noise],axis=2)

# Clearings are worn ground with a ragged rim, fainter than the roads.
near = np.full((N,N),-99.)
for cx,cz,r in layout["clearings"]:
    near = np.maximum(near,r-np.hypot(x/ppm-128-cx,y/ppm-128-cz))
wild = ndimage.gaussian_filter(rng.normal(size=(N,N)),11)
near += 1.5*wild/wild.std()*.6
worn = .47*np.clip(near/2.6,0,1)*(.62+.76*noise)*(height>.1)
fields[:,:,0] = np.maximum(fields[:,:,0],ndimage.gaussian_filter(worn,1.5))
Image.fromarray(np.uint8(np.clip(fields,0,1)*255)).save(folder/"marsh.png")
