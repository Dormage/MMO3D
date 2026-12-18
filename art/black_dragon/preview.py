"""Render review sheets for the Black Dragon without touching its source .blend.

    blender -b --factory-startup -P art/black_dragon/preview.py -- \
        --out art/black_dragon/preview.png --view hero --action Idle --frame 30

Options after --:
  --out PATH       output image (default art/black_dragon/preview.png)
  --view NAME      hero | front | side | back | top | three_quarter (default hero)
  --action NAME    any action in the .blend (default Idle)
  --frame N        action frame (default 30)
  --res WxH        default 1280x800
  --samples N      EEVEE samples (default 24)
  --engine NAME    eevee | workbench (default eevee)
  --no-ground      do not add the studio floor
"""
import bpy, sys, math
from pathlib import Path
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def opt(name, default=None):
    if name in argv:
        i = argv.index(name)
        return argv[i + 1] if i + 1 < len(argv) else default
    return default


out = Path(opt('--out', str(root / 'art/black_dragon/preview.png')))
view = opt('--view', 'hero')
action_name = opt('--action', 'Idle')
frame = int(opt('--frame', 30))
res = opt('--res', '1280x800').split('x')
res_x, res_y = int(res[0]), int(res[1])
samples = int(opt('--samples', 24))
engine = opt('--engine', 'eevee')
ground = '--no-ground' not in argv

bpy.ops.wm.open_mainfile(filepath=str(root / 'art/black_dragon/BlackDragon.blend'))
scene = bpy.context.scene
scene.render.resolution_x = res_x
scene.render.resolution_y = res_y
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = str(out)
scene.render.film_transparent = False

# NLA -> explicit action so a single clip can be reviewed.
rig = bpy.data.objects.get('Black Dragon Rig')
if rig and rig.animation_data:
    rig.animation_data.use_nla = False
    for track in rig.animation_data.nla_tracks:
        track.mute = True
    act = bpy.data.actions.get(action_name)
    if act:
        rig.animation_data.action = act
        try:
            rig.animation_data.action_slot = act.slots[0]
        except Exception:
            pass
    else:
        print('@@WARN no action', action_name)
    scene.frame_set(frame)

# World: a cold obsidian void.
world = bpy.data.worlds.new('Obsidian studio')
world.use_nodes = True
bg = world.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (0.010, 0.008, 0.020, 1)
    bg.inputs[1].default_value = 0.8
scene.world = world


def add_light(name, pos, target, energy, color, size=8.0, shape='DISK'):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = energy
    d.color = color
    d.shape = shape
    d.size = size
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    return o


add_light('Key', (13, -22, 24), (0, -1, 5.2), 9000, (0.82, 0.78, 1.0), 11)
add_light('Top', (-2, 2, 32), (0, 1, 4.6), 4200, (0.52, 0.55, 1.0), 14)
add_light('Rim violet', (-17, 16, 19), (0, 2, 5.5), 9000, (0.55, 0.28, 1.0), 6)
add_light('Rim blue', (17, 13, 12), (0, 2, 4.5), 4200, (0.25, 0.35, 1.0), 6)
add_light('Front fill', (2, -24, 7), (0, -2, 4.5), 2200, (0.30, 0.32, 0.62), 14)
add_light('Bounce', (0, -12, 1.5), (0, 0, 4.0), 700, (0.30, 0.22, 0.55), 10)

if ground:
    bpy.ops.mesh.primitive_plane_add(size=180, location=(0, 0, 0))
    plane = bpy.context.object
    plane.name = 'Preview floor'
    gm = bpy.data.materials.new('Preview floor')
    gm.use_nodes = True
    p = next(n for n in gm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (0.016, 0.013, 0.024, 1)
    p.inputs['Roughness'].default_value = 0.32
    p.inputs['Metallic'].default_value = 0.35
    plane.data.materials.append(gm)

# Camera.
camd = bpy.data.cameras.new('Review camera')
cam = bpy.data.objects.new('Review camera', camd)
scene.collection.objects.link(cam)
scene.camera = cam
views = {
    'hero': ((15, -34, 13), (0, 1.0, 5.2), 42),
    'front': ((0, -40, 9), (0, 0, 5.4), 45),
    'side': ((42, 2, 8), (0, 2.2, 5.2), 48),
    'back': ((14, 36, 12), (0, 1, 5.0), 42),
    'top': ((0, 2, 48), (0, 2, 0), 35),
    'three_quarter': ((-20, -28, 14), (0, 1, 5.2), 42),
}
loc, target, lens = views.get(view, views['hero'])
cam.location = loc
cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
camd.lens = lens
if view == 'top':
    camd.type = 'ORTHO'
    camd.ortho_scale = 31

if engine == 'workbench':
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'MATERIAL'
    sh.show_shadows = True
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.background_type = 'VIEWPORT'
    sh.background_color = (0.025, 0.02, 0.04)
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 92
else:
    scene.render.engine = 'BLENDER_EEVEE'
    ev = scene.eevee
    for name, value in [('taa_render_samples', samples), ('use_raytracing', False),
                        ('use_shadows', True), ('use_volumetric_shadows', False)]:
        try:
            setattr(ev, name, value)
        except Exception:
            pass
    scene.view_settings.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'AgX - High Contrast', 'AgX - Base Contrast'):
        try:
            scene.view_settings.look = look
            break
        except Exception:
            continue
    scene.view_settings.exposure = 1.0
    scene.render.image_settings.file_format = 'PNG'

bpy.ops.render.render(write_still=True)
print('@@RENDERED', out, 'view', view, 'action', action_name, 'frame', frame, 'engine', engine)
