"""Taverna, Koper. Fine pass for the surveyed arcade, distances in metres.

The pier positions and openings belong to the capture recipe. Block sizes,
metalwork and worn profiles are visual estimates from the local panoramas.
"""
from math import cos, sin, pi
from random import Random
from types import SimpleNamespace

import numpy as np
from PIL import Image

from models import campanile_relief as relief
from p3d import textures as tx
from p3d.architecture import profiled


def materials(b):
    if b.lod >= 3:
        return
    relief.sandstone(b, 'rubble', (163, 145, 117), seed=187)
    tex = b.materials['rubble']['texture']
    # Cool grey repairs and ochre beds mixed through the same walls.
    palette = np.array([(12, 3, -9), (-16, -9, 0), (14, 16, 21), (0, 0, 0),
                        (-9, -4, 4), (9, -1, -14), (3, 5, 6), (27, 31, 37),
                        (-22, -9, 2), (13, 5, -4), (3, 1, -8), (9, 13, 17),
                        (0, 2, 6), (-6, -6, -3), (10, 0, -10), (-5, 2, 10)])
    n = tex.width // 4
    rgb = np.asarray(tex, float) + palette.reshape(4,4,3).repeat(n,0).repeat(n,1)
    tex.paste(Image.fromarray(np.clip(rgb,0,255).astype('uint8')))
    # Narrow folds continue through the arch above the transom.
    q = np.arange(256)/256
    folds = .89+.084*np.cos(2*pi*q*7)+.031*np.sin(2*pi*q*13)
    b.material('linen',(139,150,146),texture=tx._img(
        folds[None,:,None]*np.ones((256,1,1))*[139,150,146]),tile=(1.34,2),
        sem=('glass','object','glass'))
    b.finish('linen','glass.tinted','glazing',evidence='inferred')
    for slot, rgb, key, finish in (
        ('lime_bed',(167,157,137),'mortar.lime','rough'),
        ('arch_honey',(184,161,126),'stone.sandstone','cut'),
        ('arch_grey',(172,164,147),'stone.limestone','cut'),
        ('arch_pale',(189,175,149),'stone.limestone','cut'),
        ('carving',(221,212,191),'stone.limestone','carved'),
        ('ironwork',(66,55,43),'metal.sheet','weathered'),
        ('niche',(105,94,77),'stone.sandstone','rough')):
        iron = slot == 'ironwork'
        b.material(slot,rgb,texture=tx.grain(rgb),rough=.71 if iron else .92,
                   metal=.32 if iron else 0,
                   sem=('ironwork','object','metal') if iron else ('stone_ashlar','base','stone'))
        b.finish(slot,key,'facade',finish=finish,condition='weathered',evidence='inferred')
    b.taverna_returns = {}


def buttress(w, x, width, foot, ground, seed):
    # Lay the three faces flat in their own coordinates. Fold and taper them
    # *after* forming the corner stones so the seam vertices stay shared.
    b = w.b
    start = len(b.v['rubble'])
    shared = {}
    for i, (length, point) in enumerate((
        (foot, lambda u,z,d: w.pt(x-width+d,z,-u)),
        (2*width, lambda u,z,d: w.pt(x-width+u,z,d-foot)),
        (foot, lambda u,z,d: w.pt(x+width-d,z,u-foot)))):
        plane = SimpleNamespace(b=b, length=length, holes=[],
                                pt=lambda u,z,d=0: point(u,z,d))
        relief.facing(plane,'rubble',ground,8.31,seed=seed,face=i,
                      pitch=.216,span=.33,corners=shared)
    vertices = b.v['rubble']
    a = np.asarray(vertices[start:])
    depth = (a - w.p0) @ w.n
    recession = (foot-.13)*(a[:,2]-ground)/(8.32-ground)
    a -= (np.clip(depth/foot,0,1)*recession)[:,None]*w.n
    vertices[start:] = a.tolist()


def block(w, slot, outline, depth, bevel=.012, back=0):
    """A convex block with a worn rim, winding set by the wall."""
    b = w.b
    points = np.asarray(outline)
    mid = points.mean(axis=0)
    v = np.array([w.pt(*p) for p in points])
    if np.cross(v[1]-v[0],v[2]-v[0]) @ w.n < 0:
        points = points[::-1]
    inset = points + (mid-points)*np.minimum(.28,bevel/np.maximum(.001,np.ptp(points,axis=0)*.5))
    bottom = [w.pt(*p,back) for p in points]
    for loop, offset in ((points,depth+bevel),(inset,depth)):
        top = [w.pt(*p,offset) for p in loop]
        for j in range(len(top)):
            b.poly3(slot,[bottom[j-1],bottom[j],top[j],top[j-1]])
        bottom = top
    b.poly3(slot,top)


