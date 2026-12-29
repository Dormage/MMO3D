"""First City. Blender geometry, in Godot metres, for the morning market."""
from collections import defaultdict
from math import cos, sin, pi, tau
from pathlib import Path
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hearth_market import STALLS, TREE_BEDS

world = Path(__file__).resolve().parents[1] / "assets/worlds/town"
rng = random.Random(5579)
rand, pick = rng.uniform, rng.choice
faces = defaultdict(list)
sockets = []
owner = 'Street'
hinge = None
up = Vector((0,1,0))


def frame(x,z,angle):
    e = Vector((cos(angle),0,sin(angle)))
    v = Vector((-sin(angle),0,cos(angle)))
    center = Vector((x,0,z))
    return lambda a,h,b=0: center+e*a+v*b+up*h


def face(points, c, mat='Wood'):
    x,_,z = points[0]
    key = f'{owner}__{mat}_{int((x+60)//24)}_{int((z+60)//24)}'
    faces[key].append((points,c,hinge))


def rod(a,b,r,c,tip=None,n=6,mat='Wood'):
    line = (b-a).normalized()
    x = line.orthogonal().normalized()
    z = line.cross(x)
    ring = [x*cos(tau*(i+.5)/n)+z*sin(tau*(i+.5)/n) for i in range(n)]
    base = [a+r*v for v in ring]
    top = [b+(r if tip is None else tip)*v for v in ring]
    for i in range(n):
        face([base[i-1],base[i],top[i],top[i-1]],c,mat)
    face(base[::-1],c,mat)
    face(top,c,mat)


def cord(path,r,c,n=5,mat='Wood'):
    for a,b in zip(path,path[1:]):
        rod(a,b,r,c,n=n,mat=mat)

oak, dark, pine, honey = '773d28','492635','b7692c','e79e43'
gold, linen, blue, teal, red = 'ffbd32','fff1c8','1d53a4','018481','cb253b'
greens = ['207658','428d38','6cb043','b2ce45']
flowers = [red,'f76957','ef5b9e','8744c1','f9b425',linen]
pink = ['b22e62','db497c','fc7a9a','ffb1b8','ffd6ca']
apricot = ['af4623','ec6c25','ff9c22','ffbd37','ffe09a']
spring = ['205b45','25764a','589c31','88bd34','c5d647']


def radial(a):
    return Vector((cos(a),0,sin(a)))


def gem(q,r,h,c,mat='Wood',n=6):
    ring=[q+radial(i*tau/n)*r for i in range(n)]
    for i in range(n):
        face([ring[i-1],ring[i],q-up*h],c,mat)
        face([ring[i],ring[i-1],q+up*h],c,mat)


def cluster(q,r,c,h=.82,n=6,mat='Leaf'):
    # Two offset rings of facets, with a wider, shaded skirt.
    turn=rand(0,tau)
    top=q+up*h*r
    foot=q-up*h*r
    a=[q+radial(i*tau/n+turn)*r*rand(.75,1.18)-up*r*.22 for i in range(n)]
    b=[q+radial((i+.5)*tau/n+turn)*r*rand(.64,.97)+up*r*.38 for i in range(n)]
    for j in range(n):
        face([a[j],a[j-1],foot],c[0],mat)
        face([a[j-1],a[j],b[j-1]],c[1],mat)
        face([b[j-1],a[j],b[j]],c[2],mat)
        face([b[j-1],b[j],top],c[3],mat)


def bloom(q,r,c):
    for i in range(5):
        d=radial(tau*i/5)
        v=d.cross(up)*r*.46
        tip=q+d*r+up*r*rand(.15,.43)
        face([q,tip-v,tip+up*r*.16,tip+v],c,'Leaf')
    gem(q+up*.16*r,r*.43,r*.41,gold,'Leaf',4)


def bush(q,s,colour):
    for j in range(7):
        d=radial(j*2.39)
        tip=q+(d*rand(.16,.42)+up*rand(.21,.41))*s
        leaf=d.cross(up)*s*.13
        face([q,tip-leaf,tip+d*.12*s,tip+leaf],pick(greens),'Leaf')
        if j%2==0:
            bloom(tip,s*rand(.106,.182),pick(colour))


def pot(q,s):
    for y,r,t,h,c in [(0,.25,.35,.47,'ba4d28'),(.31,.345,.36,.076,teal),
                      (.46,.398,.4,.1,honey),(.555,.327,.326,.012,dark)]:
        rod(q+up*y*s,q+up*(y+h)*s,r*s,c,t*s,9)
    bush(q+up*.47*s,s*1.35,pick([flowers[:3],flowers[3:]]))


