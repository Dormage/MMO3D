"""Rotunda Janeza Krstnika. Angles counterclockwise from grid east.

Roof and drum fitted to the capture. South portal from cVIA, s3C6 and LbIT,
east and north rhythm from dy5w, iA1F and TqvB. All positions approximate.
"""
from math import cos, sin, pi, radians
from types import SimpleNamespace
import numpy as np
from p3d.frame import Frame
from p3d.kit import Builder, Wall
from p3d.architecture import profiled
from p3d import textures as tx
from models import campanile_relief
from models.seams import join as postprocess_geometry

ID = '100200000100016753'
KIND = 'building'
JOB = 'captures/k_100200000100016753_building'
FRAME = Frame([-.71,1.74],[1,0])
R = 6.37
G = 11.50
GROUND = 11.8
DOOR = radians(264)
SHEETS = {'West':dict(left=(-6.4,-7),right=(-6.4,7),z0=11,z1=29)}
SHOTS = [dict(name='portal',eye=(-4,10,14.4),target=(0,6,16),fov_deg=90),
         dict(name='east',eye=(19,5,15),target=(0,0,18),fov_deg=65),
         dict(name='north',eye=(5,-20,15),target=(0,0,18),fov_deg=58)]
SWATCHES = {'tiles':[('ROOF',1,3,1,3),('ROOF',-2,0,-4,-2)]}
INFERRED = ['Photographic window and blind arch spacing, west attachment concealed.',
            'Stone joints, carved shields, bell profiles and door panels inferred.',
            'Portal placement and height inferred from survey and nearby panoramas.']
MATERIAL_TAGS = {}


def materials(b):
    for slot,col,key,finish in [
        ('bed',(171,158,132),'mortar.lime','rough'),
        ('stone',(151,130,101),'stone.sandstone','rough'),
        ('trim',(213,202,180),'stone.limestone','dressed'),
        ('shade',(125,113,91),'stone.sandstone','rough'),
        ('oak',(78,43,27),'wood.oak','natural'),
        ('edge',(107,62,38),'wood.oak','natural'),
        ('glass',(35,43,42),'glass.clear','clear'),
        ('bronze',(69,66,55),'metal.bronze','aged'),
        ('tiles',(172,98,63),'roof.clay_tile','terracotta')]:
        tex=tx.grain(col)
        if slot=='tiles':
            y,x=np.indices((512,512))/512
            h=.5+.46*np.cos(2*pi*x*10)
            shade=.78+.22*h+.08*tx._periodic_noise(512,1.4,36)
            tex=tx._img(shade[:,:,None]*col,height=h,relief=.052)
        component={'tiles':'roof','bronze':'metalwork','glass':'glazing','oak':'door','edge':'door'}.get(slot,'facade')
        phys={'tiles':'stone','glass':'glass','bronze':'metal','oak':'wood','edge':'wood'}.get(slot,'stone')
        surface={'stone':'stone_ashlar','metal':'ironwork','wood':'door','glass':'glass'}[phys]
        b.material(slot,col,texture=tex,rough=.3 if slot=='glass' else .86,
                   metal=.55 if slot=='bronze' else 0,sem=(surface,'base',phys))
        b.finish(slot,key,component,finish=finish,evidence='inferred')
    if b.lod<3:
        campanile_relief.sandstone(b,'drum',(143,118,86),seed=753)


def point(t,z,d=0):
    return FRAME.to_world([(R-d)*cos(t),-(R-d)*sin(t),z])


def plane(b,t,width):
    def xy(s):
        return [(R*cos(t)-s*sin(t)),-(R*sin(t)+s*cos(t))]
    return Wall(b,xy(-width/2),xy(width/2))


def band(b,slot,t,u,z,h,d=0,e=0):
    b.poly3(slot,[point(t,z,d),point(u,z,d),point(u,h,e),point(t,h,e)])


