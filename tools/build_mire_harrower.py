"""Blender 5. Build the Mire Harrower."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/mire_harrower'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='mire_harrower'
out=root/'assets/models/monsters/mire_harrower.glb'
scene=bpy.data.scenes.new("MireHarrower")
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


night=mat('Black plum','29192F')
hide=mat('Withered sinew','533450')
edge=mat('Petrified horn','987688')
bone=mat('Old ivory','EBC9AB')
wine=mat('Garnet','921438')
red=mat('Scarlet','F5093E',glow=1.6)
light=mat('Ghostlight','FF9E73',glow=4)
silk=[mat('Patagium',c) for c in ('321631','521531','731634','961737')]
def spike(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.39),b],[.002,r,.001],m,5)
joint('Root',(0,0,1.95))
tube([(0,0,z) for z in [1.24,1.52,1.84,2.14,2.32,2.43,2.65]],
     [(.23,.18),(.14,.11),(.17,.135),(.34,.21),(.39,.2),(.14,.12),.098],night,10)
for j in range(13):
    a=j*tau/13
    joint('Rag'+str(j),(.14*cos(a),.14*sin(a),1.59),'Root')
    tube([(.17*cos(a+t*1.3)*(1+1.6*t),.17*sin(a+t*1.3)*(1+t)+t*t*.42,1.66-t*(1.17+.31*sin(j*4))) for t in (0,.23,.47,.69,.88,1)],
         [.053,(.135,.065),(.14,.064),(.107,.04),(.063,.022),.001],[hide,night,hide,wine, wine],6,(-sin(a),cos(a),0))
part='Root'
for i in range(9):
    spike((0,.14,1.45+.12*i),(0,.32,1.72+.12*i),.085,edge)
for z in [1.93,2.17]:
    spike((0,-.213,z-.13),(0,-.213,z+.14),.078,red)
joint('Skull',(0,0,2.46),'Root')
tube([(0,-.16,z) for z in [2.59,2.69,2.78,2.87,2.96,3.015]],[(.088,.12),(.15,.16),(.179,.154),(.16,.15),(.114,.1),.01],edge)
tube([(0,-.28,2.73),(0,-.345,2.68),(0,-.364,2.63)],[.102,(.103,.058),.067],bone)
for i in range(-4,5):
    x=i*.025
    spike((x,-.36+abs(x)*.36,2.645),(x,-.378+abs(x)*.36,2.59-.052*(abs(i)==3)),.014,bone)
joint('Jaw',(0,-.16,2.68),'Skull')
for sign in (-1,1):
    tag=str(sign)
    def p(x,y,z): return V((x*sign,y,z))
    part='Jaw'
    tube([p(.118,-.18,2.7),p(.08,-.24,2.49),p(0,-.316,2.46)],[.043,.028,.021],edge,6)
    for i in range(4):
        a=p(i*.021,-.31+.014*i,2.47)
        spike(a,a+V((0,-.018,.046)),.013,bone)
    part='Skull'
    tube([p(.1,-.12,2.84),p(.23,-.09,2.971),p(.44,-.06,3.053),p(.475,-.03,3.19),p(.37,-.012,3.34),p(.396,-.04,3.49)],
         [.094,.097,.083,.061,.034,.001],[hide,edge,hide,edge,bone],7)
    for i in range(3):
        a=p(.17+i*.06,-.105,2.91+.034*i)
        tube([a,a+p(.03,0,.017),a+p(.046,0,.023)],[.094,.101,.092],hide,7)
    spike(p(.024,-.319,2.739),p(.19,-.28,2.804),.064,night)
    spike(p(.042,-.355,2.739),p(.159,-.328,2.788),.031,red)
    spike(p(.085,-.37,2.74),p(.096,-.37,2.78),.012,light)
    spike(p(0,-.345,2.765),p(.207,-.232,2.91),.046,bone)
    spike(p(.055,-.29,2.646),p(.259,-.17,2.73),.035,bone)
    part='Root'
    for i in range(4):
        z=2.27-i*.075
        tube([p(.028,-.203,z),p(.16,-.192,z-.049),p(.313-.022*i,-.063,z+.021),p(.15,.16,z+.076)],
             [.02,.036,.027,.006],edge,6)
    for i in range(3):
        spike(p(.145,0,1.71-i*.102),p(.378,0,1.357-i*.17),.083,hide)
    joint('Wing'+tag,p(.23,.12,2.23),'Root')
    elbow=p(.85,.21,2.62)
    wrist=p(.89,.22,3.41)
    tube([p(.19,.09,2.22),elbow,p(.975,.23,3.02),wrist,p(1.09,.21,3.57)],
         [.113,.084,.048,.062,.001],[hide,night,hide,edge],7)
    tips=[p(.295,.19,1.93),p(.68,.24,1.87),p(1.119,.32,1.5),p(1.607,.384,.87),p(1.987,.34,1.84),p(1.83,.24,2.86)]
    roots=[p(.26,.11,2.25),p(.55,.16,2.39),elbow,wrist,wrist,wrist]
    def rib(i,t):
        return roots[i].lerp(tips[i],t)+p(.14,.065,.185)*sin(pi*t)
    for i in range(6):
        tube([rib(i,t) for t in (0,.34,.7,1)],[.046,.028,.016,.001],night if i<5 else edge,6)
        if i==5: continue
        for k in range(9):
            t=k/8
            row=[]
            for j in range(9):
                u=j/8
                v=rib(i,t).lerp(rib(i+1,t),u)+p(0,.134*sin(t*pi),(.21+.025*i)*t**4)*sin(pi*u)
                row.append(vert(v))
            if k:
                for j in range(8):
                    if (i,k,j) in [(2,6,3),(2,7,3),(3,5,4),(3,6,4),(4,6,2),(1,7,5),(3,8,2)]: continue
                    face([prev[j],prev[j+1],row[j+1],row[j]],silk[min(3,(k+i%2)//3)])
            prev=row
    joint('Arm'+tag,p(.34,0,2.3),'Root')
    tube([p(.3,0,2.32),p(.478,0,2.222),p(.692,-.075,1.854),p(.81,-.166,1.77),p(1.045,-.345,1.491)],
         [.121,.114,.061,.106,.039],[hide,hide,night,edge],7)
    spike(p(.26,-.073,2.236),p(.59,-.121,2.551),.081,wine)
    spike(p(.304,-.09,2.27),p(.48,-.17,2.623),.05,red)
    spike(p(.72,-.09,1.801),p(1.04,-.35,1.475),.055,bone)
    joint('Hand'+tag,p(1.045,-.345,1.491),'Arm'+tag)
    tube([p(1.035,-.34,1.52),p(1.123,-.421,1.34),p(1.129,-.42,1.29)],[.048,(.102,.045),.065],edge,7)
    for i in range(4):
        d=i-1.5
        a=p(1.12+.05*d,-.418,1.351)
        joint('Talon'+tag+'_'+str(i),a,'Hand'+tag)
        tube([a,a+p(.1*d,-.037,-.126),a+p(.116*d,-.09,-.26-.034*i),a+p(.082*d,-.17,-.37-.036*i)],
             [.031,.029,.017,.001],[edge,bone,bone],6)
joint('Halo',(0,0,2),'Root')
for x,z,h in [(0,3.52,.23),(-.69,2.99,.148),(.69,2.99,.148),(-.51,1.287,.15),(.51,1.287,.15),(0,.25,.124)]:
    spike((x,-.21,z-h),(x,-.21,z+h),h*.35,red)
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

        pose('Root',-7*pace-5*snap+14*hit,up=.067*wave+.126*lift-.17*snap-3.5*sink,forward=.45*snap-.15*lift)
        pose('Halo',up=.082*cos(w))
        pose('Skull',4*wave+17*hit+7*lift)
        pose('Jaw',12*wave-22*lift+26*snap)
        for i in range(13): pose('Rag'+str(i),9*sin(w+i)+20*pace,7*cos(w+i))
        for sign in (-1,1):
            tag=str(sign)
            pose('Wing'+tag,0,sign*(6*wave+14*lift-22*snap-47*sink),sign*(13*cos(w)+36*lift-53*snap))
            pose('Arm'+tag,-6-41*snap+4*wave,sign*(11*lift-9*snap),sign*(14*lift-42*snap))
            pose('Hand'+tag,-15*snap,sign*8*wave,sign*(-16*snap))
            for i in range(4):
                pose('Talon'+tag+'_'+str(i),-8*lift+47*snap+4*wave,sign*(1.5-i)*17*snap)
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
bpy.data.libraries.write(str(art/'MireHarrower.blend'),{scene},fake_user=True,compress=True)
