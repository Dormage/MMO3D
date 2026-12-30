# Run in a fresh background Blender process with --factory-startup.
import bpy, json
from pathlib import Path
from math import sin, cos, pi, tau
from mathutils import Vector, Euler
root=Path(__file__).resolve().parents[2]
out=root/'assets/models/townsfolk'
out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
scene.render.fps=24
ink='241933'; leather='653333'; gold='ffb741'; cream='ffedca'; white='fffcf2'
red='c33237'; teal='1e9e98'; jade='85eaac'; navy='253357'; brass='bc632a'
mat=bpy.data.materials.new("Paint")
mat.use_nodes=True
nodes=mat.node_tree.nodes
attr=nodes.new("ShaderNodeVertexColor")
attr.layer_name="Paint"
bs=nodes.get("Principled BSDF")
mat.node_tree.links.new(attr.outputs[0],bs.inputs[0])
bs.inputs['Roughness'].default_value=.64

def group(name,p=(0,0,0),parent=None):
    global pivot,vs,fs,cs
    pivot=Vector(p)
    vs=[];fs=[];cs=[]
    o=bpy.data.objects.new(name,bpy.data.meshes.new(name))
    scene.collection.objects.link(o)
    o.parent=parent
    o.location=pivot-(parent.matrix_world.translation if parent else Vector())
    return o

def finish(o):
    mesh=o.data
    mesh.from_pydata(vs,[],fs)
    mesh.materials.append(mat)
    layer=mesh.color_attributes.new(name="Paint",type='BYTE_COLOR',domain='POINT')
    layer.data.foreach_set("color",[v for c in cs for v in c])
    mesh.update()
    bpy.context.view_layer.update()

def rings(rows,c,n=12,rot=(0,0,0),pos=(0,0,0),phase=0):
    start=len(vs)
    M=Euler(rot).to_matrix()
    color=tuple((int(c[j:j+2],16)/255)**2.2 for j in (0,2,4))+(1,)
    for i,(x,y,z,a,b) in enumerate(rows):
        for j in range(n):
            t=tau*j/n+phase
            vs.append(M@Vector((x+a*cos(t),y+b*sin(t),z))+Vector(pos)-pivot)
            cs.append(color)
            if i:
                k=start+i*n+j
                l=start+i*n+(j+1)%n
                fs.append((k-n,l-n,l,k))
    fs.extend([tuple(reversed(range(start,start+n))),tuple(range(len(vs)-n,len(vs)))])

def ball(p,r,c,tilt=0,n=12):
    a,b,h=r
    rings([(0,0,h*sin(i*.38),a*cos(i*.38),b*cos(i*.38)) for i in range(-4,5)],c,n,(0,tilt,0),p)

def rod(a,b,r,c,end=None,n=9):
    d=Vector(b)-Vector(a)
    e=end if end!=None else r
    rings([(0,0,0,r,r),(0,0,d.length,e,e)],c,n,d.to_track_quat('Z','Y').to_euler(),a)

def line(points,r,c):
    for a,b in zip(points,points[1:]): rod(a,b,r,c)

def band(z,w,d,h,c,y=0):
    rings([(0,y,z,w,d),(0,y,z+h,w,d)],c,20)

def jewel(x,y,z,r,c):
    for size,dy,col in [(1,0,gold),(.72,-.012,c)]:
        ball((x,y+dy,z),(r*size,.023,r*1.35*size),col,n=4)

def wheel(x,y,z,r,c,teeth=0):
    line([(x+r*cos(i*pi/12),y,z+r*sin(i*pi/12)) for i in range(25)],.009,c)
    for j in range(teeth):
        a=j*tau/teeth
        rod((x+r*cos(a),y,z+r*sin(a)),(x+1.24*r*cos(a),y,z+1.24*r*sin(a)),.016,c,n=6)

def leaf(p,t,c,size=.1):
    x,y,z=p
    ball((x+size*.7*sin(t),y,z+size*.7*cos(t)),(size*.39,.018,size),c,t,7)

def bottle(x,y,z,c):
    rings([(x,y,z+h,r,r) for h,r in [(0,.035),(.04,.053),(.075,.04),(.09,.021),(.12,.022)]],c)
    rod((x,y,z+.12),(x,y,z+.147),.026,brass)
    ball((x-.02,y-.045,z+.055),(.009,.007,.018),white)

def slab(x,y,z,w,d,h,c,tilt=0):
    rings([(0,0,t,w*1.414,d*1.414) for t in [-h,h]],c,4,(0,tilt,0),(x,y,z),pi/4)

def accessories(key,x,y,z):
    if key in ('nadira','aurelia'):
        # Keys hang from a gold ring held in the right hand.
        wheel(x,y-.05,z+.076,.066,gold)
        for t in [-.34,.34]:
            tip=x+.148*sin(t)
            rod((x,y-.05,z+.013),(tip,y-.05,z-.134),.014,gold)
            slab(tip+.016,y-.05,z-.117,.03,.012,.024,gold)
    elif key in ('loren','rafiq'):
        rod((x,y,z-.11),(x+.065,y,z+.242),.018,leather)
        rod((x-.033,y,z+.243),(x+.156,y,z+.243),.058,ink)
        for dx in [-.036,.123]:
            rod((x+dx,y,z+.243),(x+dx+.035,y,z+.243),.066,gold)
    elif key=='vesna':
        rod((x,y,z+.04),(x,y,z+.113),.054,gold,.129,16)
        ball((x,y,z+.212),(.14,)*3,'624bdb',n=20)
        ball((x,y-.054,z+.226),(.109,.092,.098),'48bedd')
        wheel(x,y-.15,z+.22,.049,cream)
        jewel(x,y-.15,z+.22,.025,jade)
        ball((x-.05,y-.131,z+.293),(.024,.01,.021),white)
    elif key=='rook':
        rod((x,y,z-.18),(x,y,z+.18),.022,leather)
        wheel(x,y,z-.18,.051,gold)
        for i in range(3):
            a=x+.08*(i-1)
            line([(x,y,z+.15),(a,y,z+.23)],.012,brass)
            ball((a,y,z+.238),(.043,.043,.063),gold)
            wheel(a,y-.043,z+.232,.016,ink)
        rings([(x,y,z+h,r,r) for h,r in [(-.32,.128),(-.29,.125),(-.24,.083),(-.15,.064),(-.12,.025)]],brass)
        rod((x,y,z-.33),(x,y,z-.306),.133,gold)
        ball((x,y,z-.349),(.048,)*3,ink)
    elif key=='ivo':
        rings([(x,y,z+h,r,r) for h,r in [(.047,.075),(.078,.132),(.18,.105),(.242,.038),(.39,.038)]],'78bfc4',16)
        rings([(x,y,z+h,r,r) for h,r in [(.051,.079),(.078,.138),(.163,.116)]],'1cd994',16)
        for h in [.168,.364]:rod((x,y,z+h),(x,y,z+h+.018),.114 if h<.2 else .052,gold)
        line([(x,y,z+.39),(x,y,z+.45),(x+.146,y,z+.45),(x+.146,y,z+.316)],.016,brass)
        ball((x+.146,y,z+.29),(.017,.017,.031),jade)
        for i in range(3):ball((x-.03+i*.031,y-.133,z+.093+i*.023),(.012,)*3,cream)
    elif key=='beni':
        for j,c in enumerate([red,teal,navy,brass]):
            a=x+[0,.036,.012,.08][j]
            b=z+.105+.092*j
            angle=[0,.03,.075,.148][j]
            slab(a,y,b,.169,.108,.038,cream,angle)
            for sign in [-1,1]:slab(a,y,b+.04*sign,.184,.119,.008,c,angle)
            slab(a-.148,y-.002,b+.148*angle,.026,.121,.046,c,angle)
            slab(a+.066,y-.119,b,.014,.006,.052,red)
    elif key=='oren':
        line([(x+.04,y,.017),(x,y,.57),(x,y,1.176),(x+.07,y,1.266),(x+.128,y,1.242),(x+.137,y,1.18)],.031,leather)
        for h in [.91,1.116,1.16]:rod((x,y,h),(x,y,h+.027),.036,gold)
        leaf((x+.04,y,1.23),-.57,'92b85b',.064)
    elif key=='zavnik':
        slab(x,y,z+.224,.158,.024,.185,leather)
        slab(x,y-.025,z+.224,.139,.009,.166,'31404a')
        for u,v in [(-.076,.318),(.073,.29),(0,.149)]:
            wheel(x+u,y-.04,z+v,.026,cream)
        line([(x-.065,y-.042,z+.296),(x,y-.042,z+.176),(x+.07,y-.042,z+.26)],.006,cream)
        rod((x-.04,y-.04,z+.084),(x+.047,y-.04,z+.084),.009,white)

    elif key=='silas':
        for i in [-1,0,1]:
            slab(x+i*.067,y-.022*i,z+.151,.06,.012,.096,cream,i*.41)
            jewel(x+i*.076,y-.022*i-.017,z+.178,.03,red if i else ink)
    elif key=='rune':
        # A double-horned lute with a long fretted neck.
        ball((x,y,z-.247),(.152,.078,.164),'79142c')
        for side in [-1,1]:
            leaf((x+.094*side,y,z-.244),side*.37,red,.119)
            leaf((x+.068*side,y,z-.305),side*2.59,red,.129)
        wheel(x,y-.082,z-.241,.053,gold)
        slab(x,y,z+.089,.031,.023,.314,ink)
        for i in range(10):rod((x-.033,y-.026,z+i*.038),(x+.033,y-.026,z+i*.038),.004,cream)
        for i in [-1,0,1]:
            rod((x+.016*i,y-.087,z-.326),(x+.016*i,y-.035,z+.461),.003,gold)
            for side in [-1,1]:ball((x+.052*side,y,z+.448+i*.036),(.018,)*3,gold,n=6)
        slab(x,y,z+.452,.039,.028,.074,leather)
    elif key=='kara':
        rod((x,y,z-.208),(x,y,z+.33),.023,brass)
        rod((x,y,z-.274),(x,y,z-.193),.026,ink,.031)
        rod((x-.093,y,z+.31),(x+.116,y,z+.31),.033,'b3c5cd')
        rod((x+.116,y,z+.31),(x+.205,y,z+.238),.033,'b3c5cd',.002)
        rod((x-.093,y,z+.31),(x-.149,y,z+.31),.033,'b3c5cd',.054)
    elif key=='reed':
        rod((x,y,.055),(x,y,1.494),.021,leather)
        line([(x,y,1.48),(x+.122,y,1.56),(x+.213,y,1.481),(x+.213,y,1.381)],.017,brass)
        u=x+.213
        rod((u,y,1.161),(u,y,1.341),.082,'ffcd4c',n=6)
        for i in range(6):
            a=u+.084*cos(tau*i/6)
            b=y+.084*sin(tau*i/6)
            rod((a,b,1.161),(a,b,1.341),.009,ink)
        rod((u,y,1.341),(u,y,1.417),.112,ink,.025,6)
        rod((u,y,1.136),(u,y,1.166),.104,ink,n=6)
    elif key=='oswin':
        slab(x,y,z+.205,.136,.045,.165,leather)
        slab(x,y-.045,z+.205,.12,.008,.148,gold)
        slab(x,y-.056,z+.205,.111,.008,.138,'233754')
        jewel(x,y-.068,z+.219,.054,gold)
        for h in [.111,.313]:rod((x-.074,y-.071,z+h),(x+.074,y-.071,z+h),.006,gold)

    elif key in ('fenn','elara'):
        guide=key=='elara'
        top=1.79 if guide else 1.49
        rod((x,y,.11 if guide else .894),(x,y,top),.019,'ba7736' if guide else teal)
        wheel(x,y,top,.123 if guide else .085,gold)
        for j in range(6):
            leaf((x,y,top),j*tau/6,cream if guide else 'ff97ca',.089 if guide else .061)
        jewel(x,y-.033,top,.045,teal if guide else gold)
        if guide:
            for a in [-1,1]:leaf((x,y,1.55),a*.92,jade,.079)
    elif key=='poppy':
        x+=.104
        wheel(x-.115,y,z+.03,.088,brass)
        rod((x,y,z-.083),(x,y,z+.165),.099,'b46027',.113,12)
        for h in [-.073,.115]:rod((x,y,z+h),(x,y,z+h+.027),.118,gold,n=12)
        for j in range(7):
            ball((x+.073*cos(j*tau/7),y+.073*sin(j*tau/7),z+.168),(.059,)*3,cream)
        ball((x,y,z+.194),(.086,.08,.063),white)
        ball((x+.04,y-.104,z+.125),(.032,.026,.067),cream)
    elif key=='lucan':
        slab(x,y,z-.114,.091,.028,.102,leather)
        slab(x,y-.006,z-.139,.075,.04,.088,cream)
        slab(x,y,z-.243,.218,.088,.145,'442633')
        slab(x,y-.077,z-.184,.224,.029,.091,'753934')
        for side in (-1,1):slab(x+side*.142,y-.109,z-.238,.018,.009,.139,brass)
        slab(x,y-.113,z-.252,.042,.014,.032,gold)
    elif key=='isola':
        rod((x,y,z-.074),(x,y,z+.386),.08,cream,.08,16)
        for h in [.076,.19]:rod((x,y,z+h),(x,y,z+h+.03),.085,'2455ac')
        jewel(x,y-.087,z+.112,.047,red)
        wheel(x,y,z+.423,.041,gold)
    elif key=='davor':
        rod((x,y,.028),(x,y,1.152),.026,ink)
        for h in [.028,.876,1.09]:rod((x,y,h),(x,y,h+.058),.034,gold)
        ball((x,y,1.191),(.08,)*3,brass)
        jewel(x,y-.071,1.193,.053,red)

    elif key=='kest':
        rod((x,y,z-.084),(x+.082,y,1.51),.031,brass,.065)
        for j in range(4):
            h=j*.125
            rod((x+.021*j,y,z+h),(x+.021*j,y,z+h+.033),.044+j*.009,gold)
        rod((x+.082,y,1.468),(x+.082,y,1.523),.078,ink)
    elif key in ('moth','marra'):
        wheel(x,y,z+.118,.092,gold)
        for i in [-1,0,1]:
            a=x+i*.075
            wheel(a,y,z+.032,.031,brass)
            rod((a,y,z),(a,y,z-.159-.043*i),.015,gold)
            for j in range(2):
                h=z-.158-.043*i+j*.039
                rod((a,y,h),(a+.039,y,h),.011,gold)
    elif key=='barge':
        slab(x,y,z+.2,.183,.137,.157,brass)
        for j in [-1,1]:
            slab(x+.127*j,y,z+.2,.022,.149,.164,leather)
            slab(x,y,z+.2+j*.13,.19,.149,.014,ink)
        jewel(x,y-.15,z+.2,.058,red)
    elif key=='lace':
        for j,c in enumerate([teal,red,'9f52a8']):
            u=x+.073*(j-1)
            rod((u,y,z+.045),(u+.05*j,y,z+.406-.022*j),.052,c)
            rod((u+.033*j,y,z+.27),(u+.037*j,y,z+.296),.057,gold)
    elif key in ('nibs','wren'):
        slab(x,y,z+.171,.14,.026,.123,cream)
        for j in [-1,1]:rod((x+.14*j,y-.031,z+.294),(x,y-.031,z+.16),.006,leather)
        jewel(x,y-.04,z+.16,.037,red)
        if key=='nibs':leaf((x+.065,y,z+.219),.44,white,.172)
    elif key=='sedge':
        ball((x,y,z+.147),(.1,.092,.127),'8ed52f')
        rod((x,y,z+.23),(x,y,z+.312),.047,teal)
        rod((x,y,z+.304),(x,y,z+.345),.042,brass)
        jewel(x,y-.104,z+.148,.044,ink)
    elif key=='flintlock':
        rod((x,y,z-.113),(x,y,z+.12),.026,leather)
        rod((x-.095,y,z+.103),(x+.095,y,z+.103),.021,gold)
        rings([(x,y,z+h,r,.022) for h,r in [(.126,.046),(.44,.07),(.563,.001)]],'bccad6',4)
    elif key=='roan':
        for j in range(4):wheel(x,y+.017*j,z-.128,.164,'e4a857')
        rod((x,y,z+.096),(x,y,z-.042),.044,leather)
    elif key=='glint':
        jewel(x,y,z+.194,.116,'30facc')
        jewel(x-.033,y-.043,z+.227,.041,white)

def blossom(x,y,z,c):
    for j in range(5):leaf((x,y,z),j*tau/5,c,.036)
    ball((x,y-.021,z),(.024,)*3,gold,n=7)

def wings(body):
    pair=[]
    for side in (-1,1):
        wing=group("DewWing"+str(side),(.08*side,.138,1.138),body)
        for angle,r in [(.75,.742),(1.24,.583),(1.96,.554),(2.42,.372)]:
            # Slim overlapping enamel panels, with a vein and tip jewel.
            for depth,color,width in [(0,'42749f',.175),(-.024,'86e5e0',.143),(-.044,'d3ffef',.082)]:
                ball((side*(.08+r*.52*sin(angle)),.211+depth,1.138+r*.52*cos(angle)),(width,.027,r*.544),color,side*angle)
            tip=(side*(.08+r*.81*sin(angle)),.135,1.138+r*.81*cos(angle))
            rod((.08*side,.132,1.138),tip,.009,'459d9c',.004)
            jewel(*tip,.024,'b982ff')
        finish(wing)
        pair.append(wing)
    return pair