def lantern(q,s=1.):
    for y,r,t,h,c in [(-.39,.06,.22,.11,gold),(-.28,.246,.235,.06,dark),
                      (-.22,.19,.246,.36,'ffaf2b'),(.14,.26,.08,.19,teal),(.32,.08,.055,.12,gold)]:
        rod(q+up*s*y,q+up*s*(y+h),r*s,c,t*s,6,'Glow' if h==.36 else 'Wood')
    for j in range(6):
        d=radial((j+.5)*tau/6)
        rod(q+(d*.19-up*.22)*s,q+(d*.246+up*.14)*s,.017*s,honey,n=4)


def tree(x,z,s,palette):
    q=Vector((x,0,z))
    p=q+up*s*.75
    mid=q+Vector((.18,1.43,.04))*s
    rod(q-up*.09,p,.194*s,dark,.161*s,7)
    rod(p,mid,.163*s,oak,.126*s,7)
    for i in range(7):
        d=radial(i*2.4)
        k=mid+d*s*.42+up*rand(.29,.83)*s
        tip=mid+d*rand(.89,1.43)*s+up*s*rand(1.09,1.71) if i<6 else mid+up*2.12*s
        rod(mid,k,.12*s,oak,.09*s,n=5)
        rod(k,tip,.097*s,oak,.046*s,n=5)
        cluster(tip,.849*s,palette,.76,8)
        for j in range(6):
            pos=tip+(radial(2.4*j)*.6+up*rand(-.18,.56))*s
            cluster(pos,rand(.331,.64)*s,palette[int(pos.y>=tip.y):],.77,5)
            if j%2==0:
                bloom(pos+up*.387*s,.159*s,palette[-1])
            for k in range(6):
                normal=(radial(j*2.4+k*.79)+up*rand(-.4,1.3)).normalized()
                centre=pos+normal*.42*s
                edge=normal.cross(up).normalized()*rand(.068,.165)*s
                wing=normal.cross(edge)
                face([centre-edge,centre-wing,centre+edge,centre+wing],
                     pick(palette[2:]),'Leaf')
    if palette==pink:
        sockets.append(('Petal',mid+up*s*1.6,s))
    for j in range(5):
        bush(q+radial(j*2.4)*.43,.84,[linen,gold])


def garland(a,b,sag):
    global hinge
    n=max(4,round((b-a).length/.8))
    def point(t):
        return a.lerp(b,t)-up*4*t*(1-t)*sag
    cord([point(i/n) for i in range(n+1)],.024,dark,4)
    for i in range(n):
        left,right=point((i+.096)/n),point((i+.904)/n)
        mid=left.lerp(right,.5)
        hinge=mid
        if i%6==2:
            lantern(mid-up*.341,.8)
            continue
        # Both top corners of a pennant stay on the cord.
        hinge=mid-up*abs(left.y-right.y)*.5
        tip=mid-up*(.66 if i%2 else .85)
        seam=mid.lerp(tip,.69)
        c=[blue,red,teal,teal,gold,blue][i%6]
        face([left,right,tip],c,'Silk')
        for u,v in [(left,right),(right,left)]:
            face([u,u.lerp(v,.09),tip],gold if c!=gold else linen,'Thread')
        w=(right-left)*.133
        face([mid-up*.126,mid-up*.28+w,seam,mid-up*.28-w],linen,'Thread')
    hinge=None


def post(x,h,z):
    q=Vector((x,0,z))
    rod(q,q+up*(h+.16),.103,oak,.066)
    for y,r,t,c in [(0,.21,.17,dark),(.39,.17,.12,honey),(h-.15,.111,.111,blue),(h,.14,.08,gold)]:
        rod(q+up*y,q+up*(y+.156),r,c,t,8)
    gem(q+up*(h+.27),.127,.213,gold)
    pot(q+Vector((.15,0,.12)),1.)
    return q+up*h


