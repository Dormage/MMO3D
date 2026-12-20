"""Run python3 tools/sobioor_fields.py, then blender -b --factory-startup -P tools/build_sunfall.py.
Render-only, spatially batched Sobioor scenery. Coordinates use Godot Y up.
"""
from collections import defaultdict
from math import sin, cos, tau, pi
from pathlib import Path
import random

import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sites = np.load(root/'art/sobioor/sites.npz')
mask, heat = sites['mask'], sites['heat']
rng = random.Random(9259)
rand, pick = rng.uniform, rng.choice
groups = defaultdict(list)
coal, iron = '171525','302d42'
bone, tooth, shadow = 'cab393','f0dcad','826865'
brass, gold, gilt = '926039','d29647','ffe097'
mint, sea, amber = '96ffe2','27beac','ffb545'
claret, silk = '702340','b53947'


def face(kind, pts, paint):
    x,y,z = pts[0]
    key = f'{kind}_{int((x+154)//36)}_{int((z+154)//36)}'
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



def level(x,z):
    ramp = max(0,min(1,(9-abs(x-42))/5))
    return 3*max(0,min(1,(x-9)/7,(-15-z)/(7+7*ramp)))


def court():
    # A relief mosaic of the winged skull. Low layers clear the original floor.
    def p(x,z,y):
        return (-31+x,y,20+z)

    def tile(shape,h,paint,kind='Carving'):
        face(kind,[p(x,z,h) for x,z in shape],paint)

    for i in range(64):
        a,b = (i-.5)*tau/64,(i+.5)*tau/64
        def spoke(u,r):
            return cos(u)*r,sin(u)*r
        for r,s,c in [(.001,5.75,pick(['231832','24192d','261b30'])),(5.75,5.89,brass),
                      (5.89,6.99,pick(['363042','302435'])),(6.99,7.09,gold),
                      (7.09,7.51,pick(['1f1629','27192d'])),(7.51,7.64,gilt)]:
            tile([spoke(a,r),spoke(a,s),spoke(b,s),spoke(b,r)],.122,c)
        tile([spoke(a+.009,6.9),spoke(b-.009,6.9),spoke((a+b)/2,6 if i%4==0 else 6.58)],.131,gold)
        if i%4==0:
            tile([spoke(a+.019,6.35),spoke((a+b)/2,6.61),spoke(b-.019,6.35),spoke((a+b)/2,6.06)],.143,sea,'Glass')
    for s in (-1,1):
        def half(shape,y,c,kind='Carving'):
            tile([(s*x,z) for x,z in shape],y,c,kind)
        # Inlaid flight feathers, segmented horns, brow, cheek bones and canines.
        for j in range(8):
            dx = .37*max(0,j-3)
            z = -2.95+.76*j
            target = 5.84-(z*.24)**2-dx
            half([(1.44,z*.59),(target-.95,z+.12),(target,z-.52),(target-.52,z+.44),
                  (target-1,z+.72),(1.44,z*.59+.33)],.14,brass)
            half([(1.8,z*.59+.12),(target-.99,z+.26),(target-.33,z-.10),
                  (target-1,z+.54)],.149,sea if j%2 else gold)
        half([(1.65,-1.01),(3.3,-1.95),(3.71,-3.35),(3.12,-4.74),(2.84,-3.29),(1.07,-2.36)],.153,brass)
        half([(1.91,-1.55),(3.19,-2.28),(3.56,-3.34),(3.15,-4.42),(3,-3.09),(1.49,-2.3)],.159,tooth)
        half([(0,-3.25),(1.52,-2.85),(2.38,-1.62),(2.15,.85),(1.37,1.53),
              (1.29,2.54),(.24,2.89),(0,2.32)],.166,shadow)
        half([(0,-3.24),(1.48,-2.69),(2.1,-1.57),(1.86,-.56),(.31,.17),(0,-.58)],.175,bone)
        half([(.37,-.41),(1.99,-1.29),(1.78,.41),(.76,.67),(.31,.31)],.184,coal)
        half([(.54,-.22),(1.73,-.84),(1.39,.14),(.77,.21)],.189,mint,'Glass')
        half([(1.49,.62),(2.19,.07),(2,.97),(1.11,1.66),(1.29,1.96),(.03,1.91),(.03,1.42),(.37,.79)],.19,bone)
        half([(1.01,1.91),(1.55,1.36),(1.38,2.99),(.91,3.98)],.194,tooth)
        for j in range(2):
            u = .09+.43*j
            half([(u,2.03),(u+.38,2.05),(u+.18,2.96)],.196,tooth)
    for r,y,c,k in [(1.32,.201,brass,'Carving'),(1.11,.212,gilt,'Carving'),(.79,.223,sea,'Glass')]:
        tile([(0,-3-r*1.52),(r*.72,-3),(0,-3+r*1.52),(-r*.72,-3)],y,c,k)
    tile([(0,-3.61),(.17,-3),(0,-2.31),(-.17,-3)],.23,coal)


