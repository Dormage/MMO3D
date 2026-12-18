import bpy, bmesh, math, sys
from mathutils import Vector, Matrix, Euler
from pathlib import Path
root=Path('/home/dormage/code/MMO3D2')
V=Vector
# fresh scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
scene=bpy.context.scene
scene.render.resolution_x=900; scene.render.resolution_y=900
scene.render.resolution_percentage=100
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO'
scene.display.shading.color_type='SINGLE'
scene.display.shading.single_color=(0.68,0.68,0.70)
scene.display.shading.show_cavity=True
scene.display.shading.cavity_type='BOTH'
scene.display.shading.show_shadows=True
scene.display.shading.show_object_outline=True
scene.render.film_transparent=False

bm=bmesh.new()

def sphere(c, r, rot=(0,0,0), sub=2):
    rx,ry,rz = (r,r,r) if isinstance(r,(int,float)) else r
    M=Matrix.Translation(c) @ Euler(rot,'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((rx,ry,rz,1))
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=M)

def capsule(p0,p1,r0,r1,segments=24):
    p0=V(p0); p1=V(p1); d=p1-p0; L=d.length
    if L < 1e-6:
        sphere(p0,max(r0,r1)); return
    q=V((0,0,1)).rotation_difference(d.normalized())
    M=Matrix.Translation((p0+p1)*0.5) @ q.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments,
                          radius1=r0, radius2=r1, depth=L, matrix=M)
    sphere(p0,r0); sphere(p1,r1)

# Torso
sphere((0,1.45,5.15),(2.10,2.35,2.10))
sphere((0,0.35,5.25),(2.00,2.30,2.05))
sphere((0,-1.15,5.55),(2.35,2.25,2.20))
sphere((0,-1.55,6.30),(2.00,1.90,1.25))
sphere((0,-2.35,5.05),(1.70,1.00,1.35))
sphere((0,0.15,4.55),(1.75,2.10,1.15))
for s in (-1,1):
    sphere((s*1.75,-1.72,6.20),(1.05,1.22,1.22))
    sphere((s*1.72,1.55,5.45),(1.05,1.25,1.38))

# Neck
neck=[(0,-2.45,6.40,1.80),(0,-3.10,7.00,1.55),(0,-3.80,7.35,1.35),
      (0,-4.50,7.65,1.20),(0,-5.15,7.88,1.08),(0,-5.75,8.00,1.00),
      (0,-6.20,8.05,.98)]
for i in range(len(neck)-1):
    a,b=neck[i],neck[i+1]
    capsule(a[:3],b[:3],a[3],b[3])
for s in (-1,1):
    sphere((s*.85,-3.25,7.0),(.72,.95,1.02))
    sphere((s*.62,-4.55,7.72),(.54,.86,.78))

# Head / snout (upper head; lower jaw separate)
sphere((0,-6.82,8.18),(1.25,1.38,1.06))
sphere((0,-7.55,8.06),(.98,.82,.70))
sphere((0,-8.20,7.97),(.84,.72,.58))
sphere((0,-8.80,7.90),(.69,.59,.47))
sphere((0,-9.18,7.86),(.56,.47,.37))
sphere((0,-7.95,8.25),(.54,.90,.30))
for s in (-1,1):
    sphere((s*.80,-7.26,8.72),(.43,.78,.30),(0,0,s*-8))
    sphere((s*.97,-6.92,7.74),(.55,.78,.57))
    sphere((s*.72,-7.55,8.55),(.34,.66,.27),(0,0,s*-15))
# Nose bridge / nostril bumps
for s in (-1,1):
    sphere((s*.30,-9.20,8.08),(.20,.22,.18))
# A little brow furrow mass
sphere((0,-7.30,8.70),(.42,.70,.26))

# Front legs
for s in (-1,1):
    sh=V((s*1.95,-2.00,5.70)); el=V((s*2.30,-1.55,3.15))
    wr=V((s*2.40,-2.55,1.30)); ft=V((s*2.45,-2.65,.55))
    capsule(sh,el,1.08,.78); sphere(sh,1.05)
    sphere((s*2.17,-1.82,4.62),(.98,.80,1.15))
    capsule(el,wr,.76,.56); sphere(el,.80)
    sphere((s*2.36,-2.18,2.35),(.70,.78,.96))
    capsule(wr,ft,.56,.50); sphere(wr,.58)
    sphere((s*2.45,-2.82,.43),(.84,1.02,.40))
    # four splayed toes
    for dx in (-.62,-.21,.21,.62):
        a=V((s*2.45+dx*.92,-3.06,.31))
        b=V((s*2.45+dx*1.22,-3.62,.22))
        c=V((s*2.45+dx*1.50,-4.16,.14))
        capsule(a,b,.24,.18); capsule(b,c,.18,.13); sphere(b,.18)

