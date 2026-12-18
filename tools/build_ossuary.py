"""Run python3 tools/ossuary_fields.py, then blender -b --factory-startup -P tools/build_ossuary.py.
Render-only, spatially batched Graveyard scenery. Coordinates use Godot Y up.
"""
from collections import defaultdict
from math import sin, cos, tau, pi
from pathlib import Path
import random

import bpy
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sites = np.load(root/'art/graveyard/placement.npz')
terrain, shore, road = (sites[k] for k in ('height','shore','road'))
rng = random.Random(9259)
rand, pick = rng.uniform, rng.choice
groups = defaultdict(list)
coal, iron, slate, silver = '171525','302d42','565269','9090a2'
bone, tooth, shadow = 'cab393','f0dcad','826865'
brass, gold, gilt = '926039','d29647','ffe097'
mint, sea, amber = '96ffe2','27beac','ffb545'
claret, silk = '702340','b53947'
leaves = ['3a6371','709276','416f63','375463','488678']


def face(kind, pts, paint):
    x,y,z = pts[0]
    key = f'{kind}_{int((x+154)//36)}_{int((z+154)//36)}'
    groups[key].append((pts,paint))


def ring(p,r,a,h=0):
    return p[0]+r*cos(a),p[1]+h,p[2]+r*sin(a)


def lathe(p,profile,n=8,kind='Carving'):
    prev = []
    for h,r,c in profile:
        rim = [ring(p,r,i*tau/n,h) for i in range(n)]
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


def fire(p,size):
    x,y,z=p
    for i in range(5):
        a=i*tau/5
        r=size*(.39 if i else .04)
        h=size*(rand(.61,1.15) if i else 1.65)
        tube([ring(p,r,a),ring(p,r,a,h*.38),ring(p,r*.4,a,h*.75),ring(p,r*.9,a+.75,h)],
             [size*.2,size*.31,size*.14,.009],['287578',sea,mint,'e1ffc1'],5,'Wisp')


def candles(x,y,z,count=6):
    for i in range(count):
        u,_,v=ring((x,y,z),rand(.02,.42),i*2.4)
        h,r=rand(.14,.46),rand(.045,.091)
        lathe((u,y,v),[(-.08,r,shadow),(h,r,bone)],6)
        lathe((u,y+h,v),[(0,.015,amber),(.062,.056,gilt),(.175,.006,amber)],5,'Wick')


def chain(a,b,drop):
    n=max(6,int((Vector(a)-Vector(b)).length*5))
    pts=[]
    for j in range(n+1):
        t=j/n
        p=Vector(a).lerp(Vector(b),t)
        p.y-=4*t*(1-t)*drop
        pts.append(tuple(p))
        if j%2==0:
            lathe(p,[(-.07,.037,brass),(.012,.065,gold),(.07,.04,brass)],5)
    tube(pts,.032,iron,4)


def banner(x,y,z,w,h):
    # Split pennant with the same eight-point gold device as the roads.
    def b(u,v,d=0):
        return x+u*w,y-v*h,z+.054*sin(7.*u+v*3)+.19*v+d
    tube([(x-w*1.24,y,z),(x+w*1.24,y,z)],.069,gold)
    for i in range(12):
        u=i/6-1
        v=(i+1)/6-1
        levels=[0,.09,.43,.69]
        def tip(t):
            return 1-abs(t)*.24-(.108 if .31<abs(t)<.85 else 0)
        for j,t in enumerate(levels):
            f=levels[j+1] if j<3 else tip(u)
            g=levels[j+1] if j<3 else tip(v)
            face('Silk',[b(u,t),b(v,t),b(v,g),b(u,f)],gold if j==0 or i in [0,11] else claret if i%4==0 else silk)
        if i%3==0:
            tube([b(u,.01,.04),b(u,.12,.04)],.048,gold)
    for i in range(8):
        a=i*tau/8
        def spoke(a,r): return b(r*cos(a),.405+r*sin(a)*w/h,.148)
        face('Silk',[spoke(a-.4,.246),spoke(a,.65 if i%2==0 else .44),spoke(a+.4,.246),spoke(a,.14)],gilt)