def arch(w,l,r,z,h,stone,rng):
    # Radial wedges follow the surveyed ellipse. Leave cream render on the
    # east, where only a shallow continuous dressed reveal is visible.
    x,rx,ry = (l+r)/2,(r-l)/2,h-z
    count = int(round(pi*(rx+ry)/.58)) | 1
    if not stone:
        count = 32
    for j in range(count):
        gap = .0032 if stone else .00015
        a,b = j*pi/count+gap,(j+1)*pi/count-gap
        thick = rng.uniform(.26,.34) if stone else .125
        if stone and j == count//2:
            thick += .065
        def at(t,dr):
            return x-(rx+dr)*cos(t),z+(ry+dr)*sin(t)
        slot = rng.choice(['arch_honey','arch_grey','arch_pale','arch_grey']) if stone else 'trim'
        block(w,slot,[at(a,0),at(b,0),at(b,thick),at(a,thick)],
              -rng.uniform(.048,.065) if stone else -.026,.011 if stone else .003)
    if stone:
        for edge,sign in ((l,-1),(r,1)):
            bounds = np.linspace(1.25,z,round((z-1.25)/.29)+1)
            for low,high in zip(bounds,bounds[1:]):
                a,b = sorted((edge,edge+sign*rng.uniform(.21,.30)))
                block(w,rng.choice(['arch_grey','arch_honey','arch_honey']),
                      [(a,low+.005),(b,low+.005),(b,high-.005),(a,high-.005)],
                      -rng.uniform(.042,.055))


def arcade(w, bays, centers, width, foot, ground):
    if w.b.lod >= 3:
        return
    seed = 181 + ord(w.name)
    rng = Random(seed)
    cuts = [(x-width,x+width,ground,8.32) for x in centers]
    if w.name == 'E':
        cuts.append((1,42.4,ground,8.6))
    if w.name == 'S':
        cuts.append((11.6,15,ground,8.6))
    if w.name == 'W':
        cuts.append((9.79,11.06,ground,4.0))
    for l,r,z,h,fill in bays:
        stone = w.name != 'E' or l>42.4
        arch(w,l,r,z,h,stone,rng)
        if not stone:
            continue
        # The stepped ends are concealed under the projecting arch stones.
        cuts.append((l-.16,r+.16,ground,z))
        x = (l+r)/2
        for j in range(18):
            angle = pi*j/36
            extent = ((r-l)/2+.13)*cos(angle)
            cuts.append((x-extent,x+extent,z+(h-z+.13)*sin(angle),
                         z+(h-z+.13)*sin(angle+pi/36)))
    relief.facing(w,'rubble',ground,8.21,seed=2181,face=seed,pitch=.218,
                  span=.45,trim=cuts,corners=w.b.taverna_returns)
    for i,x in enumerate(centers):
        buttress(w,x,width,foot,ground,seed*71+i)
    if w.name == 'E':
        # The mullions continue above the transom, with the fabric behind.
        l,r,z,h,_ = bays[0]
        for x in np.linspace(l+.05,r-.05,5):
            top = z + (h-z)*np.sqrt(max(0,1-((x-(l+r)/2)/((r-l)/2))**2))
            w.box('metal',x-.037,x+.037,4.201,top-.10,.114,.152)
        w.box('metal',l+.006,r-.006,1.81,1.95,.091,.14)
    if w.name in 'WE':
        w.box('ironwork',.03,w.length-.03,8.191,8.318,-.949,-.83)
        for x in ([11.53,29.79,37.71] if w.name=='W' else [6.25,22.0,40.5]):
            if any(l<x<r for l,r,*_ in bays):
                continue
            w.box('ironwork',x-.042,x+.042,ground+.12,8.17,-.155,-.061)
            for z in (2.1,4.6,7.19):
                w.box('ironwork',x-.057,x+.057,z,z+.034,-.164,-.043)
        for l,r,z,h,_ in bays:
            for x in (l+.19,):
                for sign in (-1,1):
                    pts = [(x+sign*t+s,7.68+t) for t,s in
                           ((-.29,-.017),(-.29,.017),(.29,.017),(.29,-.017))]
                    block(w,'ironwork',pts,-.07,.003,-.052)


