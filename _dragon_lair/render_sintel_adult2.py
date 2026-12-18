import bpy, os
from mathutils import Vector
path='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend'
bpy.ops.wm.open_mainfile(filepath=path)
print('IMAGES ALL:')
for i in bpy.data.images: print('IMG',i.name,'path',i.filepath)
scene=bpy.context.scene
# Pose rest
for a in bpy.data.objects:
    if a.type=='ARMATURE': a.data.pose_position='REST'
# Set multires lower for fast form rendering
body=bpy.data.objects.get('GEO-dragonA_body')
for m in body.modifiers:
    if m.type=='MULTIRES':
        m.levels=2; m.render_levels=2
# hide non-adult meshes
adult={'GEO-dragonA_body','GEO-dragonA_teeth_bm','GEO-dragonA_teeth_tp','GEO-d_a_eyes','GEO-d_a_cornea'}
for o in bpy.data.objects:
    if o.type=='MESH': o.hide_render = o.name not in adult
# grey
m=bpy.data.materials.get('CompareGrey') or bpy.data.materials.new('CompareGrey'); m.use_nodes=True
b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.20,.21,.25,1); b.inputs['Roughness'].default_value=.55
for name in adult:
    o=bpy.data.objects.get(name)
    if o:
        o.data.materials.clear(); o.data.materials.append(m)
        for p in o.data.polygons: p.use_smooth=True
# render setup
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=32
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGBA'
scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.4
world=bpy.data.worlds.new('W'); world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.045,.06,1); world.node_tree.nodes['Background'].inputs[1].default_value=.6; scene.world=world
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.get(name) or bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.get(name)
    if o is None: o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.data=d; o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
# floor z=-8.02
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-8.02)); p=bpy.context.object; p.data.materials.append(m)
# lights
light('K',(10,-14,8),(0,2.8,-2.0),16000,(1,1,1),7); light('F',(-12,-8,0),(0,2.8,-2.0),6000,(.7,.75,1),8); light('R',(2,14,4),(0,2.8,-2.0),12000,(.7,.6,1),6)
cam=bpy.data.objects.get('RenderCam') or bpy.data.objects.new('RenderCam',bpy.data.cameras.new('RenderCam')); scene.camera=cam
def render(name,loc,target,lens):
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'; bpy.ops.render.render(write_still=True)
render('sintel_adult_3q',(17,-23,0),(0,2.8,-2.7),42)
render('sintel_adult_side',(28,2.8,-1.0),(0,2.8,-2.7),48)
render('sintel_adult_front',(0,-27,-1.0),(0,2.8,-2.7),45)
render('sintel_adult_head',(6,-9,3),(0,0,1.0),75)
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_adult_grey.blend')
