import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c.blend')
scene=bpy.context.scene
ob=bpy.data.objects['DragonBody_v2c']; me=ob.data
print('smooth polys', sum(1 for p in me.polygons if p.use_smooth), '/', len(me.polygons))
print('attributes', [(a.name,a.data_type,a.domain) for a in me.attributes])
print('normals domain', me.normals_domain)
print('has custom normals', getattr(me,'has_custom_normals',None))
# render current as reference
cam=bpy.data.objects.get('ProtoCam'); scene.camera=cam
scene.render.filepath='/home/dormage/code/MMO3D2/_dragon_lair/diag_current.png'; bpy.ops.render.render(write_still=True)
# now with cavity off, shadows off
sh=scene.display.shading
sh.show_cavity=False; sh.show_shadows=False
scene.render.filepath='/home/dormage/code/MMO3D2/_dragon_lair/diag_nocavity.png'; bpy.ops.render.render(write_still=True)
# set all smooth again explicitly and use flat light
sh.light='FLAT'
scene.render.filepath='/home/dormage/code/MMO3D2/_dragon_lair/diag_flat.png'; bpy.ops.render.render(write_still=True)