def fountain_wall(w,a,b,ground):
    # Shallow segmental recess underneath the west relief. Retain the solid
    # inside of the pier, including its original inner face.
    l,r = 9.91,10.94
    w.rect('stone',a,l,ground,8.64)
    w.rect('stone',r,b,ground,8.64)
    for x,face in ((l,1),(r,-1)):
        w.side('niche',x,0,.39,ground,3.72,face=face)
    arc = [(10.425+.515*cos(t),3.72+.145*sin(t)) for t in np.linspace(pi,0,17)]
    for (x,u),(y,v) in zip(arc,arc[1:]):
        w.b.poly3_out('stone',[w.pt(x,u),w.pt(y,v),w.pt(y,8.64),w.pt(x,8.64)],w.n)
        w.b.poly3_out('niche',[w.pt(x,u),w.pt(y,v),w.pt(y,v,.39),w.pt(x,u,.39)],[0,0,-1])
        w.b.poly3_out('niche',[w.pt(x,ground,.39),w.pt(y,ground,.39),
                              w.pt(y,v,.39),w.pt(x,u,.39)],w.n)
    w.hquad('arch_grey',l,r,-.09,.39,1.81,face=1)


def fountain(w):
    # Layered shield, finial, spout, basin with open top and moulded pedestal.
    def ledge(x,width,z,height,front,back=.28):
        profiled(w,'carving',x-width/2,x+width/2,z+.0033,z+height-.0033,front,back,
                 min(.013,height*.19),'bLRtu')
    x=10.425
    for z,width,height,d in ((1.81,.32,.28,-.10),(2.09,.38,.20,-.14),
                             (2.29,.88,.065,-.25),(2.355,.96,.073,-.30)):
        ledge(x,width,z,height,d)
    ledge(x,.95,2.428,.235,-.298,-.208)
    for s in (-1,1):
        ledge(x+s*.427,.084,2.43,.233,-.20,.24)
    w.hquad('niche',9.996,10.854,-.205,.255,2.45,face=1)
    ledge(x,1.01,2.663,.066,-.335,-.20)
    for s in (-1,1):
        ledge(x+s*.444,.097,2.663,.068,-.187,.28)
    ledge(x,.87,2.49,.62,.08,.36)
    ledge(x,.435,3.11,.38,.09,.35)
    for s in (-1,1):
        # Swept scroll shoulders with a concave neck and rounded roll.
        edge = [(x+s*(.275+.05*cos(t)),3.11+.355*t/(2*pi)) for t in np.linspace(0,2*pi,14)]
        for (a,z),(c,h) in zip(edge,edge[1:]):
            w.b.poly3_out('carving',[w.pt(a,z,.078),w.pt(c,h,.078),
                       w.pt(c,h,.273),w.pt(a,z,.273)],s*w.d)
            w.b.poly3_out('carving',[w.pt(x+s*.205,z,.078),w.pt(a,z,.078),
                       w.pt(c,h,.078),w.pt(x+s*.205,h,.078)],w.n)
        mid=x+s*.266
        outline=[(mid+.044*cos(a),3.406+.045*sin(a)) for a in np.arange(12)*pi/6]
        block(w,'carving',outline,.055,.014,.083)
    for z,width,height in ((1.88,.055,.31),(2.14,.049,.15)):
        for dx in (-.098,0,.098):
            ledge(x+dx,width,z,height,-.175,-.082)
    for z,width in ((3.49,.42),(3.55,.34),(3.61,.39)):
        ledge(x,width,z,.058,.04,.32)
    outline=[(x+.113*cos(t),3.286+.17*sin(t)) for t in np.arange(16)*pi/8]
    block(w,'carving',outline,.023,.019,.089)
    w.box('ironwork',x-.025,x+.025,3.074,3.127,-.127,.075)
    w.box('ironwork',x-.029,x+.029,3.027,3.075,-.135,-.083)
    for dx in (-.48,0,.48):
        for i in range(3):
            ledge(x+dx,.13,6.12+i*.639,.632,-.174,-.009)
    ledge(x,1.76,4.22,.91,-.124,-.012)
    crest(w,x)


