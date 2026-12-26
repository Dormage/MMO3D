"""Run in Blender 5's scripting workspace. Builds a separate scene and exports it.
Set ROOT to the Godot directory if running from an unsaved text block.
"""
import bpy, bmesh, math, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
out = root / 'assets/models/monsters/rimefang.glb'
scene = bpy.data.scenes.new("Rimefang")
bpy.context.window.scene = scene
scene.render.fps = 30
link = scene.collection.objects.link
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
rgba=np.stack((.26*v,.26*v,.296*v,v*0+1),axis=2)
tex = bpy.data.images.new('Obsidian scales',width=n,height=n,alpha=False)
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
hide=mat("Slate","383946",.12,.57,scales=True)
deep=mat("Indigo","15141e")
ridge=mat("Sapphire","343653",.25)
edge=mat("Glacier","667ba0",.3)
silver=mat("Moonstone","9ae4fa",.24,.31)
tip=mat("Snow","f4fcff",.17,.29)
throat=mat("Throat","454653",.16)
web=mat("Lagoon","263557",.18)
fin=mat("Patina","60658a",.25)
eye=mat("Aurora","89fffe",.13,.19,1.35)
black=mat("Pupil","050d20")
mouth=mat("Maw","341433")
tongue=mat("Tongue","72354d")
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

def scute(a,b,width,n,body=ridge,lip=edge):
    """Convex shield overlapping the next segment, with a bright bevel."""
    a,b=V(a),V(b)
    n=V(n).normalized()
    side=(b-a).cross(n).normalized()*width
    points=[a,a.lerp(b,.25)+side,a.lerp(b,.62)+side*.84,b,
            a.lerp(b,.62)-side*.84,a.lerp(b,.25)-side]
    crown=a.lerp(b,.46)+n*width*.61
    rim=[vert(p) for p in points]
    inner=[vert(p.lerp(crown,.18)) for p in points]
    high=vert(crown)
    for i in range(6):
        face([rim[i-1],rim[i],inner[i],inner[i-1]],lip if i in (3,4) else body)
        face([inner[i-1],inner[i],high],body)
    face(rim[::-1],body)

def shard(a,b,c,r):
    # A slate socket, a luminous shaft and a snow-white fracture plane.
    tube([a,V(a).lerp(V(b),.31),b,c],[r*.83,r,r*.75,.003],[edge,silver,tip],5,soft=False)

joint('Body',(0,0,1.6))
oval((0,.25,1.58),(1.13,1.53,1.03),hide,N=16)
oval((0,-.48,1.79),(1.06,1.03,1.03),hide,N=16)
for j in range(5):
    oval((0,-.575-j*.174,.917+j*.239),(.537,.512,.225),throat,(-21,0,0),14)
    y=-.99-j*.17
    z=.94+j*.239
    scute((0,y-.22,z+.19),(0,y+.014,z-.22),.55,(0,-1,-.38),ridge,fin)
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
    oval((.49*s,-1.972,2.51),(.145,.195,.089),eye,(30,0,-s*33))
    oval((.587*s,-2.077,2.511),(.023,.037,.083),black,(24,0,-s*33),7)
    oval((.534*s,-2.093,2.559),(.014,.014,.014),tip)
    tube([(.194*s,-2.207,2.534),(.463*s,-1.97,2.65),(.61*s,-1.58,2.875),(.685*s,-1.27,3.015)],
         [.032,(.178,.128),(.154,.15),.012],ridge,7,soft=False)
    # Moon-white crescents sweep around the cheek, then hook up behind the crown.
    horn=[(.45,-1.89,2.60),(.681,-1.68,2.694),(.91,-1.49,2.80),(1.08,-1.28,3.05),
          (1.13,-1.11,3.24),(1.04,-.96,3.51),(.77,-.88,3.78)]
    tube([(s*x,y,z) for x,y,z in horn],[.123,.239,.233,.184,.146,.103,.003],
         [edge,silver,silver,tip,tip,tip],9,soft=False)
    for k in range(3):
        q=V(horn[k+1]); q.x*=s
        d=V(horn[k+2])-V(horn[k+1]); d.x*=s
        radius=[.245,.24,.188][k]
        tube([q,q+d*.22,q+d*.33],[radius,radius*1.07,radius*.98],[fin,silver],9,soft=False)
    scute((.484*s,-1.99,2.379),(.888*s,-1.04,2.278),.24,(s,-.48,0),ridge,silver)
    shard((.603*s,-1.613,2.31),(.77*s,-1.32,2.329),(1.01*s,-.791,2.46),.139)
    for j in range(3):
        keel((.464*s,-1.69,2.54-.121*j),(.654*s,-1.42,2.461-.136*j),
             ((.86-.059*j)*s,-.873,2.543-.229*j),.212,edge if j==1 else ridge)
    for j in range(4):
        a=(s*(.28+.016*j),-2.37+.156*j,1.998+.047*j)
        spike(a,V(a)+V((.026*s,0,-.076)),V(a)+V((0,.044,-(.22 if j==1 else .14))),.05,tip,tip)
    # Hooked sabres protrude either side of the lower jaw even with the mouth shut.
    tube([(.332*s,-2.12,2.14),(.405*s,-2.139,2.024),(.446*s,-2.136,1.848),
          (.42*s,-2.057,1.59)],[.124,.106,.071,.003],[edge,silver,tip],7,soft=False)
