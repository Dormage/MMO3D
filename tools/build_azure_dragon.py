"""Run in Blender 5's scripting workspace. Builds a separate scene and exports it.
Set ROOT to the Godot directory if running from an unsaved text block.
"""
import bpy, bmesh, math, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
out = root / 'assets/models/monsters/azure_dragon.glb'
scene = bpy.data.scenes.new("Azure Dragon")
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
ridge=mat("Sapphire","334ca5",.24)
edge=mat("Glacier","57b7e5",.31)
silver=mat("Moonstone","a3c6ec",.24,.31)
tip=mat("Snow","f4fcff",.17,.29)
throat=mat("Throat","94b4d2",.16)
web=mat("Lagoon","18658c",.18)
fin=mat("Patina","23afc1",.25)
eye=mat("Aurora","13deff",.13,.19,1.22)
black=mat("Pupil","050d20")
mouth=mat("Maw","341433")
gold=mat("Sun brass","ffb74f",.52,.27,.15)
verts=[]; faces=[]; ids=[]; weights={}; joints={}; smooth=[]; wing_uv={}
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

def shield(start,end,width,normal,base=ridge,lip=edge,relief=.10):
    """Convex, swept kite plate. Recessed rim and four cut facets."""
    a,b=V(start),V(end)
    n=V(normal).normalized()
    side=(b-a).cross(n).normalized()*width
    c=a.lerp(b,.40)
    ring=[a,c+side,b,c-side]
    under=[vert(p-n*.047) for p in ring]
    bevel=[vert(p.lerp(c,.094)+n*.012) for p in ring]
    peak=vert(c+n*relief)
    face(under[::-1],deep)
    for i in range(4):
        face([under[i-1],under[i],bevel[i],bevel[i-1]],lip)
        face([bevel[i-1],bevel[i],peak],base if i in (0,1) else lip)

def ring(a,b,size,m=gold):
    tube([a,V(a).lerp(V(b),.21),V(a).lerp(V(b),.79),b],
         [size*.94,size,size,size*.94],[silver,m,m],9,soft=False)

def barb(a,b,c,r):
    # A swept tine with a brass ferrule and a lighter, bevelled point.
    a,b,c=map(V,(a,b,c))
    tube([a,a.lerp(b,.32),b,b.lerp(c,.62),c],
         [r*.94,r,r*.75,r*.37,.005],[deep,silver,silver,tip],8,soft=False)
    ring(a.lerp(b,.14),a.lerp(b,.4),r*1.065)

joint('Body',(0,0,1.6))
oval((0,.25,1.58),(1.01,1.41,.99),hide,N=16)
oval((0,-.48,1.79),(.96,.92,.99),hide,N=16)
for j in range(5):
    z=.917+j*.239
    oval((0,-.575-j*.159,z),(.537,.512,.225),throat,(-21,0,0),11)
    shield((0,-1.205-j*.148,z+.195),(0,-1.045-j*.169,z-.16),.49,(0,-1,-.28),throat,silver,.045)
joint('Neck',(0,-.55,2.07),'Body')
tube([(0,-.23,1.87),(0,-.59,2.26),(0,-.93,2.57),(0,-1.34,2.61)],
     [.72,.78,.64,.47],hide,14,bones=['Body',{'Body':.48,'Neck':.52},'Neck','Neck'])
joint('Head',(0,-1.18,2.57),'Neck')
oval((0,-1.45,2.56),(.65,.76,.58),hide,(14,0,0),14)
tube([(0,-1.44,2.47),(0,-1.92,2.35),(0,-2.36,2.16),(0,-2.54,2.14)],
     [(.49,.39),(.42,.32),(.393,.23),(.259,.14)],hide,12)