# The Ninekeys company. Cool steel, oxblood cloth and burnished brass.
steel, silver, black, bronze = '455267','a9bfd0','212634','d59a50'

def mail(z, width, depth, rows):
    # Interlocking staggered rings. Only the exposed front and sides need links.
    for j in range(rows):
        for k in range(-9,10):
            t=(k+.5*(j%2))*.162
            x,y=width*sin(t),-depth*cos(t)
            h=z+j*.033
            start=len(vs)
            for i in range(8):
                a=tau*i/8
                for r in (.026,.015):
                    dx=r*cos(a)
                    vs.append(Vector((x+dx*cos(t),y+dx*sin(t),h+.87*r*sin(a)))-pivot)
                    cs.append((.33,.4,.47,1) if i<4 else (.085,.12,.17,1))
                u=start+2*i
                v=start+2*((i+1)%8)
                fs.append((u,u+1,v+1,v))

def black_iron(w,chief,coat):
    trim=gold if chief else bronze
    # Long split skirt, scale mail under the breastplate, steel sabatons.
    band(.51,w+.037,.219,.29,black)
    mail(.537,w+.044,.226,8)
    band(.49,w+.043,.223,.03,trim)
    for s in [-1,1]:
        x=s*.112
        ball((x,-.113,.09),(.107,.112,.069),steel)
        rod((x,0,.129),(x,0,.423),.096,black,.107)
        ball((x,-.07,.433),(.103,.061,.099),steel,n=8)
        rod((x,-.103,.166),(x,-.122,.459),.016,silver,.024,5)
        for h in [.146,.306,.351]:rod((x,0,h),(x,0,h+.022),.109,trim if h==.351 else steel)
    rings([(0,0,.892,w+.023,.192),(0,0,1.076,w+.073,.223),
           (0,0,1.172,w+.05,.193),(0,0,1.225,.17,.162)],steel,16)
    for j in range(3):
        h=.891+j*.048
        band(h,w+.038+j*.012,.211+j*.009,.046,black)
        band(h,w+.04+j*.012,.214+j*.009,.011,trim if chief else silver)
    band(1.184,.21,.188,.095,coat)
    band(1.173,.212,.193,.018,black)
    band(1.188,.212,.191,.014,trim)
    for s in [-1,1]:
        rod((s*.19,-.172,1.19),(0,-.238,1.069),.016,trim)
        for i in range(4):
            ball((s*(.035+.044*i),-.237+.013*i,1.055+.027*i),(.012,)*3,trim,n=6)
    if chief:
        # Emerald cabochon and the keyhole device of the exchange.
        wheel(0,-.25,1.079,.077,trim)
        jewel(0,-.261,1.079,.049,'198782')
        for s in [-1,1]:
            for i in range(4):
                ball((s*(.19+.03*i),-.082,1.214-.018*i),(.051,.07,.057),'d9c7ae')
        for j in range(3):wheel(.103+.06*j,-.199,.853-.02*j,.027,gold)
    else:
        slab(0,-.235,.626,.08,.014,.163,coat)
        wheel(0,-.253,.68,.038,trim)
        slab(0,-.255,.605,.012,.008,.043,trim)
        rings([(0,.204,.31,.334,.084),(0,.205,1.166,.344,.088),(0,.09,1.242,.176,.136)],coat,12)

def sentinel_helm():
    # Closed, fluted bevor with pierced vents and a deeply recessed eye slit.
    rings([(0,-.03,1.276,.14,.171),(0,-.019,1.418,.235,.234),
           (0,.013,1.535,.247,.245),(0,.032,1.68,.207,.215),(0,.031,1.797,.061,.081)],black,16)
    rings([(0,-.03,1.281,.148,.18),(0,-.042,1.406,.24,.239),
           (0,-.039,1.455,.245,.242)],steel,12)
    band(1.443,.249,.246,.016,silver,-.04)
    for s in (-1,1):
        for j in range(3):
            x=s*(.045+j*.039)
            rod((x,-.281+j*.014,1.425),(x*.78,-.237+j*.011,1.33),.009,black)
        rod((s*.128,-.257,1.511),(0,-.257,1.48),.013,bronze)
    rod((0,-.266,1.574),(0,-.29,1.406),.024,silver,.017)
    line([(0,-.221,1.57),(0,-.134,1.734),(0,.023,1.81),(0,.168,1.739),(0,.237,1.579)],.021,bronze)

def greatsword(hand):
    # Wide diamond-section blade with a dark fuller and hooked crossguard.
    a=.34
    def p(x,z,y=0):
        return hand+Vector((x*cos(a)+z*sin(a),y,z*cos(a)-x*sin(a)))
    rod(p(0,-.294),p(0,.15),.035,leather)
    for i in range(10):
        h=-.263+i*.04
        rod(p(0,h),p(0,h+.011),.037,bronze)
    ball(p(0,-.31),(.073,.057,.085),steel,a,8)
    jewel(*p(0,-.31,-.043),.027,'702237')
    for s in [-1,1]:
        line([p(0,.145),p(.195*s,.12),p(.253*s,.176)],.032,black)
        rod(p(.188*s,.12),p(.263*s,.185),.038,bronze,.013,6)
    rings([(0,0,h,r,d) for h,r,d in [(.14,.081,.036),(.27,.118,.043),(.36,.097,.038),
           (1.187,.071,.029),(1.445,.001,.001)]],silver,4,(0,a,0),hand)
    for s in [-1,1]:
        rod(p(0,.24,.033*s),p(0,1.18,.026*s),.018,steel,.008,5)
    ball(p(0,.155),(.088,.064,.092),bronze,a,6)
    ball(p(0,.155,-.056),(.045,.018,.052),black,a,6)

def company_arm(a,b,hand,s,chief):
    trim=gold if chief else bronze
    for j in range(3):
        x=s*(abs(a.x)+.046+.023*j)
        h=1.21-.072*j
        rings([(x,0,h-.049,.157,.18),(x,0,h+.018,.161,.18),
               (x,0,h+.093,.073,.105)],steel if j!=1 else black,10)
        rod((x,0,h-.05),(x,0,h-.026),.174,trim,.172,10)
        for i in [-1,0,1]:
            ball((x+i*.072,-.176+.019*abs(i),h+.005),(.014,)*3,trim,n=6)
    ball(b,(.095,.099,.094),black)
    rod(b,b.lerp(hand,.84),.094,steel,.069)
    for f in [.22,.52,.79]:
        rod(b.lerp(hand,f),b.lerp(hand,f+.076),.098-.023*f,trim)
    if not chief and s>0:greatsword(hand)


# The night market. All offsets are in the same 1.76 m rig as the other
# townsfolk. A post owns its seat, game board and hand props so an editor
# can move a scene without leaving loose furniture at its old coordinates.
def cask(x,y,h,r):
    for i in range(12):
        t=tau*i/12
        # Alternating staves.
        a=Vector((x+r*.82*cos(t),y+r*.82*sin(t),0))
        b=Vector((x+r*cos(t),y+r*sin(t),h*.5))
        for u,v in [(a,b),(b,a+Vector((0,0,h)))]:
            rod(u,v,r*.27,('774026','915333','693625')[i%3],n=6)
    for z in [.08,.47,.86]:
        band_r=r*(1.15 if z!=.47 else 1.28)
        rod((x,y,h*z),(x,y,h*(z+.07)),band_r,steel,n=12)
    rod((x,y,h-.024),(x,y,h),r*1.11,'b0713c',n=12)

def outlaw_head(skin,hair,coat,trim,masked):
    # Taper the hood into a swept-back point. The rolled edge frames a
    # recessed face, with a bright stitched seam readable from above.
    rings([(0,.026,1.244,.253,.207),(0,.055,1.489,.257,.231),
           (0,.061,1.664,.208,.204),(0,.113,1.798,.105,.122),
           (0,.258,1.822,.049,.048),(0,.345,1.738,.007,.008)],coat,16)
    ball((0,-.139,1.461),(.213,.1,.229),'1f1826')
    ball((0,-.164,1.439),(.166,.098,.172),skin)
    for s in [-1,1]:
        seam=[(0,-.236,1.639),(.115*s,-.218,1.591),(.183*s,-.19,1.508),
              (.204*s,-.182,1.358),(.146*s,-.203,1.256)]
        line(seam,.036,coat)
        line([(x,y-.034,z) for x,y,z in seam],.009,trim)
        line([(0,.314,1.754),(.097*s,.113,1.754),(.143*s,-.055,1.678),seam[1]],.009,trim)
        x=s*.074
        ball((x,-.252,1.469),(.042,.014,.026),cream,s*-.17)
        ball((x,-.264,1.468),(.018,.012,.026),ink)
        ball((x-.006,-.276,1.477),(.006,)*3,white,n=6)
        rod((s*.025,-.265,1.502),(s*.133,-.241,1.535),.015,hair,.01)
        ball((s*.139,-.223,1.539),(.035,.024,.091),hair,.24*s)
    ball((0,-.26,1.423),(.021,.022,.027),skin)
    if masked:
        rings([(0,-.126,1.236,.118,.145),(0,-.111,1.349,.186,.186),
               (0,-.127,1.424,.177,.172)],black,12)
        line([(-.156,-.218,1.418),(0,-.304,1.39),(.156,-.218,1.418)],.011,trim)
    else:
        line([(-.064,-.244,1.385),(0,-.263,1.366),(.061,-.244,1.392)],.01,ink)
        wheel(-.183,-.205,1.362,.037,bronze)
    jewel(.182,-.22,1.564,.023,bronze)
    # Alternating stitches along the cowl and a brass hood weight.
    for s in (-1,1):
        for j in range(5):
            x=.19-.017*j
            z=1.485+j*.044
            rod((s*x,.204,z),(s*(x-.013),.212,z+.021),.007,trim,n=6)
    ball((0,.345,1.737),(.025,)*3,bronze,n=6)

def recurved_bow(x,y,z,trim):
    # Pale horn tips, layered wooden limbs and a taut linen string.
    for sign in (-1,1):
        limb=[(x,y+a,z+sign*b) for a,b in [(0,0),(-.036,.19),(-.014,.375),(.103,.57),(.135,.66),(.086,.755)]]
        for j,(p,q) in enumerate(zip(limb,limb[1:])):
            rod(p,q,.035-.004*j,cream if j==4 else '813c23',.031-.004*j)
            rod(Vector(p)+Vector((0,-.022,0)),Vector(q)+Vector((0,-.018,0)),.007,trim)
        for i in [1,3,4]: ball(limb[i],(.032,.032,.027),bronze,n=8)
    rod((x,y+.135,z-.66),(x,y+.135,z+.66),.004,cream)
    rod((x,y,z-.11),(x,y,z+.11),.038,black)
    for j in range(5): rod((x,y,z-.09+j*.043),(x,y,z-.081+j*.043),.039,bronze)

def knife(x,y,z,trim):
    for s,c in [(-1,silver),(1,steel)]:
        rings([(x+s*.021,y,z+.072,.024,.019),(x+s*.031,y,z+.201,.032,.017),
               (x+.023+s*.019,y,z+.322,.021,.014),(x+.081,y,z+.414,.002,.003)],c,4)
        rod((x,y,z+.078),(x+s*.097,y,z+.107),.019,bronze,.013)
    rod((x,y,z-.123),(x,y,z+.072),.026,leather)
    ball((x,y,z-.118),(.035,)*3,bronze,n=8)
    jewel(x,y-.024,z+.074,.023,trim)

def contraband(activity,trim):
    # Hand pivot at the knuckles, with props modelled around the grip.
    if activity in ('sip','toast'):
        rod((.079,0,-.091),(.079,0,.117),.081,'954926',.096)
        for z in [-.09,.016,.095]:
            rod((.079,0,z),(.079,0,z+.022),.102 if z>0 else .094,bronze)
        line([(.025,0,-.071),(-.074,0,-.047),(-.074,0,.059),(.025,0,.083)],.015,bronze)
        for i in range(8):
            ball((.079+.063*cos(i*.79),.063*sin(i*.79),.115),(.041,.039,.028+.01*sin(i)),cream,n=7)
        rod((.079,0,.108),(.079,0,.124),.068,'e88f29')
    elif activity=='spy':
        for y,r,length,c in [(.132,.043,.178,bronze),(.012,.06,.22,'65322a'),(-.183,.074,.19,bronze),(-.345,.087,.058,black)]:
            rod((0,y,.054),(0,y-length,.054),r,c)
        rod((0,-.399,.054),(0,-.411,.054),.071,teal)
        ball((-.02,-.415,.074),(.02,.005,.014),white)
    elif activity=='watch':
        recurved_bow(0,0,0,trim)
    elif activity=='cards':
        for i in [-1,0,1]:
            slab(.056*i,-.028*i,.102,.056,.009,.093,cream,.35*i)
            slab(.056*i,-.028*i-.011,.104,.047,.004,.084,'822443',.35*i)
            jewel(.056*i,-.028*i-.02,.13,.017,trim)
    elif activity=='plot':
        slab(.14,0,.072,.191,.107,.009,'e1bc7d')
        for s in [-1,1]:
            rod((.14+s*.174,-.119,.078),(.14+s*.174,.119,.078),.023,cream)
        line([(0,0,.085),(.074,-.061,.085),(.154,.044,.085),(.239,.015,.085)],.008,red)
        for s in [-1,1]:rod((.221,-.018*s,.086),(.267,.043*s,.086),.007,red)
    elif activity=='whisper':
        knife(0,0,0,trim)

# Ashkari. Use the same hand rig and scale as Tollhaven. Motifs are painted
# into the meshes so the folds, braids and rug edges survive at map scale.
def woven_ring(z,w,depth,n,trim,field):
    for i in range(n):
        t=tau*i/n
        p=(w*sin(t),-depth*cos(t),z)
        for width,c in [(.063,trim),(.035,field)]:
            # Thin diamonds tangent to the hem.
            rings([(0,0,-width,.001,.005),(0,0,0,width*.77,.006),
                   (0,0,width,.001,.005)],c,4,(0,0,t),p)
            p=(p[0]+.007*sin(t),p[1]-.007*cos(t),z)

def textile(x,y,z,coat,trim):
    # A fringed two-tone kilim held up to the light.
    slab(x,y,z,.281,.012,.293,coat)
    for s in [-1,1]:
        slab(x+s*.254,y-.012,z,.012,.008,.286,trim)
        slab(x,y-.012,z+s*.257,.269,.008,.013,cream)
        for i in range(-4,5):
            slab(x+.052*i,y-.021,z+s*.211,.019,.006,.019,gold if i%2 else trim,pi/4)
    for size,c in [(.137,trim),(.112,cream),(.092,teal),(.06,coat),(.03,gold)]:
        slab(x,y-.046+size*.16,z,size,.005,size,c,pi/4)
    for i in range(-6,7):
        rod((x+i*.042,y,z-.28),(x+i*.043,y,z-.355+.018*(i%2)),.008,cream,.014,n=5)

def tea_corner(act,coat,trim):
    # Stacked cushions on a carpet and a hammered brass tray on carved legs.
    slab(0,-.091,.012,.395,.545,.01,coat)
    for s in [-1,1]:
        slab(s*.35,-.091,.024,.017,.527,.003,trim)
        for i in range(10):
            slab(s*.302,-.54+.1*i,.024,.024,.024,.004,cream)
    for z,col in [(.128,teal),(.333,coat)]:
        ball((0,.026,z),(.367,.306,.144),col,n=16)
        band(z-.016,.372,.311,.032,trim,.026)
        woven_ring(z,.369,.305,12,gold,coat)
    if act!='tea':return
    y=-.975
    for s in [-1,1]:
        for t in [-1,1]:rod((s*.193,y+t*.181,0),(s*.133,y+t*.13,.5),.03,leather,.05)
    for h,r,col in [(.462,.334,bronze),(.49,.324,gold),(.505,.29,'9c572c')]:
        rod((0,y,h),(0,y,h+.028),r,col,n=20)
    for i in range(6):
        ball((.182*cos(i),y+.173*sin(i),.556),(.034,.026,.021),'73341d',n=7)
    rings([(0,y,h,r,r) for h,r in [(.53,.093),(.59,.128),(.674,.111),(.75,.053),(.777,.078),(.816,.016)]],gold,16)
    for z in [.57,.697,.765]:rod((0,y,z),(0,y,z+.016),.096 if z>.6 else .119,teal)
    ball((0,y,.843),(.029,)*3,teal)
    line([(-.087,y,.603),(-.157,y,.638),(-.214,y,.739),(-.25,y,.755)],.023,gold)
    line([(.064,y,.734),(.16,y,.744),(.179,y,.684),(.116,y,.606)],.015,gold)

