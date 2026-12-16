"""Blender 5. Build the Vesperion."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/vesperion'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='vesperion'
out=root/'assets/models/monsters/vesperion.glb'
scene=bpy.data.scenes.new("Vesperion")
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



ink=mat('Midnight velvet','181331')
teal=mat('Verdigris','216068',.42)
brass=mat('Old brass','D89440',.64)
gold=mat('Gilt','FFDF8B',.51)
soul=mat('Ghost wick','42FFE5',glow=2)
glass=[mat('Enamel',c,glow=.22) for c in ('39326E','356998','249797','74DFD8','AE5B93')]
def ball(p,r,m):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/7))) for i in range(8)],
         [(max(.001,r[0]*sin(i*pi/7)),max(.001,r[1]*sin(i*pi/7))) for i in range(8)],m,10)
def star(p,w,h,m):
    tube([p+V((0,0,z)) for z in (-h,0,h)],[.001,w,.001],m,4)

bone=mat('Moon porcelain','FFF1D7',.18)
ruby=mat('Eclipse','FF316A',glow=2)
def gem(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.38),b],[.002,r,.002],m,5)
def bell(a,r):
    tube([a+V((0,0,r*z)) for z in [1.7,1.49,.6,.35,.22,0]],
         [r*k for k in [.19,.61,.74,.92,1,1]],[gold,teal,brass,gold,brass],10)
    star(a-V((0,0,r*.31)),r*.3,r*.72,soul)
joint('Root',(0,0,2.4))
tube([(0,0,z) for z in [.45,1.29,1.84,2.23,2.63,2.94,3.21]],
     [.04,.49,.33,.41,(.719,.402),.37,.209],ink,14)
for i in range(18):
    a=tau*i/18
    v=V((sin(a),-cos(a),0))
    def at(r,z): return v*r+V((0,0,z))
    joint('Vestment'+str(i),at(.38,2.1),'Root')
    tip=.22+.34*(1+sin(a*5))
    tube([at(.371,2.18),at(.46,1.775),at(.69,1.22),at(.85,tip+.16),at(.91,tip)],
        [.034,(.134,.064),(.215,.082),(.105,.04),.002],[brass,glass[0] if i%2 else teal,ink,brass],6,(cos(a),sin(a),0))
    gem(at(.524,1.7),at(.808,tip+.18),.053,gold)
    if i%2==0: bell(at(.9,tip-.073),.073)
part='Root'
for sign in [-1,1]:
    def p(x,y,z):return V((sign*x,y,z))
    part='Root'
    for i in range(6):
        z=2.85-i*.126
        tube([p(.03,-.467,z-.24),p(.39,-.391,z-.11),p(.68-.044*i,-.12,z),p(.29,.28,z+.02)],
             [.018,.067,.044,.008],[gold,brass,teal],6)
    for i in range(5):
        a=p(.47+.1*i,-.11,2.757-.074*i)
        gem(a,a+p(.31+.06*i,.31,.552-.109*i),.179,teal)
        gem(a+p(0,-.116,0),a+p(.31+.06*i,.23,.552-.109*i),.079,gold)
    for i in range(3):
        tag=str(sign)+'_'+str(i)
        a=p(.52,.115,2.71-.24*i)
        b=p(1.13+.14*i,.137,2.88-.528*i)
        c=p(1.41+.36*i-.116*i*i,-.334,3.423-.87*i)
        joint('Arm'+tag,a,'Root')
        tube([a,a.lerp(b,.51),b,b.lerp(c,.13),b.lerp(c,.48),b.lerp(c,.84),c],
             [.154,.12,.068,.174,.149,.081,.072],[ink,teal,gold,teal,ink,gold],8)
        gem(b+p(0,-.13,0),c,.072,brass)
        joint('Palm'+tag,c,'Arm'+tag)
        d=p(.09,-.185,.14-i*.15)
        tube([c,c+d*.7,c+d],[.07,.116,.093],bone,7)
        for j in range(5):
            f=(j-2)*.046
            q=c+d+p(f,0,-f*.48)
            tube([q,q+p(f*.63,-.089,.091-i*.083),q+p(f*.78,-.206,.14-i*.117),q+p(f*.53,-.267,.067-i*.08)],
                 [.034,.03,.021,.001],[bone,brass,gold],5)
        if i!=1:
            end=c+p(0,.01,-.53)
            tube([c,end],[.009,.009],gold,5)
            bell(end,.126)
part='Root'
for r,m in [(.29,brass),(.228,ink),(.151,soul)]:
    star(V((0,-1.09+r*2.15,2.49)),r,r*1.52,m)
joint('Mask',(0,0,3.04),'Root')
tube([(0,y,z) for y,z in [(-.59,2.946),(-.548,3.085),(-.383,3.314),(-.23,3.538),(-.163,3.727)]],
     [(.09,.072),(.131,.128),(.242,.181),(.312,.219),(.097,.107)],bone,9)
for sign in [-1,1]:
    gem(p(.046,-.589,3.255),p(.354,-.397,3.492),.113,ink)
    gem(p(.078,-.636,3.283),p(.307,-.501,3.43),.046,soul)
    gem(p(.032,-.671,3.005),p(.092,-.64,3.107),.031,ink)
    gem(p(.17,-.254,3.385),p(.604,-.087,3.626),.096,gold)
    tube([p(.185,-.15,3.54),p(.352,-.148,3.798),p(.755,-.109,3.925),p(1.12,-.068,4.145),p(1.207,-.024,4.548)],
         [.129,.092,.075,.05,.002],[brass,gold,brass,bone],7)
    for j in range(4):
        a=p(.326+.222*j,-.133,3.781+.103*j)
        tube([a,a+p(.056,0,.24),a+p(-.089,.051,.56+.093*cos(j*2))],[.068,.045,.002],[gold,bone],6)
        gem(a+p(.035,0,.19),a+p(.145,0,.387),.033,soul)
    a=p(.752,-.123,3.926)
    tube([a,a+p(0,0,-.395)],[.009,.009],brass,5)
    star(a+p(0,0,-.391),.069,.132,ruby)
star(V((0,-.5,3.606)),.109,.32,brass)
star(V((0,-.618,3.61)),.057,.154,ruby)
C=V((0,.63,2.856))
def rad(a):return V((cos(a),0,sin(a)))
for k,r in enumerate([1.23,1.74]):
    joint('Wheel'+str(k),C,'Root')
    for radius in [r,r-.086]:
        tube([C+rad(tau*i/80)*radius for i in range(81)],[.024]*81,gold if radius==r else teal,5,(0,1,0))
    for j in range(24):
        a=tau*j/24
        v=rad(a)
        gem(C+v*(r-.135),C+v*(r+(.315 if j%3==0 else .104)),.062,soul if j%3==0 else brass)
        if k:
            gem(C+v*1.208,C+v*1.65,.135,glass[j%5])
            tube([C+rad(a-.129)*1.65,C+v*1.253,C+rad(a+.129)*1.65],[.016]*3,brass,5)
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
for name,length in [('Idle',96),('Walk',40),('Run',26),('Attack',78),('Hit',14),('Death',54)]:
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

        pose('Root',-5*pace+12*hit+7*lift-11*snap,up=.09*wave+.34*lift-.31*snap-5.3*sink)
        pose('Mask',5*wave+17*lift-16*snap+23*hit,0,6*wave)
        for i in range(18): pose('Vestment'+str(i),8*sin(w+i)+15*pace,6*cos(w+i))
        for k in range(2): pose('Wheel'+str(k),0,(1-2*k)*(360*t+45*lift-15*snap))
        for sign in (-1,1):
            for i in range(3):
                tag=str(sign)+'_'+str(i)
                pose('Arm'+tag,-21*snap,sign*(6*sin(w+i)+31*lift-28*snap),sign*(6*wave-36*snap))
                pose('Palm'+tag,11*wave+38*lift-37*snap)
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
bpy.data.libraries.write(str(art/'Vesperion.blend'),{scene},fake_user=True,compress=True)