oval((0,-2.08,2.066),(.36,.491,.096),mouth,(12,0,0))
for s in (-1,1):
    oval((.225*s,-2.443,2.264),(.071,.117,.046),black,(22,0,-s*18),7)
    oval((.444*s,-1.916,2.513),(.18,.279,.173),deep,(9,0,-s*33))
    oval((.486*s,-1.964,2.527),(.161,.234,.123),eye,(21,0,-s*33))
    oval((.574*s,-2.112,2.505),(.042,.051,.113),black,(13,0,0),8)
    oval((.55*s,-2.153,2.542),(.028,.028,.028),tip,N=6)
    tube([(.194*s,-2.207,2.534),(.463*s,-1.97,2.65),(.61*s,-1.58,2.875),(.685*s,-1.27,3.015)],
         [.032,(.178,.128),(.154,.15),.012],ridge,7,soft=False)
    # Diadem and branched horns frame the forehead, with a second tier
    # following the cheek outwards so the head reads from above.
    barb((.42*s,-1.59,2.851),(.826*s,-1.17,3.324),(.94*s,-.325,3.695),.195)
    spike((.785*s,-1.18,3.267),(.96*s,-1.11,3.467),(1.04*s,-.88,3.741),.119)
    shield((.11*s,-2.21,2.574),(.69*s,-1.38,2.966),.187,(s*.5,-.6,.64),ridge,gold,.107)
    barb((.595*s,-1.54,2.536),(.957*s,-1.115,2.698),(1.14*s,-.67,3.108),.143)
    for j in range(3):
        a=(.546*s,-1.87,2.476-.115*j)
        b=((1.133-.057*j)*s,-.873,2.726-.347*j)
        shield(a,b,.235-.027*j,(s,-.4,.15),ridge,edge if j!=1 else silver)
    tube([(.302*s,-2.307,2.39),(.5*s,-2.058,2.353),(.691*s,-1.804,2.401),
          (.877*s,-1.558,2.523)],[.008,.043,.045,.009],gold,5)
    spike((.527*s,-1.847,2.236),(.617*s,-1.727,2.036),(.73*s,-1.411,1.841),.106)
    for j in range(4):
        a=(s*(.28+.016*j),-2.37+.156*j,1.998+.047*j)
        spike(a,V(a)+V((.022*s,0,-.113)),V(a)+V((0,.056,-(.32 if j==1 else .135))),.077 if j==1 else .051,tip,tip)
for j in range(3):
    keel((0,-2.192+j*.285,2.536+j*.192),(0,-1.884+j*.294,2.916+j*.146),
         (0,-1.417+j*.31,3.18+j*.175),.207,[ridge,edge])
shield((0,-1.47,3.258),(0,-2.467,2.358),.299,(0,-.73,.65),ridge,gold,.12)
shield((0,-1.61,3.32),(0,-2.23,2.73),.122,(0,-.73,.65),eye,silver,.09)
joint('Jaw',(0,-1.58,2.2),'Head')
tube([(0,-1.49,2.236),(0,-1.982,1.973),(0,-2.36,1.865),(0,-2.478,1.869)],
     [.278,(.382,.171),(.33,.111),(.21,.072)],[ridge,throat,silver],12)
oval((0,-2.14,2.004),(.236,.347,.071),mouth,(14,0,0))
shield((0,-2.49,1.883),(0,-2.303,1.605),.152,(0,-1,0),ridge,gold)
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
        a=V(p)+V((0,0,r[j]))
        spike(a-V((0,0,.103)),a+d*.43+V((0,0,r[j]*.49)),a+d+V((0,0,r[j]*.67)),r[j]*.275,edge,silver)
        shield(a-d*.29,a+d*.83,r[j]*.71,(0,0,1),ridge,edge if j%3 else gold)
tube(path,r,hide,12,bones=['Body']+[{tail[j-1]:.5,tail[j]:.5} for j in range(1,len(tail))]+[tail[-1]])
for s in (-1,1):
    shield((1.91,.29,.45),(1.77+s*.37,-.59,.898),.157,(0,0,1),ridge,silver)
