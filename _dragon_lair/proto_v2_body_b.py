import bpy, bmesh, math, sys
from mathutils import Vector, Matrix, Euler
from pathlib import Path
root=Path('/home/dormage/code/MMO3D2')
V=Vector
for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
scene=bpy.context.scene
scene.render.resolution_x=1000; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
scene.render.engine='BLENDER_WORKBENCH'
sh=scene.display.shading; sh.light='STUDIO'; sh.color_type='SINGLE'; sh.single_color=(0.63,0.64,0.67)
sh.show_cavity=True; sh.cavity_type='BOTH'; sh.show_shadows=True; sh.show_object_outline=True

def make_clay(name, prims, voxel=.04, smooth_iters=10, decimate_ratio=.45):
    bm=bmesh.new()
    def sphere(c,r,rot=(0,0,0),sub=2):
        rx,ry,rz=(r,r,r) if isinstance(r,(int,float)) else r
        M=Matrix.Translation(c) @ Euler(rot,'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((rx,ry,rz,1))
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=M)
    def capsule(p0,p1,r0,r1,segments=24):
        p0=V(p0); p1=V(p1); d=p1-p0; L=d.length
        if L<1e-6: sphere(p0,max(r0,r1)); return
        q=V((0,0,1)).rotation_difference(d.normalized())
        M=Matrix.Translation((p0+p1)*.5) @ q.to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=r0, radius2=r1, depth=L, matrix=M)
        sphere(p0,r0); sphere(p1,r1)
    for pr in prims:
        if pr[0]=='s': sphere(pr[1],pr[2],pr[3] if len(pr)>3 else (0,0,0))
        elif pr[0]=='c': capsule(pr[1],pr[2],pr[3],pr[4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob=bpy.data.objects.new(name,me); scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob; ob.select_set(True)
    mod=ob.modifiers.new('Remesh','REMESH'); mod.mode='VOXEL'; mod.voxel_size=voxel; mod.use_smooth_shade=True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    sm=ob.modifiers.new('Smooth','SMOOTH'); sm.factor=.5; sm.iterations=smooth_iters
    try: sm.use_volume_preserve=True
    except Exception: pass
    bpy.ops.object.modifier_apply(modifier=sm.name)
    dec=ob.modifiers.new('Decimate','DECIMATE'); dec.ratio=decimate_ratio; dec.use_collapse_triangulate=True
    bpy.ops.object.modifier_apply(modifier=dec.name)
    for p in ob.data.polygons: p.use_smooth=True
    ob.data.update()
    print(name,'verts',len(ob.data.vertices),'tris',sum(len(p.vertices)-2 for p in ob.data.polygons))
    return ob

# ------------------------------------------------------------------ body
prims=[]
# torso core: deep chest, narrow waist, broad hips
prims += [
 ('s',(0,-1.35,5.55),(2.55,2.45,2.40)),      # chest
 ('s',(0,-1.75,6.20),(2.25,1.90,1.35)),      # withers
 ('s',(0,-2.10,5.05),(1.55,1.10,1.25)),      # sternum
 ('s',(0,-0.20,5.25),(1.85,2.00,1.92)),      # waist
 ('s',(0,1.45,5.05),(2.25,2.35,2.15)),       # hips
 ('s',(0,1.50,6.20),(1.25,1.65,1.05)),       # rump top
 ('s',(0,-.25,4.55),(1.75,2.10,1.00)),       # belly sag
 ('s',(0,-2.50,5.90),(1.85,1.50,1.55)),      # neck root
 ('s',(0,-1.95,6.75),(1.45,1.35,.90)),       # trapezius
 ('s',(0,-.20,6.65),(.65,2.15,.55)),         # dorsal ridge mass
]
for s in (-1,1):
    prims += [
     ('s',(s*1.92,-1.80,6.05),(1.15,1.35,1.40)),   # shoulder
     ('s',(s*1.75,1.68,5.42),(1.15,1.40,1.55)),    # haunch
     ('s',(s*2.05,-.45,5.35),(.72,1.60,1.30)),     # ribcage side
     ('s',(s*1.45,-.15,4.85),(.85,1.35,1.15)),     # flank
     ('s',(s*.80,-2.5,6.35),(.85,1.25,1.25)),      # neck shoulder muscle
    ]

# neck: shorter, thick, rising slightly forward
neck=[(0,-2.50,5.90,1.88),(0,-3.15,6.50,1.70),(0,-3.80,6.85,1.52),
      (0,-4.40,7.06,1.36),(0,-4.95,7.19,1.22),(0,-5.45,7.28,1.14)]
for i in range(len(neck)-1):
    a,b=neck[i],neck[i+1]
    prims.append(('c',a[:3],b[:3],a[3],b[3]))
for s in (-1,1):
    prims += [
      ('s',(s*.80,-3.45,6.80),(.55,.95,.90)),
      ('s',(s*.62,-4.45,7.08),(.45,.85,.74)),
      ('s',(s*.45,-2.75,6.90),(.60,.85,.70)),
    ]
prims += [('s',(0,-4.15,6.30),(.95,1.35,.62))]  # throat/dewlap

# upper head
prims += [
 ('s',(0,-6.30,7.52),(1.42,1.48,1.15)),
 ('s',(0,-5.95,7.30),(1.30,1.05,1.05)),
 ('s',(0,-7.10,7.35),(1.05,.90,.78)),
 ('s',(0,-7.82,7.26),(.90,.80,.65)),
 ('s',(0,-8.48,7.19),(.75,.65,.53)),
 ('s',(0,-9.00,7.16),(.62,.50,.42)),
 ('s',(0,-7.42,7.72),(.55,1.12,.32)),
 ('s',(0,-6.55,7.95),(.45,.85,.28)),
]
for s in (-1,1):
    prims += [
      ('s',(s*.86,-6.82,8.11),(.45,.86,.33),(0,0,s*-8)),   # brow
      ('s',(s*1.02,-6.55,7.12),(.50,.85,.66)),              # cheek
      ('s',(s*.70,-7.30,7.72),(.30,.70,.26),(0,0,s*-14)),  # upper orbit ridge
      ('s',(s*.34,-8.95,7.36),(.20,.22,.16)),              # nostril
    ]

# front legs (heavy, slightly shorter)
for s in (-1,1):
    sh=V((s*2.05,-2.00,5.85)); el=V((s*2.55,-1.35,2.95))
    wr=V((s*2.65,-2.45,1.00)); ft=V((s*2.70,-2.65,.40))
    prims += [
      ('c',sh,el,1.20,.85), ('s',sh,1.10),
      ('s',(s*2.20,-1.72,5.10),(1.05,1.00,1.35)),
      ('s',(s*2.38,-.95,4.10),(.82,.92,1.15)),
      ('s',(s*2.48,-1.65,4.40),(.62,.80,1.10)),
      ('c',el,wr,.84,.62), ('s',el,.88),
      ('s',(s*2.58,-1.95,2.20),(.70,.86,.95)),
      ('c',wr,ft,.60,.56), ('s',wr,.63),
      ('s',(s*2.70,-2.78,.38),(1.00,1.25,.44)),
    ]
    for dx in (-.74,-.26,.26,.74):
        a=V((s*2.70+dx*.92,-3.12,.30)); b=V((s*2.70+dx*1.22,-3.75,.22)); c=V((s*2.70+dx*1.50,-4.38,.13))
        prims += [('c',a,b,.29,.21),('c',b,c,.21,.14),('s',b,.21),('s',a,.29)]

# hind legs (more massive)
for s in (-1,1):
    hip=V((s*2.00,1.75,5.55)); kn=V((s*2.50,.95,2.90))
    an=V((s*2.60,2.15,1.05)); ft=V((s*2.65,1.75,.40))
    prims += [
      ('c',hip,kn,1.50,1.05), ('s',hip,1.42),
      ('s',(s*2.24,1.76,4.60),(1.20,1.50,1.75)),
      ('s',(s*2.06,1.02,5.40),(1.15,1.40,1.40)),
      ('c',kn,an,1.02,.68), ('s',kn,1.02),
      ('s',(s*2.55,1.62,2.10),(.76,.92,1.25)),
      ('c',an,ft,.66,.58), ('s',an,.72),
      ('s',(s*2.65,1.50,.38),(1.06,1.34,.44)),
    ]
    for dx in (-.76,-.27,.27,.76):
        a=V((s*2.65+dx*.92,1.10,.30)); b=V((s*2.65+dx*1.22,.48,.22)); c=V((s*2.65+dx*1.50,-.14,.13))
        prims += [('c',a,b,.30,.22),('c',b,c,.22,.14),('s',b,.22),('s',a,.30)]

# tail
tail=[(0,2.50,5.15,1.65),(.06,3.35,4.85,1.43),(.16,4.25,4.48,1.24),(.30,5.20,4.06,1.06),
      (.44,6.15,3.63,.90),(.55,7.10,3.22,.76),(.61,8.05,2.84,.64),(.58,9.00,2.50,.53),
      (.48,9.90,2.20,.43),(.34,10.75,1.94,.34),(.18,11.55,1.71,.26),(.00,12.30,1.52,.18),
      (-.18,13.00,1.38,.11),(-.36,13.65,1.28,.065),(-.55,14.25,1.21,.025)]
for i in range(len(tail)-1):
    a,b=tail[i],tail[i+1]
    prims.append(('c',a[:3],b[:3],a[3],b[3]))

body=make_clay('DragonBody_v2b',prims,voxel=.04,smooth_iters=10,decimate_ratio=.48)

# -------------------------------------------------------------- lower jaw
jprims=[
 ('s',(0,-6.70,6.82),(1.05,.62,.46)),
 ('s',(0,-7.40,6.73),(.94,.82,.40)),
 ('s',(0,-8.10,6.68),(.82,.78,.34)),
 ('s',(0,-8.80,6.65),(.69,.68,.29)),
 ('s',(0,-9.35,6.63),(.54,.50,.24)),
 ('s',(0,-7.60,6.57),(.72,1.35,.20)),
]
for s in (-1,1):
    jprims += [
      ('s',(s*.82,-6.55,6.90),(.32,.50,.40)),
      ('s',(s*.58,-8.15,6.78),(.24,.60,.20)),
    ]
jaw=make_clay('DragonJaw_v2b',jprims,voxel=.028,smooth_iters=8,decimate_ratio=.45)

# -------------------------------------------------------------- render
from mathutils import Vector as Vec
def render_view(name,loc,target,lens=45):
    cam=bpy.data.objects.get('ProtoCam')
    if cam is None:
        cd=bpy.data.cameras.new('ProtoCam'); cam=bpy.data.objects.new('ProtoCam',cd); scene.collection.objects.link(cam); scene.camera=cam
    cam.data.lens=lens; cam.location=loc
    cam.rotation_euler=(Vec(target)-Vec(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'
    bpy.ops.render.render(write_still=True)
render_view('proto2_3q',(19,-34,12),(0,1.0,4.6),42)
render_view('proto2_side',(40,2,7),(0,1.7,4.5),48)
render_view('proto2_front',(0,-39,8),(0,-.5,4.8),45)
render_view('proto2_head',(9,-17,9),(0,-7.0,7.2),70)
render_view('proto2_top',(0,3,47),(0,1.5,1),35)
