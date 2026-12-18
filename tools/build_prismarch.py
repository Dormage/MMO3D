"""Run in Blender 5's scripting workspace. Builds a separate scene and exports it.
Set ROOT to the Godot directory if running from an unsaved text block.
"""
import bpy, bmesh, math, random, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
out = root / 'assets/models/monsters/prismarch.glb'
scene = bpy.data.scenes.new("Prismarch")
bpy.context.window.scene = scene
scene.render.fps = 30
link = scene.collection.objects.link
rng = random.Random(37)
# Stone texture: multiscale mineral mottling with a fine network of pale veins.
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
v = np.clip(.55 + .16*f + .035*noise(256)+.24*np.exp(-abs(f-.32)*60),.13,1)
rgba = np.stack((.49*v,.386*v,.67*v,v*0+1),axis=2)
tex = bpy.data.images.new('Amethyst breccia',width=n,height=n,alpha=False)
tex.pixels.foreach_set(rgba.astype('f').ravel())
tex.pack()
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0,stone=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
    if stone:
        t=m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image=tex
        t.location=(-360,260)
        m.node_tree.links.new(t.outputs[0],p.inputs['Base Color'])
    mats.append(m)
    return len(mats)-1
dark=mat("Fissures","221833")
stone=mat("Porphyry","493265",stone=True)
rim=mat("Chiseled edges","715683",.33)
gold=mat("Sun filigree","ffbc50",.73,.26,.23)
bone=mat("Alabaster","fff2d6",.28,.34)
violet=mat("Amethyst","9738ff",.45,.19,.38)
pink=mat("Orchid","fa52ff",.32,.16,.84)
ice=mat("Aether","42eaff",.28,.14,1.8)
white=mat("Star","cfffff",.2,.15,3)
blue=mat("Sapphire","4761ff",.35,.2,.6)
black=mat("Visor","0b0615")
# Build a rigidly weighted mesh from irregular, bevelled plate courses.
verts=[]; faces=[]; ids=[]; weights={}; joints={}
def joint(name,pos,parent=None):
    global part
    part=name
    joints[name]=(V(pos),parent)
    weights[name]=[]
def solid(points,polys,material):
    i=len(verts)
    verts.extend(points)
    weights[part].extend(range(i,len(verts)))
    for k,face in enumerate(polys):
        faces.append([i+j for j in face])
        ids.append(material if isinstance(material,int) else material[k%len(material)])
def rings(center,rows,m=stone,N=9,rot=(0,0,0),jitter=0):
    R=Euler(tuple(map(radians,rot))).to_matrix()
    pts=[]; polys=[]; colors=[]
    for k,(z,rx,ry,dx,dy) in enumerate(rows):
        for j in range(N):
            t=tau*j/N
            d=1+rng.uniform(-jitter,jitter)
            pts.append(V(center)+R@V((dx+sin(t)*rx*d,dy-cos(t)*ry*d,z)))
            if k:
                a=(k-1)*N+j; b=(k-1)*N+(j+1)%N
                polys.append([a,b,b+N,a+N])
                colors.append(m if isinstance(m,int) else m[k-1])
    polys.extend([list(range(N))[::-1],list(range(len(pts)-N,len(pts)))])
    solid(pts,polys,colors+[colors[0],colors[-1]])
def rock(pos,s,rot=(0,0,0),m=stone,N=9):
    a,b,c=s
    rings(pos,[(z*c,a*w,b*w,0,0) for z,w in [(-1,.50),(-.74,.88),(-.34,1),(.46,.96),(.84,.72),(1,.42)]],
          [dark,m,m,m,rim] if m==stone else m,N,rot,.065)
def gem(a,b,r,colors=(violet,pink),N=5):
    axis=V(b)-V(a)
    R=axis.to_track_quat('Z','Y').to_matrix()
    pts=[V(a),V(b)]
    for j in range(N):
        t=tau*j/N
        pts.append(V(a)+axis*.48+R@V((r*sin(t),r*cos(t),0)))
    solid(pts,[[i,2+j,2+(j+1)%N] for i in [0,1] for j in range(N)],
          [colors[0]]*N+[colors[1] if j%2 else colors[0] for j in range(N)])
