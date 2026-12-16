"""Blender 5: blender -b --factory-startup -P tools/build_siltmaw.py.
Siltmaw, Dune worm. Coordinates in metres, -Y faces the viewer.
"""
import bpy,bmesh,random
from math import sin,cos,pi,tau
from mathutils import Vector as V
from pathlib import Path
root=Path(__file__).resolve().parents[1]
art=root/'art/siltmaw'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Siltmaw'
link=scene.collection.objects.link
rng=random.Random(301)
U=rng.uniform
palette={'void':'190f22','slag':'2c1d2b','rock':'753830','flint':'b45631','ash':'d98541',
         'rust':'893936','bronze':'a35e41','gold':'ec993d','gilt':'ffca68','horn':'cb9267',
         'bone':'ffe2ae','ivory':'fff1cd','wine':'103340','silk':'11737a','hem':'56ccbd',
         'coal':'a21d0c','fire':'ff4905','amber':'ff9905','sun':'86ffea'}
colors={k:V([(i/255)**2.2 for i in bytes.fromhex(h)]) for k,h in palette.items()}
mats=[]
for name,metal,rough,glow in [('Desiccated hide',.12,.68,0),('Fossil enamel',.23,.39,0),
                              ('Hammered orichalcum',.69,.32,0),('Solar plasma',0,.42,2.2),
                              ('Patinated fins',0,.95,0),('Embers',0,.55,.44),('Citrine',0,.41,2.1),('Corona',0,.35,4)]:
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.use_backface_culling=name!='Patinated fins'
    n=m.node_tree
    p=n.nodes.get('Principled BSDF')
    vc=n.nodes.new('ShaderNodeVertexColor')
    vc.layer_name='Pigment'
    vc.location=(-380,240)
    n.links.new(vc.outputs['Color'],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if glow:
        p.inputs['Emission Color'].default_value=(*colors[{'Solar plasma':'fire','Embers':'coal','Citrine':'amber','Corona':'sun'}[name]],1)
        p.inputs['Emission Strength'].default_value=glow
    mats.append(m)
verts=[]; faces=[]; pigments=[]; groups={}; joints={}
def joint(name,origin,parent=None):
    global active
    active=name
    joints[name]=(V(origin),parent)
    groups[name]=[]
def vert(p):
    groups[active].append(len(verts))
    verts.append(V(p))
    return len(verts)-1
def face(indices,c):
    faces.append(indices)
    pigments.append((c,U(.81,1.12)))
def band(a,b,c):
    for j in range(len(a)):
        face([a[j-1],a[j],b[j],b[j-1]],c)
def pipe(points,radii,c,n=8,axis=(1,0,0)):
    pts=list(map(V,points))
    u=V(axis)
    for i,p in enumerate(pts):
        d=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        if abs(u.dot(d))>.99:u=d.orthogonal()
        u=(u-d*u.dot(d)).normalized()
        v=d.cross(u)
        a,b=radii[i] if isinstance(radii[i],tuple) else (radii[i],radii[i])
        row=[vert(p+u*a*cos(tau*j/n)+v*b*sin(tau*j/n)) for j in range(n)]
        shade=c[max(0,i-1)] if isinstance(c,list) else c
        if not i:face(row[::-1],shade)
        else:band(prev,row,shade)
        prev=row
    face(prev,shade)
def line(pts,r,c,n=6):
    pipe(pts,[r]*len(pts),c,n)
def fang(a,b,mid,r,shades=None):
    a,b,mid=map(V,(a,b,mid))
    pipe([a,a.lerp(mid,.31),a.lerp(mid,.83),mid.lerp(b,.47),b],
         [r*.86,r,r*.75,r*.43,.004],shades or ['bronze','horn','bone','ivory'],7)
def plate(points,offset,c='rock',rim='flint',depth=.16):
    # Low pyramidal ridge, with a second bevel that follows the outline.
    pts=list(map(V,points))
    center=sum(pts,V())/len(pts)
    v=V(offset)
    bottom=[vert(p-v.normalized()*depth) for p in pts]
    border=[vert(p) for p in pts]
    cut=[vert(p.lerp(center,.17)+v*.42) for p in pts]
    peak=vert(center+v)
    face(bottom[::-1],c)
    band(bottom,border,c)
    band(border,cut,rim)
    for i in range(len(pts)):face([cut[i-1],cut[i],peak],c)
# Successive overlapping shells follow a shallow S, tapering to a sculling tail.
centers=[V(p) for p in [(0,-.84,.85),(0,-.48,.75),(.07,-.12,.58),(.23,.22,.46),
    (.39,.55,.41),(.42,.88,.36),(.29,1.18,.32),(.03,1.4,.28),(-.28,1.49,.22),
    (-.58,1.48,.2),(-.86,1.38,.22),(-1.12,1.23,.33)]]
joint('Burrow',(0,0,.4))
for i,o in enumerate(centers):
    d=(centers[min(i+1,11)]-centers[max(0,i-1)]).normalized()
    x=d.cross(V((0,0,1))).normalized()
    z=x.cross(d)
    r=[.51,.54,.52,.49,.445,.4,.36,.31,.26,.226,.183,.135][i]
    def p(a,b,c):return o+r*(x*a+z*c)+d*b
    joint('Ring'+str(i),o-d*.14,'Burrow' if i==0 else 'Ring'+str(i-1))
    pipe([p(0,b,0) for b in [-.27,-.11,.1,.24]],[r*.67,r*.93,r*.9,r*.68],'rock',14,x)
    pipe([p(0,b,0) for b in [-.19,-.12,.09,.13]],[r*.88,r,r*1.04,r*1.01],['wine','flint','horn'],16,x)
    for s in [-1,1]:
        for j in range(3):
            a=j*.69
            def tile(t,b,h=1.09):return p(s*sin(a+t)*h,b,cos(a+t)*h)
            plate([tile(0,-.15),tile(.68,-.12),tile(.75,.11),tile(.45,.245,1.2),tile(.03,.13)],
                  (s*x*sin(a+.35)+z*cos(a+.35))*r*.14,'ash' if j!=1 else 'flint','horn',r*.18)
        fang(p(.92*s,.04,.05),p(1.38*s,.36,-.17),p(1.26*s,.18,-.05),r*.15)
        if i<9:
            pipe([p(s*1.19,b,.34) for b in [-.04,.02,.08]],[.005,.046,.006],'hem',6)
    h=2.22 if i in (0,1,5,10) else 1.77
    plate([p(0,-.15,1),p(0,.01,h-.34),p(0,.33,h),p(0,.2,1.33),p(0,.23,1)],
          x*r*.17,'silk','hem',r*.1)
    if i==11:
        for s in [-1,1]:
            plate([p(0,.04,0),p(s*1.4,.14,.4),p(s*2,.46,1.1),p(s*.5,.34,.3),p(0,.23,0)],z*.05,'silk','hem',.035)

joint('Skull',(0,-.79,.9),'Ring0')
pipe([(0,-.72,.87),(0,-1.05,.94),(0,-1.35,.96),(0,-1.54,.99)],
     [.47,(.62,.52),(.53,.4),(.38,.28)],['rock','flint','slag'],16)
# Concave throat with staggered inner teeth
for i in range(4):
    y=-1.55-i*.036
    r=.09+i*.098
    row=[vert((r*cos(a*tau/24),y,.86+r*sin(a*tau/24))) for a in range(24)]
    if i:band(prev,row,['void','coal','wine','slag'][i])
    else:face(row,'fire')
    prev=row
for i in range(18):
    a=tau*i/18
    def tooth(r,y):return (r*cos(a),y,.86+r*sin(a))
    fang(tooth(.36,-1.66),tooth(.21+.06*(i%2),-1.77),tooth(.31,-1.76),.057)
for s in [-1,1]:
    def q(x,y,z):return (x*s,y,z)
    plate([q(0,-1.86,1.2),q(.58,-1.57,1.26),q(.69,-.88,1.28),q(.22,-.71,1.46),q(0,-1.08,1.55)],
          V((s*.05,-.015,.09)),'ash','bone',.08)
    for k in range(3):
        y=-1.52+.19*k
        a=V(q(.44+.08*k,y,1.14-.035*k))
        for off,w,c in [(0,.12,'void'),(.052,.073,'sun')]:
            b=a+V(q(off,-off,0))
            pipe([b+V(q(-.082,-.09,-.045)),b,b+V(q(.085,.12,.065))],[.008,w,.008],c)
    plate([q(.34,-1.64,.9),q(.55,-1.34,1.04),q(.77,-.73,.94),q(.67,-.96,.68),q(.39,-1.43,.59)],
          (s*.09,0,0),'flint','horn',.07)
    joint('Pincer'+str(s),q(.43,-1.32,.72),'Skull')
    pipe([q(.39,-1.32,.74),q(.59,-1.52,.68),q(.64,-1.75,.71),q(.55,-1.95,.83),q(.31,-2.08,1.09)],
         [.129,.177,.14,.086,.003],['wine','horn','bone','ivory'],8)
    fang(q(.6,-1.79,.76),q(.37,-1.87,.85),q(.49,-1.86,.79),.068)
    fang(q(.53,-1.53,.61),q(.68,-1.81,.42),q(.67,-1.65,.53),.08)
    active='Skull'
plate([(0,-1.9,1.17),(-.14,-1.33,1.53),(0,-.9,1.64),(.14,-1.33,1.53)],(0,-.035,.09),'silk','hem',.064)
joint('Jaw',(0,-1.24,.58),'Skull')
pipe([(0,-1.23,.6),(0,-1.54,.48),(0,-1.81,.46)],[(.38,.19),(.42,.13),(.23,.064)],['flint','horn'])
mesh=bpy.data.meshes.new('Dune worm')
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new('Siltmaw mantle',mesh)
link(obj)
for m in mats: mesh.materials.append(m)
color=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='CORNER')
for p,(key,shade) in zip(mesh.polygons,pigments):
    p.material_index=(1 if key in ['ivory','bone','horn'] else 2 if key in ['bronze','gold','gilt']
        else {'sun':7,'fire':3,'coal':5,'amber':6}[key] if key in ['sun','fire','coal','amber'] else 4 if key in ['silk','wine','hem'] else 0)
    for k in p.loop_indices:
        color.data[k].color=(*list(colors[key]*shade),1)
