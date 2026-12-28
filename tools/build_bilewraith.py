"""Blender 5. Build the Bilewraith.

blender -b --factory-startup -P tools/build_bilewraith.py
"""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Matrix
from pathlib import Path
from math import sin, cos, pi, tau, radians, exp
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/bilewraith'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='bilewraith'
out=root/'assets/models/monsters/bilewraith.glb'
scene=bpy.data.scenes.new("Bilewraith")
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



void=mat('Abyss','0D1807')
deep=mat('Bog','254214')
green=mat('Bile','5D9114',rough=.28)
acid=mat('Vitriol','A4D908',rough=.23,glow=.22)
lime=mat('Phosphor','D5FF07',rough=.16,glow=1.3)
ivory=mat('Fossil','ECDAB6')
def spike(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.32),b],[.001,r,.001],m,6)
def bulb(p,r,m):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/6))) for i in range(7)],
         [(max(.001,r[0]*sin(i*pi/6)),max(.001,r[1]*sin(i*pi/6))) for i in range(7)],m,9)
drops=[]
def drip(p,owner):
    drops.append((V(p),owner))
joint('Root',(0,0,1.9))
tube([(0,y,z) for y,z in [(0,.46),(.15,.83),(.2,1.21),(.13,1.53),(0,1.94),(0,2.38),(0,2.61),(0,2.83)]],
     [.005,.127,.27,.39,.283,(.52,.31),(.39,.27),.07],[acid,green,deep,deep,deep,deep,green],14)
drip((0,0,.47),'Root')
# Slime sheets bridge the hollows and taper into suspended rivulets.
for i in range(13):
    a=tau*i/13
    end=.71+.58*(.5+.5*cos(i*4))
    def point(r,z,twist=0): return V((r*sin(a+twist),.13-r*cos(a+twist),z))
    path=[point(.235,2.48),point(.4,2.17,.23),point(.29,1.88,.45),point(.435,1.54,.12),point(.47,1.38),point(.48,end)]
    tube(path,[.044,(.132,.083),.048,(.136,.068),.08,.003],[deep,green,deep,green,acid],7,(cos(a),sin(a),0))
    if i%3==0: drip(path[-1],'Root')
for x,y,z in [(-.14,-.18,1.49),(.162,-.181,1.53),(.02,-.26,1.94),(-.21,-.19,2.03),(.05,-.103,1.055)]:
    bulb((x,y,z),(.076,.038,.171),void)
joint('Head',(0,0,2.44),'Root')
tube([(0,-.17,2.54),(0,-.21,2.89),(0,-.19,3.051),(0,-.13,3.19)],
     [(.21,.17),(.257,.231),(.18,.17),.006],[deep,green,acid],11)
bulb((0,-.353,2.576),(.186,.092,.315),void)
for i in range(-4,5):
    x=i*.038
    spike((x,-.45+abs(x)*.29,2.903-abs(x)*.38),(x,-.47+abs(x)*.35,2.79-.099*(abs(i)==3)),.023,ivory)
