"""Render interior beauty / review shots of the Black Dragon Lair.

    blender -b --factory-startup -P art/dragon_lair/preview.py -- \
        --out art/dragon_lair/preview_hero.png --view hero --engine eevee

Options:
  --out PATH       output image
  --view NAME      hero | front | wide | portal | gate | side | fossil | layout
  --engine NAME    eevee | workbench
  --res WxH        default 1280x800
  --samples N      default 24
  --no-dragon      do not append the black dragon
  --layout         hide the roof for a top-down layout (implies top camera)
  --save PATH      save the assembled lair + dragon + lights/camera as a .blend
"""
import bpy
import sys
from pathlib import Path
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def opt(name, default=None):
    if name in argv:
        i = argv.index(name)
        return argv[i + 1] if i + 1 < len(argv) else default
    return default


out = Path(opt('--out', str(root / 'art/dragon_lair/preview_hero.png')))
view = opt('--view', 'hero')
engine = opt('--engine', 'eevee')
res_x, res_y = (int(x) for x in opt('--res', '1280x800').split('x'))
samples = int(opt('--samples', 24))
no_dragon = '--no-dragon' in argv
layout = '--layout' in argv
save_path = opt('--save', '')

bpy.ops.wm.open_mainfile(filepath=str(root / 'art/dragon_lair/DragonLair.blend'))
scene = bpy.context.scene
scene.render.resolution_x = res_x
scene.render.resolution_y = res_y
scene.render.resolution_percentage = 100
scene.render.filepath = str(out)
scene.render.film_transparent = False

# Dark violet void; the cave's own lights do the work.
world = bpy.data.worlds.new('Lair preview world')
world.use_nodes = True
bg = world.node_tree.nodes.get('Background')
if bg:
    bg.inputs[0].default_value = (0.004, 0.003, 0.011, 1)
    bg.inputs[1].default_value = 0.15
scene.world = world

# Append the black dragon (mesh + rig + actions) onto the displayed collection.
if not no_dragon:
    lib = root / 'art/black_dragon/BlackDragon.blend'
    with bpy.data.libraries.load(str(lib), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in ('Black Dragon', 'Black Dragon Rig')]
        dst.actions = list(src.actions)
    col = bpy.data.collections.get('Dragon Lair') or scene.collection
    for name in ('Black Dragon Rig', 'Black Dragon'):
        ob = bpy.data.objects.get(name)
        if ob and ob.name not in col.objects:
            # Avoid duplicate links; the appended mesh may already be in scene.collection.
            if col not in ob.users_collection:
                col.objects.link(ob)
    rig = bpy.data.objects.get('Black Dragon Rig')
    if rig and rig.animation_data:
        rig.animation_data.use_nla = False
        for track in rig.animation_data.nla_tracks:
            track.mute = True
        act = bpy.data.actions.get('Idle')
        if act:
            rig.animation_data.action = act
            try:
                rig.animation_data.action_slot = act.slots[0]
            except Exception:
                pass
        scene.frame_set(30)


def point(name, pos, power, color, radius=0.9):
    data = bpy.data.lights.new(name, 'POINT')
    data.energy = power
    data.color = color
    data.shadow_soft_size = radius
    data.use_shadow = False
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.location = pos
    return ob


def spot(name, pos, target, power, color, size_deg=55.0, blend=0.5, radius=0.8):
    data = bpy.data.lights.new(name, 'SPOT')
    data.energy = power
    data.color = color
    data.spot_size = size_deg * 3.141592653589793 / 180.0
    data.spot_blend = blend
    data.shadow_soft_size = radius
    data.use_shadow = (name == 'Preview Key')
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    return ob


# Runtime-equivalent crystal and portal lights at the exported anchors.
for ob in list(bpy.data.objects):
    if ob.type != 'EMPTY' or not ob.name.startswith('FX_Light_'):
        continue
    nm = ob.name
    p = ob.matrix_world.translation
    if 'Portal' in nm:
        point('L_' + nm, p, 2200, (0.28, 0.18, 1.0), 1.2)
    elif 'Altar' in nm:
        point('L_' + nm, p, 500, (0.34, 0.18, 1.0), 1.0)
    elif 'CaveFill' in nm:
        point('L_' + nm, p, 1800, (0.22, 0.17, 0.40), 4.0)
    elif 'Wall' in nm:
        point('L_' + nm, p, 500, (0.36, 0.14, 1.0) if 'Violet' in nm else (0.10, 0.22, 1.0), 0.9)
    elif 'Violet' in nm:
        point('L_' + nm, p, 1800, (0.36, 0.12, 1.0), 1.0)
    elif 'Blue' in nm:
        point('L_' + nm, p, 1600, (0.10, 0.20, 1.0), 1.0)