# Split diadem and frosted bridge of the nose.
for s in [-1,1]:
    keel((.035*s,-2.34,2.404),(.225*s,-1.918,2.84),(.47*s,-1.31,3.293),.20,[silver,tip])
    keel((.19*s,-2.15,2.54),(.39*s,-1.933,2.717),(.55*s,-1.65,2.87),.12,silver)
scute((0,-1.32,3.157),(0,-2.34,2.421),.329,(0,-.53,1),ridge,edge)
scute((0,-1.45,3.212),(0,-2.134,2.726),.153,(0,-.57,1),silver,tip)
shard((0,-1.58,2.995),(0,-1.242,3.418),(0,-.921,3.961),.188)
joint('Jaw',(0,-1.58,2.2),'Head')
tube([(0,-1.49,2.236),(0,-1.982,1.973),(0,-2.36,1.865),(0,-2.478,1.869)],
     [.278,(.382,.171),(.33,.111),(.21,.072)],[ridge,throat,ridge],12)
oval((0,-2.14,2.004),(.236,.347,.071),tongue,(14,0,0))
for s in [-1,1]:
    spike((s*.297,-2.264,1.908),(s*.325,-2.25,1.981),(s*.335,-2.235,2.046),.045)
    keel((s*.11,-2.16,1.846),(s*.187,-2.007,1.789),(s*.27,-1.73,1.546),.098,[edge,silver])
joint('Breath',(0,-2.52,1.974),'Head')
# A lateral curl keeps the tip visible alongside the hind feet.
path=[(0,1,1.61),(.01,1.63,1.39),(.09,2.17,1.09),(.32,2.64,.81),
      (.73,3.03,.615),(1.24,3.26,.51),(1.80,3.31,.48),(2.32,3.14,.46),(2.78,2.83,.47),(3.04,2.51,.50)]
r=[.74,.65,.56,.52,.45,.39,.33,.287,.235,.164]
tail=[]
for j,p in enumerate(path[:-1]):
    joint('Tail%d'%j,p,tail[-1] if j else 'Body')
    tail.append(part)
    if j<8:
        d=V(path[j+1])-V(p)
        # Overlapping articulated tail armor.
        tube([V(p)-d*.2,V(p)+d*.42,V(p)+d*.93],[r[j]*.93,r[j]*1.06,r[j]*1.01],ridge,12,axis=(0,0,1))
        crown=V(p)+V((0,0,r[j]))
        scute(crown-d*.33,crown+d*.98,r[j]*.68,(0,0,1),fin,edge)
        shard(crown+d*.21,crown+d*.49+V((0,0,.24)),crown+d*1.27+V((0,0,.42-.023*j)),r[j]*.25)
tube(path,r,hide,12,bones=['Body']+[{tail[j-1]:.5,tail[j]:.5} for j in range(1,len(tail))]+[tail[-1]])
scute((2.83,2.72,.56),(3.49,1.814,.612),.405,(0,0,1),edge,silver)
for k in range(-2,3):
    root_tip=V(path[-2])+V((.065*k,.044*k,.09-.028*abs(k)))
    shard(root_tip,root_tip+V((.44+.144*k,-.57+.098*k,.214)),
          root_tip+V((.87+.226*k,-1.32+.16*k+.099*k*k,.454-.116*k*k)),.201)
for j in range(8):
    part='Body' if j>=2 else 'Neck'
    y=-.97+.309*j
    z=[2.92,2.86,2.715,2.60,2.55,2.515,2.391,2.18][j]
    shard((0,y,z-.16),(0,y+.171,z+.31),(0,y+.577,z+.631-.032*j),.209)
    for side in (-1,1):
        keel((.22*side,y-.16,z-.16),(.31*side,y+.09,z+.02),(.48*side,y+.435,z+.26),.146,silver if j%2==0 else edge)
