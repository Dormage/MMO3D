"""Blender 5, run in background with --factory-startup. Cindermaw of Sobioor."""
import bpy,bmesh,random,numpy as np
from mathutils import Vector as V,Euler
from pathlib import Path
from math import *
root=Path(__file__).resolve().parents[1]
art=root/'art/cindermaw'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='cindermaw'
out=root/'assets/models/monsters/cindermaw.glb'
scene=bpy.data.scenes.new('Cindermaw')
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
rng=random.Random(67)
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0,mineral=False):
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
rock=mat('Obsidian','302333')
lip=mat('Ash','594053')
seam=mat('Slag','1e1724')
red=mat('Scoria','753334')
bone=mat('Fossil','e4b581')
shadow=mat('Ancient horn','a16a49')
lava=mat('Mantle','ff4204',glow=2.2)
hot=mat('Sulphur','ffb717',glow=4)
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
def stone(p,r,rot=(0,0,0),m=rock,chip=True):
    # Offset octagonal courses, with chipped corners and a tight lower bevel.
    R=Euler(tuple(map(radians,rot))).to_matrix()
    sides=[(-.66,-1),(.56,-1),(1,-.58),(1,.54),(.55,1),(-.59,1),(-1,.52),(-1,-.56)]
    for i,(z,width) in enumerate([(-1,.56),(-.65,.91),(.19,1),(.77,.85),(1,.54)]):
        row=[]
        for a,b in sides:
            shift=lambda: rng.uniform(-.082,.082)
            row.append(vert(V(p)+R@V(((width*a+shift())*r[0],(width*b+shift())*r[1],(z+shift()*(abs(z)<1))*r[2]))))
        if i==0: face(row[::-1],m)
        else:
            for j in range(8):
                color=lip if chip and i==4 and rng.random()<.54 else m
                face([prev[j-1],prev[j],row[j],row[j-1]],color)
        prev=row
    face(row,m)
def spike(a,b,r,m=rock):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.32),b],[r,r*.83,.004],m,6,soft=False)

# A glowing ellipsoid under individually extruded, chipped crust plates.
def crust(p,size,n=10,k=6):
    def point(a,t):
        return V((cos(a)*sin(t),sin(a)*sin(t),cos(t)))
    def world(v):
        return V(p)+V(tuple(x*y for x,y in zip(v,size)))
    rows=[]
    for i in range(k+1):
        row=[]
        for j in range(n):
            t=(i+(rng.uniform(-.22,.22) if 0<i<k else 0))*pi/k
            row.append(point((j+i*.38+rng.uniform(-.16,.16))*tau/n,t))
        rows.append(row)
    for i in range(k):
        for j in range(n):
            vs=[rows[i][j-1],rows[i+1][j-1],rows[i+1][j],rows[i][j]]
            if i==0:vs.pop()
            if i==k-1:vs.pop(1)
            face([vert(world(v*.97)) for v in vs],lava)
            mid=sum(vs,V())/len(vs)
            def ring(scale,r):
                return [vert(world(mid.lerp(v,scale)*r)) for v in vs]
            low=ring(.85,.91)
            edge=ring(.86,1.035)
            top=ring(.69,rng.uniform(1.09,1.18))
            for h in range(len(vs)):
                face([low[h-1],low[h],edge[h],edge[h-1]],red)
                face([edge[h-1],edge[h],top[h],top[h-1]],lip if h==0 else rock)
            face(top,rng.choice([rock,rock,seam]))
            face(low[::-1],seam)

def mask(x,y,z,r):
    def at(a,b,c):return (x+r*a,y+r*b,z+r*c)
    stone(at(0,0,.1),(.34*r,.23*r,.31*r),m=bone,chip=False)
    stone(at(0,-.12,-.13),(.19*r,.17*r,.17*r),m=bone,chip=False)
    for s in [-1,1]:
        stone(at(.165*s,-.22,.07),(.146*r,.052*r,.098*r),(0,-s*28,0),seam,False)
        stone(at(.163*s,-.27,.063),(.088*r,.026*r,.041*r),(0,-s*28,0),hot,False)
        spike(at(.04*s,-.25,.13),at(.44*s,-.16,.39),.093*r,bone)
        spike(at(.25*s,-.15,-.02),at(.16*s,-.28,-.38),.079*r,bone)
        spike(at(.07*s,-.21,-.19),at(.065*s,-.25,-.39),.058*r,bone)
    spike(at(0,-.298,-.14),at(0,-.298,-.02),.055*r,seam)

