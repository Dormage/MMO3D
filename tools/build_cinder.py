"""Second City scenery. Run blender -b --factory-startup -P tools/build_cinder.py.

Local frames use Godot axes, metres and absolute elevations. Separate objects
for high roof frames and gate ironwork let them follow their source cutaways.
"""
from collections import defaultdict
from math import cos, sin, pi, tau
from pathlib import Path
import random

import bpy
import numpy as np
from mathutils import Vector

world = Path(__file__).resolve().parents[1] / "assets/worlds/ruins2"
rng = random.Random(1416)
rand, pick = rng.uniform, rng.choice
faces = defaultdict(list)
sockets = []
owner = 'Street'
iron, soot, rust = '353443', '201e27', '964b32'
oak, cut, char = '58302b','ad7548','332226'
brass, gold, oxblood = 'b46b36','f7bd61','9c1827'
slates = ['4c4853','554751','6f6065','373747','584250']
rocks = ['736469','8b7b76','494552','605358','575563']
up = Vector((0,1,0))


def frame(x,z,angle):
    e = Vector((cos(angle),0,sin(angle)))
    v = Vector((-sin(angle),0,cos(angle)))
    center = Vector((x,0,z))
    return lambda a,h,b=0: center+e*a+v*b+up*h


def face(points, c, mat='Timber'):
    x,_,z = points[0]
    key = f'{owner}__{mat}_{int((x+220)//32)}_{int((z+220)//32)}'
    faces[key].append((points,c))


def rod(a,b,r,c,tip=None,n=6,mat='Timber'):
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


def cord(path,r,c,n=5,mat='Timber'):
    for a,b in zip(path,path[1:]):
        rod(a,b,r,c,n=n,mat=mat)


def rubble(q,s):
    a = rand(0,tau)
    p = frame(q.x,q.z,a)
    x,y,z = s*rand(.63,1.3), s*rand(.61,1.4), s*rand(.46,.79)
    foot = [p(u*x,q.y-.19,v*z) for u,v in [(1,.7),(.7,1),(-1,.93),(-.86,-1),(.89,-1)]]
    top = [q.lerp(pt,.75)+up*(rand(.65,1.1)*y+.14) for pt in foot]
    c = pick(rocks)
    for i in range(5):
        face([foot[i-1],foot[i],top[i],top[i-1]],c)
    face(top,c)


def fire(q,s=1.,kind='Flame'):
    sockets.append((kind,q,s))


def basket(q,s=1.,stand=True):
    # Twisted iron vanes catch the light above a copper-bound coal bed.
    if stand:
        for i in range(3):
            a=i*tau/3
            d=Vector((cos(a),0,sin(a)))
            rod(q+d*.4*s-up*.92*s,q-.13*s*d,.064*s,iron)
    for j,(y,r,h,t,c) in enumerate([(-.38,.16,.28,.388,soot),(-.34,.194,.075,.27,brass),
                                    (-.13,.42,.072,.44,iron),(-.055,.383,.059,.36,rust),
                                    (.235,.484,.063,.49,brass)]):
        rod(q+up*y*s,q+up*(y+h)*s,r*s,c,t*s,10)
    for i in range(10):
        a,b=i*tau/10,(i+.29)*tau/10
        d=Vector((cos(a),0,sin(a)))
        rod(q+(d*.19-up*.33)*s,q+Vector((cos(b)*.53,.428,sin(b)*.53))*s,.072*s,iron,.019*s,4)
        rod(q+d*.12*s,q+d*.29*s+up*rand(0,.085)*s,.079*s,pick(['ef4920','ffab37','ff6216']),.05*s,5,'Glow')
    fire(q,s)


def chain(a,b,sag,n):
    def link(t):
        return a.lerp(b,t)-up*(4*t*(1-t)*sag)
    for i in range(n):
        u,v=link(i/n),link((i+1)/n)
        mid=u.lerp(v,.5)
        d=(v-u)*.63
        w=d.normalized().cross(Vector((0,0,1)) if abs(d.normalized().z)<.8 else Vector((1,0,0)))
        w=(w if i%2 else d.normalized().cross(w)).normalized()*.081
        cord([mid-d,mid+w,mid+d,mid-w,mid-d],.032,rust if i%4==0 else iron,4)
    return link(.5)


