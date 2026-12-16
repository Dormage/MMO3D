"""Blender 5, run in background with --factory-startup. PyreHerald of Sobioor."""
import bpy,bmesh,random,numpy as np
from mathutils import Vector as V,Euler
from pathlib import Path
from math import *
root=Path(__file__).resolve().parents[1]
art=root/'art/pyre_herald'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='pyre_herald'
out=root/'assets/models/monsters/pyre_herald.glb'
scene=bpy.data.scenes.new('PyreHerald')
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
rng=random.Random(67)
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0,mineral=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
    mats.append(m)
    return len(mats)-1
rock=mat('Obsidian','322733')
lip=mat('Ash','54414a')
seam=mat('Slag','1e1724')
red=mat('Scoria','753334')
bone=mat('Fossil','e4b581')
shadow=mat('Ancient horn','a16a49')
lava=mat('Mantle','ff4204',glow=2.2)
hot=mat('Sulphur','ffb717',glow=4)
verts=[]; faces=[]; ids=[]; weights={}; joints={}; smooth=[]
def joint(name,p,parent=None):
    global part
    part=name
    joints[name]=(V(p),parent)
    weights[name]=[]
def vert(p,bone=None):
    k=len(verts)
    verts.append(V(p))
    b=bone or part
    if isinstance(b,str): weights[b].append((k,1.))
    else:
        for j,w in b.items(): weights[j].append((k,w))
    return k
def face(indices,m,soft=False):
    faces.append(indices); ids.append(m); smooth.append(soft)
def tube(points,radii,m,N=10,axis=(1,0,0),bones=None,soft=True):
    # Parallel transport the section frame to keep the tail and curving horns continuous.
    p=list(map(V,points))
    a=V(axis)
    for i,c in enumerate(p):
        t=(p[min(i+1,len(p)-1)]-p[max(0,i-1)]).normalized()
        if abs(a.dot(t))>.995: a=t.orthogonal()
        a=(a-t*a.dot(t)).normalized()
        b=t.cross(a)
        r=radii[i]
        x,y=r if isinstance(r,tuple) else (r,r)
        row=[vert(c+a*x*cos(j*tau/N)+b*y*sin(j*tau/N),bones[i] if bones else None) for j in range(N)]
        color=m[max(i-1,0)] if isinstance(m,list) else m
        if not i: face(row[::-1],color)
        else:
            for j in range(N):
                face([prev[j-1],prev[j],row[j],row[j-1]],color,soft)
        prev=row
    face(row,color)
def stone(p,r,rot=(0,0,0),m=rock,chip=True):
    # Offset octagonal courses, with chipped corners and a tight lower bevel.
    R=Euler(tuple(map(radians,rot))).to_matrix()
    sides=[(-.66,-1),(.56,-1),(1,-.58),(1,.54),(.55,1),(-.59,1),(-1,.52),(-1,-.56)]
    for i,(z,width) in enumerate([(-1,.56),(-.65,.91),(.19,1),(.77,.85),(1,.54)]):
        row=[]
        for a,b in sides:
            shift=lambda: rng.uniform(-.082,.082)
            row.append(vert(V(p)+R@V(((width*a+shift())*r[0],(width*b+shift())*r[1],(z+shift()*(abs(z)<1))*r[2]))))
        if i==0: face(row[::-1],m)
        else:
            for j in range(8):
                color=lip if chip and i==4 and rng.random()<.54 else m
                face([prev[j-1],prev[j],row[j],row[j-1]],color)
        prev=row
    face(row,m)
def spike(a,b,r,m=rock):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.32),b],[r,r*.83,.004],m,6,soft=False)

