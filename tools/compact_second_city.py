"""Bake the compact outskirts from the original 410 m GLBs in the directory
given as argument. Keep the market, plateau and four ramps at authored scale.
Run city_fields.py afterwards to rasterize the shortened roads.
"""
import json
from pathlib import Path
import struct
import sys
import numpy as np

WORLD = Path(__file__).resolve().parents[1]/'assets/worlds/ruins2'


def horizontal(x,z):
    # The city is north of the old map centre. Give each gate a similar
    # amount of wilderness, leaving the full stair runs inside the apron.
    # Keep a four-metre passage through the cemetery arch. Extend the
    # last slope beyond the map so distant mountains retain real depth.
    def remap(values, src, dest):
        out = np.interp(values, src, dest)
        return out + .5*(values-np.clip(values,src[0],src[-1]))
    return (remap(x,[-205,-74,82,166,172,205],[-125,-74,82,111,117,126]),
            remap(z,[-205,-86,35,205],[-148,-86,35,103]))


def warp(v):
    x,y,z = v.T
    edge = np.maximum.reduce([-74-x,x-82,-86-z,z-35])
    t = np.clip(edge/26,0,1)
    # Keep the marsh water level, while grading the high ground to match
    # the shorter horizontal runs. Smooth the transition at the gate apron.
    h = y - np.maximum(0,y-1)*.52*t*t*(3-2*t)
    u,w = horizontal(x,z)
    # A saddle on the northwest ridge. Blend the excess rise out of the
    # north face while keeping the summit and the foot of the trail fixed.
    weight = np.clip((12-abs(u+61))/8,0,1)
    weight *= np.clip((w+101)/3,0,1)*np.clip((-74-w)/5,0,1)
    profile = np.interp(w,[-101,-98,-96,-93,-90,-88,-86,-83,-79,-74],
                        [11.9,12.3,13.8,17.4,21.3,23.2,23.5,22.6,20.8,18])
    h -= weight*weight*(3-2*weight)*np.maximum(0,profile-(12.2+.41*(w+98)))
    return np.column_stack((u,h,w))


def convert(source):
    raw = source.read_bytes()
    size, = struct.unpack_from('<I',raw,12)
    doc = json.loads(raw[20:20+size])
    payload = bytearray(raw[28+size:])
    seen = set()
    for node in doc['nodes']:
        assert not {'rotation','scale','matrix','children'}.intersection(node)
        origin = np.array(node.get('translation',[0,0,0]))
        anchor = warp(origin[None])[0]
        if 'translation' in node:
            node['translation'] = anchor.tolist()
        for primitive in doc['meshes'][node['mesh']]['primitives']:
            def attribute(key):
                idx = primitive['attributes'][key]
                assert idx not in seen
                seen.add(idx)
                a = doc['accessors'][idx]
                view = doc['bufferViews'][a['bufferView']]
                assert a['componentType']==5126 and a['type']=='VEC3' and 'byteStride' not in view
                return a,np.ndarray((a['count'],3),'<f4',payload,
                                    view.get('byteOffset',0)+a.get('byteOffset',0))
            acc,pos = attribute('POSITION')
            points = pos+origin
            mapped = warp(points)
            if 'NORMAL' in primitive['attributes']:
                # Inverse transpose of the local deformation, including slopes.
                _,norm = attribute('NORMAL')
                dx,dy,dz = [(warp(points+d)-warp(points-d))/.002 for d in np.eye(3)*.001]
                n = (np.cross(dy,dz)*norm[:,0:1]+np.cross(dz,dx)*norm[:,1:2]
                     +np.cross(dx,dy)*norm[:,2:3])
                norm[:] = n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
            pos[:] = mapped-anchor
            acc.update(min=pos.min(0).tolist(),max=pos.max(0).tolist())
    header = json.dumps(doc,separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    (WORLD/source.name).write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(header)+len(payload),
        len(header),b'JSON')+header+raw[20+size:28+size]+payload)


if __name__ == '__main__':
    for layer in ['terrain','landmarks','flora']:
        convert(Path(sys.argv[1])/f'ruins2_{layer}.glb')