def sigil(p,u,h,d,s,mat='Timber'):
    # The smuggler's eye, repeated in brass on the gate and ragged standards.
    def f(x,y):
        return p(u+x*s,h+y*s,d)
    for k in (-1,1):
        cord([f(-1,0),f(-.44,.36*k),f(0,.49*k),f(.44,.36*k),f(1,0)],s*.071,gold,5,mat)
        rod(f(0,.47*k),f(0,1.1*k),s*.153,brass,s*.01,5,mat)
        for side in (-1,1):
            rod(f(.58*side,.28*k),f(.85*side,.61*k),s*.076,gold,s*.007,5,mat)
    face([f(-.224,0),f(0,.38),f(.224,0),f(0,-.38)],'ff8423','Glow' if mat=='Timber' else mat)


def flag(p,u,h,z,w,height):
    rod(p(u-w*.63,h,z),p(u+w*.63,h,z),.083,brass)
    def pt(i,j):
        return p(u+w*(i/12-.5),h-j*height,z+.069*sin(i*1.371)+j*j*.33)
    for i in range(12):
        c=brass if i in (0,11) else pick(['7a1122','a21a27','93172b','750f1d'])
        drop=.89+rand(-.14,.09)-abs(i-6)*.035
        face([pt(i,0),pt(i+1,0),pt(i+1,.59),pt(i,.59)],c,'Rag')
        if drop>.6:
            face([pt(i,.59),pt(i+1,.59),pt(i+1,drop-.06),pt(i,drop)],c,'Rag')
        if i%3==0:
            rod(pt(i,.018),pt(i+1,.018),.067,iron)
    sigil(p,u,h-.324*height,z+.189,w*.353,'Rag')


def gate(name,x,z,ang,r,base,top):
    global owner
    owner = 'Gate_'+name+'_GT'
    p=frame(x,z,ang)
    # Splayed, layered stone ribs and the iron teeth of a ruined portcullis.
    for i in range(17):
        a,b=pi*(i+.019)/17,pi*(i+.98)/17
        def v(theta,dr,d):
            return p(cos(theta)*(r+dr),base+sin(theta)*(r+dr),d)
        height=.48+rand(-.12,.13)
        front=[v(a,.03,.24),v(b,.03,.24),v(b,height,.31),v(a,height,.31)]
        back=[v(a,.03,-.33),v(b,.03,-.33),v(b,height,-.33),v(a,height,-.33)]
        face(front,pick(rocks))
        for j in range(4):
            face([front[j-1],front[j],back[j],back[j-1]],soot)
        rod(v(a,.19,.26),v(b,.19,.26),.072,brass)
        if i in [3,5,7,9,11,13]:
            rod(v(a,.42,.26),v(a,.99,.47),.138,iron,.018,5)
    for side in (-1,1):
        x=side*(r+1.23)
        for k in range(4):
            q=p(x,.76+k*.84,.27)
            rod(q,q+up*.855,.586,pick(rocks),n=8)
        rod(p(x,4.0,.22),p(x,top-.55,.22),.27,soot,n=8)
        rod(p(x,top-1.11,0),p(x,top+.75,.32),.411,iron,.012,6)
        rod(p(x,3.8,.22),p(x,4.76,1.18),.113,iron,n=4)
        rod(p(x,4.76,0),p(x,4.76,1.31),.103,iron,n=4)
        basket(p(x,5.044,1.16),1.15,False)
        flag(p,x,top-1.37,.62,1.93,top-6.)
        chain(p(x,top-.89,.4),p(side*.59,top-1.54,.414),.75,13)
        for k in range(15):
            q=p(x+side*rand(-.48,1.59),rand(.74,.906),rand(.18,1.08))
            rubble(q,rand(.09,.31))
    h=base+r+1.54
    for side in (-1,1):
        face([p(0,h+1.6,.33),p(1.47*side,h,.36),p(0,h-1.62,.36),p(0,h,.71)],soot)
        cord([p(0,h+1.6,.39),p(1.47*side,h,.4),p(0,h-1.62,.4)],.09,rust)
    sigil(p,0,h,.74,1.03)
    owner='Street'
    for k in (-1,1):
        # Lights just outside the stairs remain visible under the arch.
        d=5.56
        foot=p(k*(r+1.13),1.02,d)
        rod(foot-up*1.09,foot+up*.85,.336,soot,.29,7)
        rod(foot+up*.42,foot+up*.51,.353,brass,n=7)
        basket(foot+up*1.09,.874,False)
        for i in range(11):
            a=rand(0,tau)
            rubble(foot+Vector((cos(a),-.25,sin(a))),rand(.094,.316))


