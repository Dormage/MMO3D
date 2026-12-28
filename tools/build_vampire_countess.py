"""Build the Vampire Countess and her bat familiars in a dedicated Blender scene."""
import sys
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler, Matrix
from pathlib import Path
from math import sin, cos, asin, exp, pi, tau, radians, degrees
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
sys.path.insert(0,str(root/"tools"))
from brawl_rig import Brawler, about, ease, rush, windup, recovery
art = root/'art/vampire_countess'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='vampire_countess'
out=root/'assets/models/monsters/vampire_countess.glb'
scene=bpy.data.scenes.new("VampireCountess")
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
skin=mat('Alabaster','f3d9ec',.03,.47,.06)
blue=mat('Blackberry silk','311837',.23,.37)
plum=mat('Royal brocade','63287c',.19,.42)
velvet=mat('Damson','431655',.2,.46)
lilac=mat('Iris','9850bd',.13,.37)
hair=mat('Raven','211329',.18,.32)
gold=mat('Rose gold','e39a63',.57,.29)
light=mat('Pale gold','ffdda4',.51,.3)
ice=mat('Garnet','a40831',.24,.32,.11)
azure=mat('Oxblood','5e0829',.21,.41)
cyan=mat('Ruby','f50a2b',.21,.24,.46)
snow=mat('Ruby glint','ff5840',.18,.22,.46)
amethyst=mat('Bordeaux','90062e',.08,.41)
eye=mat('Bloodlight','ff170b',.01,.22,3.8)
ink=mat('Kohl','1c0c27',.1,.42)
lace=mat('Pearl lace','ffebfa',.06,.51,.11)
fold=mat('Lilac shadow','be99da',.08,.55)
batwing=mat('Bat membrane','700d49',.11,.48)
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
    # Transport the section frame along each curve.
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
def arc(p,r,m,N=7):
    tube(p,[r]*len(p),m,N)
def bez(a,b,c,k=9):
    return [V(a)*((1-t)**2)+V(b)*(2*t*(1-t))+V(c)*(t*t) for t in np.linspace(0,1,k)]
def crystal(a,b,r,palette=None):
    a,b=V(a),V(b)
    palette=palette or (azure,ice,cyan,snow)
    d=(b-a).normalized()
    x=d.orthogonal() if abs(d.y)>.99 else d.cross(V((0,1,0))).normalized()
    y=d.cross(x)
    ring=[vert(a.lerp(b,.55)+r*(x*cos(k*tau/5)+y*sin(k*tau/5))) for k in range(5)]
    u,t=vert(a),vert(b)
    for k in range(5):
        face([ring[k-1],ring[k],t],palette[[1,3,2,1,2][k]])
        face([ring[k],ring[k-1],u],palette[[0,1,0,2,0][k]])
violet=(azure,ice,cyan,snow)
def jewel(x,y,z,w,h,palette=None):
    for s in (-1,1):
        arc([(x,y,z-h),(x+s*w,y,z),(x,y,z+h)],w*.146,gold)
    crystal((x,y-.025,z-h*.86),(x,y-.025,z+h*.86),w*.85,palette)
def lathe(rows,m,N=28):
    for i,(z,w,d,y) in enumerate(rows):
        row=[vert((w*sin(tau*j/N),y-d*cos(tau*j/N),z)) for j in range(N)]
        if not i: face(row[::-1],m if type(m)==int else m[0])
        else:
            for j in range(N): face([prev[j-1],prev[j],row[j],row[j-1]],m if type(m)==int else m[i-1],True)
        prev=row
    face(row,m if type(m)==int else m[-1])
def garland(w,d,z,r,m,dip=0):
    arc([(w*sin(a),-d*cos(a),z-dip*abs(cos(a))**4) for a in np.linspace(0,tau,49)],r,m)