def eclipse():
    # Hanging orrery. Its two axes counter-rotate around the eclipsed sun.
    x,y,z = -41.5,4,-44
    lathe((x,y,z),[(sin(a*pi/16)*1.69,max(.012,cos(a*pi/16)*1.69),coal)
                   for a in range(-8,9)],32,'Eclipse')
    for j in (-1,1):
        k = 'Zenith' if j==1 else 'Nadir'
        r = 2.45+j*.28
        def pt(a,d=0):
            return x+cos(a)*(r+d),y+sin(a)*(r+d)*.83,z+j*sin(a)*(r+d)*.558
        tube([pt(i*tau/56) for i in range(57)],.065,gold,6,k)
        for i in range(12):
            a = i*tau/12
            cut([pt(a-.093),pt(a,.19),pt(a+.093),pt(a,-.21)],
                (pt(a)[0],pt(a)[1]+.06,pt(a)[2]+.18),[brass,gilt,gold,amber],k)
            if i%3==0:
                tube([pt(a,.14),pt(a,.43),pt(a,.71)],[.05,.17,.012],[gold,sea,mint],5,k)
    for i in range(15):
        a = i*tau/15
        p = ring((x,.2,z),3.11,a)
        tube([p,ring(p,.26,a,.81),ring(p,.37,a,rand(1.21,2.13))],[.34,.21,.01],[iron,coal,brass],5)


def lamp(x,y,z):
    lathe((x,y,z),[(-.41,.016,gold),(-.22,.215,brass),(-.19,.205,gilt),
                   (.18,.205,amber),(.24,.24,gold),(.37,.059,brass)],6)
    lathe((x,y,z),[(-.2,.213,amber),(.165,.214,'ffbf4a')],6,'Glass')
    for i in range(6):
        tube([ring((x,y,z),.22,(i+.5)*tau/6,h) for h in (-.22,.19)],.019,brass,4)


def gate(x,z,h):
    y = h*.66+.96
    def panel(shape,depth,c):
        face('Carving',[(x+u,y+v,z+depth) for u,v in shape],c)
    for s in (-1,1):
        tube([(x+s*4.52,y+.13,z),(x+s*4.52,y+.45,z),(x+s*4.81,y+.85,z)],
             [.25,.17,.012],gold)
        panel([(s*u,v) for u,v in [(0,0),(1.77,.57),(4.36,.63),(3.13,-.25),(0,-.73)]],.835,iron)
        for i in range(9):
            u = .63+i*.331
            v = .13+.055*i
            panel([(s*u,v),(s*(u+.3),v+.04),(s*(u+1.04),v-.66),
                   (s*(u+.53),v-.79)],.88,gold if i%2 else brass)
            panel([(s*(u+.08),v-.02),(s*(u+.25),v),(s*(u+.77),v-.61)],.91,sea if i%2 else gilt)
        tube([(x+s*.61,y+.35,z+.94),(x+s*2,y+.68,z+.94),(x+s*4.34,y+.68,z+.94)],
             [.13,.12,.02],gold)
        u = x+2.67*s
        tube([(u,y-.18,z+.97),(u,y-2.22,z+.97)],.03,brass,5)
        lamp(u,y-2.52,z+.97)
        for i in range(3):
            jewel(x+s*(i+1)*.84,y-1.42+i*.12,z+.83,.125,.23,gold,'Cloth')
    tube([(x,y,z+.68),(x,y,z+.99),(x,y,z+1.08)],[1.27,1.11,.98],[brass,brass,gilt],24)
    tube([(x,y,z+1.09),(x,y,z+1.14)],[.92,.88],iron,24)
    jewel(x,y,z+1.16,.65,.83,sea)
    jewel(x,y,z+1.54,.18,.51,gilt,'Carving')