def bazaar_face(skin,hair,coat,trim,style,act):
    ball((0,-.017,1.467),(.193,.183,.212),skin,n=16)
    ball((0,.052,1.564),(.203,.172,.208),hair,n=16)
    for s in (-1,1):
        x=.078*s
        ball((.185*s,-.013,1.432),(.038,.037,.052),skin)
        ball((x,-.185,1.463),(.045,.013,.043),white)
        ball((x,-.196,1.461),(.023,.011,.035),ink)
        ball((x-.006,-.206,1.475),(.008,.006,.011),white,n=6)
        ball((x,-.18,1.529),(.055,.014,.013),hair,.14*s)
        if style=='veil':
            wheel(.198*s,-.062,1.379,.035,gold)
            jewel(.198*s,-.074,1.336,.018,trim)
    ball((0,-.198,1.411),(.022,.022,.027),skin)
    line([(-.058,-.178,1.386),(0,-.191,1.363),(.058,-.178,1.386)],.009,'692337')
    if style=='veil':
        rings([(0,.128,1.06,.215,.132),(0,.105,1.525,.235,.164),
               (0,.021,1.686,.202,.187),(0,.02,1.758,.075,.078)],coat,16)
        for s in (-1,1):
            line([(0,-.18,1.594),(.16*s,-.14,1.646),(.203*s,-.061,1.556),(.22*s,.004,1.27)],.023,trim)
            for i in range(5):
                ball((s*(.026+i*.029),-.192+.008*i,1.583+.011*i),(.017,.013,.023),gold,n=7)
            for i in range(6):
                ball((s*(.166+.013*(i%2)),.018,1.485-.053*i),(.052,.073,.06),hair,n=8)
        jewel(0,-.203,1.588,.032,trim)
        ball((0,.032,1.689),(.226,.206,.103),trim)
        band(1.657,.23,.223,.022,gold)
    else:
        helm=style=='helm'
        color=steel if helm else trim
        ball((0,.02,1.644),(.232,.211,.175),color,n=16)
        if helm:
            rings([(0,.023,1.668,.231,.212),(0,.024,1.775,.169,.161),(0,.024,1.921,.008,.008)],steel,12)
            for i in range(6):
                a=tau*i/6
                line([(.231*cos(a),.023+.216*sin(a),1.68),(.172*cos(a),.024+.164*sin(a),1.775),(0,.024,1.921)],.01,gold)
            for s in (-1,1):
                slab(s*.196,-.042,1.421,.028,.107,.136,steel,-s*.13)
                jewel(s*.193,-.157,1.426,.032,gold)
        else:
            for i in range(3):
                ball((0,.014,1.614+.053*i),(.283-i*.021,.264-i*.014,.093),[coat,cream,trim][i],(-1)**i*.26,16)
            rings([(-.213,.154,1.014,.078,.034),(-.185,.169,1.372,.062,.047),
                   (-.137,.148,1.664,.073,.061)],trim)
            if act in ('tea','scales','weave'):
                for s in (-1,1):
                    ball((.053*s,-.185,1.398),(.069,.024,.023),hair,.16*s)
                ball((0,-.106,1.312),(.11,.063,.071),hair)
            if act in ('saber','hawk'):
                leaf((-.122,-.166,1.717),-.49,cream,.162)
        band(1.566,.236,.227,.034,gold)
        jewel(0,-.247,1.623,.046,coat if helm else teal)

def bazaar_robe(act,w,coat,trim,seated):
    hem=.697 if seated else (.45 if act in ('spear','saber') else .201)
    base=w+.086
    rings([(0,0,hem,base,.253),(0,0,.794,w+.038,.188),
           (0,0,.908,w,.152),(0,0,1.14,w+.04,.167),(0,0,1.252,.117,.121)],coat,20)
    if not seated:
        band(hem,base+.008,.26,.035,gold)
        band(hem+.046,base+.005,.255,.128,trim)
        woven_ring(hem+.113,base+.008,.259,16,coat,cream)
        for s in (-1,1):
            rod((.063*s,-.246,hem+.17),(.035*s,-.188,.79),.014,gold)
    for z,r,c in [(.785,.193,trim),(.831,.195,trim),(.805,.196,gold),(.875,.196,bronze)]:
        band(z,w+.05,r,.045 if c==trim else .012,c)
    jewel(0,-.204,.833,.039,teal)
    for s in (-1,1):
        for j in range(6):
            t=j/5
            ball((s*.199*t,-.178+.077*t*t,1.038+.141*t),(.018,.021,.024),gold,n=6)
        for i in range(3):
            rod((s*.162,.057,1.216),(s*(.19+.017*i),.08,1.026),.019,trim)
    jewel(0,-.193,1.039,.039,trim)
    for i,c in enumerate([trim,cream,coat]):
        band(1.162+.036*i,.274-.014*i,.192,.041,c)
    if act in ('spear','saber'):
        for s in (-1,1):
            ball((s*w,.0,1.143),(.145,.141,.116),steel)
            rod((s*w,0,1.12),(s*w,0,1.151),.154,gold,n=12)
        for i in range(3):
            band(.916+.062*i,w+.053,.194,.049,steel)
            band(.95+.062*i,w+.056,.196,.012,bronze)
        # Scabbard curves away from the embroidered coat.
        line([(.264,-.076,.889),(.312,.086,.667),(.35,.29,.492),(.359,.476,.422)],.046,black)
        rod((.264,-.076,.889),(.24,-.191,1.051),.021,gold)
        rod((.192,-.068,.915),(.334,-.076,.899),.016,gold)
        ball((.361,.479,.422),(.048,)*3,gold,n=8)
    if act=='drum':
        rings([(0,-.28,h,r,r) for h,r in [(.627,.116),(.772,.067),(.92,.165),(.973,.174)]],teal,14)
        for h,r in [(.63,.12),(.77,.075),(.93,.168),(.973,.178)]:
            rod((0,-.28,h),(0,-.28,h+.023),r,gold,n=14)
        rod((0,-.28,.994),(0,-.28,1.),.163,cream,n=14)
    if act=='oud':
        ball((-.108,-.265,.982),(.224,.105,.198),'b76327',n=16)
        ball((-.108,-.332,.982),(.2,.046,.179),'ffcf84')
        rod((-.084,-.32,.964),(.422,-.328,1.339),.043,leather)
        for i in [-1,0,1]:
            rod((-.212,-.384,.878+i*.012),(.408,-.369,1.337+i*.012),.003,cream,n=5)
            rod((.38+i*.034,-.32,1.32+i*.021),(.38+i*.034,-.32,1.393+i*.021),.012,bronze)
        ball((-.114,-.375,.977),(.053,.01,.054),ink)
        wheel(-.114,-.385,.977,.057,gold)

def bazaar_prop(act,coat,trim):
    if act in ('tea','story'):
        rings([(0,0,z,r,r) for z,r in [(-.041,.033),(.012,.065),(.094,.049),(.136,.068)]],teal,12)
        for z,r in [(-.042,.044),(.023,.07),(.129,.071)]:
            rod((0,0,z),(0,0,z+.012),r,gold)
        rod((0,0,.135),(0,0,.143),.056,'9b4726')
        leaf((.02,.012,.137),.72,'56b75d',.045)
    elif act=='weave':
        textile(.275,-.06,-.247,coat,trim)
    elif act=='fan':
        for i in range(-4,5):
            t=.235*i
            leaf((0,-.041,0),t,cream if i%2 else coat,.188)
            rod((0,-.065,0),(.319*sin(t),-.065,.319*cos(t)),.008,gold,n=5)
            jewel(.281*sin(t),-.062,.281*cos(t),.022,trim)
    elif act=='spear':
        rod((0,0,-.964),(0,0,.967),.024,leather)
        for z in [-.956,-.157,.092,.742,.901]:
            rod((0,0,z),(0,0,z+.066),.031,gold)
        rings([(0,0,.934,.023,.019),(0,0,1.023,.074,.035),(0,0,1.29,.002,.003)],silver,4)
        jewel(0,-.033,1.024,.026,teal)
        line([(0,0,.848),(-.081,.01,.806),(-.149,.028,.626)],.031,coat)
    elif act=='saber':
        for radius,y,c in [(.294,-.093,gold),(.271,-.124,coat),(.192,-.138,steel),(.154,-.148,teal)]:
            rod((0,y+.031,0),(0,y,0),radius,c,n=20)
        for i in range(10):
            t=i*tau/10
            ball((.231*sin(t),-.137,.231*cos(t)),(.02,)*3,gold,n=6)
        for i in range(8):leaf((0,-.164,0),i*pi/4,gold,.087)
        ball((0,-.178,0),(.077,.058,.077),bronze)
    elif act=='oranges':
        rings([(0,0,.031,.139,.118),(0,0,.139,.234,.186)],'bb6a2d',16)
        for i in range(4):
            r=.153+.024*i
            rings([(0,0,.053+.028*i,r,r*.81),(0,0,.062+.028*i,r+.008,r*.81+.008)],gold,16)
        for i in range(8):
            ball((.145*cos(i*pi/4),.103*sin(i*pi/4),.149),(.062,)*3,'ff821b' if i%2 else 'ffb12b',n=9)
        ball((0,0,.19),(.084,)*3,'fb5c16')
        leaf((.014,0,.244),1.13,'5eac39',.072)
    elif act=='scales':
        rod((-.201,0,0),(.201,0,0),.013,gold)
        for s in [-1,1]:
            x=s*.175
            for j in [-1,1]:
                rod((x,0,0),(x+j*.084,0,-.193),.005,bronze)
            ball((x,0,-.201),(.095,.092,.033),gold)
            ball((x,0,-.18),(.067,.068,.04),red if s==1 else 'ffb32a')
    elif act=='scent':
        ball((0,0,.069),(.088,.084,.085),teal,n=9)
        rod((0,0,.132),(0,0,.174),.039,gold)
        ball((0,0,.196),(.045,)*3,trim,n=6)
        jewel(0,-.085,.077,.03,gold)
    elif act=='hawk':
        rod((0,0,-.031),(0,0,.063),.08,leather)
        for s in [-1,1]:
            rod((s*.038,0,.04),(s*.047,0,.134),.016,bronze)
            leaf((s*.041,.076,.162),pi-.16*s,leather,.118)
        ball((0,0,.21),(.102,.12,.143),cream)
        for s in [-1,1]:
            ball((.078*s,.042,.201),(.051,.114,.139),'734027',-.12*s)
            for i in range(3):leaf((s*.104,-.004,.243-.041*i),pi+.41*s,bronze,.031)
        ball((0,-.06,.361),(.092,.098,.091),leather)
        ball((0,-.117,.344),(.084,.051,.056),cream)
        for s in [-1,1]:ball((s*.046,-.158,.36),(.019,)*3,ink)
        rod((0,-.154,.342),(0,-.216,.308),.033,gold,.005)

def bazaar_pose(act,a,lift,glance,nod,turn,lean):
    # Local wrist targets for the shared two-segment arm solver.
    main=Vector((-.288,-.257,.936))
    off=Vector((.274,-.252,.921))
    tilt=roll=0.
    sway=sin(3*a)
    if act in ('tea','story'):
        sip=lift if act=='tea' else glance
        main+=Vector((.255,-.071,.348))*sip
        tilt=-.88*sip
        nod=.109*sip
        lean+=.057*sip
        turn*=1-sip
        if act=='story':
            off+=Vector((.107*sway,-.124,.301+.061*sin(4*a)))*lift
            nod-=.128*lift*sway
    elif act=='weave':
        main=Vector((-.275,-.364,1.029+.214*lift+.034*sway))
        off=main+Vector((.55,0,0))
        nod-=.126*glance
    elif act=='fan':
        main=Vector((-.246,-.298,.976+.163*lift))
        tilt=.29*sin(5*a)*lift
        roll=-.28+.17*sway
        off+=Vector((-.107,-.113,.207))*glance
    elif act in ('spear','saber'):
        turn=.46*sin(a)
        main=Vector((-.369,-.246,.985 if act=='spear' else .928+.045*sway))
        off+=Vector((.098,-.034,.627))*glance
        nod=.075*sin(2*a)
        lean*=.3
    elif act=='oud':
        main=Vector((-.139+.04*sin(8*a),-.419,.955-.067*sin(8*a)))
        off=Vector((.25,-.361,1.222))+Vector((.077,0,.054))*sway
        nod=.093*sin(4*a)
    elif act=='drum':
        main=Vector((-.093,-.31,1.14+.073*sin(6*a)))
        off=Vector((.087,-.294,1.14-.073*sin(6*a)))
        nod=.081*sway
    elif act=='oranges':
        main=Vector((-.072,-.358,.806+.098*lift))
        off+=Vector((-.23,-.097,.161))*glance
        nod-=.083*glance
    elif act=='scales':
        main=Vector((-.223,-.356,1.046+.264*lift))
        roll=.134*sin(3*a)*lift
        off+=Vector((-.166,-.084,.146))*glance
        nod-=.162*lift
    elif act=='scent':
        main+=Vector((.19,-.061,.256))*lift
        off+=Vector((-.207,-.064,.259))*glance
        nod-=.116*lift
    elif act=='hawk':
        main=Vector((-.424,-.295,1.009+.25*lift))
        off+=Vector((-.315,-.118,.277))*glance
        turn=-.41*lift+.109*sin(a)
    return main,off,tilt,roll,nod,turn,lean


# Greenmarch. Each miniature workshop belongs to one movable scenery post.
GREEN_LOOPS = dict(fork=16,water=14,hen=13,crook=17,bread=13,cheese=15,
                   posy=14,book=16,bell=15,pennon=17,salute=16,forge=12,fiddle=12,cider=14)

def rosette(x,y,z,r,c):
    for i in range(5):
        a=tau*i/5
        ball((x+r*.62*cos(a),y,z+r*.62*sin(a)),(.51*r,.33*r,.51*r),c,n=6)
    ball((x,y-r*.33,z),(.39*r,)*3,gold,n=6)

def green_face(skin,hair,coat,trim,style,act):
    ball((0,-.013,1.465),(.199,.186,.218),skin,n=16)
    ball((0,.055,1.522),(.212,.186,.211),hair,n=16)
    for s in (-1,1):
        x=.078*s
        ball((s*.19,-.02,1.44),(.043,.047,.061),skin)
        ball((x,-.192,1.469),(.043,.015,.045),white)
        ball((x,-.201,1.467),(.025,.013,.036),ink)
        ball((x-.008,-.212,1.484),(.009,)*3,white,n=6)
        rod((s*.034,-.195,1.524),(s*.117,-.176,1.536),.014,hair,.01)
        ball((s*.113,-.151,1.417),(.032,.009,.014),'c46453',n=8)
    ball((0,-.201,1.425),(.026,.023,.025),skin)
    line([(-.06,-.181,1.389),(-.012,-.19,1.371),(.023,-.187,1.373),(.057,-.181,1.395)],.009,'702837')
    if style=='helm':
        # Bright steel bascinet with lifted visor and a swept two-tone crest.
        rings([(0,.014,1.544,.249,.23),(0,.017,1.71,.211,.207),
               (0,.021,1.797,.09,.127),(0,.046,1.817,.021,.022)],'7192ae',16)
        band(1.548,.258,.238,.027,trim,.014)
        slab(0,-.21,1.638,.166,.021,.065,silver)
        for i in range(-3,4):slab(i*.044,-.234,1.638,.01,.006,.04,steel)
        for s in (-1,1):
            slab(s*.208,-.008,1.447,.036,.154,.123,steel,-s*.105)
            rod((s*.199,-.163,1.331),(s*.221,-.165,1.56),.017,silver)
            ball((s*.246,-.05,1.543),(.026,.042,.042),trim)
            rings([(s*.157,.008,1.565,.046,.183),(s*.14,.005,1.702,.043,.156)],silver,8)
        for i,col in enumerate((coat,trim,coat)):
            x=.048*(i-1)
            rings([(x,.35,1.683,.021,.024),(x,.249,1.859,.057,.127),
                   (x,.112,1.912,.053,.131),(x,.06,1.955,.018,.032)],col,8)
        band(1.77,.102,.107,.068,gold,.04)
        return
    for s in (-1,1):
        for i in range(4):
            ball((s*(.026+i*.046),-.154+.008*i,1.625-.011*i),(.062,.065,.081),hair,s*.44,n=8)
        if style in ('braid','bonnet'):
            for i in range(7):
                ball((s*(.19+.016*(i%2)),-.042,1.486-.057*i),(.055,.058,.056),hair,n=8)
            ball((s*.203,-.048,1.109),(.055,.06,.025),trim,n=8)
            ball((s*.203,-.102,1.44),(.015,.018,.026),gold,n=6)
        if style in ('beard','straw','scribe') or act=='cider':
            ball((s*.052,-.188,1.399),(.067,.029,.021),hair,s*.24,n=8)
            for i in range(4):
                ball((s*(.019+.039*i),-.13+.011*i,1.3+.029*i),
                     (.054,.066,.094 if style=='beard' else .06),hair,s*.28,n=8)
    if style=='scribe':
        for s in (-1,1):wheel(.079*s,-.224,1.467,.064,bronze)
        rod((-.023,-.224,1.47),(.023,-.224,1.47),.009,gold)
    if style=='braid':
        ball((0,.036,1.637),(.229,.213,.137),hair,n=16)
        ball((0,.194,1.702),(.141,.138,.136),hair)
        band(1.643,.237,.226,.03,coat,.032)
        for i in range(-3,4):
            a=i*.36
            rosette(.229*sin(a),.024-.228*cos(a),1.656,.041,trim if i%2 else cream)
    elif style=='straw':
        rings([(0,0,1.567,.386,.36),(0,0,1.593,.381,.36),
               (0,0,1.66,.237,.224),(0,0,1.789,.19,.175),(0,0,1.816,.141,.122)],'e7a443',20)
        band(1.659,.241,.227,.046,coat)
        band(1.596,.365,.346,.012,'ffe084')
        leaf((-.215,-.097,1.68),-.66,'90ac2b',.117)
    elif style in ('cap','bonnet'):
        band(1.574,.237,.215,.064,trim,.021)
        for i in range(8):
            a=i*tau/8
            ball((.139*cos(a),.04+.126*sin(a),1.701),(.129,.123,.114 if act=='bread' else .085),cream if act!='cider' else coat,n=9)
        ball((0,.05,1.713),(.152,.163,.108),cream if act!='cider' else coat)
        if style=='bonnet':rosette(.186,-.144,1.621,.06,coat)
    elif style in ('beret','scribe'):
        ball((.045,.033,1.688),(.276,.241,.116),coat,.19,n=16)
        band(1.623,.241,.249,.036,trim,-.001)
        leaf((-.187,-.139,1.635),-.48,cream,.21)
        jewel(-.185,-.153,1.632,.035,red)
    else:
        ball((0,.021,1.63),(.217,.219,.142),hair)
        band(1.58,.233,.229,.045,trim,.018)

