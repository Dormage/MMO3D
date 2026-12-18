import bpy
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend')
sc=bpy.context.scene
print('ENGINE',sc.render.engine,'format',sc.render.image_settings.file_format,'is_movie',sc.render.is_movie_format)
try:
    items=sc.render.image_settings.bl_rna.properties['file_format'].enum_items
    print('ENUM',[(e.identifier,e.name) for e in items])
except Exception as e: print('enum err',e)
print('use_sequencer',sc.render.use_sequencer,'use_compositing',sc.render.use_compositing)
print('scene names',[s.name for s in bpy.data.scenes])
for s in bpy.data.scenes:
    print('SC',s.name,'engine',s.render.engine,'fmt',s.render.image_settings.file_format,'movie',s.render.is_movie_format)
