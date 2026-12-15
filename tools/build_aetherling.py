"""Blender 5. Build the Floating Island crystal spirit in its own scene."""
import bpy, bmesh, random, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
art = root/'art/aetherling'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
key='aetherling'
out=root/'assets/models/monsters/aetherling.glb'
scene=bpy.data.scenes.new("Aetherling")
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
n = 256
rand = np.random.default_rng(42)
y,x = np.mgrid[0:n,0:n] / n
def noise(res):
    g = rand.normal(size=(res,res))
    i,j = (x*res).astype(int),(y*res).astype(int)
    a,b = x*res-i,y*res-j
    return sum(g[(i+u)%res,(j+v)%res]*(a if u else 1-a)*(b if v else 1-b)
               for u in (0,1) for v in (0,1))
# Fine inclusions and mineral veins on planar projections.
f = noise(6)*.52+noise(17)*.25+noise(51)*.12+noise(126)*.07
v=np.clip(.88+.14*f+.045*noise(256),.55,1.1)
base='824e99'
rgba=np.stack([v*(c/255) for c in bytes.fromhex(base)]+[v*0+1],axis=2)
tex = bpy.data.images.new('Amethyst',width=n,height=n,alpha=False)
tex.pixels.foreach_set(rgba.astype('f').ravel())
tex.pack()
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
    if mineral:
        t=m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image=tex
        t.location=(-360,260)
        m.node_tree.links.new(t.outputs[0],p.inputs['Base Color'])
    mats.append(m)
    return len(mats)-1
shell=mat('Fluorite',base,.23,.37,mineral=True)
dark=mat('Aubergine','321b48',.21,.48)
rim=mat('Violet','9e65bd',.25,.33)
shine=mat('Lilac','e6b6ff',.31,.27)
night=mat('Visor','170d2a',.14,.36)
cyan=mat('Aether','19e8ff',.11,.22,2.1)
white=mat('Heart','baffff',.07,.23,2.4)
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
def orb(p,r,m):
    x,y,z=p
    tube([(x,y,z+r[2]*sin(i*pi/7)) for i in range(-3,4)],
         [(r[0]*cos(i*pi/7),r[1]*cos(i*pi/7)) for i in range(-3,4)],m,10)
def jewel(top,left,bottom,right,peak,back,colors=(rim,shell,dark,shell)):
    ring=[vert(q) for q in (top,left,bottom,right)]
    a,b=vert(peak),vert(back)
    for i in range(4):
        face([ring[i],ring[(i+1)%4],a],colors[i])
        face([ring[(i+1)%4],ring[i],b],shell if not i%2 else dark)
def heart(y,z,w,h,sign):
    for s in (-1,1):
        tube([(0,y,z-h),(.59*s*w,y+.035*sign,z), (s*w,y+.061*sign,z+.36*h)],
             [.029,.038,.004],cyan,5)
    jewel((0,y,z+h*.47),(-w*.76,y,z),(0,y,z-h),(w*.76,y,z),
          (0,y+.045*sign,z-.015),(0,y-.06*sign,z),(white,cyan,cyan,white))
joint('Hover',(0,0,.74))
orb((0,0,.718),(.242,.185,.236),dark)
tube([(0,0,.494),(0,0,.665),(0,0,.814),(0,0,.924)],
     [(.117,.115),(.238,.208),(.235,.19),(.114,.1)],shell,9)
heart(-.209,.722,.126,.112,-1)
heart(.21,.742,.106,.091,1)
for s in (-1,1):
    for i in range(2):
        tube([(.137*s,.059,.88-i*.108),(.211*s,.19,.806-i*.093),(.215*s,.313,.704-i*.122)],
             [.104,.088,.004],[shell,dark],6,soft=False)
joint('Crown',(0,0,.917),'Hover')
# Tapered face and continuous V-shaped luminous slit.
tube([(0,-.091,.809),(0,-.068,.92),(0,-.018,1.117),(0,.03,1.259)],
     [(.078,.085),(.213,.233),(.31,.28),(.175,.18)],dark,12)
for s in (-1,1):
    def mask(off,thick,m):
        tube([(0,-.348+off,.905),(.097*s,-.333+off,.961),(.188*s,-.281+off,1.029),(.239*s,-.214+off,1.084)],
             [thick*.6,thick,thick*.78,.002],m,6,axis=(0,1,0),soft=False)
    mask(0,.061,night)
    mask(-.051,.032,cyan)
    mask(-.075,.013,white)
    jewel((.258*s,.027,1.349),(.121*s,-.272,1.017),(.044*s,-.316,.988),
          (.32*s,-.079,1.144),(.214*s,-.239,1.172),(.15*s,-.082,1.161))
    for j in range(2):
        tube([(.114*s,.085,1.163-j*.092),(.178*s,.26,1.171-j*.105),(.242*s,.407,1.394-j*.262)],
             [.149,.125,.003],[shell,rim],6,soft=False)
