"""blender -b --factory-startup -P tools/build_ashkari.py
Render-only, spatially batched Ashkari Bazaar scenery. Coordinates use Godot Y up.
"""
from collections import defaultdict
from math import sin, cos, tau, pi
from pathlib import Path
import random

import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
rng = random.Random(10078)
rand, pick = rng.uniform, rng.choice
groups = defaultdict(list)
lamps = []
attachment = ''
coal, iron = '151428','343047'
bone, tooth, shadow = 'cab393','f0dcad','826865'
brass, gold, gilt = '926039','d29647','ffe097'
mint, sea, amber = '96ffe2','27beac','ffb545'
claret, silk = '782448','dd554e'
cedar, oak, ash, teal = '673432','955239','ce9355','1d796e'


def face(kind, pts, paint):
    x,y,z = pts[0]
    key = f'{attachment}{kind}_{int((x+154)//24)}_{int((z+154)//24)}'
    groups[key].append((pts,paint))


def ring(p,r,a,h=0):
    return p[0]+r*cos(a),p[1]+h,p[2]+r*sin(a)


def lathe(p,profile,n=8,kind='Carving'):
    prev = []
    for h,r,c in profile:
        rim = [ring(p,r,(i+.5)*tau/n,h) for i in range(n)]
        if prev:
            for j in range(n):
                face(kind,[prev[j-1],prev[j],rim[j],rim[j-1]],c)
        prev = rim
    face(kind,rim,c)