def awning(x,z,a,c):
    p=frame(x,z,a)
    for i in range(11):
        u=(i-5.5)*.274
        v=u+.274
        col=linen if i%2 else c
        profile=[(-.86,2.63),(-.46,2.46),(.31,2.18),(.911,2.097)]
        for (z0,y0),(z1,y1) in zip(profile,profile[1:]):
            face([p(u,y0,z0),p(v,y0,z0),p(v,y1,z1),p(u,y1,z1)],col)
        face([p(u,2.097,.911),p(v,2.097,.911),p(v,1.93,.936),p((v+u)/2,1.846,.95),p(u,1.93,.936)],col,'Silk')
    rod(p(-1.6,2.086,.892),p(1.6,2.086,.892),.047,pine)
    for s in [-1,1]:
        gem(p(s*1.58,2.086,.892),.093,.109,gold)
    for i in range(7):
        for j in range(3):
            base=p(-.93+.296*i,1.04+.032*(j%2),.12+j*.168)
            gem(base,.133,.137,[red,gold,teal][i//3],n=5)
    pot(p(-1.36,0,.49),1.08)


def mill():
    global owner
    owner='House33'
    # Sails turn in the vertical plane just beyond the north gable.
    pivot=Vector((3.72,4.36,32.16))
    rod(pivot,pivot+Vector((0,0,3.54)),.29,oak,.44,10)
    for side in (-1,1):
        rod(pivot+Vector((0,0,.59)),pivot+Vector((side*1.72,-1.89,2.67)),.162,pine,.212,4)
    for d in [.28,.78,1.56]:
        rod(pivot+Vector((0,0,d)),pivot+Vector((0,0,d+.14)),.389,honey,n=10)
    for i in range(4):
        a=pi*.14+i*pi/2
        u=Vector((cos(a),sin(a),0))
        v=Vector((-sin(a),cos(a),0))
        def sail(r,w,d=0):
            return pivot+u*r+v*w+Vector((0,0,d))
        rod(sail(0,0),sail(3.63,0),.128,pine,.064,6,'Sail')
        rod(sail(.75,.43),sail(3.58,.91),.046,oak,.038,5,'Sail')
        for j in range(8):
            y=.75+j*.35
            w=.43+j*.06
            face([sail(y,0),sail(y,w),sail(y+.35,w+.06),sail(y+.35,0)],red if j in [0,6] else linen,'Sail')
            rod(sail(y,-.065,-.033),sail(y,w+.1,-.033),.033,honey,n=4,mat='Sail')
    rod(pivot,pivot+Vector((0,0,-.268)),.48,teal,.318,10,'Sail')
    rod(pivot+Vector((0,0,-.265)),pivot+Vector((0,0,-.412)),.326,gold,.183,10,'Sail')
    owner='Street'


def window_boxes(key,x,z,a,w,l,levels):
    global owner
    owner=f'House{key}'
    p=frame(x,z,a)
    for side in (-1,1):
        for y in levels:
            for i in range(-int(w/1.94),int(w/1.94)+1):
                if i==0 and y<2: continue
                u=i*1.68
                b=side*(l+.07)
                rod(p(u-.54,y,b),p(u+.54,y,b),.21,teal if i%2 else red,n=4)
                rod(p(u-.564,y+.123,b),p(u+.564,y+.123,b),.093,honey,n=4)
                for j in [-1,0,1]:
                    bush(p(u+j*.355,y+.119,b+side*.128),.81,flowers)
                if i%2:
                    v=side*(l+.38)
                    cord([p(u,y,l*side-.39),p(u,y-.18,v),p(u,y-.48,v)],.024,dark)
                    lantern(p(u,y-.746,v),.65)
    owner='Street'


def well(key,x,z):
    global owner
    owner=f'House{key}'
    p=frame(x,z,0)
    face([p(1.43*sin(j*tau/32),.58,1.43*cos(j*tau/32)) for j in range(32)],teal,'Water')
    for s in (-1,1):
        for i in range(13):
            q=p(s*1.64,2.31,i*.285-1.72)
            bush(q,.77,[red,linen,gold])
            if i%6==0:
                rod(q,q-up*.465,.023,oak)
                lantern(q-up*.7,.64)
        rod(p(s*1.65,2.31,-1.84),p(s*1.65,2.31,1.84),.117,pine,n=4)
        for i in range(8):
            b=i/8
            q=p(s*1.65*b,3.69-1.38*b,1.8)
            rod(q,p(s*1.65*(b+.125),3.69-1.38*(b+.125),1.8),.085,honey,n=4)
    for j in range(11):
        a=j*tau/11
        bush(p(sin(a)*1.59,.05,cos(a)*1.59),1.02,[red,gold,linen])
    owner='Street'


for site, color in zip(STALLS, [blue, red, blue, red, teal, 'f37024'], strict=True):
    awning(*site, color)
for site in [
             (25,8.76,9.25,.1833,2.93,2.52,[.85]),(28,-15.28,18.8,-.0044,3.76,3.02,[.85]),
             (27,-5.43,18.77,-.0044,3.76,3.26,[.85]),(17,9.55,-12.07,.0262,3.7,2.86,[.85]),
             (18,19.22,-11.86,.0262,3.7,2.59,[.85]),(15,-4.46,-13.33,.1134,4.12,2.61,[.85]),
             (24,-30.28,7.85,1.2348,7.01,2.54,[.85]),(21,36.29,-1.78,.0436,3.18,5.12,[.85]),
             (12,-22.81,-15.92,1.4312,6.1,2.58,[.85]),(2,-8.51,-30.54,.8683,6.1,2.86,[.85,3.82])]:
    window_boxes(*site)
well(22,29.9,-1.5)
well(23,-8,2)
mill()

# The central sightline stays clear of ropes and crowns.
for chain in [[(-12.2,4.51,3.14),(-5.4,4.38,4.22)],
              [(9.27,4.12,-1.86),(17.92,4.31,-.23),(22.1,3.81,2.03)],
              [(-12.93,4.53,12.53),(-6.2,4.23,12.57),(-2.2,4.48,14.68)],
              [(8.2,4.31,12.32),(13.8,4.23,14.68),(19.8,4.63,13.75)],
              [(21.65,4.7,-6.3),(22.1,4.34,-3.15)],
              [(-5.65,4.3,-8.18),(-1.6,4.16,-7.72),(5.4,4.44,-8.3)],
              [(-39,4.31,-1.18),(-43.8,4.67,-4.88),(-46,4.36,2.91)],
              [(38.3,4.51,4.35),(43.6,4.42,-.45),(46.87,4.84,4.94)]]:
    line=[post(*a) for a in chain]
    for a,b in zip(line,line[1:]):
        garland(a,b,.56+(b-a).length*.065)

# Plant in verges with clearance for the entire crown, including wind.
for site in [(-3.1,-3.7,1.03,pink),(6.1,-4.6,.99,apricot),
             (-23.9,13.2,.56,pink),(34.85,9.75,.77,pink),(19.6,-5.1,1.02,apricot),
             (-24.96,-4.2,.62,spring),
             (-12.72,27.2,1.14,apricot),(-5.58,32.73,.91,pink),
             (14.1,36.85,1.26,apricot),(-37,7.37,1.08,spring),(-41.58,8,1.15,pink),
             (-20,-28.3,1.14,pink),(9.35,-31.81,.69,apricot),(41.9,-4.71,1.04,pink)]:
    tree(*site)

for x,z,n,angle in [(-16,15.59,29,0),(2.62,22.44,25,0),
                     (-9,22.47,16,0),(15,14.59,12,0),
                     (27.1,11.44,17,-.16),(17.15,-7.98,14,-.04),
                     (-23,18,14,-1.32),(32.5,-8.7,21,.012),(32.66,18.09,15,-.13),
                     (-17,29.62,17,.143),(-9,33,12,.32),(5.27,33.96,12,.24)]:
    for i in range(n):
        q = frame(x,z,angle)(.434*i,.07,rand(-.15,.15))
        if 14 < q.z < 23 and min(abs(q.x-u) for u in (-10.35, 0, 10.1)) < 1:
            continue
        bush(q,rand(.78,1.24),pick([flowers[:3],flowers[3:]]))

for x,z in [(-2.99,10.99),(-7,11.57),(5.83,4.31),
            (4.76,10.46),(-11.73,9.95),(12.47,1.11),(-13.14,7.86),(7,12.26),(27.65,7.84)]:
    pot(Vector((x,0,z)),rand(.96,1.32))

for x,h,z in [(3.13,5.45,-36.44),(-4.41,8.54,-27.26),(-30.59,8.15,-23.38),(-7.53,6.27,-14.58),
              (16.38,6.16,-12.79),(37.77,5.25,-1.82),(-29.09,5.69,13.88),
              (10.57,6.24,10.48),(22.7,8.45,30.7),(-16.09,6.17,32.83),(-18.88,2.07,4),
              (-18.88,2.61,7.8),(-18.88,2.91,11.6)]:
    sockets.append(('Smoke',Vector((x,h,z)),rand(.72,1.19)))

# Wheat interleaved with the old kitchen garden rows. A single patch bends
# in waves across the field while staying attached at the root.
for row in range(13):
    for i in range(26):
        x,z=-7.19+.327*row+rand(-.12,.12),23.48+.274*i+rand(-.105,.105)
        p=Vector((x,.42,z))
        d=radial(rand(0,tau))
        head=p+up*rand(.52,1.03)+d*.13
        edge=d.cross(up)*.031
        face([p-edge,p+edge,head+edge*.35,head-edge*.35],honey,'Wheat')
        for side in (-1,1):
            root=p.lerp(head,rand(.25,.55))
            face([root-edge*2,root+up*.3+d*.169*side,root+edge*2],pick([gold,'acbb36','d08a2b']),'Wheat')
        gem(head,.074,.21,pick([gold,'ffd178','e77b25']),mat='Wheat',n=4)

# The wall towers fly the Crown Watch colours.
for x,z in [(10.38,-38.72),(32.69,-32.71),(-31.44,-31.42),(34.34,34.36),(-35.23,35.22),
            (-12.82,47.9),(-36.81,-2.19)]:
    p=frame(x,z,.24)
    h=15.8 if x==-36.81 else 12.31
    rod(p(0,h-4.),p(0,h),.1,dark,.061)
    gem(p(0,h+.1),.141,.288,gold)
    for j in range(10):
        u,v=j*.32,(j+1)*.32
        a=h-.22-.04*j
        for d,c in [(0,gold),(-.137,blue),(-1.16,gold)]:
            k=.137 if c==gold else 1.024
            face([p(u,a+d),p(v,a+d-.04),p(v,a+d-k-.04),p(u,a+d-k)],c,'Silk')

def export():
    scene=bpy.data.scenes.new('Hearth')
    bpy.context.window.scene=scene
    for i,(kind,q,s) in enumerate(sockets):
        obj=bpy.data.objects.new(f'{kind}_{round(s*100)}_{i}',None)
        obj.location=(q.x,-q.z,q.y)
        scene.collection.objects.link(obj)
    mat=bpy.data.materials.new('Pigment')
    mat.use_nodes=True
    attr=mat.node_tree.nodes.new('ShaderNodeVertexColor')
    attr.layer_name='Paint'
    mat.node_tree.links.new(attr.outputs[0],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    palette={}
    for key,rows in faces.items():
        mesh=bpy.data.meshes.new(key)
        verts,polys,colors={},[],[]
        # Store drop from the cord and the wind phase at its attachment.
        # All parts of one lamp (housing, glass, filigree) move together.
        hinged=any(anchor is not None for _,_,anchor in rows)
        uv=[]
        for pts,c,anchor in rows:
            if hinged:
                uv.extend([(max(0.,anchor.y-q.y),1.-anchor.x*.31-anchor.z*.142)
                           if anchor is not None else (0.,1.) for q in pts])
            ids=[verts.setdefault((q.x,-q.z,q.y),len(verts)) for q in pts]
            if c not in palette: palette[c]=[*((v/255.)**2.2 for v in bytes.fromhex(c)),1.]
            colors.extend([palette[c]]*len(ids))
            polys.append(ids)
        mesh.from_pydata(list(verts),[],polys)
        if hinged:
            layer=mesh.uv_layers.new(name='Sway')
            layer.data.foreach_set('uv',np.asarray(uv,dtype=np.float32).ravel())
        mesh.materials.append(mat)
        pigment=mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        pigment.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())
        mesh.update()
        scene.collection.objects.link(bpy.data.objects.new(key,mesh))
    bpy.ops.export_scene.gltf(filepath=str(world/'hearth_detail.glb'),
        export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE')


# Low, flush stone borders visually separate the turf from the plaza.
# Keep these in the decorative batch so they never interrupt movement.
for x, z, radius in TREE_BEDS:
    centre = Vector((x, .045, z))
    for j in range(24):
        a = radial(tau*(j+.023)/24)
        b = radial(tau*(j+.977)/24)
        inner, outer = radius-.135, radius+.135
        rim = [centre+a*inner, centre+b*inner, centre+b*outer, centre+a*outer]
        face(rim, ['b3a188','c3ac91','bea68d','b19a84'][j%4])
        for i in range(4):
            q, w = rim[i-1], rim[i]
            face([w,q,q-up*.12,w-up*.12], '73604d')
        if j%3 == 0:
            bush(centre+a*(radius-.39),.72,flowers)


export()
