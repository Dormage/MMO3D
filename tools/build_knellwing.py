"""Blender 5. Build the Knellwing."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/knellwing'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='knellwing'
out=root/'assets/models/monsters/knellwing.glb'
scene=bpy.data.scenes.new("Knellwing")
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
joint('Root',(0,0,1.8))
ball((0,0,1.89),(.31,.28,.46),ink)
ball((0,-.179,2.188),(.294,.249,.263),ink)
for i in range(14):
    a=tau*i/14
    star(V((.299*cos(a),.27*sin(a),1.978+.032*cos(a*7))),.092,.17,gold if i%2 else brass)
star(V((0,-.414,2.334)),.065,.144,gold)
for sign in (-1,1):
    def p(x,y,z): return V((x*sign,y,z))
    part='Root'
    ball(p(.14,-.393,2.179),(.074,.042,.098),soul)
    tube([p(.032,-.449,2.22),p(.17,-.43,2.302),p(.33,-.268,2.412)],[.012,.045,.002],gold,6)
    tube([p(.108,-.13,2.336),p(.211,-.136,2.62),p(.433,-.13,2.802),p(.58,-.16,2.769),p(.614,-.193,2.662),p(.549,-.206,2.63)],
         [.026,.024,.021,.017,.013,.005],brass,6)
    star(p(.55,-.206,2.626),.044,.096,soul)
    for lower in [0,1]:
        joint(('Train' if lower else 'Wing')+str(sign),p(.16,.11,1.91),'Root')
        # Radial stained-glass panes with scalloped borders and gold leading.
        hub=p(.17,.14,1.91)
        outline=([( .65,1.94),(1.54,1.84),(1.437,1.482),(1.29,1.36),(1.22,1.08),(1.365,.29),(.96,.843),(.68,.977),(.4,1.3)] if lower else
                 [(.32,2.38),(.826,2.845),(1.456,3.05),(1.967,3.113),(1.789,2.679),(1.816,2.37),(1.66,2.2),(1.68,1.92),(1.41,1.782),(.79,1.703)])
        def pane(i,t):
            x,z=outline[i]
            return hub.lerp(p(x,.42 if lower else .24,z),t)+p(0,-.119*sin(t*pi),0)
        levels=[0,.24,.49,.55,.77,.827,.945,1]
        for i in range(len(outline)):
            path=[pane(i,t) for t in levels]
            tube(path,[.034,.024,.018,.016,.014,.011,.009,.005],brass if i%3==0 else ink,5)
            if not i: continue
            for k in range(7):
                a,b=levels[k:k+2]
                colors=[ink,glass[i%2],brass,glass[(i+lower)%3+1],ink,glass[4 if i%2 else 1],gold if i%2 else brass]
                pts=[pane(i-1,a),pane(i-1,b),pane(i,b)]
                if k: pts.append(pane(i,a))
                face([vert(v) for v in pts],colors[k])
        eye=p(1.23,.063,2.407) if not lower else p(.941,.199,1.41)
        for k,m in enumerate([gold,ink,soul]):
            star(eye+p(0,-.044*k,0),[.2,.153,.065][k],[.315,.264,.17][k],m)
        if lower: star(p(1.365,.42,.29),.058,.136,soul)
joint('Bell',(0,0,1.8),'Root')
tube([(0,0,z) for z in (1.81,1.681,1.63,1.57,1.47,1.205,1.126,1.08,1.008,.946,.912)],
     [.126,.27,.294,.306,.311,.384,.434,.453,.54,.541,.515],
     [brass,gold,teal,brass,teal,brass,gold,teal,brass,gold],20)
for i in range(12):
    a=i*tau/12
    v=V((cos(a),sin(a),0))
    tube([v*r+V((0,0,z)) for r,z in [(.272,1.68),(.322,1.48),(.393,1.2),(.46,1.08)]],[.013,.019,.014,.006],brass,5)
    v=V((cos(a+pi/12),sin(a+pi/12),0))
    star(v*.364+V((0,0,1.343)),.043,.101,soul)
joint('Clapper',(0,0,1.37),'Bell')
tube([(0,0,1.37),(0,0,.68)],[.048,.035],brass,7)
star(V((0,0,.692)),.119,.224,soul)
ball((0,0,.69),(.122,.122,.043),gold)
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

        pose('Root',-5*pace+12*hit,up=.11*wave+.19*lift-.15*snap-3.3*sink)
        pose('Bell',9*wave-30*lift+17*snap,6*sin(2*w))
        pose('Clapper',-14*wave+53*lift-51*snap)
        for sign in (-1,1):
            pose('Wing'+str(sign),0,sign*(5*wave+19*lift),sign*(24*cos(2*w)+54*lift-54*snap+65*sink))
            pose('Train'+str(sign),6*wave,sign*(8*wave-14*lift),sign*(13*sin(2*w)+29*lift-36*snap))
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
bpy.data.libraries.write(str(art/'Knellwing.blend'),{scene},fake_user=True,compress=True)
