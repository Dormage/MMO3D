import bpy, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/_dragon_lair/vinish/shadow-dragon.glb')
scene=bpy.context.scene; body=bpy.data.objects['Shadow_Dragon_Body']; arm=bpy.data.objects['Armature']
for o in list(bpy.data.objects):
    if o.name=='Icosphere': bpy.data.objects.remove(o,do_unlink=True)
# Idle frame 0
ad=arm.animation_data or arm.animation_data_create(); act=bpy.data.actions['Idle']; ad.action=act
if hasattr(ad,'action_slot') and act.slots: ad.action_slot=act.slots[0]
scene.frame_set(0)
bpy.context.view_layer.update()
# setup render
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=48
scene.render.image_settings.file_format='PNG'; scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.2
w=bpy.data.worlds.new('W'); scene.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.03,.035,.05,1); w.node_tree.nodes['Background'].inputs[1].default_value=.5
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('K',(5,-8,7),(0,-.5,2.3),7000,(1,1,1),4); light('F',(-7,-3,3),(0,-.5,2.3),2500,(.7,.75,1),5); light('R',(0,6,4),(0,-.5,2.3),5000,(.65,.5,1),3.5)
gm=bpy.data.materials.new('Floor'); gm.use_nodes=True; bs=next(n for n in gm.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); bs.inputs['Base Color'].default_value=(.10,.11,.14,1); bs.inputs['Roughness'].default_value=.8
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,0)); bpy.context.object.data.materials.append(gm)
cam=bpy.data.objects.new('Cam',bpy.data.cameras.new('Cam')); scene.collection.objects.link(cam); scene.camera=cam
scene.render.resolution_x=1100; scene.render.resolution_y=900
head_loc=arm.matrix_world @ arm.pose.bones['Head'].head
print('HEAD',tuple(round(x,2) for x in head_loc))
views={
 '3q': ((8,-12,5),(0,0.3,2.4),45),
 'head': ((head_loc.x+3.2,head_loc.y-4.5,head_loc.z+1.4),(head_loc.x,head_loc.y-0.6,head_loc.z),70),
 'body': ((4,-6,3.5),(0,0.8,2.2),70),
}
def render(prefix):
    for name,(loc,target,lens) in views.items():
        cam.location=loc; cam.data.lens=lens; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/uv_{prefix}_{name}.png'; bpy.ops.render.render(write_still=True)
render('orig')
# scale uvs per material
me=body.data; uv=me.uv_layers.active.data
factors={'Scales':0.30,'Plates':0.25,'Horn_Black':0.30,'Membrane_Torn':0.7,'Eye_Violet':1.0}
for p in me.polygons:
    mname=me.materials[p.material_index].name
    f=factors.get(mname,1.0)
    if f!=1.0:
        for li in p.loop_indices:
            uv[li].uv = uv[li].uv * f
render('scaled')