def opening(b,t,door):
    """Splayed stone opening. Return coordinates shrink towards the glazing."""
    width,base,spring=(.94,12.21,15.18) if door else (.43,15.23,17.92)
    n=16
    def rim(i,d):
        a=i*pi/n
        radius=width-(.085 if door else .184)*d/.43
        return point(t-radius*cos(a)/R,spring+radius*sin(a),d)
    if door:
        band(b,"bed",t-width/R,t+width/R,spring,22.26)
    for i in range(0 if door else n):
        p,q=rim(i,0),rim(i+1,0)
        a,c=rim(i,.43),rim(i+1,.43)
        b.poly3('trim',[p,a,c,q])
        # The end segments at the spring line are triangles.
        panel=[a-(a[2]-spring)*np.array([0,0,1]),
               c-(c[2]-spring)*np.array([0,0,1]),c,a]
        if i==0:
            panel.pop()
        elif i==n-1:
            panel.pop(1)
        b.poly3('glass',panel)
        b.poly3('bed',[p,q,point(t-width*cos((i+1)*pi/n)/R,22.26),
                      point(t-width*cos(i*pi/n)/R,22.26)])
        j,k=i+.014,i+.986
        def arch(x,r,d):
            return point(t-r*cos(x*pi/n)/R,spring+r*sin(x*pi/n),d)
        for r,d,s,e in ((width,0,width,-.052),(width,-.052,width+.144,-.052),
                       (width+.144,-.052,width+.144,0)):
            b.poly3('trim',[arch(j,r,d),arch(k,r,d),arch(k,s,e),arch(j,s,e)])
    b.openings.append(dict(kind='door' if door else 'window',wall=f'drum_{round(t*180/pi)}',
                           p0=point(t-width/R,base).tolist(),p1=point(t+width/R,spring+width).tolist()))
    for i in (0,n):
        p,q=rim(i,0),rim(i,.43)
        down=np.array([0,0,base-spring])
        b.poly3('stone',[p+down,q+down,q,p][::1 if i==0 else -1])
    inner=width-(.085 if door else .184)
    band(b,'oak' if door else 'glass',t-inner/R,t+inner/R,base,spring,.43,.43)
    b.poly3_out('trim',[point(t-width/R,base),point(t+width/R,base),
                         point(t+inner/R,base,.43),point(t-inner/R,base,.43)],[0,0,1])
    if not door:
        band(b,'bed',t-width/R,t+width/R,12.46,base)
        w=plane(b,t,2)
        profiled(w,'trim',.49,1.51,base-.115,base-.012,-.123,.042,.016)
        if b.lod<3:
            for s in (.88,1,1.12):
                w.box('bronze',s-.009,s+.009,base+.013,spring+.108,.372,.393)
            for z in np.arange(base+.18,spring+.12,.225):
                w.box('bronze',.76,1.24,z,z+.016,.342,.363)
    else:
        portal(b)


