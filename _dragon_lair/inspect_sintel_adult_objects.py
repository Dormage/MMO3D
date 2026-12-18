import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend')
for o in bpy.data.objects:
    if o.type=='MESH' and (('dragon' in o.name.lower()) or o.name.startswith('GEO-d') or o.name.startswith('GEO-e')):
        print('MESH',o.name,'verts',len(o.data.vertices),'polys',len(o.data.polygons),'hide',o.hide_get(),o.hide_render,'dims',tuple(round(x,2) for x in o.dimensions),'mods',[(m.name,m.type) for m in o.modifiers],'mats',[m.name if m else None for m in o.data.materials])
for a in bpy.data.objects:
    if a.type=='ARMATURE':
        print('ARM',a.name,'bones',len(a.data.bones),'pose',a.data.pose_position)
print('SCENE FRAME',bpy.context.scene.frame_current,'range',bpy.context.scene.frame_start,bpy.context.scene.frame_end)
body=bpy.data.objects.get('GEO-dragonA_body')
if body:
    for m in body.modifiers:
        if m.type=='MULTIRES':
            print('MULTIRES levels',m.levels,'render',m.render_levels,'total',m.total_levels,'sculpt',m.sculpt_levels)
        if m.type=='ARMATURE': print('ARMMOD',m.name,m.object.name if m.object else None)
print('ACTIONS',[(a.name,len(a.fcurves) if hasattr(a,'fcurves') else '?') for a in bpy.data.actions][:10])