# A glowing ellipsoid under individually extruded, chipped crust plates.
def crust(p,size,n=10,k=6):
    def point(a,t):
        return V((cos(a)*sin(t),sin(a)*sin(t),cos(t)))
    def world(v):
        return V(p)+V(tuple(x*y for x,y in zip(v,size)))
    rows=[]
    for i in range(k+1):
        row=[]
        for j in range(n):
            t=(i+(rng.uniform(-.22,.22) if 0<i<k else 0))*pi/k
            row.append(point((j+i*.38+rng.uniform(-.16,.16))*tau/n,t))
        rows.append(row)
    for i in range(k):
        for j in range(n):
            vs=[rows[i][j-1],rows[i+1][j-1],rows[i+1][j],rows[i][j]]
            if i==0:vs.pop()
            if i==k-1:vs.pop(1)
            face([vert(world(v*.97)) for v in vs],lava)
            mid=sum(vs,V())/len(vs)
            def ring(scale,r):
                return [vert(world(mid.lerp(v,scale)*r)) for v in vs]
            low=ring(.85,.91)
            edge=ring(.86,1.035)
            top=ring(.69,rng.uniform(1.09,1.18))
            for h in range(len(vs)):
                face([low[h-1],low[h],edge[h],edge[h-1]],red)
                face([edge[h-1],edge[h],top[h],top[h-1]],lip if h==0 else rock)
            face(top,rng.choice([rock,rock,seam]))
            face(low[::-1],seam)

def mask(x,y,z,r):
    def at(a,b,c):return (x+r*a,y+r*b,z+r*c)
    stone(at(0,0,.1),(.305*r,.23*r,.33*r),m=bone,chip=False)
    stone(at(0,-.12,-.13),(.19*r,.17*r,.17*r),m=bone,chip=False)
    for s in [-1,1]:
        stone(at(.15*s,-.22,.07),(.146*r,.052*r,.098*r),(0,-s*28,0),seam,False)
        stone(at(.15*s,-.27,.063),(.075*r,.026*r,.032*r),(0,-s*28,0),hot,False)
        spike(at(.04*s,-.25,.13),at(.44*s,-.16,.39),.093*r,bone)
        spike(at(.25*s,-.15,-.02),at(.16*s,-.28,-.38),.079*r,bone)
        spike(at(.07*s,-.21,-.19),at(.065*s,-.25,-.39),.058*r,bone)
    spike(at(0,-.298,-.14),at(0,-.298,-.02),.055*r,seam)

cloth=mat('Burnt pennant','942d20')
mats[cloth].use_backface_culling=False
cord=mat('Binding','43221a')
glass=mat('Garnet','be2417',glow=.52)

def crystal(p,v,r):
    a,d=V(p),V(v)
    tube([a,a+.34*d,a+.74*d,a+d],[r*.71,r,r*.68,.003],[seam,glass,lava],5,soft=False)
    for k in (-8,-11,-13): ids[k]=red

joint('Root',(0,0,1.26))
spike((0,0,1.66),(0,0,.24),.495,lava)
for i in range(7):
    a=tau*i/7
    spike((.29*cos(a),.29*sin(a),1.63),(.115*cos(a),.115*sin(a),.37+.14*(i%3)),.25)
joint('Shards',(0,0,.69),'Root')
for i in range(7):
    a=tau*i/7
    spike((.59*cos(a),.59*sin(a),.53+.15*(i%2)),(.48*cos(a),.48*sin(a),.14+.09*(i%3)),.097)
joint('Chest',(0,0,1.54),'Root')
crust((0,.062,2.38),(.77,.45,.82),9,5)
crust((0,.02,1.74),(.55,.38,.55),8,4)
for i in range(6):
    stone((0,.47,1.65+.242*i),(.15,.115,.18),(0,0,45),bone,False)
    spike((0,.5,1.72+.24*i),(0,.74,1.4+.24*i),.12,bone)