# Ground seal remains at the actor origin while the gown floats above it.
joint('Seal',(0,0,0))
for i in range(24):
    a=tau*i/24
    def polar(theta,r,z=.019): return V((r*sin(theta),r*cos(theta),z))
    j=vert(polar(a,1.426)); k=vert(polar(a+pi/24,1.595 if i%3==0 else 1.525))
    l=vert(polar(a+pi/12,1.426)); m=vert(polar(a+pi/24,1.358))
    for f in [[j,k,m],[m,k,l]]:
        face(f,cyan if i%3==0 else azure)

    if i%3==0:
        crystal(polar(a,.364,.02),polar(a,.709,.235),.061)
for radius in [1.328,1.45]:
    arc([polar(a,radius) for a in np.linspace(0,tau,73)],.009,ice)
crystal((0,0,.022),(0,0,.253),.078)
joint('Grace',(0,0,2.38),'Seal')
# Narrow pleated underskirt tapering into the red train.
for i,(z,r,d) in enumerate([(.356,.012,.014),(.79,.262,.245),(1.34,.55,.41),(1.84,.518,.415),(2.411,.347,.274)]):
    row=[vert((r*sin(j*pi/16)*(1+.09*(j%2)), -d*cos(j*pi/16)*(1+.09*(j%2)),z)) for j in range(32)]
    if i:
        for j in range(32):
            face([prev[j-1],prev[j],row[j],row[j-1]],[(ice,cyan),(azure,amethyst),(plum,velvet),(blue,velvet)][i-1][j%2])
    prev=row
# Curved, fluted fabric with a raised ridge, a contrast edge and a pointed hem.
def panel(rows,colors,trim=None):
    for i,(a,b,fold) in enumerate(rows):
        a,b=V(a),V(b)
        row=[vert(a.lerp(b,u)+V(fold)*sin(pi*u)) for u in (0,.12,.48,.86,1)]
        if i:
            for j in range(1,5):
                f=[prev[j-1],prev[j],row[j],row[j-1]]
                face(f,trim if trim!=None and j==1 else colors[i-1][j%2])
        prev=row
for s,suf in [(-1,'.R'),(1,'.L')]:
    joint('Train'+suf,(s*.21,0,2.457),'Grace')
    # Petal layers, long red lining and short gold-edged hip panels.
    for layer in range(3):
        for j in range(5):
            angle=.011+j*.628
            def hem(a,r,z): return (s*sin(a)*r,-cos(a)*r*.83,z)
            rows=[]
            for i,(r,z,width) in enumerate([(.356,2.468,.63),(.473,2.184,.63),(.652,1.869,.63),(.914,1.429,.62),(1.028,.819,.008)]):
                a=angle+.036*i*i
                r=r+layer*(.019+.019*i)
                z+=layer*.269*i/4
                rows.append((hem(a,r,z),hem(a+width,r,z+.003),hem(a+.28,.048 if i in (1,2,3) else 0,0)))
            panel(rows,[[(blue,velvet),(azure,ice),(ice,azure),(cyan,ice)],
                        [(plum,blue),(plum,velvet),(velvet,plum),(plum,velvet)],
                        [(blue,blue),(velvet,blue),(blue,velvet),(plum,blue)]][layer],
                  gold if layer==2 and j==0 else None)
    panel([((0,-.339,2.413),(s*.048,-.348,2.38),(0,0,0)),
           ((0,-.526,1.79),(s*.199,-.519,1.808),(0,-.047,0)),
           ((0,-.56,1.341),(s*.151,-.556,1.328),(0,-.041,0)),
           ((0,-.353,1.028),(s*.008,-.36,1.028),(0,0,0))],
          [(plum,lilac),(plum,lilac),(velvet,plum)])
    for k in range(2):
        arc(bez((s*.092,-.412,2.43),(s*.304,-.702,2.098-k*.098),(s*.675,-.484,2.074-k*.16)),.012,gold)
        crystal((s*.671,-.492,1.968-k*.16),(s*.671,-.492,2.139-k*.16),.036)
