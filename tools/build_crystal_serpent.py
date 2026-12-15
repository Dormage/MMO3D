"""Three-headed crystal serpent. Run in Blender 5 to export the rig and six actions."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/crystal_serpent'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='crystal_serpent'
out=root/'assets/models/monsters/crystal_serpent.glb'
scene=bpy.data.scenes.new("CrystalSerpent")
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
skin=mat('Black plum','30233e',.16,.52)
shade=mat('Night','1d1429',.16,.53)
ridge=mat('Amethyst hide','47324e',.21,.48)
gold=mat('Sunstone','e59925',.36,.42)
honey=mat('Amber','ce8123',.3,.46)
tip=mat('Citrine','ffca53',.33,.32)
ruby=mat('Orchid','97239e',.22,.31,.19)
red=mat('Fuchsia','d547cb',.21,.27,.15)
wine=mat('Grape','650975',.24,.31)
maw=mat('Gullet','27092c')
tongue=mat('Palate','782276')
ivory=mat('Fangs','ffe5ae',.06,.39)
eye=mat('Venom','ce05f1',.05,.21,1.35)
spark=mat('Glint','ffbdff',.08,.24,3)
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
def tooth(a,b,c,r):
    tube([a,b,c],[r,r*.68,.002],ivory,6)
joint('Coil',(0,0,.32))
# Closed horizontal coil, gold underside and curved diamond inlays.
def radial(a,r=1.173,z=.322):
    return V((sin(a)*r,-cos(a)*r,z))
rings=[]
for i in range(64):
    a=tau*i/64
    rings.append([vert(radial(a,1.173+.324*cos(j*tau/12),.322+.32*sin(j*tau/12))) for j in range(12)])
for i,row in enumerate(rings):
    for j in range(12):
        face([rings[i-1][j-1],rings[i-1][j],row[j],row[j-1]],honey if j in (9,10) else skin)
for i in range(8):
    a=tau*i/8
    def mark(u,v):
        return vert(radial(a+u,1.507-1.42*v*v,.32+v))
    outlines=[]
    for f in (1,.43):
        outlines.append([mark(u*f,v*f) for u,v in [(0,.179),(.22,0),(0,-.179),(-.22,0)]])
    for j in range(4):
        face([outlines[0][j-1],outlines[0][j],outlines[1][j],outlines[1][j-1]],gold)
    if i:
        gem(radial(a,1.175,.542),radial(a-.205,1.28,.914 if i%2 else .809),.128)
rock((0,.016,.539),(.526,.534,.474),skin,n=12)
branches=[('Crown',0),('Left',1),('Right',-1)]
rolls={}
for label,s in branches:
    # Each neck has its own spline, continuous belly stripe and four flex joints.
    if s:
        guide=[(0,0,.62),(.27,.105,1.123),(.445,.21,1.571),(.569,.224,2.04),
               (.782,.137,2.482),(.987,-.051,2.698),(1.139,-.306,2.69)]
        guide=[V((s*x,y,z)) for x,y,z in guide]
        radii=[.317,.299,.273,.244,.237,.221,.209]
    else:
        guide=list(map(V,[(0,0,.302),(0,-.298,.944),(0,-.275,1.524),(0,.061,2.014),
                           (0,.258,2.567),(0,.157,3.126),(0,-.298,3.21)]))
        radii=[.467,.427,.377,.319,.286,.275,.232]
    bones=[]
    for k,i in enumerate((0,2,3,5)):
        joint(label+str(k),guide[i],bones[-1] if bones else 'Coil')
        bones.append(part)
    def sample(t):
        i=min(5,int(t)); u=t-i
        a,b,c,d=[guide[min(6,max(0,j))] for j in (i-1,i,i+1,i+2)]
        return b+.5*u*(c-a+u*(2*a-5*b+4*c-d+u*(3*(b-c)+d-a)))
    for i in range(25):
        t=i/4
        p=sample(t)
        tangent=(sample(min(6,t+.01))-sample(max(0,t-.01))).normalized()
        side=V((1,.36*s,0))
        side=(side-tangent*side.dot(tangent)).normalized()
        front=side.cross(tangent)
        r=float(np.interp(t,range(7),radii))
        w=float(np.interp(t,[0,1.5,2.5,3.5,5,6],[0,0,1,2,3,3]))
        k=min(int(w),2)
        weight={bones[k]:1-(w-k),bones[k+1]:w-k}
        row=[]
        for j in range(16):
            a=tau*j/16
            v=front*cos(a)+side*sin(a)
            row.append(vert(p+v*r*(1.018 if j in [0,1,15] and i%2 else 1),weight))
        if i:
            for j in range(16):
                color=(gold if i%2 else honey) if j in [15,0,1,2] else (ridge if j in [7,10] else skin)
                face([prev[j-1],prev[j],row[j],row[j-1]],color)
        else: face(row[::-1],skin)
        prev=row
        if i in ([14,18,21] if s else [9,12,15,18,21]):
            part=bones[round(w)]
            gem(p-front*(r*.69),p-front*(r+(.152 if s else .275))-tangent*.248,.118 if s else .146)
    face(row,skin)
    origin=guide[-1]
    angle=radians(32*s)
    R=Euler((0,0,angle)).to_matrix()
    scale=.874 if s else 1
    def local(q): return origin+R@V(q)*scale
    joint(label+'Head',origin,bones[-1])
    rolls[part]=angle
    start=len(verts)
    rock((0,-.101,.031),(.382,.458,.297),skin,n=10)
    tube([(0,-.085,.06),(0,-.37,.024),(0,-.611,-.009),(0,-.807,-.035),(0,-.913,-.052)],
         [(.317,.218),(.343,.195),(.254,.128),(.24,.114),(.183,.066)],skin,10)
    rock((0,-.553,-.113),(.236,.347,.047),maw)
    rock((0,-.278,-.199),(.219,.123,.216),maw)
    for h in [-1,1]:
        rock((h*.246,-.286,-.053),(.176,.303,.119),ridge,(9,0,-h*15))
        tube([(h*.27,-.28,-.056),(h*.388,-.053,-.044),(h*.482,.158,-.093)],[.124,.095,.004],[skin,gold],6)
        rock((h*.251,-.496,.078),(.092,.188,.108),wine,(21,0,-h*33))
        rock((h*.267,-.526,.087),(.078,.132,.052),eye,(21,0,-h*33))
        rock((h*.31,-.603,.095),(.015,.021,.043),spark,(0,0,0),6)
        rock((h*.12,-.86,.008),(.038,.054,.023),shade,(16,0,0),6)
        tube([(h*.105,-.698,.091),(h*.256,-.508,.19),(h*.303,-.255,.268),(h*.315,.099,.302)],
             [.019,.099,.104,.004],[skin,ruby,skin],6)
        tube([(h*.172,-.373,.149),(h*.272,-.128,.293),(h*.373,.324,.408)],
             [.059,(.124,.117),.002],[honey,gold],5)
        for j,(x,y,length) in enumerate([(.054,-.855,.092),(.187,-.806,.237),(.199,-.673,.129),(.229,-.522,.089)]):
            tooth((h*x,y,-.089),(h*x,y-.01,-.154),(h*(x+.013 if j==1 else x-.017),y+.031,-.102-length),.05 if j==1 else .03)
    tube([(0,-.847,.032),(0,-.605,.123),(0,-.355,.248),(0,-.076,.346),(0,.229,.595 if not s else .477)],
         [.026,(.073,.045),(.093,.069),(.134,.116),.001],[gold,honey,gold,tip],5)
    joint(label+'Jaw',local((0,-.192,-.138)),label+'Head')
    rolls[part]=angle
    tube([(0,-.145,-.143),(0,-.383,-.201),(0,-.68,-.207),(0,-.841,-.183)],
         [(.231,.099),(.248,.085),(.166,.052),(.124,.041)],[honey,gold,honey],9)
    rock((0,-.506,-.158),(.184,.316,.063),tongue)
    for h in [-1,1]:
        for j in range(5):
            x=h*(.107+.027*j)
            y=-.783+.109*j
            tooth((x,y,-.17),(x,y,-.128),(x,y+.018,-.052 if j==0 else -.089),.031)
    for i in range(start,len(verts)): verts[i]=local(verts[i])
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
    b.roll=rolls.get(name,0)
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
for name,length in [('Idle',96),('Walk',40),('Run',24),('Attack',48),('Hit',13),('Death',54)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.65 if name=='Run' else 0
        fall=curve(0,.01,.05,.22,.46,.74,.91,.98,1) if name=='Death' else 0
        hit=curve(0,.97,.65,.16,0) if name=='Hit' else 0
        pose('Coil',z=pace*5*sin(w))
        for label,s in branches:
            phase=w+2*s
            u=t-s*.135
            def pulse(c,r): return max(0,1-abs(u-c)/r)**2 if name=='Attack' else 0
            lift=pulse(.25,.23)
            strike=pulse(.56,.201)
            sway=sin(phase)*(1-fall)
            pose(label+'0',-3*pace+6*hit-14*strike-56*fall,2*sway+s*12*fall)
            pose(label+'1',8*lift-15*strike+2*sway-24*fall,3*sway,4*sway)
            pose(label+'2',-2*sway-6*hit+4*lift-12*fall,-3*sway,3*sway)
            pose(label+'3',4*sway+11*hit+3*pace+21*fall,-2*sway)
            pose(label+'Head',-3*sway+11*strike+66*fall,9*hit,-11*s*strike+5*sway)
            pose(label+'Jaw',37+6*sway+14*lift-31*strike-24*fall-11*hit)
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
bpy.data.libraries.write(str(art/'CrystalSerpent.blend'),{scene},fake_user=True,compress=True)