joint('Jaw',(0,-.19,2.78),'Head')
for sign in (-1,1):
    tag=str(sign)
    def p(x,y,z): return V((x*sign,y,z))
    part='Jaw'
    tube([p(.19,-.345,2.814),p(.17,-.364,2.524),p(.101,-.384,2.321),p(0,-.417,2.181)],[.044,.026,.045,.009],[deep,green,acid],7)
    for i in range(4):
        a=p(i*.04,-.414,2.265+.035*i)
        spike(a,a+p(0,-.012,.077+.036*(i==2)),.019,ivory)
    part='Head'
    spike(p(.019,-.45,2.912),p(.236,-.328,3.057),.078,void)
    spike(p(.043,-.469,2.923),p(.17,-.411,2.995),.026,lime)
    spike(p(0,-.464,2.926),p(.19,-.319,3.146),.051,acid)
    tube([p(.16,-.18,2.89),p(.356,-.13,3.02),p(.39,-.103,3.24),p(.223,-.04,3.411),p(.16,-.022,3.54)],
         [.05,.061,.092,.046,.001],[green,ivory,ivory,ivory],7)
    spike(p(.346,-.133,3.275),p(.58,-.19,3.12),.065,ivory)
    spike(p(.345,-.116,3.233),p(.504,-.14,3.413),.046,ivory)
    part='Root'
    tube([p(0,-.359,2.017),p(.39,-.269,2.428),p(.708,-.171,2.63),p(.964,-.132,2.44)],[.008,.055,.094,.001],ivory,6)
    spike(p(.55,-.214,2.537),p(.557,-.318,2.228),.062,ivory)
    spike(p(.776,-.145,2.583),p(.528,-.077,2.82),.068,ivory)
    for j in range(4):
        a=p(.17,.05+j*.075,2.955-.102*j)
        b=p(1.37-.17*j,.12+.17*j,2.069-.114*j)
        tube([a,p(.383,.04+.13*j,2.587),p(.823,.069+.123*j,2.496-.07*j),b+p(-.052,0,.29),b],
             [.031,.193,.173,.07,.002],[deep,green,green,acid],8)
        drip(b,'Root')
    joint('Arm'+tag,p(.496,0,2.441),'Root')
    joint('Fore'+tag,p(.653,-.023,1.976),'Arm'+tag)
    joint('Grip'+tag,p(1.2,-.39,1.5),'Fore'+tag) # Summoned weapons are held here.
    tube([p(.29,0,2.52),p(.541,0,2.391),p(.653,-.023,1.976),p(.76,-.218,1.908),p(1.19,-.367,1.549)],
         [.126,.169,.069,.113,.057],[green,deep,green,acid],8,
         bones=['Arm'+tag,'Arm'+tag,{'Arm'+tag:.5,'Fore'+tag:.5},'Fore'+tag,'Fore'+tag])
    part='Fore'+tag
    spike(p(.733,-.246,1.944),p(1.148,-.4,1.606),.047,ivory)
    a=p(.65,-.033,1.987)
    spike(a,a+p(0,0,-.378),.058,green)
    drip(a+p(0,0,-.378),part)
    bulb(p(1.183,-.359,1.544),(.125,.075,.121),acid)
    for i in range(3):
        d=i-1
        a=p(1.18+d*.069,-.37,1.557)
        tip=a+p(.13*d,-.16,-.435+.111*(i==0))
        tube([a,a+p(.129*d,-.047,-.117),a+p(.18*d,-.093,-.302+.097*(i==0)),tip],[.048,.043,.027,.001],[acid,acid,lime],6)
        if i!=0: drip(tip,part)
for i,(a,owner) in enumerate(drops):
    joint('Drop'+str(i),a,owner)
    tube([a+V((0,0,-z)) for z in [0,.12,.19,.228,.255]],[.004,.012,.033,.026,.002],[green,acid,acid,lime],7)
for i in range(12):
    a=V(((-1)**i*(.59+.65*abs(sin(i*3.7))),.49*cos(i*4.2),2.68+.46*sin(i*2.7)))
    joint('Bubble'+str(i),a,'Root')
    r=.026+.066*(i%4==0)
    bulb(a,(r,r,r),acid)
    bulb(a+V((-.26,-.77,.5))*r,(r*.2,)*3,lime)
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
def ease(a,b,x):
    x=min(1,max(0,(x-a)/(b-a)))
    return x*x*(3-2*x)
# The game plays the windup through creature_motion.gd's [hold, power] profile.
# Undo it here so the clip can be written on the same 0..1 clock as the effects.
HOLD,POWER,CONTACT=.5,1.3,33
CROSS=.8 # The blades meet and the beam leaves. Shared with scripts/bile_blades.gd.
clock=np.linspace(0,1,801)
phase=[.52*ease(0,HOLD,c)+.48*max(0,(c-HOLD)/(1-HOLD))**POWER for c in clock]
def swing(p):
    """Blades fall with growing speed and stop dead where they cross."""
    x=min(1,max(0,(p-.6)/(CROSS-.6)))
    return (exp(3*x)-1)/(exp(3)-1)
def turn(name,rotation,parent=None):
    b=rig.pose.bones[name]
    rest=b.bone.matrix_local.to_3x3()
    b.rotation_mode='QUATERNION'
    m=(parent.inverted() if parent else Matrix.Identity(3))@rotation
    q=(rest.inverted()@m@rest).to_quaternion()
    if frame and q.dot(b.rotation_quaternion)<0: q.negate()
    b.rotation_quaternion=q
    b.keyframe_insert('rotation_quaternion',frame=frame)
