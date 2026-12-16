"""Blender 5, run in background with --factory-startup. Slagback of Sobioor."""
import bpy,bmesh,random,numpy as np
from mathutils import Vector as V,Euler
from pathlib import Path
from math import *
root=Path(__file__).resolve().parents[1]
art=root/'art/slagback'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='slagback'
out=root/'assets/models/monsters/slagback.glb'
scene=bpy.data.scenes.new('Slagback')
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
rock=mat('Obsidian','452d31')
lip=mat('Ash','724941')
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
            edge=ring(.9,1.035)
            top=ring(.69,rng.uniform(1.09,1.18))
            for h in range(len(vs)):
                face([low[h-1],low[h],edge[h],edge[h-1]],red)
                face([edge[h-1],edge[h],top[h],top[h-1]],lip if h==0 else rock)
            face(top,rng.choice([rock,rock,seam]))
            face(low[::-1],seam)

def tusk(points,width):
    tube(points,[width,width*.85,width*.51,.005],[shadow,bone,bone],7,soft=False)

# Each overlapping scute has a peaked keel and two swept, bevelled wings.
def scute(y,z,w,h,d):
    for s in (-1,1):
        a=V((0,y-d*.61,z+h*.84))
        b=V((s*w*.62,y-d*.28,z+h*.48))
        c=V((s*w,y+d*.68,z-h*.35))
        e=V((0,y+d*.39,z+h))
        f=V((s*w*.51,y+d*.18,z+h*.64))
        outer=[a,b,c,e]
        for j in range(4):
            q,r=outer[j-1],outer[j]
            off=V((0,0,-.115))
            face([vert(q),vert(r),vert(f)],lip if j==1 else rock)
            face([vert(q),vert(q+off),vert(r+off),vert(r)],seam)
            face([vert(q+off),vert(f+off),vert(r+off)],red)
    tusk([(0,y,z+h*.7),(0,y+.14*d,z+h*1.14),(0,y+.49*d,z+h*1.43),(0,y+1.04*d,z+h*1.73)],w*.166)

joint('Root',(0,0,.98))
crust((0,0,1.03),(1.05,1.77,.84),14,8)
tube([(0,-1.47,.84),(0,-.74,.81),(0,.3,.76),(0,1.53,.81)],[.32,(.99,.53),(.91,.48),.33],shadow,12,soft=False)
for y,z,w,h,d in [(-.93,1.29,1.17,.82,1.06),(-.21,1.38,1.29,.68,.99),(.49,1.29,1.21,.58,.96),(1.12,1.09,1,.53,.9)]:
    scute(y,z,w,h,d)
for s in [-1,1]:
    tusk([(s*.8,-.81,1.64),(s*1.19,-.84,1.79),(s*1.43,-.91,1.64),(s*1.65,-1.03,1.29)],.21)
    tusk([(s*1.13,-.83,1.67),(s*1.17,-.76,1.88),(s*1.16,-.66,2.1),(s*1.04,-.48,2.3)],.135)
joint('Tail',(0,1.21,.8),'Root')
crust((0,1.7,.77),(.68,.77,.53),8,5)
scute(1.71,.89,.76,.4,.91)
scute(2.23,.59,.52,.33,.79)
spike((0,2.07,.72),(0,2.98,.24),.4,bone)
joint('Skull',(0,-1.13,1.13),'Root')
crust((0,-1.53,1.24),(.77,.74,.51),10,5)
tube([(0,-1.37,1.37),(0,-1.94,1.3),(0,-2.36,1.07),(0,-2.53,.98)],[(.74,.38),(.62,.35),(.41,.19),(.17,.095)],rock,8,soft=False)
for j in range(3):
    spike((0,-1.52-j*.27,1.63-.15*j),(0,-2.06-j*.24,1.47-.19*j),.245-j*.031,rock)
for s in [-1,1]:
    stone((s*.371,-2.276,1.103),(.185,.085,.121),(0,-s*28,s*13),seam,False)
    stone((s*.38,-2.334,1.099),(.102,.054,.047),(0,-s*32,s*12),hot,False)
    spike((s*.67,-1.91,1.39),(s*.14,-2.51,1.09),.155)
    spike((s*.53,-1.96,1.08),(s*.91,-1.57,1.22),.16)
    for j in range(4):
        x=s*(.084+j*.103)
        spike((x,-2.39+j*.048,.96),(x,-2.41+j*.048,.79-.043*(j%2)),.062,bone)
joint('Jaw',(0,-1.46,.86),'Skull')
tube([(0,-1.43,.88),(0,-1.91,.56),(0,-2.26,.46)],[(.59,.23),(.49,.16),(.27,.105)],rock,8,soft=False)
stone((0,-1.97,.664),(.32,.33,.054),(-16,0,0),lava,False)
for s in [-1,1]:
    tusk([(s*.52,-1.75,.88),(s*.63,-1.98,.76),(s*.57,-2.26,.56),(s*.34,-2.57,.22)],.19)
    for j in range(3):
        x=s*(.085+j*.117)
        spike((x,-2.23+j*.058,.46),(x,-2.26+j*.058,.65+.042*j),.054,bone)
legs=[]
for i,y in enumerate([-.96,.17,1.23]):
    for s in [-1,1]:
        name='Leg%d%s'%(i,'L' if s>0 else 'R')
        size=1-i*.1
        legs.append((name,i,s))
        joint(name,(s*.75,y,1.06),'Root')
        crust((s*1.06*size,y,1.02),(.402*size,.44*size,.4*size),7,4)
        tube([(s*.92*size,y,1.02),(s*1.43*size,y+.16,.79),(s*1.58*size,y-.17,.46),(s*1.58*size,y-.43,.26)],[.29,.27,.21,.17],rock,7,soft=False)
        crust((s*1.51*size,y-.04,.64),(.265*size,.32*size,.31*size),7,4)
        spike((s*1.48*size,y+.11,.73),(s*1.64*size,y+.45,1.06),.15)
        stone((s*1.59*size,y-.4,.255),(.26*size,.24*size,.17*size))
        for j in [-1,0,1]:
            x=s*(1.59+j*.16)*size
            tusk([(x,y-.45,.26),(x,y-.61,.24),(x+j*s*.04,y-.72,.17),(x+j*s*.115,y-.89+.09*abs(j),.02)],.103*size)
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
for name,length in [('Idle',96),('Walk',42),('Run',26),('Attack',43),('Hit',12),('Death',48)]:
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
        pose('Root',up=.018*idle+.046*stride*abs(sin(w))-.21*fall-.11*lift,forward=.64*slam-.23*lift-.15*hit)
        pose('Skull',-18*lift+9*slam+17*fall-11*hit+2*idle,0,5*hit)
        pose('Jaw',23*lift-17*slam+5*idle+9*hit)
        pose('Tail',-13*lift+6*slam,0,6*sin(w)*(1+stride))
        for leg,i,s in legs:
            phase=w+i*pi+(pi if s<0 else 0)
            pose(leg,14*sin(phase)*stride+(i-1)*15*lift, s*(fall*38-4*lift),up=.19*max(0,sin(phase))*stride+.08*lift)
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
bpy.data.libraries.write(str(art/'Slagback.blend'),{scene},fake_user=True,compress=True)