shield((1.9,.26,.54),(1.71,-.86,1.12),.194,(0,.24,1),fin,gold,.128)
shield((1.864,.15,.688),(1.745,-.68,1.135),.079,(0,.24,1),eye,edge,.064)
for j in range(8):
    part='Body' if j>=2 else 'Neck'
    y=-.97+.309*j
    z=[2.92,2.86,2.715,2.60,2.55,2.515,2.391,2.18][j]
    h=.676-.047*j
    spike((0,y,z-.14),(0,y+.169,z+h*.63),(0,y+.557,z+h),.198,ridge,silver)
    for s in (-1,1):
        shield((s*.062,y-.27,z+.055),(s*.697,y+.362,z-.22),.285,(s*.59,0,1),
               ridge,edge if j%3 else gold,.129)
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
        if front:
            shield(a+V((.28*s,-.45,.29)),a+V((.76*s,.24,.63)),.245,(s,-.62,.6),ridge,gold)
            spike(a+V((.34*s,-.07,.227)),a+V((.558*s,.19,.562)),a+V((.745*s,.39,.957)),.147)
            shield(a+V((0,-.49,.397)),a+V((.153*s,-.533,-.37)),.357,(0,-1,.21),ridge,gold,.124)
            shield(a+V((.088*s,-.644,.225)),a+V((.121*s,-.648,-.195)),.119,(0,-1,0),eye,edge,.042)
        joint('Lower'+label,b,'Upper'+label)
        tube([b,b.lerp(c,.25),b.lerp(c,.65),c],[.295,.369,.27,.198],hide)
        oval(b,(.31,.327,.326),ridge)
        ring(b.lerp(c,.61),b.lerp(c,.69),.304)
        ring(b.lerp(c,.27),b.lerp(c,.34),.39)
        shield(b+V((.31*s,0,.12)),c+V((.25*s,0,.035)),.213,(s,0,.1),ridge,edge,.096)
        spike(b+V((s*.15,0,.068)),b+V((s*.263,.179,.137)),b+V((s*.326,.374,.337)),.121,edge,silver)
        joint('Foot'+label,c,'Lower'+label)
        oval(c+V((0,-.12,-.025)),(.384,.411,.22),hide)
        for j in [-1,0,1]:
            p=c+V((j*.237,-.36+abs(j)*.048,-.092))
            oval(p,(.156,.249,.15),ridge,N=8)
            spike(p+V((0,-.109,.025)),p+V((.018*j,-.278,.076)),p+V((.06*j,-.53,-.115)),.13)
    joint('Wing'+suffix,(.55*s,-.37,2.42),'Body')
    elbow=(.91*s,-.208,3.019)
    wrist=(1.62*s,.114,3.236)
    oval(elbow,(.169,.169,.175),ridge)
    oval(wrist,(.14,.14,.146),ridge)
    tube([(.52*s,-.392,2.35),elbow,wrist],[.216,.164,.13],ridge)
    spike(elbow,(.964*s,-.196,3.255),(.981*s,-.139,3.439),.105)
    ring(V(elbow).lerp(V(wrist),.27),V(elbow).lerp(V(wrist),.46),.183)
    barb((1.46*s,.076,3.243),(1.683*s,.098,3.499),(1.796*s,.393,3.833),.114)
    # Separate wrist bones let the heavy leading edge precede the trailing web.
    joint('Fan'+suffix,wrist,'Wing'+suffix)
    fingers=[[(2.46,.92,3.392),(3.045,2.925,2.523)],
             [(2.624,.65,2.719),(3.238,1.988,1.743)],
             [(2.334,.521,2.382),(2.778,1.001,1.281)],
             [(1.868,.388,2.116),(1.806,.534,1.322)],
             [(1.223,.431,2.14),(.762,.616,1.679)]]
    paths=[]
    for j,(mid,end) in enumerate(fingers):
        q=V((mid[0]*s,*mid[1:]))
        e=V((end[0]*s,*end[1:]))
        points=[V(wrist)*(1-u)**2+q*(2*u*(1-u))+e*(u*u) for u in np.linspace(0,1,9)]
        paths.append(points)
        tube(points,np.linspace(.125 if not j else .079,.02,9),ridge,7)
        if j<4:
            spike(points[-2],e,e+(e-points[-2])*.63,.067,gold,tip)
        if j==0:
            for k in (1,3,5):
                p=points[k]
                shield(p+V((0,-.214,0)),p+V((s*.242,.483,.273)),.185,(s,0,.6),ridge,silver)
    for j in range(4):
        prev=None
        for k in range(1,9):
            row=[]
            for h in range(7):
                t=h/6
                p=paths[j][k].lerp(paths[j+1][k],t)
                p+=V((s*.055,-.29*(k/8)**4,.31*(k/8)**4))*sin(pi*t)
                row.append(vert(p))
                wing_uv[row[-1]]=(k/8,t)
                if prev and h:
                    face([prev[h-1],prev[h],row[h],row[h-1]],web,True)
            if not prev:
                apex=vert(wrist)
                wing_uv[apex]=(0,.5)
                for h in range(1,7): face([apex,row[h-1],row[h]],web)
            prev=row
mesh=bpy.data.meshes.new("Stormwing")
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
        vertex=mesh.loops[i].vertex_index
        point=mesh.vertices[vertex].co
        uv.data[i].uv=wing_uv.get(vertex,(point[(idx+1)%3]*.35,point[(idx+2)%3]*.35))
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
def solve(dy,dz,side,l1,l2):
    dist=max(.001,math.hypot(dy,dz))
    cs=lambda v: math.acos(max(-1,min(1,v)))
    return (math.atan2(dy,-dz)+side*cs((dist**2+l1*l1-l2*l2)/(2*dist*l1)),
            -side*cs((dist**2-l1*l1-l2*l2)/(2*l1*l2)))
def ease(a,b):
    u=min(1.,max(0.,(t-a)/(b-a)))
    return u*u*(3-2*u)

