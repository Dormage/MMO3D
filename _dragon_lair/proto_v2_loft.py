import bpy, bmesh, math, sys
from math import sin, cos, pi, copysign
from mathutils import Vector, Matrix, Euler
from pathlib import Path
root=Path('/home/dormage/code/MMO3D2')
UP=Vector((0,0,1))

for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
scene=bpy.context.scene
scene.render.resolution_x=1000; scene.render.resolution_y=1000; scene.render.resolution_percentage=100
scene.render.engine='BLENDER_WORKBENCH'
sh=scene.display.shading; sh.light='STUDIO'; sh.color_type='SINGLE'; sh.single_color=(0.63,0.64,0.67)
sh.show_cavity=True; sh.cavity_type='BOTH'; sh.show_shadows=True; sh.show_object_outline=True

# ---------------------------------------------------------------- spline helpers
def _lerp(a,b,t): return a+(b-a)*t

def catmull5(ctrl, per_seg=4):
    """Catmull-Rom through 5-vectors (x,y,z,width,height)."""
    pts=[[float(v) for v in p] for p in ctrl]
    out=[]
    N=len(pts)
    for i in range(N-1):
        p0=pts[i-1] if i>0 else [2*pts[i][k]-pts[i+1][k] for k in range(5)]
        p1=pts[i]; p2=pts[i+1]
        p3=pts[i+2] if i+2<N else [2*pts[i+1][k]-pts[i][k] for k in range(5)]
        t0=[(p2[k]-p0[k])*.5 for k in range(5)]
        t1=[(p3[k]-p1[k])*.5 for k in range(5)]
        for j in range(per_seg):
            s=j/per_seg; s2=s*s; s3=s2*s
            h00=2*s3-3*s2+1; h10=s3-2*s2+s; h01=-2*s3+3*s2; h11=s3-s2
            out.append([h00*p1[k]+h10*t0[k]+h01*p2[k]+h11*t1[k] for k in range(5)])
    out.append(pts[-1])
    return out

def add_loft(bm, ctrl, per_seg=4, sides=36, exp=2.0, cap_start=True, cap_end=True, min_rad=.012):
    sm=catmull5(ctrl, per_seg)
    # positions, widths, heights
    P=[Vector(s[:3]) for s in sm]
    W=[max(min_rad, s[3]) for s in sm]
    H=[max(min_rad, s[4]) for s in sm]
    rings=[]
    for i,p in enumerate(P):
        prevp=P[max(0,i-1)]; nextp=P[min(len(P)-1,i+1)]
        t=(nextp-prevp)
        if t.length<1e-8: t=Vector((0,-1,0))
        t.normalize()
        xax=UP.cross(t)
        if xax.length<1e-4:
            xax=Vector((1,0,0))
        xax.normalize()
        zax=t.cross(xax)
        if zax.length<1e-4:
            zax=Vector((0,1,0))
        zax.normalize()
        ring=[]
        for k in range(sides):
            a=2*pi*k/sides
            c=cos(a); s=sin(a)
            # superellipse
            xx=W[i]*copysign(abs(c)**(2.0/exp), c)
            zz=H[i]*copysign(abs(s)**(2.0/exp), s)
            ring.append(bm.verts.new(p + xax*xx + zax*zz))
        rings.append(ring)
    for i in range(len(rings)-1):
        r0=rings[i]; r1=rings[i+1]
        for k in range(sides):
            bm.faces.new((r0[k], r0[(k+1)%sides], r1[(k+1)%sides], r1[k]))
    if cap_start:
        c=bm.verts.new(P[0]); r=rings[0]
        for k in range(sides): bm.faces.new((c, r[(k+1)%sides], r[k]))
    if cap_end:
        c=bm.verts.new(P[-1]); r=rings[-1]
        for k in range(sides): bm.faces.new((c, r[k], r[(k+1)%sides]))
    return rings

def add_ellipsoid(bm, c, r, rot=(0,0,0), sub=2):
    rx,ry,rz=(r,r,r) if isinstance(r,(int,float)) else r
    M=Matrix.Translation(c) @ Euler(rot,'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((rx,ry,rz,1))
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=M)

def mirror_ctrl(ctrl, s):
    return [(s*p[0],*p[1:]) for p in ctrl]