def crest(w,x):
    """Single continuous limestone relief. The wing, shields and mane are
    interpreted from the west view, without inventing a readable inscription.
    """
    b=w.b
    n=[68,54,44][b.lod]
    u,v=np.meshgrid(np.linspace(-.88,.88,2*n+1),np.linspace(-.45,.45,n+1))
    height=np.zeros_like(u)

    def form(cx,cy,rx,ry,rise,angle=0,floor=0):
        a,b=u-cx,v-cy
        d=((a*cos(angle)+b*sin(angle))/rx)**2+((b*cos(angle)-a*sin(angle))/ry)**2
        np.maximum(height,np.where(d<1,(1-d).clip(0)**.57*rise+floor,0),out=height)

    def stroke(points,r,rise,floor=0):
        for (x0,y0),(x1,y1) in zip(points,points[1:]):
            dx,dy=x1-x0,y1-y0
            t=np.clip(((u-x0)*dx+(v-y0)*dy)/(dx*dx+dy*dy),0,1)
            d=((u-x0-t*dx)**2+(v-y0-t*dy)**2)/r**2
            np.maximum(height,np.where(d<1,np.sqrt((1-d).clip(0))*rise+floor,0),out=height)

    for sign in (-1,1):
        cx=sign*.644
        edge=[(cx-.143,.145),(cx+.143,.145),(cx+.12,-.105),(cx,-.242),
              (cx-.12,-.105),(cx-.143,.145)]
        form(cx,-.01,.135,.185,.036)
        stroke(edge,.022,.054)
        stroke([(cx-.138,.18),(cx+.138,.18)],.026,.061)
        stroke([(cx-.095,.232),(cx+.095,.232)],.018,.038)
        stroke([(cx-.085,.073),(cx+.075,-.086)],.024,.029,.026)

    # Winged lion with a low plinth and raised forepaw.
    stroke([(-.45,-.293),(.454,-.293)],.019,.032)
    form(.043,-.043,.288,.121,.072,-.07)
    form(.238,-.074,.108,.103,.08)
    stroke([(.281,-.042),(.392,-.015),(.424,.098),(.378,.142)],.021,.05)
    for dx,dy in ((.024,.008),(-.081,-.02)):
        stroke([(.257+dx,-.083),(.195+dx,-.176),(.301+dx,-.241)],.041,.066+dy)
        form(.293+dx,-.254,.064,.027,.063+dy)
    for dx in (-.202,-.104):
        stroke([(dx,-.026),(dx+.008,-.199),(dx-.024,-.248)],.046,.072)
        form(dx-.023,-.247,.063,.029,.079)
    stroke([(-.22,-.039),(-.303,-.126),(-.401,-.079)],.041,.079)
    stroke([(-.432,-.055),(-.394,-.248),(-.324,-.24)],.029,.041)
    for j in range(7):
        a=.76-.066*j
        form(.073,.193-.028*j,.322-.017*j,.041,.045+.003*j,a,.019)
    stroke([(-.133,.06),(-.046,.214),(.217,.346),(.431,.349)],.034,.078)
    form(-.21,.039,.159,.178,.105)
    for t in np.arange(14)*pi/7:
        form(-.229+.121*cos(t),.063+.153*sin(t),.069,.029,.064,t,.031)
    form(-.248,.092,.098,.107,.049,0,.081)
    for sign in (-1,1):
        form(-.248+sign*.044,.119,.039,.019,.018,sign*.15,.124)
        form(-.248+sign*.031,.05,.037,.03,.021,0,.12)
    form(-.248,.082,.022,.038,.03,0,.125)
    height+=.0022*np.sin(48*u+np.sin(35*v))*np.cos(61*v+u*5)
    slot='carving'
    base=len(b.v[slot])
    coords=np.column_stack([u.ravel()+x,v.ravel()+4.675,height.ravel()+.133])
    b.v[slot].extend((w.p0+coords[:,0:1]*w.d+coords[:,1:2]*[0,0,1]+coords[:,2:]*w.n).tolist())
    b.uv[slot].extend(np.column_stack([(u.ravel()+.88)/1.76,(v.ravel()+.45)/.9]).tolist())
    b.uvw[slot].extend(coords[:,:2].tolist())
    rows,cols=u.shape
    for j in range(rows-1):
        for i in range(cols-1):
            k=base+j*cols+i
            b.f[slot].extend(((k,k+1,k+cols+1),(k,k+cols+1,k+cols)))


def soffit(b,material,x):
    if b.lod >= 3:
        return 'stone'
    if material == 'plaster':
        return 'plaster'
    return ('arch_honey','arch_grey','arch_grey','arch_pale')[int(x*7)%4]


