import bpy, os, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/_dragon_lair/vinish/shadow-dragon.glb')
scene=bpy.context.scene
body=bpy.data.objects['Shadow_Dragon_Body']; arm=bpy.data.objects['Armature']
# remove helper
for o in list(bpy.data.objects):
    if o.name=='Icosphere': bpy.data.objects.remove(o,do_unlink=True)
# only dragon body visible etc.
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get(); ev=body.evaluated_get(deps); me=ev.to_mesh(); coords=[ev.matrix_world@v.co for v in me.vertices]; ev.to_mesh_clear()
mn=Vector((min(c[i] for c in coords) for i in range(3))); mx=Vector((max(c[i] for c in coords) for i in range(3))); center=(mn+mx)/2
print('BODY BBOX',tuple(round(x,2) for x in mn),tuple(round(x,2) for x in mx),'center',tuple(round(x,2) for x in center))
# setup
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=16
scene.render.image_settings.file_format='PNG'; scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.3
w=bpy.data.worlds.new('W'); scene.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.035,.04,.055,1); w.node_tree.nodes['Background'].inputs[1].default_value=.6
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
D=14
light('K',(7,-10,8),(0,0,2),12000,(1,1,1),5); light('F',(-9,-4,4),(0,0,2),4000,(.65,.72,1),6); light('R',(0,9,5),(0,0,2),8000,(.7,.55,1),4)
# floor
gm=bpy.data.materials.new('Floor'); gm.use_nodes=True; bs=next(n for n in gm.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); bs.inputs['Base Color'].default_value=(.12,.13,.16,1); bs.inputs['Roughness'].default_value=.8
bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,mn.z)); bpy.context.object.data.materials.append(gm)
cam=bpy.data.objects.new('Cam',bpy.data.cameras.new('Cam')); scene.collection.objects.link(cam); scene.camera=cam
target=center; loc=target+Vector((9,-14,4))
cam.data.lens=45; cam.location=loc; cam.rotation_euler=(target-loc).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=900; scene.render.resolution_y=650; scene.render.resolution_percentage=100
# animation data
ad=arm.animation_data
print('ANIMDATA',ad.action.name if ad and ad.action else None)
for name,frames in [('Idle',[0,24,48,72,95]),('Walk',[0,12,24,36]),('Roar',[0,20,40,62]),('Attack',[0,16,32]),('Fly',[0,10,20,28])]:
    act=bpy.data.actions.get(name)
    ad=arm.animation_data or arm.animation_data_create(); ad.action=act
    if hasattr(ad,'action_slot') and hasattr(act,'slots') and act.slots: ad.action_slot=act.slots[0]
    for f in frames:
        scene.frame_set(int(round(f)))
        scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/shadow_anim_{name}_{f:03d}.png'
        bpy.ops.render.render(write_still=True)
        print('RENDERED',name,f)
