"""Blender 5: blender -b --factory-startup -P tools/build_vorrakh.py.
Vorrakh, the Sun Eater. Coordinates in metres, -Y faces the viewer.
"""
import bpy,bmesh,random
from math import sin,cos,pi,tau
from mathutils import Vector as V
from pathlib import Path
root=Path(__file__).resolve().parents[1]
art=root/'art/vorrakh'
art.mkdir(exist_ok=True)
(art/'.gdignore').touch()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Vorrakh'
link=scene.collection.objects.link
rng=random.Random(301)
U=rng.uniform
palette={'void':'190f22','slag':'2c1d2b','rock':'493143','flint':'604051','ash':'86606a',
         'rust':'893936','bronze':'a35e41','gold':'ec993d','gilt':'ffca68','horn':'cb9267',
         'bone':'ffe2ae','ivory':'fff1cd','wine':'650f22','silk':'af1e2d','hem':'e0352f',
         'coal':'a21d0c','fire':'ff4905','amber':'ff9905','sun':'fff070'}
colors={k:V([(i/255)**2.2 for i in bytes.fromhex(h)]) for k,h in palette.items()}
mats=[]
for name,metal,rough,glow in [('Volcanic breccia',.12,.68,0),('Fossil enamel',.23,.39,0),
                              ('Hammered orichalcum',.69,.32,0),('Solar plasma',0,.42,2.2),
                              ('Dyed linen',0,.95,0)]:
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
        n.links.new(vc.outputs['Color'],p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value=glow
    mats.append(m)
verts=[]; faces=[]; pigments=[]; groups={}; joints={}
cloth=[]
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
         [r*.86,r,r*.75,r*.43,.004],shades or ['bronze','horn','bone','ivory'],7 if r>.17 else 5)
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
def ring(center,r,minor,c,segments=20):
    x,y,z=center
    rows=[]
    for i in range(segments):
        a=tau*i/segments
        rows.append([vert((x+cos(a)*(r+minor*cos(j*pi/4)),y+minor*sin(j*pi/4),
                           z+sin(a)*(r+minor*cos(j*pi/4)))) for j in range(8)])
    for i,row in enumerate(rows):band(rows[i-1],row,c)
def mirror(pts,s):
    return [(x*s,y,z) for x,y,z in pts]

joint('Burrow',(0,0,0))
# Oblique fans of basalt emerging at the sand line.
for i in range(24):
    a=tau*i/24
    u=V((cos(a),sin(a),0))
    p=u*U(1.05,1.46)
    h=U(.17,.61) + (.61 if i in (2,9,13,22) else 0)
    pipe([p,p+u*.36+V((0,0,.13)),p+u*(.42+.45*h)+V((0,0,h))],
         [.29,.26,.009],['rust','rock'],5)
    if i%2==0:
        # A low corona of splitting obsidian around the burrow.
        tip=p+u*(.83+.41*h)+V((0,0,.37+h))
        pipe([p,p.lerp(tip,.36),p.lerp(tip,.44),p.lerp(tip,.69),tip],
             [.34,.26,.25,.19,.003],['slag','fire','flint','rock'],5)
# Alternating shell tiles above the incandescent mantle. Jagged internal edges
# leave thin fissures, while the pointed hem reads at the gameplay camera angle.
stations=[(.04,-.24,1.41),(.83,.19,1.34),(1.72,.8,1.08),(2.63,1.15,.91),
          (3.53,1.18,.87),(4.42,.85,.96),(5.4,.33,1.08)]
