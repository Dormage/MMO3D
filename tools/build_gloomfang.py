"""Blender 5. Build the Gloomfang."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/gloomfang'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='gloomfang'
out=root/'assets/models/monsters/gloomfang.glb'
scene=bpy.data.scenes.new("Gloomfang")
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




fur=mat('Midnight','21192F')
mane=mat('Hackles','453152')
hide=mat('Ash','63516A')
bone=mat('Moon bone','E3CAA7')
violet=mat('Blight','9D24F9',glow=1.5)
hot=mat('Gaze','FF459D',glow=3)
dark=mat('Maw','10091B')
def ball(p,r,m):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/7))) for i in range(8)],
         [(max(.001,r[0]*sin(i*pi/7)),max(.001,r[1]*sin(i*pi/7))) for i in range(8)],m,10)
def star(p,w,h,m):
    tube([p+V((0,0,z)) for z in (-h,0,h)],[.001,w,.001],m,4)

def fang(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.24),b],[r*.71,r,.001],m,5)
joint('Root',(0,0,.71))
tube([(0,y,z) for y,z in [(-.68,.78),(-.48,.78),(-.19,.74),(.22,.77),(.51,.76),(.716,.74)]],
    [(.135,.16),(.307,.384),(.288,.299),(.185,.191),(.253,.254),.098],[mane,fur,fur,fur,mane],12)
for i in range(8):
    a=V((0,-.58+i*.143,1.08-i*.017))
    fang(a,a+V((0,.241,.392-.033*i)),.119-.008*i,mane)
    fang(a+V((0,0,.041)),a+V((0,.207,.421-.033*i)),.047,violet)
for side in [-1,1]:
    def p(x,y,z):return V((side*x,y,z))
    part='Root'
    for i in range(4):
        a=p(.246-.019*i,-.287+.119*i,.93)
        tube([a,a+p(.048,.102,-.106),a+p(.021,.071,-.151),a+p(.01,.187,-.278)],[.005,.027,.014,.001],violet,5)
    for rear in [0,1]:
        tag=str(side)+'_'+str(rear)
        a=p(.198,.461 if rear else -.444,.782)
        b=p(.216,.289 if rear else -.317,.476)
        c=p(.227,.566 if rear else -.482,.202)
        d=p(.224,.456 if rear else -.514,.088)
        joint('Thigh'+tag,a,'Root')
        ball(a,(.153,.209,.236 if rear else .286),mane)
        tube([a,a.lerp(b,.6),b],[.151,.128,.081],fur,8)
        fang(a+p(.095,-.082,.141),a+p(.136,.212,-.168),.092,hide)
        joint('Shin'+tag,b,'Thigh'+tag)
        tube([b,b.lerp(c,.43),c,d],[.095,.079,.056,.073],[mane,fur,fur],8)
        tube([c,c.lerp(d,.28)],[.067,.064],violet,7)
        ball(d,(.105,.135,.081),fur)
        for j in [-1,0,1]:
            e=d+p(j*.061,-.074,-.014)
            ball(e,(.044,.072,.054),mane)
            fang(e,e+p(0,-.115,-.057),.023,bone)
joint('Neck',(0,-.404,.824),'Root')
tube([(0,-.408,.811),(0,-.68,.994),(0,-.863,1.078)],[.336,.289,.174],mane,10)
for j in range(15):
    a=j*tau/15
    v=V((cos(a),0,sin(a)))
    start=V((0,-.738,.94))+v*.187
    fang(start,start+V((0,.442,-.137))+v*(.267+.09*(j%2)),.127,fur if j%2 else hide)
    if j%2:fang(start+v*.106,start+V((0,.31,-.071))+v*.31,.049,violet)
joint('Skull',(0,-.749,1.057),'Neck')
ball((0,-.933,1.078),(.254,.268,.239),fur)
tube([(0,-.849,1.142),(0,-1.041,1.128),(0,-1.192,1.054),(0,-1.423,1.035)],
     [(.212,.161),(.23,.144),(.126,.102),(.112,.069)],bone,9)
ball((0,-1.418,1.051),(.112,.067,.067),dark)
for side in [-1,1]:
    def p(x,y,z):return V((side*x,y,z))
    part='Skull'
    fang(p(.135,-.854,1.194),p(.313,-.631,1.586),.114,fur)
    fang(p(.174,-.947,1.243),p(.294,-.687,1.529),.047,violet)
    fang(p(.202,-.902,1.126),p(.389,-.609,.996),.117,mane)
    fang(p(.101,-1.221,1.105),p(.276,-1.013,1.195),.093,dark)
    fang(p(.123,-1.245,1.118),p(.241,-1.088,1.164),.039,hot)
    fang(p(.091,-1.211,1.177),p(.281,-.916,1.309),.063,bone)
    fang(p(.111,-1.107,1.021),p(.274,-.964,.886),.048,bone)
    for j in range(6):
        a=p(.105,-1.389+j*.056,.993)
        fang(a,a+p(0,.026,-.14 if j==1 else -.063),.022,bone)
    part='Neck'
    tube([p(.169,-.717,1.183),p(.298,-.55,1.303),p(.403,-.35,1.366),p(.436,-.116,1.538)],[.089,.073,.043,.001],[bone,hide,violet],6)
joint('Jaw',(0,-1.012,.98),'Skull')
tube([(0,-.977,.97),(0,-1.162,.917),(0,-1.401,.911)],[.113,(.116,.061),(.084,.035)],[fur,mane],8)
for side in [-1,1]:
    for j in range(5):
        a=V((side*.084,-1.395+j*.058,.934))
        fang(a,a+V((0,-.014,.078 if j==0 else .046)),.019,bone)
joint('Tail',(0,.565,.819),'Root')
tube([(0,.559,.796),(0,.91,.977),(0,1.133,1.037),(0,1.394,.913),(0,1.652,.624)],[.089,.137,.159,.119,.001],[fur,mane,violet,hot],8)
for i in [-1,1]:
    fang((i*.064,1.02,1.053),(i*.187,1.515,.968),.104,fur)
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

        crouch=curve(0,.78,1,0,0,0,.56,.11,0) if name=='Attack' else 0
        leap=curve(0,0,0,.63,1,.22,0,0,0) if name=='Attack' else 0
        pose('Root',7*hit-9*leap+9*snap,up=.015*wave-.164*crouch+.59*leap-.66*sink,forward=-.173*crouch)
        pose('Neck',3*wave+15*hit-13*leap+16*snap)
        pose('Skull',-3*wave+9*leap-17*snap,0,5*wave)
        pose('Jaw',7+3*wave+36*leap-8*snap)
        pose('Tail',8*wave+27*leap-24*snap,0,22*sin(w+.7))
        for side in [-1,1]:
            for rear in [0,1]:
                tag=str(side)+'_'+str(rear)
                stride=side*(1-2*rear)*sin(w+.28*rear)*pace
                pose('Thigh'+tag,26*stride+(1-2*rear)*(29*crouch-62*leap-21*snap))
                pose('Shin'+tag,-25*max(0,stride)+(2*rear-1)*58*crouch+11*leap)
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
bpy.data.libraries.write(str(art/'Gloomfang.blend'),{scene},fake_user=True,compress=True)