def frame_of(a,b):
    a=a.normalized(); c=a.cross(b).normalized()
    return Matrix((a,c,a.cross(c))).transposed()
def reach(sign,hand,elbow):
    """Two-bone arm: put the claw on `hand`, bending the elbow towards `elbow`."""
    tag=str(sign)
    a,b,c=(joints[n+tag][0] for n in ('Arm','Fore','Grip'))
    hand,elbow=V((hand[0]*sign,*hand[1:])),V((elbow[0]*sign,*elbow[1:]))
    u,v=(b-a).length,(c-b).length
    d=hand-a
    l=min(d.length,(u+v)*.995); d.normalize()
    along=(u*u+l*l-v*v)/(2*l)
    side=(elbow-d*elbow.dot(d)).normalized()
    e=a+d*along+side*max(0,u*u-along*along)**.5
    h=a+d*l
    n=(c-a).cross(b-a)
    m=(h-a).cross(e-a)
    upper=frame_of(e-a,m)@frame_of(b-a,n).transposed()
    lower=frame_of(h-e,m)@frame_of(c-b,n).transposed()
    turn('Arm'+tag,upper)
    turn('Fore'+tag,lower,upper)
for name,length in [('Idle',96),('Walk',40),('Run',26),('Attack',54),('Hit',14),('Death',54)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.65 if name=='Run' else 0
        sink=curve(0,.01,.03,.095,.19,.42,.76,.98,1) if name=='Death' else 0
        hit=curve(0,1,.59,.19,0) if name=='Hit' else 0
        p=k=0
        if name=='Attack':
            p=float(np.interp(min(1,frame/CONTACT),phase,clock))
            k=max(0,(frame-CONTACT)/(length-CONTACT))
        back=1-ease(.3,1,k)
        smash=swing(p)*back
        lift=ease(.02,.36,p)*back
        draw=ease(.36,.58,p)*(1-smash)*back
        jolt=(max(0,1-abs(p-CROSS-.04)/.06)+.35*sin(p*90)*(p>CROSS))*back

        wave=sin(w)*(1-sink)

        rise=lift-smash
        pose('Root',-10*rise-7*draw+17*smash+13*hit-6*pace+2*jolt,up=.09*wave*(1-lift)+.3*rise+.08*draw-.12*smash-3.5*sink,forward=-.2*rise-.12*draw+.42*smash)
        pose('Head',4*wave-12*rise-6*draw-9*smash+1.5*jolt)
        pose('Jaw',6*wave+20*draw+24*smash)
        for sign in (-1,1):
            sway=V((.05*cos(w),0,.09*wave*(1-lift)))
            rest=V((1.2,-.39,1.5))+sway+V((.1,.18*pace,.05*pace))*min(1,pace)-V((0,.1,-.3))*hit
            high=V((1.02,-.1,3.2))+V((-.2,.32,.08))*draw
            low=V((.5,-.85,2.08))+V((.02*jolt,-.09*ease(CROSS,1,p),.03*jolt))
            hand=rest.lerp(high,lift/max(.001,back) if back else 0) if p<.6 else high.lerp(low,swing(p))
            hand+=V((.12,-.42,.3))*sin(pi*swing(p))
            hand=hand.lerp(rest,1-back)
            reach(sign,hand,V((1,.35,-.7)).lerp(V((1,.1,-.15)),lift))
        for i in range(len(drops)):
            u=(t+i*.618)%1
            name_d='Drop'+str(i)
            pose(name_d,up=-.43*max(0,(u-.72)/.28)**2)
            b=rig.pose.bones[name_d]
            k=max(.001,min(1,u*7,(1-u)*7))
            b.scale=(k,k*(.42+u*1.35),k)
            b.keyframe_insert('scale',frame=frame)
        for i in range(12):
            pose('Bubble'+str(i),up=.205*sin(w+i*2),forward=.153*cos(w+i))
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
bpy.data.libraries.write(str(art/'Bilewraith.blend'),{scene},fake_user=True,compress=True)
print('bilewraith',result)
