import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/v2/BlackDragon_v2.blend')
for im in bpy.data.images:
    print('IMG',im.name,'path',im.filepath,'abs',bpy.path.abspath(im.filepath),'packed',bool(im.packed_file),'size',tuple(im.size))
