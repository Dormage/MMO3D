from pathlib import Path
import bpy
root=Path(__file__).parent
for filename in ['arena.py','veteran.py']:
    path=root/filename
    exec(compile(path.read_text(),str(path),'exec'),{'__file__':str(path),'GAME_EXPORT':True})
    if filename=='arena.py':
        for o in bpy.context.scene.objects:o.select_set(o.type=='MESH')
        bpy.ops.export_scene.gltf(filepath=str(root.parents[1]/'assets/worlds/eclipse_court.glb'),use_active_scene=True,use_selection=True,export_animations=False,export_apply=True)