joint('Root',(0,0,1.1))
spike((0,0,1.65),(0,0,.23),.58,lava)
for i in range(9):
    a=tau*i/9
    spike((.39*cos(a),.39*sin(a),1.52),(.28*cos(a),.28*sin(a),rng.uniform(.32,.89)),.28)
joint('Cinders',(0,0,.5),'Root')
for i in range(14):
    a=tau*i/14
    r=rng.uniform(.25,.68)
    spike((r*cos(a),r*sin(a),rng.uniform(.3,.86)),(r*cos(a)*.8,r*sin(a)*.8,rng.uniform(.09,.27)),.085,rock if i%4 else lava)
joint('Chest',(0,0,1.45),'Root')
crust((0,-.12,1.98),(1.05,.94,.97),14,8)
crust((0,0,2.77),(1.31,.76,.8),12,6)
tube([(0,-.77,3.14),(0,-.85,2.95),(0,-.94,2.71),(0,-1.07,2.38),(0,-1.13,2.02)], [.03,.115,.07,.155,.01],[lava,hot,lava,hot],7,soft=False)
mask(0,-.93,1.46,.75)
for s in (-1,1):
    part='Chest' # The other side's hand must not carry these ribs.
    tube([(0,-.84,1.47),(.59*s,-.72,1.51),(.85*s,0,1.55),(.45*s,.68,1.48),(0,.7,1.44)],[.085]*5,shadow,7,soft=False)
    for j in range(3):
        z=3.03-.285*j
        y=-.77-.135*j
        tube([(.1*s,y,z-.085),(.58*s,y+.04,z),(.95*s,y+.26,z+.08),(1.08*s,0,z+.11),(.72*s,.66,z),(0,.81,z-.16)],
             [.069,.104,.094,.084,.093,.063],bone,6,soft=False)
    for i in range(3):
        spike((s*(.22+i*.28),.3,3.16),(s*(.38+i*.39),.63,4.2-i*.23),.3)
    suffix='.R' if s<0 else '.L'
    joint('Bicep'+suffix,(1.13*s,0,2.96),'Chest')
    crust((1.33*s,0,2.98),(.72,.68,.67))
    crust((1.56*s,-.01,2.45),(.48,.49,.59),8,5)
    spike((1.52*s,.1,3.22),(2.03*s,.24,3.92),.27)
    mask(1.68*s,-.56,3.01,.71)
    joint('Forearm'+suffix,(1.68*s,0,2.04),'Bicep'+suffix)
    crust((1.82*s,-.19,1.77),(.53,.54,.67))
    spike((2.05*s,-.06,1.72),(2.41*s,.03,2.54),.24)
    joint('Fist'+suffix,(1.84*s,-.4,1.32),'Forearm'+suffix)
    stone((1.83*s,-.45,1.23),(.39,.38,.31))
    for j in range(3):
        x=(1.61+j*.23)*s
        joint('Finger%d'%j+suffix,(x,-.6,1.14),'Fist'+suffix)
        tube([(x,-.55,1.25),(x,-.75,.96),(x,-.7,.74),(x-.13*s,-.54,.6)],[.143,.136,.092,.008],[rock,seam,rock],6,soft=False,
             bones=['Fist'+suffix]+['Finger%d'%j+suffix]*3)
    joint('Thumb'+suffix,(1.55*s,-.46,1.28),'Fist'+suffix)
    spike((1.6*s,-.43,1.32),(1.23*s,-.74,.94),.16)
joint('Head',(0,-.4,3.31),'Chest')
stone((0,-.48,3.48),(.47,.37,.45))
mask(0,-.77,3.49,1.12)
for s in [-1,1]:
    tube([(s*x,y,z) for x,y,z in [(.25,-.51,3.69),(.64,-.46,3.89),(.94,-.44,4.04),(1.055,-.45,4.23),(.91,-.51,4.45),(.58,-.59,4.68)]],
         [.235,.192,.172,.142,.094,.005],[shadow,bone,shadow,bone,bone],7,soft=False)
    spike((s*.25,-.68,3.66),(s*.39,-.75,4.08),.16)