legs={}
wing_uv={}
for s,suffix in [(-1,'.R'),(1,'.L')]:
    for front in (True,False):
        label=('Front' if front else 'Hind')+suffix
        x=(1.04 if front else 1.00)*s
        a,b,c=[V((x,y,z)) for y,z in ([(-.586,1.975),(-.116,1.015),(-1.09,.254)] if front else
                                     [(.87,1.595),(.035,.895),(1.074,.258)])]
        legs[label]=(a,b,c,front,s)
        joint('Upper'+label,a,'Body')
        oval(a,(.532,.595,.63),hide,(-12,0,0),12)
        tube([a,a.lerp(b,.47),b],[.48,.49,.332],hide)
        scute(a+V((s*.201,-.549,.183)),a+V((s*.41,-.398,-.353)),.356,(s,-1,.1),ridge,fin)
        scute(a+V((s*.35,-.228,.374)),a+V((s*.55,.333,-.14)),.36,(s,0,.3),edge,silver)
        for j in range(3):
            p=a+V((s*.286,-.09+j*.202,.31-j*.203))
            shard(p+V((.06*s,-.22,-.13)),p+V((.312*s,.014,.152)),
                  p+V(((.52+.079*j)*s,.20+j*.148,.686-j*.114)),.19)
        joint('Lower'+label,b,'Upper'+label)
        tube([b,b.lerp(c,.25),b.lerp(c,.65),c],[.345,.427,.32,.239],hide)
        oval(b,(.31,.327,.326),ridge)
        for j in range(3 if front else 2):
            p=b.lerp(c,.34+j*.195)
            scute(p+V((s*.336,-.078,.17)),p+V((s*.38,.042,-.222)),.246,(s,-.11,0),ridge,edge)
        if front:
            shard(b+V((.276*s,-.244,-.34)),b+V((.465*s,-.147,-.131)),b+V((.562*s,.037,.223)),.128)
        spike(b+V((s*.15,0,.068)),b+V((s*.263,.179,.137)),b+V((s*.326,.374,.337)),.121,edge,silver)
        joint('Foot'+label,c,'Lower'+label)
        oval(c+V((0,-.12,-.025)),(.428,.476,.224),hide)
        for j in [-1,0,1]:
            p=c+V((j*.267,-.36+abs(j)*.048,-.092))
            oval(p,(.179,.277,.15),ridge)
            spike(p+V((0,-.109,.025)),p+V((.018*j,-.267,.034)),p+V((.06*j,-.50,-.128)),.115,edge,silver)
    joint('Wing'+suffix,(.55*s,-.37,2.42),'Body')
    elbow=(1.03*s,-.411,3.012)
    wrist=(1.732*s,-.29,2.761)
    tube([(.52*s,-.392,2.35),elbow,wrist],[.216,.184,.146],ridge)
    shard(elbow,(1.24*s,-.54,3.184),(1.66*s,-.6,3.385),.168)
    shard(wrist,(1.967*s,-.511,2.621),(2.089*s,-.623,2.268),.144)
    keel(elbow,(1.42*s,-.42,2.895),(1.87*s,-.42,2.57),.168,silver)
    joint('Wrist'+suffix,wrist,'Wing'+suffix)
    fingers=[[(2.781,.60,3.022),(3.32,2.421,1.51)],
             [(2.773,.331,2.363),(2.931,1.569,.941)],
             [(2.317,.483,1.992),(2.419,1.003,.789)],
             [(1.967,.272,1.826),(1.86,.603,.871)],
             [(1.21,.446,2.233),(.81,.928,1.31)]]
    paths=[]
    for j,(mid,end) in enumerate(fingers):
        q=V((mid[0]*s,*mid[1:]))
        e=V((end[0]*s,*end[1:]))
        points=[V(wrist)*(1-u)**2+q*(2*u*(1-u))+e*(u*u) for u in np.linspace(0,1,9)]
        paths.append(points)
        tube(points,np.linspace(.14 if not j else .074,.023,9),silver if j==0 else edge,7)
        if j<4:
            spike(points[-2],e,e+(e-points[-2])*.63,.067)
        if j==0:
            for h in (1,2,3,4):
                p=points[h]
                shard(p,p+V((.134*s,.054,.121)),p+V((.41*s,.275,.244)),.124)
    for j in range(4):
        prev=None
        for k in range(1,9):
            row=[]
            for h in range(7):
                t=h/6
                p=paths[j][k].lerp(paths[j+1][k],t)
                p+=V((s*.061,-.19*(k/8)**5,.39*(k/8)**5))*sin(pi*t)
                row.append(vert(p))
                wing_uv[row[-1]]=(k/8,t)
                if prev and h:
                    face([prev[h-1],prev[h],row[h],row[h-1]],web)
            if not prev:
                apex=vert(wrist)
                wing_uv[apex]=(0,.5)
                for h in range(1,7): face([apex,row[h-1],row[h]],web)
            prev=row