# Hind legs
for s in (-1,1):
    hip=V((s*1.90,2.00,5.45)); kn=V((s*2.35,1.15,3.20))
    an=V((s*2.45,2.35,1.25)); ft=V((s*2.50,1.95,.55))
    capsule(hip,kn,1.30,.90); sphere(hip,1.30)
    sphere((s*2.16,1.82,4.45),(1.06,1.32,1.62))
    capsule(kn,an,.88,.60); sphere(kn,.92)
    sphere((s*2.43,2.02,2.15),(.68,.76,1.10))
    capsule(an,ft,.60,.52); sphere(an,.62)
    sphere((s*2.50,1.72,.43),(.90,1.16,.40))
    for dx in (-.64,-.22,.22,.64):
        a=V((s*2.50+dx*.92,1.30,.32))
        b=V((s*2.50+dx*1.22,.74,.23))
        c=V((s*2.50+dx*1.50,.18,.15))
        capsule(a,b,.25,.19); capsule(b,c,.19,.14); sphere(b,.19)

# Tail
tail=[(0,2.65,5.20,1.55),(.05,3.55,4.91,1.35),(.15,4.55,4.53,1.17),(.28,5.60,4.09,1.00),
      (.42,6.65,3.63,.85),(.53,7.70,3.18,.72),(.60,8.75,2.78,.60),(.57,9.80,2.43,.49),
      (.49,10.80,2.12,.39),(.37,11.75,1.86,.30),(.22,12.65,1.63,.21),(.04,13.50,1.45,.13),
      (-.18,14.30,1.32,.07),(-.39,15.05,1.26,.025)]
for i in range(len(tail)-1):
    a,b=tail[i],tail[i+1]
    capsule(a[:3],b[:3],a[3],b[3])

# Recalculate normals and build mesh.
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me=bpy.data.meshes.new('DragonBody_v2_Proto')
bm.to_mesh(me); bm.free()
ob=bpy.data.objects.new('DragonBody_v2_Proto',me)
scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob
ob.select_set(True)
print('PRE verts',len(me.vertices),'faces',len(me.polygons))
mod=ob.modifiers.new('VoxelRemesh','REMESH'); mod.mode='VOXEL'; mod.voxel_size=.045
mod.use_smooth_shade=True
bpy.ops.object.modifier_apply(modifier=mod.name)
print('REMESH verts',len(ob.data.vertices),'faces',len(ob.data.polygons),'tris',sum(len(p.vertices)-2 for p in ob.data.polygons))
# smooth
sm=ob.modifiers.new('Smooth','SMOOTH'); sm.factor=.55; sm.iterations=4
bpy.ops.object.modifier_apply(modifier=sm.name)
# decimate for now to check viewport
dec=ob.modifiers.new('Decimate','DECIMATE'); dec.ratio=.45; dec.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=dec.name)
print('FINAL verts',len(ob.data.vertices),'faces',len(ob.data.polygons),'tris',sum(len(p.vertices)-2 for p in ob.data.polygons))
for p in ob.data.polygons: p.use_smooth=True
ob.data.update()

# Camera + studio render.
from mathutils import Vector as Vec
def render_view(name,loc,target,lens=45):
    cam=bpy.data.objects.get('ProtoCam')
    if cam is None:
        cd=bpy.data.cameras.new('ProtoCam'); cam=bpy.data.objects.new('ProtoCam',cd); scene.collection.objects.link(cam); scene.camera=cam
    cam.data.lens=lens
    cam.location=loc
    cam.rotation_euler=(Vec(target)-Vec(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'
    bpy.ops.render.render(write_still=True)

render_view('proto_body_3q',(16,-34,12),(0,1.5,5.0),40)
render_view('proto_body_side',(38,2,7),(0,2.5,4.8),48)
render_view('proto_body_front',(0,-38,9),(0,-.5,5.3),45)
render_view('proto_body_top',(0,3,45),(0,2,1),35)
