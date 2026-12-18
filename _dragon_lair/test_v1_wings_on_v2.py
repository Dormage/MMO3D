import bpy,bmesh
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c.blend')
scene=bpy.context.scene
# append v1 dragon
with bpy.data.libraries.load('/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend') as (src,dst):
    dst.objects=['Black Dragon']
v1=dst.objects[0]; scene.collection.objects.link(v1)
v1.location=(0,0,0)
# remove armature modifier from v1
v1.modifiers.clear(); v1.parent=None
# extract wing islands by material and bbox using bmesh
bm=bmesh.new(); bm.from_mesh(v1.data)
# find islands
seen=set(); keep_faces=set()
for f in bm.faces:
    if f.index in seen: continue
    stack=[f]; seen.add(f.index); faces=[]
    while stack:
        g=stack.pop(); faces.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen: seen.add(h.index); stack.append(h)
    mats=set(v1.data.materials[ff.material_index].name for ff in faces)
    xs=[v.co.x for ff in faces for v in ff.verts]; ys=[v.co.y for ff in faces for v in ff.verts]; zs=[v.co.z for ff in faces for v in ff.verts]
    minabsx=min(abs(min(xs)),abs(max(xs))) if not (min(xs)<0<max(xs)) else 0.0
    iswing = ('Wing membrane' in mats) or ('Wing bone' in mats) or ((mats & {'Ridge plate','Violet edge','Spirit tip'}) and (min(abs(min(xs)),abs(max(xs)))>4.5 if not (min(xs)<0<max(xs)) else False))
    if iswing:
        keep_faces.update(ff.index for ff in faces)
print('wing faces',len(keep_faces))
# delete other faces
bm.faces.ensure_lookup_table()
dele=[f for f in bm.faces if f.index not in keep_faces]
bmesh.ops.delete(bm,geom=dele,context='FACES')
# delete loose
loose=[v for v in bm.verts if not v.link_faces]
if loose: bmesh.ops.delete(bm,geom=loose,context='VERTS')
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
bm.to_mesh(v1.data); bm.free()
# hide v2 wings
for n in ['WingArm.L','WingArm.R','WingMembrane.L','WingMembrane.R']:
    ob=bpy.data.objects.get(n)
    if ob: ob.hide_render=True
# material grey for v1 wings
m=bpy.data.materials.new('Grey'); m.use_nodes=True
bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); bs.inputs['Base Color'].default_value=(.18,.19,.22,1); bs.inputs['Roughness'].default_value=.55
v1.data.materials.clear(); v1.data.materials.append(m)
for p in v1.data.polygons: p.use_smooth=True
# setup render: use existing ProtoCam and lights? proto_v2c.blend probably has none. Add lights.
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=32
scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.7
world=bpy.data.worlds.new('W'); world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.045,.06,1); world.node_tree.nodes['Background'].inputs[1].default_value=.6; scene.world=world
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.get(name) or bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.get(name)
    if o is None: o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.data=d; o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('K',(18,-28,25),(0,1,5.5),16000,(1,1,1),12); light('F',(-20,-15,12),(0,1,4.5),6000,(.7,.75,1),14); light('R',(4,22,17),(0,2,5.5),15000,(.7,.6,1),10)
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,0)); p=bpy.context.object; p.data.materials.append(m)
cam=bpy.data.objects.get('ProtoCam') or bpy.data.objects.new('ProtoCam',bpy.data.cameras.new('ProtoCam')); scene.camera=cam
def render(name,loc,target,lens):
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'; bpy.ops.render.render(write_still=True)
render('v2_v1wings_3q',(21,-34,13),(0,1,5.0),42)
render('v2_v1wings_side',(43,2,8),(0,2,5.0),48)
render('v2_v1wings_front',(0,-41,10),(0,-.5,5.2),45)
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/v2_v1wings.blend')