gate('South',4.587,26.47,-.177,3.41,6.65,14.4)
gate('North',4.215,-78.31,pi+.064,3.14,6.65,13.69)
gate('East',76.45,-19.81,-1.462,2.221,5.,9.54)
gate('West',-66.47,-28.315,1.866,3.017,6.65,10.36)


def thorn(q,r,angle):
    p=frame(q.x,q.z,angle)
    for i in range(13):
        a=rand(0,tau)
        t=rand(.35,.91)*r
        x,z=cos(a),sin(a)
        stem=p(.43*x*r,q.y+t,.43*z*r)
        rod(q-up*.2,stem,.024*r,soot,.012*r,4)
        for k in range(3):
            c=pick(['a17546','894743','717340','596143','ac5131'])
            base=q.lerp(stem,rand(.25,.78))
            d=Vector((x,rand(.2,1.21),z))*.315*r
            edge=Vector((z,0,-x))*.089*r
            face([base,base+d*.5+edge,base+d,base+d*.5-edge],c)


def pyre(q,s):
    for i in range(13):
        a=tau*i/13
        d=Vector((cos(a),0,sin(a)))
        b=Vector((-sin(a),0,cos(a)))
        rubble(q+d*rand(.52,1.04)*s,rand(.15,.43)*s)
        if i%2==0:
            rod(q+d*.79*s+b*.23*s,q+up*.38*s-d*.33*s,.107*s,char,n=5)
            rod(q+d*.359*s+up*.136*s,q+up*.36*s-d*.33*s,.038*s,'ed5124',n=5,mat='Glow')
    fire(q+up*.26*s,1.24*s)