joint('Torso',(0,0,2.38),'Grace')
lathe([(2.28,.431,.336,0),(2.42,.379,.297,0),(2.57,.301,.244,0),
       (2.78,.344,.289,0),(3.04,.512,.347,-.024),(3.216,.513,.292,0),
       (3.32,.361,.226,0),(3.394,.166,.149,0)],[blue,blue,velvet,blue,blue,blue,skin])
for s in (-1,1):
    arc([(s*.089,-.34,2.36),(s*.143,-.262,2.601),(s*.172,-.347,2.886),(s*.404,-.23,3.151)],.026,gold)
    arc([(0,-.386,2.82),(s*.24,-.348,2.975),(s*.455,-.152,3.21)],.024,light)
    oval((s*.16,-.237,3.045),(.219,.152,.162),blue,(0,-s*12,0))
    arc([(0,.34,2.377),(s*.238,.272,2.777),(s*.39,.232,3.109)],.021,gold)
    # Starched accordion ruff with a scalloped edge.
    for i in range(22):
        a,b=i*pi/22,(i+1)*pi/22
        def pleat(t,r,h):
            return (s*r*sin(t),-r*.737*cos(t),3.207+.167*sin(t)+.112*(1-cos(t))+h)
        points=[pleat(a,.168,-.041),pleat(a,.619,-.043),pleat((a+b)/2,.744,.166 if i%2 else .081),pleat(b,.619,-.043),pleat(b,.168,-.041)]
        q=[vert(p) for p in points]
        face([q[0],q[1],q[2]],lace)
        face([q[0],q[2],q[4]],fold if i%2 else lace)
        face([q[4],q[2],q[3]],fold)
    for i in range(5):
        a=.49+.215*i
        tube([(s*.19,-.336,3.18),(s*.42,-.364,3.26),(s*(.468+.231*sin(a)),-.34+.076*i,3.36+.063*i)],
             [.027,.06,.008],[fold,lace],5,soft=False)
tube([(0,0,3.302),(0,-.028,3.642)],[.134,.129],skin)
garland(.411,.362,2.481,.036,gold,.12)
garland(.172,.159,3.401,.021,gold,.075)
jewel(0,-.427,2.329,.118,.207)
jewel(0,-.437,3.131,.22,.257,violet)
jewel(0,.333,2.814,.093,.184)
joint('Head',(0,0,3.451),'Torso')
lathe([(3.435,.065,.088,-.171),(3.498,.159,.165,-.106),(3.613,.249,.23,-.074),
       (3.747,.291,.272,-.042),(3.94,.298,.27,-.036),(4.13,.221,.214,0),(4.199,.035,.036,0)],skin,32)
