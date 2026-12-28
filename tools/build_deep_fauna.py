"""Blender 5 --background --factory-startup --python tools/build_deep_fauna.py -- cinderclasp
Run once per species (cinderclasp, gloamstalker, veilbloom, orivane). Forward is -Y.
Mesh construction and NLA export follow the Knellwing authoring pipeline.
"""
import sys
from mathutils import Matrix
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
key = sys.argv[-1]
assert key in ('cinderclasp','gloamstalker','veilbloom','orivane')
art = root/'art'/'lantern_deep'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
out = root/'assets/models/monsters'/(key+'.glb')
scene=bpy.data.scenes.new(key.title())
bpy.context.window.scene=scene
scene.render.fps=30
link=scene.collection.objects.link
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0):
    m=bpy.data.materials.new(name)
    m.use_backface_culling=False
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
    mats.append(m)
    return len(mats)-1
verts=[]; faces=[]; ids=[]; weights={}; joints={}; smooth=[]
def joint(name,p,parent=None):
    global part
    part=name
    joints[name]=(V(p),parent)
    weights[name]=[]
def vert(p,bone=None):
    k=len(verts)
    verts.append(V(p))
    b=bone or part
    if isinstance(b,str): weights[b].append((k,1.))
    else:
        for j,w in b.items(): weights[j].append((k,w))
    return k
def face(indices,m,soft=False):
    faces.append(indices); ids.append(m); smooth.append(soft)
def tube(points,radii,m,N=10,axis=(1,0,0),bones=None,soft=False):
    # Parallel transport the section frame to keep the tail and curving horns continuous.
    p=list(map(V,points))
    a=V(axis)
    for i,c in enumerate(p):
        t=(p[min(i+1,len(p)-1)]-p[max(0,i-1)]).normalized()
        if abs(a.dot(t))>.995: a=t.orthogonal()
        a=(a-t*a.dot(t)).normalized()
        b=t.cross(a)
        r=radii[i]
        x,y=r if isinstance(r,tuple) else (r,r)
        row=[vert(c+a*x*cos(j*tau/N)+b*y*sin(j*tau/N),bones[i] if bones else None) for j in range(N)]
        color=m[max(i-1,0)] if isinstance(m,list) else m
        if not i: face(row[::-1],color)
        else:
            for j in range(N):
                face([prev[j-1],prev[j],row[j],row[j-1]],color,soft)
        prev=row
    face(row,color)



def ball(p,r,m):
    tube([V(p)+V((0,0,r[2]*cos(i*pi/7))) for i in range(8)],
         [(max(.001,r[0]*sin(i*pi/7)),max(.001,r[1]*sin(i*pi/7))) for i in range(8)],m,10)
def star(p,w,h,m):
    tube([p+V((0,0,z)) for z in (-h,0,h)],[.001,w,.001],m,4)
ink=mat('Obsidian','151329')
ivory=mat('Opal','fff1cd',.27)
gold=mat('Electrum','efac50',.48)
night=mat('Indigo','302555')
legs=[]
STRAND=('Silk','Mid','Thread','Tip')
def spine(p,q,r,m,n=7):
    tube([p,q],[r,.004],m,n)
def limb(label,a,b,c,r,armor,accent):
    # Independent bones solved analytically below. Each toe stays put on stance.
    a,b,c=map(V,[a,b,c])
    legs.append((label,a,b,c))
    joint(label+'Hip',a)
    tube([a,a.lerp(b,.25),a.lerp(b,.74),b],[r*.75,r*1.22,r,r*.75],armor,8)
    ball(b,(r,r,r),ink)
    joint(label+'Shin',b)
    tube([b,b.lerp(c,.13),b.lerp(c,.22),b.lerp(c,.3),b.lerp(c,.78),c],
         [r*.7,r,r,r*.86,r*.48,.023],[armor,accent,armor,armor,ink],8)
    joint(label+'Foot',c)
def crystal(p,v,r,base,light):
    p,v=V(p),V(v)
    tube([p,p+.25*v,p+.72*v,p+v],[r*.8,r,r*.85,.005],[base,light,ivory],5)