# Key / rim spots.  Aimed at the dragon's chest via the exported target.
target = bpy.data.objects.get('FX_Target_Dragon')
tpos = target.matrix_world.translation if target else Vector((0, 0, 6))
keyp = bpy.data.objects.get('FX_Spot_Key')
rimp = bpy.data.objects.get('FX_Spot_Rim')
frontp = bpy.data.objects.get('FX_Spot_Front')
spot('Preview Key', keyp.matrix_world.translation if keyp else Vector((0, -10, 29)),
     tpos, 24000, (0.55, 0.45, 1.0), 58, 0.65, 1.2)
spot('Preview Rim', rimp.matrix_world.translation if rimp else Vector((0, 12, 24)),
     tpos, 18000, (0.20, 0.32, 1.0), 58, 0.65, 1.2)
spot('Preview Front Fill', frontp.matrix_world.translation if frontp else Vector((0, -16, 12)),
     tpos, 6000, (0.34, 0.28, 0.80), 65, 0.8, 1.0)
# Portal kick from the south side of the vestibule so the arch and the
# arriving player read; runtime relies on FX_Light_Portal + ambient here.
portal_light = bpy.data.objects.get('FX_Light_Portal')
if portal_light:
    point('Preview Portal Fill', portal_light.matrix_world.translation, 1200, (0.30, 0.20, 0.85), 2.0)

if view == 'fossil':
    # The preview's normal key/rim spots are aimed at the dragon in the middle
    # of the arena, leaving the north wall in shadow.  Give the bone relief its
    # own review key + fill so the texture and cavities are readable here too.
    spot('Preview Fossil Key', Vector((0.5, 8.0, 17.5)),
         Vector((1.5, 29.7, 11.5)), 20000, (0.72, 0.76, 1.0), 52, 0.65, 1.5)
    spot('Preview Fossil Fill', Vector((10.0, 3.0, 7.0)),
         Vector((2.0, 29.7, 10.5)), 7000, (0.35, 0.40, 0.80), 80, 0.8, 2.5)

if layout:
    # The roof and the stalactites inside it are hidden for the overhead layout.
    # (SM_Props holds the stalactites, loose bones/gems and coins.)
    for ob in bpy.data.objects:
        if ob.name in ('SM_Cave', 'SM_Props'):
            ob.hide_render = True

# Camera presets.
camd = bpy.data.cameras.new('Lair review camera')
cam = bpy.data.objects.new('Lair review camera', camd)
scene.collection.objects.link(cam)
scene.camera = cam
views = {
    'hero': ((0.0, -26.0, 17.0), (0.0, -2.0, 7.0), 18),
    'close': ((10.0, -22.0, 13.0), (0.0, -5.0, 7.0), 28),
    'front': ((0.0, -30.0, 10.0), (0.0, -5.0, 6.0), 22),
    'wide': ((18.0, -12.0, 22.0), (0.0, -1.0, 6.0), 20),
    'portal': ((0.0, -38.0, 7.5), (0.0, -43.0, 4.2), 24),
    'gate': ((0.0, -39.5, 5.5), (0.0, -5.0, 6.0), 20),
    'side': ((27.0, 0.0, 16.0), (0.0, -2.0, 6.0), 28),
    # North-wall fossil review view.  Use --no-dragon so the v1 dragon does not
    # sit between this camera and the relief; the in-game QA captures use the
    # same real lair lights.
    'fossil': ((2.0, 3.0, 12.5), (1.5, 29.7, 11.0), 29),
    'layout': ((0.0, 0.0, 90.0), (0.0, 0.0, 0.0), 35),
}
loc, target, lens = views.get(view, views['hero'])
if layout:
    camd.type = 'ORTHO'
    camd.ortho_scale = 145
    cam.location = (0, 0, 90)
    cam.rotation_euler = (0, 0, 0)
else:
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    camd.lens = lens

if engine == 'workbench':
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'MATERIAL'
    sh.show_shadows = True
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.background_type = 'VIEWPORT'
    sh.background_color = (0.01, 0.008, 0.02)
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
if view == 'fossil':
    scene.view_settings.exposure = 1.27

bpy.ops.render.render(write_still=True)
print('@@RENDERED', out, 'view', view, 'engine', engine)
if save_path:
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(save_path).resolve()),
                                check_existing=False, copy=True)
    print('@@SAVED', save_path)
