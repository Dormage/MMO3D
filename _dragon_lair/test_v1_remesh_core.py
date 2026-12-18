import bpy,bmesh
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/dormage/code/MMO3D2/art/black_dragon/BlackDragon.blend')
scene=bpy.context.scene
src=bpy.data.objects['Black Dragon']; me=src.data
# duplicate, keep core body materials
ob=src.copy(); ob.data=src.data.copy(); scene.collection.objects.link(ob); ob.modifiers.clear(); ob.parent=None
for vg in list(ob.vertex_groups): ob.vertex_groups.remove(vg)
allowed={'Obsidian scales','Belly plate','Deep obsidian'}
bm=bmesh.new(); bm.from_mesh(ob.data)
del_faces=[f for f in bm.faces if ob.data.materials[f.material_index].name not in allowed]
bmesh.ops.delete(bm, geom=del_faces, context='FACES')
# delete loose verts
loose=[v for v in bm.verts if not v.link_faces]
if loose: bmesh.ops.delete(bm, geom=loose, context='VERTS')
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(ob.data); bm.free()
ob.data.materials.clear()
# remesh
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
mod=ob.modifiers.new('Remesh','REMESH'); mod.mode='VOXEL'; mod.voxel_size=.04; mod.use_smooth_shade=True
bpy.ops.object.modifier_apply(modifier=mod.name)
sm=ob.modifiers.new('Smooth','SMOOTH'); sm.factor=.5; sm.iterations=12
bpy.ops.object.modifier_apply(modifier=sm.name)
print('CORE tris',sum(len(p.vertices)-2 for p in ob.data.polygons),'verts',len(ob.data.vertices))
# render setup: hide original
src.hide_render=True
m=bpy.data.materials.get('CompareGrey') or bpy.data.materials.new('CompareGrey'); m.use_nodes=True
b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.23,.24,.28,1); b.inputs['Roughness'].default_value=.52
ob.data.materials.append(m)
for p in ob.data.polygons: p.use_smooth=True
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=32
scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.7
world=bpy.data.worlds.new('W'); world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.045,.06,1); world.node_tree.nodes['Background'].inputs[1].default_value=.6; scene.world=world
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.get(name) or bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.get(name)
    if o is None: o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.data=d; o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light('K',(18,-28,25),(0,1,5.5),16000,(1,1,1),12); light('F',(-20,-15,12),(0,1,4.5),6000,(.7,.75,1),14); light('R',(4,22,17),(0,2,5.5),15000,(.7,.6,1),10)
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,0)); p=bpy.context.object; p.data.materials.append(m)
cam=bpy.data.objects.get('RenderCam') or bpy.data.objects.new('RenderCam',bpy.data.cameras.new('RenderCam')); scene.camera=cam
def render(name,loc,target,lens):
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'; bpy.ops.render.render(write_still=True)
render('v1core_3q',(21,-34,13),(0,1,5.0),42)
render('v1core_side',(43,2,8),(0,2,5.0),48)
render('v1core_head',(11,-22,11),(0,-7.0,8.2),75)
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/v1core.blend')
