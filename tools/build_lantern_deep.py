"""Rebuild from the project root with Python, Shapely 2.1+, NumPy and Pillow."""
from collections import defaultdict
from math import cos, sin, tau, hypot
from pathlib import Path
import json
import random
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely as geo

out = Path("assets/worlds/cave2")
out.mkdir(parents=True, exist_ok=True)
rng = random.Random(827)
u = rng.uniform

# Chamber centres are also the route test destinations. Only the two
# reliquaries have one way in. North and west use the existing road network.
rooms = {
    'north': (0,-115,10), 'west': (-115,0,10),
    'bells': (-98,-93,15), 'gallery': (-54,-88,13),
    'spring': (-5,-73,19), 'kiln': (48,-98,14), 'east': (99,-90,19),
    'crypt': (-85,-47,13), 'throat': (-38,-39,11),
    'crown': (37,-44,17), 'amber': (87,-35,12),
    'garden': (-61,4,20), 'heart': (0,0,23),
    'fork': (51,7,12), 'mirror': (103,9,16),
    'delta': (-99,49,16), 'well': (-43,53,14), 'choir': (12,48,18),
    'vault': (76,52,21), 'hollow': (-87,96,19), 'orchid': (-16,98,19),
    'forge': (42,94,12), 'tomb': (99,103,13),
}
# Width is the full throat diameter before erosion.
paths = [
 ('north','spring',9,(2,-94)), ('west','garden',9,(-91,-5)),
 ('bells','gallery',6,(-80,-82)), ('bells','crypt',7,(-105,-68)),
 ('gallery','spring',7,(-34,-92)), ('gallery','throat',5,(-62,-65)),
 ('spring','kiln',6,(21,-89)), ('kiln','east',8,(69,-80)),
 ('east','amber',6,(108,-59)), ('kiln','crown',5,(54,-69)),
 ('spring','throat',7,(-13,-49)), ('spring','crown',6,(18,-56)),
 ('crypt','garden',7,(-80,-20)), ('throat','garden',6,(-34,-17)),
 ('throat','heart',4.4,(-12,-27)), ('crown','heart',8,(25,-21)),
 ('crown','amber',7,(66,-48)), ('amber','mirror',5,(82,-15)),
 ('garden','heart',7,(-31,11)), ('heart','fork',6,(29,9)),
 ('fork','mirror',7,(75,0)), ('garden','delta',8,(-87,24)),
 ('garden','well',5,(-52,31)), ('heart','choir',6,(4,28)),
 ('fork','vault',5,(58,34)), ('mirror','vault',7,(104,34)),
 ('delta','hollow',6,(-108,73)), ('delta','well',7,(-72,57)),
 ('well','choir',6,(-14,40)), ('choir','vault',7,(40,57)),
 ('hollow','orchid',7,(-58,110),(-40,91)), ('well','orchid',5,(-50,78)),
 ('choir','forge',4.5,(20,78)), ('vault','tomb',6,(106,76)),
]
pools = [(-12,-77,6,9),(-63,-5,9,5),(107,-89,5,6),(10,4,6,8),
         (-95,98,6,7),(68,53,7,11),(6,54,4,3),(-11,106,7,4)]
def oval(x,z,a,b,noise=.11):
    phase=u(0,tau)
    def point(t):
        k=1+noise*(.56*sin(3*t+phase)+.34*sin(5*t)+u(-.35,.35))
        return x+k*a*cos(t),z+k*b*sin(t)
    return geo.Polygon([point(i*tau/32) for i in range(32)])

parts=[oval(x,z,r,r*u(.85,1.08)) for x,z,r in rooms.values()]
trails=[]
for a,b,w,*via in paths:
    line=geo.LineString([rooms[a][:2],*via,rooms[b][:2]])
    trails.append(line)
    parts.append(line.buffer(w/2))
# Round out the outermost chambers to the same 250 m footprint as Flying Islands.
for bounds in [(-3,-118,3,-115),(-118,-3,-115,3),(104,6,118,12),(-19,104,-13,118)]:
    parts.append(geo.box(*bounds).buffer(7))
cave=geo.union_all(parts).buffer(2).buffer(-2).simplify(.24)
ponds=[oval(*p,.15) for p in pools]
pillars=[geo.Point(x+dx,z+dz).buffer(.79,quad_segs=3) for key in ("tomb","forge","bells","north","west") for x,z,_ in [rooms[key]] for dx,dz in ([(0,-4),(0,4)] if key=="west" else [(-4,0),(4,0)])]
land=cave.difference(geo.union_all(ponds+pillars)).simplify(.13).segmentize(1.7)
assert land.geom_type=='Polygon' and sum(g.area>1 for g in geo.get_parts(land.buffer(-1.5)))==1
assert all(land.contains(geo.Point(x,z)) for x,z,_ in rooms.values())
print('Floor', land.bounds, round(land.area))
# A packed mask drives wear, damp moss and contact shadows in the shader.
# Bend the painted tracks around water within the chambers. Keep the
# excavation centre lines unchanged so the outer walls don't move.
bends = {
    ('gallery','spring'): [(-20,-83),(-20,-74),(-15,-66),(-9,-66)],
    ('crypt','garden'): [(-74,-11),(-74,-4),(-70,2)],
    ('heart','fork'): [(2,11),(9,15),(16,13),(20,7)],
    ('fork','vault'): [(66,39),(75,42)],
    ('delta','hollow'): [(-99,84),(-91,89)],
    ('choir','vault'): [(59,57),(62,65),(71,66),(79,60)],
}
for i,(a,b,*_) in enumerate(paths):
    if (a,b) in bends:
        coords = list(trails[i].coords)
        at = 1 if a == "heart" else 2
        coords[at:at] = bends[a,b]
        trails[i] = geo.LineString(coords)
    assert land.covers(trails[i]), (a,b)
