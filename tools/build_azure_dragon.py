"""Run in Blender 5's scripting workspace. Builds a separate scene and exports it.
Set ROOT to the Godot directory if running from an unsaved text block.
"""
import bpy, bmesh, math, random, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
out = root / 'assets/models/monsters/azure_dragon.glb'
scene = bpy.data.scenes.new("Azure Dragon")
bpy.context.window.scene = scene
scene.render.fps = 30
link = scene.collection.objects.link
rng = random.Random(37)
# Staggered scales with a light lip and blue-black interstices.
n = 512
rand = np.random.default_rng(42)
y,x = np.mgrid[0:n,0:n] / n
def noise(res):
    g = rand.normal(size=(res,res))
    i,j = (x*res).astype(int),(y*res).astype(int)
    a,b = x*res-i,y*res-j
    return sum(g[(i+u)%res,(j+v)%res]*(a if u else 1-a)*(b if v else 1-b)
               for u in (0,1) for v in (0,1))
f = noise(6)*.52+noise(17)*.25+noise(51)*.12+noise(126)*.07
u,w=x*22,y*26
q=(u+.5*(w.astype(int)%2))%1-.5
d=(w-.85*q*q)%1
v=np.clip(.76+.08*f+.18*d-.25*np.exp(-d*19)+.2*np.exp((d-1)*23),.19,1)
rgba=np.stack((.205*v,.337*v,.641*v,v*0+1),axis=2)
tex = bpy.data.images.new('Cobalt scales',width=n,height=n,alpha=False)
tex.pixels.foreach_set(rgba.astype('f').ravel())
tex.pack()
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0,scales=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
    if scales:
        t=m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image=tex
        t.location=(-360,260)
        m.node_tree.links.new(t.outputs[0],p.inputs['Base Color'])
    mats.append(m)
    return len(mats)-1
hide=mat("Azure","345ab0",.12,.57,scales=True)
deep=mat("Indigo","192956")
ridge=mat("Sapphire","263978",.25)
edge=mat("Glacier","517ebc",.3)
silver=mat("Moonstone","a3c6ec",.24,.31)
tip=mat("Snow","f4fcff",.17,.29)
throat=mat("Throat","739ac3",.16)
web=mat("Lagoon","176073",.18)
fin=mat("Patina","379698",.25)
eye=mat("Aurora","16eeff",.13,.19,2.4)
black=mat("Pupil","050d20")
mouth=mat("Maw","341433")
tongue=mat("Tongue","a44878")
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
def oval(p,r,m,rot=(0,0,0),N=10):
    R=Euler(tuple(map(radians,rot))).to_matrix()
    angles=[pi*(i/7-.5)*.94 for i in range(8)]
    tube([V(p)+R@V((0,0,r[2]*sin(t))) for t in angles],[(r[0]*cos(t),r[1]*cos(t)) for t in angles],m,N,R@V((1,0,0)))
def spike(a,b,c,r,m=silver,end=tip):
    tube([a,b,c],[r,r*.61,.006],[m,end],7,soft=False)
def keel(a,b,c,w,m):
    # Raised blade-shaped plate with a sharp central ridge.
    tube([a,b,c],[(w*.56,w*.28),(w,w*.46),(.009,.009)],m,4,soft=False)
joint('Body',(0,0,1.6))
oval((0,.25,1.58),(1.01,1.41,.99),hide,N=16)
oval((0,-.48,1.79),(.96,.92,.99),hide,N=16)
for j in range(5):
    oval((0,-.575-j*.174,.917+j*.239),(.537,.512,.225),throat,(-21,0,0),14)
joint('Neck',(0,-.55,2.07),'Body')
tube([(0,-.23,1.87),(0,-.59,2.26),(0,-.93,2.57),(0,-1.34,2.61)],
     [.72,.78,.64,.47],hide,14,bones=['Body',{'Body':.48,'Neck':.52},'Neck','Neck'])
joint('Head',(0,-1.18,2.57),'Neck')
oval((0,-1.45,2.56),(.65,.76,.58),hide,(14,0,0),14)
tube([(0,-1.44,2.47),(0,-1.92,2.35),(0,-2.36,2.16),(0,-2.54,2.14)],
     [(.49,.39),(.42,.32),(.393,.23),(.259,.14)],hide,12)