for i,((z,y,r),(zz,yy,rr)) in enumerate(zip(stations,stations[1:])):
    joint('Coil%d'%i,(0,y,z),'Coil%d'%(i-1) if i else 'Burrow')
    def surf(a,t,expand=0):
        radius=r+(rr-r)*t+expand
        return V((sin(a)*radius,y+(yy-y)*t-cos(a)*radius,z+(zz-z)*t))
    # Slice perpendicular to world up so the core never pierces sloped plates.
    lo=[vert(surf(tau*j/16,0,-.044)) for j in range(16)]
    hi=[vert(surf(tau*j/16,1,-.044)) for j in range(16)]
    band(lo,hi,'fire')
    face(lo[::-1],'coal')
    face(hi,'coal')
    count=16
    for j in range(count):
        a=j*tau/count
        def at(t,edge):
            b=a+(edge*.032+.033*sin(t*9+j*31+i))
            return surf(b,t-.145*cos(8*b),.037+.034*sin(3*t))
        def right(t):
            b=a+tau/count-.032+.033*sin(t*9+((j+1)%count)*31+i)
            return surf(b,t-.145*cos(8*b),.037+.034*sin(3*t))
        steps=[.08,.38,.51,.73,1.05]
        pts=[at(t,1) for t in steps]+[right(t) for t in steps[::-1]]
        norm=V((sin(a+.19),-cos(a+.19),.08))
        plate(pts,norm*.16,rng.choice(['rock','rock','slag']),'flint',.14)
        if (j+i)%3!=2:
            # Thin forked fault tracing each outer edge.
            path=[at(t,1)+norm*.016 for t in steps]
            path[1]+=V((cos(a),sin(a),0))*.064*sin(j+2*i)
            pipe(path,[.005,.037,.053,.034,.004],['coal','fire','amber','fire'],3)
            if (j+i)%2==0:
                pipe([path[2],surf(a+.07,.405,.137),surf(a+.095,.45,.153),surf(a+.17,.52,.217)],
                     [.024,.017,.011,.002],'fire',3)
    for j in range(8):
        a=tau*j/8
        if (j+i)%3:
            # Thin glowing chevrons under the leading edges.
            seam=[surf(a+f,t,d) for f,t,d in [(-.32,.29,.12),(-.17,.23,.15),(-.11,.22,.155),
                (0,.061,.195),(.16,.214,.143),(.21,.21,.128),(.35,.29,.124)]]
            pipe(seam,[.003,.032,.05,.074,.046,.026,.004],['coal','fire','fire','amber','fire','coal'],4)

        pts=[surf(a+v,t,d) for v,t,d in [(-.39,.19,.082),(-.15,.08,.146),(0,-.16,.22),(.15,.08,.146),(.39,.19,.082),(.18,.31,.095),(0,.2,.125),(-.18,.31,.095)]]
        plate(pts,(.15*sin(a),-.15*cos(a),.04),'bronze','horn')
        if j%2==0:
            fang(surf(a,.37,.09),surf(a,-.14,.36),surf(a,.16,.28),.135,['flint','rock','bronze','horn'])
    for s in (-1,1):
        fang((s*r*.86,y+.27,z+.61),(s*r*1.41,y+.52,z-.04),(s*r*1.22,y+.4,z+.39),.265,['slag','rock','flint','ash'])
        # Back-swept scutes have bright edges even in the overhead view.
        a=V((s*r*.83,y+.35,z+.32))
        b=a+V((s*(.87-.05*i),.57,.83))
        pipe([a,a.lerp(b,.35),a.lerp(b,.47),a.lerp(b,.75),b],
             [.31,.27,.25,.14,.006],['rock','fire','bronze','horn'],5)
    fang((0,y+r*.73,z+.22),(0,y+r+.72,z+.87),(0,y+r+.32,z+.59),.28)
joint('Cranium',(0,.43,5.25),'Coil5')
pipe([(0,.96,5.96),(0,.35,6.14),(0,-.59,6.13),(0,-1.23,6.04)],
     [(.64,.65),(1.21,1.31),(1.46,1.42),(1.32,1.25)],['rock','slag','void'],24)
# Recessed mouth: telescoping rows of lip and palate plates.
for layer in range(3):
    for j in range(18):
        a=tau*j/18+.14*layer
        r=1.145-.151*layer
        def mouth(t,d,h):
            return ((r+d)*cos(a+t),-2.02+.235*layer+h,6.02+(r+d)*sin(a+t))
        plate([mouth(-.18,.18,.07),mouth(-.15,-.07,0),mouth(.01,-.16,-.05),
               mouth(.17,-.06,.02),mouth(.18,.18,.06)],(0,-.11,0),
               ['rock','rust','coal'][layer],['flint','rust','coal'][layer],.31)