for name,indices in groups.items():
    if indices: obj.vertex_groups.new(name=name).add(indices,1,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bmesh.ops.triangulate(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
assert not mesh.validate(), 'Invalid geometry'
arm=bpy.data.armatures.new('Siltmaw')
rig=bpy.data.objects.new('Siltmaw',arm)
link(rig)
obj.parent=rig
obj.modifiers.new('Articulation','ARMATURE').object=rig
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(p,parent) in joints.items():
    b=arm.edit_bones.new(name)
    b.head=p
    b.tail=p+V((0,0,.1))
    if parent: b.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
import runpy
runpy.run_path(str(root/'tools/sobioor_motion.py'))['animate'](rig)
rig.hide_set(True)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.region_3d.view_location=(0,0,.8)
        space.region_3d.view_distance=4
        space.region_3d.view_rotation=V((-.22,1,-.13)).to_track_quat('-Z','Y')
        space.shading.color_type='VERTEX'
print('Siltmaw:',obj.dimensions,len(mesh.polygons),'triangles',len(joints),'bones')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(art/'Siltmaw.blend'),compress=True)
rig.hide_set(False)
bpy.ops.export_scene.gltf(filepath=str(root/'assets/models/monsters/siltmaw.glb'),export_format='GLB',export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,export_frame_range=False,export_all_vertex_colors=True)