def king():
    # The face is tilted toward the gameplay camera. Rings define the skull
    # volume behind hand-cut socket rims, inset jade iris and temple ridges.
    def k(x,y,d):
        return 43+x,2.52+y*.819+d*.574,-31+d*.819-y*.574
    prev=[]
    for y,w,r,c in [(-3.,.97,1.,shadow),(-2.04,1.36,1.54,shadow),(-1.06,1.65,1.65,bone),
                     (-.46,2.14,1.87,shadow),(.46,2.22,1.98,bone),(1.54,2.07,1.7,bone),
                     (2.18,1.35,1.12,shadow),(2.32,.11,.09,coal)]:
        row=[k(w*cos(tau*j/18),y,r*sin(tau*j/18)) for j in range(18)]
        if prev:
            for i in range(18):
                face('Carving',[prev[i-1],prev[i],row[i],row[i-1]],c)
        prev=row
    for s in [-1,1]:
        def panel(outline,tip,colors,layer='Carving'):
            cut([k(s*x,y,z) for x,y,z in outline],k(s*tip[0],*tip[1:]),colors,layer)
        panel([(.02,.35,2.15),(.18,1.42,1.65),(1.73,1.35,1.36),(2.13,.6,1.28),
               (1.52,.62,1.99),(.57,.17,2.29)],(.88,.84,2.24),[bone,bone,tooth,bone,shadow,shadow])
        socket=[(.22,.03,2.28),(.86,.43,2.23),(1.74,.72,1.94),(1.92,.17,1.69),
                (1.51,-.47,1.96),(.69,-.61,2.18),(.37,-.42,2.24)]
        panel(socket,(1.,-.06,2.01),'100e1d')
        panel([(.45,-.04,2.22),(1.57,.39,2.01),(1.28,-.16,2.09),(.89,-.29,2.21)],
              (1.,.04,2.41),[sea,mint,'33fff2',sea],'Glass')
        tube([k(s*.17,.14,2.32),k(s*.84,.51,2.34),k(s*1.63,.8,2.),k(s*2.52,1.07,1.51)],
             [.1,.254,.32,.014],[shadow,bone,tooth,bone],6)
        tube([k(s*.51,-.61,2.13),k(s*1.13,-.65,2.08),k(s*1.95,-.35,1.63),k(s*2.31,.53,.88)],
             [.11,.213,.38,.085],[shadow,bone,bone,shadow])
        tube([k(s*1.92,-.42,1.72),k(s*1.63,-1.23,1.55),k(s*1.12,-2.16,1.66)],
             [.28,.17,.33],shadow)
        panel([(.0,.37,2.37),(.33,.04,2.3),(.64,-.81,2.29),(.34,-1.01,2.36),
               (.1,-.38,2.56)],(.23,-.33,2.62),[tooth,bone,bone,shadow,shadow])
        panel([(.0,-.2,2.43),(.31,-.92,2.47),(.0,-.82,2.52)],(.11,-.68,2.53),coal)
        # Horns and brass ferrules
        horn=[(1.74,.67,.23),(2.42,.51,.18),(3.1,.68,.12),(3.63,1.24,.15),
              (3.71,1.95,.28),(3.36,2.64,.52),(2.91,2.94,.76)]
        tube([k(s*u,v,d) for u,v,d in horn],[.64,.57,.45,.36,.25,.13,.01],
             [iron,slate,iron,shadow,bone,bone,tooth],9)
        for a,b,r in [(1,2,.61),(2,3,.481),(3,4,.37)]:
            p,q=[Vector(k(s*horn[j][0],*horn[j][1:])) for j in (a,b)]
            tube([p,p.lerp(q,.23)],[r,r*.966],gold,9)
        # A low rib fan flanking the memorial.
        for i in range(5):
            u=2.2+i*.91
            tube([(43+s*u,-.08,-30.6),(43+s*(u+.55),.91,-30.8),
                  (43+s*(u+.32),1.68-i*.138,-31.6),(43+s*(u-.21),2.33-i*.196,-32.3)],
                 [.21,.28,.18,.012],[shadow,shadow,bone,tooth])
        chain((43+s*3.35,4.,-30.5),(43+s*6.66,2.2,-30.6),1.37)
        for i in range(10):
            x=43+s*(1.73+.455*i)
            # Individual basalt blocks form a crumbling plinth under the ribs.
            h=.56+rand(-.14,.12)
            lathe((x,0,-30.17),[(-.21,.53,iron),(h-.12,.53,slate),
                (h,.435,slate),(h+.035,.39,iron)],6)
            if i%2:
                jewel(x,.27,-29.68,.112,.206,brass,'Carving')
        brazier(43+s*6.66,-30.6,.02,2.)
        candles(43+s*2.18,.06,-28.55,11)
    cut([k(x,y,2.07-.15*abs(x)) for x,y in [(-1.39,-1.21),(-.62,-.69),(0,-.81),(.62,-.69),
        (1.39,-1.21),(1.2,-2.25),(0,-2.53),(-1.2,-2.25)]],k(0,-1.67,1.96),coal)
    for i in range(-4,5):
        u=i*.303
        d=2.24-.24*u*u
        tube([k(u,-.91,d),k(u,-1.16,d+.05),k(u*.93,-1.48-.42*(abs(i)==3),d+.09)],
             [.158,.17,.045],[shadow,bone,tooth],5)
        tube([k(u,-2.25,d-.23),k(u,-2.01,d),k(u*.94,-1.75,d+.05)],
             [.16,.15,.044],[shadow,bone,tooth],5)
    tube([k(i*.43,-2.41+i*i*.036,1.99-i*i*.041) for i in range(-3,4)],.25,bone)
    for y,r,t,c in [(1.26,2.24,.16,brass),(1.41,2.25,.1,gold),(1.72,2.25,.25,iron),(1.96,2.31,.062,gilt)]:
        tube([k(r*cos(a*pi/16),y,r*sin(a*pi/16)) for a in range(33)],t,c)
    for i in range(12):
        a=i*pi/6
        def crown(u,y,d): return k(d*cos(a+u),y,d*sin(a+u))
        h=3.55 if i==3 else 3.04 if i%2 else 2.58
        cut([crown(-.25,1.82,2.37),crown(0,h,2.6),crown(.25,1.82,2.37),
             crown(0,1.22,2.31)],crown(0,2.02,2.79),[brass,gilt,gold,brass])
        cut([crown(-.086,1.96,2.68),crown(0,h-.3,2.77),crown(.086,1.96,2.68),
             crown(0,1.64,2.63)],crown(0,2.,2.88),[sea,mint,sea,'0c6767'],'Glass')
    fire((43,5.04,-32.01),.81)
    lathe((43,-.07,-30.33),[(0,2.27,iron),(.27,2.21,slate),(.31,2.12,brass),
            (.43,2.03,iron),(.696,1.79,slate)],12)