def portal(b):
    w=plane(b,DOOR,4)
    for i in (0,1):
        cx=1.583+.834*i
        w.box('oak',cx-.412,cx+.412,12.23,15.16,.33,.417)
        for z,h in ((12.33,.68),(13.14,1.01),(14.29,.72)):
            profiled(w,'edge',cx-.341,cx+.341,z,z+h,.266,.324,.032)
            profiled(w,'oak',cx-.287,cx+.287,z+.055,z+h-.055,.239,.263,.028)
            if h<.8:
                w.b.poly3('edge',[w.pt(cx+dx,z+h/2+dy,.224) for dx,dy in
                                   ((0,-.256),(.245,0),(0,.256),(-.245,0))])
    for s in (.96,3.04):
        profiled(w,'trim',s-.115,s+.115,12.2,15.18,-.087,.31,.019)
    profiled(w,'trim',.827,3.173,15.19,15.44,-.103,.24,.02)
    for i in (0,1):
        w.box('trim',.64,3.36,11.86+.155*i,12.005+.155*i,-.69+.294*i,.388)
    # Recessed arch surrounding the tympanum.
    for j in range(24):
        def arc(i,r,d):
            return w.pt(2-r*cos(i*pi/24),15.45+r*sin(i*pi/24),d)
        for r,d,s,e in [(1.12,.04,1.12,-.175),(1.12,-.175,1.29,-.175),
                        (1.29,-.175,1.29,.04)]:
            b.poly3('stone',[arc(j,r,d),arc(j+1,r,d),arc(j+1,s,e),arc(j,s,e)])
    # Pointed rain hood over the round tympanum. Two stone spring blocks.
    for sign in (-1,1):
        cx=2+sign*1.51
        profiled(w,'stone',cx-.12,cx+.12,15.15,15.58,-.63,.25,.021)
        for j in range(14):
            def curve(i,outer,d):
                f=i/14
                s=1.61*(1-f)
                z=15.58+2.35*f**.56
                if outer:
                    z=16.78+1.29*f
                return w.pt(2+sign*s,z,d)
            for top in [0,1]:
                b.poly3_out('shade' if not top else 'stone',
                            [curve(j,top,-.64),curve(j+1,top,-.64),
                             curve(j+1,top,.26),curve(j,top,.26)],[0,0,2*top-1])
            b.poly3_out('trim',[curve(j,0,-.64),curve(j+1,0,-.64),
                                curve(j+1,1,-.64),curve(j,1,-.64)],w.n)
        w.side('stone',2+sign*1.61,-.64,.26,15.58,16.78,face=sign)
        x=2+sign*.40
        b.poly3_out('trim',[w.pt(x+dx,16.96+dz,-.086) for dx,dz in
                            ((-.159,.16),(.159,.16),(.14,-.095),(0,-.218),(-.14,-.095))],w.n)
    profiled(w,'trim',1.8,2.2,17.22,17.46,-.094,-.01,.012)


def crown(b):
    for i in range(60):
        start=radians(3+6*i)
        for j in range(10):
            a,c=j*pi/10,(j+1)*pi/10
            t=start+(.333-.304*cos(a))/R
            u=start+(.333-.304*cos(c))/R
            z,h=21.63+.335*sin(a),21.63+.335*sin(c)
            b.poly3('stone',[point(t,z,-.143),point(u,h,-.143),
                             point(u,22.26,-.143),point(t,22.26,-.143)])
            b.poly3_out('shade',[point(t,z,-.143),point(u,h,-.143),
                                 point(u,h),point(t,z)],[0,0,-1])
        mid=start+.333/R
        band(b,'stone',mid+.304/R,start+pi/30+(.333-.304)/R,21.63,22.26,-.143,-.143)
        if i%3:
            w=plane(b,start,.4)
            profiled(w,'stone',.115,.285,21.46,21.621,-.186,.018,.022)
    for i in range(20):
        w=plane(b,radians(3+18*i),1)
        if b.lod==3:
            w.box('stone',.307,.693,12.46,22.26,-.11,.03)
        else:
            for j in range(44):
                z=12.46+j*9.8/44
                profiled(w,'drum',.30,.70,z+.004,z+9.8/44-.004,
                         -.118-.009*sin(j*4+i),.014,.014)
    for j in range(180):
        t,u=j*pi/90,(j+1)*pi/90
        profile=[(0,22.26),(-.19,22.275),(-.19,22.39),(-.27,22.47),
                 (-.27,22.58),(-.38,22.68),(-.38,22.83),(-.57,22.95)]
        for (d,z),(e,h) in zip(profile,profile[1:]):
            band(b,'stone',t,u,z,h,d,e)


