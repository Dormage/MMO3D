"""Run in Blender 5's scripting workspace. Builds a separate scene and exports it.
Set ROOT to the Godot directory if running from an unsaved text block.
"""
import bpy, bmesh, numpy as np
from mathutils import Vector as V, Euler
from pathlib import Path
from math import sin, cos, pi, tau, radians
root = Path(globals().get("ROOT") or Path(__file__).resolve().parents[1])
out = root / 'assets/models/monsters/eclipse_seraph.glb'
scene = bpy.data.scenes.new("Eclipse Seraph")
bpy.context.window.scene = scene
scene.render.fps = 30
link = scene.collection.objects.link
# Woven solar damask. V runs from the hem to the waist.
n=768
v,u=np.mgrid[0:n,0:n]/n
a=(u*16%1-.5)*2
g=np.sin(v*67+np.cos(a*3)*3)*.035+np.cos(u*tau*16)*.096
ornament=np.abs(np.abs(a)-(.48+.36*np.cos(v*71)))<.048
border=((v>.04)&(v<.155)&ornament)|(np.abs(v-.03)<.007)|(np.abs(v-.166)<.004)
# Each pleat carries an eight-point star in a double arch of gold thread.
av=np.abs(a)
arch=(.17+.28*(1-av)**2)
border |= ((np.abs(v-arch)<.006)|(np.abs(v-arch-.051)<.003)) & (av<.96)
ry=np.abs(v-.265)*5
border |= (av**.54+ry**.54<.58) | (np.abs(np.hypot(av,ry)-.175)<.019)
glint=.023*np.sin(v*1001)+.014*np.cos(u*2321)
fold=1.-.44*av**2
rgba=np.stack((.93-.38*v+g+glint,.36-.33*v+g+glint,.128+.22*v+glint,v*0+1),axis=2)
rgba[v<.17,:3]=[.255,.084,.286]
rgba[border]=[1,.82,.39,1]
rgba[:,:,:3]*=fold[:,:,None]
rgba=rgba.clip(0,1)
tex = bpy.data.images.new('Solar damask',width=n,height=n,alpha=False)
tex.pixels.foreach_set(rgba.astype('f').ravel())
tex.pack()
mats=[]
def mat(name,h,metal=.12,rough=.44,glow=0,textured=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    c=[(k/255)**2.2 for k in bytes.fromhex(h)]+[1]
    m.diffuse_color=c
    for field,value in [('Base Color',c),('Metallic',metal),('Roughness',rough),
                        ('Emission Color',c),('Emission Strength',glow)]:
        p.inputs[field].default_value=value
    if textured:
        t=m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image=tex
        t.location=(-360,260)
        m.node_tree.links.new(t.outputs[0],p.inputs['Base Color'])
    mats.append(m)
    return len(mats)-1

silk=mat("Vermilion","e35319",.15,.42,textured=True)
gold=mat("Electrum","f7aa51",.69,.27,.15)
light=mat("Dawn","ffcf77",.49,.22,.33)
bronze=mat("Old gold","a1532b",.69,.35)
plum=mat("Vesper","27152f",.25)
ebony=mat("Obsidian","120a1f",.38)
web=mat("Twilight","462458",.18)
lilac=mat("Iris","845591",.35)
pearl=mat("Pearl","f6e1d0",.14,.36)
blush=mat("Shell","c58b7c",.19)
cream=mat("Porcelain","e6b89e",.17)
skin=mat("Alba","ffceb2",.02,.52)
hair=mat("Starlight","e4ddf0",.21)
shade=mat("Moonlight","a18eb4",.23)
scarlet=mat("Heartfire","ff351f",.29,.21,.94)
wine=mat("Garnet","980e38",.23)
star=mat("Corona","fff3bd",.11,.22,1.9)
uvmap={}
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
def tube(points,radii,m,N=10,axis=(1,0,0),bones=None,soft=True):
    # Transport the section frame along each curve.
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
def oval(p,r,m,rot=(0,0,0),N=10):
    R=Euler(tuple(map(radians,rot))).to_matrix()
    angles=[pi*(i/7-.5)*.94 for i in range(8)]
    tube([V(p)+R@V((0,0,r[2]*sin(t))) for t in angles],[(r[0]*cos(t),r[1]*cos(t)) for t in angles],m,N,R@V((1,0,0)))
def arc(p,r,m,N=4):
    tube(p,[r]*len(p),m,N)
def bez(a,b,c,k=9):
    return [V(a)*((1-t)**2)+V(b)*(2*t*(1-t))+V(c)*(t*t) for t in np.linspace(0,1,k)]
def stone(x,y,z,w,h,m=scarlet):
    tube([(x,y,z-h),(x,y,z-h*.13),(x,y,z+h*.22),(x,y,z+h)],
         [.001,(w,w*.62),(w*.91,w*.57),.002],[wine if m==scarlet else m,m,m],7,soft=False)
def jewel(x,y,z,w,h,m=scarlet):
    arc([(x,y,z-h),(x+w,y,z),(x,y,z+h),(x-w,y,z),(x,y,z-h)],w*.166,light)
    stone(x,y-.025,z,w*.87,h*.87,m)
def lathe(rows,m,N=28):
    for i,(z,w,d,y) in enumerate(rows):
        row=[vert((w*sin(tau*j/N),y-d*cos(tau*j/N),z)) for j in range(N)]
        if not i: face(row[::-1],m if type(m)==int else m[0])
        else:
            for j in range(N): face([prev[j-1],prev[j],row[j],row[j-1]],m if type(m)==int else m[i-1],True)
        prev=row
    face(row,m if type(m)==int else m[-1])
def garland(w,d,z,r,m,dip=0):
    arc([(w*sin(a),-d*cos(a),z-dip*abs(cos(a))**4) for a in np.linspace(0,tau,33)],r,m,6 if dip else 5)
joint('Grace',(0,0,2.38))
joint('Train',(0,0,2.38),'Grace')
def dress(a,t,offset=0):
    r=.356+1.23*t**1.18+.28*t**6+t*(.113*cos(16*a+.4*t)+.042*sin(8*a))+offset
    return V((r*sin(a),-r*cos(a)*(.92-.19*cos(a))+.31*t*t,2.43-t*2.293+t**6*(.054*cos(16*a)+.026*sin(7*a))))
for i in range(17):
    t=i/16
    row=[]
    for j in range(129):
        k=vert(dress(tau*j/128,t))
        row.append(k)
        uvmap[k]=(j/128,1-t)
        if i and j: face([prev[j-1],prev[j],row[j],row[j-1]],silk,True)
    prev=row
for t,r in [(1,.027),(.972,.012)]:
    arc([dress(a,t,.014) for a in np.linspace(0,tau,129)],r,gold)
# Liturgical panels closely follow the flared skirt.
for i in range(12):
    a=i*tau/12
    length=[.79,.525,.39,.45,.52,.62][min(i,12-i)%6]
    def panel(u,v):
        t=.015+v*(length-.069*abs(u))
        return dress(a+u*(.246-.071*v),t,.078+.028*sin(v*pi))
    for j in range(12):
        row=[vert(panel(u,j/11)) for u in np.linspace(-1,1,9)]
        if j:
            for k in range(8):
                m=gold if k in [0,7] or j==11 else (bronze if k in [3,4] else plum)
                face([prev[k],prev[k+1],row[k+1],row[k]],m,True)
        prev=row
    for s in [-1,1]:
        arc([panel(s*.94,v) for v in np.linspace(0,1,12)],.015,light)
        arc([panel(s*.56*sin(pi*v*2),v*.72+.18) for v in np.linspace(0,1,13)],.014,gold)
    arc([panel(u,1) for u in np.linspace(-1,1,9)],.018,gold)
    p=panel(0,.886)
    stone(*p,.064,.126,scarlet if i%2==0 else light)
joint('Torso',(0,0,2.38),'Grace')
lathe([(2.28,.431,.336,0),(2.42,.379,.297,0),(2.57,.301,.244,0),
       (2.78,.344,.289,0),(3.04,.512,.347,-.024),(3.216,.513,.292,0),
       (3.32,.361,.226,0),(3.394,.166,.149,0)],[gold,light,plum,gold,plum,plum,gold])
garland(.398,.306,2.48,.044,gold,.128)
garland(.315,.262,2.65,.026,light,.105)
garland(.2,.177,3.389,.03,light,.03)
jewel(0,-.335,2.422,.144,.191,star)
jewel(0,-.407,3.067,.126,.177)
for s in (-1,1):
    for j in range(3):
        q=V((s*(.114+j*.071),-.332+.021*j,3.015+.025*j))
        tube([q,q+V((s*.106,-.01,.087)),q+V((s*.138,0,.151))],[.021,.052,.003],gold,6,soft=False)
    arc(bez((s*.328,.193,3.224),(s*.316,.428,2.95),(0,.308,2.826)),.028,gold)
jewel(0,.333,2.837,.087,.15,star)
for s in [-1,1]:
    arc([(0,-.392,2.865),(s*.261,-.34,3),(s*.464,-.221,3.205)],.043,light)
    arc([(0,-.412,3.073),(s*.26,-.32,3.246),(s*.473,-.178,3.269)],.032,gold)
    arc([(s*.31,-.148,2.812),(s*.232,-.227,2.652),(0,-.315,2.508)],.023,gold)
    for i in range(3):
        stone(s*(.19+.078*i),-.276+.036*i,2.395-.05*i,.05,.106,gold)
tube([(0,0,3.31),(0,-.028,3.657)],[.149,.152],skin)
joint('Head',(0,0,3.451),'Torso')
lathe([(3.435,.065,.088,-.171),(3.498,.159,.165,-.106),(3.613,.249,.23,-.074),
       (3.747,.291,.272,-.042),(3.94,.298,.27,-.036),(4.13,.221,.214,0),(4.199,.035,.036,0)],skin,32)
oval((0,-.302,3.663),(.034,.033,.052),skin)
arc([(-.063,-.291,3.577),(0,-.307,3.569),(.063,-.291,3.577)],.011,wine)
oval((0,.109,3.892),(.36,.34,.487),hair,N=20)
oval((0,.24,3.605),(.354,.267,.508),shade,N=14)
for s in [-1,1]:
    # Inked tapered lashes and small firelit irises.
    oval((s*.128,-.295,3.745),(.091,.022,.042),pearl,(0,-s*10,s*21))
    oval((s*.126,-.316,3.746),(.034,.016,.043),wine)
    oval((s*.126,-.331,3.745),(.016,.006,.029),ebony)
    oval((s*.118,-.338,3.756),(.008,.005,.009),star)
    tube([(s*.04,-.323,3.744),(s*.103,-.336,3.783),(s*.174,-.309,3.792),(s*.245,-.247,3.829)],
         [.007,.018,.021,.002],ebony,6)
    arc([(s*.065,-.313,3.828),(s*.152,-.291,3.873),(s*.215,-.251,3.855)],.011,plum)
    # Fine rays down the cheek and a pair of articulated-looking earrings.
    tube([(s*.171,-.287,3.699),(s*.183,-.263,3.672),(s*.177,-.243,3.627)],
         [.006,.014,.001],gold,5)
    jewel(.318*s,-.184,3.461,.059,.141,star)
    for j in range(4):
        tube([(s*.12,.16,4.167),(s*(.25+.022*j),-.115+.082*j,3.925),
              (s*(.287+.02*j),-.092+.124*j,3.61),(s*(.408+.04*j),-.155+.158*j,3.463),
              (s*(.702+.046*j),-.06+.147*j,3.382),(s*(.846+.035*j),.063+.146*j,3.517)],
             [.121,.125,.101,.117,.077,.004],hair if j%2==0 else shade,9)
    tube([(0,-.162,4.159),(s*.215,-.226,4.009),(s*.273,-.183,3.785),(s*.231,-.217,3.549)],
         [.161,.112,.063,.003],hair)
    # Swept horns with bronze roots and alternating collars.
    pts=[(.25*s,0,3.961),(.467*s,.009,4.137),(.582*s,.061,4.41),(.56*s,.072,4.678),(.419*s,.016,4.964)]
    tube(pts,[.158,.138,.093,.058,.004],[bronze,gold,light,gold],9,soft=False)
    for j in (1,2,3):
        p=V(pts[j]); d=(V(pts[j+1])-V(pts[j-1])).normalized()
        tube([p-.026*d,p+.026*d],[[.149,.104,.067][j-1]]*2,light)
    tube([(s*.28,-.056,3.942),(s*.62,-.062,4.012),(s*.849,-.02,4.365)], [.144,.128,.004],[bronze,gold],7,soft=False)
    arc([(0,-.349,3.876),(s*.224,-.257,4.026),(s*.35,-.118,4.184)],.036,gold)
lathe([(3.989,.346,.348,.036),(4.145,.343,.332,.035),(4.293,.233,.247,.057),
       (4.414,.083,.086,.055),(4.653,.006,.007,.055)],[gold,pearl,cream,gold])
arc([(0,-.338,3.984),(0,-.328,4.21),(0,-.22,4.35),(0,.055,4.59)],.033,gold)
jewel(0,-.371,4.059,.14,.212)
for s in (-1,1):
    for i in range(3):
        tube([(s*.12,-.313,4.06),(s*(.22+.045*i),-.26,4.18+i*.06),
              (s*(.39-.08*i),-.19,4.34+i*.143)], [.02,.063,.001],[gold,light],5,soft=False)
stone(0,-.178,4.584,.072,.191,star)
for j in range(-3,4):
    tube([(0,.34,3.994),(j*.083,.419,3.726),(j*.105,.491,3.336),
          (j*.095,.494,3.012),(j*.075,.558,2.697+.087*abs(j))],[.129,.105,.122,.091,.004],hair if j%2 else shade)
for s,label in [(-1,'.R'),(1,'.L')]:
    joint('Arm'+label,(s*.494,0,3.208),'Torso')
    a=(s*.514,0,3.213); b=(s*.799,-.053,2.79); c=(s*1.155,-.266,2.435)
    tube([a,(s*.62,0,3.045),b],[.177,.151,.117],plum)
    for j in range(2):
        p=(s*(.555+j*.062),0,3.192-j*.106)
        oval(p,(.287,.252,.15),gold if not j else bronze,(0,s*21,0))
    jewel(s*.6,-.252,3.211,.073,.098)
    for i in range(3):
        tube([(s*.56,-.11,3.21),(s*.74,-.08+i*.082,3.278),
              (s*(.94-i*.057),-.066+i*.103,3.41+i*.106)],
             [.044,.078,.002],[gold,pearl if s>0 else lilac],6,soft=False)
    oval(b,(.157,.136,.142),gold)
    joint('Gauntlet'+label,b,'Arm'+label)
    tube([V(b).lerp(V(c),v) for v in [0,.16,.26,.77,.84,1]],
         [.114,.18,.176,.111,.126,.095],[plum,light,gold,bronze,light],10)
    joint('Palm'+label,c,'Gauntlet'+label)
    oval((s*1.206,-.295,2.361),(.103,.061,.137),skin,(0,-s*32,0))
    for k in range(4):
        d=(k-1.5)*.045
        p=V((s*(1.243+d),-.311,2.294+d*.43))
        tube([p,p+V((s*(.045+d*.22),-.016,-.075)),p+V((s*(.073+d*.6),-.066,-.128+abs(d)*.48))],[.026,.022,.014],skin,6)
    tube([(s*1.137,-.307,2.369),(s*1.121,-.375,2.288),(s*1.145,-.393,2.251)],[.038,.029,.018],skin,6)
# The two wing silhouettes share a hinge, but their construction is asymmetric.
joint('Day',(.285,.233,3.187),'Torso')
tube([(.262,.27,3.167),(.783,.398,3.393),(1.256,.48,4.104),(1.292,.541,4.882),(1.264,.63,5.758)],
     [.18,.214,.226,.143,.016],cream)
def feather(start,end,width,front,back,bend):
    a=V(start); b=V(end)
    d=b-a
    cross=V((-d.z,0,d.x)).normalized()
    spine=[]
    for j in range(8):
        t=j/7
        r=width*(.03+.97*sin(t*pi)**.57)*(.7+.6*t)
        p=a+t*d+cross*(bend*4*t*(1-t))
        p.y-=.088*sin(t*pi)
        quad=[vert(p-cross*r),vert(p+V((0,-.061,0))),vert(p+cross*r),vert(p+V((0,.062,0)))]
        for k,idx in enumerate(quad):
            uvmap[idx]=(t,[0.,.5,1.,.5][k])
        if j:
            for h in range(4):
                face([prev[h-1],prev[h],quad[h],quad[h-1]],front if h in (1,2) else back,True)
        prev=quad
        spine.append(p+V((0,-.076,0)))
    tube(spine,[.014*(1-k/8) for k in range(8)],gold,3)
for layer,total in enumerate([16,13,10]):
    for i in range(total):
        t=i/(total-1)
        theta=2.09-3.05*t
        z=3.632+(2.19-.545*layer)*sin(theta)+.235*t
        x=1.608+(1.54-.442*layer)*cos(theta)-.42*t-.206*layer
        feather((.76+.168*(1-t),.586-layer*.181+t*.182,3.32+.67*(1-t)),
                (x+.34*sin(t*pi),.73-layer*.234+t*.071,z+.183*cos(pi*t)),
                [.27,.219,.177][layer],pearl,[cream,blush,cream][layer],.155-.38*t)
for i in range(4):
    feather((.58,.43+.05*i,3.31),(1.21+.42*i,1.08+i*.13,1.4+.22*i),
            .162,pearl,cream,.39)
for i in range(8):
    t=i/7
    feather((.36,.074,3.198),(.88+.57*sin(pi*t),-.06,3.014+t*1.665),.117,pearl,cream,-.132)
# A raised gold line follows the curved leading edge.
joint('Night',(-.285,.233,3.187),'Torso')
tips=[(-1.048,5.98),(-1.623,5.746),(-2.507,5.68),(-2.954,4.959),(-3.451,4.54),
      (-3.32,3.738),(-3.381,2.932),(-2.611,2.628),(-2.207,1.854),(-1.558,2.003),(-.469,2.659)]
ribs=[]
for i,(x,z) in enumerate(tips):
    t=i/10
    a=V((-.51,.366,3.223))
    tip=V((x,.68+t*.254,z))
    mid=V((x*.53-.207,.149,z*.51+1.047+.37*sin(t*5.7)))
    path=bez(a,mid,tip,13)
    ribs.append(path)
    tube(path,np.linspace(.128 if i in (0,3,6) else .079,.02,13),ebony,6)
    arc([p+V((0,-.102*(1-j/13),.027)) for j,p in enumerate(path)],.019,lilac)
    tube([path[-3],tip,tip+V((-.08,-.046,.149-.26*t))],[.072,.048,.002],[gold,light],6,soft=False)
    if i%2==0:
        jewel(*path[9]+V((0,-.056,0)),.065,.145,star)
        for h in range(3):
            stone(*path[h+5]+V((0,-.082,0)),.021,.038,light)
for i in range(len(ribs)-1):
    for j in range(1,13):
        row=[]
        for k in range(11):
            v=k/10
            t=j/12
            p=ribs[i][j].lerp(ribs[i+1][j],v)
            p=p.lerp(ribs[i][0],.133*t**4*sin(v*pi)**.63)
            p.y+=.13*t*sin(v*pi)
            row.append(vert(p))
            uvmap[row[-1]]=(t,(i+v)*.1)
            if j>1 and k:
                face([prev[k-1],prev[k],row[k],row[k-1]],web,True)
        prev=row
    arc([verts[k] for k in row],.019,light)
for s in (-1,1):
    part='Day' if s==1 else 'Night'
    arc(bez((s*.277,.109,3.231),(s*1.014,.055,3.327),(s*1.162,.172,4.166)),.033,gold)
    for j in range(4):
        stone(s*(.693+j*.137),.063,3.374+.083*j+.026*j*j,.044,.099,light)
    # Blend both sides of each hinge, including the vanes and filigree.
    wing=part
    joint(wing+'Fan',(s*1.29,.44,3.64),wing)
    for j,(idx,_) in enumerate(weights[wing]):
        vtx=verts[idx]
        t=min(1.,max(0.,((abs(vtx.x)-.81)+.39*abs(vtx.z-3.41))/1.28))
        w=t*t*(3-2*t)
        weights[wing][j]=(idx,1.-w)
        if w>0: weights[part].append((idx,w))
# Wind catches the outer vestments. The streamers share the same hem joint as
# the bottom of the pleated dress, then split away at their weighted tips.
joint('Hem',(0,0,1.67),'Train')
for j,(idx,_) in enumerate(weights['Train']):
    t=min(1.,max(0.,(1.95-verts[idx].z)/1.34))
    w=t*t*(3-2*t)
    weights['Train'][j]=(idx,1.-w)
    if w>0: weights['Hem'].append((idx,w))
for s,label in [(-1,'.R'),(1,'.L')]:
    joint('Pennon'+label,(s*.5,0,2.38),'Train')
    for k in range(2):
        for i in range(21):
            t=i/20
            c=V((s*(.35+1.77*t+.15*sin(t*9)+k*.38*t),.105+k*.245+.55*t+.42*sin(t*6.-k*.91),
                 2.45-1.62*t+.14*sin(t*10+k)+k*.5*t))
            side=V((s*.44,.07+.75*sin(t*6),.84)).normalized()
            width=(.146-.048*k)*(.6+sin(t*pi))*(1-t**6)
            row=[vert(c+side*width*u+V((0,.045*u*u,0))) for u in (-1,-.82,0,.82,1)]
            if i:
                for h in range(4):
                    face([prev[h],prev[h+1],row[h+1],row[h]],gold if h in (0,3) else (plum if s<0 else wine),True)
            prev=row
        jewel(*c,.066,.148,light if k else scarlet)
# Celestial brasswork behind the crown.
joint('Orrery',(0,.496,3.989),'Torso')
for r in [.857,1.016]:
    arc([(r*cos(a),.557,3.989+r*sin(a)) for a in np.linspace(0,tau,81)],.021,light)
for j in range(32):
    a=tau*j/32
    d=V((cos(a),0,sin(a)))
    p=V((0,.557,3.989))
    tube([p+d*.864,p+d*1.011,p+d*(1.412 if j%8==0 else 1.221 if j%2==0 else 1.068)],
         [.008,.046 if j%2==0 else .024,.002],gold,5,soft=False)
    if j%4==0:
        tube([p+d*.945,p+d*1.084,p+d*1.338],[.001,.082,.001],star,5,soft=False)
joint('Epicycle',(0,.52,3.989),'Orrery')
for s in (-1,1):
    arc([(s*1.19*cos(a),.602,3.989+1.19*sin(a)) for a in np.linspace(-1.48,1.05,31)],.018,gold)
    for j in range(3):
        a=.53*j+.124
        jewel(s*1.19*cos(a),.558,3.989+1.19*sin(a),.062,.129,star if j!=1 else scarlet)
mesh=bpy.data.meshes.new("Seraph")
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new("Dawn and Dusk",mesh)
link(obj)
for m in mats: mesh.materials.append(m)
for p,i,soft in zip(mesh.polygons,ids,smooth):
    p.material_index=i
    p.use_smooth=soft
for name,indices in weights.items():
    group=obj.vertex_groups.new(name=name)
    for index,w in indices:
        if w>0: group.add([index],w,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
uv=mesh.uv_layers.new()
for p in mesh.polygons:
    idx=max(range(3),key=lambda j: abs(p.normal[j]))
    for i in p.loop_indices:
        point=mesh.vertices[mesh.loops[i].vertex_index].co
        uv.data[i].uv=uvmap.get(mesh.loops[i].vertex_index,(0,0))
arm=bpy.data.armatures.new("Eclipse Seraph")
rig=bpy.data.objects.new("Eclipse Seraph",arm)
link(rig)
obj.parent=rig
obj.modifiers.new("Vestments", 'ARMATURE').object=rig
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
def ease(a,b,x):
    k=min(1.,max(0.,(x-a)/(b-a)))
    return k*k*(3-2*k)

# Strike clocks seek these takes directly. Anticipation, acceleration and
# settling belong to the take, including when a client joins mid windup.
for name,length in [('Idle',120),('Walk',66),('Run',40),('Attack',68),('Nova',92),('Hit',18),('Death',67)]:
    act=bpy.data.actions.new(name)
    rig.animation_data.action=act
    for frame in range(length+1):
        t=frame/length
        w=t*tau
        moving=name in ('Run','Walk')
        looping=moving or name=='Idle'
        run=name=='Run'
        nova=name=='Nova'
        spell=nova or name=='Attack'
        beat=frame/(72 if nova else 48) if spell else 0
        # The hands lead the wings, then the outer vanes and cloth catch up.
        def lift(delay=0):
            return ease(.04+delay,.59+delay,beat)*(1-ease(.78+delay,1.01+delay,beat))
        def slam(delay=0):
            return ease(.76+delay,1.00+delay,beat)**2*(1-ease(1.026+delay,1.26 if nova else 1.396,beat))
        def wave(lag=0):
            return sin(w-lag) if looping else 0
        flight=(1-cos(w))*.5 if moving else 0
        cast=lift()
        drive=slam()
        power=1 if nova else .63
        hit=ease(0,.29,t)*(1-ease(.29,1,t)) if name=='Hit' else 0
        fall=ease(.03,.81,t) if name=='Death' else 0
        bow=ease(.31,.92,t) if name=='Death' else 0
        up=(.26 if run else .157)*flight+.082*wave()-.15*hit
        up+=power*(.81*lift(.037)-.095*drive+.063*slam(.085))
        pose('Grace',up=up-1.835*fall,forward=.18*drive-.12*cast)
        pose('Train',-2*wave() if moving else 0,1.8*wave(),3*wave(.59)-7*drive,up=-up*.04)
        skirt=rig.pose.bones['Train']
        skirt.scale=(1+.09*fall,1-.828*fall,1+.12*fall)
        skirt.keyframe_insert('scale',frame=frame)
        pose('Hem',(-8 if run else -4 if moving else -1)*wave(1.1)-5*cast+3*drive,
             2.8*wave(1.6)+4*cast,5*wave(.73)-13*cast+8*slam(.047))
        hem=rig.pose.bones['Hem']
        flare=1+.088*power*lift(.112)+.038*wave(1.34)
        hem.scale=(flare,1,flare)
        hem.keyframe_insert('scale',frame=frame)
        lean=72*bow+17*hit+(.14*wave() if not moving else 6+5*flight)-12*power*cast+19*drive
        twist=(-21*cast+15*drive) if not nova else 0
        pose('Torso',lean,2*wave(.4),twist+4*wave()+6*hit)
        pose('Head',8*hit+2*wave(.52)-9*cast+6*slam(.021)+6*bow,-3*wave(),-twist*.72-3*wave())
        spin=ease(.04,1.27 if nova else 1.4,beat)
        pose('Orrery',-lean*.8,13*wave()+(90 if nova else 45)*spin)
        pose('Epicycle',0,-32*wave(.4)-(270 if nova else 225)*spin)
        for s,label in [(-1,'.R'),(1,'.L')]:
            side=s==1
            hold=lift(.012 if side else .036)
            force=slam(.0 if side else .016)
            if nova:
                raise_arm,reach=93*hold+11*force,16*hold+62*force
                elbow=24*hold-20*force
            elif side:
                raise_arm,reach=56*hold+20*force,26*hold+83*force
                elbow=36*hold-5*force
            else:
                raise_arm,reach=12*hold+33*force,19*hold-27*force
                elbow=-26*hold+28*force
            pose('Arm'+label,-reach-7*s*wave()-13*hit-126*bow+13*flight,
                 s*(-raise_arm+18*hit-4*wave()-13*flight-7*bow),-s*14*hold)
            pose('Gauntlet'+label,-17*hold-19*drive-14*hit+11*bow-6*wave(.5),s*(-elbow+63*hit))
            pose('Palm'+label,28*lift(.044)-34*slam(.026)-18*hit+11*bow+6*wave(.9),-s*14*hold)
            wing='Day' if side else 'Night'
            delay=.028 if side else .065
            spread=power*lift(delay)
            sweep=power*slam(delay)
            pose(wing,-lean*.76+6*spread,
                 s*(5*wave(.06*s)+8*flight+14*spread-17*sweep+13*hit-6*bow),
                 s*(8*wave(.35)+31*flight+19*spread-25*sweep-20*hit+14*bow))
            vane=rig.pose.bones[wing]
            vane.scale=(1-.14*fall,1-.813*fall,1-.41*fall)
            vane.keyframe_insert('scale',frame=frame)
            pose(wing+'Fan',6*wave(1.09),
                 s*(5*wave(1.32)+9*flight+13*power*lift(delay+.03)-11*sweep),
                 s*(12*wave(1.21)+13*flight-17*spread+27*power*slam(delay+.046)))
            pose('Pennon'+label,11*wave(1.2+s*.33)-23*flight-17*cast,
                 s*(6*wave(.82)+18*power*lift(.085)-5*sweep),s*(8*wave(1.4)+12*slam(.09)))
    track=rig.animation_data.nla_tracks.new()
    track.name=name
    track.strips.new(name,0,act)
    track.mute=name!='Idle'
    act.use_fake_user=True
    rig.animation_data.action=None
scene.frame_start=0
scene.frame_end=120
scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_active_scene=True,
    export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,
    export_frame_range=False,export_optimize_animation_size=True)
result=dict(triangles=len(mesh.loop_triangles),bones=len(joints),size=out.stat().st_size)
print(result, flush=True)