# ---------------------------------------------------------------- build body
bm=bmesh.new()
# axial line: tail tip -> hips -> torso -> neck top
axial=[
 (-.55,14.25,1.21,.015,.015),(-.44,13.82,1.26,.03,.03),(-.36,13.65,1.28,.065,.065),
 (-.18,13.0,1.38,.11,.11),(0,12.3,1.52,.18,.18),(.18,11.55,1.71,.26,.26),
 (.34,10.75,1.94,.34,.34),(.48,9.9,2.2,.43,.43),(.58,9.0,2.5,.53,.53),
 (.61,8.05,2.84,.64,.64),(.55,7.1,3.22,.76,.76),(.44,6.15,3.63,.9,.9),
 (.30,5.2,4.06,1.06,1.06),(.16,4.25,4.48,1.24,1.24),(.06,3.35,4.85,1.43,1.43),
 (0,2.7,5.15,1.62,1.60),(0,2.05,5.1,2.08,1.88),(0,1.25,5.15,2.38,2.03),
 (0,.45,5.22,2.15,1.98),(0,-.35,5.32,2.28,2.15),(0,-1.1,5.48,2.50,2.28),
 (0,-1.75,5.62,2.50,2.20),(0,-2.3,5.82,2.15,1.92),(0,-2.65,5.95,1.85,1.72),
 (0,-3.3,6.45,1.62,1.50),(0,-3.95,6.8,1.50,1.38),(0,-4.5,7.02,1.36,1.25),
 (0,-5.0,7.18,1.23,1.14),(0,-5.45,7.28,1.12,1.07),
]
add_loft(bm,axial,per_seg=2,sides=56,exp=2.15)

# head loft
head=[
 (0,-5.6,7.38,1.10,1.00),(0,-6.05,7.52,1.35,1.10),(0,-6.55,7.59,1.45,1.14),
 (0,-7.0,7.56,1.32,1.02),(0,-7.45,7.46,1.10,.84),(0,-7.9,7.36,.95,.71),
 (0,-8.35,7.28,.84,.61),(0,-8.75,7.22,.74,.52),(0,-9.05,7.18,.65,.45),
 (0,-9.26,7.16,.54,.37),(0,-9.38,7.15,.30,.20),
]
add_loft(bm,head,per_seg=3,sides=48,exp=2.05)

# extra head masses
for s in (-1,1):
    add_ellipsoid(bm,(s*.86,-6.55,8.10),(.48,.84,.34),(0,0,s*-10),sub=2)   # brow
    add_ellipsoid(bm,(s*.68,-6.95,7.90),(.31,.68,.26),(0,0,s*-14),sub=2)   # orbit ridge
    add_ellipsoid(bm,(s*1.04,-6.35,7.10),(.50,.88,.66),(0,0,s*-4),sub=2)   # cheek
    add_ellipsoid(bm,(s*.35,-8.92,7.38),(.20,.22,.16),sub=2)               # nostril

# extra torso/neck masses
for s in (-1,1):
    add_ellipsoid(bm,(s*1.15,-2.20,5.30),(.85,.95,1.25),sub=2)     # pectoral
    add_ellipsoid(bm,(s*.85,-2.85,6.65),(.72,.92,1.00),sub=2)      # trapezius
    add_ellipsoid(bm,(s*1.60,-1.80,6.45),(.90,1.15,.70),sub=2)     # scapula
    add_ellipsoid(bm,(s*.55,-4.20,6.20),(.55,1.25,.55),sub=2)      # neck underside
add_ellipsoid(bm,(0,-1.55,5.00),(1.25,1.05,1.05),sub=2)            # chest keel

# front legs
front=[
 (1.50,-1.95,5.95,.95,1.15),(1.98,-2.0,5.75,1.15,1.25),(2.22,-1.73,5.0,1.02,1.12),
 (2.42,-1.48,4.1,.86,.95),(2.53,-1.38,3.28,.78,.84),(2.58,-1.65,2.5,.79,.86),
 (2.62,-2.05,1.7,.66,.72),(2.65,-2.38,1.08,.57,.62),(2.66,-2.48,.85,.52,.56),
]
for s in (-1,1):
    add_loft(bm,mirror_ctrl(front,s),per_seg=4,sides=28,exp=2.0)
    add_ellipsoid(bm,(s*2.35,-.80,4.15),(.68,.80,1.0),sub=2)  # triceps
    add_ellipsoid(bm,(s*2.48,-1.65,4.35),(.55,.62,.90),sub=2) # biceps
    add_ellipsoid(bm,(s*2.70,-2.58,.38),(1.00,1.28,.43),sub=2) # foot pad
    for dx in (-.74,-.26,.26,.74):
        base=(s*2.70+dx*.92,-3.00,.30)
        ctrl=[(base[0],base[1],base[2],.28,.28),
              (s*2.70+dx*1.12,-3.47,.24,.23,.23),
              (s*2.70+dx*1.32,-3.92,.17,.18,.18),
              (s*2.70+dx*1.45,-4.25,.14,.12,.12)]
        add_loft(bm,ctrl,per_seg=2,sides=20,exp=2.0)
