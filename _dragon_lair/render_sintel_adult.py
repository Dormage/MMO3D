import bpy, os
from mathutils import Vector
path='/home/dormage/code/MMO3D2/_dragon_lair/sintel_dragon/DRAGO001.blend'
bpy.ops.wm.open_mainfile(filepath=path)
print('IMAGES:')
for i in bpy.data.images:
    print('IMG',i.name,'filepath',i.filepath,'size',tuple(i.size),'packed',bool(i.packed_file))
print('LIBS',[(l.name,l.filepath) for l in bpy.data.libraries])
scene=bpy.context.scene
# print material textures/nodes for adult body
body=bpy.data.objects.get('GEO-dragonA_body')
print('BODY',body.name if body else None,'dims',tuple(round(x,2) for x in body.dimensions) if body else None,'bboxz',[(round(v.co.x,2),round(v.co.y,2),round(v.co.z,2)) for v in []] if not body else (min(v.co.z for v in body.data.vertices),max(v.co.z for v in body.data.vertices)))
if body:
    for mi,m in enumerate(body.data.materials):
        if m:
            texs=[]
            if m.use_nodes:
                for n in m.node_tree.nodes:
                    if n.type=='TEX_IMAGE' and n.image: texs.append((n.image.name,n.image.filepath))
            print('MAT',mi,m.name,'texs',texs)
# Set all armatures to REST position
for a in bpy.data.objects:
    if a.type=='ARMATURE':
        a.data.pose_position='REST'
# choose adult meshes
adult_names=['GEO-dragonA_body','GEO-dragonA_teeth_bm','GEO-dragonA_teeth_tp','GEO-d_a_eyes','GEO-d_a_cornea','GEO-eyes_proxy']
for o in bpy.data.objects:
    if o.type=='MESH':
        o.hide_render = o.name not in adult_names
# remove image objects etc.
# grey material
m=bpy.data.materials.get('CompareGrey') or bpy.data.materials.new('CompareGrey'); m.use_nodes=True
b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.20,.21,.25,1); b.inputs['Roughness'].default_value=.55
for name in adult_names:
    o=bpy.data.objects.get(name)
    if o:
        o.data.materials.clear(); o.data.materials.append(m)
        for p in o.data.polygons: p.use_smooth=True
# compute bbox in world of body
bpy.context.view_layer.update()
if body:
    # evaluated bbox with modifiers
    deps=bpy.context.evaluated_depsgraph_get(); ev=body.evaluated_get(deps); evme=ev.to_mesh()
    coords=[ev.matrix_world@v.co for v in evme.vertices]
    print('EVAL bbox',tuple(round(min(c[i] for c in coords),2) for i in range(3)),tuple(round(max(c[i] for c in coords),2) for i in range(3)))
    ev.to_mesh_clear()
# render setup
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=32
scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.4
world=bpy.data.worlds.new('W'); world.use_nodes=True; world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.045,.06,1); world.node_tree.nodes['Background'].inputs[1].default_value=.6; scene.world=world
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.get(name) or bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.get(name)
    if o is None: o=bpy.data.objects.new(name,d); scene.collection.objects.link(o)
    o.data=d; o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
# use units: model maybe 4-10m; set lights far
light('K',(8,-12,11),(0,0,2),12000,(1,1,1),6); light('F',(-9,-7,5),(0,0,2),4000,(.7,.75,1),6); light('R',(2,9,7),(0,0,2),8000,(.7,.6,1),5)
# ground
bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,0)); p=bpy.context.object; p.data.materials.append(m)
# camera: use nice angle
cam=bpy.data.objects.get('RenderCam') or bpy.data.objects.new('RenderCam',bpy.data.cameras.new('RenderCam')); scene.camera=cam
def render(name,loc,target,lens):
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'; bpy.ops.render.render(write_still=True)
render('sintel_adult_3q',(9,-14,7),(0,0,2.0),42)
render('sintel_adult_side',(18,0,4),(0,0,2.0),48)
render('sintel_adult_head',(4,-9,5),(0,-3.0,3.1),75)
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/sintel_adult_grey.blend')