def green_coat(act,w,coat,trim):
    knight=act in ('pennon','salute')
    long=act in ('water','posy','hen','book','fiddle')
    hem=.22 if long else (.685 if act=='cider' else .5)
    width=w+(.118 if long else .064)
    rings([(0,0,hem,width,.242),(0,0,.794,w+.038,.181),(0,0,.92,w,.152),
           (0,0,1.14,w+.044,.176),(0,0,1.236,.12,.125)],coat,16)
    band(hem,width+.004,.246,.035,trim)
    band(hem+.055,width,.243,.012,cream)
    if knight:
        mail(.56,w+.068,.249,6)
        rings([(0,0,.858,w+.03,.184),(0,0,1.045,w+.075,.213),
               (0,0,1.185,w+.06,.199),(0,0,1.248,.149,.148)],'809fbd',16)
        rings([(0,.219,.348,.291,.04),(0,.173,1.124,.253,.057),(0,.07,1.227,.202,.04)],coat,12)
        slab(0,-.224,1.043,.089,.012,.159,coat)
        slab(0,-.253,.643,.092,.012,.166,coat)
        for s in (-1,1):
            for i in range(3):
                x=s*(.247+.011*i)
                rod((x,0,1.037+.06*i),(x,0,1.095+.06*i),.145-i*.008,steel if i==0 else silver,.114-i*.008)
                rod((x,0,1.037+.06*i),(x,0,1.052+.06*i),.147-i*.008,trim)
            ball((s*.115,-.088,.452),(.096,.061,.092),silver,n=8)
        rosette(0,-.246,1.055,.065,trim)
        line([(.234,-.07,.845),(.28,.183,.532),(.327,.37,.294)],.05,leather)
        rod((.234,-.07,.845),(.191,-.192,.967),.025,gold)
        rod((.155,-.074,.832),(.32,-.07,.867),.016,trim)
    elif act in ('bread','cheese','forge','water','hen'):
        apron='6d3628' if act=='forge' else 'fff0cc'
        for s in (-1,1):
            rod((s*.159,-.103,1.175),(s*.093,-.186,1.036),.023,apron)
        slab(0,-.18,.979,.131,.013,.118,apron)
        low=.34 if long else .48
        rings([(0,-.247,low,.181,.019),(0,-.18,.81,.157,.022)],apron,10)
        slab(0,-.268,low+.046,.146,.008,.012,trim)
        slab(0,-.268,low+.074,.146,.008,.006,trim)
    else:
        for i in range(4):
            ball((0,-.18,.935+i*.056),(.016,)*3,bronze,n=7)
        for s in (-1,1):rod((s*.157,-.13,1.193),(0,-.196,1.072),.02,trim)
    band(.792,w+.048,.19,.084,leather)
    slab(0,-.205,.832,.052,.016,.034,bronze)
    slab(0,-.224,.832,.031,.008,.018,leather)
    ball((w,-.129,.756),(.081,.064,.083),'935533')
    ball((w,-.19,.782),(.016,)*3,gold)
    band(1.167,.211,.187,.075,coat if knight else trim)
    band(1.167,.216,.19,.015,gold if knight else cream)
    if act=='crook':
        for i in range(12):
            t=tau*i/12
            ball((.208*cos(t),.17*sin(t),1.17),(.093,.084,.093),cream,n=7)

def green_prop(act,coat,trim,left):
    wood='9f562d'
    if left:
        if act=='salute':
            # Kite shield, enamel field and a silver rose.
            for k,c in enumerate([trim,coat]):
                y=-.094-.027*k
                rings([(0,y,-.398+.046*k,.01,.025),(0,y,-.145,.226-.029*k,.035),
                       (0,y,.229-.027*k,.256-.028*k,.035),(0,y,.283-.026*k,.14,.035)],c,8)
            slab(0,-.165,.019,.012,.008,.221,trim)
            rosette(0,-.177,.042,.135,cream)
        if act=='bell':
            slab(.112,0,.03,.146,.025,.166,cream)
            for h in [-.136,.196]:rod((-.054,0,h),(.278,0,h),.03,'e39f57')
            for j in range(4):slab(.118,-.028,.137-.038*j,.064+.013*(j%3),.004,.006,leather)
            rosette(.182,-.031,-.072,.045,red)
        if act=='fiddle':
            # Pegbox, neck, soundboard and four strings run back to the shoulder.
            for x,r in [(-.29,.138),(-.137,.098)]:
                ball((x,0,.023),(r,.061,r*.82),wood)
                ball((x,-.029,.023),(r*.96,.05,r*.774),'dd8933')
            rod((-.298,-.061,.012),(.136,-.061,.012),.027,leather)
            for i in [-1,0,1]:
                rod((-.371,-.093,.012+i*.01),(.091,-.093,.012+i*.01),.003,cream,n=5)
                rod((.049+.034*i,-.058,-.04),(.049+.034*i,-.058,.064),.011,bronze)
        return
    if act in ('fork','crook','pennon'):
        rod((0,0,-.945),(0,0,.834),.023,wood)
        for h in (-.94,.562,.811):rod((0,0,h),(0,0,h+.033),.031,bronze)
        if act=='fork':
            rod((-.148,0,.837),(.148,0,.837),.027,steel)
            for x in [-.148,0,.148]:rod((x,0,.83),(x,-.03,1.105),.023,silver,.004)
        elif act=='crook':
            line([(-.107+.107*cos(.184*i),0,.831+.107*sin(.184*i)) for i in range(22)],.024,'cf8045')
        else:
            rod((0,0,.832),(0,0,1.23),.022,bronze)
            ball((0,0,1.171),(.057,)*3,trim,n=7)
            rod((0,0,1.215),(0,0,1.427),.064,silver,.002,4)
            for i in range(10):
                x=-.028-i*.044
                h=.126*(1-i*.064)
                slab(x,.04*sin(i*.68),.966,.024,.016,h,coat)
                for s in (-1,1):slab(x,.04*sin(i*.68),.966+s*h,.024,.016,.009,trim)
            rosette(-.128,-.003,.971,.067,cream)
    elif act=='water':
        for h in (-.29,-.117):rod((0,0,h),(0,0,h+.024),.148,bronze)
        rod((0,0,-.28),(0,0,-.11),.144,'38847a',.121)
        line([(-.104,0,-.133),(-.104,0,0),(.103,0,0),(.103,0,-.133)],.017,bronze)
        rod((0,-.07,-.224),(0,-.339,-.068),.035,'38847a',.019)
        rod((0,-.319,-.079),(0,-.375,-.049),.022,bronze,.058)
    elif act=='hen':
        ball((.049,0,.161),(.191,.126,.136),cream)
        for j in range(4):leaf((.179,0,.172),.58+.29*j,('ca925a',cream)[j%2],.109)
        ball((.066,-.108,.164),(.121,.034,.073),'f4cd94',.33)
        ball((-.079,0,.257),(.102,.102,.107),cream)
        for j in range(3):ball((-.111+.032*j,0,.351),(.022,.032,.043),red,n=7)
        ball((-.104,-.098,.279),(.017,)*3,ink)
        rod((-.149,-.048,.247),(-.232,-.091,.23),.037,gold,.004)
        ball((-.153,-.044,.202),(.024,.024,.036),red)
    elif act in ('bread','cheese'):
        rod((.191,0,.034),(.191,0,.062),.254,wood,n=18)
        rod((.191,0,.058),(.191,0,.079),.257,bronze,n=18)
        if act=='bread':
            for j in range(-1,2):
                y=j*.124
                ball((.191,y,.135),(.182,.06,.073),'c57525' if j else 'eb9d36')
                for i in [-1,0,1]:
                    ball((.191+.073*i,y,.198-.006*abs(i)),(.016,.043,.008),cream,n=6)
        else:
            for x,y,z,r in [(.149,0,.078,.152),(.171,0,.174,.113),(.361,-.052,.078,.062)]:
                rod((x,y,z),(x,y,z+.092),r,'ffbc30')
                rod((x,y,z+.022),(x,y,z+.049),r+.004,red)
                rod((x,y,z+.09),(x,y,z+.099),r,'fff09a')
    elif act=='posy':
        for i in range(9):
            a=tau*i/9
            p=(.151*cos(a),.076*sin(a),.29+.09*sin(2*a))
            rod((-.041*cos(a),0,-.13),p,.008,'438832',n=5)
            leaf((p[0]*.63,0,.14),.98*cos(a),'74a932',.094)
            rosette(*p,.076,[cream,'de2554','9271ea','f6961b'][i%4])
        ball((0,0,.08),(.072,.046,.026),red)
    elif act=='book':
        for x in (.09,.27):
            slab(x,0,.02,.094,.116,.032,leather)
            slab(x,0,.061,.084,.108,.023,cream)
            for i in range(6):slab(x,.065-.023*i,.087,.057,.003,.003,ink)
        slab(.191,0,.089,.009,.124,.004,red)
    elif act=='bell':
        rod((0,0,-.108),(0,0,.108),.019,wood)
        rings([(0,0,z,r,r) for z,r in [(-.264,.124),(-.239,.116),(-.191,.072),(-.104,.061),(-.079,.024)]],gold,14)
        ball((0,0,-.266),(.034,)*3,bronze,n=8)
    elif act=='forge':
        rod((0,.091,0),(0,-.26,0),.026,wood)
        slab(0,-.253,0,.076,.061,.123,steel)
        for s in [-1,1]:slab(0,-.253,.115*s,.08,.066,.016,silver)
    elif act=='fiddle':
        rod((0,0,-.106),(0,0,.643),.011,leather)
        rod((0,.022,-.079),(0,.022,.625),.005,cream)
        for z in (-.076,.623):slab(0,.01,z,.015,.022,.016,bronze)
    elif act=='cider':
        rod((0,0,-.072),(0,0,.113),.081,wood,.09)
        for z in [-.069,.082]:rod((0,0,z),(0,0,z+.022),.093,bronze)
        for i in range(7):
            a=tau*i/7
            ball((.053*cos(a),.051*sin(a),.117),(.045,.037,.026),cream,n=7)
        rod((0,0,.11),(0,0,.138),.049,cream)

def green_anvil():
    cask(-.12,-.564,.465,.196)
    slab(-.12,-.564,.493,.199,.131,.028,steel)
    slab(-.12,-.564,.562,.099,.085,.081,steel)
    slab(-.12,-.564,.657,.224,.117,.048,steel)
    rod((.074,-.56,.663),(.299,-.56,.678),.079,silver,.004)
    slab(-.12,-.564,.701,.221,.112,.01,silver)
    slab(-.09,-.564,.726,.15,.043,.016,'ff6321')
    slab(-.14,-.564,.744,.077,.034,.005,'ffc33d')

def green_pose(act,a,lift,glance,nod,turn,lean):
    hand=Vector((-.288,-.257,.936))
    other=Vector((.274,-.252,.921))
    tilt=roll=0.
    sway=sin(3*a)
    if act in ('fork','crook','pennon'):
        hand=Vector((-.375,-.183-.164*lift if act=='fork' else -.183,.956))
        hand.z+=.174*lift if act=='fork' else 0
        roll=-.34*lift if act=='fork' else -.063*sin(a)
        other+=Vector((.048,-.07,.637))*glance
        turn=.41*sin(a)
        lean*=.28
    elif act=='salute':
        hand+=Vector((.183,-.028,.203))*lift
        other=Vector((.302,-.336,.915+.043*lift))
        nod+=.208*lift
        turn=.48*sin(a)*(1-lift)
    elif act=='water':
        hand+=Vector((-.037,-.316,.064))*lift
        tilt=.99*lift
        nod+=.267*lift
        lean+=.127*lift
        other+=Vector((-.105,-.095,.055))*lift
    elif act=='hen':
        hand=Vector((-.057,-.327,.893+.082*lift))
        other=Vector((.143-.164*glance,-.326,1.036+.172*glance+.037*sway))
        nod+=.17*glance
    elif act in ('bread','cheese','book'):
        hand=Vector((-.19,-.389,.872+.129*lift))
        other=hand+Vector((.38,0,0))
        tilt=-.29 if act=='book' else -.044*lift
        nod+=.32 if act=='book' else .143*glance
        turn*=.33 if act=='book' else 1
    elif act=='posy':
        hand+=Vector((.082,-.103,.14))*lift
        other+=Vector((-.217,-.113,.216))*glance
        nod-=.126*lift
    elif act=='bell':
        hand+=Vector((-.088,-.099,.382+.084*sin(10*a)))*lift
        tilt=.54*sin(10*a)*lift
        other.z+=.231*glance
        nod+=.18*glance
    elif act=='forge':
        # Follow a short backswing with a faster strike, then rest on the billet.
        beat=(3*a/tau)%1
        windup=min(1.,beat/.32)
        strike=windup*windup*(3-2*windup)*(1-min(1.,max(0.,(beat-.32)/.12))**2)
        hand=Vector((-.154,-.307,.878+.313*strike))
        tilt=-.854*strike
        nod=.21-.176*strike
        lean=0
        turn=.08*sway
    elif act=='fiddle':
        other=Vector((.294,-.321,1.193))
        hand=Vector((-.019,-.453,1.02+.138*sin(9*a)))
        roll=.241+.07*sin(3*a)
        nod=.109+.055*sin(6*a)
    elif act=='cider':
        hand+=Vector((.234,-.107,.369))*lift
        tilt=-.97*lift
        turn*=1-lift
        other+=Vector((.109,-.081,.416+.062*sway))*glance
        nod-=.126*lift+.103*sway*glance
    return hand,other,tilt,roll,nod,turn,lean


HOSE_LINK = .106

def qadir_corner(coat,trim):
    # A border of knotted lozenges and a corded cushion.
    cx=-.14
    slab(cx,-.08,.015,1.04,.79,.015,'591738')
    slab(cx,-.08,.031,.98,.732,.003,gold)
    slab(cx,-.08,.035,.956,.71,.003,'133659')
    slab(cx,-.08,.038,.795,.566,.003,trim)
    slab(cx,-.08,.042,.766,.54,.003,'9c2149')
    for s in (-1,1):
        for i in range(-10,11):
            x=cx+i*.088
            rod((x,s*.78-.08,.018),(x+.012*sin(i),s*(.86+.018*(i%2))-.08,.012),.013,cream,.018,5)
        for i in range(-7,8):
            x=cx+i*.119
            y=s*.636-.08
            for r,c in [(.056,cream if i%2 else trim),(.032,red),(.017,gold)]:
                rod((x,y,.039),(x,y,.051-.15*r),r,c,n=4)
        for i in range(-4,5):
            rod((cx+s*.88,-.08+i*.122,.039),(cx+s*.88,-.08+i*.122,.045),.055,trim if i%2 else gold,n=4)
    for r,c in [(.46,cream),(.42,coat),(.37,trim),(.32,navy)]:
        rod((0,-.08,.045),(0,-.08,.082-.07*r),r,c,n=8)
    ball((0,.042,.136),(.414,.339,.105),coat,n=16)
    band(.134,.417,.344,.023,gold,.042)
    # Enamel, lapis, brass filigree and a coal cap.
    x,y=-.686,-.205
    rings([(x,y,z,r,r) for z,r in [(.046,.154),(.083,.184),(.113,.142),(.159,.153),
           (.236,.146),(.337,.064),(.369,.057)]],'086878',16)
    for i in range(10):
        a=tau*i/10
        line([(x+r*cos(a),y+r*sin(a),h) for h,r in [(.102,.15),(.206,.159),(.34,.064)]],.008,gold)
    for z,r,h,c in [(.054,.19,.04,brass),(.089,.178,.016,gold),(.311,.091,.031,gold),
                    (.345,.073,.335,brass),(.422,.079,.023,gold),(.48,.058,.157,navy),
                    (.615,.081,.026,gold),(.674,.154,.02,brass),(.694,.16,.012,gold)]:
        rod((x,y,z),(x,y,z+h),r,c,n=16)
    for z in [.463,.574]:ball((x,y,z),(.076,.076,.045),trim,n=10)
    rod((x,y,.708),(x,y,.806),.058,'922e33',.109,12)
    rod((x,y,.793),(x,y,.82),.114,gold,n=12)
    for i in range(6):
        a=tau*i/6
        ball((x+.06*cos(a),y+.06*sin(a),.821),(.031,.028,.022),'ff6529' if i%2 else ink,n=6)
    # The loose end is articulated from the last ferrule to the hand.
    line([(x,y,.383),(-.83,-.257,.458),(-.907,-.39,.388),(-.896,-.53,.195),
          (-.794,-.62,.105),(-.626,-.65,.094),(-.536,-.66,.125)],.023,ink)
    rod((-.584,-.656,.107),(-.536,-.66,.125),.03,gold)


