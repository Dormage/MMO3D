import bpy, math
from pathlib import Path
from mathutils import Vector
import numpy as np
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c.blend')
scene=bpy.context.scene
TEX=Path('/home/dormage/code/MMO3D2/_dragon_lair/textures_preview4')

def uv_smart_physical(ob, tile_m, angle=66):
    bpy.context.view_layer.objects.active=ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.001, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    me=ob.data; me.calc_loop_triangles()
    # world area
    area=0.0
    for tri in me.loop_triangles:
        area += tri.area
    uvl=me.uv_layers.active.data
    uva=0.0
    for tri in me.loop_triangles:
        pts=[uvl[i].uv for i in tri.loops]
        uva += abs((pts[1][0]-pts[0][0])*(pts[2][1]-pts[0][1]) - (pts[2][0]-pts[0][0])*(pts[1][1]-pts[0][1]))*.5
    if uva<1e-12:
        raise RuntimeError('no UV area '+ob.name)
    s=math.sqrt(area/(tile_m*tile_m*uva))
    for d in uvl: d.uv=(d.uv[0]*s,d.uv[1]*s)
    print('UV',ob.name,'area',round(area,2),'uvarea',round(uva,3),'scale',round(s,2),'tiles',round(area/(tile_m*tile_m),1))

def load_img(name, noncolor=False):
    img=bpy.data.images.load(str(TEX/name), check_existing=True)
    img.colorspace_settings.name='Non-Color' if noncolor else 'sRGB'
    return img

def make_mat(name, prefix, metallic=.0, normal_strength=1.0, spec=.35):
    m=bpy.data.materials.new(name); m.use_nodes=True
    nt=m.node_tree; nodes=nt.nodes; links=nt.links
    bsdf=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    a=nodes.new('ShaderNodeTexImage'); a.image=load_img(prefix+'_albedo.png'); a.location=(-500,300)
    links.new(a.outputs['Color'], bsdf.inputs['Base Color'])
    n=nodes.new('ShaderNodeTexImage'); n.image=load_img(prefix+'_normal.png', True); n.location=(-500,-50)
    nm=nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value=normal_strength; nm.location=(-200,-50)
    links.new(n.outputs['Color'], nm.inputs['Color']); links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    r=nodes.new('ShaderNodeTexImage'); r.image=load_img(prefix+'_roughness.png', True); r.location=(-500,-350)
    links.new(r.outputs['Color'], bsdf.inputs['Roughness'])
    bsdf.inputs['Metallic'].default_value=metallic
    try: bsdf.inputs['Specular IOR Level'].default_value=spec
    except Exception: pass
    m.diffuse_color=(0.04,0.035,0.06,1)
    m.use_backface_culling=False
    return m

scale=make_mat('BlackDragon Scale', 'scale', metallic=.02, normal_strength=.85)
wing=make_mat('BlackDragon Wing', 'wing', metallic=0, normal_strength=1.0)
horn=make_mat('BlackDragon Horn', 'horn', metallic=.02, normal_strength=.8)
teeth=make_mat('BlackDragon Teeth', 'teeth', metallic=0, normal_strength=.8)
maw=make_mat('BlackDragon Maw', 'maw', metallic=0, normal_strength=.8)

for name, mat, tile in [('DragonBody_v2c',scale,1.4),('DragonJaw_v2c',scale,1.4),
                        ('WingArm.L',scale,1.4),('WingArm.R',scale,1.4),
                        ('WingMembrane.L',wing,2.2),('WingMembrane.R',wing,2.2),
                        ('DragonHorns_v2c',horn,0.7),('DragonClaws_v2c',horn,0.7),
                        ('DragonTeeth_v2c',teeth,0.25)]:
    ob=bpy.data.objects.get(name)
    if not ob: print('missing',name); continue
    uv_smart_physical(ob, tile)
    ob.data.materials.clear(); ob.data.materials.append(mat)
for name in ('DragonEyes_v2c',):
    ob=bpy.data.objects.get(name)
    em=bpy.data.materials.new('BlackDragon Eye'); em.use_nodes=True
    bs=next(n for n in em.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=(0.03,0.005,0.03,1)
    bs.inputs['Emission Color'].default_value=(0.35,0.10,1.0,1)
    bs.inputs['Emission Strength'].default_value=5.0
    bs.inputs['Roughness'].default_value=.18
    ob.data.materials.clear(); ob.data.materials.append(em)

scene.render.engine='BLENDER_EEVEE'
try: scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=48
except Exception as e: print('eevee',e)
scene.view_settings.view_transform='AgX'
try: scene.view_settings.look='AgX - Medium High Contrast'
except Exception: pass
scene.view_settings.exposure=1.0
world=bpy.data.worlds.get('Studio') or bpy.data.worlds.new('Studio'); world.use_nodes=True
bg=world.node_tree.nodes.get('Background'); bg.inputs[0].default_value=(0.035,0.04,0.055,1); bg.inputs[1].default_value=.75; scene.world=world
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.get(name) or bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.get(name)
    if o is None: o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.data=d; o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('Key',(18,-28,25),(0,0,5.5),18000,(0.95,0.96,1.0),11)
light('Fill',(-22,-15,12),(0,0,4.5),7000,(0.60,0.68,1.0),14)
light('Rim',(3,22,17),(0,2,5.5),20000,(0.58,0.50,1.0),10)
light('Top',(0,1,33),(0,0,4.5),6000,(0.75,0.78,1.0),16)
if 'Floor' not in bpy.data.objects:
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,0)); p=bpy.context.object; p.name='Floor'
    m=bpy.data.materials.new('Floor'); m.use_nodes=True; bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=(.035,.04,.05,1); bs.inputs['Roughness'].default_value=.62; p.data.materials.append(m)
cam=bpy.data.objects.get('ProtoCam') or bpy.data.objects.new('ProtoCam',bpy.data.cameras.new('ProtoCam')); scene.camera=cam
def render(name,loc,target,lens=48):
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'; bpy.ops.render.render(write_still=True)
render('mat2_body_3q',(21,-34,13),(0,1.0,5.2),42)
render('mat2_body_side',(43,2,8),(0,2.0,5.0),48)
render('mat2_head',(11,-22,11),(0,-7.0,8.2),75)
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c_mats2.blend')