def line(points,r=.032,m=gold):
    for a,b in zip(points,points[1:]):
        d=V(b)-V(a)
        R=d.to_track_quat('Z','Y').to_matrix()
        solid([V(p)+R@V((r*cos(j*pi/2),r*sin(j*pi/2),0)) for p in (a,b) for j in range(4)],
              [[j,(j+1)%4,(j+1)%4+4,j+4] for j in range(4)]+[[0,1,2,3],[4,5,6,7]],m)
def plate(path,peak,m):
    l=len(path)
    solid(path+[peak,V(peak)+V((0,.24,0))],[[j,(j+1)%l,l+i] for i in range(2) for j in range(l)],m)
def diamond(y,z,w,h,m=gold,r=.032):
    line([(0,y,z+h),(w,y,z),(0,y,z-h),(-w,y,z),(0,y,z+h)],r,m)

def prism(a,b,r,body=violet,tip=pink):
    """Clustered quartz habit with a gilt socket, long facets and a cut tip."""
    D=V(b)-V(a)
    orient=D.to_track_quat('Z','Y')
    shape=[(0,.71),(.09,1),(.14,.96),(.69,.78),(.76,.72),(1,.015)]
    rows=[(h*D.length,r*w,r*w*.77,0,0) for h,w in shape]
    rings(a,rows,[dark,gold,body,body,tip],6,tuple(math.degrees(x) for x in orient.to_euler()))

def boss(x,y,z,w,h,body=blue):
    """Diamond cabochon and its bevelled setting."""
    for inset,f,m in [(0,1.18,dark),(.028,1,gold),(.068,.72,body)]:
        depth=y-inset
        plate([(x,depth,z+h*f),(x+w*f,depth,z),(x,depth,z-h*f),(x-w*f,depth,z)],
              (x,depth-.104*f,z),m)

joint('Pelvis',(0,0,1.27))
rock((0,0,1.31),(.88,.52,.52))
for s in (-1,1):
    line([(0,-.55,1.07),(s*.46,-.5,1.31),(s*.78,-.32,1.45)],.043)
boss(0,-.56,1.16,.16,.22,violet)
joint('Mantle',(0,0,1.45),'Pelvis')
rings((0,0,0),[(1.28,.65,.42,0,0),(1.72,.87,.60,0,0),(2.6,1.37,.78,0,0),
 (3.02,1.18,.68,0,.03),(3.22,.72,.56,0,.02)],stone,12,jitter=.028)
for s in [-1,1]:
    for j in range(3):
        rock((s*(.47+.12*j),-.43-.055*j,1.65+.39*j),(.5+.08*j,.26,.25+.07*j),
             (0,-s*31,0))
    line([(s*.73,-.71,2.77),(s*.57,-.88,2.57),(s*.75,-.85,2.36),(s*.54,-.84,2.16)])
    rock((s*.48,.46,2.45),(.62,.31,.87),(0,-s*23,0))
    line([(s*.36,.675,3.04),(s*.66,.77,2.66),(s*.45,.745,2.43),(s*.57,.74,2.22),(0,.59,1.64)])
    line([(s*.2,.805,2.52),(0,.83,2.76),(0,.85,2.28),(s*.2,.805,2.52)],.024,ice)
    for j in range(3):
        x=s*(.88-.12*j)
        z=2.23-.31*j
        line([(x+s*.31,-.615,z+.16),(x,-.762,z),(x-s*.16,-.776,z+.02)],.018,violet)
    # Forked breastplate surrounds a suspended cut stone.
    line([(0,-1.,1.54),(s*.52,-1.,2.13),(s*.34,-.99,2.4)],.057,rim)
    line([(s*.25,-1.,1.76),(s*.56,-1.,2.13),(s*.86,-.82,2.29)],.019,gold)
    boss(s*.52,-1.03,2.13,.073,.12,ice)
