"""Second City. Bake contact shadows from the keep and a seamless weathered masonry map."""
import json
from pathlib import Path
import struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

WORLD = Path(__file__).resolve().parents[1] / "assets/worlds/ruins2"
rng = np.random.default_rng(353)


def shade():
    src = WORLD / "ruins2_keep.glb"
    with src.open('rb') as f:
        f.seek(12)
        length, _ = struct.unpack('<II', f.read(8))
        doc = json.loads(f.read(length))

    def read(key):
        a = doc["accessors"][key]
        b = doc["bufferViews"][a["bufferView"]]
        return np.memmap(src, mode='r', dtype={5126:'<f4', 5125:'<u4', 5123:'<u2'}[a["componentType"]],
                         offset=28+length+b.get("byteOffset", 0)+a.get("byteOffset", 0),
                         shape=(a["count"], 3 if a["type"] == "VEC3" else 1))

    side = 1536
    canvas = Image.new("L", (side, side))
    draw = ImageDraw.Draw(canvas)
    for node in doc["nodes"]:
        if 'mesh' not in node or node['name'].startswith(('Yard_Stain','Keep_Ruin_Trees','Yard_Floor')):
            continue
        rot = Rotation.from_quat(node.get("rotation", [0,0,0,1]))
        for p in doc['meshes'][node['mesh']]['primitives']:
            if doc['materials'][p['material']]['name'] in ('GT_M_paving','GT_M_dirt'):
                continue
            v = rot.apply(read(p['attributes']['POSITION'])*node.get('scale',1.)) + node.get("translation",0.)
            faces = read(p['indices']).reshape(-1,3)
            xz = (v[:,::2]+[92,120])*side/192
            y = v[faces,1]
            for face in faces[(y.min(1)<3.65) & (y.max(1)>2.47)]:
                draw.polygon(xz[face].flatten().tolist(), fill=255)
    a = np.asarray(canvas, dtype=np.float32)
    occlusion = sum(w*ndimage.gaussian_filter(a, r) for w,r in [(.42,1.8),(.32,6.),(.26,18)])
    Image.fromarray(occlusion.astype('uint8')).save(WORLD/'cinder_shade.png')


def stone():
    size = 1024
    def noise(n):
        low = rng.standard_normal((n,n))
        return ndimage.zoom(low, size/n, mode='grid-wrap', grid_mode=True)
    cloud = .27*noise(4)+.19*noise(8)+.11*noise(16)+.064*noise(32)
    grit = .21*noise(64)+.16*noise(128)+.09*noise(256)+.075*noise(512)+.039*noise(1024)
    # Jittered courses on a torus, with chipped bevels and bigger missing pieces.
    v,u = np.mgrid[0:size,0:size]/size
    y,x = np.mgrid[0:17,0:11].reshape(2,-1)
    points = np.column_stack((x+.48*(y%2), y)) + rng.uniform(-.135,.135,(len(y),2))
    tree = cKDTree(points % [11,17], boxsize=[11,17])
    coords = np.stack((u*11+.058*grit+.021*noise(16),v*17+.052*grit+.041*noise(16)),axis=-1)
    dist,ids = tree.query(coords,2)
    bevel = np.clip((dist[:,:,1]-dist[:,:,0]-.015-.055*grit)*6.5, 0,1)
    chips = np.clip(.92+.43*grit+.21*cloud,.15,1.)
    bevel *= chips
    tone = rng.uniform(.14,.86,len(y))[ids[:,:,0]]
    img = np.stack((.54+.53*cloud+.23*grit,bevel,.52+.653*grit,tone),axis=-1)
    Image.fromarray((np.clip(img,0.,1.)*255).astype('uint8')).save(WORLD/'cinder_stone.png')


if __name__ == '__main__':
    shade()
    stone()