def dreamer_face(skin,hair,coat,trim,seated):
    # Drooping eyelids and a distant gaze. The eyes sit high for the skywatcher.
    ball((0,-.013,1.465),(.199,.186,.218),skin,n=16)
    ball((0,.056,1.519),(.21,.184,.198),hair,n=16)
    for s in (-1,1):
        x=.078*s
        ball((s*.19,-.02,1.44),(.043,.047,.061),skin)
        ball((x,-.185,1.465),(.051,.019,.036),'ffdcc7')
        z=1.458 if seated else 1.476
        ball((x-.009,-.205,z),(.021,.009,.023),ink)
        ball((x-.016,-.215,z+.005),(.007,.005,.006),white,n=6)
        ball((x,-.193,1.493 if seated else 1.508),(.055,.023,.027),skin,s*.12)
        ball((x,-.186,1.526+.009*s),(.052,.014,.013),hair,-.14*s)
        ball((s*.112,-.16,1.42),(.039,.011,.014),'c16159',n=8)
        for j in range(4):
            ball((s*(.027+j*.038),-.123+.011*j,1.301+.029*j),
                 (.049,.062,.088-.01*j),hair,s*.29,n=8)
        ball((s*.048,-.19,1.398),(.058,.024,.021),hair,s*.27)
    ball((0,-.205,1.428),(.031,.026,.026),skin)
    ball((0,-.186,1.368),(.025,.013,.018 if seated else .026),'5c2434')
    if seated:
        for i in range(4):
            ball((0,.022,1.614+.051*i),(.287-i*.023,.264-i*.016,.106),
                 [coat,trim,cream,coat][i],(-1)**i*.26,16)
        band(1.569,.263,.236,.026,gold)
        jewel(.03,-.253,1.632,.056,'0abeb2')
        for s in (-1,1):
            wheel(.202*s,-.056,1.373,.036,gold)
            jewel(.201*s,-.071,1.329,.016,trim)
        leaf((.16,-.136,1.695),.62,trim,.142)
        leaf((.16,-.161,1.704),.4,'e44850',.112)
    else:
        for i in range(-3,4):
            ball((i*.048,-.15+.009*abs(i),1.609-.012*abs(i)),(.054,.067,.067),hair,.19*i,n=8)
        rings([(0,.013,1.589,.233,.226),(.012,.036,1.729,.227,.211),
               (.12,.058,1.798,.178,.147),(.26,.06,1.774,.094,.069),
               (.325,.064,1.617,.018,.02)],coat,16)
        band(1.592,.245,.242,.051,trim,.016)
        band(1.627,.248,.246,.011,cream,.016)
        ball((.325,.064,1.597),(.049,)*3,trim)
        leaf((-.163,-.168,1.633),-.6,cream,.143)
        rosette(-.169,-.186,1.639,.052,'cd402d')


def stargazer_coat():
    # A travelling satchel, patched elbow-length cape and a little sun clasp.
    rings([(0,.184,.38,.311,.083),(0,.164,1.124,.285,.148),(0,0,1.26,.15,.133)],'642837',16)
    for s in (-1,1):
        rod((s*.169,-.116,1.174),(0,-.201,1.068),.042,'94374a')
        line([(s*.246,-.086,.558),(s*.232,-.091,.752),(s*.189,-.068,1.11)],.009,gold)
    rosette(0,-.227,1.077,.052,gold)
    line([(.14,-.111,1.176),(.053,-.197,1.002),(-.15,-.172,.811)],.032,leather)
    slab(-.21,-.19,.727,.101,.056,.091,'95472e',-.12)
    slab(-.21,-.245,.77,.107,.018,.044,'bf6737',-.12)
    jewel(-.213,-.271,.735,.019,jade)
    for i in range(3):
        leaf((-.245+.04*i,-.192,.808),-.6+i*.24,'8fbd50',.082)


def market_actor(key,d):
    act=d['activity']
    ash=d.get('ashkari')
    green=d.get('greenmarch')
    seated=act in ('shisha','roll','cards','sip','toast','tea','story','cider')
    bow=act in ('watch','spy')
    skin,hair,coat,trim=d['colors']
    w=.222 if act in ('sip','plot','spear','saber','tea','salute','pennon','forge','cider') else .187
    dz=-.205 if seated else 0
    base=group("Doublet")
    if act=='forge':green_anvil()
    if act=='shisha':
        dz=-.432
        qadir_corner(coat,trim)
    elif seated and ash:
        tea_corner(act,coat,trim)
    elif seated:
        cask(0,.023,.452,.191)
        if act=='roll':
            cask(0,-.81,.704,.304)
            rod((0,-.81,.704),(0,-.81,.716),.301,'274b43',n=16)
            for i in range(12):
                a=tau*i/12
                x,y=.263*cos(a),-.81+.263*sin(a)
                rod((x,y,.716),(x,y,.727+.012*(i%4)),.033,bronze,n=8)
            bottle(.217,-.787,.748,teal)
        if act=='toast':
            for i in range(3): bottle(.318+.084*i,.081,.005,[teal,'694029',red][i])
    for s in [-1,1]:
        if act=='shisha':
            knee=(s*.329,-.203,.239)
            rod((s*.115,0,.278),knee,.132,coat,.116)
            ball(knee,(.116,.121,.113),coat)
            ankle=(-s*.132,-.323,.154+s*.027)
            rod(knee,ankle,.11,coat,.074)
            rod(Vector(knee).lerp(Vector(ankle),.79),ankle,.089,trim,.08)
            ball((-s*.205,-.321,.14+s*.027),(.145,.076,.065),brass,s*.19)
            continue
        hip=(s*.102,0,.749+dz)
        knee=(s*.17,-.349,.472) if seated else (s*.112,-.018,.451)
        ankle=(s*.186,-.332-.059*s,.105) if seated else (s*.148,.023*s,.105)
        x,y,_=ankle
        rod(hip,knee,.115,black,.084)
        ball(knee,(.091,.089,.092),leather)
        rod(knee,ankle,.079,black,.069)
        p,q=Vector(ankle),Vector(knee)
        rod(p,p.lerp(q,.72),.082,leather,.098)
        for h in [.15,.66]:
            rod(p.lerp(q,h),p.lerp(q,h+.082),.098,bronze if h<.2 else '9d5736')
        ball((x,y-.046,.08),(.092,.149,.081),leather)
        ball((x,y-.056,.036),(.098,.159,.036),ink)
    finish(base)
    body=group("Mantle",(0,0,.751),base)
    if green:
        green_coat(act,w,coat,trim)
        if act=='skywatch':stargazer_coat()
    elif ash:
        bazaar_robe(act,w,coat,trim,seated)
    else:
        rings([(0,0,.681,w+.046,.181),(0,0,.901,w,.142),(0,0,1.133,w+.038,.176),
               (0,0,1.248,.126,.112)],coat,16)
        band(.792,w+.048,.19,.093,'562c28')
        band(.803,w+.052,.194,.015,bronze)
        slab(0,-.201,.84,.054,.018,.039,bronze)
        slab(0,-.222,.84,.035,.01,.024,ink)
        for s in [-1,1]:
            ball((s*w*.87,-.117,.81),(.067,.071,.091),leather)
            jewel(s*w*.87,-.188,.828,.016,bronze)
            rod((s*w,-.108,1.168),(-s*.141,-.162,.866),.029,'90432c')
            rod((s*w,-.138,1.168),(-s*.141,-.192,.866),.006,bronze)
        # A belted dirk in a dark sheath, with bright metal throat and chape.
        for a,b,r,c in [(0,.38,.037,black),(.32,.36,.044,bronze),(.36,.52,.025,'90432c')]:
            rod((w+.082,.224-a*.56,.462+a),(w+.082,.224-b*.56,.462+b),r,c)
        rod((w+.082,-.071,.79),(w+.082,.085,.881),.018,bronze)
        ball((w+.082,-.071,.982),(.034,)*3,trim,n=8)
        for z,r,c in [(1.13,.263,trim),(1.159,.27,coat),(1.217,.241,trim)]:
            band(z,r,.203,.049,c)
        jewel(0,-.205,1.163,.044,trim)
        hem=.628 if seated else .29
        rings([(0,.202,hem,.289,.081),(0,.176,1.132,.298,.137),(0,.017,1.252,.158,.14)],coat,12)
        rings([(0,.202,hem,.294,.086),(0,.202,hem+.037,.294,.086)],trim)
        # The same watchful eye as the red banners on the market stairs.
        for s in (-1,1):
            line([(-.145,.294,.948),(0,.32,.948+.083*s),(.145,.294,.948)],.012,trim)
            line([(s*.218,.254,hem+.01),(s*.232,.266,1.12)],.009,trim)
        ball((0,.318,.948),(.032,.016,.052),bronze,n=6)
        if bow:
            rod((.092,.236,.782),(-.261,.243,1.32),.086,leather,.105)
            rod((-.243,.243,1.286),(-.269,.243,1.332),.11,bronze)
            for i in range(4):
                x=-.211-.034*i
                tip=(x-.133,.255,1.532+.04*sin(i*2))
                rod((x,.248,1.27),tip,.009,'bc8543')
                leaf(tip,-.53,trim if i%2 else cream,.075)
            if act=='spy':recurved_bow(.321,.272,.907,trim)
    finish(body)
    head=group("Face",(0,0,1.26),body)
    if act in ('shisha','skywatch'):dreamer_face(skin,hair,coat,trim,seated)
    elif green:green_face(skin,hair,coat,trim,green,act)
    elif ash:bazaar_face(skin,hair,coat,trim,ash,act)
    else:outlaw_head(skin,hair,coat,trim,act not in ('sip','toast','whisper'))
    finish(head)
    arms=[]
    for s in [-1,1]:
        sleeve=group("Sleeve",(0,0,0),body)
        ball((0,0,0),(.103,.11,.11),coat)
        rod((0,0,0),(0,0,.26),.103,coat,.067)
        rod((0,0,.081),(0,0,.113),.099,trim)
        finish(sleeve)
        sleeve.location=Vector((s*w,0,1.145-.751))
        cuff=group("Bracer",(0,0,0),body)
        ball((0,0,0),(.072,)*3,black)
        rod((0,0,0),(0,0,.249),.078,coat if ash or green else leather,.057)
        for z in [.052,.177,.214]:rod((0,0,z),(0,0,z+.016),.081-z*.075,bronze)
        finish(cuff)
        hand=group("Greeting" if s<0 else "Tool",(0,0,0),body)
        ball((0,0,0),(.063,.06,.068),skin if ash or green else black)
        if act=='skywatch':
            ball((-.054*s,-.022,.028),(.024,.024,.044),skin,-s*.55,n=8)
        else:
            for j in [-1,0,1]:ball((0,-.051,.028*j),(.045,.018,.016),skin,n=7)
        if act=='shisha' and s<0:
            rod((-.084,-.059,-.111),(.105,.081,.109),.021,gold,.013)
            rod((-.072,-.05,-.095),(.048,.039,.043),.029,ink)
            ball((-.084,-.059,-.111),(.031,)*3,gold)
        if green:green_prop(act,coat,trim,s>0)
        elif s<0:
            if ash:bazaar_prop(act,coat,trim)
            else:contraband(act,trim)
        finish(hand)
        arms.append((s,sleeve,cuff,hand))
    extras=[]
    if act=='shisha':
        for i in range(8):
            hose=group("SilkHose",(0,0,0),base)
            rod((0,0,0),(0,0,HOSE_LINK+.004),.022,ink)
            ball((0,0,0),(.024,)*3,gold if i%2==0 else ink,n=8)
            finish(hose)
            extras.append(hose)
    if act=='skywatch':
        for s,_,_,hand in arms:
            fingers=group("Grasp",(0,0,0),hand)
            for i in range(4):
                x=(i-1.5)*.026
                t=.067-.011*abs(i-1)
                rod((x,0,0),(x*1.23,0,t),.016,skin,.013,n=7)
                rod((x*1.23,0,t),(x*1.25,-.021,t+.023),.013,skin,.011,n=7)
            finish(fingers)
            fingers.location=(0,-.005,.041)
            extras.append(fingers)
    if act=='roll':
        for i in range(2):
            die=group("IvoryDie",(0,0,0),base)
            slab(0,0,0,.039,.039,.039,cream)
            for s in [-1,1]:
                for j in [-1,1]:
                    ball((.019*j,.018*j,.039*s),(.009,)*3,ink,n=6)
                    ball((.039*s,.021*j,-.021*j),(.009,)*3,red,n=6)
                ball((0,.039*s,0),(.011,)*3,ink,n=6)
            finish(die)
            extras.append(die)
    # A few baked sprays stay attached when an editor moves the whole post.
    if act in ('water','forge'):
        water=act=='water'
        for i in range(5):
            spray=group('WaterDrop' if water else 'Ember',(0,0,0),base)
            for x in (-1,1):
                ball((x*.019,.008*x,.014*x),(.011,.011,.029 if water else .015),
                     ('70ccef' if x<0 else 'beefff') if water else ('ff8e25' if x<0 else 'ffde65'),n=5)
            finish(spray)
            extras.append(spray)
    body.location.z+=dz
    animate_market(act,body,head,arms,extras)
    if act in ('skywatch','shisha'):
        # Match the measured adventurer even on the service NPC path.
        base.scale=(2.316/1.771,)*3

