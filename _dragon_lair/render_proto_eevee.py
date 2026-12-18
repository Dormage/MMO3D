import bpy
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c.blend')
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE'
try:
    scene.eevee.use_raytracing=False
    scene.eevee.taa_render_samples=48
except Exception as e: print('eevee',e)
scene.view_settings.view_transform='AgX'
for look in ('AgX - Medium High Contrast','AgX - High Contrast'):
    try: scene.view_settings.look=look; break
    except Exception: pass
scene.view_settings.exposure=1.1
world=bpy.data.worlds.new('Studio'); world.use_nodes=True
bg=world.node_tree.nodes.get('Background'); bg.inputs[0].default_value=(0.05,0.06,0.08,1); bg.inputs[1].default_value=0.7; scene.world=world
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=pos
    o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('Key',(18,-28,25),(0,0,5.5),17000,(0.95,0.96,1.0),12)
light('Fill',(-22,-15,12),(0,0,4.5),7000,(0.62,0.69,1.0),15)
light('Rim',(3,22,17),(0,2,5.5),19000,(0.55,0.50,1.0),10)
light('Top',(0,1,33),(0,0,4.5),6000,(0.75,0.78,1.0),18)
# floor
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,0)); plane=bpy.context.object; plane.name='Floor'
m=bpy.data.materials.new('Floor'); m.use_nodes=True; p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
p.inputs['Base Color'].default_value=(0.035,0.04,0.05,1); p.inputs['Roughness'].default_value=.6; plane.data.materials.append(m)
cam=bpy.data.objects.get('ProtoCam') or bpy.data.objects.new('ProtoCam',bpy.data.cameras.new('ProtoCam')); scene.camera=cam
cam.data.lens=42; cam.location=(21,-34,13); cam.rotation_euler=(Vector((0,1.0,5.2))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
scene.render.filepath='/home/dormage/code/MMO3D2/_dragon_lair/v2c_eevee.png'; bpy.ops.render.render(write_still=True)
cam.location=(43,2,8); cam.rotation_euler=(Vector((0,2.0,5.0))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=48
scene.render.filepath='/home/dormage/code/MMO3D2/_dragon_lair/v2c_eevee_side.png'; bpy.ops.render.render(write_still=True)