def needle(x,z,h):
    y = level(x,z)
    for t in (.18,.22,.746):
        r = (.163-.11*(t-.15))*h
        lathe((x,y+h*t,z),[(0,r,brass),(.08,r,gold),(.122,r*.96,brass)],4)
    for s in (-1,1):
        tube([(x+s*h*.049,y+h*.223,z+h*.106),(x+s*h*.039,y+h*.733,z+h*.073)],h*.007,gold,4)
    jewel(x,y+h*.288,z+h*.108,h*.029,h*.053,gilt,'Carving')


def necropolis():
    for x,z in sites['tombs']:
        y = level(x,z)
        for s in (-1,1):
            lathe((x+s*.694,y,z+.831),[(.39,.152,brass),(.65,.145,gold),(.75,.11,brass),
                  (2.43,.123,iron),(2.62,.16,gold),(2.69,.16,gilt)])
        tube([(x,y+1.79,z+.96),(x,y+1.79,z+1.05)],[.47,.408],gold,12)
        jewel(x,y+1.74,z+1.073,.31,.52,iron,'Carving')
        jewel(x,y+1.74,z+1.263,.109,.254,sea)
        for u in range(-4,5):
            jewel(x+u*.195,y+2.86,z+1.01,.087,.133,brass,'Carving')
    for i in range(6):
        for s in (-1,1):
            def rib(t):
                return (-4+s*(5+3*sin(t*pi)-3*t),6*t*(1-.067*i),-54+i*2.7+t)
            for t in (.15,.19,.52,.56):
                tube([rib(t-.014),rib(t+.014)],.662-.6*t,gold if t in (.15,.52) else brass,8)
            if i%2==0:
                x,y,z = rib(.86)
                tube([(x,y,z),(x,y-1.18,z)],.028,iron)
                lamp(x,y-1.43,z)


def camp(x,z):
    # Woven medallion rug leading out from the stall.
    def rug(y,points,c):
        face('Carving',[(x+u,.026+y,z+v+2.87) for u,v in points],c)
    for i,c in enumerate([iron,gold,claret,brass,'125560']):
        w,d = 2.85-.114*i,1.58-.113*i
        rug(i*.006,[(-w,-d),(w,-d),(w,d),(-w,d)],c)
    for i in (-1,0,1):
        for j,c in enumerate([gilt,claret,brass,iron,sea]):
            r = (.93-.165*j)*(1 if i==0 else .7)
            rug(.03+j*.007,[(i*1.52+r*cos(t*tau/4),r*sin(t*tau/4)) for t in range(4)],c)
    for s in (-1,1):
        for i in range(-17,18):
            u = .16*i
            rug(.005,[(u,1.58*s),(u+.08,1.58*s),(u+.04,1.77*s)],bone if i%3 else claret)
        for side in (-1,1):
            u,v = x+s*3,z+side*2
            for y in (.16,.4,2.77,3.54):
                lathe((u,y,v),[(0,.158,gold),(.109,.158,gold)])
        tube([(x+s*2.37,3.1,z+2.39),(x+s*2.37,2.54,z+2.39)],.027,brass)
        lamp(x+s*2.37,2.24,z+2.39)
    for i in range(10):
        u = x+i*.6-2.7
        jewel(u,3.22,z+2.41,.2,.16,brass if i%3==0 else gilt,'Carving')
        face('Cloth',[(u-.28,3.07,z+2.41),(u+.28,3.07,z+2.41),(u,2.69+abs(i-4.5)*.046,z+2.45)],gold)
        for a,b,c in [(0,.26,brass),(.26,.34,gilt),(1.6,1.89,brass),(1.89,1.95,gilt)]:
            face('Carving',[(u+t,4.728-q*.545,z+q) for t,q in [(-.3,a),(.3,a),(.3,b),(-.3,b)]],c)
        for j in range(4):
            q = .52+j*.27
            face('Carving',[(u+t,4.745-v*.545,z+v) for t,v in [(0,q-.12),(.15,q),(0,q+.12),(-.15,q)]],
                 silk if i%3==0 else gold)


