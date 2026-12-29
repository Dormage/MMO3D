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

def build(key,d):
    for obj in list(scene.objects): bpy.data.objects.remove(obj,do_unlink=True)
    skin,hair,coat,trim=d['colors']
    crew=['kest', 'moth', 'barge', 'lace', 'nibs', 'sedge', 'flintlock', 'roan', 'glint', 'wren', 'marra']
    guard=key in ('ash_watch','crown_watch')
    ash=key=='ash_watch'
    plate,edge,border=('302c40','665567','e07b37') if ash else ('6987ad','c6e4f2',gold)
    child=d['height']<1.5
    stock=1.19 if key in ['bruna','orrin','zavnik','oswin','davor'] else (.88 if key in ['sable','linn','fenn','elara','poppy','isola'] else 1.)
    banker=key in ('aurelia','nadira')
    trader=key in ('loren','rafiq')
    if trader:stock=1.27
    if key=='kara':stock=1.08
    if key in ['barge','flintlock','marra']:stock=1.23
    if key in ['moth','lace','wren','glint']:stock=.84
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
    if guard:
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
        if key in ['lace','glint','sedge','marra']:
            rings([(0,.165,.211,.366,.112),(0,.184,1.171,.338,.106),(0,.048,1.276,.166,.14)],ink if chief else trim,16)
            for j in range(11):ball(((j-5)*.032,-.214,1.044+.005*(j-5)**2),(.019,)*3,gold,n=6)
            jewel(0,-.239,1.022,.042,teal)
        if chief:
            for sign in [-1,1]:
                ball((.28*sign,0,1.2),(.166,.177,.107),gold)
                for j in range(6):leaf((sign*(.177+j*.044),-.11,1.183),sign*2.85,brass,.08)
            band(1.206,.197,.173,.07,ink)
            for j in range(3):wheel(.103+.06*j,-.183,.853-.02*j,.027,gold)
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
        if ash:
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
        if guard:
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
    scene.frame_set(0)
    bpy.ops.export_scene.gltf(filepath=str(out/(key+'.glb')),export_animation_mode='NLA_TRACKS',export_vertex_color='ACTIVE',export_force_sampling=True)

for key,d in json.loads((root/'data/townsfolk.json').read_text()).items():
    import sys
    if '--' not in sys.argv or key in sys.argv[sys.argv.index('--')+1:]: build(key,d)
