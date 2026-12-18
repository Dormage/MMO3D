import bpy, os
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend')
old=bpy.context.scene
# new clean scene for render settings
scene=bpy.data.scenes.new('ReviewRender')
for o in old.collection.all_objects:
    try: scene.collection.objects.link(o)
    except Exception as e: print('LINKERR',o.name,e)
bpy.context.window.scene=scene
print('NEWSCENE fmt',scene.render.image_settings.file_format)
for a in bpy.data.objects:
    if a.type=='ARMATURE': a.data.pose_position='REST'
body=bpy.data.objects.get('GEO-dragonA_body')
for m in body.modifiers:
    if m.type=='MULTIRES': m.levels=2; m.render_levels=2
adult={'GEO-dragonA_body','GEO-dragonA_teeth_bm','GEO-dragonA_teeth_tp','GEO-d_a_eyes','GEO-d_a_cornea'}
for o in bpy.data.objects:
    if o.type=='MESH': o.hide_render = o.name not in adult
print('ADULT NAMES',[o.name for o in bpy.data.objects if o.type=='MESH' and not o.hide_render])
# grey
m=bpy.data.materials.get('CompareGrey') or bpy.data.materials.new('CompareGrey'); m.use_nodes=True
b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.20,.21,.25,1); b.inputs['Roughness'].default_value=.55
for name in adult:
    o=bpy.data.objects.get(name)
    if o:
        o.data.materials.clear(); o.data.materials.append(m)
        for p in o.data.polygons: p.use_smooth=True
# evaluate bbox
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get(); ev=body.evaluated_get(deps); evme=ev.to_mesh()
coords=[ev.matrix_world@v.co for v in evme.vertices]
print('EVAL VERTS',len(evme.vertices),'BBOX',tuple(round(min(c[i] for c in coords),2) for i in range(3)),tuple(round(max(c[i] for c in coords),2) for i in range(3)))
zmin=min(c.z for c in coords); center=Vector(((min(c.x for c in coords)+max(c.x for c in coords))/2,(min(c.y for c in coords)+max(c.y for c in coords))/2,(min(c.z for c in coords)+max(c.z for c in coords))/2))
ev.to_mesh_clear()
# render setup
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=32
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGBA'
scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.4
scene.world=bpy.data.worlds.new('ReviewWorld'); scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.045,.06,1); scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('Key',(10,-14,center.z+9),(center.x,center.y,center.z+1),18000,(1,1,1),7)
light('Fill',(-12,-8,center.z+2),(center.x,center.y,center.z),6000,(.7,.75,1),8)
light('Rim',(2,14,center.z+6),(center.x,center.y,center.z),12000,(.7,.6,1),6)
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,zmin)); p=bpy.context.object; p.data.materials.append(m)
cam=bpy.data.objects.new('ReviewCam',bpy.data.cameras.new('ReviewCam')); scene.collection.objects.link(cam); scene.camera=cam
def render(name,loc,target,lens):
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'; bpy.ops.render.render(write_still=True)
render('sintel_adult2_3q',center+Vector((17,-21,2.5)),center+Vector((0,0,1.0)),42)
render('sintel_adult2_side',center+Vector((26,0,1.0)),center,50)
render('sintel_adult2_front',center+Vector((0,-27,1.0)),center,48)
render('sintel_adult2_back',center+Vector((0,27,1.0)),center,48)
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_adult_review.blend')
print('SAVED')
