"""Rebuild First City's ground-level walk surface from town_godot.glb."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from fix_glb_textures import write_glb
from town_gardens import ROOT, SCALE, SIDE, ORIGIN, geometry, raster

# The only solid parts of the Props batch are the seven market counters.
# Centre and long-axis angle match the awnings in build_hearth.py.
STALLS = [(-6.15, 7.07, 1.2217), (-13.32, 1.06, np.pi+.1745), (-11.47, 6.14, 2.269),
          (29.33, 3.87, 1.6755), (24.97, .69, 2.7227), (30.46, -6.87, -1.4661),
          (25.53, -4.67, np.pi+.6283)]


def streets(models):
    # Flood from the square inside the wall. The two threshold lanes in
    # Greenmarch span the doors and overlap this floor on the town side.
    walls = nd.maximum_filter(raster(models['Rampart'], .24, 1.70), 5)
    regions, _ = nd.label(walls == 0)
    inside = regions == regions[int(50*SCALE), int(55*SCALE)]
    assert 5000 < inside.sum()/SCALE**2 < 7600, "Rampart perimeter is open"
    # Ignore roof overhangs, livestock pens, crops, grave markers and clutter.
    # Fill at foundation height so there are no destinations inside buildings.
    bases = raster(models['Buildings'], .08, 1.70)
    solid = nd.binary_fill_holes(nd.maximum_filter(bases, 3))
    counters = Image.new("L", (SIDE, SIDE))
    boxes = []
    for x, z, angle in STALLS:
        c, s = np.cos(angle), np.sin(angle)
        # Recast simplifies the rotated corners, and the controller rounds
        # bends. Route around the canopy but collide only with the inset desk.
        unit = np.array([[-1,-1], [1,-1], [1,1], [-1,1]])
        axes = [[c,s],[-s,c]]
        canopy = (unit * [1.75, .77]) @ axes + [x,z]
        ImageDraw.Draw(counters).polygon(((canopy+ORIGIN)*SCALE).flatten().tolist(), 1)
        corners = (unit * [1.17, .30]) @ axes + [x,z]
        for i in range(4):
            a, b = corners[i-1], corners[i]
            boxes.extend([(a[0],0,a[1]), (a[0],1,a[1]), (b[0],1,b[1]),
                          (a[0],0,a[1]), (b[0],1,b[1]), (b[0],0,b[1])])
    walk = inside & ~solid & (np.asarray(counters) == 0)
    # Emit one quad per span, sampling finer than Recast's 25 cm grid.
    faces = []
    for row, values in enumerate(walk[1::2, 1::2]):
        spans = np.flatnonzero(np.diff(values, prepend=False, append=False))
        for left, right in spans.reshape(-1, 2):
            x, u = np.array([left, right])*2/SCALE - ORIGIN[0]
            z, v = np.array([row, row+1])*2/SCALE - ORIGIN[1]
            faces.extend([(x,0,z), (x,0,v), (u,0,v), (x,0,z), (u,0,v), (u,0,z)])
    return {'NAV_town': faces, 'MarketCounters': boxes}


def bake():
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[])],
               nodes=[], meshes=[], bufferViews=[], accessors=[])
    data = bytearray()
    for i, (name, points) in enumerate(streets(dict(geometry())).items()):
        v = np.asarray(points, '<f4')
        doc['scenes'][0]['nodes'].append(i)
        doc['nodes'].append(dict(name=name, mesh=i))
        doc['meshes'].append(dict(name=name, primitives=[dict(attributes=dict(POSITION=i))]))
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=v.nbytes))
        doc['accessors'].append(dict(bufferView=i, count=len(v), type='VEC3', componentType=5126,
                                     min=v.min(0).tolist(), max=v.max(0).tolist()))
        data.extend(v.tobytes())
    doc['buffers'] = [dict(byteLength=len(data))]
    write_glb(ROOT/'nav_town.glb', doc, bytes(data))


if __name__ == '__main__':
    bake()
