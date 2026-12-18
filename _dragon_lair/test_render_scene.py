import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend')
sc=bpy.context.scene
print('OLD',sc.render.image_settings.file_format, 'movie',sc.render.is_movie_format)
for v in ['JPEG','PNG','OPEN_EXR','FFMPEG']:
    try:
        sc.render.image_settings.file_format=v; print('SET OLD',v,'OK ->',sc.render.image_settings.file_format)
        break
    except Exception as e: print('SET OLD',v,'ERR',e)
new=bpy.data.scenes.new('RenderTmp')
print('NEW',new.render.image_settings.file_format,'movie',new.render.is_movie_format)
try:
    new.render.image_settings.file_format='PNG'; print('SET NEW PNG OK',new.render.image_settings.file_format)
except Exception as e: print('SET NEW PNG ERR',e)
print('window',bpy.context.window)
# compare relevant render props
for attr in dir(sc.render):
    if 'format' in attr.lower() or 'movie' in attr.lower(): print('RPROP',attr)