# Deep chest, lowered skull and a broader stance than the flying island dragon.
def low(p):
    p.z-=min(1,max(0,(-p.y-.65)/.59)) * min(1,max(0,(p.z-.8)/.92))*.46
for v in verts: low(v)
for p,_ in joints.values(): low(p)
mesh=bpy.data.meshes.new("Rimefang")
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new("Rimefang hide",mesh)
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
        vertex=mesh.loops[i].vertex_index
        point=mesh.vertices[vertex].co
        uv.data[i].uv=wing_uv.get(vertex,(point[(idx+1)%3]*.35,point[(idx+2)%3]*.35))
arm=bpy.data.armatures.new("Rimefang")
rig=bpy.data.objects.new("Rimefang",arm)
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
def pose(name,x=0,y=0,z=0,up=0,forward=0,lateral=0):
    b=rig.pose.bones[name]
    b.rotation_mode='XYZ'
    b.rotation_euler=tuple(map(radians,(x,z,-y)))
    b.location=(lateral,up,forward)
    for field in ['rotation_euler','location']: b.keyframe_insert(field,frame=frame)

def rotate(name,q):
    b=rig.pose.bones[name]
    b.rotation_mode='QUATERNION'
    b.rotation_quaternion=q
    b.keyframe_insert('rotation_quaternion',frame=frame)

def local(v):
    # All bones have the same upright rest basis (right, up, forward).
    return V((v.x,v.z,-v.y))

def plant(label,a,b,c,sweep,lift,curl):
    # Pin each paw in ground space while the shoulders roll and the chest rears.
    chest=rig.pose.bones['Body']
    pivot=local(joints['Body'][0])
    body=chest.rotation_euler.to_quaternion()
    hip=pivot+chest.location+body@(local(a)-pivot)
    upper,lower=local(b-a),local(c-b)
    goal=local(c)+V((0,lift,-sweep))-hip
    direction=goal.normalized()
    d=min(goal.length,upper.length+lower.length-.0001)
    along=(d*d+upper.length_squared-lower.length_squared)/(2*d)
    pole=(upper-direction*upper.dot(direction)).normalized()
    knee=direction*along+pole*math.sqrt(max(0,upper.length_squared-along*along))
    thigh=upper.rotation_difference(knee)
    shin=lower.rotation_difference(direction*d-knee)
    rotate('Upper'+label,body.inverted()@thigh)
    rotate('Lower'+label,thigh.inverted()@shin)
    rotate('Foot'+label,shin.inverted()@Euler((radians(curl),0,0)).to_quaternion())

def ease(a,b):
    f=max(0,min(1,(t-a)/(b-a)))
    return f*f*(3-2*f)

def window(a,b,c,d):
    return ease(a,b)*(1-ease(c,d))