oval((0,-.302,3.663),(.034,.033,.052),skin)
arc([(-.069,-.291,3.559),(-.023,-.302,3.578),(0,-.305,3.574),(.023,-.302,3.578),(.069,-.291,3.559)],.014,amethyst)
oval((0,-.294,3.55),(.052,.014,.017),azure)
oval((0,-.074,4.039),(.306,.221,.204),hair,N=16)
oval((0,.093,3.887),(.362,.363,.453),hair,N=16)
for s in (-1,1):
    oval((s*.124,-.297,3.742),(.089,.022,.042),amethyst,(0,-s*16,s*24))
    oval((s*.124,-.322,3.742),(.036,.013,.025),eye,(0,-s*16,s*24))
    tube([(s*.048,-.32,3.731),(s*.094,-.328,3.774),(s*.176,-.306,3.787),(s*.243,-.233,3.83)],
         [.006,.015,.017,.001],ink,6)
    tube([(s*.056,-.311,3.815),(s*.137,-.29,3.854),(s*.221,-.231,3.837)],[.009,.019,.001],plum,6)
    tube([(0,-.309,3.867),(s*.167,-.264,3.991),(s*.292,-.169,3.94),(s*.317,-.123,3.706)],
         [.006,.094,.084,.005],hair,10)
    oval((s*.277,-.074,3.927),(.085,.163,.162),hair,(0,-s*31,0))
    for i in range(4):
        tube([(s*(.008+.038*i),-.243,3.911+.029*i),(s*(.177+.036*i),-.212+.044*i,4.087),
              (s*.291,.012+.05*i,4.044),(s*.139,.281,4.073)],
             [.054,.102,.107,.049],hair if i%2 else blue,8)
    tube([(s*.257,-.053,3.663),(s*.327,-.035,3.701),(s*.37,.068,3.785)],[.055,.046,.002],skin,7)
    arc([(s*.29,-.113,3.678),(s*.29,-.151,3.548)],.011,gold)
    crystal((s*.29,-.193,3.372),(s*.29,-.151,3.566),.044)
    # Openwork gold crown and ruby spearpoints.
    arc([(0,-.235,4.09),(s*.193,-.16,4.082),(s*.288,.018,4.151),(s*.23,.176,4.133)],.021,gold)
    for j in range(2):
        p=V((s*(.172+.044*j),-.149+.145*j,4.076))
        q=V((s*(.301+.026*j),-.033+.111*j,4.495+.098*j))
        crystal(p,q,.068)
        for side in (-1,1):
            arc([p,p.lerp(q,.43)+V((side*.083,0,0)),q],.012,light)
    tube([(s*.244,-.012,3.676),(s*.357,.052,3.732),(s*.475,.167,3.883)],[.065,.044,.001],skin,7)
    for j in range(3):
        tube([(s*.237,.084,3.823),(s*.324,.328,3.812),(s*(.453+.047*j),.572,3.656+j*.097),
              (s*(.473+.038*j),.783,3.72+j*.083)], [.071,.062,.032,.002],blue if j==1 else hair,7)
oval((0,.241,4.046),(.271,.246,.254),hair,N=16)
for j in range(7):
    oval(((j-3)*.06,.345,4.088),(.081,.148,.207),blue if j%2 else hair,(0,(j-3)*12,0))
jewel(0,-.217,4.237,.094,.208)
crystal((0,-.16,4.354),(0,-.066,4.661),.051,(gold,light,gold,light))
for s,suf in [(-1,'.R'),(1,'.L')]:
    joint('Arm'+suf,(s*.463,0,3.191),'Torso')
    a=V((s*.471,0,3.186)); b=V((s*.823,-.071,2.756)); c=V((s*1.418,-.228,2.857))
    tube([a,a.lerp(b,.31),a.lerp(b,.73),b],[.124,.105,.093,.079],[blue,plum,velvet])
    oval(a,(.153,.157,.13),blue)
    crystal((s*.49,-.148,3.079),(s*.467,-.134,3.268),.064)
    joint('Sleeve'+suf,b,'Arm'+suf)
    tube([b,b.lerp(c,.43),b.lerp(c,.52),c],[.091,.107,.079,.049],[plum,gold,skin])
    oval(b,(.104,.112,.104),plum)
    joint('Drape'+suf,(s*1.042,-.13,2.799),'Sleeve'+suf)
    for k in (-1,1):
        panel([((s*1.144,-.149,2.893),(s*.794,-.076,2.829),(0,0,0)),
               ((s*1.135,-.153+.127*k,2.691),(s*.771,-.063+.15*k,2.686),(0,.037*k,0)),
               ((s*1.172,-.153+.194*k,2.152),(s*.79,.133+.22*k,2.241),(0,.109*k,0)),
               ((s*1.356,.126+.131*k,1.693),(s*.993,.446+.19*k,1.831),(0,.089*k,0)),
               ((s*1.281,.544,1.086),(s*1.292,.554,1.102),(0,0,0))],
              [(plum,velvet),(velvet,plum),(azure,ice),(ice,cyan)] if k<0 else [(blue,plum)]*4,gold)
    tube([(s*1.088,-.147,2.818),(s*1.134,-.156,2.829)],[.147,.143],gold,10)
    jewel(s*1.158,-.343,2.245,.039,.096)
    joint('Palm'+suf,c,'Sleeve'+suf)
    oval((s*1.517,-.233,2.876),(.141,.093,.046),skin,(0,-s*11,0))
    for j in range(4):
        p=V((s*1.59,-.309+j*.047,2.884))
        tube([p,p+V((s*.094,(j-1)*.018,.027)),p+V((s*(.15+.032*sin(j)),(j-1)*.026,.111-.012*j))],
             [.022,.018,.006],skin,6)
    tube([(s*1.467,-.278,2.884),(s*1.478,-.325,2.973),(s*1.556,-.337,3.026)],[.036,.025,.007],skin,6)