for s in (-1,1):
    for j in range(4):
        z=6.58-.36*j
        plate(mirror([(1.23,-1.92,z+.21),(1.43,-1.37,z+.33),(1.42,-.57,z+.23),
                      (1.29,.17,z-.13),(1.54,-1.13,z-.21)],s),(.23*s,0,0),'rock','flint')
joint('Solar vortex',(0,-1.44,6.02),'Cranium')
pipe([(0,-1.28,6.02),(0,-1.49,6.02)],[.93,.89],'coal',48)
for j in range(9):
    prev=None
    for k in range(17):
        t=k/16
        a=tau*j/9+2.9*t**.69
        r=.043+.82*t
        row=[vert(((r+dr)*cos(a+da),-1.54-.09*(1-t)+dy,6.02+(r+dr)*sin(a+da)))
             for dr,da,dy in [(0,0,0),(.023,.085,-.035),(.028,.26,.002),(0,.64,.012)]]
        if prev:
            for h in range(3):
                face([prev[h],row[h],row[h+1],prev[h+1]],['sun','amber','fire','coal'][min(3,int(t*2.58+h*.82))])
        prev=row
pipe([(0,-1.58,6.02),(0,-1.68,6.02),(0,-1.73,6.02)],[.23,.16,.045],'sun',16)
for sign in [1,-1]:
    joint('Maxilla' if sign==1 else 'Mandible',(0,-.87,6.03),'Cranium')
    for s in (-1,1):
        for j in range(5):
            a=.165+j*.29
            x=s*sin(a); z=sign*cos(a)
            length=[.44,.78,.34,.63,.29][j]*(1 if sign>0 else .94)
            base=V((x*1.19,-2.083,6.02+z*1.093))
            tip=V((x*(1.16-length*.71),-2.42,6.02+z*(1.12-length)))
            fang(base,tip,base+V((-x*.032,-.43,-z*.12)),.094+length*.134)
        for j in range(4):
            a=.32+j*.29
            p=V((s*sin(a)*.95,-1.92,6.02+sign*cos(a)*.95))
            fang(p,p+V((-s*.072,-.146,-sign*.241)),p+V((0,-.122,-sign*.07)),.074)
        if sign==-1:
            fang((s*.48,-2.05,4.98),(s*.42,-2.48,4.14),(s*.57,-2.39,4.66),.22)
            fang((s*1.03,-1.7,5.23),(s*1.67,-1.95,4.94),(s*1.37,-1.9,5.19),.19)
            plate(mirror([(.04,-2.21,4.75),(.8,-2,4.9),(1.2,-1.7,5.34),(.83,-1.95,4.69),(.18,-2.14,4.39)],s),(0,-.19,0),'horn','bone')
        else:
            # Hooded eyes under a blade-like brow.
            pipe(mirror([(.53,-1.68,7.19),(.53,-2.32,7.21)],s),[(.38,.22),(.327,.189)],'void',10)
            plate(mirror([(.275,-2.33,7.135),(.59,-2.34,7.336),(.8,-2.34,7.28),(.59,-2.34,7.134)],s),(0,-.083,0),'fire','coal')
            plate(mirror([(.27,-2.401,7.13),(.59,-2.404,7.36),(.89,-2.37,7.34),
                          (.69,-2.39,7.146),(.49,-2.4,7.09)],s),(0,-.058,0),'amber','fire',.035)
            pipe(mirror([(.57,-2.46,7.22),(.57,-2.49,7.22)],s),[(.058,.128),(.021,.083)],'sun',6)
            fang((s*.81,-1.92,6.99),(s*2.15,-1.66,6.28),(s*1.34,-2.32,6.41),.24,
                 ['rock','flint','bronze','bone'])
            fang((s*1.18,-1.32,6.45),(s*1.84,-1.57,5.63),(s*1.47,-1.98,5.87),.21)
            plate(mirror([(.015,-2.32,7.18),(.33,-2.28,7.55),(.96,-1.95,7.75),(1.76,-1.29,7.82),(1.16,-1.95,7.51),(.65,-2.17,7.42),(.22,-2.34,7.1)],s),(0,-.21,.09),'horn','bone')
            for k in range(3):
                z=7.07-.195*k
                plate(mirror([(.73,-2.04,z+.13),(1.25,-1.56,z+.32),(1.53,-.42,z+.36),
                              (1.97,-1.31,z-.28),(1.24,-1.92,z-.06)],s),(.12*s,-.22,.025),'rock','ash')
            fang((s*.93,-.9,7.25),(s*1.36,-.37,7.99),(s*1.27,-.67,7.57),.22)
            fang((s*.82,-1.04,7.48),(s*1.18,-.34,7.75),(s*1.1,-.77,7.63),.16,['rust','coal','fire','amber'])
    if sign==1:
        plate([(0,-2.59,6.81),(-.32,-2.24,7.44),(0,-1.87,7.87),(.32,-2.24,7.44)],(0,-.24,.03),'horn','ivory')
    else:
        plate([(0,-2.29,4.18),(-.27,-2.24,4.74),(0,-2.39,5.04),(.27,-2.24,4.74)],(0,-.23,-.02),'bone','horn')