for name,length in [('Idle',120),('Walk',40),('Run',24),('Attack',54),('Nova',84),('Hit',12),('Death',55)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        run=name=='Run'
        gait=name in ('Run','Walk')
        eruption=name=='Attack'
        maw=name=='Nova'
        hit=window(0,.215,.24,.98)-.12*window(.43,.64,.65,.95) if name=='Hit' else 0
        fall=(ease(.13,.72)-.104*window(.73,.81,.82,.99)) if name=='Death' else 0
        gasp=window(0,.19,.19,.49) if name=='Death' else 0
        compress=rise=slam=shock=flare=gape=coil=stomp=0.
        if eruption:
            # One heavy forepaw draws back, then strikes the ice on frame 30.
            compress=window(0,.132,.132,.295)
            rise=window(.074,.312,.35,.544)
            stomp=window(.074,.335,.37,30/54)
            coil=window(.061,.34,.34,.59)
            slam=ease(.339,30/54)**2*(1-ease(.63,.995))
            shock=window(.561,.647,.648,.834)
            flare=window(.22,.449,.548,.867)
            gape=window(.167,.37,.584,.79)
        if maw:
            # Draw both wings around the skull, fan them open for the howl
            # and snap the jaws shut exactly on frame 60.
            compress=window(0,.189,.197,.366)
            rise=window(.181,.47,.576,60/84)
            coil=sin(2*pi*(t-.248))*window(.1,.294,.533,.719)
            slam=ease(.54,60/84)**2*(1-ease(.79,1.))
            shock=window(.723,.794,.801,.963)
            flare=window(.18,.427,.542,.844)
            gape=window(.172,.477,.593,60/84)
        idle=sin(w) if name=='Idle' else 0.
        glance=.7*sin(w)+.3*sin(2*w) if name=='Idle' else 0.
        # Two weight transfers per cycle. The skull counters the chest roll.
        step=sin(w-.46) if gait else 0.
        bob=cos(2*w-1.6) if gait else 0.
        sway=.113*step+.21*stomp
        dy=.36*slam-.138*hit-.29*rise-.14*compress-.09*shock
        dz=.067*idle+(.098 if run else .059)*bob+(.27 if maw else .14)*rise-.76*fall-.23*compress-.062*hit
        dz-=(.32 if maw else .23)*slam-.14*shock
        pitch=(-21 if maw else -7)*rise+5*slam+2.6*bob
        pose('Body',pitch,3.8*step+8*stomp-4*shock,4*step+6*coil,dz,dy,sway)
        pose('Neck',(-23 if maw else -19)*rise+8*slam-12*hit+21*fall-5*idle+10*compress-16*gasp-5*bob,
             -3*step,13*glance+13*hit+13*coil-8*step)
        pose('Head',(-16 if maw else -9)*rise+4*slam-8*hit+8*fall+4*step+2*idle-15*shock-16*gasp,
             28*fall+6*glance-17*coil+4*step,6*glance-19*hit-9*coil+2*step)
        pose('Jaw',6+4*idle+(48 if maw else 29)*gape-5*slam+10*shock+10*hit+30*gasp-3*fall+3*bob)
        pose('Breath')
        for j,key in enumerate(tail):
            wave=sin(w-.43*j) if gait or name=='Idle' else 0.
            lag=j*.018
            whip=window(.23+lag,.44+lag,.53+lag,.84+lag) if maw or eruption else 0.
            # Counter the chest pitch at the root, then ripple out to the barb.
            lift=(1.8+1.25*wave+3*whip)*(1-fall)
            pose(key,(lift if j<4 else 0)-(pitch if j==0 else 0),
                 -lift if j>=4 else 0,
                 (7.2*wave+9*whip-6*slam-2.27*coil)*(1-fall))
        for s,suffix in [(-1,'.R'),(1,'.L')]:
            def beat(delay):
                if gait or name=='Idle':
                    # Slow unfolding upstroke, much faster sweep down.
                    phase=w-delay+s*.12
                    return (.5+.5*sin(phase-.48*cos(phase)))*(1 if gait else .74)
                if maw:
                    d=delay*.07
                    return window(.08+d,.27+d,.29+d,.39+d)*.64+window(.36+d,.57+d,.599+d,.711+d)
                if eruption:
                    return window(.09+delay*.048,.34,.37,.548+delay*.064)*(.74-.19*s)
                return 0.
            fan=beat(0)
            tip=beat(.78)
            pose('Wing'+suffix,-8*rise+7*fall+7*fan,
                 -s*(7+36*fan+8*shock-10*fall),
                 -s*(8+20*tip+28*flare+10*slam+12*hit-9*compress))
            pose('Wrist'+suffix,11*tip-8*fan+10*shock,-s*(19*tip-10*fan+8*shock),
                 -s*(6+15*tip+13*flare-7*shock))
        for label,(a,b,c,front,s) in legs.items():
            phase=(t+(.5 if s>0 else 0.)+(0 if front else (.54 if run else .71)))%1
            stance=.47 if run else .624
            u=max(0,(phase-stance)/(1-stance))
            # The stance speed exactly cancels translation. Swing returns with
            # matching velocity at both ends, including across the loop seam.
            stride=(2.8 if run else 1.1)*length/30
            sweep=stride*(phase-stance*.5-u*u*(3-2*u)) if gait else 0
            lift=(.43 if run else .29)*sin(pi*u)**2 if gait else 0
            if front:
                paw=stomp if s<0 else 0
                rear=rise if maw else 0
                lift+=1.17*paw+(1.28+.18*s)*rear
                sweep+=.41*paw-.43*rear-.32*flare*(paw+rear)
            plant(label,a,b,c,sweep+(-.54 if front else .16)*fall,lift,lift*23)
    track=rig.animation_data.nla_tracks.new()
    track.name=name
    track.strips.new(name,0,act)
    track.mute=name!='Idle'
    act.use_fake_user=True
    rig.animation_data.action=None
scene.frame_start=0
scene.frame_end=120
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
print(result, flush=True)