def ruin(key,x,z,angle,w,l,h):
    global owner
    owner=f'Inner_Ruins_RuinedHall_{key:02d}_GT'
    p=frame(x,z,angle)
    high=h+rand(2.15,3.54)
    # Fire travelled downwind. One gable still holds part of the roof.
    for sign in (-1,1):
        a=sign*(w-.29)
        rod(p(a,h,-l+.15),p(a,h,l-.13),.241,char,n=4)
        for k in [-l+.32,l-.3,0]:
            rod(p(a,2.49,k),p(a,h+.061,k),.21,oak,n=4)
            rod(p(a,h-1.42,k),p(a,h,k+(-1.32 if k>0 else 1.32)),.114,char,n=4)
        rod(p(a,h-.09,-l+.29),p(0,high,-l+.29),.234,char,n=4)
    rod(p(0,high,-l),p(0,high-.17,.17*l),.242,oak,.114,4)
    rod(p(-w,h,-l+.24),p(w,h,-l+.24),.186,oak,n=4)
    rod(p(0,h,-l+.24),p(0,high,-l+.24),.18,char,n=4)
    for j in range(9):
        v=l*(j*.25-1)
        for sign in (-1,1):
            t=1. if j<=4 else rand(.14,.72)
            a=p(sign*(w+.46),h-.27,v)
            b=a.lerp(p(0,high-.04*j,v),t)
            if j>4:
                b.y-=rand(.3,2.)
            rod(a,b,.159,char,.094,4)
            if j>4:
                rod(b,b+(b-a)*.126,.081,cut,.008,4)
            if j>=4: continue
            # Shingles left in ragged islands, progressively fewer at the breach.
            for course in range(6):
                if j>=3 and rand(0,1)<.7 or rand(0,1)<.12: continue
                def top(k,y):
                    return a.lerp(b,k/6)+Vector((-sin(angle)*y,.14-.014*k,cos(angle)*y))
                left=0
                for m in range(3):
                    right=(m+1)*l/12
                    c=pick(slates)
                    face([top(course-.12,left),top(course-.12,right),
                          top(course+1,right),top(course+1,left)],c)
                    left=right
    rod(p(-w,h,.03),p(w,h,.03),.203,char,n=4)
    # Fractured chimney and hanging ivy on the lee side.
    # Build into the wall, with a continuous soot-dark flue behind the bricks.
    def flue(y, r):
        return [p(w-.47+a*r,y,-l*.63+b*r) for a,b in [(-1,-1),(-1,1),(1,1),(1,-1)]]
    def course(y,top,r,c):
        a,b=flue(y,r),flue(top,r)
        for i in range(4):
            face([a[i-1],a[i],b[i],b[i-1]],c)
        face(b,c)
    course(2.42,h+2.18,.428,soot)
    for k in range(9):
        y=h-1.37+k*.39
        course(y,y+.36,.466,pick(['493639','412e31','39282f','543636','392d35']))
    course(h+1.98,h+2.22,.55,'593c3c')
    for a in [-.22,.22]:
        q=p(w-.47+a,h+2.22,-l*.63)
        rod(q,q+up*.38,.183,'492e2b',.142,8)
        rod(q+up*.33,q+up*.416,.18,'6b3f33',n=8)
        rod(q+up*.416,q+up*.425,.14,'0b090f',n=8)
    fire(p(w-.47,h+2.64,-l*.63),.743,'Smoke')
    for s in (-1,1):
        for k in range(27):
            b=p(s*(w+rand(-.15,1.13)),2.424,rand(-l,l))
            rubble(b,rand(.083,.392))
            if k%4==0: thorn(b,rand(.51,1.21),angle)
        for j in range(7):
            a=p(s*(w+.14),h,rand(-l,l))
            for k in range(rng.randint(3,10)):
                b=a+Vector((rand(-.09,.09),-.28,rand(-.11,.11)))
                rod(a,b,.035,oak,n=4)
                tip=b+Vector((rand(-.34,.34),-.15,rand(-.34,.34)))
                face([a,b+up*.07,tip],pick(['845338','665937','4f683d']))
                a=b
    if key%2==0:
        chain(p(-w,h,.3),p(w,h,.3),1.87,26)
    owner='Street'
    pyre(p(.31,2.55,l*.53),1.34)
    for k in range(7):
        a=p(rand(-w,w),2.56,rand(-l,l))
        rod(a,a+Vector((rand(-2,2),rand(.12,.7),rand(-2,2))),.137,oak,n=4)


# Width and pitch measured from the foundation and surviving joists in ruins2_keep.
for hall in [(1,41.65,-32.64,-.1807,4.18,6.37,5.84),(6,-32.92,-34.6,.2428,3.87,5.07,8.15),
             (7,-31.97,-12.44,-.3458,4.19,6.38,7.23),(8,-23.49,.79,-.7591,3.98,4.98,7.64),
             (9,-11.22,9.54,.4136+pi/2,4.18,6.62,7.51),(10,16.01,10.55,-.3158+pi/2,3.98,5.62,8.14)]:
    ruin(*hall)