def animate_market(act,body,head,arms,extras):
    # Bake hand targets to simple mesh transforms. No runtime IK or scripts.
    length=GREEN_LOOPS[act]*24 if act in GREEN_LOOPS else {'shisha':288,'skywatch':336,'roll':168,'cards':168,'sip':216,'toast':192,'spy':240,
            'watch':204,'plot':192,'whisper':192,
            'tea':336,'story':336,'weave':288,'fan':312,'spear':384,'saber':360,
            'oud':264,'drum':288,'oranges':312,'scales':312,'scent':348,'hawk':372}[act]
    def smooth(a,b,u):
        t=min(1.,max(0.,(u-a)/(b-a)))
        return t*t*(3-2*t)
    def reach(start,end):
        return (end-start).to_track_quat('Z','Y')
    nodes=[head,body]+[part for _,*pieces in arms for part in pieces]+extras
    for f in range(0,length+1,3):
        u=f/length
        a=tau*u
        def pulse(t1,t2,t3,t4):
            return smooth(t1,t2,u)-smooth(t3,t4,u)
        lift=pulse(.12,.29,.49,.69)
        laugh=pulse(.56,.64,.78,.9)
        glance=pulse(.45,.58,.7,.87)
        nod=sin(3*a)*.06
        turn=.21*sin(a)
        lean=.04*sin(2*a)
        main=Vector((-.288,-.272,.918))
        off=Vector((.296,-.246,.886))
        tilt=roll=0.
        if act=='shisha':
            draw=pulse(.105,.263,.408,.603)
            nod=(.13*sin(2*a)-.09)*(1-draw)-.13*glance
            turn*=1-draw
            lean=-.036+.035*cos(2*a)
            # Mouthpiece ends just at the lower lip when the hand rises.
            main=Vector((-.288,-.332,.941)).lerp(Vector((-.105,-.269,1.259)),draw)
            off=Vector((.298,-.21,.8+.139*glance))
        elif act=='skywatch':
            catch=pulse(.19,.382,.51,.685)
            follow=pulse(.318,.54,.605,.83)
            main=Vector((-.298,-.226,.828)).lerp(Vector((-.29+.071*sin(2*a),-.252,1.598)),catch)
            off=Vector((.256,-.294,.915)).lerp(Vector((.246+.052*cos(3*a),-.231,1.571)),follow)
            main.y-=.151*sin(pi*catch)
            off.y-=.145*sin(pi*follow)
            nod=-.32-.46*pulse(.065,.24,.659,.901)+.056*sin(3*a)
            turn=-.31*sin(a)+.11*sin(2*a)
            lean=-.079*catch+.056*sin(2*a)
            for j,fingers in enumerate(extras):
                fingers.rotation_euler.x=.25+1.66*pulse(.41+.13*j,.48+.13*j,.603+.13*j,.72+.13*j)
        elif act in ('sip','toast'):
            to_lips=lift if act=='sip' else pulse(.66,.76,.82,.96)
            cheer=lift if act=='toast' else 0
            main+=Vector((.208,-.139,.39))*to_lips+Vector((-.064,-.127,.534))*cheer
            tilt=-1.05*to_lips-.15*cheer
            off.z+=laugh*(.176+.076*sin(5*a))
            lean+=.103*to_lips+(.125+.049*sin(7*a))*laugh
            nod+=.162*to_lips+.078*laugh*sin(7*a)
            turn*=1-to_lips
        elif act=='roll':
            shake=pulse(.045,.15,.265,.32)
            toss=pulse(.26,.32,.38,.55)
            main+=Vector((.146,-.071,.24))*shake+Vector((.237,-.218,.17))*toss
            main.z+=.052*shake*sin(14*a)
            lean-=.223*toss
            nod-=.205*glance
            for i,die in enumerate(extras):
                # Small dice disappear into the closed fist on the pickup.
                t=smooth(.294,.455+.012*i,u)
                hop=abs(sin(t*pi*1.6))*(1-t)*.33
                die.location=(-.077+.137*i,-.495-t*(.244+.122*i),.755+.092*(1-t)+hop)
                die.rotation_euler=(tau*t,(i+1)*pi*t,.45*i+3*t)
                die.scale=(max(.001,pulse(.294,.319,.865,.965)),)*3
        elif act=='cards':
            main+=Vector((.172,-.075,.237))*lift
            off+=Vector((-.225,-.139,.139))*glance
            lean-=.158*glance
            nod-=.156*lift
        elif act=='spy':
            main+=Vector((.209,-.128,.497))*lift
            off+=Vector((-.218,-.167,.482))*lift
            turn*=1-lift
            nod*=1-lift
        elif act=='watch':
            main.x-=.109+.04*lift
            off+=Vector((-.173,-.002,.668))*glance
            turn+=.42*lift-.31*glance
            nod+=.094*glance
        elif act=='plot':
            main=Vector((-.174,-.372,.976+.026*sin(a)))
            off+=Vector((-.212,-.119,.235))*lift
            off.x+=.049*sin(3*a)*lift
            nod-=.19*lift
        elif act=='whisper':
            main+=Vector((-.087,-.048,.077))*glance
            tilt=.32+.29*sin(2*a)
            off+=Vector((-.146,-.053,.449))*glance
            lean-=.17*glance
            turn+=.276*lift
        elif act in GREEN_LOOPS:
            main,off,tilt,roll,nod,turn,lean=green_pose(act,a,lift,glance,nod,turn,lean)
        else:
            main,off,tilt,roll,nod,turn,lean=bazaar_pose(act,a,lift,glance,nod,turn,lean)
        body.rotation_euler=(lean,.028*sin(a),.33*sin(2*a) if act=='spy' else .057*sin(a))
        if act=='forge':
            body.rotation_euler=(0,0,0)
            t=((3*u)%1-.44)/.125
            for i,spark in enumerate(extras):
                angle=i*tau/5
                q=min(1.,max(0.,t))
                spark.location=(-.143+.32*q*cos(angle),-.565+.26*q*sin(angle),.752+.94*q*(1-q)-.194*q)
                spark.scale=(max(.001,sin(pi*q)**.5),)*3
        if act=='water':
            # Start at the transformed spout, following the torso lean.
            spout=main+Euler((tilt,0,0)).to_matrix()@Vector((0,-.375,-.049))
            joint=Vector((0,0,.751))
            start=joint+body.rotation_euler.to_matrix()@(spout-joint)
            for i,drop in enumerate(extras):
                t=(f/12.+i*.2)%1
                drop.location=start+Vector((.038*t*sin(i*3),-.29*t,-(start.z-.026)*t*t))
                drop.scale=(max(.001,pulse(.239,.298,.491,.553)*sin(pi*t)**.5),)*3
        if act=='shisha':
            # Curve from the stationary ferrule to the moving hand in base space.
            joint=Vector((0,0,.751))
            end=body.location+body.rotation_euler.to_matrix()@(main+Vector((-.084,-.059,-.111))-joint)
            start=Vector((-.536,-.66,.125))
            # Fixed-length links along a circular arc. Solve the angle per
            # link from the chord length, so both sockets stay connected.
            axis=end-start
            bow=Vector((-.63,-1,.48))
            bow=(bow-bow.project(axis)).normalized()
            count=len(extras)
            lo,hi=0,tau/count
            for _ in range(16):
                angle=(lo+hi)*.5
                if HOSE_LINK*sin(count*angle/2)/sin(angle/2)>axis.length:
                    lo=angle
                else:
                    hi=angle
            for i,link in enumerate(extras):
                t=angle*((count-1)*.5-i)
                direction=axis.normalized()*cos(t)+bow*sin(t)
                link.location=start
                link.rotation_mode='QUATERNION'
                link.rotation_quaternion=direction.to_track_quat('Z','Y')
                start+=direction*HOSE_LINK
        head.rotation_euler=(nod,.052*sin(a),turn)
        for s,sleeve,cuff,hand in arms:
            shoulder=sleeve.location
            target=(main if s<0 else off)-Vector((0,0,.751))
            if act not in ('weave','drum','shisha','skywatch') and act not in GREEN_LOOPS and not (s<0 and act=='spear'):
                target.z+=.017*sin(2*a+s)
            # Bend down and out so neither elbow pops through the cloak.
            delta=target-shoulder
            bend=Vector((s*.48,.18,-1))
            bend=(bend-bend.project(delta)).normalized()
            elbow=shoulder.lerp(target,.5)+bend*max(0,.271**2-.25*delta.length_squared)**.5
            cuff.location=elbow
            hand.location=target
            if act=='skywatch':
                raised=catch if s<0 else follow
                hand.rotation_euler=(1.03*(1-raised),-.22*s,.49*s)
            elif act=='shisha':
                hand.rotation_euler=(0,0,0)
            elif act in GREEN_LOOPS:
                hand.rotation_euler=(tilt if s<0 else 0,roll if s<0 else 0,0)
            elif act in ('weave','spear','scales'):
                hand.rotation_euler=(0,roll,0)
            else:
                hand.rotation_euler=(tilt if s<0 else 0,roll+.087*sin(a)*s,.065*sin(2*a))
            for part,start,end,size in [(sleeve,shoulder,elbow,.26),(cuff,elbow,target,.249)]:
                part.rotation_mode='QUATERNION'
                part.rotation_quaternion=reach(start,end)
                part.scale.z=(start-end).length/size
        for obj in nodes:
            obj.keyframe_insert('rotation_quaternion' if obj.rotation_mode=='QUATERNION' else 'rotation_euler',frame=f)
            if obj not in (body,head):
                obj.keyframe_insert('location',frame=f)
                obj.keyframe_insert('scale',frame=f)
    for obj in nodes:
        data=obj.animation_data
        action=data.action
        data.action=None
        track=data.nla_tracks.new()
        track.name='Idle'
        track.strips.new('Idle',0,action)
        track.mute=True


