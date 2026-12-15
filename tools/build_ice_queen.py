"""Build the Ice Queen from the supplied three-view concept, in a new Blender scene."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/ice_queen'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='ice_queen'
out=root/'assets/models/monsters/ice_queen.glb'
scene=bpy.data.scenes.new("IceQueen")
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
skin=mat('Porcelain frost','c7d4ff',.04,.46,.09)
blue=mat('Polar night','213277',.29,.34)
plum=mat('Iris','6132aa',.19,.39)
velvet=mat('Ultraviolet','37206f',.21,.38)
lilac=mat('Periwinkle','a990ef',.16,.41)
hair=mat('Moonlit hair','e3dcff',.11,.39,.09)
gold=mat('Champagne','eabf91',.52,.27)
light=mat('Silver','fff0de',.47,.28)
ice=mat('Glacier','57baff',.21,.24,.31)
azure=mat('Cobalt','285bd4',.33,.26,.18)
cyan=mat('Heart of ice','22deff',.24,.19,1.15)
snow=mat('Snow','c5f6ff',.2,.26,.62)
amethyst=mat('Orchid','bb41fa',.23,.29,.45)
eye=mat('Witchlight','ff44ff',.03,.22,4)
ink=mat('Kohl','2e185d',.13,.37)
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
violet=(velvet,plum,amethyst,lilac)
opal=(plum,lilac,hair,snow)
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
# A cut sapphire replaces the lower body. Alternate facet values around its girdle.
start=len(ids)
tube([(0,0,.348),(0,0,1.156),(0,0,1.681),(0,0,2.193),(0,0,2.44)],
     [.002,.358,.573,.344,.163],[cyan,azure,ice,blue],10,soft=False)
for i in range(10):
    ids[start+1+i]=[cyan,ice,azure,cyan,ice][i%5]
    ids[start+11+i]=[azure,ice,ice,azure,ice][i%5]
    ids[start+21+i]=[ice,snow,ice,cyan,ice][i%5]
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
    for j in range(5):
        a=.1+j*.678
        def hem(angle,r,z): return (s*sin(angle)*r,-cos(angle)*r,z)
        rows=[]
        for i,(r,z,width) in enumerate([(.356,2.54,.87),(.532,2.241,.941),(.871,1.864,.96),(1.318,1.357,.66),(1.225,.864,.008)]):
            theta=a+.121*i
            rows.append((hem(theta,r,z),hem(theta+width,r,z+.045),hem(theta+.36,.123 if i in (1,2,3) else 0,0)))
        panel(rows,[(blue,velvet),(velvet,plum),(plum,amethyst),(azure,ice)],lilac if j%2==0 else blue)
    panel([((s*.106,-.395,2.521),(s*.393,-.172,2.54),(0,-.05,0)),
           ((s*.29,-.606,2.213),(s*.674,-.319,2.232),(0,-.086,0)),
           ((s*.877,-.501,1.892),(s*.892,-.49,1.895),(0,0,0))],[(hair,lilac),(lilac,hair)],light)
    panel([((s*.161,-.394,2.38),(s*.302,-.368,2.383),(0,0,0)),
           ((s*.423,-.704,1.806),(s*.692,-.573,1.761),(0,-.042,0)),
           ((s*.714,-.764,1.425),(s*1.035,-.599,1.373),(0,-.036,0)),
           ((s*1.109,-.484,1.074),(s*1.108,-.49,1.079),(0,0,0))],
          [(blue,velvet),(hair,lilac),(ice,hair)],lilac)
    crystal((s*.937,-.517,1.025),(s*.971,-.521,1.246),.053,violet)
joint('Torso',(0,0,2.38),'Grace')
lathe([(2.28,.431,.336,0),(2.42,.379,.297,0),(2.57,.301,.244,0),
       (2.78,.344,.289,0),(3.04,.512,.347,-.024),(3.216,.513,.292,0),
       (3.32,.361,.226,0),(3.394,.166,.149,0)],[blue,blue,velvet,blue,blue,blue,skin])
for s in (-1,1):
    arc([(s*.089,-.34,2.36),(s*.143,-.262,2.601),(s*.172,-.347,2.886),(s*.404,-.23,3.151)],.026,gold)
    arc([(0,-.386,2.82),(s*.24,-.348,2.975),(s*.455,-.152,3.21)],.024,light)
    oval((s*.16,-.237,3.045),(.219,.152,.162),blue,(0,-s*12,0))
    # Fan of pleated ice around the shoulders.
    for j in range(10):
        a=j/9
        rootp=V((s*(.099+.123*a),-.369+.652*a,3.205))
        top=V((s*(.656+.168*sin(a*pi)), -.37+.912*a,3.455+.287*sin(a*pi*.92)))
        mid=rootp.lerp(top,.61)+V((s*.096,0,-.075))
        tube([rootp,mid,top,top+V((s*.01,.06,.045))],
             [.04,(.091,.122),(.084,.105),.009],[hair if j<3 else ice,ice if j%2 else snow,snow],5,axis=(0,1,0),soft=False)
    arc([(s*.119,-.411,3.208),(s*.459,-.443,3.256),(s*.656,-.377,3.465)],.02,light)
    for i in range(7):
        a=i/6
        base=V((s*(.113+.046*i),-.447+.021*i,3.201+.012*i))
        end=V((s*(.526+.364*sin(pi*a*.75)),-.26+.284*a,3.798-.393*a))
        mid=base.lerp(end,.66)+V((s*.099,-.109,.064))
        tube([base,mid,end],[.014,(.097,.064),.004],[ice if i%2 else hair,snow],5,soft=False)
        arc([base,mid,end],.009,snow,4)
tube([(0,0,3.302),(0,-.028,3.642)],[.134,.129],skin)
garland(.396,.311,2.47,.036,gold,.12)
garland(.172,.159,3.401,.021,gold,.075)
jewel(0,-.36,2.329,.118,.207)
jewel(0,-.437,3.131,.22,.257,violet)
joint('Head',(0,0,3.451),'Torso')
lathe([(3.435,.065,.088,-.171),(3.498,.159,.165,-.106),(3.613,.249,.23,-.074),
       (3.747,.291,.272,-.042),(3.94,.298,.27,-.036),(4.13,.221,.214,0),(4.199,.035,.036,0)],skin,32)
oval((0,-.302,3.663),(.034,.033,.052),skin)
arc([(-.069,-.291,3.559),(-.023,-.302,3.578),(0,-.305,3.574),(.023,-.302,3.578),(.069,-.291,3.559)],.012,ink)
oval((0,-.294,3.55),(.046,.012,.014),plum)
oval((0,.093,3.887),(.327,.333,.418),hair,N=16)
for s in (-1,1):
    oval((s*.124,-.297,3.742),(.089,.022,.042),amethyst,(0,-s*16,s*24))
    oval((s*.124,-.316,3.742),(.054,.013,.027),eye,(0,-s*16,s*24))
    tube([(s*.048,-.32,3.731),(s*.094,-.328,3.774),(s*.176,-.306,3.787),(s*.243,-.233,3.83)],
         [.006,.015,.017,.001],ink,6)
    tube([(s*.056,-.311,3.815),(s*.137,-.29,3.854),(s*.221,-.231,3.837)],[.009,.019,.001],plum,6)
    tube([(0,-.171,4.14),(s*.223,-.214,3.977),(s*.276,-.173,3.753),(s*.303,-.05,3.593)],
         [.143,.091,.058,.003],lilac,8)
    tube([(s*.257,-.053,3.663),(s*.327,-.035,3.701),(s*.401,.068,3.785)],[.055,.046,.002],skin,7)
    arc([(s*.29,-.113,3.678),(s*.29,-.151,3.548)],.011,gold)
    crystal((s*.29,-.151,3.329),(s*.29,-.151,3.566),.052,opal)
    arc([(0,-.352,3.895),(s*.156,-.296,4.027),(s*.307,-.133,3.966),(s*.311,.131,3.974)],.022,gold)
    for j in range(3):
        crystal((s*(.101+j*.084),-.209+.072*j,3.952),
                (s*(.237+.116*j),-.236+.094*j,4.473-j*.148),.109-.015*j,opal if j<2 else (azure,lilac,ice,snow))
crystal((0,-.312,3.991),(0,-.228,4.59),.162)
jewel(0,-.342,4.034,.08,.134)
joint('Mane',(0,.224,3.964),'Head')
for j in range(-5,6):
    x=j/5
    k=abs(x)
    tube([(x*.163,.093,4.102),(x*.336,.453,3.849),(x*.439,.812,3.683-.181*(j%3)),
          (x*.482+.154,1.197-.214*k,3.128+.456*k),(x*.472-.089,1.569-.38*k,2.913+.64*k),
          (x*.486-.377,1.991-.782*k,2.259+1.014*k+.143*(j%3))],
         [.095,.147,.162,.126,.091,.002],[hair,hair if j%2 else lilac,lilac,hair if j%3 else plum,lilac],6,soft=False)
for s,suf in [(-1,'.R'),(1,'.L')]:
    joint('Arm'+suf,(s*.463,0,3.191),'Torso')
    a=V((s*.471,0,3.186)); b=V((s*.823,-.071,2.756)); c=V((s*1.418,-.228,2.857))
    tube([a,a.lerp(b,.31),a.lerp(b,.73),b],[.124,.105,.093,.079],[blue,skin,skin])
    oval(a,(.153,.157,.13),blue)
    crystal((s*.49,-.148,3.079),(s*.467,-.134,3.268),.064)
    joint('Sleeve'+suf,b,'Arm'+suf)
    tube([b,b.lerp(c,.43),b.lerp(c,.52),c],[.091,.107,.079,.049],[plum,gold,skin])
    oval(b,(.104,.112,.104),plum)
    crystal((s*.847,-.057,2.785),(s*.687,-.056,2.979),.061)
    joint('Drape'+suf,(s*1.042,-.13,2.799),'Sleeve'+suf)
    for back in [-1,1]:
        panel([((s*1.161,-.13,2.896),(s*.809,-.049,2.841),(0,0,0)),
               ((s*1.091,-.13+.169*back,2.719),(s*.792,-.075+.122*back,2.687),(0,.068*back,0)),
               ((s*1.336,-.131+.237*back,2.113),(s*.859,.039+.14*back,2.281),(0,.108*back,0)),
               ((s*1.286,.12,1.606),(s*1.28,.141,1.633),(0,0,0))],
              [(plum,velvet),(velvet,plum),(plum,amethyst)],gold)
    tube([(s*1.111,-.145,2.852),(s*1.373,.069,2.358),(s*1.717,.167,2.121)],
         [.064,(.117,.05),.03],[gold,light],5,soft=False)
    jewel(s*1.213,-.399,2.367,.061,.159,violet)
    jewel(s*1.714,.146,2.114,.062,.098,violet)
    crystal((s*1.714,.142,1.416),(s*1.714,.142,2.009),.117,violet)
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
    for j in range(6):
        a=.059+j*.321
        tube([halo(a),halo(a+.153),halo(a+.304)],[.016,.031,.018],light if j<2 else gold,5,soft=False)
    crystal((s*.682,.444,4.116),(s*.921,.444,4.512),.097)
    crystal((s*.994,.444,3.986),(s*1.01,.444,4.145),.039)
crystal((0,.451,4.494),(0,.451,4.975),.11)
for s,suf in [(-1,'.R'),(1,'.L')]:
    joint('Shards'+suf,(s*1.33,0,3.644),'Grace')
    for x,z,h in [(1.31,3.742,.34),(1.147,3.216,.123),(1.601,3.313,.114)]:
        crystal((s*x,0,z-h),(s*x,0,z+h),.37*h)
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
def pose(name,x=0,y=0,z=0,up=0,forward=0):
    b=rig.pose.bones[name]
    b.rotation_mode='XYZ'
    b.rotation_euler=tuple(map(radians,(x,z,-y)))
    b.location=(0,up,forward)
    for field in ['rotation_euler','location']: b.keyframe_insert(field,frame=frame)
def curve(*samples):
    return float(np.interp(t,np.linspace(0,1,len(samples)),samples))
for name,length in [('Idle',100),('Walk',54),('Run',32),('Attack',60),('Hit',15),('Death',60)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.65 if name=='Run' else 0
        fall=curve(0,.01,.04,.16,.28,.66,.97,1) if name=='Death' else 0
        hit=curve(0,.98,.66,.17,0) if name=='Hit' else 0
        rise=curve(0,.27,.87,1,.62,0,0,0,0) if name=='Attack' else 0
        cast=curve(0,0,0,0,.29,1,.66,.21,0) if name=='Attack' else 0
        sway=sin(w)*(1-fall)
        pose('Seal',z=15*sway)
        pose('Grace',-4*pace+4*rise-6*cast,2*sway,4*sway,up=.076*sway+.151*rise-.232*fall,forward=.095*cast)
        pose('Torso',-5*pace+4*rise-11*cast+13*hit-43*fall,0,5*sway+12*hit)
        pose('Head',2*sway+3*pace+8*cast-11*fall,-3*hit,-9*sway)
        pose('Mane',5*sway+10*pace+14*cast+22*fall,0,6*sway)
        pose('Diadem',0,4*sway+14*fall,0,up=.052*rise)
        for s,suf in [(-1,'.R'),(1,'.L')]:
            pose('Train'+suf,5*sway+7*pace,s*(4*sway+11*rise),6*sway)
            pose('Arm'+suf,-12*pace,s*(3*sway-21*rise+14*hit+24*fall),-s*32*cast)
            pose('Sleeve'+suf,0,s*(6*sway-27*rise+12*pace+19*fall),-s*(29*cast+12*rise))
            pose('Drape'+suf,6*sway+10*pace,s*(-7*sway+39*rise-23*fall))
            pose('Palm'+suf,0,s*(-3*sway-18*rise+23*cast),0)
            pose('Shards'+suf,0,s*7*sway,s*12*sway,up=s*.118*sway+.243*rise-.37*cast-2.85*fall,forward=1.255*cast)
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
bpy.data.libraries.write(str(art/'IceQueen.blend'),{scene},fake_user=True,compress=True)