jewel((0,.128,1.559),(-.236,-.126,1.242),(0,-.387,.962),(.236,-.126,1.242),
      (0,-.316,1.299),(0,.327,1.145),(shine,shell,rim,rim))
jewel((0,-.087,1.445),(-.054,-.288,1.296),(0,-.346,1.151),(.054,-.288,1.296),
      (0,-.334,1.293),(0,-.196,1.29),(shine,rim,shine,shine))
for s,suf in [(-1,'.R'),(1,'.L')]:
    joint('Fin'+suf,(.211*s,.02,1.102),'Crown')
    jewel((.516*s,.353,1.386),(.291*s,.026,1.303),(.203*s,-.072,1.087),
          (.418*s,.107,1.121),(.414*s,.009,1.237),(.329*s,.291,1.146))
    tube([(.305*s,-.039,1.148),(.413*s,-.007,1.218),(.49*s,.266,1.342)],
         [.003,.017,.002],cyan,5)
    joint('Arm'+suf,(.181*s,0,.807),'Hover')
    orb((.247*s,-.01,.794),(.104,.118,.128),shell)
    jewel((.259*s,-.078,.928),(.17*s,-.083,.798),(.247*s,-.139,.67),(.359*s,-.069,.778),
          (.265*s,-.159,.805),(.267*s,.087,.787))
    joint('Claw'+suf,(.308*s,-.04,.71),'Arm'+suf)
    orb((.361*s,-.139,.665),(.115,.131,.115),shell)
    for k in (-1,0,1):
        x=s*(.356+.084*k)
        tube([(x,-.167,.72),(x+.015*s*k,-.243,.671),(x+.023*s*k,-.269,.584),
              (x,-.244,.515+.018*abs(k))],[.048,.053,.035,.002],[shell,dark,night],6)
    tube([(.36*s,-.262,.739),(.36*s,-.291,.681),(.36*s,-.305,.635)],[.004,.016,.002],cyan,5)
part='Hover'
path=[(0,0,.61),(.041,.032,.517),(.107,.085,.425),(.114,.139,.337),
      (.051,.169,.261),(-.064,.152,.222),(-.115,.096,.173),(-.094,.032,.121),(-.034,.021,.092)]
bones=[]
for i,p in enumerate(path[:-1]):
    joint('Curl%d'%i,p,bones[-1] if i else 'Hover')
    bones.append(part)
tube(path,[.145,.158,.147,.122,.091,.065,.044,.023,.002],shell,10,
     bones=['Hover']+[{bones[i-1]:.5,bones[i]:.5} for i in range(1,len(bones))]+[bones[-1]])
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
obj.modifiers.new("Spirit", 'ARMATURE').object=rig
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
for name,length in [('Idle',48),('Walk',32),('Run',20),('Attack',29),('Hit',11),('Death',36)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        speed={'Walk':1,'Run':1.65}.get(name,0)
        recoil=curve(0,1,.65,.16,0) if name=='Hit' else 0
        sink=curve(0,0,.08,.51,.89,1) if name=='Death' else 0
        ready=curve(0,.43,1,1,.2,0,0,0,0) if name=='Attack' else 0
        strike=curve(0,0,0,.05,.79,1,.55,.13,0) if name=='Attack' else 0
        wave=sin(w)*(1-sink)
        pose('Hover',-12*speed+13*ready-17*strike+19*recoil+84*sink,4*wave,5*recoil,
             up=.044*wave+.095*ready-.032*strike-.522*sink,forward=.33*strike-.112*ready-.125*recoil)
        pose('Crown',6*speed-6*ready+7*strike-4*wave-17*sink,0,5*wave)
        for s,suf in [(-1,'.R'),(1,'.L')]:
            pose('Fin'+suf,0,s*(6*wave+14*ready-16*strike),s*(5*wave+7*speed))
            pose('Arm'+suf,16*speed+22*ready-54*strike-9*wave, s*(9*wave+36*ready-20*strike+15*sink))
            pose('Claw'+suf,-9*wave-17*strike+14*recoil,0,s*21*strike)
        for i,k in enumerate(bones):
            pose(k,2*sin(w-.52*i)+(.5 if i else 15)*speed-3*strike,5*sin(w-.51*i),2*wave)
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
bpy.data.libraries.write(str(art/'Aetherling.blend'),{scene},fake_user=True,compress=True)
