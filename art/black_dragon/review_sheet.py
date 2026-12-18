"""Render low-cost Workbench pose-review frames for every Black Dragon clip.

    blender -b --factory-startup -P art/black_dragon/review_sheet.py
Writes art/black_dragon/review/<clip>_<frame>.jpg
"""
import bpy
from pathlib import Path
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
outdir = root / 'art/black_dragon/review'
outdir.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(root / 'art/black_dragon/BlackDragon.blend'))
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.render.resolution_x = 640
scene.render.resolution_y = 420
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 90
sh = scene.display.shading
sh.light = 'STUDIO'
sh.color_type = 'MATERIAL'
sh.show_shadows = True
sh.show_cavity = True
sh.cavity_type = 'BOTH'
sh.background_type = 'VIEWPORT'
sh.background_color = (0.020, 0.017, 0.035)

bpy.ops.mesh.primitive_plane_add(size=140, location=(0, 0, 0))
floor = bpy.context.object
floor.name = 'Review floor'
fm = bpy.data.materials.new('Review floor')
fm.diffuse_color = (0.03, 0.025, 0.05, 1)
floor.data.materials.append(fm)

camd = bpy.data.cameras.new('Review camera')
cam = bpy.data.objects.new('Review camera', camd)
scene.collection.objects.link(cam)
scene.camera = cam
views = {
    'hero': ((15, -34, 13), (0, 1.0, 5.2), 40),
    'side': ((42, 2, 8), (0, 2.2, 5.2), 46),
    'front': ((0, -40, 9), (0, 0, 5.4), 42),
    'three_quarter': ((-20, -28, 14), (0, 1, 5.2), 40),
}

clips = {
    'Idle': ('side', [0, 30, 60, 90]),
    'Walk': ('side', [0, 10, 20, 30, 40, 50]),
    'Fly': ('hero', [0, 8, 16, 24, 32, 40]),
    'Attack': ('hero', [0, 8, 16, 24, 32, 40, 48, 56]),
    'Breath': ('hero', [0, 15, 25, 35, 45, 60, 75, 85]),
    'Roar': ('hero', [0, 8, 16, 24, 40, 56, 68]),
    'Hit': ('hero', [0, 3, 6, 10, 14]),
    'Death': ('side', [0, 10, 20, 30, 45, 60, 80, 100, 120]),
}

rig = bpy.data.objects['Black Dragon Rig']
rig.animation_data.use_nla = False
for track in rig.animation_data.nla_tracks:
    track.mute = True

for clip, (view, frames) in clips.items():
    loc, target, lens = views[view]
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    camd.lens = lens
    act = bpy.data.actions[clip]
    rig.animation_data.action = act
    try:
        rig.animation_data.action_slot = act.slots[0]
    except Exception:
        pass
    for frame in frames:
        scene.frame_set(frame)
        scene.render.filepath = str(outdir / ('%s_%03d.jpg' % (clip, frame)))
        bpy.ops.render.render(write_still=True)
    print('@@SHEET', clip, view, frames)
print('@@DONE')
