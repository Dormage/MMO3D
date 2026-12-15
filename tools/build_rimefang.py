"""Run in Blender 5's scripting workspace. Builds a separate scene and exports it.
Set ROOT to the Godot directory if running from an unsaved text block.
"""
import bpy, bmesh, math, random, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
out = root / 'assets/models/monsters/rimefang.glb'
scene = bpy.data.scenes.new("Rimefang")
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
ridge=mat("Sapphire","3e3d4c",.25)
edge=mat("Glacier","646475",.3)
silver=mat("Moonstone","bfc4da",.24,.31)
tip=mat("Snow","f4fcff",.17,.29)
throat=mat("Throat","454653",.16)
web=mat("Lagoon","292839",.18)
fin=mat("Patina","454558",.25)
eye=mat("Aurora","fff6c1",.13,.19,2.4)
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
joint('Body',(0,0,1.6))
oval((0,.25,1.58),(1.13,1.53,1.03),hide,N=16)
oval((0,-.48,1.79),(1.06,1.03,1.03),hide,N=16)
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
    oval((.486*s,-1.964,2.516),(.127,.185,.054),eye,(21,0,-s*33))
    oval((.556*s,-2.048,2.52),(.025,.03,.056),black,(13,0,0))
    oval((.534*s,-2.093,2.559),(.014,.014,.014),tip)
    tube([(.194*s,-2.207,2.534),(.463*s,-1.97,2.65),(.61*s,-1.58,2.875),(.685*s,-1.27,3.015)],
         [.032,(.178,.128),(.154,.15),.012],ridge,7,soft=False)
    # Moon-white crescents sweep around the cheek, then hook up behind the crown.
    horn=[(.44,-1.89,2.565),(.655,-1.62,2.64),(.79,-1.34,2.74),(.89,-1.12,2.92),
          (.94,-.96,3.16),(.93,-.9,3.43),(.86,-.84,3.65)]
    tube([(s*x,y,z) for x,y,z in horn],[.125,.207,.19,.158,.104,.067,.004],
         [edge,silver,silver,tip,tip,tip],9)
    for k in range(3):
        q=V(horn[k+1]); q.x*=s
        d=V(horn[k+2])-V(horn[k+1]); d.x*=s
        tube([q,q+d*.22,q+d*.33],[.21-k*.024,.215-k*.024,.186-k*.024],silver,9,soft=False)
    for j in range(3):
        keel((.464*s,-1.69,2.54-.121*j),(.654*s,-1.42,2.461-.136*j),
             ((.86-.059*j)*s,-.873,2.543-.229*j),.212,edge if j==1 else ridge)
    for j in range(4):
        a=(s*(.28+.016*j),-2.37+.156*j,1.998+.047*j)
        spike(a,V(a)+V((.015*s,0,-.078)),V(a)+V((0,.044,-(.206 if j==1 else .126))),.051,tip,tip)
# Split diadem and frosted bridge of the nose.
for s in [-1,1]:
    keel((.035*s,-2.34,2.404),(.225*s,-1.918,2.84),(.47*s,-1.31,3.293),.20,[silver,tip])
    keel((.19*s,-2.15,2.54),(.39*s,-1.933,2.717),(.55*s,-1.65,2.87),.12,silver)
keel((0,-2.19,2.52),(0,-1.56,3.062),(0,-1.06,3.6),.24,[edge,silver])
joint('Jaw',(0,-1.58,2.2),'Head')
tube([(0,-1.49,2.236),(0,-1.982,1.973),(0,-2.36,1.865),(0,-2.478,1.869)],
     [.278,(.382,.171),(.33,.111),(.21,.072)],[ridge,throat,ridge],12)
oval((0,-2.14,2.004),(.236,.347,.071),tongue,(14,0,0))
for s in [-1,1]:
    spike((s*.297,-2.264,1.908),(s*.325,-2.25,1.981),(s*.335,-2.235,2.046),.045)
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
        if j<4:
            spike(V(p)+V((0,0,r[j]*.73)),V(p)+d*.24+V((0,0,r[j]*1.22)),V(p)+d*.94+V((0,0,r[j]*1.37)),r[j]*.266,edge,silver)
tube(path,r,hide,12,bones=['Body']+[{tail[j-1]:.5,tail[j]:.5} for j in range(1,len(tail))]+[tail[-1]])
spike(path[-1],(3.21,2.28,.51),(3.46,1.87,.393),.18,silver,tip)
for k in range(-2,3):
    root_tip=V(path[-2])+V((.087*k,.071*k,.14-.032*abs(k)))
    spike(root_tip,root_tip+V((.26+.09*k,-.36+.056*k,.15)),
          root_tip+V((.74+.118*k,-1.01+.138*k+.073*k*k,.13-.033*k*k)),.17,silver,tip)
