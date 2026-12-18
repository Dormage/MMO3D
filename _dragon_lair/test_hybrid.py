import bpy,bmesh
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/v1core.blend')
scene=bpy.context.scene
# clean: remove original v1 mesh, plane, cameras/lights? Keep only core
core=None
for o in list(bpy.data.objects):
    if o.type=='MESH' and o.name=='Black Dragon.001': core=o
    else:
        if o.type in {'MESH','CAMERA','LIGHT'}: bpy.data.objects.remove(o,do_unlink=True)
print('core',core.name, len(core.data.vertices))
# remove old head: delete verts y < -6.0
bm=bmesh.new(); bm.from_mesh(core.data)
delv=[v for v in bm.verts if v.co.y < -6.0]
bmesh.ops.delete(bm,geom=delv,context='VERTS')
# delete loose faces? not needed
bm.to_mesh(core.data); bm.free()
# append v2 objects
with bpy.data.libraries.load('/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c.blend') as (src,dst):
    dst.objects=['DragonBody_v2c','DragonJaw_v2c','DragonTeeth_v2c','DragonEyes_v2c','DragonHorns_v2c','WingArm.L','WingArm.R','WingMembrane.L','WingMembrane.R']
for o in dst.objects:
    scene.collection.objects.link(o)
v2body=None
for o in dst.objects:
    if o.name=='DragonBody_v2c': v2body=o
# cut v2 body head (keep y<-5.55)
bm=bmesh.new(); bm.from_mesh(v2body.data)
delv=[v for v in bm.verts if v.co.y > -5.55]
bmesh.ops.delete(bm,geom=delv,context='VERTS')
bm.to_mesh(v2body.data); bm.free()
print('v2 head bbox remaining')
# join core + v2head
bpy.ops.object.select_all(action='DESELECT')
core.select_set(True); v2body.select_set(True)
bpy.context.view_layer.objects.active=core
bpy.ops.object.join()
core.name='HybridBody'
# remesh
bpy.context.view_layer.objects.active=core
mod=core.modifiers.new('Remesh','REMESH'); mod.mode='VOXEL'; mod.voxel_size=.035; mod.use_smooth_shade=True
bpy.ops.object.modifier_apply(modifier=mod.name)
sm=core.modifiers.new('Smooth','SMOOTH'); sm.factor=.5; sm.iterations=10
bpy.ops.object.modifier_apply(modifier=sm.name)
print('hybrid tris',sum(len(p.vertices)-2 for p in core.data.polygons),'verts',len(core.data.vertices))
# grey material and hide v2 wings etc temporarily
m=bpy.data.materials.get('CompareGrey') or bpy.data.materials.new('CompareGrey'); m.use_nodes=True
b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.23,.24,.28,1); b.inputs['Roughness'].default_value=.52
core.data.materials.clear(); core.data.materials.append(m)
for p in core.data.polygons: p.use_smooth=True
# hide v2 wings and other details for form test? keep jaw/teeth/eyes/horns to see head
for nm in ('WingArm.L','WingArm.R','WingMembrane.L','WingMembrane.R'):
    oo=bpy.data.objects.get(nm)
    if oo is not None: oo.hide_render=True
# assign grey to all visible details
for o in bpy.data.objects:
    if o.type=='MESH' and o!=core:
        o.data.materials.clear(); o.data.materials.append(m)
        for p in o.data.polygons: p.use_smooth=True
# render setup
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
render('hybrid_3q',(21,-34,13),(0,1,5.0),42)
render('hybrid_side',(43,2,8),(0,2,5.0),48)
render('hybrid_head',(10,-22,11),(0,-7.0,8.2),75)
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/test_hybrid.blend')