for s in (-1,1):
    for i in range(3):
        z=2.86-i*.31
        tube([(0,.51,z),(.46*s,.38,z-.1),(.72*s,.04,z-.31)],[.085,.076,.02],bone,6,soft=False)
    tube([(.25*s,.07,3.04),(.51*s,-.2,2.87),(.58*s,-.46,2.53)],[.133,.096,.008],bone,6,soft=False)
    spike((s*.48,0,1.64),(s*.83,-.06,.83),.206)
    spike((s*.6,0,1.29),(s*.81,0,1.8),.16)
    # The two arcs begin behind the scapulae, independently of the skull.
    arc=[(.48,.26,2.64),(1.04,.43,3.02),(1.32,.42,3.49),(1.24,.39,3.98),(.82,.36,4.43),(.36,.33,4.66)]
    pts=[V((s*x,y,z)) for x,y,z in arc]
    tube(pts,[.23,.174,.133,.122,.098,.003],bone,8,soft=False)
    for i in range(1,5):
        d=(pts[i+1]-pts[i-1]).normalized()
        r=.198-.018*i
        tube([pts[i]-.11*d,pts[i],pts[i]+.11*d],[r*.82,r*1.14,r*.85],shadow,7,soft=False)
        for t in [-.05,.01,.062]:
            a=pts[i]+d*t
            tube([a-d*.023,a+d*.021],[r*1.17,r*1.15],cord,9)
    spike(pts[2],(s*1.55,.36,3.23),.129,bone)
    spike(pts[4],(s*.69,.34,4.84),.091,bone)
    # Double-sided ragged cloth, with strips of different lengths.
    path=[]
    for i in range(25):
        t=i/24
        path.append(V((s*.82*t,.33+.028*sin(19*t),4.01+.42*t*t)))
    tube(path,[.02]*25,cord,5)
    joint('Banner'+str(s),pts[4],'Chest')
    prev=None
    for i,a in enumerate(path):
        t=i/24
        drop=.13+.63*t**4+.07*sin(33*t)+rng.uniform(-.055,.065)
        if i in (5,16,21): drop=.024
        edge=[vert(a),vert(a+V((.04*s,.07*sin(21*t),-drop)))]
        if prev:
            f=prev+edge[::-1]
            face(f,cloth)
        prev=edge
    joint('Arm'+str(s),(s*.81,0,2.76),'Chest')
    crust((s*.99,0,2.71),(.422,.42,.361),8,4)
    for j in range(3):
        crystal((s*(.86+.15*j),.02,2.83),(s*(.1+.2*j),.04,.48+.14*(j==1)-.116*j),.127)
    spike((s*1.05,0,2.66),(s*1.62,-.09,2.61),.3)
    crust((s*1.18,0,2.36),(.24,.26,.4),7,4)
    joint('Wrist'+str(s),(s*1.29,0,2.06),'Arm'+str(s))
    crust((s*1.44,-.11,1.81),(.236,.252,.436),7,4)
    tube([(s*1.36,-.22,2.22),(s*1.47,-.37,1.78),(s*1.59,-.3,1.49)],[.016,.134,.066],bone,6,soft=False)
    crystal((s*1.57,-.1,1.85),(s*.26,-.19,-.77),.207)
    crystal((s*1.57,-.04,1.72),(s*.18,.04,.39),.104)
    for j in [-1,0,1]:
        x=s*(1.51+.105*j)
        tube([(x,-.21,1.53),(x,-.33,1.27),(x-s*.05,-.36,1.09),(x-s*.123,-.31,1.03)],[.088,.069,.042,.005],rock,6,soft=False)
joint('Skull',(0,0,3.02),'Chest')
tube([(0,0,2.81),(0,-.04,3.33)],[.23,.19],red)
mask(0,-.245,3.36,1.14)
spike((0,-.43,3.19),(0,-.56,2.85),.089,bone)
spike((0,-.39,3.59),(0,-.35,3.98),.139,bone)
for s in (-1,1):
    spike((s*.17,-.37,3.58),(s*.26,-.26,3.84),.086,bone)
    spike((s*.29,-.16,3.53),(s*.58,-.16,3.37),.138,bone)
joint('Furnace',(0,-.47,2.12),'Chest')
for i in range(16):
    a=tau*i/16
    stone((.513*cos(a),-.456,2.12+.513*sin(a)),(.115,.145,.116),(0,-degrees(a),0),rock)
    if i%2==0:
        spike((.56*cos(a),-.57,2.12+.56*sin(a)),(.394*cos(a),-.72,2.12+.394*sin(a)),.082,bone)