def brazier(x,z,y,h):
    lathe((x,y,z),[(-.21,.56,iron),(.14,.55,slate),(.24,.44,silver),(.33,.31,iron),
        (h-.48,.26,slate),(h-.41,.32,brass),(h-.36,.33,gold),(h-.21,.55,iron),
        (h-.11,.61,brass),(h-.026,.6,gold),(h,.47,coal)])
    for i in range(6):
        a=i*pi/3
        tube([ring((x,y,z),r,a,h+dy) for r,dy in [(.46,-.22),(.62,.096),(.55,.41)]],
             [.11,.082,.007],brass,5)
    fire((x,y+h,z),.51)


def rose(x,y,z,r):
    def p(a,d,w=0): return x+cos(a)*r*d,y+sin(a)*r*d,z+w
    for d,w,c in [(1.076,.125,iron),(.992,.063,gold),(.865,.082,iron),(.306,.047,brass)]:
        tube([p(i*pi/16,d,.066) for i in range(33)],w,c,5)
    for i in range(12):
        a=i*pi/6
        face('Carving',[p(a-.265,1.),p(a+.265,1.),(x,y,z-.03)],coal)
        cut([p(a-.214,.65,.014),p(a,.89,.018),p(a+.214,.65,.014),p(a,.32,.014)],
            p(a,.68,.088),[mint,sea,'29629b','5883ac'] if i%2 else [amber,gilt,'d36a32',gold],'Glass')
        tube([p(a+.26,.33,.06),p(a+.26,.89,.066)],.03,brass,4)
        jewel(*p(a,.965,.16),.042,.059,gilt)
    jewel(x,y,z+.065,r*.29,r*.31,[mint,sea,'efc67d',gilt])