def roof(b):
    # Radial clay courses, the surveyed roof pitch and overlapping tile ends.
    n=160
    for i in range(n):
        t,u=i*2*pi/n,(i+1)*2*pi/n
        for j in range(16):
            r,s=6.94-.42*j,6.52-.42*j
            z,h=27.15-.592*r,27.15-.592*s
            count=max(1,round((r+s)*pi/2.5))
            pts=[point(t,z,R-r),point(u,z,R-r),point(u,h,R-s),point(t,h,R-s)]
            b.poly3('tiles',pts,[[angle*count/(2*pi),level] for angle,level in
                                 [(t,0),(u,0),(u,1),(t,1)]])
        band(b,'tiles',t,u,22.95,23.04152,-.57,-.57)
        if b.lod<3:
            for j in range(6):
                a=t+j*pi/(3*n)
                c=t+(j+1)*pi/(3*n)
                b.poly3_out('tiles',[point(a,23.04+.069*sin(pi*j/6),-.59),
                                    point(c,23.04+.069*sin(pi*(j+1)/6),-.59),
                                    point(c,23.04+.069*sin(pi*(j+1)/6),-.302)+[0,0,.165],
                                    point(a,23.04+.069*sin(pi*j/6),-.302)+[0,0,.165]],[0,0,1])
    for i in range(20):
        t,u=i*pi/10,(i+1)*pi/10
        cap=[(.22,27.02),(.22,27.18),(.113,27.25),(.17,27.36),(.1,27.5),(.035,27.51)]
        for (r,z),(s,h) in zip(cap,cap[1:]):
            band(b,'trim',t,u,z,h,R-r,R-s)
    b.box_ab('bronze',-.019,.019,-.019,.019,27.47,28.01)
    b.box_ab('bronze',-.168,.168,-.022,.022,27.79,27.823)
    w=plane(b,radians(284),2)
    for s in (.50,1.50):
        profiled(w,'trim',s-.132,s+.132,23.23,24.78,-.03,.34,.022)
        profiled(w,'trim',s-.161,s+.161,24.51,24.66,-.083,.39,.022)
    profiled(w,'trim',.28,1.72,24.786,25.13,-.116,.445,.024)
    profiled(w,'trim',.225,1.775,25.14,25.26,-.17,.49,.024)
    w.box('bronze',.97,1.03,24.24,24.787,.11,.17)
    for i in range(16):
        def rim(j,z,r):
            return w.pt(1+r*cos(j*pi/8),z,.145+r*sin(j*pi/8))
        for z,r,h,s in [(23.86,.246,23.96,.169),(23.96,.169,24.22,.136),(24.22,.136,24.30,.026)]:
            b.poly3_out('bronze',[rim(i,z,r),rim(i+1,z,r),rim(i+1,h,s),rim(i,h,s)],
                        rim(i+.5,z,1)-rim(i,z,0))


def build():
    b=Builder(FRAME)
    materials(b)
    # Hide the unrolled joint against the attached western building.
    seam=radians(174)
    openings={radians(deg if deg>=174 else deg+360):deg==264
              for deg in (228,264,300,336,12,84,120)}
    holes=[]
    cursor=seam
    for angle,door in sorted(openings.items()):
        width=.94 if door else .43
        l,r=angle-width/R,angle+width/R
        edges=np.linspace(cursor,l,1+max(2,round((l-cursor)*R/.27)))
        for t,u in zip(edges,edges[1:]):
            band(b,'bed' if b.lod<3 else 'stone',t,u,12.46,22.26)
        cursor=r
        opening(b,angle,door)
        s=(angle-seam)*R
        holes.append((s-width,s+width,11.5 if door else 15.21,15.2 if door else 18.39))
    edges=np.linspace(cursor,seam+2*pi,18)
    for t,u in zip(edges,edges[1:]):
        band(b,'bed',t,u,12.46,22.26)
    for t,u in zip(np.linspace(DOOR+.94/R,DOOR+2*pi-.94/R,161)[:-1],
                   np.linspace(DOOR+.94/R,DOOR+2*pi-.94/R,161)[1:]):
        band(b,'stone',t,u,G,12.37,-.115,-.115)
        band(b,'trim',t,u,12.37,12.46,-.115,0)
    if b.lod<3:
        wall=SimpleNamespace(b=b,length=2*pi*R,holes=holes,
                             pt=lambda s,z,d=0: point(seam+s/R,z,.54*d-.003))
        campanile_relief.facing(wall,'drum',12.46,22.26,seed=16753,face=1,
                                pitch=.216,span=.356)
    crown(b)
    roof(b)
    return b
