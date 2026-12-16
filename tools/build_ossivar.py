"""Blender 5. Build the Ossivar."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/ossivar'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='ossivar'
out=root/'assets/models/monsters/ossivar.glb'
scene=bpy.data.scenes.new("Ossivar")
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0):
    m=bpy.data.materials.new(name)
    m.use_backface_culling=False
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
    mats.append(m)
    return len(mats)-1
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





night=mat('Ink','10152B')
blue=mat('Patina','136074',.43)
gold=mat('Old gold','DC8531',.58)
rim=mat('Electrum','FFE29A',.4)
jade=mat('Spirit','20FFDD',glow=3)
amber=mat('Sun','FF970C',glow=2)
def ball(p,r,m):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/7))) for i in range(8)],
         [(max(.001,r[0]*sin(i*pi/7)),max(.001,r[1]*sin(i*pi/7))) for i in range(8)],m,10)
def star(p,w,h,m):
    tube([p+V((0,0,z)) for z in (-h,0,h)],[.001,w,.001],m,4)

def fang(a,b,r,m):
    a,b=V(a),V(b)
    tube([a,a.lerp(b,.24),b],[r*.71,r,.001],m,5)

bone=mat('Weathered ivory','e4c997')
shade=mat('Sepulchral ochre','9c7058')
wine=mat('Funeral silk','711637')
iron=mat('Blackened bronze','392644',.52)
joint('Root',(0,0,2.4))
# Tattered mantle and stole, with gold-edged split tails
for i in range(-6,7):
    x=i/6
    tube([(x*1.35,.25,4.24),(x*1.47,.73,3.8),(x*1.43,1,2.4),(x*1.85,1.24,.84+.24*cos(i*4)),(x*2.15,1.54,.12+.46*sin(i*7)**2)],
         [(.21,.11),(.27,.17),(.27,.16),(.23,.09),.005],wine if i%2 else iron,6)
for i in range(10):
    z=1.8+i*.27
    tube([(0,.1,z),(0,.1,z+.13),(0,.1,z+.26)],[.24,.17,.22],[shade,bone],7)
star(V((0,-.35,3.48)),.39,.76,jade)
ball((0,-.39,3.48),(.26,.26,.4),jade)
for s in (-1,1):
    for i in range(6):
        z=4.05-i*.225
        r=1.07-.065*i
        tube([(0,.16,z),(s*r*.77,.32,z+.08),(s*r,0,z),(s*r*.85,-.54,z-.15),(s*.36,-.75,z-.22),(s*.14,-.73,z-.12)],
             [.1,.13,.115,.095,.075,.016],[shade,bone,bone,bone,rim],7)
    for i in range(3):
        tube([(0,0,2.52-i*.18),(s*.55,0,2.62-i*.2),(s*.79,0,2.84-i*.21)],[.22,.19,.01],bone,7)
    for i in range(4):
        x=s*(.14+i*.18)
        tube([(x,-.32,2.3),(x*1.17,-.55,1.92),(x*1.6,-.64,.55+.23*i),(x*1.6,-.72,.1+.25*i)],
            [(.14,.08),(.175,.07),(.13,.04),.001],[gold,wine if i%2 else night,gold],6)
    ball((s*1.23,0,4.08),(.65,.62,.48),iron)
    for i in range(4):
        x=s*(.94+.23*i)
        fang((x,0,4.18),(x+s*(.25+i*.12),.12,5.25-.18*i),.21,bone)
    for i in range(2):
        tube([(s*.77,-.32,4.28-i*.18),(s*1.31,-.64,4.11-i*.18),(s*1.87,-.08,4.04-i*.18)],[.13,.14,.02],gold if not i else shade,6)
    star(V((s*1.3,-.67,4)),.13,.26,jade)
    joint('Arm'+str(s),(s*1.3,0,4),'Root')
    tube([(s*1.31,0,4),(s*1.56,0,3.59),(s*1.97,-.08,3.07),(s*2,-.08,2.95)],[.29,.155,.19,.29],bone)
    joint('Hand'+str(s),(s*2,-.08,2.95),'Arm'+str(s))
    for k in (-1,1):
        tube([(s*2,-.08,2.95),(s*(2.25+k*.14),-.53,2.63),(s*2.29,-1.05,2.4)],[.18,.108,.13],bone,7)
    tube([(s*2.2,-.68,2.55),(s*2.24,-.76,2.5),(s*2.29,-1,2.42),(s*2.29,-1.06,2.4)],[.35,.33,.23,.26],[gold,iron,gold])
    ball((s*2.28,-1.19,2.26),(.33,.21,.34),shade)
    for i in range(5):
        d=(i-2)*.145
        h=1.37+.11*abs(i-2)
        x=s*(2.28+d)
        tube([(x,-1.25,2.24),(x+s*d*.6,-1.51,2.02),(x+s*d*.82,-1.62,h+.12),(x,-1.84,h)],[.115,.11,.075,.003],[bone,bone,rim],6)
joint('Mask',(0,0,4.42),'Root')
tube([(0,-.49,4.5),(0,-.48,4.81),(0,-.42,5.09),(0,-.35,5.53),(0,-.23,5.94),(0,-.18,6.11)],
    [(.36,.34),(.47,.52),(.68,.56),(.7,.61),(.54,.51),.32],bone,12)
ball((0,-.88,4.62),(.43,.17,.34),night)
fang((0,-1.049,4.96),(0,-1.05,5.23),.114,night)
for s in (-1,1):
    ball((s*.31,-.937,5.28),(.275,.105,.222),night)
    ball((s*.3,-1.039,5.26),(.111,.046,.09),jade)
    tube([(s*.04,-1.05,5.32),(s*.43,-1.02,5.54),(s*.75,-.72,5.56)],[.06,.153,.01],bone,6)
    fang((s*.58,-.8,5.11),(s*.42,-.99,4.8),.13,bone)
    tube([(s*.55,-.19,5.52),(s*.86,-.13,5.62),(s*1.12,-.12,5.93),(s*1.17,-.26,6.28),(s*1.03,-.52,6.56)],[.24,.24,.17,.1,.005],[gold,shade,bone,rim],8)
for i in range(-4,5):
    fang((i*.087,-1.01,4.87),(i*.09,-1.09,4.68-.14*(abs(i)==3)),.064,bone)
tube([(0,-.31,5.66),(0,-.31,5.8),(0,-.31,5.99)],[.74,.78,.67],[gold,iron],12)
for i in range(11):
    a=tau*i/11
    fang((.65*sin(a),-.31-.65*cos(a),5.78),(.88*sin(a),-.31-.88*cos(a),6.32+.51*(i==0)+.16*sin(i*5)),.189,gold)
star(V((0,-1.13,5.87)),.146,.35,jade)
joint('Jaw',(0,-.38,4.89),'Mask')
for s in (-1,1):
    tube([(s*.47,-.44,4.92),(s*.4,-.79,4.37),(0,-1,4.25)],[.125,.16,.128],bone,7)
for i in range(-3,4):
    fang((i*.106,-1+.038*abs(i),4.3),(i*.113,-1.06+.033*abs(i),4.51),.067,bone)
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


        pose('Root',-7*pace-15*hit+15*lift-22*snap-65*sink,up=.1*wave+.41*lift-.29*snap-1.6*sink)
        pose('Mask',4*wave+14*lift-7*snap,0,6*wave)
        pose('Jaw',-6-4*wave-30*lift-14*snap)
        for d in (-1,1):
            pose('Arm'+str(d),-12*pace-30*lift-22*snap,d*(5*wave+39*lift+10*snap),-d*30*snap)
            pose('Hand'+str(d),-8*wave-76*lift-24*snap,0,-d*15*lift)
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
bpy.data.libraries.write(str(art/'Ossivar.blend'),{scene},fake_user=True,compress=True)