def crab():
    shell=mat('Oxidised shell','853045',.36)
    rust=mat('Cinnabar','da4935',.34)
    ember=mat('Molten honey','ff750c',glow=1.1)
    spark=mat('Sunfire','ffdb53',glow=1.15)
    joint('Body',(0,0,.72))
    ball((0,0,.79),(.81,.75,.49),ink)
    for i in range(4):
        z=.53+i*.085
        tube([(0,0,z),(0,0,z+.065)],[(.65+i*.04,.69),(.68+i*.04,.7)],shell if i%2 else gold,14)
    tube([(0,0,.81),(0,0,.92),(0,0,.98),(0,.03,1.18),(0,.06,1.29)],
         [(.89,.82),(.96,.88),(.91,.83),(.73,.65),(.46,.43)],[shell,gold,rust,shell],12)
    for i in range(12):
        a=i*tau/12
        u=V((cos(a),sin(a),0))
        crystal(u*.53+V((0,0,1.08)),u*.23+V((0,0,.37+.14*(i%2))),.125,rust,ember)
        ball(u*.855+V((0,0,.972)),(.07,.07,.07),gold)
    joint('Crown',(0,0,1.2),'Body')
    crystal((0,0,1.18),(0,.12,.91),.28,ember,spark)
    for s in (-1,1):
        for i in range(3):
            y=(i-1)*.52
            limb(f'{s}_{i}',(.52*s,y*.83,.7),(1.2*s,y*1.45,.94-.08*i),
                 ((1.38-.12*abs(i-1))*s,y*1.94,.035),.125,shell,ember)
        joint('Eye'+str(s),(.28*s,-.62,.94),'Body')
        tube([(.28*s,-.62,.94),(.35*s,-.82,1.19)],[.108,.066],gold)
        ball((.35*s,-.82,1.19),(.156,.143,.15),ink)
        ball((.35*s,-.928,1.21),(.086,.048,.095),spark)
        for i in range(3):
            x=s*(.06+i*.098)
            spine((x,-.73,.86),(x*.7,-.85,.61),.065,ivory)
        joint('Arm'+str(s),(.65*s,-.42,.71),'Body')
        tube([(.65*s,-.42,.71),(1.15*s,-.77,.57),(1.04*s,-1.08,.87)],[.18,.215,.145],shell)
        joint('Claw'+str(s),(1.04*s,-1.08,.87),'Arm'+str(s))
        ball((1.01*s,-1.24,.92),(.335,.39,.33),rust)
        tube([(1.18*s,-1.24,.94),(1.24*s,-1.61,1.),(1.09*s,-1.91,.95),(.88*s,-2.05,.88)],
             [.21,.185,.096,.008],[rust,shell,ivory])
        for i in range(3):
            crystal(((.82+i*.17)*s,-1.24,1.13),(.06*s,-.03,.22+.095*(i%2)),.09,gold,ember)
        joint('Thumb'+str(s),(.89*s,-1.38,.88),'Claw'+str(s))
        tube([(.89*s,-1.38,.88),(.69*s,-1.59,.84),(.69*s,-1.81,.87),(.8*s,-1.96,.89)],
             [.17,.14,.08,.008],[rust,shell,ivory])
        for i in range(3):
            spine((.71*s,-1.58-i*.08,.87),(.84*s,-1.62-i*.08,.87),.038,gold)

def hunter():
    coat=mat('Deep lagoon','135668')
    crest=mat('Blue jade','139997',.34)
    glow=mat('Cave phosphor','40ffdd',glow=1.4)
    coral=mat('Gill coral','f83e7e',glow=.55)
    joint('Body',(0,0,.76))
    tube([(0,-.96,.91),(0,-.58,.85),(0,.12,.78),(0,.7,.76),(0,.96,.78)],
         [(.26,.26),(.49,.5),(.34,.32),(.45,.44),(.22,.24)],coat,14,soft=True)
    for i in range(6):
        y=-.64+i*.255
        z=1.27-.18*sin(i*pi/5)-i*.029
        tube([(0,y-.18,z-.06),(0,y,z),(0,y+.23,z+.09)],
             [(.29,.07),(.31,.107),.009],[night,crest],8)
        spine((0,y,z), (0,y+.24,z+.32-i*.034),.075,glow)
    for s in (-1,1):
        for i in range(2):
            y=-.59+1.24*i
            limb(f'{s}_{i}',(.31*s,y,.83),(.55*s,y+(.28 if i==0 else -.28),.49),
                 (.55*s,y-.04,.11),.175,coat,crest)
            ball((s*.55,y-.075,.115),(.17,.21,.115),night)
            for k in (-1,0,1):
                spine((s*.55+k*.078,y-.19,.11),(s*.55+k*.085,y-.35,.037),.049,ivory)
        joint('Flank'+str(s),(0,0,.75),'Body')
        for i in range(9):
            y=-.62+.16*i
            x=.44-.12*sin(pi*i/8)
            ball((s*x,y,.94+.061*cos(i*2)),(.055,.058,.052),glow if i%2==0 else crest)
    joint('Head',(0,-.78,1.03),'Body')
    ball((0,-1.1,1.1),(.48,.49,.42),coat)
    ball((0,-1.46,1.),(.339,.268,.185),crest)
    ball((0,-1.688,1.04),(.159,.075,.09),ink)
    star(V((0,-1.49,1.33)),.092,.147,glow)
    for s in (-1,1):
        ball((s*.29,-1.425,1.205),(.145,.101,.117),ink)
        ball((s*.307,-1.499,1.222),(.098,.044,.069),glow)
        ball((s*.307,-1.538,1.222),(.018,.012,.06),ink)
        spine((s*.14,-1.45,1.34),(s*.56,-1.15,1.44),.103,night)
        tube([(s*.285,-1.04,1.31),(s*.418,-.94,1.53),(s*.52,-.72,1.76)],[.16,.1,.008],[night,glow])
        spine((s*.219,-1.58,.957),(s*.245,-1.64,.625),.074,ivory)
        for i in range(3):
            joint(f'Gill{s}_{i}',(.35*s,-1.02,1.05),'Head')
            p=V((.35*s,-1.02,1.05))
            d=V(((.55-.08*i)*s,.3+.13*i,.42-.29*i))
            tube([p,p+.6*d,p+d],[.076,.054,.003],coral)
            for j in range(1,6):
                q=p+d*(j/7)
                spine(q,q+V((s*.025,.12,.134-.011*j)),.036,coral if j%2 else glow)
    joint('Jaw',(0,-1.13,.91),'Head')
    ball((0,-1.38,.825),(.293,.321,.093),night)
    for i in range(6):
        joint('Tail'+str(i),(0,.84+.29*i,.77),'Body' if not i else 'Tail'+str(i-1))
        r=.209-.023*i
        tube([(0,.79+.29*i,.77),(0,1.08+.29*i,.77),(0,1.15+.29*i,.77)],[r,r*.87,r*.84],[coat,glow])
    for s in [-1,1]:
        tube([(0,2.38,.77),(.17*s,2.65,.78),(.3*s,3.04,.89)],[.06,(.15,.053),.004],[crest,glow])