diamond(.81,2.52,.32,.45)
line([(0,.80,3.14),(0,.82,2.97)])
line([(0,.82,2.07),(0,.64,1.45)])
rock((0,-.69,2.12),(.52,.22,.52),(0,0,0),dark,8)
diamond(-.935,2.13,.45,.5,gold,.048)
gem((0,-.98,1.67),(0,-.98,2.59),.39,(violet,ice),4)
gem((0,-1.23,1.91),(0,-1.23,2.46),.22,(pink,ice),4)
gem((0,-1.4,2.11),(0,-1.4,2.34),.085,(ice,white),4)
gem((0,-.77,1.34),(0,-.8,1.75),.13)
joint('Crown',(0,-.39,2.79),'Mantle')
rock((0,-.48,3.03),(.61,.55,.57),m=dark)
for s in [-1,1]:
    for j in range(3):
        gem((s*.22,-.47+j*.21,3.07),(s*(.58+.14*j),-.32+j*.39,3.91-.17*j),.23)
    prism((s*.15,-.44,3.18),(s*.48,.18,4.15),.246,blue,violet)
    # Swept ivory brows, recessed eyes and lower mandible.
    plate([(0,-1.14,3.03),(s*.28,-1.06,3.25),(s*.62,-.69,3.56),(s*.48,-.88,3.09),(0,-1.17,2.88)],(s*.27,-1.23,3.13),bone)
    plate([(0,-1.16,2.9),(s*.49,-.91,3.1),(s*.35,-.96,2.79),(0,-1.14,2.66)],(s*.2,-1.15,2.89),black)
    plate([(s*.045,-1.213,2.877),(s*.352,-1.131,3.026),(s*.239,-1.166,2.872)],
          (s*.19,-1.235,2.92),ice)
    line([(s*.097,-1.233,2.89),(s*.258,-1.207,2.962)],.014,white)
    line([(0,-1.193,2.91),(s*.32,-1.172,3.102),(s*.62,-.705,3.553)],.023,gold)
    plate([(0,-1.19,2.72),(s*.37,-1.04,2.85),(s*.28,-1.04,2.62),(0,-1.15,2.48)],(s*.13,-1.19,2.65),bone)
    line([(s*.105,-1.204,2.699),(s*.158,-1.2,2.608),(s*.245,-1.09,2.576)],.015,dark)
    plate([(s*.36,-1.,2.82),(s*.535,-.89,3.07),(s*.76,-.38,3.02),(s*.422,-.84,2.47)],
          (s*.54,-.997,2.78),rim)
    line([(s*.37,-1.025,2.82),(s*.522,-1.,2.785),(s*.426,-.864,2.49)],.026)
    prism((s*.16,-.96,3.108),(s*.63,-.52,3.96),.17)