# hind legs
hind=[
 (1.50,1.80,5.60,1.10,1.30),(1.95,1.78,5.50,1.38,1.55),(2.22,1.55,4.70,1.30,1.42),
 (2.40,1.22,3.90,1.12,1.22),(2.48,.98,3.05,.96,1.02),(2.54,1.08,2.45,.90,.98),
 (2.59,1.48,1.80,.75,.83),(2.60,1.95,1.20,.64,.72),(2.62,2.12,.95,.58,.63),
]
for s in (-1,1):
    add_loft(bm,mirror_ctrl(hind,s),per_seg=4,sides=28,exp=2.0)
    add_ellipsoid(bm,(s*2.48,1.72,2.25),(.72,.85,1.15),sub=2) # calf
    add_ellipsoid(bm,(s*2.65,1.62,.38),(1.04,1.36,.44),sub=2) # hind foot pad
    for dx in (-.76,-.27,.27,.76):
        base=(s*2.65+dx*.92,1.18,.30)
        ctrl=[(base[0],base[1],base[2],.29,.29),
              (s*2.65+dx*1.12,.71,.24,.24,.24),
              (s*2.65+dx*1.32,.26,.17,.19,.19),
              (s*2.65+dx*1.45,-.07,.14,.12,.12)]
        add_loft(bm,ctrl,per_seg=2,sides=20,exp=2.0)

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me=bpy.data.meshes.new('DragonBody_v2loft')
bm.to_mesh(me); bm.free()
body=bpy.data.objects.new('DragonBody_v2loft',me)
scene.collection.objects.link(body); bpy.context.view_layer.objects.active=body; body.select_set(True)
print('PRE verts',len(me.vertices),'faces',len(me.polygons))
mod=body.modifiers.new('Remesh','REMESH'); mod.mode='VOXEL'; mod.voxel_size=.04; mod.use_smooth_shade=True
bpy.ops.object.modifier_apply(modifier=mod.name)
print('REMESH verts',len(body.data.vertices),'faces',len(body.data.polygons),'tris',sum(len(p.vertices)-2 for p in body.data.polygons))
sm=body.modifiers.new('Smooth','SMOOTH'); sm.factor=.5; sm.iterations=15
try: sm.use_volume_preserve=True
except Exception: pass
bpy.ops.object.modifier_apply(modifier=sm.name)
dec=body.modifiers.new('Decimate','DECIMATE'); dec.ratio=.38; dec.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=dec.name)
for p in body.data.polygons: p.use_smooth=True
body.data.update()
print('FINAL verts',len(body.data.vertices),'tris',sum(len(p.vertices)-2 for p in body.data.polygons))

# ---------------------------------------------------------------- lower jaw
jbm=bmesh.new()
jaw_axial=[
 (0,-6.35,6.78,1.03,.46),(0,-6.85,6.73,.97,.48),(0,-7.45,6.68,.90,.44),
 (0,-8.05,6.64,.82,.39),(0,-8.62,6.61,.72,.34),(0,-9.12,6.59,.60,.29),
 (0,-9.45,6.58,.40,.22),
]
add_loft(jbm,jaw_axial,per_seg=3,sides=32,exp=2.1)
for s in (-1,1):
    add_ellipsoid(jbm,(s*.84,-6.48,6.87),(.34,.55,.42),sub=2)
    add_ellipsoid(jbm,(s*.58,-7.85,6.80),(.25,.80,.22),sub=2)
    add_ellipsoid(jbm,(s*.42,-9.05,6.68),(.22,.35,.20),sub=2)
bmesh.ops.recalc_face_normals(jbm, faces=jbm.faces)
jme=bpy.data.meshes.new('DragonJaw_v2loft'); jbm.to_mesh(jme); jbm.free()
jaw=bpy.data.objects.new('DragonJaw_v2loft',jme); scene.collection.objects.link(jaw)
bpy.context.view_layer.objects.active=jaw; jaw.select_set(True)
mod=jaw.modifiers.new('Remesh','REMESH'); mod.mode='VOXEL'; mod.voxel_size=.028; mod.use_smooth_shade=True
bpy.ops.object.modifier_apply(modifier=mod.name)
sm=jaw.modifiers.new('Smooth','SMOOTH'); sm.factor=.5; sm.iterations=10
bpy.ops.object.modifier_apply(modifier=sm.name)
dec=jaw.modifiers.new('Decimate','DECIMATE'); dec.ratio=.35; dec.use_collapse_triangulate=True
bpy.ops.object.modifier_apply(modifier=dec.name)
for p in jaw.data.polygons: p.use_smooth=True
jaw.data.update()
print('JAW verts',len(jaw.data.vertices),'tris',sum(len(p.vertices)-2 for p in jaw.data.polygons))

# ---------------------------------------------------------------- render
from mathutils import Vector as Vec
def render_view(name,loc,target,lens=45):
    cam=bpy.data.objects.get('ProtoCam')
    if cam is None:
        cd=bpy.data.cameras.new('ProtoCam'); cam=bpy.data.objects.new('ProtoCam',cd); scene.collection.objects.link(cam); scene.camera=cam
    cam.data.lens=lens; cam.location=loc
    cam.rotation_euler=(Vec(target)-Vec(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'
    bpy.ops.render.render(write_still=True)
render_view('loft_3q',(19,-34,12),(0,1.0,4.6),42)
render_view('loft_side',(40,2,7),(0,1.7,4.5),48)
render_view('loft_front',(0,-39,8),(0,-.5,4.8),45)
render_view('loft_head',(9,-17,9),(0,-7.0,7.2),70)
render_view('loft_top',(0,3,47),(0,1.5,1),35)