def mask(shapes,width=0):
    im=Image.new('L',(2048,2048))
    draw=ImageDraw.Draw(im)
    def uv(line): return [(round(1024+x*8),round(1024+z*8)) for x,z in line.coords]
    for s in shapes:
        if width: draw.line(uv(s),fill=255,width=width)
        else:
            draw.polygon(uv(s.exterior),255)
            for hole in s.interiors: draw.polygon(uv(hole),0)
    return im
bake=Image.merge('RGB',(mask([land]).filter(ImageFilter.GaussianBlur(12)),
                        mask(trails,21).filter(ImageFilter.GaussianBlur(10)),
                        mask(ponds).filter(ImageFilter.GaussianBlur(6))))
bake.save(out/'veins.png')

# Indexed glTF is unnecessary for the split normals of the faceted props.
batches=defaultdict(list)
def tri(name,color,a,b,c):
    # Tile the high-detail decoration for camera frustum culling.
    if name in ('Fronds','Stems','Shale','Caps','Quartz'):
        name += f'_{int((a[0]+160)//32)}_{int((a[2]+160)//32)}'
    batches[name].append((a,b,c,color))
def band(name,color,a,b):
    for i in range(len(a)):
        tri(name,color,a[i-1],b[i-1],b[i])
        tri(name,color,a[i-1],b[i],a[i])

def plane(name,shape,y,color):
    for face in geo.constrained_delaunay_triangles(shape).geoms:
        pts=list(geo.orient_polygons(face,exterior_cw=True).exterior.coords)[:3]
        tri(name,color,*[(x,y,z) for x,z in pts])

# Split the floor so the physics tile index never spans a whole hall.
for x in range(-128,128,8):
    for z in range(-128,128,8):
        tile=land.intersection(geo.box(x,z,x+8,z+8))
        if tile.area: plane('LanternFloor',tile,0,'716582')
plane('Blackstone',geo.box(-160,-160,160,160).difference(cave),.68,'191629')
for pond in ponds: plane('Moonmilk',pond.buffer(.35),-.045,'17decf')

def spire(x,y,z,r,h,color,name='Shale',n=6,lean=0,cap=.15):
    ph=u(0,tau)
    rims=[]
    for ratio,size in [(0,.86),(.63,1),(1,cap)]:
        rim=[]
        for i in range(n):
            angle=ph+tau*i/n
            k=r*size*u(.82,1.13)
            rim.append((x+cos(angle)*k+lean*ratio,y+h*ratio,z+sin(angle)*k))
        rims.append(rim)
    band(name,color,rims[0],rims[1])
    if name in ('Quartz','Sunstone'):
        # Cut a tilted shoulder above the shaft, leaving the seeded layout intact.
        crown = [tuple(a*.56+b*.44 if j==1 else a*.78+b*.22 for j,(a,b) in enumerate(zip(base,tip)))
                 for base,tip in zip(rims[1],rims[2])]
        band(name,color,rims[1],crown)
        band(name,color,crown,rims[2])
    else:
        band(name,color,rims[1],rims[2])
    for i in range(2,n):tri(name,color,rims[2][0],rims[2][i],rims[2][i-1])

def grove(x,y,z):
    for _ in range(rng.randint(3,6)):
        a=u(0,tau)
        h=u(.23,.82)
        X,Z=x+.48*cos(a),z+.48*sin(a)
        spire(X,y,Z,h*.095,h,'e3b888','Stems',5)
        spire(X,y+h*.76,Z,h*.52,h*.5,rng.choice(['ff763c','ffb648','ec467a']),'Caps',8,cap=.38)
    for i in range(14):
        a=u(0,tau)
        dx,dz=cos(a),sin(a)
        h=u(.35,1.08)
        tip=(x+dx*h,y+h*u(.4,1.1),z+dz*h)
        mid=(x+dx*h*.55,y+h*.78,z+dz*h*.55)
        for k in (-.14,.14):
            side=(mid[0]+k*dz,mid[1]-.12,mid[2]-k*dx)
            tri('Fronds','209e86',(x,y,z),side,mid)
            tri('Fronds','83db89',mid,side,tip)