tube([(0,-.32,2.12),(0,-.555,2.12)],[.45,.42],seam,24,soft=False)
for i in range(3):
    path=[]
    for j in range(21):
        a=tau*i/3+j*.109
        r=.14+.012*j
        path.append((r*cos(a),-.58,2.12+r*sin(a)))
    tube(path,[.048-j*.0019 for j in range(21)],lava,5)
tube([(0,-.56,2.12),(0,-.62,2.12),(0,-.69,2.12)],[.17,.145,.042],hot,12)
mesh=bpy.data.meshes.new(key.title())
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new(key+" shell",mesh)
link(obj)
for m in mats: mesh.materials.append(m)
for p,i,soft in zip(mesh.polygons,ids,smooth):
    p.material_index=i
    p.use_smooth=soft
for name,indices in weights.items():
    group=obj.vertex_groups.new(name=name)
    for index,w in indices: group.add([index],w,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
assert not mesh.validate(), "Invalid geometry"
uv=mesh.uv_layers.new()
for p in mesh.polygons:
    idx=max(range(3),key=lambda j: abs(p.normal[j]))
    for i in p.loop_indices:
        point=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=(point[(idx+1)%3]*.35,point[(idx+2)%3]*.35)
arm=bpy.data.armatures.new(key.title())
rig=bpy.data.objects.new(key.title(),arm)
link(rig)
obj.parent=rig
obj.modifiers.new("Stone", 'ARMATURE').object=rig
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(p,parent) in joints.items():
    b=arm.edit_bones.new(name)
    b.head=p
    b.tail=p+V((0,0,.25))
    if parent: b.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
rig.animation_data_create()
def pose(name,x=0,y=0,z=0,up=0,forward=0):
    b=rig.pose.bones[name]
    b.rotation_mode='XYZ'
    b.rotation_euler=tuple(map(radians,(x,z,-y)))
    b.location=(0,up,forward)
    for field in ['rotation_euler','location']: b.keyframe_insert(field,frame=frame)
def curve(*samples):
    return float(np.interp(t,np.linspace(0,1,len(samples)),samples))
for name,length in [('Idle',96),('Walk',42),('Run',26),('Attack',54),('Hit',12),('Death',48)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        stride=(1 if name=='Walk' else 1.52 if name=='Run' else 0)
        idle=sin(w) if name=='Idle' else 0
        lift=curve(0,.27,.87,1,.97,.23,0,0,0,0,0) if name=='Attack' else 0
        slam=curve(0,0,0,0,.09,.92,1,.67,.34,.08,0) if name=='Attack' else 0
        fall=curve(0,.09,.27,.24,.63,1,.92,1) if name=='Death' else 0
        hit=curve(0,.99,.73,.32,0) if name=='Hit' else 0
        pose('Root',up=.095*sin(w)-.91*fall,forward=-.21*slam)
        pose('Shards',z=360*t,up=.09*sin(2*w))
        pose('Chest',-6*stride+7*lift-12*slam+12*hit-60*fall,0,4*sin(w)*stride)
        pose('Skull',5*idle-9*lift+7*slam+16*fall,0,6*sin(w))
        pose('Furnace',z=360*t)
        for s in (-1,1):
            pose('Banner'+str(s),12*sin(2*w+s)+22*stride+28*slam)
            pose('Arm'+str(s),-11-6*sin(w)*s-74*lift-38*slam,s*(6+5*idle-32*lift+39*slam),s*12*lift)
            pose('Wrist'+str(s),-6-19*lift+9*slam,s*14*lift)
    track=rig.animation_data.nla_tracks.new()
    track.name=name
    track.strips.new(name,0,act)
    track.mute=name!='Idle'
    act.use_fake_user=True
    rig.animation_data.action=None
scene.frame_start=0
scene.frame_end=96
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_frame_range=False,export_optimize_animation_size=True)
bpy.data.libraries.write(str(art/'PyreHerald.blend'),{scene},fake_user=True,compress=True)