joint('Diadem',(0,-1.06,7.32),'Cranium')
for i in range(-2,3):
    x=i*.346
    h=[1.40,.91,.61][abs(i)]
    a=V((x,-1.29+.09*abs(i),7.39))
    b=a+V((x*.79,-.56,h))
    pipe([a,a.lerp(b,.39),a.lerp(b,.71),b],[.28,.316,.182,.004],['fire','amber','fire'],5)
    for s in (-1,1):
        fang(a+V((s*.24,0,-.13)),a.lerp(b,.69)+V((s*.215,-.04,.02)),
             a.lerp(b,.28)+V((s*.37,-.24,.05)),.142,['slag','bronze','horn','gilt'])
    fang(a+V((-.14,-.17,0)),b,a.lerp(b,.42)+V((-.158,-.19,0)),.053,['fire','sun','amber','fire'])
for s in (-1,1):
    side='L' if s>0 else 'R'
    joint('Sickle.'+side,(s*1.1,0,6.49),'Cranium')
    def pair(points,radii,c):
        pipe(mirror(points,s),radii,c,9,axis=(0,1,0))
    pair([(1.03,0,6.42),(1.72,.1,6.61),(2.31,.11,6.85),(2.91,.05,6.62),(3.44,-.06,6.15),
          (3.77,-.27,5.53),(3.93,-.51,4.81),(3.77,-.84,4.13)],
         [.39,.53,.73,.664,.481,.357,.18,.005],['slag','rock','rock','flint','bronze','horn','bone'])
    pair([(1.84,.12,6.48),(2.37,.1,7.11),(2.51,.1,7.55),(2.27,.05,7.91),(1.75,-.12,8.36)],
         [.44,.56,.389,.206,.003],['rock','bronze','horn','bone'])
    # Bronzed cutters overlap the horn root on both sides.
    for k in range(4):
        # Fluted ridges on the outside of each scythe.
        x=3.03+k*.245
        z=6.94-k*.413
        plate(mirror([(x,-.31,z+.19),(x+.12,.29,z+.16),(x+.52,.16,z-.46),
                      (x+.51,-.39,z-.72),(x+.13,-.54,z-.41)],s),(.129*s,-.08,.06),'bronze','horn')
    for sign in (-1,1):
        def panel(pts,thickness,c,rim):
            plate([(s*u,sign*v,w) for u,v,w in pts],(s*.02,sign*thickness,.02),c,rim,.29)
        panel([(1.7,.32,7.02),(2.29,.49,7.46),(3.08,.38,7.12),(3.63,.19,6.16),
               (2.92,.47,6.28),(2.17,.54,6.16)],.29,'rock','bronze')
        panel([(2.09,.55,7.41),(2.42,.37,7.81),(2.74,.22,7.48),(3.34,.27,7.17),(2.58,.61,7.21)],.143,'horn','bone')
        # Inlaid square spiral follows the slant of the blade.
        path=[(-.54,-.48),(-.54,.48),(.47,.48),(.47,-.43),(-.29,-.43),(-.29,.24),(.22,.24),(.22,-.19),(-.048,-.19),(-.048,.034)]
        points=[(s*(2.67+.55*u+.42*v),sign*.826,6.79-.38*u+.53*v) for u,v in path]
        panel([(2.11,.773,6.703),(2.57,.773,7.323),(3.21,.773,6.88),(2.74,.773,6.24)],.036,'rust','bronze')
        line(points,.045,'amber',5)
        # Jagged inner cutting edge, engraved with a split current of lava.
        edge=[(s*x,sign*y,z) for x,y,z in [(3.12,.65,6.68),(3.36,.51,6.29),
              (3.41,.45,6.04),(3.68,.37,5.81),(3.76,.33,5.48)]]
        pipe(edge,[.047,.062,.032,.049,.004],['fire','amber','fire','coal'],4)
        for k in range(3):
            panel([(3.03+k*.265,.52-k*.1,6.48-k*.49),(3.4+k*.193,.31-k*.11,6.57-k*.49),
                   (3.89+k*.062,.21,5.55-k*.42),(3.46+k*.21,.38,5.89-k*.49)],.105,'horn','bronze')
    for j in range(3):
        x,z=2.95+.31*j,6.36-.4*j
        fang((s*x,-.08,z),(s*(x-.35),-.45,z-.77),(s*(x-.49),-.21,z-.32),.198)
    fang((s*1.98,-.16,6.74),(s*2.35,-.73,6.03),(s*2.05,-.65,6.21),.226)
    joint('Clasp.'+side,(s*2.3,-.55,6.1),'Sickle.'+side)
    ring((s*2.31,-.59,5.87),.21,.052,'gold')
    for j in range(3):
        pipe([(s*(2.21+.095*j),-.59,5.74),(s*(2.26+.066*j),-.58,5.52)],[.065,.082],'silk')
    joint('Pennant.'+side,(s*2.31,-.59,5.62),'Clasp.'+side)
    # A scalloped hanging swag and tattered, perforated streamers.
    for strip in range(2):
        grid=[]
        for i in range(23):
            t=i/22
            row=[]
            for j in range(11):
                u=j/10-.5
                if strip==0:
                    x=2.31+.53*sin(3.83*t)+(.12+1.23*t)*u
                    y=-.59+.24*sin(t*5)+.113*sin(12*u+4*t)*t
                    z=5.64-t*2.82+t**5*(.61*sin(13*u+1.6)+.22*cos(31*u))
                else:
                    x=2.31-1.11*t
                    y=-.56+.71*t+.12*sin(10*u)*sin(t*pi)
                    z=5.62+.52*t-.7*sin(t*pi)+u*(.11+.51*sin(t*pi))
                row.append(vert((x*s,y,z)))
            cloth.append((side,strip,t,row))
            if i:
                for j in range(10):
                    if not strip and ((i,j) in [(12,3),(13,3),(17,7),(18,7),(19,7)] or (i>19 and j==2)):continue
                    dye='wine' if j in [1,6] else 'hem' if j in [0,9] else 'silk'
                    if not strip and (abs(i-9)+abs(j-4.5) in (3.5,4.5) or (j in [4,5] and i in [8,9,10])):
                        dye='gilt'
                    face([grid[-1][j],grid[-1][j+1],row[j+1],row[j]],dye)
            grid.append(row)

