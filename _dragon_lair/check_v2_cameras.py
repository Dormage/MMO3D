import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
s=bpy.context.scene
print('SCENE CAM',s.camera.name if s.camera else None,'render',s.render.resolution_x,s.render.resolution_y,'samples',s.eevee.taa_render_samples,'view',s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure)
for n in ['BD2_Review_Camera','BD2_Review_Head_Camera']:
    c=bpy.data.objects[n]
    print('CAM',n,'loc',tuple(round(x,2) for x in c.location),'lens',c.data.lens,'rot',tuple(round(x,2) for x in c.rotation_euler),'parent',c.parent.name if c.parent else None,'scale',tuple(c.scale))
arm=bpy.data.objects['Black Dragon v2 Rig']; print('ARM scale',tuple(arm.scale),'loc',tuple(arm.location))
mesh=bpy.data.objects['Black Dragon v2']
print('MESH dims',tuple(round(x,2) for x in mesh.dimensions),'scale',tuple(mesh.scale))
for o in bpy.data.objects:
    if o.type=='LIGHT': print('LIGHT',o.name,'energy',round(o.data.energy),'loc',tuple(round(x,1) for x in o.location),'color',tuple(round(x,2) for x in o.data.color),'size',round(o.data.size,1),'shadow',o.data.use_shadow)
print('COLLS',[c.name for c in s.collection.children])
print('ACTIONS',[a.name for a in bpy.data.actions])