prism((0,-1.016,3.105),(0,-.548,4.265),.27,blue,ice)
prism((0,-1.138,3.12),(0,-.861,3.985),.142,ice,white)
boss(0,-1.212,3.123,.111,.17,blue)
for s,label in [(-1,'.R'),(1,'.L')]:
    joint('Thigh'+label,(s*.57,0,1.34),'Pelvis')
    rock((s*.68,.03,1),(.48,.49,.5),(0,-s*20,0))
    joint('Shin'+label,(s*.72,-.06,.78),'Thigh'+label)
    rock((s*.74,.02,.57),(.49,.48,.44))
    rock((s*.75,-.37,.65),(.39,.22,.35))
    line([(s*.52,-.56,.74),(s*.75,-.61,.57),(s*.98,-.56,.74)])
    gem((s*.75,-.63,.5),(s*.75,-.63,.81),.085,(gold,gold),4)
    line([(s*.4,-.448,.625),(s*.741,-.622,.424),(s*1.103,-.456,.628)],.024,rim)
    for j in range(2):
        prism((s*1.07,.2*j-.17,.45),(s*(1.31-.04*j),.34*j-.14,.99),.11)
    joint('Sole'+label,(s*.74,0,.32),'Shin'+label)
    rock((s*.77,-.16,.27),(.63,.71,.265))
    for j in range(3):
        rock((s*(.44+.32*j),-.672+.035*j,.18),(.197,.28,.178),N=7)
        line([(s*(.331+.32*j),-.843+.035*j,.287),(s*(.44+.32*j),-.922+.035*j,.245),
              (s*(.545+.32*j),-.846+.035*j,.284)],.019,gold)
    joint('Shoulder'+label,(s*1.14,0,2.77),'Mantle')
    rock((s*1.46,0,2.26),(.5,.52,.71),(0,-s*14,0))
    rock((s*1.49,-.02,2.65),(.68,.66,.49),(0,s*13,0))
    rock((s*1.48,-.01,2.88),(.66,.65,.45),(0,s*18,0))
    # Swept fans read from the high follow camera as well as head-on.
    for x,y,z,dx,dy,dz,r,c in [
            (1.29,.17,3.04,.26,.44,1.12,.255,blue),
            (1.51,.06,2.99,.64,.27,1.02,.29,violet),
            (1.68,.04,2.92,.71,.37,.62,.207,blue),
            (1.81,-.19,2.87,.76,-.08,.38,.158,violet),
            (1.36,-.32,3.,.18,-.21,.68,.193,violet),
            (1.64,-.34,2.95,.36,-.17,.57,.134,blue)]:
        prism((s*x,y,z),(s*(x+dx),y+dy,z+dz),r,c,pink if c==violet else ice)
    plate([(s*1.04,-.48,2.84),(s*1.31,-.62,3.25),(s*1.87,-.57,3.06),
           (s*2.28,-.35,2.7),(s*1.79,-.67,2.82),(s*1.39,-.69,2.56)],
          (s*1.47,-.785,2.962),rim)
    line([(s*1.09,-.55,2.86),(s*1.33,-.683,3.239),(s*1.84,-.63,3.05),(s*2.267,-.361,2.709)],.036)
    line([(s*1.11,-.54,2.812),(s*1.39,-.74,2.57),(s*1.788,-.685,2.785),(s*2.272,-.364,2.69)],.054)
    boss(s*1.437,-.795,2.915,.146,.214,violet)
    line([(s*1.04,-.48,2.79),(s*1.39,-.68,2.54),(s*1.82,-.62,2.76),(s*2.08,-.28,2.64),(s*2.12,.16,2.59),(s*1.78,.57,2.76),(s*1.5,.65,2.56)])
    joint('Bracer'+label,(s*1.63,0,1.92),'Shoulder'+label)
    rock((s*1.68,-.08,1.89),(.48,.48,.4),m=dark)
    rock((s*1.72,-.21,1.49),(.61,.63,.61),(15,0,0))
    rock((s*1.72,-.31,1.28),(.625,.62,.32),(16,0,0))
    line([(s*1.21,-.57,1.55),(s*1.45,-.79,1.37),(s*1.77,-.884,1.63),(s*2.09,-.76,1.38),(s*2.32,-.44,1.18),(s*2.33,-.1,1.28),(s*2.13,.26,1.52),(s*1.86,.43,1.72)])
    line([(s*1.6,-.87,1.31),(s*1.77,-.934,1.48),(s*1.94,-.87,1.31)],.024)
    boss(s*1.77,-.927,1.65,.21,.286,blue)
    boss(s*1.77,-1.045,1.65,.091,.145,ice)
    for j in range(3):
        y=-.54+.34*j
        prism((s*2.079,y,1.27),(s*(2.59-.04*j),y+.14,1.85+.17*j),.16,violet if j!=1 else blue)
    line([(s*1.21,-.6,1.165),(s*1.47,-.843,1.085),(s*1.822,-.91,1.134),
          (s*2.17,-.68,1.11),(s*2.3,-.48,1.18)],.047)
    joint('Fist'+label,(s*1.7,-.43,1.15),'Bracer'+label)
    rock((s*1.64,-.51,.94),(.5,.47,.44),m=dark)
    for j in range(4):
        rock((s*(1.32+j*.209),-.86+.03*abs(j-1),.85+.028*j),(.134,.19,.24),(10,0,s*3),N=7)
        rock((s*(1.32+j*.209),-.75,.68+.026*j),(.13,.185,.126),N=7)
        boss(s*(1.32+j*.209),-1.026+.03*abs(j-1),.922+.028*j,.065,.09,violet)
    rock((s*1.25,-.67,1.02),(.18,.22,.26),(26,s*25,0))