# The back is seen as often as the face. Shingled nape, occipital crest and
# matching keystone surround a smaller rhombus on the reverse of the skull.
joint('Nuchal shield',(0,.52,6.12),'Cranium')
for j in range(4):
    z=7.51-j*.49
    w=[.89,1.31,1.19,.86][j]
    for s in (-1,1):
        plate(mirror([(0,1.07,z+.13),(.67*w,.79,z+.37),(w,.18,z+.31),
            (w*1.16,.52,z-.18),(.64*w,1.02,z-.14),(0,1.23,z-.56)],s),
            (.11*s,.23,0),'rock','flint')
        fang((.65*s,.52,z+.1),(s*w*1.27,1.06,z+.39),(s*w,1,z+.02),.154,['slag','flint','bronze','horn'])
    plate([(0,1.27,z+.24),(.22,1.25,z-.11),(0,1.47,z-.67),(-.22,1.25,z-.11)],(0,.15,0),'bronze','horn')
for j in range(3):
    scale=1-j*.27
    plate([(x*scale,1.68+j*.088,6.21+z*scale) for x,z in [(0,.72),(.43,0),(0,-.72),(-.43,0)]],
          (0,.092,0),['slag','bronze','fire'][j],['flint','horn','amber'][j])
for side in [-1,1]:
    for j in range(3):
        y=-1.05+.49*j
        plate(mirror([(0,y-.41,7.53),(.72,y-.38,7.39),(1.05,y+.48,7.01),
                      (.52,y+.26,7.34),(0,y+.61,7.42)],side),(.12*side,0,.24),'flint','ash')
        fang((side*.31,y,7.45),(side*.46,y+.61,7.94),(side*.41,y+.25,7.73),.16,['rock','bronze','horn','bone'])