def tube(pts,radii,c,n=6,kind='Carving'):
    """Tapered, jointed sweep. Parallel transport keeps tight curves untwisted."""
    path = list(map(Vector,pts))
    prev = []
    for i,p in enumerate(path):
        axis = (path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        right = (right-axis*axis.dot(right)).normalized() if i else axis.orthogonal().normalized()
        up = axis.cross(right)
        r = radii[i] if isinstance(radii,list) else radii
        rim = [tuple(p+(right*cos(tau*j/n)+up*sin(tau*j/n))*r) for j in range(n)]
        paint = c[i] if isinstance(c,list) else c
        if prev:
            for j in range(n):
                face(kind,[prev[j-1],prev[j],rim[j],rim[j-1]],paint)
        else:
            face(kind,rim[::-1],paint)
        prev = rim
    face(kind,rim,paint)


def cut(pts,tip,c,kind='Carving'):
    for j in range(len(pts)):
        face(kind,[pts[j-1],pts[j],tip],c[j%len(c)] if isinstance(c,list) else c)


def jewel(x,y,z,w,h,color,kind='Glass'):
    cut([(x,y+h,z),(x+w,y,z),(x,y-h,z),(x-w,y,z)],(x,y,z+w*.56),color,kind)



def hover(p,h):
    return p[0],p[1]+h,p[2]


def export():
    scene = bpy.data.scenes.new('Ashkari')
    bpy.context.window.scene = scene
    for i,(x,y,z) in enumerate(lamps):
        socket = bpy.data.objects.new('Lantern_'+str(i),None)
        socket.location = (x,-z,y)
        scene.collection.objects.link(socket)
    mat = bpy.data.materials.new('Pigment')
    mat.use_nodes = True
    attr = mat.node_tree.nodes.new('ShaderNodeVertexColor')
    attr.layer_name = 'Paint'
    mat.node_tree.links.new(attr.outputs[0],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    palette = {}
    for key,rows in groups.items():
        mesh = bpy.data.meshes.new(key)
        verts,faces,colors = {},[],[]
        for points,c in rows:
            ids = [verts.setdefault((x,-z,h),len(verts)) for x,h,z in points]
            if c not in palette: palette[c] = [*(v/255. for v in bytes.fromhex(c)),1.]
            colors.extend([palette[c]]*len(ids))
            faces.append(ids)
        mesh.from_pydata(list(verts),[],faces)
        mesh.materials.append(mat)
        pigment = mesh.color_attributes.new(name='Paint',type='BYTE_COLOR',domain='CORNER')
        pigment.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())
        mesh.update()
        scene.collection.objects.link(bpy.data.objects.new(key,mesh))
    bpy.ops.export_scene.gltf(filepath=str(root/'assets/worlds/desert_town/ashkari_detail.glb'),
        export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE')


lapis, aqua, jade, blue = '123055','23a6a1','11707e','244b78'
saffron, burgundy, plum = 'eb7a25','9d2847','542550'
wall, ivory, umber = 'd79455','f7dfb4','764433'


def block(p,w,h,d,c,kind='Carving'):
    x,y,z = p
    a = [(x+i*w/2,y,z+k*d/2) for i,k in ((1,1),(-1,1),(-1,-1),(1,-1))]
    b = [hover(q,h) for q in a]
    for i in range(4):
        face(kind,[a[i-1],a[i],b[i],b[i-1]],c)
    face(kind,b,c)
    face(kind,a[::-1],c)


def lamp(p,r):
    lamps.append(p)
    lathe(p,[(-2.51*r,.015,gold),(-1.45*r,r*.46,gold),(-1.12*r,.96*r,brass),
             (-r,1.08*r,gold)],8)
    lathe(p,[(-r,.6*r,amber),(0,r,'ffae35'),(r,.65*r,'fff5ad')],8,'Fire')
    lathe(p,[(r,r,brass),(r*1.14,1.1*r,gold),(r*1.42,.78*r,jade),
             (r*1.73,r*.41,lapis),(2.03*r,r*.15,gilt)],8)
    for j in range(8):
        a = (j+.5)*tau/8
        tube([ring(p,r*.86,a,-r),ring(p,r*1.08,a),ring(p,r*.87,a,r)],.021,brass,4)
        jewel(*ring(p,r*1.07,a),.17*r,.53*r,jade)


def sun(x,y,z,r):
    # Pierced eight-point sun on a stepped bronze bezel.
    def edge(a,d,h):
        return x+r*d*sin(a),y+r*d*cos(a),z+r*h
    for j in range(32):
        a,b = (j-1)*tau/32,j*tau/32
        for d,e,h,k,c in [(1.02,.92,0,.1,brass),(.92,.81,.1,.11,gilt),(.81,.78,.11,.08,brass),
                           (.78,.02,.08,.08,lapis)]:
            face('Carving',[edge(a,d,h),edge(b,d,h),edge(b,e,k),edge(a,e,k)],c)
    for j in range(16):
        a = tau*j/16
        cut([edge(a-.19,.34,.1),edge(a,.95 if j%2==0 else .7,.16),
             edge(a+.19,.34,.1),edge(a,.12,.19)],edge(a,.44,.28),[gold,gilt,brass,gold])
    cut([edge(i*tau/12,.29,.26) for i in range(12)],(x,y,z+.45*r),[sea,mint,jade],'Glass')


def ribbed_dome(p,r,h,new=True):
    # Sine-profiled cupola with pinched crown and individually raised ribs.
    def arc(a,k,offset=0):
        s = r*(cos(k*pi*.5)**1.17+.09*sin(k*pi))
        return ring(p,s+offset,a,h*sin(k*pi*.5))
    for j in range(16):
        a = j*tau/16
        tube([arc(a,k/9,r*.019) for k in range(10)],r*.015,gold,5)
        if new:
            for k in range(9):
                for i in range(2):
                    b = a+i*tau/32
                    face('Enamel',[arc(b,k/9),arc(b+tau/32,k/9),arc(b+tau/32,(k+1)/9),arc(b,(k+1)/9)],
                         [jade,aqua,blue,jade][(i+j+k//4)%4])
    lathe(p,[(-.33*r,r,brass),(-.28*r,r*1.08,gold),(-.25*r,r*1.04,umber),
        (-.22*r,r*1.025,lapis),(-.069*r,r*1.025,jade),(-.034*r,r*1.064,gilt),
        (.012*r,r*1.052,brass),(.04*r,r,gold)],32)
    for j in range(32):
        a = tau*(j+.5)/32
        q = ring(p,r*1.029,a,-.147*r)
        cut([hover(q,.091*r),ring(q,r*.097,a+pi/2),hover(q,-.091*r),ring(q,r*.097,a-pi/2)],
            ring(q,r*.042,a),[gilt,gold,brass,gold])
    lathe(hover(p,h),[(-.074*r,.2*r,brass),(.026*r,.174*r,gold),(.068*r,.07*r,brass),
          (.144*r,.105*r,aqua),(.29*r,.04*r,jade),(.457*r,.009,gilt)],10)


def entry(x,y,z,r,gate):
    # The arch sits flush with its lintel. No panels cross the opening.
    def arch(a,d,h):
        return x+d*r*cos(a),y+d*r*sin(a),z+h*r
    for j in range(24):
        a,b = j*pi/24,(j+1)*pi/24
        for d,e,h,k,c in [(1.,1.047,.03,.044,gold),(1.047,1.19,.044,.03,lapis if j%2 else jade),
                          (1.19,1.244,.03,.058,ivory),(1.244,1.28,.058,-.08,wall)]:
            face('Carving',[arch(a,d,h),arch(b,d,h),arch(b,e,k),arch(a,e,k)],c)
        cut([arch(a,1.118,.05),arch((a+b)/2,1.18,.05),arch(b,1.118,.05),arch((a+b)/2,1.057,.05)],
            arch((a+b)/2,1.118,.079),[gold,gilt,brass,gold])
    for s in (-1,1):
        p = (x+s*r*1.144,0,z)
        lathe(p,[(-.11,.2*r,brass),(.15*y,.21*r,lapis),(.19*y,.179*r,gold),(.24*y,.147*r,jade),
                 (.84*y,.147*r,jade),(.87*y,.187*r,gold),(.98*y,.211*r,lapis),(y,.22*r,ivory)])
        for k in range(1,5):
            jewel(p[0],y*(.22+.125*k),z+r*.14,.072*r,.097*r,gold)
        grand = 1. if gate else .67
        stem = (x+s*(5.93 if gate else 3.14),y+r*.78,z-.18)
        end = (stem[0],stem[1]+.27,z+.9*grand)
        tube([stem,end,hover(end,.19)],.069,brass,6)
        tube([end,hover(end,-grand*.72)],.024,gold,5)
        lamp(hover(end,-grand*1.41),.36*grand)
    if gate:
        sun(x,y+r*1.185,z+.112*r,.292*r)


def pavilion():
    global attachment
    attachment = 'Court_'
    entry(.5,2.24,2.61,1.66,False)
    block((.5,6.11,1.91),6.55,.27,1.82,lapis)
    block((.5,6.36,1.91),6.64,.11,1.91,gold)
    block((.5,6.47,1.91),6.72,.16,2.03,ivory)
    for s in (-1,1):
        for x in (3.28,8.78):
            p = (.5+s*x,5.92 if x>4 else 6.56,1.94)
            lathe(p,[(-.32,.56,wall),(.06,.61,ivory),(.88,.52,wall),(1.01,.57,brass)])
            ribbed_dome(hover(p,1.12),.65,.88)
    for i in range(-5,6):
        x=.5+.496*i
        cut([(x+a*.211,6.625,2.81+b*.158) for a,b in [(1,1),(1,-1),(-1,-1),(-1,1)]],
            (x,6.99+.29*cos(i*.61),2.81),[gold,brass,gilt,gold])
    sun(.5,5.43,2.72,.623)
    # Existing main temple and flanking smaller glazed domes.
    attachment = 'Temple_'
    for p,r,h in [((17.,9.3,-9.),4.23,2.84),((18.,5.3,-1.95),1.35,1.55),
                  ((24.6,7.55,-14.1),1.5,1.5)]:
        ribbed_dome(p,r,h,False)
    attachment = ''
    for j in range(4):
        a = j*pi/2
        q = ring((.5,.774,-15.71),.61,a)
        jet(q,ring(q,.75,a),.65,.033)


def jet(start,end,peak,r):
    points = []
    for i in range(17):
        t=i/16
        q = tuple(a+(b-a)*t for a,b in zip(start,end))
        points.append(hover(q,peak*4*t*(1-t)))
    tube(points,[r*(1.12-.46*i/16) for i in range(17)],'4facbb',6,'Jet')
    for j in range(5):
        a = j*tau/5
        q=ring(end,.119,a)
        tube([hover(q,-.08),hover(q,rand(.077,.25))],[.038,.011],mint,4,'Spray')


def fountain():
    p = (0,1.129,18.5)
    lathe(p,[(.06,.512,jade),(.22,.651,gold),(.37,.45,lapis),(.54,.42,gilt),(1.39,.539,jade),
             (1.51,.831,brass),(1.623,.926,aqua),(1.71,.918,gold),(1.75,.727,lapis)],16)
    for j in range(8):
        a = j*tau/8
        top = ring(p,.88,a,1.67)
        tip = ring(p,1.29,a,1.96)
        cut([ring(p,.42,a,1.044),ring(top,.34,a+pi/2),tip,ring(top,.34,a-pi/2)],
            ring(p,1.08,a,1.53),[brass,gilt,gold,brass])
        jet(ring(p,.744,a,1.81),ring(p,2.77,a,-.047),.797,.061)
        jet(ring(p,.23,a,2.23),ring(p,.65,a,1.82),.57,.026)
        # Mosaic capstones on the octagonal lip.
        for k in range(9):
            def P(dx,d,y=.042):
                return ring(ring(p,d,a,y),dx,a+pi/2)
            x = (k-4)*.36
            face('Enamel',[P(x-.175,3.669),P(x+.175,3.669),P(x+.175,4.163),P(x-.175,4.163)],jade if k%2 else blue)
            cut([P(x,3.708),P(x+.169,3.91),P(x,4.122),P(x-.169,3.91)],P(x,3.91,.068),
                [gold,gilt,brass,gold])
        for r in [3.65,4.175]:
            tube([P(-r*.413,r),P(r*.413,r)],.038,gold,5)
    for angle in range(12):
        a=angle*tau/12
        q=ring(p,.221,a,2.59)
        cut([ring(p,.17,a,2.17),ring(q,.138,a+pi/2),ring(p,.505,a,2.89),ring(q,.138,a-pi/2)],
            ring(p,.37,a,2.58),[aqua,gold,gilt,jade])
    # Small amber lamps already have standards in the old model.
    for j in range(8):
        q = ring((0,2.866,18.5),7.24,tau*(j+.75)/8)
        lamps.append(q)
    for x,z in [(-30.35,-4.41),(-30.41,-14.71),(-30.48,-24.09),(-30.35,6.36),(-30.42,16.68),
                (-30.49,25.58),(28.99,-11.75),(29.08,-22.6),(28.94,0),(29.07,21.61),(28.98,11.26),
                (-5.31,37.35),(-5.32,41.35),(5.3,35.35),(5.31,39.35)]:
        lamps.append((x,2.62,z))


def festoon(start,end,sag,n,scheme):
    def pt(t):
        return hover(tuple(a+(b-a)*t for a,b in zip(start,end)),-4*t*(1-t)*sag)
    tube([pt(j/n) for j in range(n+1)],.024,umber,4)
    for j in range(n):
        low,high=pt((j+.098)/n),pt((j+.902)/n)
        c=scheme[j%len(scheme)]
        p=pt((j+.5)/n)
        tip=hover(p,-rand(.4,.83))
        face('Silk',[low,high,tip],c)
        face('Silk',[low,high,hover(high,-.094),hover(low,-.094)],gold)
        if j%5==2:
            tube([p,hover(p,-.64)],.018,brass,4)
            lamp(hover(p,-.94),.17)


def festival():
    # Keep the open space above the fountain clear. Swags link the two
    # octagonal awnings with the canopy poles, framing the approach.
    for s in (-1,1):
        for x,z in [(5.9,7.53),(6.1,29.011)]:
            p=(x*s,.072,z)
            lathe(p,[(-.17,.23,brass),(.39,.181,lapis),(.51,.095,gold),(4.36,.083,umber),
                     (4.39,.133,gold),(4.51,.141,jade),(4.8,.008,gold)],6)
    festoon((-5.9,4.36,7.53),(5.9,4.36,7.53),.881,19,[jade,burgundy,saffron,ivory])
    festoon((-6.1,4.36,29.011),(6.1,4.36,29.011),.937,18,[burgundy,blue,jade,saffron])
    for s in (-1,1):
        festoon((3.28*s+.5,7.29,1.94),(5.9*s,4.36,7.53),.831,11,[burgundy,ivory,blue])
        festoon((6.1*s,4.36,29.011),(s*10.4,6.27,34.),.76,10,[blue,burgundy,ivory])
        # Tiled spice jars and citrus baskets beside the stands.
        for j in range(4):
            q=(s*(6.55+.687*j),.039,8.48+.419*j)
            h=rand(.38,.887)
            lathe(q,[(0,.245,umber),(h*.41,.322,wall),(h*.92,.29,burgundy if j%2 else jade),
                   (h,.317,gold),(h+.072,.292,brass),(h+.207,.076,[saffron,'bc2529','de8c17','88ae30'][j])],11)
            for k in range(9):
                a=k*tau/9
                fruit=ring(q,rand(.093,.217),a,h+.145)
                lathe(fruit,[(-.076,.016,gold),(0,.068,saffron if j%2 else 'b94d2b'),(.058,.034,amber)],5)
    for x,z,s in [(-11.11,4.81,1),(10.88,2.39,-1),(-10.62,22.,1),(9.82,25.,-1),
                  (-24.29,-4.,1),(27.,-3.,-1),(29.4,-9.,-1),(-27.9,-12.,1)]:
        p=(x,.016,z)
        lathe(p,[(-.12,.32,umber),(.25,.57,wall),(.43,.58,saffron),(.62,.54,lapis),
                 (.69,.61,gold),(.75,.59,jade)],10)
        for i in range(17):
            a=rand(0,tau)
            top=ring(p,rand(.34,.9),a,rand(.94,1.8))
            tube([hover(p,.68),top],[.05,.021],jade,4,'Leaf')
            for k in range(4):
                t=a+k*tau/4
                cut([top,ring(top,.103,t+1.32,.081),ring(top,.264,t,.145),ring(top,.103,t-1.32,.081)],
                    ring(top,.125,t,.152),['e02b62','f77467','c11962','d85387'][i%4],'Leaf')


def gate():
    global attachment
    attachment = 'Gate_'
    entry(0,4.3,55.099,3.326,True)
    attachment = ''
    # A runner follows the nine actual tread heights of the southern gate.
    for j in range(9):
        z=54.505+j*.66
        y=.018-j*3.8/9
        for x,w,c in [(0,2.77,burgundy),(-1.431,.138,gold),(1.431,.138,gold),
                      (-1.623,.241,lapis),(1.623,.241,lapis)]:
            block((x,y-.455,z+.33),w,.455,.661,c,'Runner')
        for s in (-1,1):
            q=(4.922*s,.81-j*.42,z+.257)
            if j%4==0:
                lathe(q,[(-1.94,.377,wall),(.14,.366,brass),(.259,.404,jade),(.47,.185,gold)],8)
                lamp(hover(q,1.05),.315)
    attachment = 'Gate_'
    for s in (-1,1):
        block((s*6.35,1.4,55.1),1.2,6.12,.115,lapis)
        for k in range(6):
            jewel(s*6.35,1.94+k*.991,55.181,.404,.46,gold if k%2 else aqua)
        for x,z in [(12.3,48.712),(21.2,48.712),(5.65,37.42)]:
            block((s*x,3.56,z),.171,3.59,.138,brass)
            blade=(x*s,7.15,z+.37)
            tube([(s*x,6.2,z-.38),blade],.081,gold,6)
            tube([ring(blade,1.06,0),ring(blade,1.06,pi)],.058,brass,5)
            banner(blade,1.62,4.59,burgundy if x==12.3 else jade)
        q=(s*6.35,13.928,53.604)
        ribbed_dome(q,1.462,1.525,False)
    ribbed_dome((0,13.24,50.5),2.98,2.719,False)
    attachment = ''


def banner(p,width,h,c):
    def pt(x,v):
        return p[0]+width*x,p[1]-h*v+v**6*(abs(x)*1.31),p[2]+.16*sin(x*9+.5)*v+.01
    u=[-.5,-.443,-.4,-.23,0,.23,.4,.443,.5]
    for i in range(len(u)-1):
        for j in range(12):
            q = [pt(u[i+m],(j+n)/12) for m,n in [(0,0),(1,0),(1,1),(0,1)]]
            face('Silk',q,gold if i in (0,7) or j in (0,10) else lapis if i in (1,6) else c)
    # The crest is stitched into the pennant, moving with the same wind.
    for j in range(16):
        def tip(t):
            a=t*tau/16
            r=.34 if t%2 else .163
            x,y,z=pt(sin(a)*r,.434+cos(a)*r*width/h)
            return x,y,z+.118
        face('Silk',[tip(j),tip(j+1),(p[0],p[1]-.434*h,p[2]+.147)],gilt if j%2 else gold)


def palm(p,h,angle):
    top=ring(p,h*.12,angle,h)
    stem=[ring(p,(k/10)**2*h*.12,angle,k*h*.1) for k in range(11)]
    tube(stem,[h*(.049-.002*k) for k in range(11)],[umber,brass,umber,cedar,umber]*3,7,'Oasis')
    for j in range(14):
        a=j*2.39+angle
        u=rand(.31,.53)*h
        def arc(t):
            return ring(top,u*t,a,u*(.82*t-t*t*(.318+.064*j)))
        for k in range(7):
            t=(k+.5)/7
            center=arc(t)
            width=.151*u*sin(pi*t)**.54
            for sign in (-1,1):
                leaf=ring(center,width,a+sign*1.57,-width*.4)
                cut([arc(k/7),leaf,arc((k+1)/7),center],ring(leaf,.12*u,a,-width*.28),
                    pick(['174b43','2f7b50','769c4b','639b57','1e6955']),'Leaf')
    for i in range(6):
        lathe(ring(top,.24,i*2.4,-.165),[(-.21,.049,umber),(0,.185,wall),(.18,.081,umber)],6,'Oasis')


def trail():
    # Clusters on the verges leave both wheel tracks clear.
    for s in (-1,1):
        for i,z in enumerate([66.5,77.,89.4,103.,117.,129.,142.]):
            p=(s*(6.61+1.57*cos(i*1.19)),-4.16,z)
            h=2.26 if i%2 else 1.24
            lathe(p,[(-.86,.631,umber),(.71,.557,wall),(.85,.486,gold),(.961,.331,lapis),
                   (h-.074,.276,jade),(h+.035,.441,gold),(h+.177,.261,umber)],7,'Oasis')
            lamp(hover(p,h+.742),.281)
            for k in range(8):
                r=rand(.26,.65)
                x,_,v=ring(p,rand(.52,1.21),tau*k/8)
                lathe((x,-4.04,v),[(-.5,r,umber),(.21,r*.79,brass),(.18+r*.44,r*.41,wall)],6,'Oasis')
        for j,z in enumerate((62.5,73.46,93.,111.,137.)):
            p=(s*(10.3+rand(-.4,.91)),-4.02,z+s*rand(-2,2))
            palm(p,rand(4.5,7.36),rand(0,tau))
            for k in range(16):
                q=ring(p,rand(.6,2.1),tau*k/16)
                for i in range(6):
                    a=i*2.4
                    knee=ring(q,.39,a,.32)
                    cut([hover(q,-.37),ring(knee,.14,a+1.57),ring(q,.684,a,rand(.5,1.37)),ring(knee,.14,a-1.57)],
                        knee,pick(['728032','60743c','98a840','cd7723']),'Leaf')
        for z in [68.94,76.94,84.94,92.94]:
            p=(15.5*s,1.01 if z in (68.94,84.94) else 1.36,z)
            end=(p[0]-s*3.4,p[1]-.5,z+.02)
            tube([hover(p,-.88),hover(p,.07),end],.069,brass,5,'Oasis')
            banner((p[0]-s*1.93,p[1]-.265,z+.06),2.91,3.84,burgundy if z<80 else jade)
    # Eroded mesas beyond the playable dunes, layered ochre strata.
    for i in range(70):
        a=tau*i/70
        dist=rand(156.,201.)
        p=(cos(a)*dist,-9.,sin(a)*dist+46.)
        height=rand(13.,42.)
        size=rand(7.,23.)
        for k in range(3):
            q=ring(p,rand(0,16),k*2.401)
            h=height*(1.-k*.232)
            r=size*(1.-k*.18)
            lathe(q,[(0,r*1.44,wall),(.36*h,r*.87,umber),(.48*h,r*.79,'ad5736'),
                (.53*h,r*.69,'d07943'),(.74*h,r*.6,'9e4c3b'),(.84*h,r*.57,'b65d34'),
                (.917*h,r*.63,'d9793b'),(h,r*.46,'e48d4b')],7,'Mesa')


def lanes():
    # Above the alleys, alternate little strings of festival lights with the
    # bigger silk swags at the entrance. Ends mount on the house walls.
    for a,b in [((-32.7,5.32,-6.),(-21.,4.61,-6.)),((-33.7,5.27,8.),(-29.5,4.32,8.)),
                ((23.7,5.18,5.),(33.7,5.21,5.)),((22.2,4.89,15.2),(33.96,4.74,15.2)),
                ((-6.8,5.67,39.6),(6.8,5.67,39.6)),((-17.,5.42,-20.56),(-17.,5.05,-9.6)),
                ((-16.,4.47,10.),(-16.,4.74,14.4))]:
        for pole in (a,b):
            # Integrated hooks and carved posts at the ends of the line.
            tube([(pole[0],-.08,pole[2]),pole,hover(pole,.35)],.103,umber,6)
            lathe(hover(pole,.271),[(0,.15,jade),(.144,.163,gold),(.37,.011,brass)],6)
        festoon(a,b,.814,12,[jade,saffron,ivory,burgundy,blue])
    # Gold-rimmed lamp brackets on the inside of the southern towers.
    for x,z in [(-5.41,40.),(5.41,40.),(-4.,46.),(4.,46.),(-3.2,51.8),(3.2,51.8)]:
        point = (x*.91,3.3,z)
        tube([(x,-.06,z),(x,3.55,z),hover(point,.75),hover(point,.56)],.084,brass,5)
        lamp(point,.311)


pavilion()
fountain()
festival()
gate()
trail()
lanes()
export()
