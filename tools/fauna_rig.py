"""Shared faceted mesh, skinning, action and glTF writer for Blender. One rig per process."""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler, Matrix
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])

def setup(species,colors,folder,fill=0):
    global key,art,out,scene,link,ink,dark,stone,edge,ivory,light
    key=species
    art=root/'art'/folder
    art.mkdir(exist_ok=True)
    (art/'.gdignore').touch()
    out=root/'assets/models/monsters'/(key+'.glb')
    scene=bpy.data.scenes.new(key)
    bpy.context.window.scene=scene
    scene.render.fps=30
    link=scene.collection.objects.link
    deep,mid,trim,fire=colors
    ink=mat('Obsidian','10162c')
    dark=mat('Basalt',deep,glow=fill)
    stone=mat('Glaze',mid,.22,glow=fill)
    edge=mat('Inlay',trim,.35,glow=fill)
    ivory=mat('Moonstone','fff0cd')
    light=mat('Soul',fire,glow=1.65)
    return ink,dark,stone,edge,ivory,light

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

def oval(p,r,c,n=8):
    x,y,z=p
    u,v,h=r
    tube([(x,y,z+h*k) for k in (-1,-.55,.18,.72,1)],
         [(u*k,v*k) for k in (.16,.84,1,.72,.14)],c,n)

def spike(p,q,w,c,facets=5):
    a,b=V(p),V(q)
    tube([a,a.lerp(b,.35),b],[w*.67,w,.003],c,facets)

def jewel(p,w,h,c=None):
    if c is None: c=light
    x,y,z=p
    tube([(x,y,z-h),(x,y,z),(x,y,z+h)],[.003,w,.003],c,5)

def eye(p,w):
    x,y,z=p
    oval(p,(w,w*.74,w),ink)
    oval((x,y-w*.39,z),(w*.81,w*.63,w*.74),light)
    oval((x,y-w*.95,z),(w*.19,w*.1,w*.5),ink,5)

def feather(p,q,w,c):
    a,b=V(p),V(q)
    tube([a,a.lerp(b,.38),a.lerp(b,.77),b],[(w*.4,.04),(w,.085),(w*.65,.05),(.005,.005)],c,5,(0,1,0))


def export(animate, extra_clips=(), *, clip_lengths=None, export_tangents=False, flow=None, paint=None):
    """`flow(index, point)` adds a second UV layer: how far along the body each vertex is, 0..1."""
    global rig,frame,t,act,clip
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
    if flow:
        second=mesh.uv_layers.new(name='Flow')
        for loop in mesh.loops:
            second.data[loop.index].uv=(flow(loop.vertex_index,mesh.vertices[loop.vertex_index].co),0)
        mesh.uv_layers.active_index=0
    if paint:
        paint(mesh)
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
    for name,length in [('Idle',96),('Walk',40),('Run',26),('Attack',36),('Hit',14),('Death',54),*extra_clips]:
        if clip_lengths:
            length=clip_lengths.get(name,length)
        act=bpy.data.actions.new(name)
        clip=name
        rig.animation_data.action=act
        for frame in range(length+1):
            t=frame/length
            w=t*tau
            wave=sin(w)
            pace={'Walk':1,'Run':1.53}.get(name,0)
            fall=curve(0,.14,.67,1) if name=='Death' else 0
            hurt=curve(0,1,.43,0) if name=='Hit' else 0
            ready=curve(0,.6,1,.92,.3,0,0,0,0) if name=='Attack' or name=='Nova' else 0
            hit=curve(0,0,0,0,.52,1,.55,.12,0) if name=='Attack' or name=='Nova' else 0
            bob=.034*wave+.069*pace*sin(2*w)
            animate(pose,w,wave,pace,fall,hurt,ready,hit,bob)
        track=rig.animation_data.nla_tracks.new()
        track.name=name
        track.strips.new(name,0,act)
        track.mute=name!='Idle'
        act.use_fake_user=True
        rig.animation_data.action=None
    scene.frame_start=0
    scene.frame_end=clip_lengths.get('Idle',96) if clip_lengths else 96
    scene.frame_set(0)
    tangent_options = {'export_tangents': True} if export_tangents else {}
    if paint:
        tangent_options["export_vertex_color"] = "ACTIVE"
    bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
        export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
        export_frame_range=False,export_optimize_animation_size=True,**tangent_options)
    mesh.calc_loop_triangles()
    result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
    bpy.data.libraries.write(str(art/(key+'.blend')),{scene},fake_user=True,compress=True)
    return result


def pose(name,x=0,y=0,z=0,up=0,forward=0):
    b=rig.pose.bones[name]
    b.rotation_mode='XYZ'
    b.rotation_euler=tuple(map(radians,(x,z,-y)))
    b.location=(0,up,forward)
    for field in ['rotation_euler','location']: b.keyframe_insert(field,frame=frame)
def curve(*samples):
    return float(np.interp(t,np.linspace(0,1,len(samples)),samples))

def windup_clock(hold,power):
    """Undo creature_motion.gd's [hold, power] remap so a clip can be keyed on the 0..1 windup."""
    p=np.linspace(0,1,801)
    x=np.clip(p/hold,0,1)
    phase=.52*x*x*(3-2*x)+.48*np.clip((p-hold)/(1-hold),0,1)**power
    return lambda f: float(np.interp(f,phase,p))

def _frame(a,b):
    a=a.normalized(); c=a.cross(b).normalized()
    return Matrix((a,c,a.cross(c))).transposed()

def turn(name,rotation,parent=None):
    """Key an armature-space rotation, relative to an already turned parent."""
    b=rig.pose.bones[name]
    rest=b.bone.matrix_local.to_3x3()
    b.rotation_mode='QUATERNION'
    q=(rest.inverted()@((parent.inverted() if parent else Matrix.Identity(3))@rotation)@rest).to_quaternion()
    if frame and q.dot(b.rotation_quaternion)<0: q.negate()
    b.rotation_quaternion=q
    b.keyframe_insert('rotation_quaternion',frame=frame)

def limb(upper,lower,end,target,pole):
    """Two-bone IK. `end` rests at the tip of `lower`; the middle joint bends towards `pole`."""
    a,b,c=joints[upper][0],joints[lower][0],V(end)
    d=V(target)-a
    u,v=(b-a).length,(c-b).length
    l=min(max(d.length,abs(u-v)+.02),(u+v)*.998); d.normalize()
    along=(u*u+l*l-v*v)/(2*l)
    side=V(pole); side=(side-d*side.dot(d)).normalized()
    e=a+d*along+side*max(0,u*u-along*along)**.5
    h=a+d*l
    n,m=(c-a).cross(b-a),(h-a).cross(e-a)
    first=_frame(e-a,m)@_frame(b-a,n).transposed()
    turn(upper,first)
    turn(lower,_frame(h-e,m)@_frame(c-b,n).transposed(),first)
