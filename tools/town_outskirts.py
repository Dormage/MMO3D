"""Rebuild Greenmarch and its matching walk surface. Run python3 tools/town_outskirts.py."""
import json
import struct
import numpy as np
from scipy.interpolate import CubicSpline, LinearNDInterpolator
from scipy.ndimage import maximum_filter1d
from scipy.spatial import cKDTree, Delaunay
from town_gardens import ROOT, geometry
import greenmarch_art as art

rng = np.random.default_rng(413)
clip = lambda a: np.clip(a, 0, 1)
doc = dict(asset=dict(version="2.0"), scenes=[dict(nodes=[])], nodes=[], meshes=[],
           bufferViews=[], accessors=[], scene=0)
blob = bytearray()


def buffer(data, kind):
    a = np.asarray(data, '<u4' if kind == 'SCALAR' else '<f4')
    i = len(doc['accessors'])
    doc['bufferViews'].append(dict(buffer=0, byteOffset=len(blob), byteLength=a.nbytes))
    blob.extend(a.tobytes())
    doc['accessors'].append(dict(bufferView=i, count=len(a), type=kind,
                                 componentType=5125 if kind == 'SCALAR' else 5126,
                                 min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist()))
    return i


def mesh(name, v, f, colors=None, normals=None):
    v, f = np.asarray(v), np.asarray(f)
    attrs = dict(POSITION=buffer(v, 'VEC3'))
    if colors is not None:
        if normals is None:
            normals = art.smooth_normals(v, f)
        attrs.update(NORMAL=buffer(normals, 'VEC3'), COLOR_0=buffer(clip(colors), 'VEC3'))
    if name.startswith('Landmark_Hive'):
        # The bee shader uses a constant phase per insect.
        phase = np.repeat(np.linspace(0,1,15,endpoint=False),len(v)//15)
        attrs['TEXCOORD_0'] = buffer(np.c_[phase,phase], 'VEC2')
    i = len(doc['nodes'])
    doc['scenes'][0]['nodes'].append(i)
    doc['nodes'].append(dict(name=name, mesh=i))
    doc['meshes'].append(dict(name=name, primitives=[dict(attributes=attrs, indices=buffer(f.flatten(), 'SCALAR'))]))


# Radial envelope of the existing diorama. Tuck the turf under the cliff lip.
ground = dict(geometry())['Ground'][0][:, [0, 2]]
angle = lambda p: np.mod(np.arctan2(p[:, 1], p[:, 0])*90/np.pi, 180).astype(int)
rim = np.zeros(180)
np.maximum.at(rim, angle(ground), np.linalg.norm(ground, axis=1))
rim = maximum_filter1d(rim, 9, mode='wrap')
assert rim.min() > 35, rim.min()


def outside(p):
    return np.linalg.norm(p, axis=1)-rim[angle(p)]


# Trails follow the foot of the ridge and skirt the two lakes.
paths = []
for knots in [
    [(-46,0),(-57,0),(-73,2),(-85,-3),(-97,10),(-114,14)],
    [(-73,2),(-69,-24),(-73,-48),(-86,-69),(-68,-81),(-44,-72),
     (-20,-80),(15,-84),(42,-73),(58,-54),(82,-42),(84,-22),(72,-3)],
    [(46,0),(57,0),(72,-3),(94,-5),(112,-16)],
    [(-85,-3),(-76,26),(-88,55),(-68,81),(-43,85),(-10,102),
     (27,94),(52,82),(69,68),(65,45),(60,23),(72,-3)],
    [(69,68),(95,80),(106,99),(117,106)]]:
    paths.extend(CubicSpline(range(len(knots)), knots)(np.linspace(0,len(knots)-1,150*len(knots))))
roads = cKDTree(paths)
clearings = cKDTree([(-73,2),(-86,-69),(15,-84),(72,-3),(-88,55),
                     (-10,102),(95,80),(-114,14),(82,-42),(112,-16)])
sites = cKDTree([(-64,-5),(-97,-4),(15,-90),(-86,-75),(95,73)])
# Prop centres, clearance radii and facing. Keep the same holes on both maps.
props = [("camp_tent",-97,-8,2.4,0),("camp_crate_specimens",-94,-4,.56,-.4),
         ("camp_crate_supply",-100,-5,.56,.4),("camp_crate_tools",-100,-3,.5,.5),
         ("beehive_trio",12,-91,1.14,.28),("beehive_trio",18,-92,1.14,-.38),
         ("study_table",-65,-5,.53,0),("stool",-66.5,-5,.24,0),
         ("Face",-86,-78,2.55,0),
         ("sawmill_yard",95,71,1.76,0),("MillPost",92,71,.86,0),
         ("MillPost",97,71,.54,0),("MillPost",95,75.4,1.02,0),
         ("MillPost",95,73.25,.66,0),("MillPost",98.25,74.25,.52,0)]


def shore(points):
    x,z = points.T
    a = np.minimum.reduce([np.hypot((x-u)*sx,(z-w)*sz)-r for u,w,sx,sz,r in
                           [(97,34,.81,1,18),(87,48,1,1,9),(105,22,1,1,12),
                            (-15,71,.7,1,12),(2,76,1,1,9)]])
    return a+1.3*np.sin(.27*x+.14*z)+.8*np.sin(.35*z-.12*x)


def ridge(points):
    x,z = points.T
    return np.maximum.reduce([np.maximum(0, height-np.hypot(x-u,z-w)*slope)
                              for u,w,height,slope in [(-108,-99,32,1.08),(-93,-93,22,1.25),
                              (-80,-103,17,.84),(-120,-78,18,.83),(-59,-113,23,.94),
                              (-99,-124,25,.82),(-86,-86,10,1.21)]])


def orchard(points):
    return np.linalg.norm(points-[15,-90],axis=1)


centers = cKDTree(rng.uniform(-128, 128, (66, 2)))
p = rng.uniform(-151, 151, (17000, 2))
border = np.abs(p).max(1) > 125
forest = (p[:,0]>68) & (p[:,1]>40) & (p[:,0]+p[:,1]>135)
keep = ((shore(p)>1.8) & (ridge(p)<.2) & (sites.query(p)[0]>9)
        & (outside(p) > 6) & (roads.query(p)[0] > 6) & ((clearings.query(p)[0] > 11) | (orchard(p)<23))
        & ((centers.query(p)[0] < 13) | border | forest | (orchard(p)<23) | (rng.random(len(p)) < .07)))
spots = []
grid = {}
for x, z in p[keep]:
    i, j = int(x//5), int(z//5)
    if any((x-a)**2+(z-b)**2 < 24 for u in range(i-1, i+2) for w in range(j-1, j+2)
           for a, b in grid.get((u, w), [])):
        continue
    grid.setdefault((i, j), []).append((x, z))
    spots.append((x, z))
spots.append((-64,-6.8))
spots = np.array(spots)
trees = cKDTree(spots)
rock = rng.random(len(spots)) < np.where(spots[:, 1] < -65, .36, .14)
rock[-1] = False
scale = np.where(rock, rng.uniform(.65, 1.95, len(spots)), rng.uniform(4.4, 10, len(spots)))
radius = np.where(rock, .89*scale, .042*scale)
blossom = (~rock) & (orchard(spots)<24)
oak = (~rock) & ~blossom & (rng.random(len(spots)) < .16)
oak[-1] = True
scale[oak|blossom] *= .76
scale[-1] = 6.5
radius[oak|blossom] = scale[oak|blossom]*.06
anchors = np.vstack([spots, [[u,w] for _,u,w,_,_ in props]])
holes = np.r_[radius, [r for _,_,_,r,_ in props]] + .37
blockers = cKDTree(anchors)

# Sample more densely at the tracks, trunks and town perimeter.
p = np.mgrid[-157:158, -157:158].reshape(2, -1).T
p = p[((p % 2 == 0).all(1)) | (roads.query(p)[0] < 4) | (abs(outside(p)) < 4) | (abs(shore(p))<4)]
p = p + rng.uniform(-.29, .29, p.shape)
d, idx = blockers.query(p)
theta = np.arange(8)*np.pi/4
rings = anchors[:, None, :] + holes[:, None, None]*np.stack([np.sin(theta), np.cos(theta)], axis=1)
p = np.vstack([p[d > holes[idx]+.28], rings.reshape(-1, 2)])
tri = Delaunay(p)
x, z = p.T
dist = roads.query(p)[0]
edge = abs(p).max(1)
h = (2.3*np.sin(x*.056)*np.cos(z*.047)+1.4*np.sin(z*.09+x*.034)
     + .38*np.sin(z*.23)*np.sin(x*.17))
h *= clip(outside(p)/28)*(.55+.45*clip(dist/14))
h += clip((edge-124)/32)*(14+5*np.sin(x*.11+z*.07))-.105
bank = shore(p)
peak = ridge(p)
h = h*clip(bank/11) + np.clip(bank*.24,-2.5,1.3)*(1-clip(bank/11))
h += peak*(1+.055*np.sin(x*.65)*np.cos(z*.75))
h *= clip((sites.query(p)[0]-8)/6)
v = np.c_[x, h, z]
f = tri.simplices[:, ::-1]
mid = p[f].mean(1)
t = clip(.48+.25*np.sin(x*.19+z*.13)+.23*np.cos(x*.087-z*.21)+rng.normal(0,.055,len(x)))[:, None]
# Red = meadow variation, green = ridge, blue = orchard. Preserve RNG
# sequence for the unchanged spawn layout and collision radii.
rng.normal(size=len(x))
colors = np.c_[t, clip(peak/5), clip((25-orchard(p))/12)]
water = f[bank[f].min(1)<0]
ids, local = np.unique(water,return_inverse=True)
mesh("Lakes",np.c_[x[ids],np.zeros(len(ids)),z[ids]],local.reshape(-1,3),
     np.repeat(clip(-bank[ids,None]/6),3,axis=1))
# Match normals across render sections. Do not retriangulate the floor.
surface = f[outside(mid)>-4]
# Use the original indexed floor independently of render batching. Separate
# render AABBs quantize shared edges differently during the glTF import.
mesh('PastureCollider',v,surface,colors)
normals = art.smooth_normals(v,surface)
tile = np.floor(v[surface].mean(1)[:,::2]/48).astype(int)
for idx, key in enumerate(np.unique(tile,axis=0)):
    ids, local = np.unique(surface[np.all(tile==key,axis=1)],return_inverse=True)
    mesh('Pasture_%03d'%idx, v[ids], local.reshape(-1,3), colors[ids], normals[ids])
d, idx = blockers.query(mid)
nav = f[(bank[f].min(1)>.25) & (peak[f].max(1)<.45) & (outside(mid) > .35) & (abs(mid).max(1) < 124) & (d > holes[idx]*.92)]
for s in [-1, 1]:
    n = len(v)
    v = np.vstack([v, [[s*a, -.05, b] for a in [47, 59] for b in [-1.25, 1.25]]])
    nav = np.vstack([nav, n+np.array([[0,1,2],[2,1,3]])[:, ::s]])
# Anchor the Recast grid to the original town bake. Changing the grid origin
# by even a few centimetres can close the narrow north market passage.
origin = v[nav].min((0,1))
for axis,target in enumerate([-125.45064, -4.127064, -125.387848]):
    v[:,axis] += (target-origin[axis])*clip(1-(v[:,axis]-origin[axis])/2)
mesh('NAV_Greenmarch', v, nav)
height = LinearNDInterpolator(tri, h)
items = []
def place(name, points, scales, radii):
    for (x,z), y, size, r in zip(points, height(points), scales, radii):
        items.append([name, *np.round([x,y,z,size,r,rng.uniform(0,6.28)], 3)])


for mask, name in [(rock, 'Granite'), (~(rock|blossom|oak), 'Fir'), (oak,'Oak'), (blossom,'Cherry')]:
    place(name, spots[mask], scale[mask], radius[mask])
p = rng.uniform(-125,125,(5500,2))
p = np.vstack([p,rng.normal([15,-90],9,(1050,2))])
p = p[(np.linalg.norm(p-[95,73],axis=1)>5) & (shore(p)>.2) & (ridge(p)<.1) & (blockers.query(p)[0]>1.3) & (outside(p)>2) & (roads.query(p)[0]>2.5) & (trees.query(p)[0]>1.4)]
for name, group in [('Bloom',p[orchard(p)>22]),('Wildflower',p[orchard(p)<=22])]:
    place(name,group,rng.uniform(.55,1.35,len(group)),np.zeros(len(group)))
for name,u,w,r,yaw in props:
    items.append([name,u,0,w,1,r,yaw])
art.paint_field(ROOT, items, paths, shore)
art.plant(items, height, roads, shore, ridge, outside)
(ROOT/'greenmarch.json').write_text('['+',\n'.join(map(json.dumps,items))+']\n')
art.models(mesh)
art.landmarks(mesh, height)
verts, faces, tint = [], [], []
# Hexagonal granite columns with tilted strata and chipped shoulders.
# The central facet meets the board at world Z -75.50.
def column(x,z,w,d,height):
    for level in range(5):
        ring = len(verts)
        for k in range(6):
            a = (k+.5)*np.pi/3
            r = [1,1,.97,.86,.54][level]
            y = [-1,1.4,3.1,4.2,5][level]*height/5
            y += .19*np.sin(k+level)+rng.uniform(-.17,.17)
            verts.append((x+w*r*np.sin(a),y,z+d*r*np.cos(a)))
            tint.append(np.array([.324,.312,.313])*rng.uniform(.75,1.16)*(1+level*.09))
            u,b=ring+k,ring+(k+1)%6
            if level: faces.extend([(u-6,b-6,u),(b-6,b,u)])
    for k in range(1,5):
        faces.append((ring,ring+k,ring+k+1))
column(0,.84,1.55,1.95,6.1)
for side in (-1,1):
    column(side*1.52,.38,.84,1.65,4.8+side*.64)
    column(side*1.47,1.62,.65,.71,1.6+side*.38)
    column(side*2.08,-.46,.65,1.1,3.4)
    column(side*.94,-.94,1.44,1.65,7.3+side)
# Split normals for crisp fractures.
verts = np.array(verts)[faces].reshape(-1,3)
tint = np.array(tint)[faces].reshape(-1,3)
faces = np.arange(len(verts)).reshape(-1,3)
mesh("Face", verts, faces, tint)

doc['buffers'] = [dict(byteLength=len(blob))]
data = json.dumps(doc).encode()
data += b' '*(-len(data)%4)
(ROOT/'greenmarch.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(data)+len(blob),len(data),b'JSON')
                                   +data+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
print(len(spots),len(items),len(nav))
