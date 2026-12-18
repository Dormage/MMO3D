import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
arm=bpy.data.objects['Black Dragon v2 Rig']; root=arm.data.bones['Root']
print('ROOT_HEAD_LOCAL',tuple(round(x,4) for x in root.head_local),'WORLD',tuple(round(x,4) for x in (arm.matrix_world@root.head_local)),'parent',root.parent)
print('ARM_MATRIX_SCALE',tuple(arm.matrix_world.to_scale()))