for j in range(8):
    part='Body' if j>=2 else 'Neck'
    y=-.97+.309*j
    z=[2.92,2.86,2.715,2.60,2.55,2.515,2.391,2.18][j]
    spike((0,y,z-.16),(0,y+.142,z+.218),(0,y+.466,z+.43-.022*j),.206,silver if j<6 else edge,tip if j<6 else silver)
    for side in (-1,1):
        keel((.22*side,y-.16,z-.16),(.31*side,y+.09,z+.02),(.48*side,y+.435,z+.26),.146,silver if j%2==0 else edge)
legs={}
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
        for j in range(3):
            p=a+V((s*.286,-.09+j*.202,.31-j*.203))
            spike(p+V((.06*s,-.22,-.13)),p+V((.24*s,.014,.107)),
                  p+V(((.40+.07*j)*s,.20+j*.148,.59-j*.114)),.168,silver,tip)
        joint('Lower'+label,b,'Upper'+label)
        tube([b,b.lerp(c,.25),b.lerp(c,.65),c],[.345,.427,.32,.239],hide)
        oval(b,(.31,.327,.326),ridge)
        spike(b+V((s*.15,0,.068)),b+V((s*.263,.179,.137)),b+V((s*.326,.374,.337)),.121,edge,silver)
        joint('Foot'+label,c,'Lower'+label)
        oval(c+V((0,-.12,-.025)),(.428,.476,.224),hide)
        for j in [-1,0,1]:
            p=c+V((j*.267,-.36+abs(j)*.048,-.092))
            oval(p,(.179,.277,.15),ridge)
            spike(p+V((0,-.109,.025)),p+V((.018*j,-.267,.034)),p+V((.06*j,-.50,-.128)),.115,edge,silver)
    joint('Wing'+suffix,(.55*s,-.37,2.42),'Body')
    elbow=(1.03*s,-.44,2.905)
    wrist=(1.66*s,-.38,2.65)
    tube([(.52*s,-.392,2.35),elbow,wrist],[.216,.184,.146],ridge)
    spike(elbow,(1.24*s,-.54,3.078),(1.61*s,-.6,3.216),.145)
    spike(wrist,(1.88*s,-.55,2.50),(1.995*s,-.67,2.268),.129)
    keel(elbow,(1.42*s,-.42,2.895),(1.87*s,-.42,2.57),.168,silver)
    fingers=[[(2.40,.73,2.77),(2.73,1.86,1.21)],
             [(2.35,.61,2.17),(2.27,1.30,.84)],
             [(1.98,.49,2.10),(1.84,.77,.94)],
             [(1.34,.4,2.23),(.86,.95,1.38)]]
    paths=[]
    for j,(mid,end) in enumerate(fingers):
        q=V((mid[0]*s,*mid[1:]))
        e=V((end[0]*s,*end[1:]))
        points=[V(wrist)*(1-u)**2+q*(2*u*(1-u))+e*(u*u) for u in np.linspace(0,1,9)]
        paths.append(points)
        tube(points,np.linspace(.128 if not j else .078,.013,9),silver if j==0 else edge,7)
    for j in range(3):
        prev=None
        for k in range(1,9):
            row=[]
            for h in range(7):
                t=h/6
                p=paths[j][k].lerp(paths[j+1][k],t)
                p+=V((s*.045,-.146*(k/8)**5,.32*(k/8)**5))*sin(pi*t)
                row.append(vert(p))
                if prev and h:
                    face([prev[h-1],prev[h],row[h],row[h-1]],fin if h in [1,6] else web)
            if not prev:
                apex=vert(wrist)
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
        point=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=(point[(idx+1)%3]*.35,point[(idx+2)%3]*.35)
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
        rear=curve(0,.48,1,.88,.32,0,0,0,0) if name in ['Attack','Death'] else 0
        cast=curve(0,0,0,.05,.93,1,.41,.13,0) if name=='Attack' else 0
        idle=sin(w) if name=='Idle' else 0
        bob=(.084 if run else .038)*cos(2*w) if gait else 0
        dy=.36*cast-.118*hit-.126*rear
        dz=.047*idle+bob+.204*rear-.773*fall-.098*cast
        pose('Body',up=dz,forward=dy)
        pose('Neck',-25*rear+5*cast-10*hit+27*fall-2*idle,0,4*idle+9*hit)
        pose('Head',-16*rear+6*cast-13*hit+4*fall+4*bob,21*fall,2*idle-15*hit)
        pose('Jaw',6+3*idle+25*rear+-5*cast+8*hit-5*fall)
        pose('Breath')
        for j,key in enumerate(tail):
            pose(key,0,
                 0,(3 if not gait else 4.7)*sin(w-.53*j)*(1-fall),up=-dz*[0,.18,.35,.32,.15,0,0,0,0][j])
        for s,suffix in [(-1,'.R'),(1,'.L')]:
            pose('Wing'+suffix,-8*rear+9*fall,s*(5*idle+74*bob-20*rear-12*cast+20*fall),
                 -s*(4*idle+36*rear+24*cast+16*hit))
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
