import bpy, sys, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath='/home/dormage/code/MMO3D2/_asset_audit/tree/Character_OresDragon_/Assets/Character OresDragon/meshes/OresDragonLow2.fbx')
print('OBJECTS', [(o.name,o.type, o.dimensions[:]) for o in bpy.data.objects])
print('MESHES', [(o.name,len(o.data.vertices),len(o.data.polygons)) for o in bpy.data.objects if o.type=='MESH'])
print('ARMATURES', [(o.name,len(o.data.bones)) for o in bpy.data.objects if o.type=='ARMATURE'])
print('ACTIONS',[a.name for a in bpy.data.actions])
# workbench contact sheet via render
sc=bpy.context.scene
sc.render.engine='BLENDER_WORKBENCH'
sc.display.shading.light='STUDIO'
sc.display.shading.color_type='SINGLE'
sc.display.shading.show_cavity=True
sc.render.resolution_x=800; sc.render.resolution_y=800
sc.render.film_transparent=False
# hide nothing; compute bounds of mesh objects
obs=[o for o in bpy.data.objects if o.type=='MESH']
bpy.context.view_layer.update()
pts=[o.matrix_world@Vector(c) for o in obs for c in o.bound_box]
center=sum((Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts))),Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))),Vector())/2
# actually sum of two vectors /2 = center
radius=max((max(p.x for p in pts)-min(p.x for p in pts)),(max(p.y for p in pts)-min(p.y for p in pts)),(max(p.z for p in pts)-min(p.z for p in pts)))/2
camd=bpy.data.cameras.new('cam'); cam=bpy.data.objects.new('cam',camd); sc.collection.objects.link(cam); sc.camera=cam; camd.lens=50
import math
# views like review
for vi,(dirv) in enumerate([(0,-1,0.15),(1,0,.15),(1,-1,.6),(0,0,1)]):
    d=Vector(dirv).normalized(); loc=center+d*radius*2.6
    cam.location=loc; cam.rotation_euler=(center-loc).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/ores_{vi}.png'
    bpy.ops.render.render(write_still=True)