lights = []
def geode(x,y,z,size):
    lights.append([round(x,3),round(y+size*.66,3),round(z,3),round(size,2)])
    for _ in range(6):
        h=size*u(.32,1.22)
        spire(x+u(-.6,.6),y,z+u(-.6,.6),h*.17,h,rng.choice(['55fce7','4cafea','aa71ff']),'Quartz',5,u(-.6,.6),.035)

# Exactly the same perimeter for physics and rendering. Stagger the
# basalt strata away from the floor, leaving the open side unobstructed.
for ring in [land.exterior,*land.interiors]:
    v=list(ring.coords)[:-1]
    pool=geo.Point(v[0]).distance(geo.union_all(ponds))<.2
    low=[];high=[]
    for i,(x,z) in enumerate(v):
        dx,dz=np.subtract(v[(i+1)%len(v)],v[i-1])
        nx,nz=dz/hypot(dx,dz),-dx/hypot(dx,dz)
        if land.contains(geo.Point(x+nx*.08,z+nz*.08)): nx,nz=-nx,-nz
        low.append((x,-.22,z))
        high.append((x,2.4,z))
        if ring.length < 6:continue
        if pool:
            if u(0,1)<.27:grove(x,-.08,z)
            continue
        X,Z=x+nx*.81,z+nz*.81
        h=1.65+.5*sin(x*.32+z*.2)+u(0,1.2)
        spire(X,-.23,Z,.91,h,rng.choice(['40395e','494166','343358','595073']),cap=.72)
        spire(x+nx*1.95,.38,z+nz*1.95,1.48,h+u(.3,1.7),'292742',cap=.66)
        spire(x,-.13,z,u(.25,.57),u(.28,.83),'585275',cap=.56)
        p=u(0,1)
        if p<.088:geode(X,h*.5,Z,u(1.3,3.8))
        elif p<.26:grove(x-nx*.38,.015,z-nz*.38)
        for j in range(3):
            t=u(.32,1.57)
            spire(x-t*nx,-.04,z-t*nz,u(.07,.24),u(.08,.26),'665879',n=4,cap=.49)
    band('Rim','383048',low,high)
    band('Rim','383048',high,low)
# The pool at the crossroads bears a giant split crystal, with satellite
# shards in the side halls. The two blind chambers have amber cairns.
for x,z,r,_ in pools:
    geode(x,-.15,z,6 if x==10 else 3.5)
for key in ('tomb','forge','bells','north','west'):
    x,z,r=rooms[key]
    for side in (-1,1):
        X,Z=(x,z+side*4) if key=='west' else (x+side*4,z)
        spire(X,0,Z,.71,2.6,'6f5660',cap=.76)
        lights.append([X,3.35,Z,0])
        spire(X,2.62,Z,.44,1.36,'ffbf56','Sunstone',6,cap=.06)
        for y in (.22,2.25):spire(X,y,Z,.86,.27,'bf8751',cap=.96)

(out/'lights.json').write_text(json.dumps(lights, separators=(',',':'))+'\n')

# Self-contained binary glTF with linear vertex colours.
doc=dict(asset=dict(version="2.0"),scene=0,scenes=[dict(nodes=[])],
         meshes=[],materials=[],nodes=[],accessors=[],bufferViews=[])
buf=bytearray()
def attr(array,packed=False):
    data=np.asarray(array,dtype='<f4').reshape(-1,3)
    if packed:
        data=np.column_stack((data,np.ones(len(data))))
        data=np.rint(data*255).astype('u1')
    idx=len(doc['accessors'])
    doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=data.nbytes))
    doc['accessors'].append(dict(bufferView=idx,componentType=5121 if packed else 5126,normalized=packed,count=len(data),type='VEC4' if packed else 'VEC3',
                                 min=data.min(0).tolist(),max=data.max(0).tolist()))
    buf.extend(data.tobytes())
    return idx

for idx,(name,faces) in enumerate(batches.items()):
    pos=np.array([f[:3] for f in faces])
    norm=np.cross(pos[:,1]-pos[:,0],pos[:,2]-pos[:,0])
    norm/=np.maximum(1e-10,np.linalg.norm(norm,axis=1)[:,None])
    color=(np.array([list(bytes.fromhex(f[3])) for f in faces])/255)**2.2
    attrs=dict(POSITION=attr(pos),NORMAL=attr(norm.repeat(3,0)),COLOR_0=attr(color.repeat(3,0),True))
    doc['meshes'].append(dict(name=name,primitives=[dict(attributes=attrs,material=idx)]))
    doc['materials'].append(dict(name='Deep_'+name,doubleSided=True,pbrMetallicRoughness=dict(metallicFactor=0)))
    doc['nodes'].append(dict(name=name,mesh=idx))
    doc['scenes'][0]['nodes'].append(idx)
doc['buffers']=[dict(byteLength=len(buf))]
s=json.dumps(doc,separators=(',',':')).encode()
s+=b' '*(-len(s)%4)
with (out/'lantern.glb').open('wb') as f:
    f.write(struct.pack('<4sIII4s',b'glTF',2,28+len(buf)+len(s),len(s),b'JSON'))
    f.write(s)
    f.write(struct.pack('<I4s',len(buf),b'BIN\0'))
    f.write(buf)
