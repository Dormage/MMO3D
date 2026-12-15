"""Blender 5. Build the Dune Reaver from the three-view desert creature concept."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/dune_reaver'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='dune_reaver'
out=root/'assets/models/monsters/dune_reaver.glb'
scene=bpy.data.scenes.new("DuneReaver")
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
skin=mat('Umber hide','653132',.06,.68)
jointmat=mat('Shadowed joints','402130',.1,.61)
sand=mat('Sunbaked sandstone','cf7840',.13,.53)
amber=mat('Honey edges','f1a653',.22,.42)
rust=mat('Burnt sienna','a45130',.14,.55)
gold=mat('Hammered gold','ffbd4b',.68,.29)
ivory=mat('Bone','ffe2a1',.08,.38)
maw=mat('Throat','220c20')
gum=mat('Gums','611534')
tongue=mat('Tongue','b72a58')
ruby=mat('Amethyst','a114b4',.24,.22,.21)
wine=mat('Geode','590e68',.22,.31)
red=mat('Orchid','ee58f7',.18,.24,.46)
eye=mat('Witchfire','eb10ff',.1,.16,2.4)
glint=mat('Eye glint','fff2ff',.04,.21,4)
silk=mat('Crimson','b01220',.05,.68)
fold=mat('Bordeaux','770c1e',.02,.77)
# Fine mineral mottling, shared by the raised carapace.
n=512
rand=np.random.default_rng(116)
y,x=np.mgrid[0:n,0:n]/n
def noise(res):
    g=rand.normal(size=(res,res))
    i,j=(x*res).astype(int),(y*res).astype(int)
    a,b=x*res-i,y*res-j
    return sum(g[(i+u)%res,(j+v)%res]*(a if u else 1-a)*(b if v else 1-b)
               for u in (0,1) for v in (0,1))
v=np.clip(.94+.064*noise(7)+.043*noise(22)+.04*noise(98)+.022*noise(256),.58,1.14)
v-=.10*np.exp(-abs(3*noise(6)+noise(14))*45)
tex=bpy.data.images.new('Dune ochre',width=n,height=n,alpha=False)
tex.pixels.foreach_set(np.stack((.86*v,.508*v,.268*v,v*0+1),axis=2).astype('f').ravel())
tex.pack()
tree=mats[sand].node_tree
im=tree.nodes.new('ShaderNodeTexImage')
im.image=tex
tree.links.new(im.outputs[0],tree.nodes.get('Principled BSDF').inputs['Base Color'])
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
def plate(p,w,d,h,angle=0):
    # Ridged chevrons are deeper on the centerline. The underside is recessed.
    R=Euler((radians(angle),0,0)).to_matrix()
    for i,(z,r) in enumerate([(-.38,.69),(-.32,1),(-.225,.999),(.19,.835),(.44,.55)]):
        row=[]
        for j in range(16):
            a=tau*j/16
            tip=abs(cos(2*a))**4
            row.append(vert(V(p)+R@V((sin(a)*w*r,-cos(a)*d*r,h*(z-tip*(.31 if i<3 else .11))))))
        if not i: face(row[::-1],jointmat)
        else:
            for j in range(16):
                color=[skin,amber,sand,rust][i-1]
                face([prev[j-1],prev[j],row[j],row[j-1]],color)
        prev=row
    face(row,rust)
def blade(a,b,c,r,m=sand):
    tube([a,b,c],[r,r*.71,.003],[m,amber],5)
def ring(p,r):
    arc=[V(p)+V((r*sin(t),0,r*cos(t))) for t in np.linspace(0,tau,17)]
    tube(arc,[.021]*len(arc),gold,6,axis=(0,1,0))
def ribbon(points,widths,axis):
    for i,(p,w) in enumerate(zip(points,widths)):
        row=[]
        for k in range(9):
            pt=V(p)+V(axis)*(w*(k-4)/4)
            pt.y+=.016*cos(k*1.6+i*.8)
            if i==len(points)-1:
                pt.z+=[0,.11,.24,.17,.09,.13,.26,.18,.04][k]
            row.append(vert(pt))
        if i:
            for k in range(1,9):
                if i==len(points)-2 and k==3:continue
                face([prev[k-1],prev[k],row[k],row[k-1]],fold if k in (1,5,8) else silk)
        prev=row
joint('Burrow',(0,0,0))
rng=np.random.default_rng(61)
# Broken shale and a low skirt of sand conceal the emergence point.
for j in range(30):
    a=tau*j/30
    u=V((sin(a),cos(a),0))
    p=u*rng.uniform(.68,1.82)
    h=rng.uniform(.07,.34)
    rock(p+V((0,0,.025)),(.49,.39,h*.42),sand if j%3 else amber,n=6)
    if j%2==0:
        tube([p+V((0,0,-.035)),p+u*.175+V((0,0,h*.52)),p+u*.39+V((0,0,h))],
             [.219,.166,.002],[rust,sand],5)
for s in [-1,1]:
    blade((s*.833,-.233,.024),(s*1.083,-.18,.389),(s*1.366,-.06,.831),.244)
    blade((s*.785,-.742,.027),(s*1.006,-.765,.207),(s*1.258,-.86,.354),.197)
gem((-.648,-.855,.032),(-1.082,-.89,.598),.151)
gem((.636,.691,.047),(1.159,.97,.748),.183)
tube([(0,0,.002),(0,0,.046),(0,0,.149)],[(1.749,1.441),(1.528,1.388),(.814,.891)],[sand,amber],19)
for k in range(len(verts)): verts[k].z=max(.001,verts[k].z)
for j in range(28):
    a=tau*j/28
    p=V((1.21*sin(a),1.04*cos(a),.018))
    u=V((sin(a),cos(a),0))
    tube([p,p+.21*u+V((0,0,.057)),p+rng.uniform(.36,.88)*u+V((0,0,.014))],
         [(.134,.014),(.159,.048),.002],[sand,amber],5,axis=(-cos(a),sin(a),0))
joint('Root',(0,0,.19),'Burrow')
joint('Waist',(0,.24,1.236),'Root')
joint('Chest',(0,.334,2.147),'Waist')
tube([(0,-.152,-.112),(0,-.049,.493),(0,.24,1.197),(0,.382,1.762),(0,.344,2.181),(0,.165,2.626),(0,-.09,2.981),(0,-.339,3.187)],
    [(.858,.842),(.748,.702),(.562,.491),(.39,.396),(.426,.411),(.605,.518),(.584,.49),(.372,.344)],skin,12,
    bones=['Root','Root',{'Root':.61,'Waist':.39},'Waist',{'Waist':.4,'Chest':.6},'Chest','Chest','Chest'])
for i,(y,z,w,d,h,a) in enumerate([(-.086,.64,.85,.82,.629,-17),(.166,1.19,.719,.69,.677,-18),
    (.307,1.694,.518,.564,.575,-9),(.343,2.094,.499,.52,.535,8),(.199,2.463,.6,.596,.514,15),(-.025,2.805,.695,.599,.521,19)]):
    part=['Root','Root','Waist','Waist','Chest','Chest'][i]
    plate((0,y,z),w,d,h,a)
    gem((0,y+d*.59,z-.144),(0,y+d+.242,z+.165),.121 if i<4 else .159)
plate((0,.091,3.062),.722,.618,.534,4)
gem((0,.535,2.839),(0,.922,3.368),.171)
joint('Head',(0,-.206,3.109),'Chest')
rock((0,-.483,3.236),(.611,.688,.476),skin,n=12)
# Palate and dark recess behind both rows of teeth.
rock((0,-.882,3.078),(.382,.406,.132),maw)
rock((0,-.679,2.952),(.346,.21,.328),gum)
rock((0,-.822,2.971),(.313,.143,.273),maw)
tube([(0,-.566,3.313),(0,-.892,3.308),(0,-1.207,3.24),(0,-1.361,3.159)],
     [(.53,.295),(.424,.216),(.283,.149),(.171,.066)],sand,10)
for s in (-1,1):
    rock((s*.305,-1.014,3.268),(.157,.213,.108),maw,(17,0,-s*44))
    rock((s*.347,-1.102,3.286),(.088,.125,.043),eye,(21,-s*11,-s*39))
    rock((s*.384,-1.196,3.291),(.017,.016,.029),glint,n=6)
    tube([(s*.026,-1.373,3.217),(s*.227,-1.11,3.432),(s*.474,-.782,3.565),(s*.634,-.347,3.644)],
         [.019,.119,.168,.008],[amber,sand,rust],6)
    rock((s*.067,-1.354,3.187),(.045,.042,.023),jointmat,(28,0,-s*28),6)
    blade((s*.252,-.958,3.164),(s*.456,-.799,3.184),(s*.683,-.61,3.228),.097)
    # Flared hood with a peaked gold leading edge and swept horn.
    tube([(s*.255,-.409,3.408),(s*.545,-.432,3.417),(s*.912,-.438,3.258),(s*1.232,-.547,2.986)],
         [(.504,.258),(.538,.209),(.363,.107),.003],[sand,sand,amber],7,axis=(0,1,0))
    tube([(s*.325,-.954,3.463),(s*.623,-.928,3.43),(s*.967,-.778,3.239),(s*1.231,-.55,2.99)],
         [.067,.082,.041,.002],amber,5)
    tube([(s*.687,-.201,3.24),(s*.831,-.055,3.479),(s*.849,.06,3.664),(s*.742,.228,3.872)],
         [.174,.134,.078,.002],[rust,sand,amber],6)
    for i,(x,y,z,h) in enumerate([(.034,-1.328,3.141,.089),(.101,-1.291,3.132,.132),(.181,-1.246,3.143,.289),(.246,-1.146,3.132,.135),(.304,-1.029,3.131,.174),(.329,-.932,3.121,.101)]):
        tube([(x*s,y,z),((x+.011)*s,y-.034,z-h*.48),((x-.009)*s,y-.003,z-h)],
             [.054 if i==2 else .036,.028,.002],ivory,7)
plate((0,-.315,3.528),.58,.65,.421,8)
tube([(0,-1.24,3.312),(0,-.828,3.612),(0,-.449,3.881),(0,.104,4.211)],
     [.042,.242,.214,.003],[amber,sand,amber],5)
gem((0,-1.179,3.448),(0,-.831,3.983),.159)
for i in range(2):
    gem((0,-.198+.401*i,3.606-.207*i),(0,.16+.52*i,3.968-.189*i),.145)
joint('Mandible',(0,-.611,3.055),'Head')
tube([(0,-.523,3.025),(0,-.78,2.947),(0,-1.076,2.958),(0,-1.419,2.994)],
     [(.344,.175),(.354,.133),(.249,.086),(.156,.063)],[rust,sand,amber],9)
rock((0,-.996,3.021),(.272,.343,.066),gum)
rock((0,-1.073,3.065),(.142,.244,.079),tongue)
for s in (-1,1):
    blade((s*.272,-.826,2.952),(s*.381,-.642,2.966),(s*.456,-.444,3.074),.124)
    for i in range(6):
        x=s*(.061+i*.047); y=-1.388+.106*i
        tube([(x,y,3.002),(x,y-.009,3.065),(x*.95,y-.069,3.162+.046*(i==2))],[.035,.024,.002],ivory,6)
for s,suf in [(-1,'.R'),(1,'.L')]:
    shoulder=V((s*.639,.055,2.673)); elbow=V((s*1.136,-.114,2.326)); wrist=V((s*1.388,-.761,2.253))
    joint('Arm'+suf,shoulder,'Chest')
    tube([shoulder,shoulder.lerp(elbow,.488),elbow],[.192,.153,.106],jointmat)
    tube([shoulder.lerp(elbow,t) for t in (.15,.46,.54,.79)],[.226,.19,.152,.113],[rust,amber,sand],7)
    plate(shoulder,.399,.333,.392,9)
    rock(elbow,(.154,.159,.137),skin)
    joint('Reach'+suf,elbow,'Arm'+suf)
    tube([elbow,elbow.lerp(wrist,.25),elbow.lerp(wrist,.41),elbow.lerp(wrist,.77),wrist],
         [.124,.19,.22,.139,.135],[skin,sand,amber,rust],8)
    for t in (.06,.17):
        p=elbow.lerp(wrist,t)
        tube([p,p+V((s*.016,-.05,0))],[.151,.154],jointmat,8)
    joint('Pincer'+suf,wrist,'Reach'+suf)
    rock(wrist,(.264,.283,.233),jointmat)
    tube([(s*1.176,-.553,2.179),(s*1.31,-.761,2.351),(s*1.519,-.94,2.244),(s*1.792,-1.001,2.047)],
         [.107,.198,.252,.081],[rust,sand,amber],7)
    gem((s*1.503,-.928,2.252),(s*1.71,-.79,2.772),.154)
    tube([(s*1.316,-.954,2.301),(s*1.567,-1.131,2.241),(s*1.782,-1.224,2.086)],
         [.021,.064,.004],[amber,sand],5)
    gem((s*1.382,-.918,2.299),(s*1.387,-.94,2.638),.084)
    tube([(s*1.458,-.834,2.259),(s*1.72,-1.032,2.063),(s*1.829,-1.158,1.883),
          (s*1.777,-1.276,1.605),(s*1.632,-1.389,1.352),(s*1.369,-1.57,1.017)],
         [.124,.203,.231,.167,.089,.003],[rust,sand,sand,amber,amber],6)
    blade((s*1.88,-1.183,1.782),(s*1.942,-1.174,2.036),(s*1.869,-1.053,2.285),.136)
    joint('Thumb'+suf,(s*1.329,-.802,2.148),'Pincer'+suf)
    tube([(s*1.372,-.79,2.216),(s*1.244,-.949,2.054),(s*1.222,-1.062,1.922),(s*1.294,-1.224,1.692)],
         [.122,.116,.093,.003],[skin,sand,amber],6)
    for k in (0,1):
        p=V((s*.596,-.376,2.814)) if k==0 else V((s*.544,-.49,1.17))
        joint(('Sash' if k==0 else 'Tie')+suf,p,'Chest' if k==0 else 'Root')
        ring(p,.115 if not k else .086)
        ribbon([p+V((s*x,y,z))*(.69 if k else 1) for x,y,z in [(0,0,-.078),(.03,-.138,-.209),(.011,-.183,-.537),(.121,-.24,-.847),(.157,-.288,-1.13)]],
               [.06,.111,.095,.102,.107],(1,0,0))
    p=V((s*.563,.42,2.943))
    joint('Pennant'+suf,p,'Chest')
    ring(p,.139)
    if s==1:
        ribbon([p+V((x,y,z)) for x,y,z in [(0,0,-.045),(-.18,.387,-.07),(-.18,.655,-.216),(.019,.888,-.26),(.26,1.25,-.495)]],
               [.081,.167,.136,.151,.117],(.743,0,.62))
    else:
        ribbon([p+V((s*x,y,z)) for x,y,z in [(0,0,-.035),(-.109,.364,-.051),(-.301,.766,-.161),
            (-.484,1.14,-.357),(-.687,1.458,-.371),(-1.074,1.827,-.928)]],
           [.097,.162,.148,.142,.159,.183],(.82,0,.62))
    p=V((s*.414,.56,1.997))
    joint('Streamer'+suf,p,'Waist')
    ribbon([p+V((s*x,y,z)) for x,y,z in [(0,0,0),(.09,.394,-.106),(.125,.724,-.094),(.19,1.148,-.341)]],
           [.108,.117,.086,.129],(.64,0,.76))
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
        pose('Burrow',z=pace*3*wave)
        pose('Root',1.8*wave-3*pace,2*wave,4*wave,up=.041*wave+.069*pace*sin(2*w)-4.31*sink)
        pose('Waist',6*lift-8*snap+6*hit,-2*wave,4*pace*wave)
        pose('Chest',4*lift-13*snap+7*hit+4*pace-24*sink,3*hit,-4*wave)
        pose('Head',-4*lift+7*snap-4*hit+3*wave,7*hit,6*wave)
        pose('Mandible',57+5*wave+13*lift-53*snap-22*hit-32*sink)
        for s,suf in [(-1,'.R'),(1,'.L')]:
            pose('Arm'+suf,-9*lift+11*snap+s*pace*12*wave,s*(4*wave-26*lift+16*sink),-s*14*snap)
            pose('Reach'+suf,-16*lift+11*snap+s*6*wave,0,-s*19*snap)
            pose('Pincer'+suf,-5*wave+9*lift-11*snap,s*(4*wave-17*lift+26*snap))
            pose('Thumb'+suf,0,s*(6*wave+14*lift-23*snap))
            pose('Sash'+suf,8*wave+19*pace-22*snap,s*5*wave)
            pose('Tie'+suf,11*wave+12*pace,s*9*wave)
            pose('Pennant'+suf,8*sin(w+s)+5*pace+11*snap,3*wave,s*7*wave)
            pose('Streamer'+suf,9*sin(w-s)+6*pace,0,s*11*wave)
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
bpy.data.libraries.write(str(art/'DuneReaver.blend'),{scene},fake_user=True,compress=True)