joint('Diadem',(0,.451,3.793),'Grace')
for s in [-1,1]:
    def halo(a): return (s*.952*sin(a),.451,3.793+.837*cos(a))
    for j in range(4):
        a=.08+j*.357
        tube([halo(a),halo(a+.17),halo(a+.344)],[.017,.025,.014],gold,5,soft=False)
        p=V(halo(a+.344))
        d=(p-V((0,.451,3.793))).normalized()
        crystal(p-d*.045,p+d*.122,.049,(gold,light,gold,light))
crystal((0,.451,4.493),(0,.451,5.052),.1)
for s,suf in [(-1,'.R'),(1,'.L')]:
    joint('Shards'+suf,(s*1.33,0,3.644),'Grace')
    crystal((s*1.158,.013,3.343),(s*1.158,.013,3.839),.101)
# Each bat has two articulated wings. The low pair orbit the seal.
bats=[]
joint('Swarm',(0,0,0),'Seal')
for i,(x,y,z,scale) in enumerate([(-1.367,-.12,3.243,.92),(1.403,.026,3.177,1.07),(-.789,.391,3.814,.67),(.908,.225,3.951,.59),(.699,0,.49,.84),(-.69,0,.345,.73)]):
    p=V((x,y,z))
    name='Bat%d'%i
    joint(name,p,'Swarm' if i>=4 else 'Grace')
    bats.append(name)
    oval(p,(.029,.026,.067),azure,N=6)
    for side in (-1,1):
        def bp(u,v):return p+V((side*u*scale,0,(v+u*.36)*scale))
        tube([bp(.011,.026),bp(.028,.073)],[.016,.002],azure,5)
        joint(name+str(side),p,name)
        outline=[(0,.022),(.071,.064),(.126,.065),(.218,.039),(.166,.014),(.146,-.045),(.099,-.033),(.063,-.072),(.034,-.047),(0,-.042)]
        ids_w=[vert(bp(u,v)) for u,v in outline]
        mid=vert(bp(.074,.006)+V((0,-.017,0)))
        for j in range(len(outline)):
            face([mid,ids_w[j-1],ids_w[j]],batwing if j%3 else azure)
        arc([bp(u,v) for u,v in outline[:4]],.005,ice,4)
# Empty joint that carries the summoned sword: +Z runs up the blade, +X is the cutting edge.
joint('Blade',(0,0,2.38),'Seal')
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
obj.modifiers.new("Regalia", 'ARMATURE').object=rig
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
body=Brawler(rig,joints,None,'Torso')
pose=body.pose
def curve(*samples):
    return float(np.interp(t,np.linspace(0,1,len(samples)),samples))
# --- The two sword attacks -------------------------------------------------
# Keyed on the windup (p, 0..1) and on seconds since the damage tick (k).
# SWING, FALL, REST and GREAT are shared with scripts/crimson_blades.gd.
SWING,FALL,REST=.64,.66,.7
SCALE=.59            # data/graveyard_monsters.json
GREAT=2.4/SCALE      # Hand to tip of the greatsword.
HAND=V((1.5,-.232,2.87))
def mix(a,b,u): return a.lerp(b,u)
def blade(at,along,edge):
    """Put the sword's grip at `at`, given in the scene."""
    d=along.normalized(); e=(edge-d*edge.dot(d)).normalized()
    m=at-joints['Blade'][0]
    pose('Blade',up=m.z,forward=-m.y)
    b=rig.pose.bones['Blade']; b.location.x=m.x
    b.keyframe_insert('location',frame=frame)
    body.turn('Blade',Matrix((e,d.cross(e),d)).transposed())
