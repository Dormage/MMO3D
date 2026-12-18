import bpy, bmesh, math, sys
from math import sin, cos, pi, copysign
from mathutils import Vector, Matrix, Euler
from pathlib import Path
root=Path('/home/dormage/code/MMO3D2')
UP=Vector((0,0,1))
for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
scene=bpy.context.scene
scene.render.resolution_x=1100; scene.render.resolution_y=1100; scene.render.resolution_percentage=100
scene.render.engine='BLENDER_WORKBENCH'
sh=scene.display.shading; sh.light='STUDIO'; sh.color_type='MATERIAL'
sh.show_cavity=True; sh.cavity_type='BOTH'; sh.show_shadows=True; sh.show_object_outline=True

# materials (viewport colors)
def mat(name, color, metal=0.0, rough=0.5):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough
    return m
M_BODY=mat('Body clay',(0.30,0.31,0.34)); M_JAW=mat('Jaw clay',(0.30,0.31,0.34))
M_HORN=mat('Horn',(0.045,0.043,0.052),0.05,0.36)
M_MEMBRANE=mat('Membrane',(0.08,0.09,0.14),0.0,0.65)
M_TEETH=mat('Teeth',(0.78,0.74,0.60),0.0,0.35)
M_CLAW=mat('Claw',(0.035,0.033,0.04),0.08,0.32)
M_EYE=mat('Eye',(0.55,0.15,1.0),0.0,0.15)
M_MAW=mat('Maw',(0.22,0.025,0.035),0.0,0.3)

# ---------------------------------------------------------------- helpers
def _lerpvec(a,b,t): return a*(1-t)+b*t

def frames_for(P):
    out=[]
    n=len(P)
    for i,p in enumerate(P):
        t=(P[min(n-1,i+1)]-P[max(0,i-1)])
        if t.length<1e-9: t=Vector((0,-1,0))
        t.normalize()
        xax=UP.cross(t)
        if xax.length<1e-4: xax=Vector((1,0,0))
        xax.normalize()
        zax=t.cross(xax)
        if zax.length<1e-4: zax=Vector((0,1,0))
        zax.normalize()
        out.append((xax,zax))
    return out

def catmull5(ctrl, per_seg=4):
    pts=[[float(v) for v in p] for p in ctrl]; out=[]; N=len(pts)
    for i in range(N-1):
        p0=pts[i-1] if i>0 else [2*pts[i][k]-pts[i+1][k] for k in range(5)]
        p1=pts[i]; p2=pts[i+1]
        p3=pts[i+2] if i+2<N else [2*pts[i+1][k]-pts[i][k] for k in range(5)]
        t0=[(p2[k]-p0[k])*.5 for k in range(5)]; t1=[(p3[k]-p1[k])*.5 for k in range(5)]
        for j in range(per_seg):
            s=j/per_seg; s2=s*s; s3=s2*s
            h00=2*s3-3*s2+1; h10=s3-2*s2+s; h01=-2*s3+3*s2; h11=s3-s2
            out.append([h00*p1[k]+h10*t0[k]+h01*p2[k]+h11*t1[k] for k in range(5)])
    out.append(pts[-1]); return out

def add_tube_path(bm, points, radii, sides=20, exp=2.0, cap_start=True, cap_end=True, frames=None):
    P=[Vector(p) for p in points]
    R=[]
    for r in radii:
        R.append((r,r) if isinstance(r,(int,float)) else (r[0],r[1]))
    if frames is None: frames=frames_for(P)
    rings=[]
    for i,p in enumerate(P):
        xax,zax=frames[i]; rx,rz=R[i]; ring=[]
        for k in range(sides):
            a=2*pi*k/sides; c=cos(a); sn=sin(a)
            xx=rx*copysign(abs(c)**(2/exp),c); zz=rz*copysign(abs(sn)**(2/exp),sn)
            ring.append(bm.verts.new(p+xax*xx+zax*zz))
        rings.append(ring)
    for i in range(len(rings)-1):
        r0=rings[i]; r1=rings[i+1]
        for k in range(sides): bm.faces.new((r0[k],r0[(k+1)%sides],r1[(k+1)%sides],r1[k]))
    if cap_start:
        c=bm.verts.new(P[0]); r=rings[0]
        for k in range(sides): bm.faces.new((c,r[(k+1)%sides],r[k]))
    if cap_end:
        c=bm.verts.new(P[-1]); r=rings[-1]
        for k in range(sides): bm.faces.new((c,r[k],r[(k+1)%sides]))
    return rings