def portal(x,y,z,r,h):
    if x==0:
        for i in range(-4,4):
            u=x+i*r*.21
            c=['542b2e','854434','522739'][i%3]
            face('Carving',[(u,y,z-.069),(u+r*.208,y,z-.069),
                 (u+r*.208,y+h*.795,z-.069),(u,y+h*.795,z-.069)],c)
    for s in [-1,1]:
        for d,w,c in [(1.11,.188,slate),(.92,.088,brass),(.85,.044,gold)]:
            tube([(x+s*d*r,y,z),(x+s*d*r,y+h*.68,z),(x+s*d*r*.92,y+h*.82,z),
                  (x+s*d*r*.59,y+h*.94,z),(x,y+h*1.065,z)],w,c)
        lathe((x+s*r*1.12,y,z),[(-.1,.29,iron),(.29,.29,slate),(.4,.204,brass),
               (.69*h,.21,slate),(.73*h,.29,gold),(.76*h,.32,iron)])
        for dy in [.28,.59]:
            tube([(x+s*r*.82,y+h*dy,z),(x+s*r*.17,y+h*dy,z)],.053,iron)
        tube([(x+s*.21+.095*cos(i*pi/6),y+1.23+.151*sin(i*pi/6),z+.069) for i in range(13)],.032,gold,5)
    jewel(x,y+h+.036,z+.12,.26,.45,[brass,gold,gilt,brass],'Carving')
    jewel(x,y+h+.036,z+.26,.137,.29,sea)


def ivy(x,y,z,length):
    for j in range(6):
        u=x+rand(-.58,.58)
        h=y+rand(-.16,.11)
        pts=[]
        for i in range(int(length*rand(3,8))):
            a=rand(.04,.22)*(-1 if i%2 else 1)
            u+=rand(-.079,.079)
            p=(u,h-.142*i,z+.05*sin(i))
            pts.append(p)
            cut([p,(u+a-.12,p[1]-.107,z+.065),(u+a,p[1]-.35,z+.14),
                 (u+a+.12,p[1]-.107,z+.065)],(u+a,p[1]-.19,z+.186),pick(leaves),'Ivy')
        tube(pts,.021,'575534',4)