def ruin(x,z,a):
    def p(u,y,v):
        return x+u*cos(a)-v*sin(a),level(x,z)+y,z+v*cos(a)+u*sin(a)
    for s in (-1,1):
        u = s*1.78
        tube([p(u,2.91,3.5),p(u,2.91,4.11)],.109,brass)
        tube([p(u,2.95,4),p(u,2.37,4)],.023,iron)
        lamp(*p(u,2.09,4))
    # Sun-bleached strips snagged on the broken rafters.
    for i in range(14):
        u = -3.69+i*.166
        d = rand(1.42,2.43)
        stops = [(-2.87,3.63),(-2,3.38),(-1,3.41),(.2,3.19),(1.,3.4),(d,3.36)]
        for j in range(1,len(stops)):
            shape = [p(u+du,h,v) for du,(v,h) in [(0,stops[j-1]),(.166,stops[j-1]),(.166,stops[j]),(0,stops[j])]]
            face('Cloth',shape,brass if i%5==1 else (claret if i%2==0 else silk))
        face('Cloth',[p(u,3.36,d),p(u+.166,3.36,d),p(u+.08,rand(1.36,2.99),d+.27)],claret)
    for i in range(-7,8):
        u = .206*i
        face('Carving',[p(u-.089,2.96,3.58),p(u,3.071,3.58),p(u+.089,2.96,3.58),p(u,2.81,3.58)],gold)


def wilderness():
    # Desert stalks, stippled agaves and buds. Keep lanes, inclines and the lava clear.
    for x,z,y in sites['cacti']:
        for j in range(6):
            a = j*tau/6
            foot = (x,y+.118,z)
            cut([foot,ring(foot,.145,a-.58,.111),ring(foot,.145,a+.58,.111)],
                ring(foot,.214,a,.23),[silk,'ff8352','eb3a35'],'Scrub')
        lathe((x,y+.158,z),[(0,.128,gold),(.17,.067,amber)],5,'Scrub')
    for i in range(1050):
        x,z = rand(-60,60),rand(-60,60)
        for j in range(rng.randint(2,5)):
            u,v = x+rand(-1.5,1.5),z+rand(-1.5,1.5)
            a,b = int((v+64)*4),int((u+64)*4)
            h = level(u,v)
            if mask[a,b]>.28 or heat[a,b]>.41 or .001<h<2.999:
                continue
            p = (u,h-.046,v)
            r = rand(.13,.41)
            if j%2:
                cut([ring(p,r*rand(.66,1.16),k*tau/5) for k in range(5)],
                    ring(p,r*.33,rand(0,tau),r*rand(.42,.91)),['ad5c48','d48253','793831'],'Scrub')
                continue
            lush = i%5==0
            for k in range(10 if lush else 7):
                angle = k*2.41+rand(-.21,.21)
                d = rand(.62,1.85)*r
                mid = ring(p,r*.49,angle,d*.68)
                width = r*(.265 if lush else .121)
                tip = ring(p,r*rand(.6,1.55),angle,d)
                edge = [ring(mid,width,angle+s*pi/2) for s in (-1,1)]
                if lush:
                    cut([p,edge[0],tip,edge[1]],ring(mid,r*.25,angle),['205457','58976a','a3b765','517869'],'Scrub')
                else:
                    face('Scrub',[p,edge[0],tip,edge[1]],pick(['a4502e','cd7a38','f3bf52','bf7b35']))