def camp():
    for x,z in [(-2.6,-25),(1.6,-32.26),(10.6,-29.2),(6.4,-21.94)]:
        basket(Vector((x,3.156,z)),.932,False)
    for x,z in [(-6,-26.4),(-.5,-35.1),(-9.5,-35.6),(0,-16.1),(9,-16.6),(19,-14.6),
                (10,-35.6),(16.5,-38.1),(20.5,-23.6),(14,-28.25)]:
        q=Vector((x,5.03,z))
        fire(q,.65,'Lamp')
        rod(q-up*.18,q+up*.18,.18,'ff9012',.137,6,'Glow')
        rod(q+up*.19,q+up*.4,.26,soot,.071,7)
        rod(q-up*.19,q-up*.26,.212,rust,n=7)
    for u,z in [(3.54,-12.57),(4.46,-39.02)]:
        p=frame(u,z,.044)
        for k in (-1,1):
            a=p(5.41*k,5.48,2.97)
            b=p(5.41*k,5.48,-2.97)
            rod(b-up*3,b+up*.25,.113,char)
            rod(a-up*3,a+up*.25,.113,char)
            chain(a,b,.725,19)
            rod(a,a+up*.61,.136,brass,.012,5)
            rod(b,b+up*.61,.136,brass,.012,5)
            basket(p(k*5.36,3.32,3.65),.9)
        for j in range(21):
            x=-5.545+j*.528
            low=rand(.19,.62)
            c=pick(['802331','9e2029','53192c','6d1721'])
            face([p(x,5.45,3.02),p(x+.521,5.45,3.02),p(x+.478,5.25-low,3.02),p(x+.24,5.39-low,3.084),
                  p(x,5.19-low,3.025)],c,'Rag')
        rod(p(-5.65,5.43,3.022),p(5.63,5.43,3.022),.06,brass)
    # Customs post converted into a fenced gold exchange.
    for x in [-1.57,9.57]:
        p=frame(x,-22.87,0.)
        rod(p(0,2.44),p(0,5.25),.189,char,n=7)
        for d in [3.25,4.67,4.85]:
            rod(p(0,d),p(0,d+.1),.213,brass,n=7)
        basket(p(0,5.43),.81,False)
        flag(p,0,4.68,.22,1.06,2.16)
    fire(Vector((-28.39,3.74,10.24)),.931)
    for x,z,s in [(-20.9,-28.2,1.02),(-5.42,-.57,.82),(11.44,-4.63,.93),(27,-25,1.17),
                  (26,-42,1.36),(-18.27,-42.5,.87),(-13,-60,.98),(11,-51,1.02),(-4,-63,1.22)]:
        pyre(Vector((x,2.44,z)),s)
    # Fallen planks, iron nails and hemlock around the old cistern.
    for x,z in [(-12,-16.5),(-15,-12.),(-9,-9.6),(-19,-29),(1,-5.7),
                (29,-24),(7,-47),(-12,-38),(23,-32),(-11,-28),(31,-6),(-40,-4)]:
        p=frame(x,z,rand(0,tau))
        for i in range(4):
            q=p(rand(-1.23,.41),2.516+i*.032,i*.19)
            rod(q,p(rand(.46,1.33),q.y,i*.19+rand(-.5,.5)),.093,pick([oak,cut,char]),.087,4)
        for i in range(18):
            q=p(rand(-2,2),2.427,rand(-1,1))
            if i%3: rubble(q,rand(.09,.264))
            else: thorn(q,rand(.63,1.18),rand(0,pi))


def roadside(x,y,z,angle):
    p=frame(x,z,angle)
    # Remains of the old toll barrier. Splintered posts, chain and hanging sign.
    for j in range(6):
        u=(j-2.5)*.51
        a=p(u,y-.8)
        b=p(u+rand(-.13,.14),y+(3.87 if j==1 else rand(.62,2.7)),rand(-.38,.38))
        rod(a,b,.262,oak,.187,6)
        rod(b,b+up*rand(.25,.66),.187,cut,.013,6)
    rod(p(-1.57,y+.95,.23),p(1.68,y+.6,.23),.14,char,n=4)
    rod(p(-1.05,y+3.62),p(.99,y+3.45),.096,rust)
    flag(p,.15,y+3.49,.098,1.24,2.28)
    pyre(p(1.33,y+.02,.87),.97)
    for j in range(18):
        q=p(rand(-2.69,2.5),y-.055,rand(-1.02,1.))
        if j%2: thorn(q,rand(.5,1.47),angle)
        else: rubble(q,rand(.132,.377))


camp()
for site in [(2.6,.83,40.,1.24),(15,.13,45,-1.23),(16,.27,62,-.81),
             (-81,1.11,-44,1.17),(93,3.39,-31,-.27),(165,2.17,-40,.12),(173,1.86,-40,.01)]:
    roadside(*site)


def export():
    scene=bpy.data.scenes.new('Cinder')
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
        for pts,c in rows:
            ids=[verts.setdefault((q.x,-q.z,q.y),len(verts)) for q in pts]
            if c not in palette: palette[c]=[*(v/255. for v in bytes.fromhex(c)),1.]
            colors.extend([palette[c]]*len(ids))
            polys.append(ids)
        mesh.from_pydata(list(verts),[],polys)
        mesh.materials.append(mat)
        pigment=mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        pigment.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())
        mesh.update()
        scene.collection.objects.link(bpy.data.objects.new(key,mesh))
    bpy.ops.export_scene.gltf(filepath=str(world/'cinder_detail.glb'),
        export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE')


export()
