"""Blender 5. Build the Giltwatch."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/giltwatch'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='giltwatch'
out=root/'assets/models/monsters/giltwatch.glb'
scene=bpy.data.scenes.new("Giltwatch")
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0):
    m=bpy.data.materials.new(name)
    m.use_backface_culling=False
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
    mats.append(m)
    return len(mats)-1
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
def tube(points,radii,m,N=10,axis=(1,0,0),bones=None,soft=False):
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





night=mat('Ink','10152B')
blue=mat('Patina','136074',.43)
gold=mat('Old gold','DC8531',.58)
rim=mat('Electrum','FFE29A',.4)
jade=mat('Spirit','20FFDD',glow=3)
amber=mat('Sun','FF970C',glow=2)
def ball(p,r,m):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/7))) for i in range(8)],
         [(max(.001,r[0]*sin(i*pi/7)),max(.001,r[1]*sin(i*pi/7))) for i in range(8)],m,10)
def star(p,w,h,m):
    tube([p+V((0,0,z)) for z in (-h,0,h)],[.001,w,.001],m,4)

def fang(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.24),b],[r*.71,r,.001],m,5)

def disc(x,y,z,r,m):
    tube([(x,y+.055,z),(x,y,z),(x,y-.025,z)],[r*.89,r,r*.87],m,16)
def plume(a,b,w,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.3),a.lerp(b,.73),a.lerp(b,.8),b],
         [( .04,.03),(.084,w),(.052,w*.74),(.05,w*.75),(.004,.003)],[m,m,gold,rim],6,axis=(0,1,0))
joint('Root',(0,0,1.35))
ball((0,0,1.38),(.54,.42,.64),night)
for i in range(-3,4):
    plume((0,.24,1.13),(.23*i,.65,.16+.095*abs(i)),.17,blue if i%2 else night)
for j in range(3):
    for i in range(-2,3):
        x=i*.165
        plume((x,-.34+x*x,1.42+.18*j),(x*1.35,-.42+x*x,.84+.18*j+.065*abs(i)),.142,blue)
for r,m,y in [(.246,gold,-.48),(.207,night,-.51),(.156,amber,-.55),(.12,night,-.58)]:
    disc(0,y,1.4,r,m)
star(V((0,-.64,1.4)),.076,.155,jade)
for d in (-1,1):
    for i in range(3):
        x=d*(.15+.09*i)
        tube([(x,-.1,1),(x,-.27,.79),(x,-.39,.7),(x,-.47,.78)],[.066,.062,.036,.002],[gold,rim,gold],6)
    joint('Fan'+str(d),(d*.38,0,1.66),'Root')
    for j in range(2):
        for i in range(9-j):
            a=.68-i*.203
            l=(1.68-i*.079)*(1-.32*j)
            x=.4+l*cos(a)
            z=1.65+l*sin(a)
            y=.08-.18*j+i*.026
            plume((d*.4,y,1.65),(d*x,y,z),.217-j*.04,blue if j else night)
            if j:
                star(V((d*(.4+.68*l*cos(a)),y-.067,1.65+.68*l*sin(a))),.043,.089,jade)
    for k,m in enumerate([gold,night,rim,blue,jade]):
        disc(d*.62,-.22-k*.035,1.69,.294-.055*k,m)
joint('Mask',(0,0,1.87),'Root')
ball((0,-.09,2.1),(.655,.48,.53),night)
for d in [-1,1]:
    for j in range(3):
        plume((d*.32,-.17,2.12),(d*(.86-.089*j),-.25,1.69+.18*j),.18,blue)
    for k,m in enumerate([gold,rim,night,blue,amber,night,jade]):
        disc(.283*d,-.493-.041*k,2.14,[.334,.306,.28,.238,.205,.135,.071][k],m)
    for j in range(3):
        plume((0,-.77,2.25),(d*(.89-.11*j),-.52,2.49+.18*j),.123,[gold,blue,night][j])
    tube([(0,-.78,2.21),(d*.33,-.77,2.43),(d*.78,-.56,2.56)],[.064,.098,.002],rim,5)
tube([(0,-.66,2.17),(0,-.824,2.04),(0,-.76,1.824)],[.078,.119,.003],[rim,gold],5)
star(V((0,-.72,2.46)),.104,.219,gold)
star(V((0,-.824,2.46)),.054,.114,jade)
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
obj.modifiers.new("Scales", 'ARMATURE').object=rig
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
for name,length in [('Idle',96),('Walk',40),('Run',26),('Attack',46),('Hit',14),('Death',54)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.65 if name=='Run' else 0
        sink=curve(0,.01,.03,.095,.19,.42,.76,.98,1) if name=='Death' else 0
        hit=curve(0,1,.59,.19,0) if name=='Hit' else 0
        lift=curve(0,.59,1,.93,.12,0,0,0,0) if name=='Attack' else 0
        snap=curve(0,0,0,0,.63,1,.56,.14,0) if name=='Attack' else 0

        wave=sin(w)*(1-sink)


        pose('Root',8*pace+21*hit-12*lift+26*snap+80*sink,up=.088*wave+.28*lift-.17*snap-1.11*sink)
        pose('Mask',-6*wave+14*lift,-7*wave,17*sin(w)*int(name=='Idle'))
        for d in (-1,1):
            pose('Fan'+str(d),0,d*(16*wave*(1+pace)-29*lift+44*sink),-d*(64*snap-24*lift))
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
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
bpy.data.libraries.write(str(art/'Giltwatch.blend'),{scene},fake_user=True,compress=True)
