import bpy, sys, os
from mathutils import Vector
path=sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=path)
meshes=[o for o in bpy.data.objects if o.type=='MESH']
arms=[o for o in bpy.data.objects if o.type=='ARMATURE']
print('FILE',path)
for o in meshes:
    print('MESH',o.name,'verts',len(o.data.vertices),'polys',len(o.data.polygons),'dims',tuple(round(x,2) for x in o.dimensions),'mats',[m.name if m else None for m in o.data.materials])
for a in arms:
    print('ARM',a.name,'bones',len(a.data.bones),'pose',a.data.pose_position)
print('ACTIONS',[(a.name,len(a.slots) if hasattr(a,'slots') else 0) for a in bpy.data.actions][:20])
print('IMAGES',[(i.name,tuple(i.size),i.filepath) for i in bpy.data.images if i.size[0]])
for mat in bpy.data.materials:
    if mat.use_nodes:
        tex=[(n.image.name if n.image else None) for n in mat.node_tree.nodes if n.type=='TEX_IMAGE']
        print('MAT',mat.name,'tex',tex)
# rest pose
for a in arms: a.data.pose_position='REST'
bpy.context.view_layer.update()
deps=bpy.context.evaluated_depsgraph_get()
allco=[]
for o in meshes:
    ev=o.evaluated_get(deps); me=ev.to_mesh()
    allco += [ev.matrix_world@v.co for v in me.vertices]
    ev.to_mesh_clear()
if not allco:
    print('NO VERTS'); sys.exit(1)
mn=Vector((min(c[i] for c in allco) for i in range(3))); mx=Vector((max(c[i] for c in allco) for i in range(3))); center=(mn+mx)/2; size=mx-mn
print('BBOX',tuple(round(x,2) for x in mn),tuple(round(x,2) for x in mx),'size',tuple(round(x,2) for x in size))
# studio render
scene.render.engine='BLENDER_EEVEE'; scene.eevee.use_raytracing=False; scene.eevee.taa_render_samples=32
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGBA'; scene.render.film_transparent=False
scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=.3
world=bpy.data.worlds.new('W'); scene.world=world; world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.04,.045,.06,1); world.node_tree.nodes['Background'].inputs[1].default_value=.6
# grey material
gm=bpy.data.materials.new('G_Compare'); gm.use_nodes=True
bs=next(n for n in gm.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); bs.inputs['Base Color'].default_value=(.2,.21,.25,1); bs.inputs['Roughness'].default_value=.55
def light(name,pos,target,energy,color,size):
    d=bpy.data.lights.new(name,'AREA'); d.energy=energy; d.color=color; d.shape='DISK'; d.size=size
    o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=pos; o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
D=max(size)*1.8
light('K',(D*.7,-D*.8,center.z+D*.5),(center.x,center.y,center.z),D*D*25,(1,1,1),D*.5)
light('F',(-D*.8,-D*.5,center.z+D*.2),(center.x,center.y,center.z),D*D*8,(.65,.72,1),D*.6)
light('R',(D*.1,D,center.z+D*.4),(center.x,center.y,center.z),D*D*18,(.7,.55,1),D*.5)
# floor at min z
bpy.ops.mesh.primitive_plane_add(size=D*10,location=(0,0,mn.z))
p=bpy.context.object; p.data.materials.append(gm)
cam=bpy.data.objects.new('Cam',bpy.data.cameras.new('Cam')); scene.collection.objects.link(cam); scene.camera=cam
def render(name,dirv,lens,target_off=Vector((0,0,0))):
    target=center+target_off; loc=target+Vector(dirv)*D*0.95
    cam.data.lens=lens; cam.location=loc; cam.rotation_euler=(target-loc).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=1400; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{os.path.basename(path)[:-4]}_{name}.png'; bpy.ops.render.render(write_still=True)
# textured view
render('tex_3q',Vector((.8,-1,.35)),45)
render('tex_side',Vector((1,0,.15)),55)
render('tex_front',Vector((0,-1,.15)),50)
# grey override
for o in meshes:
    if o.material_slots:
        for slot in o.material_slots: slot.material=gm
render('grey_3q',Vector((.8,-1,.35)),45)
render('grey_side',Vector((1,0,.15)),55)