oval((0,-2.08,2.066),(.36,.491,.096),mouth,(12,0,0))
for s in (-1,1):
    oval((.225*s,-2.443,2.264),(.071,.117,.046),black,(22,0,-s*18))
    oval((.444*s,-1.916,2.513),(.18,.279,.173),deep,(9,0,-s*33))
    oval((.486*s,-1.964,2.516),(.15,.202,.101),eye,(21,0,-s*33))
    oval((.556*s,-2.048,2.52),(.039,.039,.096),black,(13,0,0))
    oval((.534*s,-2.093,2.559),(.024,.024,.024),tip)
    tube([(.194*s,-2.207,2.534),(.463*s,-1.97,2.65),(.61*s,-1.58,2.875),(.685*s,-1.27,3.015)],
         [.032,(.178,.128),(.154,.15),.012],ridge,7,soft=False)
    spike((.428*s,-1.621,2.879),(.652*s,-1.15,3.327),(.685*s,-.451,3.667),.204)
    spike((.62*s,-1.56,2.498),(.84*s,-1.166,2.637),(.964*s,-.68,2.96),.148,edge,silver)
    for j in range(3):
        keel((.464*s,-1.69,2.54-.121*j),(.654*s,-1.42,2.461-.136*j),
             ((.86-.059*j)*s,-.873,2.543-.229*j),.212,edge if j==1 else ridge)
    for j in range(4):
        a=(s*(.28+.016*j),-2.37+.156*j,1.998+.047*j)
        spike(a,V(a)+V((.015*s,0,-.078)),V(a)+V((0,.044,-(.206 if j==1 else .126))),.051,tip,tip)
for j in range(3):
    keel((0,-2.192+j*.285,2.536+j*.192),(0,-1.884+j*.294,2.916+j*.146),
         (0,-1.417+j*.31,3.18+j*.175),.207,[ridge,edge])
joint('Jaw',(0,-1.58,2.2),'Head')
tube([(0,-1.49,2.236),(0,-1.982,1.973),(0,-2.36,1.865),(0,-2.478,1.869)],
     [.278,(.382,.171),(.33,.111),(.21,.072)],[ridge,throat,silver],12)
oval((0,-2.14,2.004),(.236,.347,.071),tongue,(14,0,0))
for s in [-1,1]:
    spike((s*.297,-2.264,1.908),(s*.325,-2.25,1.981),(s*.335,-2.235,2.046),.045)
joint('Breath',(0,-2.52,1.974),'Head')
# A lateral curl keeps the tip visible alongside the hind feet.
path=[(0,1,1.61),(.06,1.6,1.37),(.26,2.12,1.03),(.79,2.455,.713),
      (1.39,2.44,.515),(1.914,2.063,.404),(2.106,1.43,.345),(2.08,.757,.353),(1.879,.235,.417),(1.785,-.246,.6)]
r=[.641,.547,.472,.413,.363,.315,.274,.221,.145,.024]
tail=[]
for j,p in enumerate(path[:-1]):
    joint('Tail%d'%j,p,tail[-1] if j else 'Body')
    tail.append(part)
    if j<8:
        d=V(path[j+1])-V(p)
        spike(V(p)+V((0,0,r[j]*.73)),V(p)+d*.24+V((0,0,r[j]*1.3)),V(p)+d*.84+V((0,0,r[j]*1.53)),r[j]*.275,ridge,edge)
tube(path,r,hide,12,bones=['Body']+[{tail[j-1]:.5,tail[j]:.5} for j in range(1,len(tail))]+[tail[-1]])
spike(path[-2],path[-1],(1.81,-.54,.9),.145,edge,silver)
for j in range(8):
    part='Body' if j>=2 else 'Neck'
    y=-.97+.309*j
    z=[2.92,2.86,2.715,2.60,2.55,2.515,2.391,2.18][j]
    spike((0,y,z-.16),(0,y+.142,z+.218),(0,y+.466,z+.43-.022*j),.184,ridge,edge)
legs={}
for s,suffix in [(-1,'.R'),(1,'.L')]:
    for front in (True,False):
        label=('Front' if front else 'Hind')+suffix
        x=(.924 if front else .922)*s
        a,b,c=[V((x,y,z)) for y,z in ([(-.586,1.975),(-.116,1.015),(-1.09,.254)] if front else
                                     [(.87,1.595),(.035,.895),(1.074,.258)])]
        legs[label]=(a,b,c,front,s)
        joint('Upper'+label,a,'Body')
        oval(a,(.474,.565,.562),hide,(-12,0,0),12)
        tube([a,a.lerp(b,.47),b],[.411,.435,.291],hide)
        for j in range(3):
            p=a+V((s*.286,.02,.34-j*.204))
            keel(p+V((0,-.353,0)),p+V((s*.177,0,.043)),p+V((s*.205,.523,.122)),.198,ridge if j else edge)
        joint('Lower'+label,b,'Upper'+label)
        tube([b,b.lerp(c,.25),b.lerp(c,.65),c],[.295,.369,.27,.198],hide)
        oval(b,(.31,.327,.326),ridge)
        spike(b+V((s*.15,0,.068)),b+V((s*.263,.179,.137)),b+V((s*.326,.374,.337)),.121,edge,silver)
        joint('Foot'+label,c,'Lower'+label)
        oval(c+V((0,-.12,-.025)),(.384,.411,.22),hide)
        for j in [-1,0,1]:
            p=c+V((j*.237,-.36+abs(j)*.048,-.092))
            oval(p,(.156,.249,.15),ridge)
            spike(p+V((0,-.109,.025)),p+V((.018*j,-.267,.034)),p+V((.06*j,-.44,-.128)),.095)
    joint('Wing'+suffix,(.55*s,-.37,2.42),'Body')
    elbow=(.91*s,-.208,3.019)
    wrist=(1.197*s,.255,3.112)
    oval(elbow,(.169,.169,.175),ridge)
    oval(wrist,(.14,.14,.146),ridge)
    tube([(.52*s,-.392,2.35),elbow,wrist],[.216,.164,.13],ridge)
    spike(elbow,(.964*s,-.196,3.255),(.981*s,-.139,3.439),.105)
    fingers=[[(1.578,1.162,2.964),(1.533,2.331,2.074)],
             [(1.624,1.017,2.588),(1.769,1.96,1.548)],
             [(1.49,.79,2.344),(1.528,1.374,1.233)],
             [(1.207,.423,2.228),(.824,.68,1.491)]]
    paths=[]
    for j,(mid,end) in enumerate(fingers):
        q=V((mid[0]*s,*mid[1:]))
        e=V((end[0]*s,*end[1:]))
        points=[V(wrist)*(1-u)**2+q*(2*u*(1-u))+e*(u*u) for u in np.linspace(0,1,9)]
        paths.append(points)
        tube(points,np.linspace(.128 if not j else .078,.013,9),edge if j==0 else ridge,7)
    for j in range(3):
        prev=None
        for k in range(1,9):
            row=[]
            for h in range(7):
                t=h/6
                p=paths[j][k].lerp(paths[j+1][k],t)
                p+=V((s*.045,-.146*(k/8)**5,.196*(k/8)**5))*sin(pi*t)
                row.append(vert(p))
                if prev and h:
                    face([prev[h-1],prev[h],row[h],row[h-1]],fin if h in [1,6] else web)
            if not prev:
                apex=vert(wrist)
                for h in range(1,7): face([apex,row[h-1],row[h]],web)
            prev=row
