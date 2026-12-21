"""Run blender -b --factory-startup -P tools/pines.py from the project root."""
import bpy, json, random, struct
from collections import defaultdict
from pathlib import Path
from math import sin, cos, hypot, tau, ceil
import numpy as np

bpy.ops.wm.read_factory_settings(use_empty=True)
folder=Path.cwd()/'assets/worlds/island'
src=folder/'island_godot_moved.glb'
with src.open('rb') as f:
    f.seek(12)
    size,_=struct.unpack('<II',f.read(8))
    doc=json.loads(f.read(size))
    start=f.tell()+8
p=doc['meshes'][2]['primitives'][3]
acc=doc['accessors'][p['attributes']['POSITION']]
view=doc['bufferViews'][acc['bufferView']]
vs=np.memmap(src,dtype='<f4',mode='r',shape=(acc['count'],3),
             offset=start+view.get('byteOffset',0)+acc.get('byteOffset',0))
edges={}
for axis in [0,2]:
    for k in (-48,48):
        line=vs[vs[:,axis]==k]
        edges[axis,k]=line[line[:,2-axis].argsort()]

rng=random.Random(310)
U=rng.uniform
homes=[(-83,-77,4),(-104,-63,3),(-96,-9,0),(-83,54,3),(30,88,2),(82,64,5),(100,48,4),(86,-71,7),(14,-94,4)]
def smooth(x):
    t=min(1,max(0,x))
    return t*t*(3-2*t)

# Each of the old river mouths feeds a winding reach. Flat bridgeheads
# use the same zero datum as the three original spans.
def water(x,z):
    if x < -47:
        t=-x-48
        bend=sin(t*.084)*smooth(abs(x+84)/10)*smooth((125+x)/10)
        return min(abs(z+22+6*bend),abs(z-9-5*bend))
    if z>47:
        return abs(x+2.5-9*sin((z-48)*.09)*smooth(abs(z-88)/12)*smooth((125-z)/10))
    return 100

def hill(x,z):
    edge=max(abs(x),abs(z))-48
    axis=0 if abs(x)>abs(z) else 2
    k=(48 if (x if axis==0 else z)>0 else -48)
    line=edges[axis,k]
    h=float(np.interp(z if axis==0 else x,line[:,2-axis],line[:,1]))
    if edge<=0: return h
    d=water(x,z)
    hills=3.6+1.6*sin(.092*x+.032*z)+1.4*cos(.101*z)+.61*sin(.164*x-.112*z)
    hills+=6*smooth((max(abs(x),abs(z))-104)/22)
    for a,b,y in homes:
        hills+=(y-hills)*smooth((20-hypot(a-x,b-z))/10)
    ground=hills*smooth((d-8)/18)-1.12*smooth((4.5-d)/2.3)
    return h+(ground-h)*smooth(edge/19)

def mesh(name,verts,faces,colors=None):
    m=bpy.data.meshes.new(name)
    m.from_pydata([(x,-z,y) for x,y,z in verts],[],[f[::-1] for f in faces])
    if colors is not None:
        m.materials.append(paint)
        attr=m.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        attr.data.foreach_set('color',np.asarray([color(c) for f,c in zip(faces,colors) for _ in f],dtype='f').ravel())
    m.update()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name,m))

verts=[]
faces=[]
ids={}
for x in range(-125,125):
    for z in range(-125,125):
        if -48<=x<48 and -48<=z<48: continue
        f=[]
        for a,b in [(x,z),(x+1,z),(x+1,z+1),(x,z+1)]:
            if (a,b) not in ids:
                ids[a,b]=len(verts)
                verts.append((a,hill(a,b),b))
            f.append(ids[a,b])
        faces.append(f)
mesh('PinesLoam',verts,faces)
# Store trail distance and river proximity on the one-metre terrain grid.
# This leaves the original high-resolution meadow map unchanged.
x,y,z=np.asarray(verts).T
distance=np.full(len(x),1e6)
for path in [
    [(-84,-29),(-84,-53),(-83,-66),(-104,-52),(-112,-86),(-82,-101),(-41,-85),(14,-83),(52,-98),(86,-60)],
    [(-84,-15),(-84,2)], [(-96,-1),(-91,-1),(-84,1)], [(-84,16),(-86,36),(-83,65),(-58,78),(-25,88),(-9.5,88)],
    [(4.5,88),(30,99),(53,86),(82,75),(100,59),(85,27),(87,0),(98,-30),(86,-60)],
    [(-48,-4),(-67,-1),(-84,1)],[(0,-48),(1,-67),(14,-83)],
    [(48,0),(69,6),(87,0)],[(17,48),(19,71),(30,99)],
    [(-31,48),(-40,63),(-58,78)], [(-48,30),(-64,47),(-83,65)]]:
    for (a,b),(c,d) in zip(path,path[1:]):
        s=np.clip(((x-a)*(c-a)+(z-b)*(d-b))/((c-a)**2+(d-b)**2),0,1)
        distance=np.minimum(distance,np.hypot(x-a-s*(c-a),z-b-s*(d-b)))