def bloom():
    plum=mat('Aubergine','502369')
    iris=mat('Iris','9051d8')
    pink=mat('Orchid silk','f778cf',glow=.55)
    lumen=mat('Moon nectar','fff19d',glow=2.)
    mint=mat('Dew','41ffe5',glow=1.6)
    # Body leans and drifts. Whirl turns everything around the upright axis.
    joint('Body',(0,0,1.58))
    joint('Whirl',(0,0,1.58),'Body')
    tube([(0,0,.91),(0,0,1.42),(0,0,1.85),(0,0,2.1),(0,0,2.27)],
         [.05,.46,.58,.46,.04],[iris,night,plum,iris],16)
    for i in range(3):
        h=1.5+i*.14
        tube([(0,0,h),(0,0,h+.033)],[.51+i*.047,.51+i*.047],gold,16)
    joint('Eye',(0,-.42,1.72),'Whirl')
    for y,r,m in [(-.47,.304,gold),(-.54,.267,ink),(-.58,.223,lumen),(-.65,.123,plum)]:
        ball((0,y,1.71),(r,.076,r),m)
    star(V((0,-.735,1.71)),.047,.113,mint)
    joint('Bud',(0,0,2.),'Whirl')
    crystal((0,0,2.),(0,0,.61),.22,pink,lumen)
    for i in range(8):
        a=tau*i/8
        u=V((cos(a),sin(a),0))
        v=V((-sin(a),cos(a),0))
        up=V((0,0,1))
        joint('Petal'+str(i),u*.31+1.91*up,'Whirl')
        # Folded lobes with raised central veins and pearl edges.
        for sign in (-1,1):
            last=None
            for j,(d,r,h) in enumerate([(.29,.06,1.93),(.53,.19,2.18),(.86,.293,2.24),(1.1,.195,2.06),(1.27,.006,1.83)]):
                p=u*d+up*(h+.12*(i%2))
                row=[vert(p),vert(p+v*r*sign-up*r*.54)]
                if last:
                    face([*last,*row[::-1]],[plum,iris,pink,iris][j-1])
                    tube([verts[last[1]],verts[row[1]]],[.022,.017],gold,5)
                    if sign==1:tube([verts[last[0]],p],[.024,.016],pink,5)
                last=row
        ball(p,(.062,.062,.083),lumen)
        # Long and short tentacles alternate. Four joints share each skin ring.
        reach=1.12 if i%2 else .92
        path=[V((0,0,1.44))+u*.39]
        for out,side,down in [(.2,.02,.31),(.1,.08,.35),(-.08,.1,.34),(-.1,.07,.28)]:
            path.append(path[-1]+(u*out+v*side-up*down)*reach)
        names=[f'{bone}{i}' for bone in STRAND]
        for j,name in enumerate(names):
            joint(name,path[j],names[j-1] if j else 'Whirl')
        points,radii,bones,colors=[],[],[],[]
        for k in range(13):
            f=k/12*4
            j=min(3,int(f))
            q=f-j
            before=path[max(0,j-1)]; after=path[min(4,j+2)]
            c0,c1=path[j],path[j+1]
            points.append(.5*(2*c0+(c1-before)*q+(2*before-5*c0+4*c1-after)*q*q+(3*c0-before-3*c1+after)*q**3))
            radii.append(.098*(1-k/12)**.8+.02)
            # Blend half a segment either side of a joint to bend without creases.
            near=round(f)
            w=f-near+.5
            bones.append({names[j]:1.} if near in (0,4) else {names[near-1]:1-w,names[near]:w} if 0<w<1 else {names[j]:1.})
            colors.append([plum,plum,iris,iris,iris,pink,pink][min(6,k//2)])
        tube(points,radii,colors,7,bones=bones,soft=True)
        for k in (3,5,7):
            globals()['part']=names[k//3]
            ball(points[k],(radii[k]*1.3,)*2+(.02,),gold)
        globals()['part']=names[3]
        end=points[-1]
        # A forked fin and lantern seed carry the light on the outside of the spin.
        for sign in (-1,1):
            fin=[vert(points[-3]),vert(points[-2]+v*.12*sign+u*.02),vert(end+v*.05*sign-up*.13),vert(end)]
            face(fin,pink)
        star(end-up*.05,.09,.17,mint if i%2 else lumen)
        ball(end,(.094,.094,.035),gold)
        joint('Sepal'+str(i),u*.22+2.06*up,'Whirl')
        tube([u*.22+2.06*up,u*.405+2.32*up,u*.52+2.53*up],[.063,(.13,.052),.005],[iris,pink],7,axis=v)

def sovereign():
    # A reliquary carried on six legs. The split elytra are vaulted leaded
    # windows with an iris in each pane, opening over a caged sun.
    jade=mat('Verdigris','127d88',.42)
    blue=mat('Midnight enamel','1c2753',.52)
    glass=mat('Peacock glass','18cfbe',.25,glow=.34)
    violet=mat('Iolite','7834ab',.32,glow=.25)
    mint=mat('Cold flame','71fff2',glow=1.65)
    fire=mat('Heart fire','ff7315',glow=1.75)
    light=mat('Dawn','ffd044',glow=2.2)
    joint('Body',(0,0,1.34))
    ball((0,.38,1.43),(1.19,1.86,.94),ink)
    for i in range(5):
        y=.4*i
        tube([(0,y,1.43),(0,y+.12,1.43),(0,y+.33,1.43)],
             [(1.2-.048*i,.93),(1.21-.048*i,.96),(1.14-.06*i,.89)],[gold,blue],14)
    joint('Sun',(0,1,2.1),'Body')
    ball((0,1.03,2.02),(.88,.96,.89),fire)
    for i in range(10):
        a=tau*i/10
        u=V((cos(a),sin(a),0))
        tube([V((0,1,2.02+.95*sin(b)))+u*(.96*cos(b)) for b in (0,.4,.85,1.2,1.55)],
             [.065,.07,.058,.04,.026],gold,6)
    star(V((0,1,2.76)),.34,.57,light)
    joint('Mask',(0,-.7,1.76),'Body')
    tube([(0,y,z) for y,z in [(-.39,1.66),(-.67,1.74),(-.8,1.76),(-1.26,1.73),(-1.78,1.53),(-2.01,1.24)]],
         [(.93,.68),(1.15,.88),(1.12,.91),(.97,.82),(.69,.66),(.25,.23)],[jade,gold,blue,ink,jade],12)
    tube([(0,-.84,2.61),(0,-1.23,2.52),(0,-1.8,2.15),(0,-2.14,1.61),(0,-2.13,1.12)],
         [(.16,.11),(.44,.16),(.32,.14),(.16,.085),.006],[gold,ivory,ivory,gold],6)
    star(V((0,-1.76,2.31)),.195,.35,fire)
    for s in (-1,1):
        for i in range(3):
            y=(i-1)*.86+.21
            label=f'{s}_{i}'
            a=V((s*.78,y,1.4))
            b=V((s*(2.18-.31*abs(i-1)),y*1.72,1.93-.21*i))
            c=V((s*(2.56-.55*abs(i-1)),y*2.35-.13,.055))
            limb(label,a,b,c,.235,blue,gold)
            toe=c+V((s*.26,-.37,.012))
            tube([c+V((0,0,.24)),c+V((s*.12,-.13,.09)),toe],[.097,.125,.01],[gold,ivory],6)
            joint(label+'Spur',b,label+'Shin')
            tube([b,b.lerp(c,.2),b.lerp(c,.56)],[.285,.325,.075],[jade,blue],7)
            crystal(b,(s*.28,.08,.51),.21,gold,glass)
            for k in (0,1):
                p=b.lerp(c,.35+k*.14)+V((s*.19,0,0))
                spine(p,p+V((s*.25,.14,.18)),.11,ivory)
        joint('Brow'+str(s),(s*.71,-1.25,1.86),'Mask')
        for i in range(3):
            p=(s*(.477+i*.16),-1.855+.155*i,1.803+.088*i)
            ball(p,(.174-i*.026,.134,.171-i*.018),light if not i else fire)
        # Crown tines curve back, leaving the face and the lantern readable from above.
        tube([(s*.24,-1.94,1.99),(s*.79,-1.62,2.27),(s*1.14,-1.25,2.49),
              (s*1.34,-1.22,2.86),(s*1.16,-1.28,3.32),(s*.77,-1.57,3.68)],
             [.065,.214,.23,.17,.1,.005],[ivory,gold,jade,gold,ivory],8)
        for i in range(2):
            x=s*(1.09+.18*i)
            crystal((x,-1.28,2.45+i*.36),(s*(.77-.31*i),-.23,.39+.32*i),.168,jade,mint)
        joint('Sickle'+str(s),(s*.62,-1.44,1.36),'Mask')
        tube([(s*x,y,z) for x,y,z in [(.62,-1.44,1.36),(1.06,-1.73,1.05),(1.18,-2.17,1.04),
              (1.03,-2.61,1.13),(.65,-2.97,1.37),(.19,-3.12,1.7)]],
             [.25,.34,(.22,.33),(.145,.259),(.068,.165),.006],[blue,gold,jade,ivory,ivory],8)
        for i in range(3):
            x=1.07-.042*i
            spine((s*x,-2.04-.216*i,1.12),(s*(x-.383),-2.27-.216*i,1.26),.123,ivory)
        crystal((s*1.14,-1.95,1.18),(s*.46,-.34,.42),.2,gold,fire)
        joint('Fan'+str(s),(s*.72,-.31,1.94),'Body')
        for i in range(5):
            p=V((s*.82,-.26,1.97))
            q=V((s*(.62+.25*i),3.12-.29*i,1.28+.07*i))
            tube([p,p.lerp(q,.51),p.lerp(q,.81),q],[.065,(.238,.066),(.223,.075),.01],
                 [jade,violet,mint if i%2 else glass],6)
        joint('Wing'+str(s),(s*.81,-.43,2.18),'Body')
        def panel(t,u):
            w=.45+1.14*sin(pi*t)**.72
            return V((s*(.069+.38*(1-t)**5+.42*t**6+w*u),-.49+t*3.47,
                      2.45+.73*sin(t*pi)-.46*t+.33*sin(u*pi)-.88*u*u))
        def trace(seq,r,m):
            tube([panel(t,u) for t,u in seq],[r]*len(seq),m,6)
        for i in range(12):
            for j in range(6):
                color=(blue,jade,glass,violet,blue,jade)[j]
                if (i+j)%5==0: color=night
                face([vert(panel((i+a)/12,(j+b)/6)) for a,b in [(0,0),(0,1),(1,1),(1,0)]],color)
        for j in range(7):
            trace([(i/12,j/6) for i in range(13)],.054 if j in [0,6] else .023,gold if j%3==0 else ink)
        for i in [0,2,5,8,10,12]:
            trace([(i/12,j/6) for j in range(7)],.037 if i%2==0 else .024,gold if i!=5 else ink)
        for i in (3,6,9,11):
            p=panel(i/12,.92)
            crystal(p,(s*.45,.45,.11),.154,blue,glass)
        p=panel(.54,.42)
        for r,z,m in [(.49,.02,gold),(.433,.062,ink),(.315,.131,mint),(.202,.19,blue)]:
            ball(p+V((0,0,z)),(r*.82,r*1.44,.105),m)
        star(p+V((0,0,.27)),.132,.29,light)
        joint('Tassel'+str(s),panel(1,.52),'Wing'+str(s))
        p=panel(1,.52)
        tube([p,p+V((s*.22,.68,-.21)),p+V((s*.16,1.14,-.17))],[.11,.066,.025],[gold,jade],7)
        star(p+V((s*.16,1.14,-.17)),.147,.305,mint)

def sovereign_motion():
    # All accents are in authored frames. Combat seeks to 30, 24 and 66
    # respectively, even when a client joins halfway through a windup.
    def ease(a,b):
        u=max(0,min(1,(frame-a)/(b-a)))
        return u*u*(3-2*u)
    def accent(a,b,c,d):
        return ease(a,b)*(1-ease(c,d))

    shear,reap,nova=name=='Attack',name=='Reap',name=='Nova'
    wind=accent(0,17,23,30) if shear else 0
    snap=accent(22,30,31,45) if shear else 0
    coil=accent(0,13,16,24) if reap else 0
    cut=accent(17,24,25,39) if reap else 0
    twist=34*coil-30*cut
    # Compress, unfurl, lift off on the quickening downbeats, stall at the
    # apex, then drive all six feet into the ground in the last six frames.
    crouch=accent(0,9,10,20) if nova else 0
    flight=accent(16,43,59,66) if nova else 0
    flare=accent(47,60,61,67) if nova else 0
    slam=accent(60,66,66,74) if nova else 0
    bounce=accent(67,73,73,83) if nova else 0
    charge=accent(10,53,60,69) if nova else 0
    flutter=accent(11,24,52,60) if nova else 0
    beat=tau*(2.5*t+6*t*t)
    wilt=accent(0,16,18,55) if name=='Death' else 0
    forward=.57*cut-.26*coil+.81*snap-.39*wind-.16*hit-.24*flight+.13*slam
    rise=(.26*cut-.25*coil+.057*wave+.066*pace*cos(2*w)+.21*wind-.14*snap
          -.34*crouch+1.01*flight+.26*flare-.34*slam+.14*bounce-.93*fall+.23*recoil
          +.078*flutter*sin(beat-1.6))
    pose('Body',10*coil-15*cut+3*wave-13*wind+7*snap-10*flight+8*slam-14*recoil+6*fall,
         3*pace*wave+10*hit+9*fall+9*coil-7*cut+4*flight*sin(2*w),twist+2*wave+5*hit,rise,forward)
    pose('Mask',-4*wave-11*wind+6*snap-13*flare+6*slam+15*fall-13*hit,6*wave+7*recoil,
         .46*twist+5*wave+13*fall)
    pose('Sun',0,0,360*t if name=='Idle' else 720*ease(11,71) if nova else 0,
         up=1.22*charge+.29*flare+.32*slam-.62*fall)
    for s in (-1,1):
        side=str(s)
        pose('Brow'+side,2*wave+6*hit-12*flare,s*(-5*wind+6*fall+14*flight))
        pose('Sickle'+side,(22*coil-30*cut if s==1 else 0)-5*wave+10*wind-5*snap-16*recoil-10*fall,
             0,s*(29*coil-7*cut+3*wave+50*wind-9*snap+28*charge+24*fall+12*tremor))
        # Hard glass covers open like a pair of shutters. Thin flight fans
        # whip through a much wider stroke underneath. Offset the two hinges.
        delay=1.6 if s==1 else 0
        spread=accent(6+delay,23+delay,67,84+delay) if nova else 0
        brake=accent(15,22,22,29) if nova else 0
        flick=accent(4+delay,12,16,29) if shear else 0
        counter=(coil if s==1 else cut)
        idle=accent(15+5*s,29+5*s,30+5*s,51+5*s) if name=='Idle' else 0
        pulse=sin(beat+.14*s)
        stroke=flutter*(pulse+.21*sin(2*beat-.7))
        roll=4*wave+14*idle+9*pace*sin(2*w)+18*flick+20*counter+16*wilt-12*fall
        pose('Wing'+side,roll+35*spread+14*stroke+19*flare-28*slam+9*bounce,
             -s*(4*wave+13*spread+11*wilt+6*stroke+10*counter),
             -s*(5+4*wave+16*idle+6*pace+32*flick+48*counter+73*spread+14*brake+6*stroke+14*slam+42*wilt+16*fall))
        pose('Fan'+side,6*wave+14*idle+22*counter+15*flick+26*spread+31*stroke+22*flare-27*slam+12*tremor,
             -s*(9*charge+9*flutter*cos(beat)),-s*(4+3*wave+23*counter+20*flick+52*spread+9*stroke+37*wilt))
        pose('Tassel'+side,12*sin(w*2+s)+19*snap+24*flutter*sin(beat-1.1)+28*slam-18*bounce,
             0,s*(9*wave+18*wilt+16*counter+16*flutter*cos(beat)))
    for j,leg in enumerate(legs):
        stride(*leg,w+j*pi,forward,fall,rise,flight)


{'orivane':sovereign,'gloamstalker':hunter,'cinderclasp':crab,'veilbloom':bloom}[key]()
mesh=bpy.data.meshes.new(key.title())
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new(key+" shell",mesh)
link(obj)
for m in mats: mesh.materials.append(m)
for p,i,soft in zip(mesh.polygons,ids,smooth):
    p.material_index=i
    p.use_smooth=soft
for name,indices in weights.items():
    group=obj.vertex_groups.new(name=name)
    for index,w in indices: group.add([index],w,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
assert not mesh.validate(), "Invalid geometry"
uv=mesh.uv_layers.new()
for p in mesh.polygons:
    idx=max(range(3),key=lambda j: abs(p.normal[j]))
    for i in p.loop_indices:
        point=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=(point[(idx+1)%3]*.35,point[(idx+2)%3]*.35)
arm=bpy.data.armatures.new(key.title())
rig=bpy.data.objects.new(key.title(),arm)
link(rig)
obj.parent=rig
obj.modifiers.new("Scales", 'ARMATURE').object=rig
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(p,parent) in joints.items():
    b=arm.edit_bones.new(name)
    b.head=p
    b.tail=p+V((0,0,.25))
    if parent: b.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
rig.animation_data_create()
def pose(name,x=0,y=0,z=0,up=0,forward=0):
    b=rig.pose.bones[name]
    b.rotation_mode='XYZ'
    b.rotation_euler=tuple(map(radians,(x,z,-y)))
    b.location=(0,up,forward)
    for field in ['rotation_euler','location']: b.keyframe_insert(field,frame=frame)
def curve(*samples):
    return float(np.interp(t,np.linspace(0,1,len(samples)),samples))

def place(bone,p,rotation):
    # Convert an absolute joint transform to the rest basis of a vertical bone.
    b=rig.pose.bones[bone]
    base=b.bone.matrix_local
    b.matrix_basis=base.inverted() @ Matrix.Translation(p) @ rotation.to_matrix().to_4x4() @ base.to_3x3().to_4x4()
    for field in ('rotation_quaternion','location'):
        b.keyframe_insert(field,frame=frame)

def stride(label,a,b,c,phase,spring,fall,up,flight=0):
    s=int(label.split('_')[0])
    offset=V((0,-spring,up))
    hip=a+offset
    if key=='orivane':
        pivot=V((0,0,1.34))
        rotated=rig.pose.bones['Body'].rotation_euler.to_matrix() @ V((a.x,a.z-1.34,-a.y))
        hip=pivot+offset+V((rotated.x,-rotated.z,rotated.y))
    # The stance half travels backwards at the same speed as the actor.
    # Return on an elevated cubic arc with matching endpoint velocities.
    cycle=(phase/tau+.25)%1
    swing=min(1.,cycle*2)
    step=2*swing*swing*(3-2*swing)-2*cycle-.5 if cycle<.5 else 1.5-2*cycle
    rate=1.35 if name=='Walk' else 2.8
    scale=1 if key=='orivane' else .82 if key=='cinderclasp' else .86
    travel=rate*length/60/scale if pace else 0
    lift=.155*pace*sin(pi*swing)**2
    foot=c+V((s*(.22*fall-.52*flight),-travel*step-.55*spring+.36*flight,lift+1.18*flight))
    line=foot-hip
    d=line.length
    first,second=(b-a).length,(c-b).length
    center=(first**2-second**2+d*d)/(2*d)
    axis=line.normalized()
    pole=(b-a-axis*(b-a).dot(axis)).normalized()
    knee=hip+axis*center+pole*max(0,first**2-center**2)**.5
    place(label+'Hip',hip,(b-a).rotation_difference(knee-hip))
    place(label+'Shin',knee,(c-b).rotation_difference(foot-knee))
    place(label+'Foot',foot,Euler((.32*pace*max(0,cos(phase)),0,0)).to_quaternion())

def radial(bone,i,angle,twist=0):
    a=tau*i/8
    pose(bone,angle*sin(a),-angle*cos(a),twist)

# Veilbloom whirls once around before contact on frame 39. Every tentacle angle
# follows from the turn: speed lifts the whole arm, each joint lags the last.
WHIRL=[(0,0),(4,-12),(12,-52),(15,-55),(35,396),(40,388),(47,356),(54,361),(60,360)]
CAST=39
def track(keys,at):
    at=min(max(at,keys[0][0]),keys[-1][0])
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if at<=b:
            u=(at-a)/(b-a)
            return x+(y-x)*u*u*(3-2*u)
def sprung(goal,stiff,damp,length):
    # Quarter-frame steps of a damped spring, sampled once per frame.
    x=goal(0); speed=0; out=[]
    for n in range(length*8+1):
        if n%8==0: out.append(x)
        speed+=(stiff*(goal(n/8)-x)-damp*speed)/8
        x+=speed/8
    return out
def sample(values,at):
    at=min(max(at,0),len(values)-1)
    n=int(at)
    return values[n]+(values[min(n+1,len(values)-1)]-values[n])*(at-n)
def turning(at):
    return abs(track(WHIRL,at+.5)-track(WHIRL,at-.5))
LIFT=sprung(lambda at: min(1.,(turning(at)/24)**1.4) if at>14 else -.17*track([(0,0),(12,1),(15,1)],at),.34,.52,60)
SWEEP=sprung(lambda at: track(WHIRL,at),1.1,1.35,60)

def swing(bone,i,lift=0,side=0,turn=0,back=0):
    """Lift outwards, bend along the circle, turn upright, and stream back."""
    from mathutils import Quaternion
    a=tau*i/8
    b=rig.pose.bones[bone]
    b.rotation_mode='QUATERNION'
    b.rotation_quaternion=(Quaternion((1,0,0),radians(back)) @ Quaternion((0,1,0),radians(turn))
        @ Quaternion((cos(a),0,-sin(a)),radians(side)) @ Quaternion((sin(a),0,cos(a)),radians(lift)))
    b.keyframe_insert('rotation_quaternion',frame=frame)

def squash(amount):
    b=rig.pose.bones['Whirl']
    b.scale=(1+amount*.55,1-amount,1+amount*.55)
    b.keyframe_insert('scale',frame=frame)

def veil_motion():
    f=frame
    stream=0
    lift=[0,0,0,0]; side=[0,0,0,0]
    wilt=tremble=0
    if name in ('Idle','Walk','Run'):
        # A jellyfish stroke: quick squeeze, slow glide. Idle holds two of them.
        beat=w*2 if name=='Idle' else w
        stroke=lambda lag: sin(beat-lag+.55*sin(beat-lag))
        size={'Idle':1.,'Walk':1.25,'Run':1.6}[name]
        s=stroke(0)
        drift=sin(w)
        pose('Body',{'Idle':2.5*sin(w+1.),'Walk':13+4*s,'Run':25+5*s}[name],4.5*drift if not pace else 3*drift,0,
             .075*size*stroke(.9),0)
        pose('Whirl',0,0,7*drift if not pace else 5*drift)
        squash(.05*size*s)
        pose('Eye',4*sin(w+.6),0,8*sin(2*w+.4))
        pose('Bud',0,0,14*drift,up=.045*size*stroke(1.6))
        stream={'Idle':0,'Walk':17,'Run':31}[name]
        for i in range(8):
            q=i*pi/4
            ripple=sin(w*2+q) if not pace else sin(w+q)
            radial('Petal'+str(i),i,13*size*s+3.5*ripple,3*drift)
            radial('Sepal'+str(i),i,9*size*stroke(.5)+3*ripple)
            for j,bone in enumerate(STRAND):
                lag=.75*(j+1)
                swing(bone+str(i),i,(9+2*j)*size*stroke(lag)+(5 if j==0 else 2)*sin(w+q-lag),
                      (4+3*j)*sin(w+q*2-lag),4*sin(w-lag) if j==0 else 0,stream*(.7 if j==0 else .34))
        return
    if name=='Attack':
        turn=track(WHIRL,f)
        gather=track([(0,0),(12,1),(15,1),(21,0),(60,0)],f)
        spin=min(1.,LIFT[f]) if LIFT[f]>0 else 0
        fling=track([(0,0),(24,0),(30,.55),(CAST,1),(47,.25),(60,0)],f)
        pose('Body',-13*gather+track([(0,0),(28,0),(CAST,17),(50,-4),(60,0)],f),0,0,
             track([(0,0),(12,-.2),(15,-.21),(27,.46),(34,.44),(46,-.09),(54,.03),(60,0)],f),
             track([(0,0),(14,-.2),(30,-.06),(CAST,.24),(50,-.03),(60,0)],f))
        pose('Whirl',0,0,turn)
        squash(.13*gather-.11*spin+.1*track([(0,0),(36,0),(43,1),(51,-.3),(60,0)],f))
        pose('Eye',0,0,0,up=.03*spin,forward=.07*fling-.05*gather)
        pose('Bud',0,0,-60*gather,up=-.1*gather+.24*spin)
        petal=track([(0,0),(12,66),(16,68),(21,-14),(30,-20),(CAST,-34),(47,14),(54,-3),(60,0)],f)
        for i in range(8):
            behind=sample(SWEEP,f-.4)-turn
            radial('Petal'+str(i),i,petal+5*spin*(i%2),max(-26,min(26,.55*behind)))
            radial('Sepal'+str(i),i,-.55*petal+22*spin)
            for j,bone in enumerate(STRAND):
                late=1.7*j+.35*(i%2)
                here=sample(LIFT,f-late)
                before=sample(LIFT,f-late+1.7) if j else 0
                arm=(84 if i%2 else 74)*(here-before)
                curl=[0,7,9,13][j]*spin
                inward=[-16,-20,-24,-28][j]*gather
                trail=sample(SWEEP,f-.42*(j+1))-sample(SWEEP,f-.42*j)
                trail=max(-30,min(30,trail))
                swing(bone+str(i),i,arm+curl+(inward if LIFT[f]<=.02 else inward*(1-spin)),
                      0 if j==0 else trail*.9,trail*.9 if j==0 else 0)
        return
    if name=='Hit':
        blow=curve(0,1,.45,-.24,.08,0)
        late=curve(0,.3,1,.35,-.3,0)
        pose('Body',-19*blow,8*blow,0,.05*blow,-.13*blow)
        pose('Whirl',0,0,-26*late)
        squash(.14*blow)
        pose('Eye',9*blow,0,0,forward=-.06*blow)
        pose('Bud',0,12*late,30*late,up=-.07*blow)
        for i in range(8):
            radial('Petal'+str(i),i,38*blow-9*late,-14*late)
            radial('Sepal'+str(i),i,18*late)
            for j,bone in enumerate(STRAND):
                swing(bone+str(i),i,(34 if j==0 else 12)*(late if j else blow)-(9*j*blow),
                      (-6*j)*late,-18*late if j==0 else 0,-10*blow)
        return
    # Death: one last gasp, a slow unwinding fall, then the veil spreads out.
    gasp=curve(0,1,.8,.12,0,0,0,0,0,0,0)
    sink=curve(0,-.05,-.04,.16,.5,.86,1.,.955,1,1,1)
    spread=curve(0,0,.02,.1,.28,.62,.93,1.05,1,1,1)
    droop=curve(0,0,0,.12,.3,.52,.78,.95,1.03,1,1)
    shiver=sin(t*46)*max(0,1-t)**2*.8
    pose('Body',-9*gasp+7*droop,6*droop,0,.2*gasp-1.02*sink,0)
    pose('Whirl',0,0,190*curve(0,-.06,-.02,.18,.48,.77,.94,1,1,1,1)+2*shiver)
    squash(-.09*gasp+.12*curve(0,0,0,0,0,.2,1,.45,.62,.6,.6))
    pose('Eye',24*droop,0,0,forward=-.05*droop)
    pose('Bud',0,24*droop,0,up=.18*gasp-.2*droop)
    for i in range(8):
        radial('Petal'+str(i),i,34*gasp-(44+9*(i%3))*droop+5*shiver,10*droop)
        radial('Sepal'+str(i),i,20*gasp-52*droop)
        for j,bone in enumerate(STRAND):
            swing(bone+str(i),i,[80,2,6,7][j]*spread+[24,14,10,8][j]*gasp-[0,16,18,16][j]*sin(pi*min(1,droop))*.6+4*shiver,
                  [0,7,9,11][j]*(1 if i%2 else -1)*spread,(-24 if j==0 else 0)*(droop*(1-droop))*3)

attack={'orivane':48,'cinderclasp':32,'gloamstalker':36,'veilbloom':60}[key]
clips=[('Idle',96),('Walk',24),('Run',18),('Attack',attack),('Hit',14),('Death',54)]
if key=='orivane':
    clips[-1:]=[('Reap',40),('Nova',86),('Death',69)]
for name,length in clips:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        pace=1 if name=='Walk' else 1.48 if name=='Run' else 0
        fall=curve(0,0,.07,.29,.77,1,.91,1,1) if name=='Death' else 0
        hit=curve(0,1,.55,.13,0) if name=='Hit' else 0
        wind=curve(0,.35,1,1,0,0,0) if name=='Attack' else 0
        snap=curve(0,0,0,0,.14,1,.62,.22,0) if name=='Attack' else 0
        wave=sin(w)*(1-fall)
        recoil=curve(0,1,.65,0,0,0,0,0,0) if name=='Death' else 0
        tremor=sin(w*4)*fall*(1-t) if name=='Death' else 0
        if key=='orivane':
            sovereign_motion()
        elif key=='cinderclasp':
            spring=.31*snap-.13*wind-.08*hit
            up=.036*wave+.042*pace*cos(2*w)+.082*wind-.12*snap-.39*fall+.1*recoil
            pose('Body',-6*wind+5*snap,9*fall,3*wave,up,spring)
            pose('Crown',5*wave+14*hit-25*fall,5*wave)
            for s in (-1,1):
                pose('Eye'+str(s),8*wave+47*fall+19*hit,0,s*7*cos(w))
                pose('Arm'+str(s),-38*wind+11*snap+13*hit+24*fall+5*s*wave-36*recoil+13*s*tremor,
                     0,s*(23*wind-23*snap+19*fall+6*pace*wave))
                pose('Claw'+str(s),-12*wind-14*fall,10*s*wave,s*(-13*snap+6*wave))
                pose('Thumb'+str(s),0,0,s*(-38*wind+6*snap-14*fall+4*wave-21*recoil+24*tremor))
            for j,leg in enumerate(legs):
                stride(*leg,w+j*pi,spring,fall,up)
        elif key=='gloamstalker':
            spring=.55*snap-.18*wind-.12*hit
            up=.026*wave-.037*cos(2*w)*pace-.17*wind+.125*snap-.45*fall+.06*recoil
            pose('Body',4*pace*wave+4*wind,15*fall,3*wave,up,spring)
            pose('Head',-19*wind+11*snap-12*hit+12*fall+4*wave-23*recoil,9*hit+18*fall,7*wave+16*wind-10*snap)
            pose('Jaw',3+2*wave+39*wind+5*snap+13*fall)
            for s in (-1,1):
                pose('Flank'+str(s))
                for i in range(3):
                    pose(f'Gill{s}_{i}',9*sin(w+i),s*(12*wave-27*wind),s*(11*wave-32*wind+42*fall))
            for i in range(6):
                pose('Tail'+str(i),4*sin(2*w-i*.7)+6*wind-5*snap-2*fall,
                     0,(10+pace*3)*sin(w-i*.72)*(1-fall)+11*fall+5*snap+12*tremor)
            for j,leg in enumerate(legs):
                stride(*leg,w+pi*(j//2+j%2),spring,fall,up)
        else:
            veil_motion()
    strip=rig.animation_data.nla_tracks.new()
    strip.name=name
    strip.strips.new(name,0,act)
    strip.mute=name!='Idle'
    act.use_fake_user=True
    rig.animation_data.action=None
scene.frame_start=0
scene.frame_end=96
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
bpy.data.libraries.write(str(art/(key+'.blend')),{scene},fake_user=True,compress=True)

print(key,result)