mesh=bpy.data.meshes.new("Rimewing")
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new("Azure scales",mesh)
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
arm=bpy.data.armatures.new("Azure Dragon")
rig=bpy.data.objects.new("Azure Dragon",arm)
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
def solve(dy,dz,side,l1,l2):
    dist=max(.001,math.hypot(dy,dz))
    cs=lambda v: math.acos(max(-1,min(1,v)))
    return (math.atan2(dy,-dz)+side*cs((dist**2+l1*l1-l2*l2)/(2*dist*l1)),
            -side*cs((dist**2-l1*l1-l2*l2)/(2*l1*l2)))
for name,length in [('Idle',90),('Walk',40),('Run',24),('Attack',54),('Hit',9),('Death',39)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        run=name=='Run'
        gait=name in ('Run','Walk')
        hit=curve(0,1,.61,.09,0) if name=='Hit' else 0
        fall=curve(0,0,.21,.6,1,.935,1) if name=='Death' else 0
        rear=curve(0,.61,1,.24,0,0,0,0,0) if name in ['Attack','Death'] else 0
        cast=curve(0,0,0,.62,1,1,.94,.62,0) if name=='Attack' else 0
        idle=sin(w) if name=='Idle' else 0
        bob=(.084 if run else .038)*cos(2*w) if gait else 0
        dy=.133*cast-.118*hit-.126*rear
        dz=.047*idle+bob+.204*rear-.773*fall-.098*cast
        pose('Body',up=dz,forward=dy)
        pose('Neck',-25*rear+10*cast-10*hit+27*fall-2*idle,0,4*idle+9*hit)
        pose('Head',-16*rear+6*cast-13*hit+4*fall+4*bob,21*fall,2*idle-15*hit)
        pose('Jaw',6+3*idle+12*rear+25*cast+8*hit-5*fall)
        pose('Breath')
        for j,key in enumerate(tail):
            pose(key,0,
                 0,(3 if not gait else 4.7)*sin(w-.53*j)*(1-fall),up=-dz*[0,.18,.35,.32,.15,0,0,0,0][j])
        for s,suffix in [(-1,'.R'),(1,'.L')]:
            pose('Wing'+suffix,-8*rear+9*fall,s*(5*idle+74*bob-20*rear-12*cast+20*fall),
                 -s*(4*idle+36*rear+48*cast+16*hit))
        for label,(a,b,c,front,s) in legs.items():
            phase=w+(0 if (s>0)==front else pi)
            sweep=(.47 if run else .22)*sin(phase) if gait else 0
            lift=(.33 if run else .18)*max(0,cos(phase))**2 if gait else 0
            reach=sweep+(-.54 if front else .16)*fall+dy
            side=1 if front else -1
            rest=solve(c.y-a.y,c.z-a.z,side,(a-b).length,(c-b).length)
            bent=solve(c.y-a.y+reach,c.z-a.z+lift-dz,side,(a-b).length,(c-b).length)
            u,v=[math.degrees(x-y) for x,y in zip(bent,rest)]
            pose('Upper'+label,u)
            pose('Lower'+label,v)
            pose('Foot'+label,-u-v+lift*21)
    track=rig.animation_data.nla_tracks.new()
    track.name=name
    track.strips.new(name,0,act)
    track.mute=name!='Idle'
    act.use_fake_user=True
    rig.animation_data.action=None
scene.frame_start=0
scene.frame_end=90
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