mesh=bpy.data.meshes.new("Prismatic armor")
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new("Lithic plates",mesh)
link(obj)
for m in mats: mesh.materials.append(m)
for p,i in zip(mesh.polygons,ids): p.material_index=i
for name,indices in weights.items():
    obj.vertex_groups.new(name=name).add(indices,1,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
edges=[e for e in bm.edges if e.is_manifold and e.link_faces[0].material_index in [stone,dark,bone] and e.calc_face_angle()>.42]
bmesh.ops.bevel(bm,geom=edges,material=-1,offset=.013,segments=1,affect='EDGES',clamp_overlap=True)
bm.to_mesh(mesh)
bm.free()
mesh.update()
uv=mesh.uv_layers.new()
for p in mesh.polygons:
    idx=max(range(3),key=lambda j: abs(p.normal[j]))
    for i in p.loop_indices:
        point=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=(point[(idx+1)%3]*.71,point[(idx+2)%3]*.71)
arm=bpy.data.armatures.new("Prismarch")
rig=bpy.data.objects.new("Prismarch",arm)
link(rig)
obj.parent=rig
obj.modifiers.new("Rigid stone", 'ARMATURE').object=rig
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
def stride_pose(run):
    # Solve both links for a level planted sole. The swing toe peels up,
    # passes the loaded leg and settles a few frames ahead of the weight.
    phase=t*tau
    swing=sin(phase)
    bob=.035*(-cos(2*phase))- (.181 if run else .109)
    pose('Pelvis',up=bob)
    pose('Mantle',9*run+2.6*sin(2*phase),3.7*cos(phase),10*swing)
    pose('Crown',-7*run-1.6*sin(2*phase-.42),-2.6*cos(phase),-8.6*swing)
    for s,label in [(-1,'.R'),(1,'.L')]:
        lift=max(0,s*cos(phase))
        lift=lift*lift*(.265 if run else .162)
        dz=(.422 if run else .331)*s*swing
        h=1.02+bob-lift
        a,b=math.hypot(.56,.06),math.hypot(.46,.06)
        reach=min(math.hypot(h,dz),a+b)
        knee=math.degrees(math.acos((reach*reach-a*a-b*b)/(2*a*b)))
        hip=math.degrees(math.atan2(dz,h)+math.atan2(b*sin(radians(knee)),a+b*cos(radians(knee))))
        thigh=math.degrees(math.atan2(.06,.56))-hip
        calf=knee-math.degrees(math.atan2(.06,.56)+math.atan2(.06,.46))
        pose('Thigh'+label,thigh)
        pose('Shin'+label,calf)
        pose('Sole'+label,-thigh-calf-65*lift*s*swing)
        pose('Shoulder'+label,s*(22 if run else 14)*sin(phase-.22),-s*3)
        pose('Bracer'+label,-10+6*s*sin(phase-.58)-7*run)
        pose('Fist'+label,5+7*s*sin(phase-.8))

def curve(*samples):
    k=t*(len(samples)-1)
    i=min(int(k),len(samples)-2)
    u=k-i
    return samples[i]+(samples[i+1]-samples[i])*u*u*(3-2*u)
for name,length in [('Idle',90),('Walk',40),('Run',24),('Attack',54),('Hit',9),('Death',39)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(0,length+1):
        t=frame/length
        wave=sin(t*tau)
        if name in ('Walk','Run'):
            stride_pose(name=='Run')
            continue
        cast=curve(0,.14,.56,.81,1,1,.96,.62,.28,0) if name=='Attack' else 0
        slam=curve(0,0,.5,1,.2,0) if name=='Attack' else 0
        hit=curve(0,1,.52,.12,0) if name=='Hit' else 0
        fall=curve(0,.06,.36,.83,1,.94,1) if name=='Death' else 0
        breath=wave if name=='Idle' else 0
        lag=sin(t*tau-.81) if name=='Idle' else 0
        pose('Pelvis',up=-.75*fall,forward=.15*fall)
        pose('Mantle',4*slam-8*cast-12*hit+51*fall+1.8*breath,5*hit+lag,8*hit+2.5*lag,
             up=.061*breath+.09*cast)
        pose('Crown',-3*lag-14*cast-11*hit+12*fall,-lag,-4*breath-10*hit)
        for s,label in [(-1,'.R'),(1,'.L')]:
            pose('Thigh'+label,-69*fall)
            pose('Shin'+label,134*fall,up=.18*fall)
            pose('Sole'+label,-65*fall,up=-.05*fall)
            pose('Shoulder'+label,3*s*lag-25*cast-22*slam-6*hit-76*fall,
                 s*(1.9*breath+cast*51+4*hit+9*fall),-s*cast*17)
            pose('Bracer'+label,-4*lag-26*cast-25*slam-3*fall)
            pose('Fist'+label,4*breath+61*cast-7*fall,s*cast*17)
    track=rig.animation_data.nla_tracks.new()
    track.name=name
    track.strips.new(name,0,act)
    track.mute=name!='Idle'
    act.use_fake_user=True
    rig.animation_data.action=None

scene.name='Prismarch • Gallery'
scene.frame_start=0
scene.frame_end=90
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
