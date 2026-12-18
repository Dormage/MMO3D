import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
path='/home/dormage/code/MMO3D2/_asset_audit/tree/Character_OresDragon_/Assets/Character OresDragon/meshes/OresDragonLow2.fbx'
bpy.ops.import_scene.fbx(filepath=path)
scene=bpy.context.scene
meshes=[o for o in bpy.data.objects if o.type=='MESH' and len(o.data.vertices)>1000]
print('MESHES',[(o.name,len(o.data.vertices),tuple(round(x,2) for x in o.dimensions)) for o in meshes])
# grey all meshes; remove armature modifier/parent but keep rest pose
m=bpy.data.materials.get('CompareGrey') or bpy.data.materials.new('CompareGrey'); m.use_nodes=True
b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.23,.24,.28,1); b.inputs['Roughness'].default_value=.52
for o in meshes:
    # apply modifiers? leave armature? set pose rest? simplest remove armature mod and parent
    o.modifiers.clear(); o.parent=None
    o.data.materials.clear(); o.data.materials.append(m)
    o.hide_render=False
    # drop small attachment meshes? hide <1000
for o in bpy.data.objects:
    if o.type=='MESH' and o not in meshes: o.hide_render=True
# set scene
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=32
scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.7
world=bpy.data.worlds.new('W'); world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.045,.06,1); world.node_tree.nodes['Background'].inputs[1].default_value=.6; scene.world=world
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.get(name) or bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.get(name)
    if o is None: o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.data=d; o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('K',(18,-28,25),(0,0,0.5),1600,(1,1,1),2); light('F',(-20,-15,12),(0,0,0.5),600,(.7,.75,1),2); light('R',(4,22,17),(0,0,0.5),1500,(.7,.6,1),2)
# model appears ~2 units; target origin
bpy.ops.mesh.primitive_plane_add(size=20,location=(0,0,0)); p=bpy.context.object; p.data.materials.append(m)
cam=bpy.data.objects.get('Cam') or bpy.data.objects.new('Cam',bpy.data.cameras.new('Cam')); scene.camera=cam
def render(name,loc,target,lens):
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'; bpy.ops.render.render(write_still=True)
render('ores_grey_3q',(2,-3,1.6),(0,0,0.5),42)
render('ores_grey_side',(4.2,0,1.2),(0,0,0.5),48)
render('ores_grey_front',(0,-4.2,1.2),(0,0,0.5),45)
# save
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/ores_grey.blend')