def chapel():
    portal(-27,1.,-22.94,1.08,3.55)
    rose(-27,6.27,-22.87,1.106)
    for s in [-1,1]:
        x=-27+s*4.45
        for offset,w,c in [(0,.142,iron),(.16,.047,gold)]:
            tube([(-27,8.35+offset,-22.97),(-27+4.78*s,5.51+offset,-22.97)],w,c)
        lathe((x,6.36,-22.88),[(0,.39,iron),(.42,.27,brass),(.49,.29,gold),
              (.63,.22,iron),(1.96,.014,slate)],6)
        jewel(x,7.24,-22.66,.111,.254,mint)
        banner(-27+s*2.568,5.32,-22.79,.641,3.64)
        ivy(x+s*.54,5.38,-21.766,2.1)
        ivy(-27+s*3.48,5.85,-22.85,1.83)
        candles(-27+s*1.61,1.,-22.01,8)
        candles(x,1.,-21.4)
        brazier(-27+s*4.41,-18.46,.92,1.41)
        for i in range(8):
            v=i/7
            candles(-27+s*3.67,1.-v*.89,-18.27+v*4.49,3)
        for j in range(5):
            z=-24.22-j*2.11
            tube([(-27,8.38,z),(-27+4.88*s,5.48,z)],.063,brass,5)
        for j in range(4):
            t=.33+j*.48
            tube([(x-.72,2.82+t,-21.726),(x+.72,2.82+t,-21.726)],.036,brass)
        rose(x,3.78,-21.466,.56)
    for z in [-23.16,-28.22,-33.34]:
        lathe((-27,8.3,z),[(0,.32,iron),(.31,.24,gold),(.48,.16,brass),(1.47,.014,iron)])
        jewel(-27,9.12,z+.14,.12,.29,amber)
    # The ruined crypt keeps its broken roof and gets a tall stained lancet.
    portal(59.3,.57,-1.32,1.78,4.14)
    for s in [-1,1]:
        ivy(60+s*1.48,4.27,-1.335,2.87)
        candles(60+s*1.74,.19,-1.01,10)
    for i in range(3):
        x=64.8+(i-1)*.52
        for j in range(5):
            jewel(x,3.36+j*.72,-1.605,.244,.359,[sea,mint,'118988',sea] if (i+j)%2 else [gold,gilt,amber,gold])
        tube([(x-.25,3.,-1.6),(x-.25,6.58,-1.6)],.045,iron)
    rose(64.8,5.08,-1.407,.717)
    ivy(65.81,7.75,-1.58,3.61)
    portal(0,3.83,-108.35,.955,2.97)
    rose(0,8.27,-108.26,1.029)
    for s in [-1,1]:
        banner(s*2.26,9.17,-108.32,.59,4.59)
        ivy(s*3.,8.26,-108.38,3.2)
        brazier(s*2.1,-107.71,3.35,1.26)
        tube([(s*.14,9.8,-108.33),(s*2.9,9.8,-108.33)],.079,brass)


def bridge():
    for s in [-1,1]:
        z=-8+s*3.39
        for x in [95,99.5,104,108.5,113]:
            if x==104:
                brazier(x,z,2.13,1.09)
            else:
                lathe((x,2.08,z),[(0,.27,iron),(.27,.29,slate),(.36,.183,brass),(.73,.112,iron),
                     (.84,.16,gold),(1.189,.009,iron)])
                jewel(x,2.69,z+.157,.083,.176,sea)
            if x<113:
                chain((x,2.93,z),(x+4.5,2.93,z),.47)
        for i in range(20):
            x=94.46+i
            tube([(x,2.16,z),(x,2.39,z),(x,2.61,z)],[.083,.079,.004],brass,5)
        tube([(94,2.31,z),(114,2.31,z)],.048,gold)
        for i in range(5): ivy(95+i*4,2.29,z+.235,1.751)
    center=(104,1.391,-8)
    for r,w,c in [(2.26,.033,brass),(2.09,.025,gold),(.43,.039,gold),(.69,.021,sea)]:
        tube([ring(center,r,i*pi/24) for i in range(49)],w,c,5)
    for i in range(8):
        a=i*pi/4
        for s in [-1,1]:
            face('Carving',[ring(center,.56,a),ring(center,1.024,a+s*.262),
                ring(center,1.94 if i%2 else 1.68,a)],gold if s==1 else brass)


def frond(p,a,r,h,w,c):
    mid=ring(p,r*.52,a,h*.62)
    tip=ring(p,r,a,h)
    left=ring(mid,w,a+pi/2,-.048)
    right=ring(mid,w,a-pi/2,-.048)
    face('Ivy',[p,left,mid],c)
    face('Ivy',[left,tip,mid],c)
    face('Ivy',[mid,tip,right],c)
    face('Ivy',[mid,right,p],c)


def fern(p,sz):
    for i in range(10):
        frond(p,i*2.39,sz*rand(.32,.68),sz*rand(.23,.66),.093*sz,pick(leaves))