def build(key,d):
    for obj in list(scene.objects): bpy.data.objects.remove(obj,do_unlink=True)
    if 'activity' in d:
        market_actor(key,d)
        export(key)
        return
    skin,hair,coat,trim=d['colors']
    crew=['kest', 'moth', 'barge', 'lace', 'nibs', 'sedge', 'flintlock', 'roan', 'glint', 'wren', 'marra']
    sentinel=key=='ninekeys_guard'
    guard=sentinel or key in ('ash_watch','crown_watch')
    company=sentinel or key=='marra'
    ash=key=='ash_watch'
    plate,edge,border=('302c40','665567','e07b37') if ash else ('6987ad','c6e4f2',gold)
    if sentinel:plate,edge,border=steel,silver,bronze
    child=d['height']<1.5
    stock=1.19 if key in ['bruna','orrin','zavnik','oswin','davor'] else (.88 if key in ['sable','linn','fenn','elara','poppy','isola'] else 1.)
    banker=key in ('aurelia','nadira')
    trader=key in ('loren','rafiq')
    if trader:stock=1.27
    if key=='kara':stock=1.08
    if key in ['barge','flintlock','marra']:stock=1.23
    if key in ['moth','lace','wren','glint']:stock=.84
    if sentinel:stock=1.2
    w=.196*stock
    body=group("Doublet")
    for s in (-1,1):
        x=s*.112
        rod((x,0,.22),(x*.84,0,.83),.071,navy,.102)
        ball((x,-.011,.461),(.084,.088,.11),navy)
        ball((x,-.047,.082),(.099,.159,.079),leather)
        ball((x,-.056,.034),(.104,.156,.033),ink)
        rod((x,0,.093),(x,0,.322),.083,leather,.097)
        rod((x,0,.292),(x,0,.34),.104,brass)
        rod((x,0,.135),(x,0,.165),.09,brass)
        jewel(x,-.098,.305,.017,gold)
    skirt=banker or key in ['sable','linn','bruna','vesna','fenn','elara','poppy','isola']
    hem=.19 if banker or key in ['sable','vesna','isola','elara'] else (.42 if skirt else (.51 if key in ['ivo','oren'] else .67))
    wide=w+(.14 if skirt else .034)
    rings([(0,0,hem,wide,wide*.81),(0,0,.79,w+.02,.17),(0,0,.88,w,.142),(0,0,1.08,w+.042,.177),(0,0,1.19,w+.038,.139),(0,0,1.25,.09,.09)],coat,20)
    if not company:
        band(hem,wide+.003,wide*.81+.004,.034,trim)
        band(hem+.05,wide-.005,wide*.81,.008,gold)
    if banker or trader:
        # Fur-lined mantle and a two-tier chain of office.
        band(1.165,w+.083,.2,.04,gold)
        for sign in (-1,1):
            ball((sign*w,-.03,1.176),(.15,.16,.085),cream if key=='aurelia' else trim,sign*.15)
            for i in range(7):
                t=i/6
                ball((sign*(.19-.19*t),-.159-.053*t,1.2-.225*t),(.024,)*3,gold if i%2 else cream)
                ball((sign*(.212-.212*t),-.151-.054*t,1.16-.24*t),(.014,)*3,gold)
            rod((sign*.21,-.105,1.17),(sign*.085,-.171,.868),.024,trim)
        jewel(0,-.224,.966,.051,trim)
        if banker:
            for i in range(16):
                a=tau*i/16
                ball((wide*sin(a),wide*.812*cos(a),hem+.084),(.024,.024,.036),gold)
        else:
            band(.765,w+.038,.197,.082,trim)
            for i in range(-2,3): jewel(i*.067,-.21,.812,.025,gold)
    if key in ['bruna','hobb']:
        rings([(0,-.013,.48,.245,.238),(0,-.02,.85,w,.162),(0,-.032,1.175,.156,.152)],cream if key=='bruna' else brass,16)
        ball((0,-.217,.686),(.117,.023,.083),trim)
        rod((-.12,-.236,.731),(.12,-.236,.731),.01,gold)
    for j in range(3): ball((0,-.18,.957+j*.068),(.018,.014,.018),gold)
    band(.806,w+.025,.188,.086,leather)
    jewel(0,-.197,.85,.042,trim)
    ball((w*.85,-.125,.78),(.074,.067,.095),leather)
    ball((w*.85,-.161,.812),(.079,.044,.044),brass)
    jewel(w*.85,-.207,.805,.014,cream)
    if key in ['sable','linn','poppy']:
        for j in range(3): bottle(-.19+j*.095,-.19,.736,[jade,'c375ff',red][j])
    if key in ['pip','orrin','toma','nell']:
        rod((-.17,-.135,1.19),(.17,-.188,.866),.036,leather)
        ball((.05,.17,1.019),(.21,.125,.25),brass)
        ball((.05,.239,1.106),(.217,.084,.104),leather)
        rod((-.21,.19,1.25),(.31,.19,1.25),.068,trim)
        for x in [-.11,.2]: rod((x,.19,1.25),(x+.037,.19,1.25),.073,leather)
    rod((0,0,1.2),(0,0,1.39),.087,skin)
    if key=='vesna':
        for j in range(19):
            a=tau*j/19
            jewel(.244*cos(a),.2*sin(a),.791+.045*cos(4*a),.023,gold)
        for j in range(9):jewel((j-4)*.042,-.197,1.03+.009*(j-4)**2,.022,gold)
        jewel(0,-.221,.971,.041,teal)
    if key=='ivo':
        for sign in [-1,1]:
            rod((sign*.139,-.143,1.227),(0,-.19,.9),.035,teal)
            bottle(sign*.15,-.171,.744,jade if sign==1 else red)
    if key=='rook':
        for j in range(4):
            rod((-.185,-.17,.944+.067*j),(.186,-.17,.985+.067*j),.02,leather)
            jewel(.098,-.2,.976+.067*j,.024,gold)
    if key=='oren':
        rings([(0,0,1.023,.332,.213),(0,0,1.247,.157,.15)],leather,20)
        band(1.013,.337,.218,.026,trim)
        jewel(0,-.206,1.108,.049,teal)
    if key=='zavnik':
        band(1.202,.157,.148,.037,cream)
    else:
        band(1.194,.192,.16,.054,trim)
        ball((0,-.142,1.19),(.07,.058,.048),trim)
        leaf((0,-.18,1.2),2.71,trim,.085)
    if key=='aldus':
        for s in [-1,1]: rod((s*.19,-.116,1.202),(0,-.194,.938),.026,gold)
        wheel(0,-.213,1.001,.055,gold,9)
    if key=='silas':
        for j in range(3):
            band(1.134+.029*j,.221-.013*j,.183,.034,[trim,brass,trim][j])
        leaf((-.084,-.191,1.178),-2.88,trim,.151)
        for j in range(12):ball((.029*(j-6),-.203,1+.004*(j-6)**2),(.014,)*3,gold,n=6)
        jewel(0,-.213,.952,.038,teal)
    elif key=='rune':
        # Silver bat skull on black linen.
        band(1.186,.202,.169,.069,coat)
        for sign in [-1,1]:
            for i in range(3):leaf((sign*.052,-.188,1.036-i*.026),sign*1.053,'a6a4b9',.083-.012*i)
            rod((sign*.09,-.195,1.043),(sign*.055,-.195,1.146),.019,cream,.001)
        ball((0,-.202,1.036),(.065,.022,.062),cream)
        slab(0,-.208,.984,.034,.013,.028,cream)
        for sign in [-1,1]:ball((sign*.025,-.225,1.04),(.017,.01,.019),ink)
        for i in range(-4,5):ball((i*.04,-.199,.853),(.015,)*3,'bfc4d5',n=5)
    elif key=='kara':
        for sign in [-1,1]:
            rod((sign*.092,0,.593),(sign*.092,0,.656),.104,leather)
            rod((sign*.067,-.136,.839),(sign*.156,-.087,.623),.026,ink)
            for i in range(2):wheel(sign*(.151+.039*i),-.204,.787-.033*i,.041,'c5d5df')
        for j in range(5):
            rope=[]
            for k in range(33):
                a=tau*k/32
                rope.append((-.172+.017*j+.048*cos(a),.234*sin(a),1.136+.184*cos(a)+.008*j))
            line(rope,.014,['f5a733','ffd271'][j%2])
        rod((-.195,-.224,1.086),(-.079,-.224,1.086),.028,leather)
    elif key=='reed':
        leaf((.034,-.172,1.191),2.99,trim,.192)
        for h in [.78,.917]:
            rod((-.181,-.156,h),(.181,-.156,h),.013,brass)
    elif key=='oswin':
        for sign in [-1,1]:
            rod((sign*.171,-.144,1.207),(0,-.182,.918),.029,ink)
            ball((sign*.047,-.2,1.182),(.056,.026,.041),trim,sign*.29)
        jewel(0,-.215,1.18,.024,gold)
        for j in range(13):ball((-.018*j,-.199,.986-.063*sin(pi*j/12)),(.011,)*3,gold,n=6)
        wheel(-.178,-.202,.785,.058,gold)
        ball((-.178,-.202,.785),(.052,.019,.052),cream)
        line([(-.178,-.226,.819),(-.178,-.226,.785),(-.15,-.226,.785)],.005,ink)
    if company:
        black_iron(w,not sentinel,coat)
    elif guard:
        rings([(0,0,.864,.222,.193),(0,0,1.05,.271,.206),(0,0,1.178,.256,.193),(0,0,1.215,.182,.161)],plate,14)
        for j in range(3):
            band(.881+j*.061,.236+j*.012,.202+j*.006,.026,edge)
        band(1.195,.199,.178,.062,plate)
        band(1.244,.2,.18,.016,border)
        jewel(0,-.224,1.112,.062,coat)
        for sign in [-1,1]:
            x=sign*.112
            rod((x,0,.116),(x,0,.42),.095,plate,.102)
            rod((x,0,.33),(x,0,.373),.107,border)
            ball((x,-.068,.444),(.097,.066,.101),edge,n=8)
            rod((sign*.17,-.141,1.188),(sign*.057,-.211,1.11),.017,border)
        if ash:
            for j in range(-2,3):
                leaf((j*.079,-.149,.803),pi-.14*j,plate,.104)
            band(1.228,.185,.179,.067,coat)
        else:
            slab(0,-.182,.68,.079,.017,.127,coat)
            jewel(0,-.201,.637,.032,cream)
    if key in ['fenn','elara']:
        for j in range(12):
            a=tau*j/12
            leaf((.223*cos(a),.183*sin(a),.809),pi-.33*cos(a),trim if j%2 else jade,.204)
        for j in range(-2,3):blossom(j*.072,-.193,1.146+.014*abs(j),'ffa0bf' if key=='fenn' else white)
        if key=='elara':
            for j in range(7):jewel(0,-.256+j*.012,.299+j*.075,.023,teal)
            for sign in [-1,1]:leaf((sign*.121,-.172,1.106),sign*.661,cream,.115)
    elif key=='poppy':
        rings([(0,-.017,.486,.265,.243),(0,-.039,.806,.169,.162)],cream,16)
        rod((-.108,-.239,.616),(.108,-.239,.616),.013,trim)
        blossom(0,-.258,.606,red)
        for sign in [-1,1]:
            rod((sign*.116,-.16,1.155),(sign*.079,-.181,.866),.019,leather)
            for j in range(4):rod((sign*.054,-.187,1.056-.047*j),(-sign*.054,-.187,1.009-.047*j),.006,cream)
    elif key=='lucan':
        rings([(0,-.19,.938,.014,.017),(0,-.16,1.211,.148,.031)],white,6)
        for sign in [-1,1]:
            rod((sign*.159,-.149,1.202),(0,-.211,.919),.036,'111329',.009,5)
            slab(.152*sign,-.158,.792,.054,.019,.016,ink)
        leaf((0,-.205,1.169),pi,trim,.124)
        jewel(0,-.217,1.163,.031,trim)
        slab(-.156,-.177,1.08,.044,.014,.017,white)
    elif key in ['isola','davor']:
        lady=key=='isola'
        rings([(0,.185,.282,.367,.085),(0,.164,1.186,.322,.104),(0,.076,1.302,.186,.121)],coat if lady else ink,14)
        for sign in [-1,1]:
            ball((sign*.252,0,1.182),(.151,.167,.089),cream if lady else ink)
            for j in range(6):
                ball((sign*(.155+.042*j),-.112,1.167-.01*j),(.037,.048,.048),cream if lady else '665567')
            rod((sign*.193,-.162,1.191),(0,-.213,.944),.019,gold)
        for j in range(-5,6):
            ball((.037*j,-.199,1.022+.005*j*j),(.022,)*3,gold,n=7)
        if lady:
            for j in range(-1,2):leaf((0,-.224,1.018),j*.69,cream,.084)
        else:
            wheel(0,-.219,1.082,.071,brass,8)
            jewel(0,-.232,1.083,.049,red)
    if key in crew:
        chief=key=='marra'
        if not chief:
            rod((-.195,-.14,1.196),(.163,-.192,.888),.043,leather)
            for i in range(3):jewel(-.123+i*.086,-.213,1.133-i*.074,.017,trim)
        for j in range(2):
            ball((-.184+.072*j,-.162,.793),(.048,.052,.082),brass if j else leather)
            ball((-.184+.072*j,-.208,.812),(.012,)*3,gold,n=6)
        if key in ['kest','wren','roan','barge']:
            slab(0,.177,1.012,.192,.113,.201,leather)
            rod((-.236,.186,1.241),(.236,.186,1.241),.081,trim)
            for u in [-.123,.123]:rod((u,.186,1.241),(u+.036,.186,1.241),.085,leather)
        if key in ['flintlock','barge']:
            for sign in [-1,1]:
                ball((.269*sign,0,1.176),(.135,.15,.113),ink)
                for j in range(3):ball((sign*(.211+.057*j),-.133,1.184),(.017,)*3,gold)
        if chief:
            # Brocade lining visible on either side of the greaves.
            rings([(0,.205,.157,.449,.121),(0,.208,1.175,.343,.133),(0,.075,1.26,.158,.135)],coat,16)
            rings([(0,.205,.155,.454,.125),(0,.205,.191,.45,.125)],gold,16)
            for s in (-1,1):
                rod((s*.436,.185,.185),(s*.325,.201,1.16),.017,gold)
                jewel(s*.391,.128,.277,.033,teal)
        elif key in ['lace','glint','sedge']:
            rings([(0,.165,.211,.366,.112),(0,.184,1.171,.338,.106),(0,.048,1.276,.166,.14)],trim,16)
            for j in range(11):ball(((j-5)*.032,-.214,1.044+.005*(j-5)**2),(.019,)*3,gold,n=6)
            jewel(0,-.239,1.022,.042,teal)
        if key=='sedge':
            for j in range(3):bottle(.072*j,-.221,.758,[jade,red,teal][j])
    finish(body)
    head=group("Face",(0,0,1.276),body)
    rings([(0,-.042,1.287,.081,.094),(0,-.024,1.337,.148,.144),(0,0,1.453,.192,.185),(0,.008,1.584,.184,.174),(0,.01,1.685,.099,.098)],skin,20)
    bare=key in ['oren','zavnik']
    if bare:
        ball((0,.003,1.566),(.19,.178,.156),skin)
        ball((0,.056,1.58),(.194,.153,.151),hair)
    else: ball((0,.047,1.553),(.21,.187,.219),hair)
    for s in [-1,1]:
        ball((s*.186,0,1.425),(.04,.029,.056),skin)
        if key in ['sable','orrin','linn']: wheel(s*.21,-.019,1.371,.031,gold)
        x=s*.079
        ball((x,-.169,1.461),(.048,.014,.026 if key=='zavnik' else .043),white,s*-.14)
        ball((x,-.183,1.459),(.02,.01,.023 if key=='zavnik' else .036),ink)
        ball((x-.007,-.194,1.475),(.008,.005,.01),white)
        ball((x,-.172,1.521),(.051,.013,.012),hair,s*(-.25 if key in ['sable','zavnik'] or (key=='rook' and s==1) else .04))
        ball((s*.17,-.021 if bare else -.088,1.564),(.036,.054,.107),hair,-s*.2)
        for j in range(3):
            ball((s*(.092+.015*j),-.156+j*.007,1.406+.012*(j%2)),(.005,.005,.005),brass)
    ball((0,-.182,1.415),(.023,.026,.026),skin)
    if key=='zavnik': line([(-.061,-.172,1.351),(0,-.18,1.364),(.061,-.172,1.351)],.008,leather)
    else: line([(-.044,-.177,1.372),(0,-.183,1.355),(.044,-.177,1.378)],.009,ink)
    for i in ([] if bare or guard else range(-2,3)):
        ball((.063*i,-.126+.012*abs(i),1.628+.017*i-(.08 if key in ['reed','oswin'] else 0)),(.069,.065,.09),hair,.61)
    if key in ['aldus','orrin','hobb']:
        if key!='hobb':
            rings([(0,-.124,1.12 if key=='aldus' else 1.24,.021,.036),(0,-.081,1.32,.154,.133),(0,-.06,1.395,.166,.106)],hair)
        for s in [-1,1]: ball((s*.055,-.186,1.38),(.073,.032,.031),hair,s*.31)
    if key in ['linn','nell','sable','bruna']:
        for s in [-1,1]:
            for j in range(5 if key!='bruna' else 2):
                ball((s*(.19+.019*sin(j*3)),.062,1.53-.073*j),(.077,.086,.093),hair,s*.32)
            ball((s*.195,.058,1.225 if key!='bruna' else 1.45),(.071,.077,.023),trim)
    if key=='bruna':
        band(1.608,.223,.213,.108,white)
        for i in range(9): ball((.155*cos(i*tau/9),.145*sin(i*tau/9),1.775),(.132,.134,.137),white)
        ball((0,0,1.811),(.19,.178,.14),white)
    elif key=='sable':
        band(1.596,.423,.361,.034,ink)
        rings([(0,0,1.622,.324,.3),(0,0,1.676,.246,.238),(.04,0,1.876,.152,.147),(.164,0,2.025,.081,.081),(.314,0,1.99,.006,.008)],coat,18)
        band(1.63,.273,.262,.064,trim)
        jewel(0,-.268,1.671,.05,jade)
        line([(.31,0,1.99),(.31,0,1.91)],.006,gold)
        jewel(.31,0,1.88,.025,gold)
    elif key in ['hobb','linn']:
        band(1.613,.363,.321,.029,'f6bd58')
        band(1.643,.219,.209,.118,'d89139')
        band(1.65,.225,.215,.041,trim)
        for i in range(6): leaf((.19,-.16,1.692),tau*i/6,cream,.048)
        ball((.19,-.184,1.692),(.031,.02,.031),gold)
    elif key in ['aldus','pip']:
        if key=='aldus':
            band(1.629,.222,.217,.089,trim)
            ball((-.049,.018,1.735),(.25,.213,.107),coat,-.22)
            leaf((.17,-.116,1.696),.51,cream,.122)
        for s in [-1,1]:
            z=1.462 if key=='aldus' else 1.642
            wheel(.083*s,-.211,z,.064,gold,0 if key=='aldus' else 10)
            if key=='pip': ball((s*.083,-.207,z),(.062,.021,.062),teal)
        rod((-.023,-.214,z),(.023,-.214,z),.01,gold)
    elif key=='orrin':
        ball((0,0,1.663),(.219,.207,.158),trim)
        band(1.592,.224,.222,.072,coat)
        for i in range(24): ball((.224*cos(tau*i/24),.222*sin(tau*i/24),1.63),(.009,.01,.034),trim)
    elif key=='toma':
        band(1.576,.211,.204,.039,trim)
        for i in range(3): leaf((.12,0,1.704),.55*i,trim,.09)
    if key=='vesna':
        for j in range(4):ball((0,.006,1.648+j*.043),(.251-j*.017,.236-j*.013,.087),trim if j%2 else coat,(-1)**j*.18)
        jewel(0,-.24,1.694,.064,teal)
        for s in [-1,1]:
            wheel(s*.21,-.02,1.362,.047,gold)
            jewel(s*.21,-.034,1.291,.021,trim)
            for j in range(5):ball((s*.193,.092,1.56-.076*j),(.074,.081,.099),hair)
    elif key=='rook':
        for j in range(-4,5):leaf((j*.038,.006,1.669-.005*j*j),j*.31,hair,.117+.045*(j%2))
        line([(-.072,-.172,1.389),(.046,-.175,1.346),(.112,-.148,1.398)],.011,ink)
        for j in range(4):wheel(-.204,-.025,1.429-.031*j,.023,gold)
    elif key=='ivo':
        for j in range(15):
            a=j*tau/15
            leaf((.194*sin(a),.024,1.585+.149*cos(a)),a+.47,hair,.075+.031*(j%3))
        for s in [-1,1]:
            wheel(s*.08,-.211,1.461,.069,ink)
            ball((s*.06,-.194,1.371),(.083,.036,.031),hair,-s*.35)
        rod((-.017,-.212,1.466),(.017,-.212,1.466),.009,ink)
        leaf((0,-.139,1.329),pi,hair,.075)
    elif key=='beni':
        ball((-.058,.022,1.722),(.236,.213,.106),trim,-.22)
        band(1.618,.223,.213,.06,coat)
        for s in [-1,1]:wheel(.082*s,-.202,1.435+.021*s,.064,brass)
        rod((-.02,-.204,1.422),(.02,-.204,1.449),.009,brass)
        leaf((-.175,-.082,1.677),-.42,cream,.128)
    elif key=='oren':
        for j in range(-3,4):
            leaf((.038*j,-.124,1.337),pi-j*.088,hair,.15-.019*abs(j))
        for s in [-1,1]:
            ball((s*.067,-.18,1.39),(.083,.031,.029),hair,.24*s)
            ball((s*.081,-.185,1.513),(.064,.021,.022),hair,.21*s)
    elif key=='zavnik':
        for j in range(-6,7):
            for k in range(3):
                ball((j*.016,-.143+.0008*j*j-.009*k,1.303+.012*k+.0008*j*j),(.005,.006,.006),'85726a',n=5)
        for j in range(2):rod((-.065,-.17,1.56+j*.022),(.065,-.17,1.56+j*.022),.003,'a56f5b')

    if key in ['silas','rune']:
        ball((0,.111,1.327),(.209,.112,.398),hair)
        for sign in [-1,1]:
            for j in range(4):
                leaf((sign*(.155+.018*j),-.098+.049*j,1.529),sign*(3.03-.038*j),hair if j%2 else '392635',.239+.032*j)
            wheel(.209*sign,-.143,1.394,.033,gold)
        if key=='silas':
            band(1.623,.336,.298,.032,leather)
            rings([(0,0,1.647,.231,.211),(-.036,0,1.787,.198,.17),(-.061,0,1.824,.158,.138)],leather,18)
            band(1.65,.236,.214,.051,trim)
            leaf((-.19,-.12,1.682),-.727,teal,.161)
            for sign in [-1,1]:
                wheel(sign*.079,-.205,1.458,.058,gold)
                ball((sign*.079,-.205,1.458),(.053,.014,.053),'554073')
                ball((sign*.079-.012,-.219,1.477),(.016,.006,.007),'bdabc7')
                ball((sign*.043,-.19,1.387),(.05,.021,.015),hair,sign*.23)
            rod((-.023,-.209,1.462),(.023,-.209,1.462),.008,gold)
            leaf((0,-.139,1.346),pi,hair,.068)
        else:
            for j in range(3):leaf((-.138+j*.049,-.158,1.707),2.61,hair,.123)
            leaf((0,-.151,1.352),pi,hair,.044)
    elif key=='kara':
        band(1.558,.209,.191,.069,trim)
        ball((0,.121,1.721),(.131,.139,.143),hair)
        for j in range(7):
            ball((.158+.031*sin(j*2.7),.153,1.584-.077*j),(.073,.073,.079),hair)
        band(1.768,.106,.064,.023,trim,.15)
        for sign in [-1,1]:wheel(.205*sign,-.024,1.389,.023,gold)
    elif key=='reed':
        band(1.611,.227,.211,.066,trim)
        rings([(0,0,1.663,.216,.204),(.025,0,1.786,.205,.19),(.165,0,1.804,.076,.067),(.252,0,1.704,.017,.017)],coat)
        ball((.253,0,1.707),(.053,)*3,trim)
        for sign in [-1,1]:ball((sign*.075,-.179,1.382),(.086,.024,.021),hair,-sign*.333)
    elif key=='oswin':
        band(1.629,.257,.231,.022,ink)
        band(1.651,.196,.183,.149,ink)
        band(1.66,.201,.19,.044,trim)
        wheel(-.08,-.209,1.46,.061,gold)
        for j in range(10):ball((-.142-.011*sin(j*.47),-.17,1.452-.025*j),(.009,)*3,gold,n=6)
        for sign in [-1,1]:ball((sign*.065,-.191,1.384),(.079,.029,.03),hair,-sign*.31)
    if guard:
        rings([(0,0,1.522,.232,.222),(0,0,1.622,.241,.234),(0,0,1.734,.166,.162),(0,0,1.791,.051,.056)],plate,16)
        band(1.519,.25,.246,.046,edge)
        band(1.559,.251,.247,.014,border)
        for sign in [-1,1]:
            slab(.179*sign,-.109,1.438,.042,.087,.112,plate,sign*.15)
            jewel(sign*.177,-.201,1.447,.022,border)
        if sentinel:
            sentinel_helm()
        elif ash:
            rings([(0,-.052,1.285,.12,.143),(0,-.05,1.396,.185,.162),(0,-.034,1.433,.198,.172)],ink)
            for i in range(-2,3):rod((i*.038,-.213,1.421),(i*.028,-.204,1.326),.009,border,.002)
            for sign in [-1,1]:leaf((sign*.18,-.086,1.609),sign*.61,edge,.145)
            jewel(0,-.235,1.595,.044,red)
        else:
            rod((0,-.245,1.542),(0,-.222,1.4),.026,edge,.014)
            for j in range(8):
                ball((0,.042*j-.073,1.796+.084*sin(j*.47)-.013*j),(.047,.054,.107),coat)
            jewel(0,-.245,1.601,.032,coat)
    if key in ['fenn','elara','poppy','isola']:
        ball((0,.121,1.421),(.208,.117,.274),hair)
        for sign in [-1,1]:
            if key=='fenn':
                leaf((sign*.158,0,1.433),sign*.89,skin,.105)
                ball((sign*.169,.061,1.689),(.117,)*3,hair)
                blossom(sign*.19,-.106,1.654,'ff96bf')
            elif key=='elara':
                for j in range(7):
                    ball((sign*(.178+.035*sin(j*.95)),.018+.032*j,1.558-.079*j),(.077,.092,.115),hair)
                leaf((sign*.178,-.113,1.601),sign*.75,cream,.111)
                blossom(sign*.183,-.14,1.597,jade)
            elif key=='poppy':
                for j in range(5):
                    ball((sign*(.189+.016*sin(j*3)),.033,1.535-.067*j),(.066,.082,.074),hair)
                blossom(sign*.194,-.042,1.273,cream)
                ball((sign*.109,-.155,1.404),(.036,.009,.014),'ef8468')
            else:
                ball((0,.11,1.708),(.173,.121,.136),hair)
                leaf((sign*.182,-.104,1.591),sign*.63,gold,.113)
            wheel(.203*sign,-.027,1.374,.029,gold)
        if key=='poppy':
            band(1.613,.218,.208,.04,cream)
            for sign in [-1,1]:leaf((.145,-.113,1.682),sign*.87,red,.104)
        if key=='isola':
            band(1.649,.216,.212,.044,gold)
            for j in range(-2,3):
                leaf((j*.073,-.211+.017*j*j,1.657),.176*j,gold,.116-.018*abs(j))
            jewel(0,-.228,1.728,.044,coat)
    elif key=='lucan':
        ball((-.022,.003,1.695),(.221,.176,.088),hair,-.19)
        for sign in [-1,1]:
            slab(.078*sign,-.194,1.466,.068,.011,.044,ink)
            slab(.078*sign,-.208,1.466,.059,.006,.034,'59677b')
            rod((sign*.091,-.216,1.446),(sign*.11,-.216,1.49),.005,white)
        rod((-.018,-.203,1.476),(.018,-.203,1.476),.009,gold)
    elif key=='davor':
        for sign in [-1,1]:
            ball((sign*.074,-.162,1.366),(.092,.042,.034),hair,-sign*.38)
            leaf((sign*.039,-.149,1.345),pi-sign*.204,hair,.092)
        line([(-.114,-.168,1.537),(-.067,-.183,1.389)],.009,'873929')
        band(1.626,.233,.226,.083,ink)
        ball((.056,.02,1.739),(.252,.205,.101),coat,.225)
        jewel(-.093,-.206,1.687,.044,red)
        leaf((-.139,-.132,1.704),-.549,'665567',.143)
    if key in crew:
        if key in ['kest','sedge','moth','wren']:
            ball((0,.091,1.57),(.261,.218,.268),coat)
            for sign in [-1,1]:
                ball((sign*.184,-.093,1.554),(.066,.065,.222),coat,-sign*.29)
                rod((sign*.207,-.131,1.681),(0,-.177,1.769),.051,coat)
            if key!='wren':
                rings([(0,-.058,1.273,.129,.125),(0,-.051,1.413,.182,.159)],trim)
            if key=='sedge':
                for sign in [-1,1]:wheel(.08*sign,-.207,1.46,.06,gold)
        if key in ['roan','barge','flintlock']:
            band(1.556,.215,.209,.081,trim)
            leaf((-.167,0,1.609),-2.27,trim,.163)
            if key!='barge':
                for sign in [-1,1]:ball((sign*.063,-.172,1.371),(.08,.027,.034),hair,sign*.31)
                leaf((0,-.143,1.343),pi,hair,.092)
            else:
                rod((-.127,-.19,1.566),(-.029,-.19,1.383),.009,'86321a')
        if key in ['lace','glint','marra']:
            for sign in [-1,1]:
                for j in range(6):ball((sign*(.178+.019*sin(j*3)),.033,1.538-.068*j),(.063,.074,.081),hair)
            if key=='lace':
                band(1.61,.224,.22,.076,trim)
                blossom(-.165,-.161,1.673,cream)
            if key=='glint':
                ball((0,.066,1.732),(.143,.143,.151),hair)
                wheel(.079,-.201,1.459,.062,gold,9)
                jewel(0,-.201,1.612,.032,teal)
        if key in ['nibs','marra']:
            band(1.612,.363 if chief else .241,.276,.047,ink)
            ball((0,0,1.699),(.249,.219,.119),coat)
            if chief:
                for sign in [-1,1]:
                    rod((0,-.216,1.644),(.351*sign,-.066,1.794),.049,ink)
                    rod((0,-.244,1.679),(.341*sign,-.113,1.819),.012,gold)
                for j in range(3):leaf((-.198,-.019,1.72),-.37-j*.29,[red,trim,red][j],.204)
                jewel(0,-.257,1.692,.051,teal)
                ball((-.08,-.21,1.46),(.061,.017,.054),ink)
                rod((-.216,-.149,1.589),(.137,-.202,1.346),.013,ink)
            else:
                for sign in [-1,1]:wheel(sign*.079,-.206,1.462,.057,brass)
        wheel(.215,-.097,1.38,.034,gold)
    if banker or trader:
        if banker:
            for sign in [-1,1]:
                for j in range(5):
                    ball((sign*.187,.067,1.55-j*.071),(.064,.091,.091),hair)
                wheel(sign*.214,-.054,1.395,.044,gold)
                jewel(sign*.214,-.061,1.32,.024,trim)
            if key=='aurelia':
                ball((0,.112,1.738),(.177,.159,.154),hair)
                band(1.628,.216,.204,.044,gold)
                for i in range(-2,3):
                    jewel(.079*i,-.204+.017*i*i,1.654,.045-.009*abs(i),jade)
                wheel(.079,-.208,1.46,.061,gold)
                for j in range(8):ball((.142,-.164,1.45-.023*j),(.009,)*3,gold)
        else:
            for sign in [-1,1]:
                ball((sign*.067,-.187,1.389),(.091,.035,.038),hair,sign*.25)
                ball((sign*.146,-.171,1.399),(.027,.025,.048),hair,sign*.57)
            if key=='loren':
                ball((-.052,0,1.699),(.32,.273,.129),coat,-.18)
                band(1.612,.254,.229,.074,trim)
                band(1.614,.259,.234,.016,gold)
                for j in range(3):leaf((-.186,-.15,1.682),-.31-j*.28,[cream,gold,trim][j],.195)
                jewel(-.171,-.186,1.67,.048,teal)
            else:
                ball((0,-.095,1.308),(.158,.103,.105),hair)
                jewel(0,-.198,1.287,.025,gold)
        if key in ('nadira','rafiq'):
            for j in range(5):
                ball((0,.008,1.643+j*.048),(.276-j*.018,.245-j*.016,.092),coat if j%2 else trim,(-1)**j*.18)
            band(1.656,.273,.252,.023,gold)
            jewel(0,-.244,1.721,.068,cream if banker else 'fa356c')
            for j in range(2):leaf((.035,-.133,1.802),.38+j*.43,gold if j else cream,.128)
    finish(head)
    if sentinel:skin=leather  # Leather gauntlets
    arms=[]
    for s in [-1,1]:
        a=Vector((s*(w+.025),0,1.135))
        b=Vector((s*(w+.108),-.045,.925))
        hand=Vector((s*(w+.13),-.283,1.028 if s>0 else .946))
        arm=group("Tool" if s>0 else "Greeting",a,body)
        ball(a,(.096,.113,.108),coat)
        rod(a,b,.099,coat,.076)
        rod(b,b.lerp(a,.25),.086,trim)
        ball(b,(.073,.074,.071),skin)
        rod(b,hand,.067,skin,.044)
        rod(b.lerp(hand,.66),b.lerp(hand,.84),.064,leather)
        rod(b.lerp(hand,.81),b.lerp(hand,.87),.065,gold)
        ball(hand,(.06,.067,.067),skin)
        x,y,z=hand
        for i in range(4):ball((x-s*.017,y-.048,z+.023*(i-1.5)),(.042,.028,.016),skin,n=8)
        ball((x-s*.043,y-.019,z+.035),(.028,.039,.028),skin)
        if s>0:
            accessories(key,x,y,z)
            if key=='bruna':
                rod((x,y,.923),(x+.11,y,1.443),.021,brass)
                ball((x+.11,y,1.444),(.08,.03,.111),brass,.2)
                ball((x+.11,y-.012,1.444),(.061,.026,.084),leather,.2)
            elif key=='hobb':
                rod((x,y,.116),(x,y,1.423),.023,brass)
                rod((x-.13,y,1.393),(x+.13,y,1.393),.023,ink)
                for j in range(-2,3):rod((x+.061*j,y,1.398),(x+.061*j,y,1.66),.018,'a7b3bd',.002)
            elif key=='aldus':
                rod((x,y,.95),(x,y,1.21),.018,gold)
                for r in [.174,.125,.061]:wheel(x,y,1.366,r,gold)
                for j in range(8):
                    t=tau*j/8
                    rod((x,y,1.366),(x+.174*cos(t),y,1.366+.174*sin(t)),.006,gold)
                jewel(x,y,1.366,.046,teal)
            elif key=='orrin':
                rod((x,y,.89),(x+.12,y,1.939),.022,brass)
                line([(x+.12,y,1.939),(x+.245,y,1.869),(x+.315,y,1.72),(x+.315,y,1.08)],.005,cream)
                ball((x+.315,y,1.065),(.032,.032,.051),red)
                for j in range(4):wheel(x,y+.005*j,.84-.012*j,.11,'da904b')
            elif key=='linn':
                rod((x,y,.8),(x,y,1.43),.013,teal)
                for j in range(6):leaf((x,y,1.136+.048*j),(-1)**j*1.05,'60bd66',.093)
                for j in range(8):leaf((x,y,1.451),tau*j/8,'ff7894',.076)
                ball((x,y-.025,1.451),(.044,.029,.044),gold)
            elif key=='pip':
                ball((x,y,1.177),(.146,.088,.116),brass)
                ball((x+.084,y,1.289),(.092,.077,.089),gold)
                ball((x+.103,y-.072,1.304),(.027,.013,.027),ink)
                ball((x+.112,y-.084,1.31),(.011,.005,.011),jade)
                rod((x+.154,y,1.28),(x+.228,y,1.252),.038,red,.001)
                for j in range(3):leaf((x-.093,y,1.176),-1.42+.37*j,teal,.101)
                wheel(x,y-.092,1.183,.058,gold,9)
                rod((x-.062,y,1.257),(x-.062,y,1.394),.011,gold)
                for a in [-1,1]:wheel(x-.062+a*.03,y,1.395,.031,gold)
            elif key=='nell':
                rod((x,y,.928),(x,y,1.442),.016,brass)
                for i in range(5):leaf((x,y,1.426),i*tau/5,[cream,trim,gold,teal,red][i],.091)
                wheel(x,y-.025,1.426,.05,gold,10 if key=='pip' else 0)
                jewel(x,y-.033,1.426,.022,trim)
            elif key=='toma':
                ball((x,y,1.216),(.142,.142,.142),cream)
                for j in range(6):
                    t=tau*j/6
                    ball((x+.109*cos(t),y-.065,1.216+.109*sin(t)),(.041,.032,.041),coat,n=6)
                ball((x,y-.129,1.216),(.066,.022,.066),coat,n=5)
            elif key=='sable':
                rod((x+.104,-.639,.44),(x-.075,-.115,1.34),.023,brass)
                jewel(x-.075,-.115,1.34,.039,jade)
        if key=='kara':
            ball(a.lerp(b,.55),(.088,.094,.1),skin)
            rod(a,a.lerp(b,.33),.107,coat)
        if key=='rune':
            rod(b.lerp(hand,.42),b.lerp(hand,.91),.067,ink)
            for k in [.47,.65,.83]:rod(b.lerp(hand,k),b.lerp(hand,k+.039),.069,'adb0bd')
        if company:
            company_arm(a,b,hand,s,not sentinel)
        elif guard:
            ball(a,(.153,.154,.132),plate,n=10)
            rod(a.lerp(b,.12),a.lerp(b,.26),.146,border,.152)
            rod(b.lerp(hand,.19),b.lerp(hand,.79),.092,plate,.068)
            rod(b.lerp(hand,.78),b.lerp(hand,.91),.075,edge)
            if ash:
                for j in range(2):
                    leaf((s*(.237+j*.065),0,1.207),s*(.45+j*.28),edge,.099)
            if s==1:
                rod((x,y,.046),(x,y,1.816),.022,leather)
                for h in [.036,.914,1.109,1.732]:rod((x,y,h),(x,y,h+.058),.029,border)
                rings([(x,y,1.782,.029,.026),(x,y,1.876,.085,.043),(x,y,2.073,.002,.002)],edge,4)
                if ash:
                    leaf((x+.094,y,1.801),.39,edge,.123)
                    leaf((x+.094,y,1.796),2.79,edge,.123)
                    rod((x,y,1.776),(x+.134,y,1.776),.053,plate)
                else:
                    rod((x-.086,y,1.78),(x+.086,y,1.78),.019,border)
            else:
                y-=.106
                if ash:
                    for dy,r,c in [(0,.304,border),(-.029,.274,plate),(-.06,.179,edge),(-.079,.145,ink)]:
                        rod((x,y+dy,z),(x,y+dy-.04,z),r,c,n=12)
                    for j in range(12):ball((x+.236*cos(j*tau/12),y-.074,z+.236*sin(j*tau/12)),(.019,)*3,border,n=6)
                    jewel(x,y-.127,z,.084,red)
                else:
                    for dy,k,c in [(0,1,border),(-.034,.9,coat)]:
                        rings([(x,y+dy,z+h*k,r*k,.036) for h,r in [(-.39,.015),(-.183,.213),(.2,.274),(.27,.012)]],c,8)
                    for i in [-1,0,1]:leaf((x,y-.087,z-.081),i*.66,cream,.133)
                    rod((x-.098,y-.095,z-.087),(x+.098,y-.095,z-.087),.019,border)
        finish(arm)
        arms.append(arm)
    bubbles=[]
    if key=='sable':
        pot=group("Brew")
        x,y=.406,-.593
        for j in range(3):
            t=tau*j/3
            rod((x+.23*cos(t),y+.23*sin(t),0),(x+.19*cos(t),y+.19*sin(t),.189),.044,ink)
        rings([(x,y,z,r,r) for z,r in [(.092,.156),(.162,.272),(.297,.318),(.412,.253),(.452,.264),(.479,.283),(.497,.281),(.497,.237),(.43,.227)]],ink,24)
        for z,r,c in [(.454,.282,gold),(.461,.236,jade),(.208,.302,brass)]:
            rod((x,y,z),(x,y,z+.019),r,c,n=24)
        for s in [-1,1]:wheel(x+.314*s,y,.35,.069,gold)
        jewel(x,y-.316,.32,.067,jade)
        finish(pot)
        for j in range(5):
            p=(x+.154*cos(j*2.5),y+.154*sin(j*2.5),.49)
            bubble=group("Froth"+str(j),p)
            ball(p,(.031,.031,.031),jade,n=8)
            finish(bubble)
            bubbles.append(bubble)
    if key=='fenn': bubbles=wings(body)
    if child:
        head.scale*=1.24
        head.location.z+=.028
    # Keep props attached to hands. Animate each pivot on matching NLA strips.
    size=d['height']/(1.91 if child else 1.76)
    body.scale*=size
    if key=='reed':
        body.scale.x*=.727
        body.scale.y*=.828
        head.scale.x*=1.17
    for name,length in [('Idle',96),('Wave',48),('Talk',72)]:
        for i,obj in enumerate([body,head]+arms+bubbles):
            rest=obj.location.copy()
            for f in range(0,length+1,3):
                u=f/length
                a=tau*u
                amp=sin(pi*u)**2
                t=d['manner']
                rot=(0,0,0)
                if i==0:
                    obj.location.z=size*.009*(1-cos(a))
                    if key=='fenn':obj.location.z+=.216+.063*sin(a*length/48)
                    rot=(.018*sin(a),.018*sin(a),.038*sin(a))
                elif i==1:
                    rot=(.04*sin(a)+(.158*amp*sin(3*a) if name=='Talk' else 0),.052*sin(a)*t,.136*sin(a))
                elif i==2:
                    if name=='Wave': rot=(-1.52*amp,-.27*amp,.39*amp*sin(3*a))
                    elif name=='Talk':rot=(-.72*amp+.235*sin(3*a)*amp,-.25*amp,.25*t*sin(a))
                    else: rot=(.052*sin(a),.039*sin(a),0)
                elif i==3:
                    rot=(.041*sin(a),.044*sin(a),.095*sin(a))
                    if key in ('davor','elara','reed'):rot=(.01*sin(a),.012*sin(a),0)
                    elif key=='rune':rot=(-.17*amp,.19*sin(a),.08*sin(a))
                    elif key=='oren':rot=(.006*sin(a),.006*sin(a),0)
                    elif key=="beni":rot=(.043*sin(2*a),.081*sin(3*a),.03*cos(a))
                    elif key=='sable':rot=(.054*sin(2*a),.104*cos(2*a),0)
                    elif name=='Talk' and key not in ['hobb','orrin']:rot=(-.25*amp,.1*t*amp,.14*sin(a))
                elif key=='fenn':
                    rot=(0,0,(1 if i==4 else -1)*(.36+.51*sin(a*length/12)))
                else:
                    phase=(u*2+i*.213)%1
                    obj.location.z=rest.z+phase*.284
                    obj.scale=Vector((1,1,1))*max(.001,sin(pi*phase))
                    obj.keyframe_insert('scale',frame=f)
                if guard:
                    if i==2:rot=(.041*sin(a)-(.26*amp if name!='Idle' else 0),.014*sin(a),.044*sin(a))
                    if i==3:rot=(.014*sin(a),.019*sin(a),0)
                obj.rotation_euler=rot
                obj.keyframe_insert('rotation_euler',frame=f)
                obj.keyframe_insert('location',frame=f)
            anim=obj.animation_data
            action=anim.action
            anim.action=None
            track=anim.nla_tracks.new()
            track.name=name
            track.strips.new(name,0,action)
            track.mute=True
            obj.location=rest
            obj.rotation_euler=(0,0,0)
    export(key)

def export(key):
    scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=str(out/(key+'.glb')),export_animation_mode='NLA_TRACKS',export_vertex_color='ACTIVE',export_force_sampling=True)

for key,d in json.loads((root/'data/townsfolk.json').read_text()).items():
    import sys
    if '--' not in sys.argv or key in sys.argv[sys.argv.index('--')+1:]: build(key,d)
