"""Run blender -b --factory-startup -P tools/sobioor.py after sobioor_sand.py."""
import bpy,random,os
from math import *
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(177)
U=random.uniform
path=os.path.abspath('assets/worlds/sobioor/')
palette=dict(basalt='4a3039',earth='903d2e',clay='df8553',bark='542c27',dry='b56336',sand='ffffff',umber='6d3430',brick='a34c32',rose='c9653b',cap='ea9853',gold='ffbd49',obsidian='321e32',jade='16776c',leaf='75ab53',bone='ffe1aa',silk='a31d43',magma='ff4105',sun='ffad24',soul='25ffda')
mats={}
for k,c in palette.items():
    m=bpy.data.materials.new(k)
    mats[k]=m
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    color=[(b/255)**2.2 for b in bytes.fromhex(c)]+[1]
    p.inputs['Base Color'].default_value=color
    if k in ['magma','sun','soul']:
        p.inputs['Emission Color'].default_value=color
        p.inputs['Emission Strength'].default_value=2.8
    if k=='sand':
        t=m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image=bpy.data.images.load(path+'/sand.png')
        m.node_tree.links.new(t.outputs[0],p.inputs['Base Color'])
groups={}
def face(g,c,*verts):
    groups.setdefault(g,[]).append((c,verts))
# The Ashwater cut. World coordinates here, unlike the old 128 m tile.
crossings=(-76,0,76)
def river(z):
    return -87+7*sin(z*.069)+3*sin(z*.149), 4.7+1.3*cos(z*.17)+.6*sin(z*.37)

villages=[(-41,-94),(92,-72),(75,87),(-33,95)]
def height(x,y):
    u,v=x-64,y-64
    edge=max(abs(u),abs(v))-64
    ramp=max(0,min(1,(9-abs(x-106))/5))
    plateau=3*max(0,min(1,(x-73)/7,(49-y)/(7+7*ramp)))
    if edge<=0: return plateau
    fade=min(1,edge/18)
    dunes=1.5+1.1*sin(.12*u+.07*v)+.8*cos(.15*v)+.52*sin(.26*u-.11*v)
    pad=min(hypot(u-a,v-b) for a,b in villages)
    return (1-fade)*plateau+fade*dunes*min(1,max(0,(pad-19)/8),max(0,(abs(u+87)-19)/9))

def tube(a,b,r,s,c,g='Detail',n=8,rot=0):
    a,b=Vector(a),Vector(b)
    w=(b-a).normalized()
    u=Vector((1,0,0)) if abs(w.z)>.999 else w.cross(Vector((0,0,1))).normalized()
    v=w.cross(u)
    ring=[u*cos(2*pi*i/n+rot)+v*sin(2*pi*i/n+rot) for i in range(n)]
    lo=[a+r*d for d in ring];hi=[b+s*d for d in ring]
    for i in range(n):
        face(g,c,lo[i-1],lo[i],hi[i],hi[i-1])
    face(g,c,*lo[::-1]);face(g,c,*hi)
def pillar(x,y,z,r,h,c,g='Stone',s=None,n=8):
    tube((x,y,z),(x,y,z+h),r,s if s!=None else r,c,g,n,pi/n)