def add_loft(bm, ctrl, per_seg=4, sides=40, exp=2.15, cap_start=True, cap_end=True):
    sm=catmull5(ctrl, per_seg)
    P=[Vector(s[:3]) for s in sm]
    R=[(max(.012,s[3]),max(.012,s[4])) for s in sm]
    return add_tube_path(bm,P,R,sides=sides,exp=exp,cap_start=cap_start,cap_end=cap_end)

def add_ellipsoid(bm,c,r,rot=(0,0,0),sub=2):
    rx,ry,rz=(r,r,r) if isinstance(r,(int,float)) else r
    M=Matrix.Translation(c) @ Euler(rot,'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((rx,ry,rz,1))
    bmesh.ops.create_icosphere(bm,subdivisions=sub,radius=1.0,matrix=M)

def bezier(p0,p1,p2,p3,u):
    return (p0*((1-u)**3)+p1*(3*(1-u)**2*u)+p2*(3*(1-u)*u*u)+p3*(u**3))

def add_horn(bm, p0, p1, p2, p3, r0, r1, sides=14, n=12):
    pts=[bezier(p0,p1,p2,p3,i/(n-1)) for i in range(n)]
    radii=[r0 + (r1-r0)*((i/(n-1))**1.15) for i in range(n)]
    return add_tube_path(bm,pts,radii,sides=sides,exp=2.0)

def add_bezier2(bm,p0,p1,p2,r0,r1,sides=12,n=10):
    pts=[]
    for i in range(n):
        u=i/(n-1); pts.append(p0*((1-u)**2)+p1*(2*(1-u)*u)+p2*(u*u))
    radii=[r0+(r1-r0)*(i/(n-1)) for i in range(n)]
    return add_tube_path(bm,pts,radii,sides=sides,exp=2.0)

def add_spike(bm, base, tip_up, tip_back, r, sides=10, n=10):
    p0=Vector(base); p3=Vector(tip_up); p1=p0+Vector((0,0.15,0.35)); p2=Vector(tip_back)
    return add_horn(bm,p0,p1,p2,p3,r,.012,sides=sides,n=n)

def mirror(ctrl,s): return [(s*p[0],*p[1:]) for p in ctrl]

def make_obj(name, bm, material, do_remesh=False, voxel=.04, smooth_iters=12, decimate=1.0, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob=bpy.data.objects.new(name,me); scene.collection.objects.link(ob)
    me.materials.append(material)
    bpy.context.view_layer.objects.active=ob; ob.select_set(True)
    if do_remesh:
        mod=ob.modifiers.new('Remesh','REMESH'); mod.mode='VOXEL'; mod.voxel_size=voxel; mod.use_smooth_shade=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        sm=ob.modifiers.new('Smooth','SMOOTH'); sm.factor=.5; sm.iterations=smooth_iters
        try: sm.use_volume_preserve=False
        except Exception: pass
        bpy.ops.object.modifier_apply(modifier=sm.name)
        if decimate<.999:
            dc=ob.modifiers.new('Decimate','DECIMATE'); dc.ratio=decimate; dc.use_collapse_triangulate=True
            bpy.ops.object.modifier_apply(modifier=dc.name)
    if smooth:
        for p in ob.data.polygons: p.use_smooth=True
        ob.data.update()
    print(name,'verts',len(ob.data.vertices),'tris',sum(len(p.vertices)-2 for p in ob.data.polygons))
    return ob

# ================================================================ BODY
bm=bmesh.new()
# axial: tail tip -> hips -> torso -> neck top
axial=[
 (-.55,15.80,1.15,.012,.012),(-.46,15.40,1.21,.04,.04),(-.30,14.35,1.30,.09,.09),
 (-.05,13.6,1.43,.15,.15),(.22,12.75,1.62,.23,.23),(.42,11.85,1.86,.32,.32),
 (.55,10.90,2.15,.42,.42),(.61,9.90,2.48,.53,.53),(.57,8.85,2.87,.66,.66),
 (.47,7.75,3.31,.81,.81),(.32,6.65,3.81,.98,.98),(.16,5.55,4.34,1.16,1.16),
 (.06,4.45,4.78,1.37,1.37),(0,3.45,5.10,1.62,1.55),(0,2.55,5.24,1.92,1.75),
 (0,1.65,5.28,2.17,1.95),(0,.75,5.33,2.02,1.91),(0,-.05,5.42,2.11,2.00),
 (0,-.85,5.57,2.27,2.11),(0,-1.55,5.72,2.38,2.17),(0,-2.15,5.90,2.18,1.98),
 (0,-2.68,6.10,1.90,1.76),
 # neck
 (0,-3.20,6.62,1.70,1.59),(0,-3.75,7.12,1.55,1.45),(0,-4.30,7.58,1.41,1.33),
 (0,-4.85,7.94,1.28,1.21),(0,-5.35,8.18,1.17,1.11),(0,-5.80,8.34,1.08,1.03),
]
add_loft(bm,axial,per_seg=2,sides=56,exp=2.15)
head=[
 (0,-5.78,8.30,1.06,1.00),(0,-6.25,8.36,1.30,1.12),(0,-6.75,8.37,1.40,1.16),
 (0,-7.20,8.29,1.30,1.03),(0,-7.65,8.16,1.14,.88),(0,-8.10,8.04,.99,.75),
 (0,-8.55,7.95,.86,.64),(0,-8.96,7.88,.76,.55),(0,-9.27,7.84,.66,.48),
 (0,-9.49,7.81,.55,.39),(0,-9.62,7.79,.31,.23),
]
add_loft(bm,head,per_seg=3,sides=48,exp=2.05)
# extra head masses
for s in (-1,1):
    add_ellipsoid(bm,(s*.86,-6.55,8.86),(.46,.84,.32),(0,0,s*-10))
    add_ellipsoid(bm,(s*.70,-6.96,8.63),(.30,.68,.25),(0,0,s*-14))
    add_ellipsoid(bm,(s*1.05,-6.38,7.82),(.50,.88,.66),(0,0,s*-4))
    add_ellipsoid(bm,(s*.35,-9.05,7.83),(.20,.22,.16))
# torso / neck extra masses
for s in (-1,1):
    add_ellipsoid(bm,(s*1.13,-2.22,5.55),(.80,.95,1.18))
    add_ellipsoid(bm,(s*.82,-2.85,6.75),(.68,.92,.95))
    add_ellipsoid(bm,(s*1.58,-1.82,6.55),(.85,1.12,.66))
    add_ellipsoid(bm,(s*.55,-4.20,6.50),(.53,1.25,.52))
add_ellipsoid(bm,(0,-1.55,5.20),(1.20,1.05,.95))
# legs: front
front=[
 (1.50,-2.10,5.88,.92,1.08),(1.98,-2.20,5.63,1.10,1.20),(2.18,-1.98,4.90,1.00,1.08),
 (2.28,-1.72,4.04,.86,.94),(2.33,-1.61,3.23,.78,.84),(2.38,-1.86,2.47,.78,.85),
 (2.41,-2.24,1.66,.66,.72),(2.43,-2.48,1.05,.57,.62),(2.43,-2.55,.85,.52,.56),
]
# hind
hind=[
 (1.50,2.08,5.57,1.08,1.26),(1.95,2.18,5.46,1.32,1.48),(2.20,1.98,4.66,1.22,1.37),
 (2.34,1.67,3.88,1.05,1.18),(2.39,1.39,3.08,.93,1.01),(2.43,1.57,2.47,.86,.94),
 (2.46,2.02,1.78,.73,.81),(2.47,2.35,1.16,.65,.72),(2.47,2.42,.95,.59,.64),
]
for s in (-1,1):
    add_loft(bm,mirror(front,s),per_seg=4,sides=28,exp=2.0)
    add_ellipsoid(bm,(s*2.30,-.92,4.15),(.60,.72,.95))
    add_ellipsoid(bm,(s*2.42,-1.78,4.35),(.50,.58,.88))
    add_ellipsoid(bm,(s*2.45,-2.55,.38),(.92,1.18,.42))
    for dx in (-.74,-.26,.26,.74):
        basey=-2.95
        ctrl=[(s*2.45+dx*.90,basey,.30,.27,.27),
              (s*2.45+dx*1.10,basey-.45,.24,.22,.22),
              (s*2.45+dx*1.28,basey-.85,.18,.17,.17),
              (s*2.45+dx*1.40,basey-1.15,.14,.11,.11)]
        add_loft(bm,ctrl,per_seg=2,sides=18,exp=2.0)
    add_loft(bm,mirror(hind,s),per_seg=4,sides=28,exp=2.0)
    add_ellipsoid(bm,(s*2.42,1.70,2.28),(.68,.82,1.10))
    add_ellipsoid(bm,(s*2.48,1.68,.38),(.98,1.28,.43))
    for dx in (-.76,-.27,.27,.76):
        basey=1.22
        ctrl=[(s*2.48+dx*.90,basey,.30,.28,.28),
              (s*2.48+dx*1.10,basey-.45,.24,.23,.23),
              (s*2.48+dx*1.28,basey-.85,.18,.18,.18),
              (s*2.48+dx*1.40,basey-1.15,.14,.11,.11)]
        add_loft(bm,ctrl,per_seg=2,sides=18,exp=2.0)
body=make_obj('DragonBody_v2c',bm,M_BODY,do_remesh=True,voxel=.04,smooth_iters=14,decimate=.42)

# ================================================================ JAW
jbm=bmesh.new()
jaw_axial=[
 (0,-6.25,7.08,.98,.48),(0,-6.72,6.98,.96,.52),(0,-7.26,6.90,.90,.52),
 (0,-7.82,6.83,.83,.49),(0,-8.35,6.78,.75,.44),(0,-8.85,6.75,.66,.38),
 (0,-9.26,6.73,.57,.32),(0,-9.53,6.72,.41,.24),
]
add_loft(jbm,jaw_axial,per_seg=3,sides=36,exp=2.1)
for s in (-1,1):
    add_ellipsoid(jbm,(s*.84,-6.45,7.14),(.32,.54,.44))
    add_ellipsoid(jbm,(s*.60,-7.80,6.98),(.24,.80,.22))
    add_ellipsoid(jbm,(s*.43,-9.25,6.86),(.22,.35,.18))
jaw=make_obj('DragonJaw_v2c',jbm,M_JAW,do_remesh=True,voxel=.028,smooth_iters=9,decimate=.38)

# ================================================================ WINGS
def wing_parts(side):
    suffix='.L' if side>0 else '.R'
    wbm=bmesh.new(); mbm=bmesh.new()
    sh=Vector((1.55*side,-2.05,7.10)); el=Vector((3.35*side,-1.65,8.35)); wr=Vector((4.85*side,-.65,8.55))
    arm_ctrl=[(side*1.20,-2.05,7.10,.42,.47),(side*1.68,-2.05,7.16,.50,.53),
              (side*2.45,-1.92,7.78,.40,.42),(side*3.05,-1.75,8.24,.33,.35),
              (side*3.35,-1.65,8.35,.29,.31),(side*3.85,-1.32,8.46,.26,.27),
              (side*4.38,-.92,8.53,.22,.23),(side*4.72,-.70,8.55,.18,.19),
              (side*4.85,-.64,8.55,.16,.17)]
    add_loft(wbm,arm_ctrl,per_seg=4,sides=20,exp=2.0)
    fingers=[((6.20,2.00,9.40),(9.60,3.20,10.00)),
             ((6.80,3.30,8.20),(10.00,5.20,7.90)),
             ((6.20,4.10,6.90),(8.80,6.10,5.60)),
             ((4.80,3.90,6.00),(6.70,5.60,4.60))]
    paths=[]
    for j,(mid,end) in enumerate(fingers):
        q=Vector((mid[0]*side,*mid[1:])); e=Vector((end[0]*side,*end[1:]))
        pts=[]
        uu=[i/9 for i in range(10)]
        for u in uu: pts.append(wr*((1-u)**2)+q*(2*u*(1-u))+e*(u*u))
        paths.append(pts)
        radii=[(.15 if j==0 else .11)*(1-u)+.012 for u in uu]
        add_tube_path(wbm,pts,radii,sides=14,exp=2.0)
        # fingertip spur
        tip=pts[-1]; prev=pts[-2]
        add_horn(wbm, tip, tip+(e-q).normalized()*.25+Vector((0,.08,.1)), tip+(e-q).normalized()*.55+Vector((0,.28,.02)), tip+(e-q).normalized()*.75+Vector((0,.40,-.05)), .07, .004, sides=8, n=6)
    # thumb claw
    tb=wr.copy(); tmid=wr+Vector((side*.22,-.8,.45)); ttip=wr+Vector((side*.32,-1.45,.45))
    add_bezier2(wbm,tb,tmid,ttip,.12,.012,sides=10,n=8)
    # membrane panels
    for j in range(3):
        prev=None
        for k in range(1,10):
            row=[]
            for h in range(9):
                t=h/8
                p=paths[j][k].lerp(paths[j+1][k],t)
                p+=Vector((side*.06, .12*(k/9)**2, -.38*(k/9)**1.8))*sin(pi*t)
                row.append(p)
            if prev is None:
                apex=wbm.verts.new(pts[0]) if False else mbm.verts.new(paths[j][0])
                # apex triangles
                vrow=[mbm.verts.new(p) for p in row]
                for h in range(1,9): mbm.faces.new((apex,vrow[h-1],vrow[h]))
            else:
                vrow=[mbm.verts.new(p) for p in row]
                for h in range(1,9):
                    mbm.faces.new((prev[h-1],prev[h],vrow[h],vrow[h-1]))
            prev=vrow
    # cap apexes etc? not necessary (open membrane is OK)
    arm=make_obj('WingArm'+suffix,wbm,M_HORN,smooth=True)
    mem=make_obj('WingMembrane'+suffix,mbm,M_MEMBRANE,smooth=True)
    return arm,mem
for side in (1,-1): wing_parts(side)

# ================================================================ HORNS & SPINES
hbm=bmesh.new()
# big crown horns
for s in (-1,1):
    add_horn(hbm, Vector((s*.78,-6.15,9.10)), Vector((s*.98,-5.55,9.62)), Vector((s*1.08,-4.90,9.90)), Vector((s*1.12,-4.15,9.94)), .29,.018)
    add_horn(hbm, Vector((s*1.08,-5.85,8.96)), Vector((s*1.33,-5.28,9.34)), Vector((s*1.48,-4.66,9.53)), Vector((s*1.56,-3.98,9.58)), .20,.014)
    add_horn(hbm, Vector((s*1.10,-6.98,8.74)), Vector((s*1.24,-6.45,9.15)), Vector((s*1.32,-5.90,9.40)), Vector((s*1.33,-5.35,9.46)), .16,.011)
    add_horn(hbm, Vector((s*1.25,-6.55,7.88)), Vector((s*1.53,-5.86,7.97)), Vector((s*1.82,-5.12,8.02)), Vector((s*2.02,-4.35,8.03)), .18,.010)
    add_horn(hbm, Vector((s*1.15,-6.82,7.55)), Vector((s*1.47,-6.22,7.60)), Vector((s*1.76,-5.55,7.61)), Vector((s*1.96,-4.88,7.60)), .12,.008)
    add_horn(hbm, Vector((s*.72,-6.93,6.98)), Vector((s*.96,-6.26,6.97)), Vector((s*1.22,-5.58,6.95)), Vector((s*1.38,-4.92,6.93)), .13,.008)
# nasal horn
add_horn(hbm, Vector((0,-8.34,8.49)), Vector((0,-8.55,8.80)), Vector((0,-8.74,9.04)), Vector((0,-8.92,9.24)), .15,.010)
# neck dorsal spines
for i,(y,z,h) in enumerate([(-5.35,9.12,.58),(-4.75,9.08,.70),(-4.15,8.98,.80),(-3.55,8.80,.88),(-2.95,8.55,.92)]):
    base=Vector((0,y,z-.15)); add_spike(hbm,base,base+Vector((0,.24,h)),base+Vector((0,.75,h*.9)),.28 if i<3 else .32)
# back spines
for y,z,h in [(-2.25,7.78,1.02),(-1.55,7.83,1.15),(-.85,7.62,.92),(-.15,7.40,.82),(.55,7.18,.78),(1.25,7.12,.80),(1.95,6.94,.70),(2.65,6.70,.60)]:
    base=Vector((0,y,z-.18)); add_spike(hbm,base,base+Vector((0,.30,h)),base+Vector((0,.90,h*.9)),.30)
# tail dorsal spines
for y,z,h in [(3.5,6.58,.48),(4.7,6.2,.44),(6.0,5.82,.42),(7.3,5.4,.38),(8.6,4.98,.34),(9.9,4.55,.30),(11.1,4.12,.25),(12.2,3.75,.20),(13.2,3.42,.16)]:
    base=Vector((0,y,z-.12)); add_spike(hbm,base,base+Vector((0,.18,h)),base+Vector((0,.55,h*.85)),.19)
# tail tip fin
add_horn(hbm, Vector((0,14.75,1.55)), Vector((0,15.25,1.95)), Vector((0,15.65,1.90)), Vector((0,16.02,1.58)), .20,.010)
for s in (-1,1):
    add_horn(hbm, Vector((s*.04,14.70,1.48)), Vector((s*.20,15.15,1.72)), Vector((s*.40,15.55,1.74)), Vector((s*.52,15.88,1.56)), .11,.007)
horns=make_obj('DragonHorns_v2c',hbm,M_HORN,smooth=True)

# ================================================================ TEETH
tbm=bmesh.new()
# upper teeth along snout sides
def tooth(bm, base, tip, r=.09):
    base=Vector(base); tip=Vector(tip)
    mid=base.lerp(tip,.5)+Vector((0,0,.04))
    add_bezier2(bm,base,mid,tip,r,.006,sides=7,n=6)
# approximate tooth rows; mouth rim z ~7.3->7.5
for s in (-1,1):
    for y,x,z in [(-7.45,1.00,7.33),(-7.80,.90,7.30),(-8.15,.82,7.30),(-8.50,.74,7.34),(-8.83,.66,7.39),(-9.13,.58,7.44)]:
        # upper jaw rim hangs down from head bottom; teeth root slightly inside
        tooth(tbm,(s*x,y,z+0.15),(s*(x-.12),y-.02,z-.22 if y>-8.0 else z-.30),.085)
    # big upper fang
    tooth(tbm,(s*.36,-9.25,7.62),(s*.30,-9.42,7.15),.13)
    # lower teeth on jaw rim (jaw top z ~7.25 at back, 7.02 at front)
    for y,x,z in [(-6.95,.90,7.20),(-7.35,.86,7.20),(-7.78,.79,7.18),(-8.20,.72,7.14),(-8.62,.64,7.10),(-9.02,.55,7.07)]:
        tooth(tbm,(s*x,y,z-.05),(s*(x-.04),y+.02,z+.22),.08)
    tooth(tbm,(s*.34,-9.38,6.94),(s*.28,-9.52,7.40),.12)
teeth=make_obj('DragonTeeth_v2c',tbm,M_TEETH,smooth=True)

# ================================================================ CLAWS
cbm=bmesh.new()
for s in (-1,1):
    # front toes
    for dx in (-.74,-.26,.26,.74):
        tip=Vector((s*2.45+dx*1.40,-4.10,.14))
        claw_tip=Vector((s*2.45+dx*1.55,-4.55,.07))
        add_horn(cbm,tip, tip+Vector((0,-.16,.05)), tip+Vector((0,-.32,-.02)), claw_tip, .12,.006,sides=8,n=6)
    # hind toes
    for dx in (-.76,-.27,.27,.76):
        tip=Vector((s*2.48+dx*1.40,.07,.14))
        claw_tip=Vector((s*2.48+dx*1.55,-.38,.07))
        add_horn(cbm,tip, tip+Vector((0,-.16,.05)), tip+Vector((0,-.32,-.02)), claw_tip, .12,.006,sides=8,n=6)
claws=make_obj('DragonClaws_v2c',cbm,M_CLAW,smooth=True)

# ================================================================ EYES
ebm=bmesh.new()
for s in (-1,1):
    add_ellipsoid(ebm,(s*1.23,-7.00,8.55),(.17,.27,.17),(0,0,0),sub=3)
eyes=make_obj('DragonEyes_v2c',ebm,M_EYE,smooth=True)

# ================================================================ RENDER
from mathutils import Vector as Vec
def render_view(name,loc,target,lens=45):
    cam=bpy.data.objects.get('ProtoCam')
    if cam is None:
        cd=bpy.data.cameras.new('ProtoCam'); cam=bpy.data.objects.new('ProtoCam',cd); scene.collection.objects.link(cam); scene.camera=cam
    cam.data.lens=lens; cam.location=loc
    cam.rotation_euler=(Vec(target)-Vec(loc)).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=f'/home/dormage/code/MMO3D2/_dragon_lair/{name}.png'
    bpy.ops.render.render(write_still=True)
render_view('v2c_3q',(21,-34,13),(0,1.0,5.2),42)
render_view('v2c_side',(43,2,8),(0,2.0,5.0),48)
render_view('v2c_front',(0,-41,10),(0,-.5,5.2),45)
render_view('v2c_head',(10,-20,10),(0,-7.0,8.25),70)
render_view('v2c_hero',(18,-28,10),(0,0.5,5.4),50)
# save for later inspection
bpy.ops.wm.save_as_mainfile(filepath='/home/dormage/code/MMO3D2/_dragon_lair/proto_v2c.blend')
