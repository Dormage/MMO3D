"""Blender 5: blender -b --factory-startup -P tools/build_khepra.py.
Khepra, Ashbound Vizier. Coordinates in metres, -Y faces the viewer.
"""
import bpy,bmesh,random
from math import sin,cos,pi,tau
from mathutils import Vector as V
from pathlib import Path
root=Path(__file__).resolve().parents[1]
art=root/'art/khepra'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Khepra'
link=scene.collection.objects.link
rng=random.Random(301)
U=rng.uniform
palette={'void':'190f22','slag':'2c1d2b','rock':'493143','flint':'604051','ash':'86606a',
         'rust':'893936','bronze':'a35e41','gold':'ec993d','gilt':'ffca68','horn':'cb9267',
         'bone':'ffe2ae','ivory':'fff1cd','wine':'421747','silk':'86245d','hem':'c03a72',
         'coal':'a21d0c','fire':'ff4905','amber':'ff9905','sun':'fff070'}
colors={k:V([(i/255)**2.2 for i in bytes.fromhex(h)]) for k,h in palette.items()}
mats=[]
for name,metal,rough,glow in [('Desiccated hide',.12,.68,0),('Fossil enamel',.23,.39,0),
                              ('Hammered orichalcum',.69,.32,0),('Solar plasma',0,.42,2.2),
                              ('Dyed linen',0,.95,0),('Embers',0,.55,.44),('Citrine',0,.41,2.1),('Corona',0,.35,4)]:
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.use_backface_culling=name!='Dyed linen'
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
def gem(y,z,r):
    for i,c in enumerate(['gold','wine','fire','amber']):
        w=r*[1,.76,.62,.34][i]
        plate([(0,y,z+w),(w*.66,y,z),(0,y,z-w),(-w*.66,y,z)],(0,-.08,0),c,'gilt' if not i else c,.04)
        y-=.055

def rag(path,c='bone'):
    for i,(x,y,z,w) in enumerate(path):
        row=[vert((x+w*j,y+.06*abs(j),z+.04*sin(i+j))) for j in [-1,0,1]]
        if i:
            for j in range(2):
                face([prev[j],prev[j+1],row[j+1],row[j]],c)
        prev=row

def wrap(z,r,slope,c):
    for i in range(21):
        a=tau*i/20
        row=[vert((sin(a)*w,-cos(a)*w*.8,z+slope*sin(a)+h)) for w,h in
             [(r-.04,-.11),(r+.02,-.11),(r+.04,-.07),(r,.11),(r-.05,.11)]]
        if i:band(prev,row,c)
        prev=row

joint('Hover',(0,0,3))
pipe([(0,0,z) for z in [.72,2,3.8,4.4,5.3,5.7]],[.05,.39,.54,.39,.59,.63],'slag',12)
for i in range(12):
    wrap(1.05+i*.22,.18+i*.055,(-1)**i*.26,'bone' if i%3 else 'horn')
for k in range(8):
    a=tau*k/8
    rag([(sin(a+.35*i)*r,-cos(a+.35*i)*r,z+(.3*sin(k) if i>2 else 0),w)
        for i,(r,z,w) in enumerate([(.66,3.5,.25),(.78,2.9,.22),(.64,2.1,.23),(.55,1.56,.14),(.48,.98,.11),(.34,.52,.008)])])
joint('Chest',(0,0,3.77),'Hover')
for i in range(6):
    wrap(4+i*.26,.57+.055*i,(-1)**i*(.43 if i>=3 else .13),'bone' if i%2 else 'horn')
for z,r,c in [(3.71,.91,'wine'),(3.88,.89,'gold'),(3.56,.96,'gold'),(5.73,1.43,'wine'),(5.96,1.06,'wine'),(5.58,1.5,'gold'),(5.87,1.27,'gold'),(6.09,.86,'gilt')]:
    pipe([(0,0,z-h) for h in [.1,-.1]],[(r,r*(.87 if z<4 else .61)),(r-.18,(r-.18)*(.87 if z<4 else .61))],c,24)
for i in range(24):
    a=i*tau/24
    line([(sin(a)*r,-cos(a)*r*(.87 if z<4 else .61),z) for r,z in [(1.48,5.62),(.83,6.09)]],.022,'gold')
gem(-.94,5.55,.47)
gem(-.86,3.68,.37)
joint('Tabard',(0,-.65,3.6),'Hover')
rag([(0,-.75,3.6,.33),(0,-.87,3,.43),(0,-.88,2.48,.42),(0,-.82,1.94,.34),(.06,-.8,1.36,.008)],'silk')
for s in [-1,1]:
    line([(.32*cos(a*pi/12),-.91,2.65+s*.16*sin(a*pi/12)) for a in range(13)],.024,'gilt')
    fang((0,-.91,2.65+s*.16),(0,-.91,2.65+s*.41),(0,-.91,2.65+s*.22),.048,['gold']*4)