def sentinel(x,z,a,h):
    """Eroded gate guardians. Local +Z points into the canyon."""
    def at(u,y,v):
        return x+u*cos(a)-v*sin(a),h+y,z+v*cos(a)+u*sin(a)
    def plate(pts,paint,kind='Backdrop'):
        face(kind,[at(*p) for p in pts],paint)
    def slab(w,d,y,top,c):
        lo = [at(u*w,y,v*d) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        hi = [(u,h+top,v) for u,_,v in lo]
        face('Backdrop',hi,c)
        for j in range(4):
            face('Backdrop',[lo[j-1],lo[j],hi[j],hi[j-1]],c)
    blue = '222036'
    lapis = '31314c'
    slab(6.6,5.1,-h-2,1.3,'78382f')
    slab(5.8,4.6,1.3,1.84,'b85532')
    slab(5.3,4,1.84,3.8,blue)
    slab(5.5,4.25,3.78,4.13,gold)
    slab(5.26,4,4.13,4.51,brass)
    # Shoulders, mantle, headdress and head.
    for y,r,t,d,c in [(4.5,6,6,5.5,blue),(5.5,6,3,7.7,lapis),(7.7,2.95,2.67,8.06,gold),
                      (8,2.63,2.7,10,blue),(9,2.49,3.2,12.81,blue),(12.8,3.19,2.22,14.7,lapis)]:
        lathe((x,h+y,z),[(0,r,c),(d-y,t,c)],10,'Backdrop')
    for s in (-1,1):
        for j in range(5):
            def mantle(t):
                return [(s*2.33,13.43-t*.41,1.7),(s*(4.68-t*.35),7.68,2.36),
                        (s*(4.99-t*.41),5.46,4.3),(s*2.04,6.42,4.37)]
            path = mantle(j*.94)
            tube([at(*p) for p in path],[.52,.62,.47,.29],brass if j%2==0 else lapis,5,'Backdrop')
        # High ears with gilded tips and a heavy, angular brow.
        tube([at(s*1.78,13.32,.07),at(s*2.48,15.61,-.4),at(s*2.94,18.05,-.89),
              at(s*3.1,19.1,-1.)],[1.13,1.04,.36,.025],[blue,blue,lapis,gold],6,'Backdrop')
        plate([(s*1.37,14.21,.91),(s*2.97,15.02,.68),(s*2.83,17.78,-.31)],brass)
        tube([at(s*.37,11.82,3.06),at(s*2.29,12.84,2.01),at(s*3.47,12.49,1.13)],
             [.32,.58,.09],[gold,brass,gold],5,'Backdrop')
        plate([(s*.55,11.4,3.06),(s*2.13,12.31,2.25),(s*1.62,11.31,2.65)],mint,'Glass')
        tube([at(s*1.21,6.43,4.47),at(s*3.89,6.91,3.56),at(s*4.86,7,1.74)],
             [.21,.27,.25],gold,6,'Backdrop')
    tube([at(0,11.33,1.85),at(0,10.4,4.16),at(0,10.45,5.55)],
         [1.71,1.19,.78],[blue,lapis,blue],7,'Backdrop')
    tube([at(0,10.22,5.41),at(0,10.75,5.59),at(0,10.87,5.59)],[.56,.86,.61],coal,6,'Backdrop')
    for y,v,r in [(13.61,3.05,1.61),(6.31,5.28,1.51),(2.81,4.06,.87)]:
        for i,c in enumerate([gold,blue,sea]):
            w = r*(1-.22*i)
            plate([(u,y+d,v+i*.13) for u,d in [(0,w),(.72*w,0),(0,-w),(-.72*w,0)]],
                  c,'Glass' if c==sea else 'Backdrop')



def mesas():
    # A distant shelf and eroded towers, entirely beyond the playable area.
    for j in range(4):
        angle = j*pi/2
        def at(x,d,h):
            return x*cos(angle)-d*sin(angle),h,x*sin(angle)+d*cos(angle)
        face('Backdrop',[at(-r*s,r,-1.7) for r,s in [(124,1),(244,1),(244,-1),(124,-1)]],'a9573b')
        for d in (134,149,176):
            for i in range(-d,d,5 if d==134 else 12):
                h = rand(3,min(34,d-123))
                cap = pick([.05,.29,.49,.63])
                lean = rand(-.13,.13)*h
                if d==134 and j==2 and min(abs(i-v) for v in [-7,15,42]) < 8:
                    continue
                r = min(rand(3,14),(d-127)*.86)
                p = at(i+rand(-2,2),d+rand(0,7),-3)
                prev = []
                n = rng.randint(6,10)
                radii = [r*rand(.65,1.12) for k in range(n)]
                for t,w,c in [(0,1,iron),(.38,.93,'843f38'),(.52,.72,'b75636'),(.8,.71,'a74233'),
                              (.82,.74,'d68964'),(.95,.33+cap*.52,'a8553e'),(1,cap,'e89552')]:
                    layer = [ring((p[0]+lean*t,p[1],p[2]),radii[k]*w,k*tau/n,t*h+rand(-.52,.52)) for k in range(n)]
                    if prev:
                        for k in range(n):
                            face('Backdrop',[prev[k-1],prev[k],layer[k],layer[k-1]],c)
                    prev = layer
                face('Backdrop',layer,c)
        for i in range(-125,126):
            p = at(i,rand(124.5,125.9),-.11)
            r = rand(.48,1.83)
            cut([ring(p,r,k*tau/5) for k in range(5)],at(i+rand(-2,2),127,r*rand(.8,2.5)),
                ['732b36','ca6137','bd573e','793138'],'Backdrop')


def export():
    scene = bpy.data.scenes.new('Sunfall')
    bpy.context.window.scene = scene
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
    bpy.ops.export_scene.gltf(filepath=str(root/'assets/worlds/sobioor/sunfall_detail.glb'),
        export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE')


court()
eclipse()
necropolis()
for x,z,h in [(-4,-57,9),(-31,5,7),(20,58,7)]:
    gate(x,z,h)
    for side in (-1,1):
        needle(x+side*4,z,h)
for x,z in [(-45,5),(-17,5),(-45,34),(-17,34),(-50,-53),(-33,-53),(-50,-36),
            (-33,-36),(21,30),(37,22),(40,-44),(-55,-19),(-37,-16),(-24,-15)]:
    needle(x,z,7 if x in (-45,-17) else 4.7)
for x,z in [(34,24),(34,30),(16,40),(24,40),(16,50),(24,50)]:
    needle(x,z,3)
camp(30,20)
camp(-54,-16)
for building in [(44,21,-.37),(10,13,.53),(-49,-2,-.23),(-23,47,.21),(30,-44,-.61),(-26,-32,.41)]:
    ruin(*building)
wilderness()
mesas()
for side in (-1,1):
    sentinel(-4+side*11,-131,side*.11,5)
    sentinel(131,-27+side*12,pi*.5+side*.12,6)
sentinel(-42,-132,.0,6)
sentinel(-132,-15,-pi*.5,4)

def ashwater():
    # Clusters of fractured glass along the waterline break up the bank.
    for i in range(91):
        z=rand(-121,121)
        if min(abs(z-j) for j in (-76,0,76))<7:
            continue
        side=pick([-1,1])
        x=-87+7*sin(z*.069)+3*sin(z*.149)+side*(4.7+1.3*cos(z*.17)+.6*sin(z*.37))
        for j in range(6):
            r=rand(.3,1.22)
            p=(x+rand(-1.3,1.3),-.22,z+rand(-1.3,1.3))
            cut([ring(p,r,k*tau/5) for k in range(5)],
                ring(p,r*.66,rand(0,tau),r*rand(.8,2.4)),
                [coal,'412637',iron,'803537','aa4426'])
    for i,(u,v) in enumerate([(-41,-94),(92,-72),(75,87),(-33,95)]):
        for x,z,h in [(u-8,v-7,4.6+i*.43),(u+7,v-9,3.8)]:
            lathe((x,h,z),[(0,2.1,brass),(.21,2.1,gold),(.29,1.97,gilt)],16)
            for s in (-1,1):
                lamp(x+1.91*s,2.34,z+4.57)
                for k in range(4):
                    p=(x+s*rand(2.4,3.7),0,z+rand(3.1,5.2))
                    r=rand(.24,.43)
                    lathe(p,[(0,r*.6,brass),(.42,r,'ad5437'),(.67,r*.6,'cf7442'),
                             (.74,r*.53,gold),(.75,r*.4,coal)])
            for j in range(12):
                a=x-2.28+j*.38
                face('Cloth',[(a,2.83,z+4.94),(a+.38,2.83,z+4.94),(a+.19,2.43,z+4.94)],
                     silk if j%2 else gilt)
        # Sagging strings of market flags between parapets.
        def line(t):
            return (u-5+t*9,4.1-3.1*t*(1-t),v-5-t*2)
        tube([line(k/16) for k in range(17)],.036,brass,4)
        for k in range(15):
            x,h,z=line((k+.5)/15)
            face('Cloth',[line(k/15),line((k+1)/15),(x,h-.86,z)],(silk,mint,gilt)[k%3])
        for j in range(70):
            a=rand(0,tau)
            p=ring((u,-.03,v),rand(13.5,18.5),a)
            for k in range(8):
                d=rand(.27,.96)
                tip=ring(p,d*.74,k*2.4,d)
                cut([p,ring(p,.18,k*2.4+.9,.21),ring(p,.18,k*2.4-.9,.21)],
                    tip,['22665b','5b984e','c9b859'],'Scrub')

ashwater()
export()