def block(x,y,z,w,d,h,c,g='Stone'):
    a=[(x+i*w/2,y+j*d/2,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    b=[(u,v,z+h) for u,v,_ in a]
    for i in range(4): face(g,c,a[i-1],a[i],b[i],b[i-1])
    face(g,c,*b)
def spire(x,y,h):
    z=height(x,y)
    for a,r,b,s,c in [(-.2,.23,.09,.23,'umber'),(.09,.21,.15,.19,'cap'),(.15,.16,.78,.09,'brick'),(.78,.11,.82,.11,'gold'),(.82,.1,1,.002,'gold')]:
        pillar(x,y,z+a*h,r*h,(b-a)*h,c,s=s*h,n=4)
    for j in range(4):
        block(x,y+h*(.098+.009*j),z+h*(.68-.105*j),h*(.03+.02*(j%2)),.04,.04*h,'soul','Detail')
def rock(x,y,r,h):
    z=height(x,y)
    for a,b,w,q,c in [(-1,.35,1,.87,'umber'),(.35,.8,.87,.79,'brick'),(.8,1,.79,.55,'rose')]:
        pillar(x,y,z+a*h,r*w,(b-a)*h,c,s=r*q,n=7)
def arch(x,y,h):
    for i in (-1,1): spire(x+i*4,y,h)
    block(x,y,h*.66,9,1.3,.8,'umber','Detail')
    block(x,y,h*.66+.8,9.3,1.6,.24,'gold','Detail')
    for i in range(-4,5):
        block(x+i*.82,y+.71,h*.66-.8+abs(i)*.13,.77,.13,1.2-abs(i)*.13,'silk','Detail')
def cactus(x,y,h):
    z=height(x,y)
    pillar(x,y,z-.18,.16*h,h,'jade',s=.107*h)
    pillar(x,y,z+h-.18,.11*h,.18,'leaf','Detail',.04)
    for i in (-1,1):
        a=z+U(.22,.55)*h
        tube((x,y,a),(x+i*.31*h,y,a+.08*h),.08*h,.092*h,'jade')
        pillar(x+i*.31*h,y,a,.09*h,.31*h,'jade','Detail',.064*h)
        pillar(x+i*.31*h,y,a+.31*h,.08*h,.13,'silk','Detail',.012)
# Cut the river out of the walkable surface; only the causeways stay solid.
for x in range(-61,189):
    for y in range(-61,189):
        z=y-63.5
        mid,r=river(z)
        if abs(x-63.5-mid)<r and min(abs(z-j) for j in crossings)>4:
            continue
        face('Sand','sand',*((a,b,height(a,b)) for a,b in [(x,y),(x+1,y),(x+1,y+1),(x,y+1)]))
# Preserve the original random stream for the tombs and central camps.
for i in range(0,129,3):
    for side in range(4):
        U(2.5,4); U(2,7)
for x,y in [(52,25),(118,90),(82,41),(94,66),(16,116),(10,9),(115,11),(42,113),(69,49)]:
    for i in range(6): rock(x+U(-2,2),y+U(-2,2),U(.75,2),U(1,5))
# Rows of weathered sun tombs.
for x in (88,93,98,114,119,124):
    y=37+U(-2,2)
    z=height(x,y)
    block(x,y,z,2.4,2.5,.4,'umber')
    block(x,y,z+.4,1.7,1.7,2.3,'brick')
    block(x,y,z+2.7,2,2,.32,'cap')
    pillar(x,y,z+3,1,.9,'gold',s=.02,n=4)
    block(x,y+.86,z+.65,1,.08,1.55,'obsidian','Detail')
    block(x,y+.91,z+1,.18,.05,1,'soul','Detail')
for x in range(70,87,3):
    for y in (7,14): spire(x,y,U(2,4))
for x,y in [(19,69),(47,69),(19,98),(47,98),(14,11),(31,11),(14,28),(31,28),(85,94),(101,86),(104,20),(9,45),(27,48),(40,49)]:
    spire(x,y,7 if x in (19,47) else 4.7)
arch(84,122,7)
arch(33,69,7)
arch(60,7,9)
for i in range(14):
    if i not in (6,7):
        block(20+i*2,69,-.2,1.95,1.8,U(1,2.6),'brick')
        block(20+i*2,69,0,2,2,.35,'cap')
# Horns from the buried leviathan beside the burnt road.
for i in range(6):
    for side in (-1,1):
        def rib(t):
            return (60+side*(5+3*sin(t*pi)-3*t),10+i*2.7+t,6*t*(1-.067*i))
        for j in range(6):
            tube(rib(j/6),rib((j+1)/6),.61-.1*j,.51-.1*j,'bone','Stone' if j<3 else 'Detail',7)
for i in range(50):
    a=i*2*pi/50
    x,y=22.5+18*cos(a),20+16*sin(a)
    if i%6: pillar(x,y,-.15,.42,U(.35,1.1),'umber',s=.32,n=6)
# Solar pit and broken black glass ring
for i in range(15):
    a=i*tau/15
    pillar(22.5+4*cos(a),20+4*sin(a),-.2,.83,U(.8,2.4),'obsidian',s=.5,n=5)
pillar(22.5,20,0,4,.09,'magma','Stone',n=32)
pillar(22.5,20,.09,2.75,.05,'sun','Detail',n=32)
for i in range(27):
    x,y=random.choice([(11,112),(54,28),(79,21),(11,58),(70,114),(115,74),(95,7),(27,106)])
    cactus(x+U(-4,4),y+U(-4,4),U(1.2,3))
# Caravan shelters and pottery at the old waypoint and western crossroads.
def camp(x,y):
    for i in (-1,1):
        for j in (-1,1):
            pillar(x+i*3,y+j*2,0,.135,3.8,'umber')
            pillar(x+i*3,y+j*2,3.7,.22,.52,'gold','Detail',.01)
    for i in range(10):
        a=x-3+i*.6
        c='silk' if i%3 else 'bone'
        for side in (-1,1):
            z=y+side*2.35
            points=[(a,y,4.7),(a,z,3.42),(a+.6,z,3.42),(a+.6,y,4.7)]
            face('Detail',c,*points)
            face('Detail',c,*points[::-1])
            block(a+.3,z,3.05,.59,.07,.38,c,'Detail')
    for i in range(4):
        u=x-2.25+i*.82
        for z,r,h,t,c in [(0,.25,.5,.4,'brick'),(.5,.4,.32,.21,'rose'),(.82,.21,.08,.28,'gold'),(.90,.20,.01,.20,'obsidian')]:
            pillar(u,y+1,z,r,h,c,'Stone',t)
camp(94,84)
camp(10,48)
for x,y in [(98,88),(98,94),(80,104),(88,104),(80,114),(88,114)]:
    spire(x,y,3)
for i in range(17):
    x=79+i*2.8
    if abs(x-106)>6:
        rock(x,46+U(-1,1),U(1.3,2.2),U(.8,2.2))
# Magma emerging from the northern fissure.
for i in range(8):
    pillar(60+sin(i)*.45,2+i*.49,.02,1.65,.05,'magma','Detail')
    pillar(60+sin(i)*.45,2+i*.49,.075,.65,.025,'sun','Detail')
for i in range(4):
    for x in (57.5,62.5):
        rock(x,2+i,.9,1.3)
# The Cinder Scar. A continuous basalt rim encloses the same contour as the melt.
def shore(angle):
    return 1+.17*sin(3*angle+.7)+.13*sin(5*angle)+.075*cos(9*angle)+.035*sin(17*angle)

def lake_distance(x,y):
    u,v=(x-105)/12,(y-109)/8.6
    return hypot(u,v)/shore(atan2(v,u))

def scar():
    rings=[]
    for i in range(112):
        a=tau*i/112
        radius=shore(a)
        def pt(offset,z):
            return (105+cos(a)*(12*radius+offset),109+sin(a)*(8.6*radius+offset),z)
        rings.append([pt(-.12,.13),pt(0,.42),pt(.43,U(.65,1.04)),pt(1,U(.23,.44)),pt(2,-.08)])
    for i,r in enumerate(rings):
        prev=rings[i-1]
        face('Molten','magma',(105,109,.13),prev[0],r[0])
        for j,c in enumerate(['sun','obsidian','basalt','umber']):
            face('Stone',c,prev[j],prev[j+1],r[j+1],r[j])
        if i%3==0:
            x,y,z=r[2]
            pillar(x,y,.04,U(.35,.8),z+U(.1,.95),'basalt','Detail',.24,6)
    for x,y in [(100,107),(108,111),(111,108),(103,115),(96,110)]:
        for i in range(5):
            u,v=x+U(-1,1),y+U(-1,1)
            pillar(u,v,0,.68,U(.43,1.65),'obsidian','Detail',.58,6)

def snag(x,y,h):
    # Crooked sun-bleached trunk with split limbs and exposed roots.
    base=Vector((x,y,height(x,y)))
    def limb(p,a,length,r,tilt,depth):
        q=p+Vector((cos(a)*tilt,sin(a)*tilt,1)).normalized()*length
        tube(p,q,r,r*.62,'bark' if depth else 'dry','Stone' if depth==3 else 'Detail',6)
        if depth:
            limb(q,a+U(2,4),length*.73,r*.66,U(.2,.8),depth-1)
            limb(q,a+U(-1,1),length*.78,r*.58,U(1,2.4),depth-1)
        return q
    a=U(0,tau)
    p=limb(base,a,h*.43,h*.079,.29,3)
    limb(p,a+1.9,h*.31,h*.04,1.3,2)
    for i in range(5):
        a+=tau/5
        tube(base+Vector((0,0,.38)),base+Vector((cos(a),sin(a),-.04)),.23,.055,'bark','Detail',5)

def ruin(x,y,angle):
    # Adobe courses on a dark stone footing, eroded gables and broken vigas.
    z=height(x,y)
    def place(u,v):
        return x+u*cos(angle)-v*sin(angle),y+v*cos(angle)+u*sin(angle)
    def brick(u,v,b,w,d,h,c,g='Detail'):
        a=[(*place(u+i*w/2,v+j*d/2),z+b) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        top=[(px,py,pz+h) for px,py,pz in a]
        for i in range(4): face(g,c,a[i-1],a[i],top[i],top[i-1])
        face(g,c,*top)
        face(g,c,*a[::-1])
    for u,v,count in ([(i,-3,n) for i,n in enumerate([8,8,7,7,6,3,2,5,6],-4)]+
                      [(i,3,n) for i,n in enumerate([7,6,6,0,0,0,5,4,1],-4)]+
                      [(s*4,i,n) for s,wall in [(-1,[8,7,7,7,7]),(1,[5,3,0,0,1])] for i,n in enumerate(wall,-2)]):
        for j in range(count):
            if (u==-4 and v==0 or v==-3 and u==-1) and j in [3,4]: continue
            c='umber' if j==0 else random.choice(['earth','brick','brick','rose'])
            brick(u,v,j*.5-.04,.99,.99,.49,c,'Stone')
        if count:
            brick(u,v,count*.5-.05,1,1,.1,'clay')
    brick(0,3,2.76,5.1,1.12,.33,'bark')
    for v in [-2,-1,1,2]:
        brick(-3.3,v,3.04,U(3.2,4.4),.24,.25,'bark')
    for i in range(32):
        u,v=random.choice([(U(3.4,5.5),U(-2,4)),(U(-3.8,3.8),U(-4.8,-3.3))])
        brick(u,v,-.04,U(.21,.64),U(.17,.43),U(.11,.35),random.choice(['clay','rose','brick']))
    for u,v in [(-3,4),(-2.4,4.3),(-3.1,4.65)]:
        a,b=place(u,v)
        pillar(a,b,0,.2,.39,'earth','Detail',.33)
        pillar(a,b,.39,.33,.24,'rose','Detail',.16)
        pillar(a,b,.63,.18,.07,'clay','Detail')
        pillar(a,b,.7,.13,.01,'obsidian','Detail')

random.seed(51)
scar()
for house in [(108,85,-.37),(74,77,.53),(15,62,-.23),(41,111,.21),(94,20,-.61),(38,32,.41)]:
    ruin(*house)
for x,y in [(104,93),(94,101),(117,97),(71,89),(77,113),(23,106),(49,102),(9,81),(14,73),(45,38),(33,56),(67,49),(85,70),(115,55),(85,26),(115,25),(43,15),(9,19),(114,79),(66,119),(49,72),(94,51)]:
    snag(x,y,U(3.7,6))
    for j in range(2):
        a=U(0,tau)
        u,v=x+cos(a)*2.5,y+sin(a)*2.5
        if lake_distance(u,v)>1.3 and height(u,v)==height(x,y):
            cactus(u,v,U(1,2.35))
for i in range(650):
    x,y=U(3,125),U(3,125)
    if lake_distance(x,y)<1.24: continue
    if 18<x<48 and 65<y<100 or 53<x<65 or abs(y-60)<4 or 78<x<98 and y>82: continue
    z=height(x,y)
    if i%4:
        pillar(x,y,z-.09,U(.13,.41),U(.14,.32),'rose','Detail',.08,5)
    else:
        for j in range(6):
            a=j*tau/6
            tube((x,y,z-.15),(x+.44*cos(a),y+.44*sin(a),z+U(.15,.58)),.11,.005,'leaf','Detail',4)
# Skull Disco: brass concentric tracks, turquoise tesserae and an ivory death mask.
for j,(r,c) in enumerate([(10,'umber'),(9.7,'gold'),(9.4,'obsidian'),(7.9,'soul'),(7.78,'obsidian')]):
    pillar(33,84,.012+.01*j,r,.012,c,'Detail',n=48)
for j in range(32):
    a=j*tau/32
    pillar(33+8.7*cos(a),84+8.7*sin(a),.04,.45,.04,'gold' if j%4 else 'soul','Detail',n=4)
for j,row in enumerate(['...#####...','.#########.','###########','###########','##..###..##','#....#....#','##..###..##','.####.####.','..##...##..','...#####...','...#.#.#...']):
    for i,v in enumerate(row):
        if v=='#':block(28+i,79+j,.06,.95,.95,.04,'bone','Detail')
# Broken basalt levees and paired brass beacons at each crossing.
random.seed(752)
for z in range(-125,125):
    mid,r=river(z+.5)
    x,y=mid+64,z+64
    if min(abs(z+.5-j) for j in crossings)<4:
        continue
    face('Molten','magma',(x-r-2,y,-.19),(x+r+2,y,-.19),(x+r+2,y+1,-.19),(x-r-2,y+1,-.19))
    for side in (-1,1):
        a=x+side*r
        pillar(a,y+.5,-.51,1.08,U(.82,1.26),'basalt',s=.65,n=6)
        pillar(a-side*.58,y+.5,-.22,.55,U(.31,.53),'obsidian','Detail',.35,5)
        if random.random()<.19:
            pillar(a+side*.49,y,-.3,.51,U(1.2,2.4),'obsidian','Detail',.12,5)
for z in crossings:
    mid,r=river(z)
    for side in (-1,1):
        for end in (-1,1):
            a,b=mid+64+end*(r+3),64+z+side*3.7
            spire(a,b,4.7)
            pillar(a,b,4.6,.24,.62,'sun','Detail',.02)
        block(mid+64,z+64+side*3.7,0,2*r+4,.45,.64,'basalt')
        block(mid+64,z+64+side*3.7,.64,2*r+4,.51,.11,'gold','Detail')

# Adobe caravan villages. Recessed doors, parapets, shaded stalls and
# turquoise glazed cupolas on the wind towers.
def lodge(x,y,h):
    block(x,y,-.2,7,5,h+.2,'earth')
    block(x,y,h-.28,7.5,5.5,.4,'clay','Detail')
    for s in (-1,1):
        block(x+s*3.36,y,h,.35,5,.65,'brick','Detail')
        block(x,y+s*2.35,h,7,.35,.65,'brick','Detail')
        for u in (-2.35,2.35):
            block(x+u,y+s*2.52,1.8,.89,.1,1.15,'umber','Detail')
            block(x+u,y+s*2.59,1.93,.62,.05,.86,'sun','Detail')
            block(x+u,y+s*2.64,1.88,.09,.07,1,'bark','Detail')
        for u in range(-3,4):
            block(x+u,y+s*2.6,h-.48,.16,.71,.18,'bark','Detail')
    block(x,y+2.55,0,1.64,.18,2.55,'bark','Detail')
    for i in range(8):
        block(x+(i-3.5)*.57,y+3.68,2.78,.57,2.48,.13,'silk' if i%2 else 'cap','Detail')
    for s in (-1,1):
        pillar(x+s*2.16,y+4.77,0,.09,2.86,'bark','Detail')
    for i,(r,t) in enumerate([(1.97,1.94),(1.94,1.73),(1.73,1.32),(1.32,.72),(.72,.12)]):
        pillar(x,y,h+.42*i,r,.42,'jade','Detail',t,14)
    pillar(x,y,h+2,.16,1.24,'gold','Detail',.02)
for i,(u,v) in enumerate(villages):
    x,y=u+64,v+64
    lodge(x-8,y-7,4.6+i*.43)
    lodge(x+7,y-9,3.8)
    ruin(x+9,y+8,.18+i*.26)
    spire(x-11,y+7,7)
    for k in range(5):
        cactus(x-6+k*.78,y+7+sin(k),U(1.2,2.5))
    if i%2: snag(x+14,y,4.9)

for i in range(-125,126,4):
    for u,v in [(i,-127),(i,127),(-127,i),(127,i)]:
        rock(u+64,v+64,U(2.3,3.5),U(3,8))
for i in range(390):
    u,v=U(-120,120),U(-120,120)
    if max(abs(u),abs(v))<69 or abs(u-river(v)[0])<10: continue
    if min(hypot(u-a,v-b) for a,b in villages)<18: continue
    if min(abs(v-j) for j in crossings)<5 or abs(u+110)<4: continue
    x,y=u+64,v+64
    if i%7==0: snag(x,y,U(2.4,5))
    elif i%3==0: cactus(x,y,U(1.4,3.6))
    else: rock(x,y,U(.62,2.9),U(1.2,6))
    for k in range(4):
        a,b=x+U(-2,2),y+U(-2,2)
        pillar(a,b,height(a,b)-.14,U(.19,.62),U(.21,.62),'rose','Detail',.14,5)

for g,faces in groups.items():
    mesh=bpy.data.meshes.new(g)
    verts=[];indices=[];colors=[]
    for c,vs in faces:
        if c not in colors:colors.append(c)
        indices.append(list(range(len(verts),len(verts)+len(vs))))
        verts.extend((x-64,64-y,z) for x,y,z in vs)
    mesh.from_pydata(verts,[],indices)
    for c in colors:mesh.materials.append(mats[c])
    for p,(c,_) in zip(mesh.polygons,faces):p.material_index=colors.index(c)
    if g=='Sand':
        uv=mesh.uv_layers.new()
        for loop in mesh.loops:
            x,y,z=verts[loop.vertex_index]
            uv.data[loop.index].uv=(x/128+.5,y/128+.5)
    obj=bpy.data.objects.new(g,mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=.0001)
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.select_set(False)
bpy.ops.export_scene.gltf(filepath=path+'/sobioor.glb',export_format='GLB',export_animations=False)
