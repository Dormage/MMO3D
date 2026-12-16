"""Blender 5. Build the Cinder Eye from the three-view desert creature concept."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/cinder_eye'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='cinder_eye'
out=root/'assets/models/monsters/cinder_eye.glb'
scene=bpy.data.scenes.new("CinderEye")
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0):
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

hide=mat('Porcelain','E9AD91',rough=.38)
blood=mat('Veins','84152C')
armor=mat('Thorns','AB1D3D',.31)
shade=mat('Mantle','500F2C')
gold=mat('Ivory','FFC789',.45)
ember=mat('Ember','FA2008',glow=1.5)
hot=mat('Corona','FF980D',glow=3)
black=mat('Void','180618',rough=.18)
C=V((0,0,1.56))
joint('Root',C)
def radial(a): return V((cos(a),0,sin(a)))
def front(a,r): return C+radial(a)*r+V((0,-(.49-r*r)**.5,0))
tube([C+V((0,.7*cos(i*pi/20),0)) for i in range(21)],
     [max(.005,.7*sin(i*pi/20)) for i in range(21)],hide,36)
import random
rng=random.Random(44)
for j in range(22):
    a=j*tau/22
    def vein(v,t): return C+.704*(radial(v)*sin(t)+V((0,-cos(t),0)))
    path=[vein(a+rng.uniform(-.07,.07),.53+i*.135) for i in range(19)]
    tube(path,[.005+.009*sin(i*pi/18) for i in range(19)],blood,4)
    for k in (3,12):
        tube([path[k],vein(a+.1,.63+k*.135),vein(a+.17,.75+k*.135)],[.011,.007,.001],blood,4)
# Domed iris with a pointed slit and irregular bands of incandescent fibres.
joint('Iris',C)
for i in range(64):
    a=i*tau/64
    row=[]
    for k,(x,z,d) in enumerate([(0,0,.81),(.086,.286,.803),(.102,.31,.799),(.21,.35,.77),(.384,.392,.692),(.463,.415,.61),(.51,.438,.52)]):
        row.append(vert(C+V((x*cos(a)*(1-.64*abs(sin(a))) if k<3 else x*cos(a),-d,z*sin(a)))))
    if i==0: first=row
    else: rows.append(row)
    if i==0: rows=[first]
for i,row in enumerate(rows):
    for k,m in enumerate([black,hot,rng.choice([hot,ember,ember]),rng.choice([armor,ember,blood]),blood,shade]):
        other=rows[i-1]
        face([row[k],row[k+1],other[k+1]]+([other[k]] if k else []),m)
part='Root'
for sign in (-1,1):
    tube([front(a,.49)+V((0,-.045,0)) for a in [sign*pi*i/20 for i in range(21)]],
         [.025+.063*sin(i*pi/20)**4 for i in range(21)],blood,7)
for i in range(12):
    a=i*tau/12
    v=radial(a)
    tube([C+radial(a+.18)*.49+V((0,-.49,0)),C+v*.63+V((0,-.19,0)),C+v*.72+V((0,.14,0)),C+radial(a-.22)*.86+V((0,.49,-.13))],
         [(.012,.012),(.234,.124),(.172,.084),.003],[armor,shade,armor],7,radial(a+pi/2))
for i in range(9):
    a=i*tau/9
    p=C+V((.47*cos(a),.18+.41*sin(a),-.38))
    joint('Wisp'+str(i),p,'Root')
    tube([p+V((.16*sin(t*5+a)*t,t*.39,-t*(.65+.43*cos(a*3)))) for t in (0,.25,.49,.78,1)],
         [(.178,.14),(.172,.12),(.111,.08),(.054,.034),.002],[shade,shade,armor,blood],6)
joint('Orbit',C,'Root')
for i in range(7):
    a=tau*i/7
    tube([C+radial(a+t)*(.98+.07*cos(i))+V((0,.21*sin(a),0)) for t in (-.24,-.05,.06,.19)],
         [.001,.075,.05,.002],gold,5)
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
        pose('Root',4*wave+14*pace-37*hit+80*sink,5*wave,up=.092*wave+.15*lift-1.6*sink,forward=.19*snap-.18*lift)
        pose('Orbit',y=360*t+60*lift)
        pose('Iris',3*wave,0,4*sin(2*w))
        iris=rig.pose.bones['Iris']
        iris.scale=(1-.42*lift+.18*snap,1-.16*lift,1)
        iris.keyframe_insert('scale',frame=frame)
        for i in range(9):
            pose('Wisp'+str(i),12*sin(w+i)+18*pace,13*cos(w+i)+27*snap*cos(i*tau/9))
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
bpy.data.libraries.write(str(art/'CinderEye.blend'),{scene},fake_user=True,compress=True)