# Pitch the mouth up toward the third person camera, leaving the ribbons vertical.
from mathutils import Matrix
pitch=Matrix.Rotation(-.36,3,'X')
pivot=V((0,-.55,6.02))
def tip(p):
    return pivot+pitch@(p-pivot)-V((0,0,.205))
for name,(p,parent) in list(joints.items()):
    if name.startswith(('Burrow','Coil')): continue
    joints[name]=(tip(p),parent)
    for k in groups[name]:
        verts[k]=verts[k]+tip(p)-p if name.startswith('Pennant') else tip(verts[k])
for s,side in [(-1,'R'),(1,'L')]:
    pivot=joints['Pennant.'+side][0]
    joint('PennantMid.'+side,pivot+V((s*.51,.23,-.99)),'Pennant.'+side)
    joint('PennantTip.'+side,pivot+V((s*.25,-.11,-1.98)),'PennantMid.'+side)

mesh=bpy.data.meshes.new('Sun Eater')
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new('Vorrakh mantle',mesh)
link(obj)
for m in mats: mesh.materials.append(m)
color=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='CORNER')
for p,(key,shade) in zip(mesh.polygons,pigments):
    p.material_index=(1 if key in ['ivory','bone','horn'] else 2 if key in ['bronze','gold','gilt']
        else 3 if key in ['sun','fire','coal','amber'] else 4 if key in ['silk','wine','hem'] else 0)
    for k in p.loop_indices:
        color.data[k].color=(*list(colors[key]*shade),1)
for name,indices in groups.items():
    group=obj.vertex_groups.new(name=name)
    if indices: group.add(indices,1,'REPLACE')
# Pin each end of the short swag. Blend adjacent links on the long free tails.
for side,strip,t,row in cloth:
    root_band='Pennant.'+side
    vg=obj.vertex_groups
    if strip:
        vg[root_band].add(row,1-t,'REPLACE')
        vg['Cranium'].add(row,t,'REPLACE')
    else:
        for i,key in enumerate([root_band,'PennantMid.'+side,'PennantTip.'+side]):
            weight=max(0,1-abs(min(2,max(0,t*2.86-.48))-i))
            vg[key].add(row,weight,'REPLACE')
bm=bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bmesh.ops.triangulate(bm,faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
assert not mesh.validate(), 'Invalid geometry'
arm=bpy.data.armatures.new('Vorrakh')
rig=bpy.data.objects.new('Vorrakh',arm)
link(rig)
obj.parent=rig
obj.modifiers.new('Articulation','ARMATURE').object=rig
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(p,parent) in joints.items():
    b=arm.edit_bones.new(name)
    b.head=p
    b.tail=p+(pitch@V((0,-.32,0)) if name=='Solar vortex' else V((0,0,.32)))
    if parent: b.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
import runpy
runpy.run_path(str(root/'tools/sobioor_motion.py'))['animate'](rig)
rig.hide_set(True)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        space=area.spaces.active
        space.region_3d.view_location=(0,0,4.23)
        space.region_3d.view_distance=14
        space.region_3d.view_rotation=V((-.22,1,-.13)).to_track_quat('-Z','Y')
        space.shading.color_type='VERTEX'
print('Vorrakh:',obj.dimensions,len(mesh.polygons),'triangles',len(joints),'bones')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(art/'Vorrakh.blend'),compress=True)
rig.hide_set(False)
bpy.ops.export_scene.gltf(filepath=str(root/'assets/models/monsters/vorrakh.glb'),export_format='GLB',export_animation_mode='NLA_TRACKS',export_anim_single_armature=False,export_force_sampling=True,export_frame_range=False,export_all_vertex_colors=True)