spike((0,-.39,3.68),(0,-.33,4.37),.29)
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
obj.modifiers.new("Stone", 'ARMATURE').object=rig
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
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from brawl_rig import Brawler,about,ease,windup,recovery,FRAMES
body=Brawler(rig,joints,(1.83,-.45,1.15))
pose,turn,HUB=body.pose,body.turn,body.hub
def curve(*samples):
    return float(np.interp(t,np.linspace(0,1,len(samples)),samples))
# Seconds after the damage tick. Shared with scripts/cindermaw_brawl.gd.
SPIN,WHIRL=1.05,.68
def hand(s,curl,splay):
    """curl 1 is a closed fist, 0 the resting claw, -1 a flat open hand."""
    suffix='.R' if s<0 else '.L'
    for j in range(3): pose('Finger%d'%j+suffix,88*curl if curl>0 else 30*curl,-s*(j-1)*17*splay)
    pose('Thumb'+suffix,20*max(0,curl),s*38*splay)
def punches():
    _,fists=body.punches(ribs=(1.62,.55,2.0),low=(1.5,.05,1.35),guard=(1.0,-1.25,2.05),blow=(.12,-3.9,1.72),lift=.12)
    pose('Cinders',z=360*frame/FRAMES)
    for s,closed in fists.items(): hand(s,closed,0)

def whirl():
    """Arms thrown wide, hands open. The game turns the whole model twice on top of this."""
    p,k=windup(frame),recovery(frame)*SPIN
    coil=ease(0,.32,p)*(1-ease(.34,.8,p))
    wide=ease(.22,.72,p)*(1-ease(WHIRL-.06,SPIN-.06,k))
    speed=ease(.4,1,p)*(1-ease(.35,WHIRL,k))
    settle=sin(pi*ease(WHIRL-.12,SPIN-.02,k))
    chest=about('X',9*coil+7*wide+4*settle)@about('Z',-26*coil+16*settle)
    pose('Root',up=.12-.2*coil+.3*wide-.08*settle)
    turn('Chest',chest)
    turn('Head',about('X',4*coil+3*wide)@about('Z',18*speed-10*coil),chest)
    pose('Cinders',z=720*frame/FRAMES)
    for s in (-1,1):
        rest,pole=body.hang(s,chest)
        tuck=HUB+chest@(V((.75*s,-1.15,1.75))-HUB)
        # The hands trail a little behind the shoulders.
        out=HUB+chest@(V((3.3*s,-.55*s*speed,2.5))-HUB)
        at=rest.lerp(tuck,coil).lerp(out,wide)
        body.arm(s,at,pole.lerp(chest@V((0,-.5*s,1)),wide),chest,150*wide if s<0 else 0)
        hand(s,-wide+.6*coil*(1-wide),wide)

for name,length in [('Idle',96),('Walk',42),('Run',26),('Attack',FRAMES),('Spin',FRAMES),('Hit',12),('Death',48)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        body.frame=frame
        if name in ('Attack','Spin'):
            punches() if name=='Attack' else whirl()
            continue
        t=frame/length
        w=t*tau
        stride=(1 if name=='Walk' else 1.52 if name=='Run' else 0)
        idle=sin(w) if name=='Idle' else 0
        fall=curve(0,.09,.27,.24,.63,1,.92,1) if name=='Death' else 0
        hit=curve(0,.99,.73,.32,0) if name=='Hit' else 0
        bob=-.074*stride*sin(w)**2
        pose('Root',up=.12+.08*sin(w)-.58*fall,forward=-.1*hit)
        pose('Chest',-4+idle*2+12*hit-61*fall,3*stride*sin(w),9*stride*sin(w)+9*hit,up=.045*idle)
        pose('Head',7*hit-12*fall,0,5*idle-6*stride*sin(w))
        pose('Cinders',z=360*t,up=.09*sin(w*2))
        for s in [-1,1]:
            side='.R' if s<0 else '.L'
            pose('Bicep'+side,9*stride*s*sin(w)+32*fall,s*5*idle)
            pose('Forearm'+side,-7-5*sin(w))
            pose('Fist'+side,6)
            hand(s,0,0)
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
bpy.data.libraries.write(str(art/'Cindermaw.blend'),{scene},fake_user=True,compress=True)
