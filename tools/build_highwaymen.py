"""Blender 5. Build a member of the Broken Coin."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/highwaymen'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='road_'+['breaker','bowyer','hexer','knife','warden'][int(globals().get('ROLE',0))]
out=root/'assets/models/monsters'/f'{key}.glb'
scene=bpy.data.scenes.new(key)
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




k=int(globals().get('ROLE',0))

bulk=[1.36,.88,.92,.78,1.14][k]
ink=mat('Bootblack','221A24')
leather=mat('Oiled hide','633732')
cloth=mat('Guild silk',['8F2431','255B49','502779','255168','74223D'][k])
steel=mat('Cold iron','697186',.62)
gold=mat('Broken Coin','FFBD54',.55)
skin=mat('Skin',['AD6847','74452F','DE9D69','95513B','D29572'][k])
glow=mat('Witchlight',['FF6827','DBFF82','CC64FF','37FFDE','FFB14C'][k],glow=2)
def ball(p,r,m):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/7))) for i in range(8)],
         [(max(.001,r[0]*sin(i*pi/7)),max(.001,r[1]*sin(i*pi/7))) for i in range(8)],m,10)
def star(p,w,h,m):
    tube([p+V((0,0,z)) for z in (-h,0,h)],[.001,w,.001],m,4)

def spike(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.33),b],[.002,r,.002],m,5)
def band(a,b,r,m):
    tube([a,b],[r,r],m,8)
joint('Root',(0,0,.89))
joint('Chest',(0,0,1.02),'Root')
tube([(0,0,z) for z in [.74,.89,1,1.255,1.371,1.44]],
    [(x*bulk,y*bulk) for x,y in [(.219,.161),(.191,.145),(.168,.127),(.268,.163),(.263,.126),(.112,.101)]],
    [cloth,leather,skin if k==0 else cloth,steel if k==4 else leather,ink],12)
band((0,0,.87),(0,0,.96),.193*bulk,leather)
for z in [.873,.95]:band((0,0,z),(0,0,z+.012),.196*bulk,gold)
for sign in [-1,1]:
    def p(x,y,z): return V((x*sign,y,z))
    part='Chest'
    if k==0:ball(p(.143,-.138,1.26),(.179,.107,.116),skin)
    band(p(.232*bulk,-.105*bulk,1.365),p(.03,-.171*bulk,1.1),.034,leather)
    band(p(0,-.214*bulk,1.277),p(.064,-.214*bulk,1.199),.013,gold)
    band(p(.064,-.214*bulk,1.199),p(.016,-.214*bulk,1.124),.013,gold)
    joint('Leg'+str(sign),p(.111,0,.845),'Root')
    tube([p(.099,0,.873),p(.141,-.026,.659),p(.166,-.072,.48)],[.124*bulk,.115*bulk,.084*bulk],ink,8)
    joint('Boot'+str(sign),p(.166,-.072,.48),'Leg'+str(sign))
    tube([p(.166,-.072,.501),p(.18,-.045,.384),p(.202,0,.155),p(.202,0,.07)],
         [.086*bulk,.108*bulk,.065*bulk,.086*bulk],[gold if k==4 else leather,leather,ink],8)
    ball(p(.202,-.053,.091),(.091*bulk,.16,.09),ink)
    if k in [0,4]:ball(p(.166,-.142,.49),(.086,.048,.118),steel)
    joint('Arm'+str(sign),p(.239*bulk,0,1.324),'Chest')
    a=p(.258*bulk,0,1.327)
    b=p(.343*bulk,-.068,1.044)
    c=p(.376*bulk,-.315,.916)
    if k==1:
        b=p(.264,-.23,1.277) if sign==1 else p(.348,-.16,1.245)
        c=p(.13,-.568,1.351) if sign==1 else p(-.063,-.415,1.352)
    if k==2:c=p(.475,-.26,1.22)
    tube([a,a.lerp(b,.49),b],[.087*bulk,.11*bulk,.061*bulk],skin if k in [0,3] else cloth,9)
    ball(a,(.117*bulk,.134*bulk,.118*bulk),steel if k==4 or k==0 and sign==1 else skin if k==0 else cloth)
    if k==0 and sign==1:
        for i in range(3):spike(a+p(.06,i*.069-.07,.084),a+p(.18,i*.099-.1,.247),.044,gold)
    joint('Grip'+str(sign),b,'Arm'+str(sign))
    tube([b,b.lerp(c,.25),b.lerp(c,.77),c],[.071*bulk,.088*bulk,.066*bulk,.051*bulk],[leather,steel if k==4 else cloth,gold],8)
    ball(c,(.073*bulk,.078*bulk,.091*bulk),leather)
    if k==0 and sign==1:
        top=c+p(0,-.242,.496)
        band(c+p(0,.1,-.218),top,.039,leather)
        band(top-p(.205,0,0),top+p(.205,0,0),.166,steel)
        for side in [-1,1]:
            band(top+p(side*.14,0,0),top+p(side*.17,0,0),.172,gold)
    if k==1 and sign==1:
        ends=[c+p(0,.177,i*.64) for i in [-1,1]]
        tube([ends[0],c+p(0,-.047,-.348),c,c+p(0,-.047,.348),ends[1]],[.01,.028,.021,.028,.01],[gold,leather,leather,gold],6)
        mid=p(.063,-.415,1.352)
        joint('String',mid,'Chest')
        tube([ends[0],mid,ends[1]],[.004]*3,gold,4,bones=['Grip1','String','Grip1'])
    if k==2:
        if sign==1:
            band(c+p(0,0,-1.13),c+p(0,0,.73),.032,leather)
            for x in [-1,1]: spike(c+p(0,0,.62),c+p(x*.153,0,1.01),.059,gold)
            star(c+p(0,0,.927),.092,.208,glow)
        else:ball(c+p(0,0,.156),(.11,)*3,glow)
    if k==3:
        band(c+p(0,0,-.118),c+p(0,0,.114),.024,gold)
        spike(c+p(0,0,.086),c+p(.075,-.21,.404),.056,steel)
    if k==4:
        if sign==1:
            band(c+p(0,0,-.195),c+p(0,0,.199),.032,leather)
            band(c+p(-.142,0,.119),c+p(.142,0,.119),.031,gold)
            spike(c+p(0,0,.122),c+p(0,-.277,.894),.075,steel)
        else:
            for j,m in enumerate([gold,cloth,steel]):
                band(c+p(0,-.06-.04*j,0),c+p(0,-.105-.04*j,0),[.347,.311,.111][j],m)
joint('Head',(0,0,1.42),'Chest')
ball((0,0,1.59),(.169,.159,.209),skin)
if k in [1,2,3]:
    tube([(0,.026,1.41),(0,.045,1.68),(0,.05,1.815),(0,.184,1.913)],[.204,.212,.154,.009],cloth,10)
    ball((0,-.124,1.594),(.14,.096,.159),ink)
else:
    band((0,0,1.673),(0,0,1.72),.186,cloth)
    ball((0,0,1.722),(.184,.164,.128),steel if k==4 else ink)
    if k==4:star(V((0,.024,1.875)),.098,.193,cloth)
for sign in [-1,1]:
    y=-.213 if k in [1,2,3] else -.152
    spike((sign*.021,y,1.587),(sign*.118,y+.02,1.632),.021,glow)
    band((sign*.012,y,1.614),(sign*.13,y+.031,1.67),.016,ink)
ball((0,-.121,1.504),(.155,.109,.081),cloth if k!=4 else steel)
band((0,0,1.383),(0,0,1.47),.194,cloth)
joint('Cape',(0,.12,1.37),'Chest')
if k==2:
    tube([(0,0,1.12),(0,0,.56),(0,0,.144)],[.184,.265,.359],[cloth,ink],12)
    band((0,0,.145),(0,0,.186),.36,gold)
if k==1:
    band((-.136,.21,.97),(.207,.21,1.445),.099,leather)
    for i in range(4):spike((.188+i*.029,.21,1.376),(.325+i*.029,.21,1.632),.024,gold)
for i in range(3 if k!=0 else 1):
    x=.112*(i-1)
    tube([(0,.143,1.408),(x,.215,1.131),(x*1.6,.325,.69+i*.071),(x*1.73,.396,.47+i*.109)],[.073,(.123,.042),(.112,.032),.002],[cloth,cloth,gold],6)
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

        pose('Root',up=.012*wave+.034*pace*sin(2*w)-1.96*sink,forward=.27*snap if k==3 else 0)
        pose('Chest',4*wave+13*hit+13*lift-16*snap,0,[24,16,6,42,29][k]*(lift-snap))
        pose('Head',2*wave-7*snap,0,-9*lift)
        pose('Cape',12*pace+6*wave+15*snap)
        for sign in [-1,1]:
            tag=str(sign)
            pose('Leg'+tag,sign*26*wave*pace+sign*10*snap)
            pose('Boot'+tag,max(0,sign*wave)*27*pace)
            if k==1:
                pose('Arm'+tag,4*wave+5*snap,0,-13*(lift-snap))
                pose('Grip'+tag,forward=-.235*lift if sign<0 else 0)
            else:
                raise_arm=[-103,-10,-76,-46,-87][k] if sign>0 else [-26,0,-95,-58,-31][k]
                pose('Arm'+tag,-sign*19*pace*wave+raise_arm*lift-[28,0,46,81,37][k]*snap,sign*(6*wave+18*lift),sign*(28*lift-31*snap))
                pose('Grip'+tag,-17*lift+17*snap)
        if k==1:pose('String',forward=-.235*lift)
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
bpy.data.libraries.write(str(art/(key+'.blend')),{scene},fake_user=True,compress=True)