for a,b,h in homes:
    distance=np.minimum(distance,np.hypot(x-a,np.clip(z-b,3,8 if a==-96 else 11)-(z-b)))
loam=bpy.data.meshes['PinesLoam']
uv=loam.uv_layers.new()
shore=np.array([water(a,b) for a,b in zip(x,z)])
fields=np.stack([np.clip(1.48-.57*distance,0,1),np.clip(2-.22*shore,0,1)],axis=1)
uv.data.foreach_set('uv',fields[[l.vertex_index for l in loam.loops]].astype('f').ravel())

# Shoreline is clipped by the actual terrain.
verts=[];faces=[]
for x,z,w,d in [(-125,-35,77,57),(-20,48,36,77)]:
    for a in range(x,x+w):
        for b in range(z,z+d):
            if water(a+.5,b+.5)>6:continue
            i=len(verts)
            verts.extend([(u,-.16,v) for u,v in [(a,b),(a+1,b),(a+1,b+1),(a,b+1)]])
            faces.append([i,i+1,i+2,i+3])
mesh('PinesBrook',verts,faces)

paint=bpy.data.materials.new('PinePigment')
paint.use_nodes=True
attr=paint.node_tree.nodes.new('ShaderNodeVertexColor')
attr.layer_name='Paint'
paint.node_tree.links.new(attr.outputs[0],paint.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
palette={}
def color(c):
    if c not in palette: palette[c]=[*(v/255 for v in bytes.fromhex(c)),1.]
    return palette[c]
batches=defaultdict(list)
def face(c,*pts,solid=False):
    x,y,z=pts[0]
    key='PineWalls' if solid else f'Grove_{int((x+140)//35)}_{int((z+140)//35)}'
    batches[key].append((c,pts))
def box(x,y,z,w,h,d,c,solid=False):
    base=[(x+i*w/2,y,z+j*d/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    top=[(u,y+h,v) for u,_,v in base]
    for i in range(4): face(c,base[i-1],top[i-1],top[i],base[i],solid=solid)
    face(c,*top,solid=solid)
def cone(x,y,z,r,h,c,n=8):
    ring=[(x+r*cos(tau*i/n),y+U(-.08,.08)*h,z+r*sin(tau*i/n)) for i in range(n)]
    for i in range(n):face(c,ring[i-1],(x,y+h,z),ring[i])

oak='643e31'
def fence(x,z,u,v,base=hill):
    n=ceil(hypot(x-u,z-v)/1.8)
    for i in range(n+1):
        a,b=x+(u-x)*i/n,z+(v-z)*i/n
        y=base(a,b)
        box(a,y-.16,b,.18,1.21,.18,oak)
        cone(a,y+1.05,b,.15,.16,'b87847',4)
        if i:
            for t in (.36,.82):
                for side in (-.05,.05):
                    dx=side if x==u else 0
                    dz=side if z==v else 0
                    face('a66a42',(px+dx,py+t,pz+dz),(a+dx,y+t,b+dz),
                         (a+dx,y+t+.14,b+dz),(px+dx,py+t+.14,pz+dz))
        px,py,pz=a,y,b

# Only fence the outer sides of the original terraces. Never cross a door.
def existing(x,z):
    d=np.square(vs[:,0]-x)+np.square(vs[:,2]-z)
    return float(vs[d.argmin(),1])
for z in (-36,):
    for x in (18,42):
        fence(x,z-5,x,z+6,existing)
    fence(18,z+6,23,z+6,existing)
    fence(38,z+6,42,z+6,existing)

# Stop at the level garden edge, leaving both stairs and paths open.
fence(21,23,21,30,existing)
fence(42,23,42,33,existing)
fence(39,33,42,33,existing)

for index,(x,z,y) in enumerate(homes):
    tile=['963f34','395477','436457'][index%3]
    box(x,y-.28,z,7,3.98,5.6,'edcc94',True)
    box(x,y-.22,z,7.24,.86,5.86,'726e69')
    for s in (-1,1):
        for u in (-3.46,-1.05,1.05,3.46):
            box(x+u,y+.48,z+s*2.83,.21,3.54,.21,oak)
        for t in (.65,3.51):
            box(x,y+t,z+s*2.84,7.29,.21,.23,oak)
        face('f0d7ae',(x-3.5,y+3.7,z+s*2.8),(x+3.5,y+3.7,z+s*2.8),(x,y+6.6,z+s*2.8))
        for j in range(8):
            a=s*j*.52
            b=a+s*.55
            face(tile,(x+a,y+6.68-j*.41,z-3.38),(x+b,y+6.32-j*.41,z-3.38),
                 (x+b,y+6.32-j*.41,z+3.38),(x+a,y+6.68-j*.41,z+3.38))
            box(x+b,y+6.21-j*.41,z,.13,.13,6.82,'523635')
        u=x+s*2.21
        box(u,y+1.52,z+2.85,1.21,1.47,.15,oak)
        for j in (-1,1):
            for k in (1.66,2.29):box(u+j*.26,y+k,z+2.95,.43,.54,.06,'ffbb52')
        box(u,y+1.28,z+3.05,1.64,.3,.44,'935435')
        for j in range(8):cone(u+U(-.7,.7),y+1.58,z+3,.15,U(.18,.39),rng.choice(['609840','ec737c','f8ba57']))
    box(x,y,z+2.85,1.7,2.65,.23,oak)
    box(x,y,z+3.33,2.45,.21,1,'94867b')
    box(x+2,y+4,z-1,.88,2.9,.82,'805249')
    box(x+2,y+6.84,z-1,1.14,.28,1.08,'bf825b')
    for s in (-1,1):
        fence(x+s*6,z-3,x+s*6,z+7)
        fence(x+s*6,z+7,x+s*2,z+7)

road_clearance={key:distance[idx] for key,idx in ids.items()}
for i in range(1650):
    x,z=U(-123,123),U(-123,123)
    if max(abs(x),abs(z))<53 or water(x,z)<6:continue
    if min(hypot(x-a,z-b) for a,b,y in homes)<11:continue
    if (abs(x+84)<4 and z<26) or (abs(z-88)<4 and abs(x)<32):continue
    if abs(abs(x)-85)<3 or abs(abs(z)-86)<3 or min(abs(x),abs(z))<3:continue
    y=hill(x,z)
    if road_clearance.get((round(x),round(z)),0)<3: continue
    if i%3==0:
        h=U(4.5,10.5)
        box(x,y-.65,z,.39,h*.76,.39,oak,True)
        shades=[['184839','23584a','367153','629452'],['1a4351','21615b','378773','74a853'],['294937','466a36','779638','b0b958']]
        for j,c in enumerate(shades[(i//3)%len(shades)]):
            cone(x,y+h*(.23+.14*j),z,h*(.26-.034*j),h*.39,c,9)
            for k in range(4):
                angle=k*tau/4+j*1.6
                r=h*(.15-.021*j)
                cone(x+r*cos(angle),y+h*(.21+.14*j),z+r*sin(angle),r*.73,h*.21,c,5)
    else:
        for j in range(6):
            a,b=x+U(-1,1),z+U(-1,1)
            h=hill(a,b)
            cone(a,h-.09,b,U(.15,.55),U(.31,.78),rng.choice(['56803f','739447','3e7054']),5)
            if j%2:cone(a,h+.31,b,.12,.17,rng.choice(['fbce60','db7396','baa6ed']),5)
# Exposed cliffs below the old floating shelf, split into cullable batches.
for axis in [0,1]:
    for k in (-125,125):
        for j in range(-125,125):
            a,b=(j,k) if axis else (k,j)
            c,d=(j+1,k) if axis else (k,j+1)
            face('58667b',(a,hill(a,b),b),(c,hill(c,d),d),(c,-10,d),(a,-10,b))
            if j%3==0 and water(a,b)>6:
                r=U(1.8,4.7)
                base=hill(a,b)
                top=base+U(.1,2.4)
                rim=[(a+r*cos(i*tau/7),base-1,b+r*sin(i*tau/7)) for i in range(7)]
                cap=[(a+.74*r*cos(i*tau/7),top+U(-.6,.6),b+.74*r*sin(i*tau/7)) for i in range(7)]
                for i in range(7):
                    face(rng.choice(['6b7781','87948e','596778']),rim[i-1],rim[i],cap[i],cap[i-1])
                face('729451',*cap)

for x,z,y in homes:
    for s in (-1,1):
        for t in (1.1,2.1,3.1):
            box(x+s*3.51,y+t,z,.14,.12,5.6,oak)
        box(x+s*3.54,y+1.4,z,.15,1.58,1.58,oak)
        for j in (-1,1):
            for k in (1.56,2.22):box(x+s*3.63,y+k,z+j*.31,.11,.52,.52,'ffcf7e')
        for k in range(6):
            box(x+s*(.21+k*.48),y+5.9-k*.39,z+2.86,.13,.56,.16,oak)
        for j in range(5):
            box(x+s*.65,y+.35+j*.42,z+3.01,.22,.11,.13,'c28b56')
        for j in range(6):
            a,b=x+s*U(3.9,5.5),z+U(3.3,6.1)
            cone(a,y,b,.39,.61,'45844d')
            cone(a,y+.42,b,.19,.3,rng.choice(['fbb743','e66574','d79ad9']))
    box(x,y+6.6,z,.37,.31,7,'553939')
    box(x,y+2.75,z+3.11,2.55,.18,.98,'844a2f')
    box(x,y+4.62,z+2.91,.86,.96,.14,oak)
    box(x,y+4.75,z+3,.54,.67,.1,'ffdd98')

for key,rows in batches.items():
    vertices=[];indices=[];colors=[]
    for c,pts in rows:
        indices.append(list(range(len(vertices),len(vertices)+len(pts))))
        vertices.extend(pts);colors.append(c)
    mesh(key,vertices,indices,colors)
bpy.ops.export_scene.gltf(filepath=str(folder/'pine_vale.glb'),export_format='GLB',export_animations=False,export_vertex_color='ACTIVE')
