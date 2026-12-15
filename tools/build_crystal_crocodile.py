"""Blender 5. Crystal crocodile, modelled from the supplied three-view sheet."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/crystal_crocodile'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='crystal_crocodile'
out=root/'assets/models/monsters/crystal_crocodile.glb'
scene=bpy.data.scenes.new("CrystalCrocodile")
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
skin=mat('Bog olive','565637',.04,.68)
ridge=mat('Scute','676747',.05,.63)
cream=mat('Belly','c0a682',.03,.68)
sand=mat('Plate edge','967958',.03,.66)
ivory=mat('Fangs','ffe6ba',.05,.42)
maw=mat('Throat','421919')
tongue=mat('Tongue','9b4540')
socket=mat('Socket','231b13')
ruby=mat('Garnet','d81519',.22,.25,.16)
red=mat('Vermilion','fa3030',.18,.24,.21)
wine=mat('Ruby shadow','9b0a1a',.24,.26,.12)
eye=mat('Ember','ff1606',.08,.21,2.4)
glint=mat('Spark','ffd699',.03,.25,3)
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
def rock(p,r,m=skin,rot=(0,0,0),n=8):
    R=Euler(tuple(map(radians,rot))).to_matrix()
    tube([V(p)+R@V((0,0,r[2]*z)) for z in (-.98,-.53,.22,.79,1)],
         [(r[0]*w,r[1]*w) for w in (.28,.84,1,.69,.21)],m,n,R@V((1,0,0)))
def gem(a,b,r):
    a,b=V(a),V(b)
    v=(b-a).normalized()
    x=v.cross(V((0,1,0))).normalized()
    y=v.cross(x)
    ring=[vert(a.lerp(b,.55)+r*(x*cos(k*tau/5)+y*sin(k*tau/5))) for k in range(5)]
    u,t=vert(a),vert(b)
    for k in range(5):
        face([ring[k-1],ring[k],t],[red,ruby,red,ruby,ruby][k])
        face([ring[k],ring[k-1],u],[ruby,wine,ruby,wine,ruby][k])
def claw(a,b,c,r):
    tube([a,b,c],[r,.72*r,.002],ivory,6)
joint('Hips',(0,0,1.08))
rock((0,.02,1.156),(.49,.434,.486))
joint('Spine',(0,0,1.26),'Hips')
tube([(0,.018,1.05),(0,.018,1.44),(0,-.076,1.81),(0,-.193,2.197),(0,-.291,2.45),(0,-.362,2.632)],
     [(.41,.36),(.444,.393),(.545,.478),(.746,.634),(.623,.55),(.39,.32)],skin,12,
     bones=['Hips',{'Hips':.55,'Spine':.45}]+['Spine']*4)
for i,(y,z,w) in enumerate([(-.332,1.129,.226),(-.384,1.348,.276),(-.436,1.58,.346),(-.562,1.826,.451),(-.706,2.085,.51)]):
    if i==0: part='Hips'
    else: part='Spine'
    tube([(0,y,z-.18),(0,y,z-.091),(0,y-.024,z+.09),(0,y+.016,z+.204)],
         [(.39*w,.065),(.92*w,.123),(w,.14),(.76*w,.096)],[sand,cream,cream],8)
for s in (-1,1):
    rock((s*.244,-.753,2.139),(.281,.172,.255),cream,(8,-s*28,0))
for i,(y,z,length) in enumerate([(-.252,2.549,.46),(.139,2.368,.517),(.309,2.003,.498),(.36,1.624,.405),(.393,1.302,.355)]):
    part='Spine' if i<4 else 'Hips'
    rock((0,y-.095,z),(.432,.183,.263),skin,(20,0,0))
    gem((0,y-.147,z-.153),(0,y+length,z+(.626 if i==0 else .44 if i==1 else .166)),.178-.013*i)
joint('Neck',(0,-.32,2.34),'Spine')
tube([(0,-.25,2.239),(0,-.536,2.506),(0,-.852,2.618),(0,-1.03,2.58)],
     [.508,.512,.41,.275],skin,10)
rock((0,-.79,2.315),(.337,.305,.341),cream,(15,0,0))
joint('Skull',(0,-.809,2.591),'Neck')
rock((0,-.993,2.625),(.428,.495,.345),skin,(6,0,0),10)
# Broad, scalloped upper jaw with a raised nostril pad.
tube([(0,-1.016,2.587),(0,-1.289,2.589),(0,-1.538,2.579),(0,-1.771,2.565),(0,-1.914,2.591),(0,-2.015,2.573)],
     [(.343,.204),(.34,.175),(.256,.123),(.233,.117),(.264,.139),(.201,.072)],skin,10)
rock((0,-1.522,2.468),(.243,.437,.056),maw)
rock((0,-1.19,2.362),(.246,.102,.193),maw,(-15,0,0))
for s in (-1,1):
    rock((s*.255,-1.132,2.487),(.182,.311,.172),ridge,(11,0,0))
    rock((s*.278,-1.299,2.682),(.097,.181,.113),socket,(24,0,-s*30))
    rock((s*.296,-1.339,2.69),(.076,.124,.056),eye,(31,0,-s*32))
    rock((s*.34,-1.416,2.692),(.016,.023,.04),glint,(12,0,0),6)
    tube([(.099*s,-1.573,2.708),(.237*s,-1.382,2.795),(.331*s,-1.14,2.889),(.367*s,-.895,2.985)],
         [.032,(.146,.089),(.117,.092),.004],ridge,6)
    rock((s*.136,-1.963,2.657),(.039,.075,.022),socket,(22,0,-s*24),6)
    for i,(y,x,l) in enumerate([(-1.967,.084,.093),(-1.876,.194,.164),(-1.746,.207,.097),(-1.61,.215,.119),(-1.482,.245,.092),(-1.349,.266,.103)]):
        z=2.516 if i<2 else 2.481
        claw((s*x,y,z),(s*x,y,z-.052),(s*(x-.018),y+.041,z-l),.049 if i!=1 else .06)
tube([(0,-1.526,2.675),(0,-1.169,2.897),(0,-.747,3.043)],[.026,.129,.003],skin,5)
joint('Jaw',(0,-1.006,2.438),'Skull')
tube([(0,-.897,2.412),(0,-1.151,2.362),(0,-1.389,2.34),(0,-1.806,2.358),(0,-1.954,2.385)],
     [(.253,.19),(.339,.206),(.279,.117),(.229,.082),(.162,.057)],cream,10)
rock((0,-1.539,2.41),(.233,.379,.066),maw)
rock((0,-1.56,2.452),(.147,.288,.052),tongue)
for s in (-1,1):
    for i in range(5):
        y=-1.873+.125*i
        x=s*(.157+.023*i)
        claw((x,y,2.39),(x,y,2.449),(x,y+.018,2.542 if i==1 else 2.498),.042)
# A skin-weighted chain carries a ventral stripe and individual dorsal crystals.
path=[(0,.14,1.14),(0,.487,.911),(0,.84,.661),(0,1.24,.518),(0,1.64,.473),(0,1.99,.485),(0,2.278,.526),(0,2.511,.569)]
r=[.406,.38,.307,.248,.18,.124,.072,.009]
chain=[]
for i,p in enumerate(path[:-1]):
    joint('Tail%d'%i,p,chain[-1] if i else 'Hips')
    chain.append(part)
    if i>0:
        q=V(p).lerp(V(path[i+1]),.32)+V((0,0,r[i]*.31))
        gem(q,q+V((0,.21,.487 if i==5 else .437-.048*i)),.138 if i==5 else .136-.013*i)
start=len(ids)
tube(path,r,skin,10,bones=['Hips']+[{chain[i-1]:.5,chain[i]:.5} for i in range(1,7)]+[chain[-1]])
for i in range(7):
    for j in (2,3,4): ids[start+1+10*i+j]=cream
for s,suf in [(-1,'.R'),(1,'.L')]:
    joint('Thigh'+suf,(s*.381,0,1.131),'Hips')
    tube([(s*.367,.024,1.285),(s*.45,-.05,1.048),(s*.56,-.256,.804),(s*.574,-.307,.624)],
         [.196,.327,.282,.213],skin,9)
    joint('Shin'+suf,(s*.574,-.307,.685),'Thigh'+suf)
    tube([(s*.574,-.3,.751),(s*.567,-.144,.503),(s*.574,.024,.372),(s*.578,-.037,.166)],
         [.229,.223,.171,.153],skin,8)
    joint('Foot'+suf,(s*.578,-.037,.186),'Shin'+suf)
    rock((s*.586,-.19,.137),(.309,.381,.137),skin)
    for i in (-1,0,1):
        x=s*.581+i*.192
        rock((x,-.417,.109),(.111,.175,.109))
        claw((x,-.491,.128),(x+i*.021,-.602,.097),(x+i*.057,-.739+.039*abs(i),.006),.094)
    joint('Arm'+suf,(s*.616,-.223,2.195),'Spine')
    rock((s*.739,-.214,2.14),(.335,.385,.437),skin,(8,s*26,0))
    tube([(s*.776,-.259,2.177),(s*.867,-.267,1.937),(s*.961,-.206,1.726),(s*.976,-.146,1.58)],
         [.253,.312,.227,.162],skin,8)
    gem((s*.901,-.507,2.091),(s*1.019,-.442,2.872),.174)
    gem((s*.987,-.433,2.115),(s*1.216,-.404,2.457),.098)
    gem((s*.632,-.018,2.257),(s*.735,.125,2.677),.096)
    joint('Forearm'+suf,(s*.967,-.18,1.665),'Arm'+suf)
    tube([(s*.962,-.173,1.731),(s*1.015,-.292,1.484),(s*1.096,-.47,1.282),(s*1.106,-.651,1.079)],
         [.156,.242,.192,.133],skin,8)
    for i in (-1,0,1):
        x=s*(1.14+.087*i)
        gem((x,-.651,1.188-.076*i),(x+s*(.098+.05*i),-.637,1.726-.174*abs(i)-.065*i),.086 if not i else .057)
    joint('Hand'+suf,(s*1.106,-.627,1.087),'Forearm'+suf)
    rock((s*1.102,-.709,.984),(.195,.161,.205))
    for i in (-1,1):
        x=s*(1.154+i*.089)
        tube([(x,-.731,.957),(x+s*.017,-.775,.826),(x,-.827,.747)],[.103,.092,.064],skin,6)
        claw((x,-.823,.781),(x-s*.045,-.916,.676),(x-s*.128,-.989,.618),.072)
    tube([(s*1.016,-.728,1.011),(s*.869,-.75,.93),(s*.808,-.812,.861)],[.114,.089,.057],skin,6)
    claw((s*.818,-.81,.889),(s*.768,-.87,.796),(s*.803,-.942,.721),.061)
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
for name,length in [('Idle',90),('Walk',40),('Run',24),('Attack',36),('Hit',12),('Death',45)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.53 if name=='Run' else 0
        idle=sin(w) if name=='Idle' else 0
        hit=curve(0,1,.6,.16,0) if name=='Hit' else 0
        rear=curve(0,.52,1,.89,.24,0,0,0,0) if name=='Attack' else 0
        strike=curve(0,0,0,0,.81,1,.46,.13,0) if name=='Attack' else 0
        bite=curve(0,1,.13,-2,-2,-26,-21,-5,0) if name=='Attack' else 0
        fall=curve(0,.02,.1,.25,.59,.94,1,.95,1) if name=='Death' else 0
        dy=.264*strike-.123*rear-.116*hit
        dz=-.05*pace*sin(w)**2-.124*strike-.673*fall
        pose('Hips',up=dz,forward=dy)
        pose('Spine',2*idle-4*pace+12*rear-14*strike+10*hit-61*fall,
             3*pace*sin(w)+12*fall,7*pace*sin(w)+14*hit,up=.021*idle)
        pose('Neck',-idle+5*rear-3*strike+9*fall,0,3*idle)
        pose('Skull',2*pace-4*rear+10*strike+9*hit+48*fall,22*fall,-3*pace*sin(w)-7*hit)
        pose('Jaw',31+4*idle+14*rear+bite-8*pace-12*hit-23*fall)
        for i,k in enumerate(chain):
            pose(k,(-dz*72 if i==0 else dz*54 if i==1 else 0),0,(3+pace)*sin(w-i*.5)*(1-fall))
        for s,suf in [(-1,'.R'),(1,'.L')]:
            step=s*pace*sin(w)
            lift=pace*max(0,s*cos(w))
            bend=17*lift+49*fall+10*strike
            pose('Thigh'+suf,-23*step-bend)
            pose('Shin'+suf,2*bend)
            pose('Foot'+suf,23*step-bend+7*lift)
            pose('Arm'+suf,19*step+15*rear-24*strike+34*fall,s*(2*idle-13*rear-24*fall))
            pose('Forearm'+suf,-13-2*idle-6*lift-22*rear+19*strike+29*fall)
            pose('Hand'+suf,9+4*idle-18*strike,0,7*hit)
    # Ground the lowest contact point after skinning, including the collapse.
    if name in ('Walk','Run','Attack','Death'):
        deps=bpy.context.evaluated_depsgraph_get()
        hips=rig.pose.bones['Hips']
        offsets=[]
        for frame in range(length+1):
            scene.frame_set(frame)
            low=min(v.co.z for v in obj.evaluated_get(deps).data.vertices)
            offsets.append(hips.location.y-low+.002)
        for frame,y in enumerate(offsets):
            scene.frame_set(frame)
            hips.location.y=y
            hips.keyframe_insert('location',index=1,frame=frame)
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
bpy.data.libraries.write(str(art/'CrystalCrocodile.blend'),{scene},fake_user=True,compress=True)