def arm(s,hand,pole,chest,loose):
    """`loose` blends back to the arm's resting shape."""
    suf='.R' if s<0 else '.L'
    a0,b0=joints['Arm'+suf][0],joints['Sleeve'+suf][0]
    c0=V((HAND.x*s,HAND.y,HAND.z))
    way=(c0-a0).normalized(); out=b0-a0; out=(out-way*out.dot(way)).normalized()
    shoulder=body.on_chest(a0,chest)
    at=mix(hand,body.on_chest(c0,chest),loose)
    lower,_=body._limb('Arm'+suf,'Sleeve'+suf,a0,b0,c0,shoulder,at,mix(V(pole).normalized(),chest@out,loose),chest)
    pose('Palm'+suf)
    # The long sleeve keeps hanging while the forearm turns inside it.
    body.turn('Drape'+suf,Matrix.Identity(3).to_quaternion().slerp(lower.to_quaternion(),.45).to_matrix(),lower)
    return max(0,(at-shoulder).length-((b0-a0).length+(c0-b0).length)*.99)
def torso(yaw,lean,up,forward):
    hips=about('X',lean*.3)@about('Z',yaw*.4)
    chest=about('X',lean)@about('Z',yaw)
    pose('Grace',up=up,forward=forward)
    body.turn('Grace',hips); body.turn('Torso',chest,hips)
    body.turn('Head',about('X',lean*.35)@about('Z',yaw*.25),chest)
    return chest,V((0,-forward,up))
def slash(p,k):
    """The sword grows in her raised right hand, then sweeps from right to left."""
    home=ease(.32,REST-.02,k); on=ease(0,.24,p)
    cock=ease(.26,.58,p)
    u=rush((p-SWING)/(1-SWING),2.2)
    after=1-exp(-k/.09)
    angle=148*(1-u)-106*after
    yaw=(-14*on-30*cock+72*u+26*after)*(1-home)
    lean=(-4*on-5*cock+17*u-3*after)*(1-home)
    chest,move=torso(yaw,lean,(.10*on-.16*u)*(1-home),(-.10*cock+.34*u)*(1-home))
    ahead,right=V((0,-1,-.36)).normalized(),V((-1,0,.32)).normalized()
    def ray(a): return ahead*cos(radians(a))+right*sin(radians(a))
    along=mix(V((-.12,-.16,1)),ray(angle),cock)
    cut=mix(V((.9,-.3,0)),ahead*sin(radians(angle))-right*cos(radians(angle)),cock)
    grip=mix(V((-1.02,-.72,3.36)),V((-.24,-.12,2.98))+ray(angle*.62)*.98,cock)
    rest=body.on_chest((-HAND.x,HAND.y,HAND.z),chest)
    grip=mix(mix(rest,grip,on),rest,home)
    blade(grip+move,along,cut)
    miss=arm(-1,grip,(-.5,.45,-.9),chest,max(1-on,home))
    # The left arm opens for balance and is thrown back by the cut.
    free=mix(V((.95,-.72,3.0)),V((1.22,.42,2.72)),u)
    arm(1,free,(.5,.6,-.7),chest,max(1-ease(.1,.5,p),home))
    return miss,yaw*(1-home),0