pipe([(0,-.9,2.65),(0,-.94,2.65)],[.12,.1],'gold')
joint('Skull',(0,0,5.84),'Chest')
pipe([(0,0,z) for z in [5.74,6.36,6.86,7.27,7.45]],[.34,.4,.59,.48,.16],'rock',12)
for i in range(4):wrap(6.95+i*.14,.61-i*.058,(-1)**i*.21,'bone')
pipe([(0,-.42,6.55),(0,-.52,6.55)],[(.34,.4),(.31,.38)],'void',12)
for s in [-1,1]:
    def path(pts):return [(s*x,y,z) for x,y,z in pts]
    for i in range(3):
        x=.07+i*.087
        fang((s*x,-.55,6.8),(s*x,-.57,6.71-.04*i),(s*x,-.59,6.76),.05)
    for y,r,c in [(-.48,.19,'void'),(-.55,.128,'fire'),(-.602,.072,'sun')]:
        pipe(path([(.24-r,y,7-r*.5),(.24,y-.04,7),(.24+r,y,7+r*.5)]),[.012,r*.72,.012],c)
    line(path([(0,-.59,7.08),(.29,-.56,7.26),(.58,-.2,7.15)]),.085,'ivory')
    line(path([(.33,-.43,6.8),(.28,-.48,6.34),(0,-.52,6.15)]),.065,'horn')
    rag([(s*x,y,z,w) for x,y,z,w in [(.15,0,7.4,.15),(.52,-.1,7.01,.22),(.54,-.27,6.55,.15),(.66,-.42,5.96,.02)]])
    ridge=path([(0,-.28,7.49),(.41,-.19,7.39),(.77,.03,7.04),(1.02,.16,6.53)])
    pipe(ridge,[.17,.18,.14,.006],'wine')
    line([(x,y-.14,z) for x,y,z in ridge],.037,'gold')
    rag([(s*x,y,z,w) for x,y,z,w in [(.36,.1,7.14,.13),(.67,.62,6.91,.16),(1,.99,7,.1),(1.33,1.4,6.72,.005)]])
gem(-.49,7.45,.29)
line([(-.48,-.41,6.45),(-.21,-.61,6.74),(.12,-.63,6.83),(.5,-.4,6.76)],.075,'bone')
for s in [-1,1]:
    def pos(x,y,z):return V((s*x,y,z))
    shoulder,elbow,wrist=pos(1,0,5.55),pos(1.63,-.18,4.52),pos(2.23,-1,4.24)
    for name,parent,a,b in [('Arm','Chest',shoulder,elbow),('Forearm','Arm'+str(s),elbow,wrist)]:
        joint(name+str(s),a,parent)
        pipe([a,a.lerp(b,.35),b],[.25,.236,.16],'rock')
        for i in range(6):
            t=i/6
            r=.327-.109*t
            pipe([a.lerp(b,t),a.lerp(b,t+.14)],[r,r-.02],['bone','horn','ivory'][i%3],9)
    joint('Claws'+str(s),wrist,'Forearm'+str(s))
    pipe([wrist,pos(2.4,-1.23,4.24),pos(2.54,-1.36,4.23)],[.18,.27,.19],'bone')
    for j in range(4):
        x=2.19+.166*j
        p=pos(x+.07*j-.09,-1.64,4.28-.06*j)
        pipe([pos(2.4,-1.25,4.23),pos(x,-1.44,4.37),p],[.11,.1,.079],'horn')
        fang(p,p+pos(-.09,-.13,-.34),p+pos(.04,-.15,-.15),.087,['rock','flint','ash','horn'])
    joint('Linen'+str(s),elbow,'Forearm'+str(s))
    for k in range(2):
        rag([(s*(x+.32*k),y-.33*k,z+.21*k,w) for x,y,z,w in [(1.68,-.24,4.61,.12),(1.72,-.3,4.19,.13),(1.62,-.13,3.8,.1),(1.66,.25,3.25,.006)]])
    joint('Sash'+str(s),pos(.6,0,3.7),'Hover')
    for k in range(2):
        rag([(s*x,y+k*.5,z-.25*k,w) for x,y,z,w in [(.57,0,3.68,.22),(.94,.1,3.12,.24),(1.55,.18,2.7,.17),(1.72,.46,2.21,.1),(1.56,.67,1.79,.006)]],'wine' if k else 'ivory')

verts=[v*.3 for v in verts]
joints={k:(p*.3,parent) for k,(p,parent) in joints.items()}
mesh=bpy.data.meshes.new('Ashbound Vizier')
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new('Khepra mantle',mesh)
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
arm=bpy.data.armatures.new('Khepra')
rig=bpy.data.objects.new('Khepra',arm)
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
        space.region_3d.view_location=(0,0,1.2)
        space.region_3d.view_distance=4
        space.region_3d.view_rotation=V((-.22,1,-.13)).to_track_quat('-Z','Y')
        space.shading.color_type='VERTEX'
print('Khepra:',obj.dimensions,len(mesh.polygons),'triangles',len(joints),'bones')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(art/'Khepra.blend'),compress=True)
rig.hide_set(False)
bpy.ops.export_scene.gltf(filepath=str(root/'assets/models/monsters/khepra.glb'),export_format='GLB',export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,export_frame_range=False,export_all_vertex_colors=True)
