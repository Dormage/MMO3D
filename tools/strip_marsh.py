"""Take the first, tangled vegetation mesh out of the swamp model.

art/wetlands/living_wetlands_full.glb is the original; the game's copy leaves
out SM_Vegetation (190 of 227 MB), replaced by tools/build_marsh_flora.py,
and the same tangle around the Hollow Court.
"""
import json
import struct
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def tidy(f,start,data,prim):
    """Leave out the tangle grown around the Hollow Court, keep the building."""
    def read(k):
        a = data['accessors'][k]
        v = data['bufferViews'][a['bufferView']]
        n = {'VEC3':3,'SCALAR':1}[a['type']]
        kind = {5126:'<f4',5125:'<u4'}[a['componentType']]
        f.seek(start+v.get('byteOffset',0)+a.get('byteOffset',0))
        return np.frombuffer(f.read(a['count']*n*4),kind).reshape(-1,n)
    at = read(prim['attributes']['POSITION'])
    paint = np.sqrt(np.clip(read(prim['attributes']['COLOR_0']),0,1))
    faces = read(prim['indices']).reshape(-1,3)
    _,weld = np.unique(np.round(at*1000).astype(np.int64),axis=0,return_inverse=True)
    w = weld.ravel()[faces]
    n = w.max()+1
    links = np.ones(len(w)*2),(w[:,[0,1]].T.ravel(),w[:,[1,2]].T.ravel())
    parts,label = connected_components(coo_matrix(links,shape=(n,n)),False)
    label = label[w[:,0]]
    corner = at[faces]
    low = np.full((parts,3),1e9); high = -low
    np.minimum.at(low,label,corner.min(1)); np.maximum.at(high,label,corner.max(1))
    count = np.bincount(label,minlength=parts)
    tone = np.stack([np.bincount(label,paint[faces[:,0],i],parts)/count for i in range(3)],1)
    mid = (low+high)/2
    far = np.hypot(mid[:,0]-83,mid[:,2]+57)
    r,g,b = tone.T
    bone = (r>.55)&(g>.4)
    slate = (abs(r-g)<.045)&(abs(g-b)<.06)
    broad = np.maximum(high[:,0]-low[:,0],high[:,2]-low[:,2])>4.6
    plant = ~bone&~slate&~broad&(far>9.)&(high[:,1]<7.5)
    # Loose specks and glowing caps out in the grass, away from the stair.
    stair = np.array([83.,-57.]),np.array([61.,-43.])
    along = np.clip(((mid[:,[0,2]]-stair[0])@(stair[1]-stair[0]))/((stair[1]-stair[0])**2).sum(),0,1)[:,None]
    aside = np.linalg.norm(mid[:,[0,2]]-stair[0]-along*(stair[1]-stair[0]),axis=1)
    small = (high-low).max(1)<.9
    plant |= small&(far>11.5)&(aside>5.5)&(high[:,1]<4.2)
    print('court parts',parts,'plants',plant.sum(),'triangles',len(faces),'kept',(~plant[label]).sum())
    return faces[~plant[label]].astype('<u4').tobytes()


root = Path(__file__).resolve().parents[1]
source = root/'art/wetlands/living_wetlands_full.glb'
with source.open('rb') as f:
    f.seek(12)
    size,_ = struct.unpack('<II',f.read(8))
    data = json.loads(f.read(size))
    start = f.tell()+8
    drop = next(i for i,m in enumerate(data['meshes']) if m['name']=='SM_Vegetation')
    prim = data['meshes'][drop]['primitives']
    court = next(m for m in data['meshes'] if m['name']=='SM_RibCourt')['primitives'][0]
    thinned = tidy(f,start,data,court)
    gone = {k for p in prim for k in [*p['attributes'].values(),p['indices']]}
    blob = bytearray(); views = []; accessors = []; index = {}
    for k,a in enumerate(data['accessors']):
        if k in gone:
            continue
        v = dict(data['bufferViews'][a['bufferView']])
        f.seek(start+v.get('byteOffset',0))
        chunk = f.read(v['byteLength'])
        if k==court['indices']:
            chunk = thinned
            v['byteLength'] = len(chunk)
            a = {**a,'count':len(chunk)//4}
        blob += b'\0'*(-len(blob)%4)
        v['byteOffset'] = len(blob)
        blob += chunk
        index[k] = len(accessors)
        accessors.append({**a,'bufferView':len(views)})
        views.append(v)
data['meshes'].pop(drop)
for m in data['meshes']:
    for p in m['primitives']:
        p['attributes'] = {n:index[k] for n,k in p['attributes'].items()}
        p['indices'] = index[p['indices']]
nodes = {}
for i,n in enumerate(data['nodes']):
    if n.get('mesh')!=drop:
        nodes[i] = len(nodes)
assert all('children' not in n for n in data['nodes'])
data['nodes'] = [{**n,'mesh':n['mesh']-(n['mesh']>drop)} if 'mesh' in n else n for i,n in enumerate(data['nodes']) if i in nodes]
for s in data['scenes']:
    s['nodes'] = [nodes[i] for i in s['nodes'] if i in nodes]
data['accessors'],data['bufferViews'] = accessors,views
blob += b'\0'*(-len(blob)%4)
data['buffers'] = [{'byteLength':len(blob)}]
head = json.dumps(data,separators=(',',':')).encode()
head += b' '*(-len(head)%4)
(root/'assets/worlds/wetlands/living_wetlands.glb').write_bytes(
    struct.pack('<4sII',b'glTF',2,28+len(head)+len(blob))+struct.pack('<I4s',len(head),b'JSON')+head+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