def cluster(p,wet=False):
    for i in range(rng.randint(3,6)):
        h=rand(.146,.49)
        r=h*rand(.31,.53)
        q=ring(p,rand(.01,.44),i*2.4,-.067)
        lathe(q,[(0,r*.39,shadow),(h*.82,r*.21,bone)],4,'Ivy')
        lathe(q,[(h*.71,r*.37,sea),(h*.79,r,'53bc81' if wet else '695282'),
                 (h*.96,r*.64,'96eb76' if wet else 'b086ae'),(h,r*.22,'eced95' if wet else 'fac4ab')],6,'Cap')


def garden():
    # Heather and copper ferns on broken stretches of the road verge.
    verge=np.argwhere((road>21)&(road<91)&(terrain>-.05)&(shore<-1))
    for j,i in verge[::23]:
        p=(i/4-127.875,terrain[j,i]-.047,j/4-127.875)
        for k in range(7):
            a=k*2.4
            frond(p,a,rand(.19,.56),rand(.131,.46),.055,pick(['b44e4a','9a5548','cd904d','858356']))
        if rng.random()<.54:
            for k in range(4):
                q=ring(p,.185,k*2.4,rand(.25,.55))
                tube([p,q],.014,'527758',3,'Ivy')
                lathe(q,[(-.057,.012,claret),(.016,.067,'a46496'),(.099,.03,'ffd1a7')],4,'Ivy')
    for key in ['trees','graves']:
        for x,z in sites[key]:
            j,i=int((z+128)*4),int((x+128)*4)
            y=terrain[j,i]
            if y<-.22 or shore[j,i]>0 or road[j,i]>130: continue
            if (x+27)**2/244+(z+26.8)**2/72<1: y=1.
            p=(x,y-.044,z)
            fern(p,rand(.8,1.43))
            if key=='trees':
                if rand(0,1)<.27: cluster(p)
                # The forest floor has its own carpet of rust-red leaves.
                for k in range(13):
                    u,_,v=ring(p,rand(.36,1.91),rand(0,tau))
                    b,a=int((v+128)*4),int((u+128)*4)
                    t=terrain[b,a]
                    if t<-.08: continue
                    q=(u,t+.028,v)
                    angle=rand(0,tau)
                    face('Ivy',[q,ring(q,.133,angle+.6,.009),ring(q,.246,angle),ring(q,.131,angle-.59,.024)],
                        pick(['d9914b','a65833','aa3946','853444']))
            elif rand(0,1)<.126:
                candles(x,y+.046,z+.325,3)
    # Growing on the actual shoreline, never in the middle of a path.
    near=np.argwhere((abs(shore+.526)<.161)&(road<130)&(terrain>-.47))
    for j,i in near[::9]:
        p=(i/4-127.875,terrain[j,i]-.07,j/4-127.875)
        for k in range(14):
            a=rand(0,tau)
            frond(p,a,rand(.17,.79),rand(.29,1.126),rand(.035,.087),pick(['8f9958','4c916b','4a7b71','adc067']))
        if rng.random()<.54: cluster(p,True)
    # Votive bouquets around the plaza at the four lamps.
    for x,z in [(-4,-2),(4,2),(-24,-11),(-30,-11),(-30,18),(40,-24),(46,-24),(-3,-102),(3,-102)]:
        y=terrain[int((z+128)*4),int((x+128)*4)]
        candles(x,y,z,8)
        for i in range(6):
            p=ring((x,y-.04,z),.61,i*pi/3)
            fern(p,.79)
            for k in range(5):
                q=ring(p,.23,k*2.4,rand(.31,.64))
                tube([p,q],.021,'426351',4,'Ivy')
                lathe(q,[(-.036,.01,claret),(.016,.099,silk),(.113,.06,'f27451')],5,'Ivy')



def export():
    scene = bpy.data.scenes.new('The Ossuary')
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
    bpy.ops.export_scene.gltf(filepath=str(root/'assets/worlds/graveyard/ossuary_detail.glb'),
        export_format='GLB',use_active_scene=True,export_animations=False,export_vertex_color='ACTIVE')


king()
chapel()
bridge()
garden()
export()