def window(a,b,c,d):
    return ease(a,b)*(1-ease(c,d))

for name,length in [('Idle',120),('Walk',40),('Run',24),('Attack',54),('Nova',86),('Hit',12),('Death',52)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        run=name=='Run'
        gait=name in ('Run','Walk')
        hit=window(0,.27,.32,1.) if name=='Hit' else 0
        fall=(ease(.11,.74)-.092*window(.74,.82,.82,1)) if name=='Death' else 0
        gasp=window(0,.17,.17,.46) if name=='Death' else 0
        breath=name=='Attack'
        storm=name=='Nova'
        # The server delivers Thunder Breath on frame 30 (1 s), Tempest on
        # frame 66 (2.2 s). Windup and recovery can be sampled independently.
        brace=rear=cast=flare=beat=kick=0.
        if breath:
            brace=window(0,.115,.115,.33)
            rear=window(.075,.35,.366,.538)
            cast=ease(.34,30/54)**2*(1-ease(.68,1.))
            flare=window(.105,.417,.55,.95)
            kick=window(.56,.611,.62,.792)
        if storm:
            brace=window(.01,.155,.155,.366)
            rear=window(.125,.466,.625,.755)
            flare=window(.126,.478,.65,.866)
            cast=ease(.582,66/86)**2*(1-ease(.808,1.))
            kick=window(.762,.843,.85,.968)
            beat=sin(2.5*tau*(t-.416))*window(.31,.445,.636,.758)
        idle=sin(w) if name=='Idle' else 0
        glance=sin(w)*.66+sin(2*w+.2)*.34 if name=='Idle' else 0
        bob=(.088 if run else .036)*cos((2 if run else 4)*w) if gait else 0
        dy=(.26 if breath else .155)*cast-.141*hit-.189*rear-.116*kick-.09*brace
        dz=.055*idle+bob+(.263 if storm else .148)*rear-.81*fall-.16*brace-.053*hit
        dz-=(.33 if storm else .16)*cast-.098*kick
        pose('Body',up=dz,forward=dy)
        pose('Neck',(-30 if storm else -17)*rear+8*cast-10*hit+24*fall-2*idle+9*brace-12*gasp+3*beat,
             0,5*glance+9*hit+3*rear)
        pose('Head',(-22 if storm else -10)*rear+4*cast-9*hit+7*fall+4*bob+2*idle-13*kick-12*gasp,
             24*fall+5*glance-5*rear,5*glance-15*hit-4*rear)
        pose('Jaw',4+3*idle+(24 if storm else 8)*rear+21*cast+10*hit-4*fall+18*gasp+3*beat)
        pose('Breath')
        for j,key in enumerate(tail):
            phase=w-.55*j
            sway=(2.7 if not gait else 5.2)*sin(phase)*(1.-fall)
            twitch=sin(2*w-j*.66)*window(.08,.38,.77,1.) if storm or breath else 0.
            pose(key,0,0,sway+4.4*twitch+2.7*hit*sin(j*.7),
                 up=-dz*[0,.18,.35,.32,.15,0,0,0,0][j]+(.067*flare+.052*idle if j>=6 else 0.))
        for s,suffix in [(-1,'.R'),(1,'.L')]:
            spread=window(.15,.55,.665,.945) if storm else window(.24,.50,.60,.925) if breath else 0.
            wave=sin(w-.53+s*.13) if name=='Idle' else sin(2*w-.53) if gait else 0.
            # Sweep towards +X / -X, then drive the wrists down in recoil.
            pose('Wing'+suffix,-8*rear+9*fall,s*(5*idle+55*bob-11*flare-7*beat+19*cast+17*fall),
                 -s*(6+4*idle+(33 if storm else 16)*flare+10*cast+9*hit))
            pose('Fan'+suffix,6*wave+4*brace+11*kick,
                 s*(4*wave+11*beat+13*kick),-s*(9+6*wave+(22 if storm else 15)*spread-11*kick))
        for label,(a,b,c,front,s) in legs.items():
            # A four-beat walk turns into a diagonal trot. The planted
            # foot travels backwards at constant speed during the stance.
            phase=(t+(.5 if s>0 else 0.)+(0 if front else (.5 if run else .73)))%1
            stance=.47 if run else .62
            u=max(0,(phase-stance)/(1-stance))
            stride=(.92 if run else .63)
            sweep=stride*(phase/stance-.5 if phase<stance else .5-u+sin(tau*u)/tau) if gait else 0
            lift=(.361 if run else .196)*sin(pi*u)**2 if gait else 0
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
scene.frame_end=120
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)

print(result, flush=True)