def smash(p,k):
    """Both hands go up, the greatsword grows above them and comes straight down."""
    home=ease(.34,REST-.02,k); on=ease(0,.3,p)
    close=ease(.2,.42,p); cock=ease(.44,.64,p)
    u=rush((p-FALL)/(1-FALL),2.4)
    jolt=exp(-k*16)*sin(k*60)*(k>0)
    lean=(-8*on-9*cock+64*u-2.5*jolt)*(1-home)
    up,forward=(.18*on+.05*cock-.62*u+.03*jolt)*(1-home),(-.14*cock+.40*u)*(1-home)
    chest,move=torso(0,lean,up,forward)
    top=mix(V((0,-.52,4.16)),V((0,-.34,4.2)),cock)
    low=V((0,-1.30,2.2))
    grip=mix(top,low,u)+V((0,-.5,.12))*sin(pi*u)
    # Exactly far enough round for the point to meet the ground.
    down=90+degrees(asin((low.z+.18+.05-.62+.04)/GREAT))
    tilt=radians((-14-20*cock)*(1-u)+down*u)
    along,cut=V((0,-sin(tilt),cos(tilt))),V((0,-cos(tilt),-sin(tilt)))
    blade(grip+move,along,cut)
    miss=0
    for s in (-1,1):
        wide=V((s*.98,-.42,3.98))
        hold=grip if s<0 else grip-along*.46
        pole=mix(V((s,-.15,.1)),V((s*.9,.35,-.5)),u)
        miss=max(miss,arm(s,mix(wide,hold,close),pole,chest,max(1-on,home)))
    return miss,0,lean*(1-home)
for name,length in [('Idle',100),('Walk',54),('Run',32),('Attack',60),('Hit',15),('Death',60),('Smash',60)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    reach=0
    for frame in range(length+1):
        body.frame=frame
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.65 if name=='Run' else 0
        fall=curve(0,.01,.04,.16,.28,.66,.97,1) if name=='Death' else 0
        hit=curve(0,.98,.66,.17,0) if name=='Hit' else 0
        sway=sin(w)*(1-fall)
        fight=name in ('Attack','Smash')
        if fight:
            p,k=windup(frame),recovery(frame)*REST
            sway=0
            miss,turned,bent=(slash if name=='Attack' else smash)(p,k)
            reach=max(reach,miss)
            rise=ease(0,.4,p)*(1-ease(.2,.68,k))
        else:
            rise=0
            blade(joints['Blade'][0],V((0,0,1)),V((1,0,0)))
        pose('Seal',z=15*sway)
        if not fight: pose('Grace',-4*pace,2*sway,4*sway,up=.076*sway-.232*fall)
        if not fight: pose('Torso',-5*pace+13*hit-43*fall,0,5*sway+12*hit)
        if not fight: pose('Head',2*sway+3*pace-11*fall,-3*hit,-9*sway)
        pose('Swarm',z=360*t)
        for i,name_bat in enumerate(bats):
            beat=sin(5*w+i*1.7)
            pose(name_bat,0,18*sin(w+i),0,up=.121*sin(2*w+i)+.081*rise)
            for side in (-1,1):
                pose(name_bat+str(side),0,-side*beat*39)
        pose('Diadem',0,4*sway+14*fall,0,up=.052*rise)
        for s,suf in [(-1,'.R'),(1,'.L')]:
            pose('Shards'+suf,0,s*7*sway,s*12*sway,up=s*.118*sway+.243*rise-2.85*fall)
            if fight:
                # The gown trails the twist of the hips and swings back as she bows.
                pose('Train'+suf,-.32*bent,s*6*rise,-.45*turned)
                continue
            pose('Train'+suf,5*sway+7*pace,s*4*sway,6*sway)
            pose('Arm'+suf,-12*pace,s*(3*sway+14*hit+24*fall))
            pose('Sleeve'+suf,0,s*(6*sway+12*pace+19*fall))
            pose('Drape'+suf,6*sway+10*pace,s*(-7*sway-23*fall))
            pose('Palm'+suf,0,s*-3*sway,0)
    if fight: print('REACH',name,'hands miss the grip by',round(reach,3))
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
bpy.data.libraries.write(str(art/'VampireCountess.blend'),{scene},fake_user=True,compress=True)
