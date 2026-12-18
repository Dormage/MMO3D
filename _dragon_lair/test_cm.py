import bpy
s=bpy.context.scene
for vt in ['Khronos PBR Neutral','AgX','Filmic','Standard']:
    try:
        s.view_settings.view_transform=vt
        print('SET OK',vt,'look',s.view_settings.look)
    except Exception as e:
        print('SET ERR',vt,type(e).__name__,e)
for look in ['None','AgX - Medium High Contrast','AgX - High Contrast']:
    try:
        s.view_settings.look=look
        print('LOOK OK',look)
    except Exception as e:
        print('LOOK ERR',look,type(e).__name__,e)