def jamb(w,x,depth,base,spring,side,material):
    if material == 'plaster':
        w.side(material,x,0,depth,base,spring,face=side)
        return
    heights = np.linspace(1.25,spring,round((spring-1.25)/.29)+1)
    rng = Random(round(x*100))
    w.side('lime_bed',x,0,depth,base,spring,face=side)
    for lo,hi in zip(heights,heights[1:]):
        mid = rng.uniform(.32,.75)
        for start,end in ((0,mid-.005),(mid+.005,depth)):
            slot=rng.choice(['arch_grey','arch_honey','arch_grey','arch_pale'])
            w.box(slot,x-.006,x+.006,lo+.004,hi-.004,start+.002,end-.002,
                  faces='fbtu' + ('R' if side>0 else 'L'))


def hall_wall(w, bays, ground):
    """Continue the old masonry through the hall, clear of the arch throats."""
    if w.b.lod >= 3:
        return
    length = w.length
    wall = SimpleNamespace(b=w.b, length=length, holes=[],
                           pt=lambda s,z,d=0: w.pt(length-s,z,1.05-d))
    cuts = [(0,1.06,ground,8.4),(length-1.06,length,ground,8.4)]
    if w.name == 'S':
        cuts.append((0,length-11.6,ground,8.4))
    for l,r,z,h,_ in bays:
        a,b = length-r,length-l
        cuts.append((a,b,ground,z))
        for j in range(10):
            t = pi*j/20
            radius = (b-a)*.5*cos(t)
            cuts.append(((a+b)/2-radius,(a+b)/2+radius,
                         z+(h-z)*sin(t),z+(h-z)*sin(t+pi/20)))
    if w.b.lod < 2:
        relief.facing(wall,'rubble',ground,8.2,seed=217,face=ord(w.name),
                      pitch=.255,span=.54,trim=cuts)
    else:
        # Keep the standard world mesh economical under the covered roof.
        relief.facing(wall,'rubble',ground,8.2,seed=217,face=ord(w.name),
                      pitch=.29,span=.61,trim=cuts)


def roof_frame(b):
    """Timber trusses, purlins and suspended iron lanterns. Spacing inferred."""
    if b.lod >= 3:
        return
    def bar(mat,p,q,width):
        start,end = b.W(p),b.W(q)
        d=end-start
        d/=np.linalg.norm(d)
        u=np.cross(d,[1,0,0] if abs(d[0])<.9 else [0,1,0])
        u/=np.linalg.norm(u)
        v=np.cross(d,u)
        ring=[(i*u+j*v)*width/2 for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        for i,s in enumerate(ring):
            t=ring[i-1]
            b.poly3_out(mat,[start+t,start+s,end+s,end+t],s+t)
        b.poly3_out(mat,[start+s for s in ring],-d)
        b.poly3_out(mat,[end+s for s in ring],d)

    for x in np.arange(9.4,42,3.2):
        bar('beam',(x,8.8,8.17),(x,8.8,11.27),.185)
        for side in (-1,1):
            bar('beam',(x,8.8,11.21),(x,8.8+side*6.86,8.15),.17)
            bar('beam',(x,8.8+side*.11,8.17),(x,8.8+side*3.47,9.73),.135)
            bar('beam',(x,8.8+side*4.85,8.03),(x,8.8+side*6.89,7.52),.14)
        b.box_ab('ironwork',x-.152,x+.152,8.74,8.86,7.867,8.24)
    for y in (3.15,5.9,8.8,11.7,14.45):
        z=11.39-abs(y-8.8)*.385
        bar('beam',(9.7,y,z),(41.8,y,z),.14)
    b.material('lantern_glass',(202,183,140),rough=.35,
               sem=('glass','object','glass'))
    b.finish('lantern_glass','glass.tinted','glazing',evidence='inferred')
    for x in (9.4,19.,28.6,38.2):
        for y in (4.65,13.05):
            bar('ironwork',(x,y,7.96),(x,y,6.94),.023)
            for i in range(6):
                a,t=i*pi/3,(i+1)*pi/3
                def pt(angle,r,z):
                    return b.W((x+r*cos(angle),y+r*sin(angle),z))
                for slot,r,z,s,h in (('ironwork',.034,6.96,.237,6.79),
                                      ('ironwork',.237,6.79,.237,6.745),
                                      ('lantern_glass',.204,6.741,.144,6.32),
                                      ('ironwork',.159,6.315,.026,6.21)):
                    b.poly3_out(slot,[pt(a,r,z),pt(t,r,z),pt(t,s,h),pt(a,s,h)],
                                pt((a+t)/2,1,0)-pt(0,0,0))
                bar('ironwork',(x+.212*cos(a),y+.212*sin(a),6.76),
                    (x+.151*cos(a),y+.151*sin(a),6.29),.021)
