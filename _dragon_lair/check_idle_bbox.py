import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/source/shadow-dragon.glb')
for o in bpy.data.objects:
    if o.type=='MESH' and o.name!='Shadow_Dragon_Body': bpy.data.objects.remove(o,do_unlink=True)
arm=bpy.data.objects['Armature']; mesh=bpy.data.objects['Shadow_Dragon_Body']
bpy.context.scene.frame_set(0)
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
ev=mesh.evaluated_get(deps); me=ev.to_mesh()
pts=[ev.matrix_world@v.co for v in me.vertices]
mn=Vector((min(p[i] for p in pts) for i in range(3))); mx=Vector((max(p[i] for p in pts) for i in range(3)))
print('IDLE0 BBOX',tuple(round(x,3) for x in mn),tuple(round(x,3) for x in mx),'size',tuple(round(x,3) for x in (mx-mn)))
ev.to_mesh_clear()
# bbox at frames 0,24,48,72,96
for f in [0,24,48,72,96]:
    bpy.context.scene.frame_set(f); bpy.context.view_layer.update(); deps=bpy.context.evaluated_depsgraph_get(); ev=mesh.evaluated_get(deps); me=ev.to_mesh(); pts=[ev.matrix_world@v.co for v in me.vertices]; print('F',f,'minz',round(min(p.z for p in pts),3),'maxz',round(max(p.z for p in pts),3)); ev.to_mesh_clear()
