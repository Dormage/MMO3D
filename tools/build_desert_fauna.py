"""blender -b --factory-startup -P tools/build_desert_fauna.py -- sun_scarab"""
import sys
key=sys.argv[-1]
palette={
 'sun_scarab':('153853','099d94','ffad29','ffeb5d'),
 'opal_cobra':('322251','994e9b','ffac42','54ffcf'),
 'sirocco':('612138','c55133','f6b449','52faff'),
 'glass_stinger':('221b38','613662','f7772a','faaaed'),
 'maw_of_dust':('642234','bd5735','f69d43','ffc336')}
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fauna_rig as rig
from math import exp
from fauna_rig import joint, tube, eye, jewel, oval, spike, feather, V, sin, cos, tau, pi
ink,dark,stone,edge,ivory,light=rig.setup(key,palette[key],'desert_fauna',fill=.29)

def sun(p,r):
    x,y,z=p
    tube([(x,y+.09,z),(x,y,z),(x,y-.06,z)],[r,r,r*.79],[edge,dark],12)
    oval((x,y-.07,z),(r*.65,r*.25,r*.65),light)
    for i in range(12):
        a=i*tau/12
        spike((x+r*cos(a),y,z+r*sin(a)),(x+1.32*r*cos(a),y,z+1.32*r*sin(a)),r*.109,edge)

hips={} # Hip and foot of each leg he keeps planted.
def legs(n):
    for d in (-1,1):
        for i in range(n):
            y=(i-(n-1)*.5)*.44
            joint('Leg%d%d'%(d,i),(d*.45,y,.69),'Root')
            if key=='glass_stinger':hips['Leg%d%d'%(d,i)]=(V((d*.45,y,.69)),V((d*1.74,y*1.78,.008)))
            tube([(d*.39,y,.67),(d*.99,y*1.35,.49),(d*1.32,y*1.66,.86),
                  (d*1.59,y*1.76,.17),(d*1.74,y*1.78,.008)],
                 [.138,.11,.105,.067,.004],[dark,stone,dark,edge],6)
            oval((d*1.32,y*1.66,.86),(.144,.144,.139),edge)
            spike((d*1.34,y*1.66,.93),(d*1.57,y*1.7,1.14),.069,ivory)

def sun_scarab():
    joint('Root',(0,0,.81))
    oval((0,.15,.87),(.81,1.07,.59),dark,12)
    oval((0,-.7,.98),(.68,.53,.44),stone)
    sun((0,-1.23,1.53),.312)
    for d in (-1,1):
        eye((d*.413,-1.057,1.01),.132)
        tube([(d*.25,-1,.87),(d*.53,-1.18,1.35),(d*.52,-1.22,1.63),(d*.23,-1.25,1.98)],
             [.121,.086,.064,.003],[edge,edge,ivory],7)
        spike((d*.29,-1.04,.83),(d*.17,-1.53,.61),.106,ivory)
        joint('Shell'+str(d),(d*.13,-.45,1.18),'Root')
        oval((d*.417,.32,1.26),(.475,.994,.486),stone,10)
        for k in range(5):
            y=-.31+k*.287
            h=1.75-(y-.31)**2*.52
            tube([(d*.055,y,h-.187),(d*.396,y+.116,h),(d*.786,y,h-.19)],[.053,.066,.028],edge,5)
            jewel((d*.41,y+.126,h),.085,.087,light if k%2 else dark)
        joint('Fan'+str(d),(d*.34,-.32,1.09),'Root')
        for k in range(6):
            feather((d*.45,-.32,1.09),(d*(.45+k*.106),1.81-k*.11,1.15),.14,ivory if k%2 else edge)
    legs(3)

def opal_cobra():
    joint('Root',(0,0,.32))
    pts=[(.92*cos(j*.32),.75*sin(j*.32)+.21,.25+j*.012) for j in range(25)]
    # The coil loosens from these joints, body end first.
    cuts=(20,14,8,3)
    for i,j in enumerate(cuts):joint('Coil%d'%i,pts[j],'Coil%d'%(i-1) if i else 'Root')
    def held(j):
        row={'Root':1.}
        for i,c in enumerate(cuts):
            u=ease(c+1.5,c-1.5,j) if j<c+1.5 else 0
            if u:row={n:w*(1-u) for n,w in row.items()}; row['Coil%d'%i]=u
        return {n:w for n,w in row.items() if w>.001}
    tube(pts,[.021+j*.014 for j in range(25)],[edge if j%4==0 else dark for j in range(24)],9,
         bones=[held(j) for j in range(25)])
    for name,at,parent in [('Neck',(0,.29,.49),'Root'),('Neck1',(0,.4,1.15),'Neck'),('Neck2',(0,.2,1.75),'Neck1')]:
        joint(name,at,parent)
    # Same outline as a four-piece neck, cut finer so that it bends smoothly.
    path=[(0,-.18,.36),(0,.2,.79),(0,.4,1.25),(0,.26,1.74),(0,-.19,2.14)]
    wide=[.39,.341,.254,.33,.32]
    points,radii,tones,bones=[],[],[],[]
    for i in range(4):
        for k in range(3 if i<3 else 4):
            u=k/3
            points.append(V(path[i]).lerp(V(path[i+1]),u)); radii.append(wide[i]+(wide[i+1]-wide[i])*u)
            if k<3:tones.append([stone,edge,stone,dark][i])
    for q in points:
        a,b=ease(.85,1.4,q.z),ease(1.5,1.98,q.z)
        bones.append({n:w for n,w in (('Neck',1-a),('Neck1',a*(1-b)),('Neck2',a*b)) if w>.001})
    tube(points,radii,tones,bones=bones)
    for d in (-1,1):
        joint('Hood'+str(d),(0,.12,1.8),'Neck2')
        for j in range(8):
            f=j/7
            q=(d*(.46+.47*sin(f*2.35)),.09,1.03+1.33*f)
            tube([(0,.17,1.52+f*.56),q,(q[0]*1.17,.08,q[2]+.057)],
                 [.11,.151,.02],[stone if j%3 else dark,edge],6)
        oval((d*.678,-.071,1.79),(.212,.084,.307),dark)
        jewel((d*.678,-.139,1.79),.146,.225)
    joint('Head',(0,-.17,2.13),'Neck2')
    oval((0,-.43,2.21),(.514,.56,.336),stone)
    oval((0,-.834,2.12),(.362,.384,.168),dark)
    jewel((0,-.89,2.387),.129,.193,edge)
    for d in (-1,1):
        eye((d*.314,-.793,2.25),.132)
        spike((d*.21,-.98,2.314),(d*.663,-.27,2.61),.112,edge)
        spike((d*.231,-1.031,2.07),(d*.203,-1.133,1.708),.066,ivory)
    joint('Jaw',(0,-.49,2.03),'Head')
    oval((0,-.796,1.94),(.345,.43,.115),edge)
    for d in (-1,1):spike((0,-1.04,1.99),(d*.107,-1.61,1.936),.033,light)

def sirocco():
    joint('Root',(0,0,1.57))
    for j in range(8):
        z=.09+j*.158
        r=.103+j*.047
        a=j*1.28
        oval((.199*cos(a),.133*sin(a),z),(r,r,.137),[dark,stone,edge][j%3])
    tube([(0,0,.94),(0,0,1.33),(0,0,1.85),(0,0,2.08)],[.35,.494,.766,.41],[dark,stone,dark])
    sun((0,-.62,1.774),.274)
    joint('Mask',(0,0,2.09),'Root')
    oval((0,0,2.378),(.415,.405,.422),ink)
    for j in range(4):
        oval((0,.05,2.57+j*.117),(.538-.047*j,.486-.028*j,.179),[stone,edge,dark,stone][j])
    jewel((0,-.459,2.686),.143,.237)
    for d in (-1,1):
        spike((d*.018,-.426,2.38),(d*.31,-.34,2.482),.055,light)
        spike((d*.28,-.352,2.225),(d*.034,-.474,1.964),.118,edge)
        tube([(d*.367,.035,2.66),(d*.608,.104,2.886),(d*.629,.21,3.291)],[.133,.095,.006],[edge,ivory])
        joint('Hand'+str(d),(d*.61,0,1.913),'Root')
        oval((d*.774,0,1.936),(.371,.388,.312),edge)
        tube([(d*.787,0,1.833),(d*1.14,-.069,1.45),(d*1.267,-.618,1.617)],
             [.241,.19,.228],[stone,dark])
        oval((d*1.269,-.574,1.63),(.278,.153,.245),edge)
        oval((d*1.271,-.852,1.74),(.246,.239,.237),dark)
        for k in range(4):
            x=d*(1.053+.131*k)
            tube([(x,-.901,1.741),(x,-1.069,1.96),(x,-.98,2.101)],[.074,.055,.01],[stone,edge],5)
        jewel((d*1.26,-.847,2.216),.168,.285)
    joint('Orbit',(0,0,1),'Root')
    for j in range(10):
        a=j*tau/10
        jewel((.747*cos(a),.747*sin(a),.835+.205*sin(a*2)),.081,.167,edge if j%2 else light)

def glass_stinger():
    joint('Root',(0,0,.717))
    for i in range(6):
        y=-.72+i*.29
        oval((0,y,.76),(.683-.042*i,.304,.404-.028*i),stone if i%2 else dark)
        jewel((0,y,1.117-.023*i),.134,.167,edge)
    for d in (-1,1):
        for k in range(3):eye((d*(.14+.145*k),-.984+.049*k,.916-.032*k),.077)
        joint('Claw'+str(d),(d*.48,-.52,.79),'Root')
        tube([(d*.46,-.528,.809),(d*1.086,-1.02,.872),(d*.965,-1.451,.66)],[.166,.218,.153],[edge,dark])
        oval((d*.971,-1.585,.699),(.306,.391,.288),stone)
        for f in [-1,1]:
            tube([(d*.97,-1.59,.671),(d*(.921+f*.319),-1.998,.74),(d*.828,-2.36,.931)],[.155,.109,.002],[edge,ivory],6)
    parent='Root'
    path=[(0,.69,.79),(0,1.326,1.09),(0,1.485,1.846),(0,1.061,2.47),(0,.397,2.612),(0,-.28,2.327)]
    for j,(p,q) in enumerate(zip(path,path[1:])):
        joint('Hook'+str(j),p,parent)
        parent=rig.part
        tube([p,V(p).lerp(V(q),.42),q],[.142,.263,.173],[dark,stone],8)
        oval(p,(.196,.181,.173),edge)
    joint('Stinger',path[-1],parent)
    jewel(path[-1],.203,.282)
    spike(path[-1],(0,-.615,1.793),.122,ivory)
    legs(4)

def maw_of_dust():
    joint('Root',(0,0,.13))
    for j in range(13):
        a=j*tau/13
        # Each plate folds flat along the body when he breaches.
        joint('Plate%d'%j,(.62*cos(a),.62*sin(a),-.02),'Root')
        spike((.62*cos(a),.62*sin(a),-.064),(1.2*cos(a),1.2*sin(a),.24+.24*(j%3)),.228,edge if j%2 else stone)
    # The buried tail only shows while he leaps.
    for j in range(3):
        joint('Tail%d'%j,(0,0,-.02-j*.47),'Tail%d'%(j-1) if j else 'Root')
        r=.7-j*.2
        tube([(0,0,.12-j*.47),(0,0,-.2-j*.47),(0,0,-.55-j*.47)],[r*.8,r,.02 if j==2 else r*.66],[stone,dark],10)
        for d in [-1,1]:spike((d*r*.8,0,-.2-j*.47),(d*(r+.22),.1,-.5-j*.47),.11,edge)
    for j in range(6):
        z=.219+j*.296
        y=.389*sin(j*.675)
        r=.81-j*.047
        joint('Seg%d'%j if j else 'Neck',(0,y,z-.12),('Seg%d'%(j-1) if j>1 else 'Neck') if j else 'Root')
        tube([(0,y,z-.19),(0,y,z+.077),(0,y,z+.273)],[r*.75,r,r*.772],[stone,dark],10)
        for d in [-1,1]:spike((d*r*.79,y,z),(d*(r+.253),y+.21,z+.352),.123,edge)
    joint('Head',(0,-.02,1.718),'Seg5')
    oval((0,-.062,1.952),(.727,.571,.701),dark)
    oval((0,-.579,1.921),(.604,.102,.592),ink)
    oval((0,-.665,1.923),(.302,.068,.291),light)
    for j in range(8):
        a=j*tau/8
        x,z=cos(a),sin(a)
        joint('Petal'+str(j),(.647*x,-.237,1.92+.647*z),'Head')
        tube([(.52*x,-.19,1.92+.52*z),(.717*x,-.676,1.92+.717*z),(.596*x,-1.062,1.92+.596*z)],
             [.234,.284,.012],[stone,edge],6)
        for k in [-.11,.11]:
            u,v=cos(a+k),sin(a+k)
            spike((.581*u,-.709,1.92+.581*v),(.311*u,-1.024,1.92+.311*v),.078,ivory)
        jewel((.825*x,-.809,1.92+.825*z),.079,.104)

def animate(pose,w,wave,pace,fall,hurt,ready,hit,bob):
    if key=='glass_stinger':
        sting(pose,w,wave,pace,fall,hurt,bob)
    elif key=='sun_scarab':
        pose('Root',-9*hurt-17*ready+12*hit+93*fall,3*wave,up=bob-.31*fall+.23*ready,forward=hit*.65)
        for d in [-1,1]:
            for j in range(3):
                step=pace*d*(-1)**j
                pose('Leg%d%d'%(d,j),0,-d*max(0,step*wave)*16+d*fall*67,step*17*cos(w))
            pose('Shell'+str(d),8*wave+24*ready,0,-d*(9+5*wave+39*ready+18*hit))
            pose('Fan'+str(d),6*wave+23*ready,0,-d*(11+7*pace+6*wave+76*ready+53*hit))
    elif key=='opal_cobra':
        cobra(pose,wave,pace,fall,hurt,bob)
    elif key=='sirocco':
        pose('Root',5*pace-13*hurt+16*hit,0,-23*ready+28*hit,up=.127*wave+.227*ready-1.799*fall)
        pose('Orbit',11*wave,0,360*w/tau+90*hit)
        pose('Mask',-8*wave-19*hit,0,19*ready-24*hit)
        for d in [-1,1]:
            pose('Hand'+str(d),d*13*wave-47*ready-12*hit,0,d*(31*ready-44*hit+55*fall),forward=.567*hit)
    else:
        maw_motion(pose,w,wave,pace,fall,hurt)

def ease(a,b,x):
    x=min(1,max(0,(x-a)/(b-a)))
    return x*x*(3-2*x)

def rush(x,k=4.5):
    """Exponential acceleration from 0 to 1. scripts/maw_charge.gd moves him by the same curve."""
    x=min(1,max(0,x))
    return (exp(k*x)-1)/(exp(k)-1)

# Windup fractions, shared with scripts/glass_sting.gd.
FIRE,SHOT=.72,.78
# Tail bends in degrees, solved so the stinger ends up pointing at the target.
COIL=(-22,-14,-5,0,-2,-19)
STRIKE=(22,17,-1,-14,-20,-54)
HOLD=(-3,-10,-12,-11,-6,3)
SHOOT=(15,12,-1,-11,-16,-43)
windup=rig.windup_clock(.5,1.3)
def sting(pose,w,wave,pace,fall,hurt,bob):
    p=k=0
    attack,charge=rig.clip=='Attack',rig.clip=='Charge'
    if attack or charge:
        p,k=windup(min(1,2*rig.t)),max(0,2*rig.t-1)
    quiet=max(1-ease(0,.2,p),ease(.5,1,k)) if attack or charge else 1
    tail=[4*sin(w+j*.55)*quiet-31*fall-7*hurt for j in range(5)]+[5*sin(w+2.6)*quiet]
    pitch,up,forward,air=-9*hurt+93*fall,bob*quiet-.31*fall,0,0
    claw,snip=-9*wave*quiet,0
    def bend(shape,amount):
        for j in range(6):tail[j]+=shape[j]*amount
    if attack:
        # Crouch with the tail wound back, spring, and whip the stinger over his head.
        coil=ease(0,.42,p)*(1-ease(.5,.70,p))
        whip=rush((p-.46)/(FIRE-.46),3)
        out=1-ease(.18,.85,k)
        hop=sin(pi*min(1,max(0,(p-.42)/.48)))
        kick=exp(-(p-FIRE)*22)*(p>FIRE)
        bend(COIL,coil*(1-whip)); bend(STRIKE,whip*out)
        tail[3]-=9*kick; tail[4]-=11*kick
        pitch+=-11*coil+15*whip*out-9*hop*(1-whip)
        up+=-.17*coil+.02*whip
        air=.72*hop
        forward=-.12*coil+.10*whip*out
        claw+=-24*coil+13*whip*out-20*hop
        snip=24*coil+10*hop-14*whip*out
    elif charge:
        # Lean back on the hind legs under the growing light, then snap forward.
        lean=ease(.02,.34,p)
        load=ease(.2,.74,p)
        snap=rush((p-.68)/(SHOT-.68),3)
        out=1-ease(.18,.85,k)
        held=1-snap
        shake=sin(p*150)*load*held
        kick=exp(-(p-SHOT)*20)*(p>SHOT)
        bend(HOLD,lean*held); bend(SHOOT,snap*out)
        tail[1]-=10*load*held; tail[2]-=8*load*held
        for j in range(6):tail[j]+=1.1*shake*(-1)**j-6*kick*(j>2)
        pitch+=(-15*lean-9*load)*held+13*snap*out-6*kick+.8*shake
        up+=(.10*lean+.05*load)*held-.10*snap*out
        forward=-(.14*lean+.14*load)*held+.22*snap*out
        claw+=(-19*lean-8*load)*held+12*snap*out
        snip=(27*lean+9*load)*held-13*snap*out
    pose('Root',pitch,3*wave*quiet,0,up=up+air,forward=forward)
    root=rig.rig.pose.bones['Root']
    rest=root.bone.matrix_local.to_3x3()
    body=rest@root.rotation_euler.to_matrix()@rest.inverted()
    base=V((0,0,.717)); move=base+V((0,-forward,up+air))
    for name,(hip,foot) in hips.items():
        d=1 if hip.x>0 else -1
        j=int(name[-1]); step=d*(-1)**j*pace
        spot=foot+V((0,-.34*step*cos(w),.36*max(0,step*wave)))
        # In the air the feet trail behind and tuck under him.
        spot+=V((-d*.16,.22,.10))*min(1,air/.4)+V((0,0,air))
        curled=move+body@(foot+V((-d*.75,0,.75))-base)
        spot=spot.lerp(curled,fall)
        at=move+body@(hip-base)
        rig.turn(name,(foot-hip).rotation_difference(spot-at).to_matrix(),body)
    for d in (-1,1):pose('Claw'+str(d),claw,0,d*snip)
    for j in range(5):pose('Hook'+str(j),tail[j],4*wave*quiet)
    pose('Stinger',tail[5])

# Opal Cobra's neck: Neck, Neck1, Neck2 and Head, solved for where the fangs should be.
COILED=(-29,-11,32,2)
TALL=(1,-25,-16,25)
STRUCK=(54,-21,-23,-23)
def cobra(pose,wave,pace,fall,hurt,bob):
    p=s=0
    attack,charge=rig.clip=='Attack',rig.clip=='Charge'
    if attack or charge:
        # Windup fraction, then seconds since the bite.
        p=windup(min(1,2*rig.t)); s=(1-(1-max(0,2*rig.t-1))**(1/1.55))*.95
    neck=[76*fall-11*hurt,0,0,0]
    calm=max(1-ease(0,.15,p),ease(.55,.9,s)) if attack or charge else 1
    sway,jaw,hood,up,forward,pitch,loose=wave*calm,7+6*wave*calm,14*wave*calm,0,0,0,0
    buzz=0
    if attack or charge:
        out=1-ease(.18,.74,s)
        if attack:
            # Lean back, then a quick low spring with the mouth wide open.
            tall,coil,spring,leap,high=0,ease(0,.5,p),rush((p-.62)/.38,3),.64,.55
        else:
            # Rise and quiver while the light climbs, lean back, spring higher.
            tall,coil,spring,leap,high=ease(0,.3,p),ease(.5,.75,p),rush((p-.77)/.23,2.6),.75,.95
            buzz=ease(.05,.55,p)*(1-spring)
        for j in range(4):
            neck[j]+=(TALL[j]*tall*(1-coil)+COILED[j]*coil)*(1-spring)+STRUCK[j]*spring*out
        # Past the top of the leap by the bite, so she comes down on her victim.
        glide=.36 if attack else .235
        t=(p-leap)*.75+s
        air=high*sin(pi*min(1,max(0,t/glide)))
        up=air-.05*coil*(1-spring)
        forward=-.10*coil*(1-spring)+.25*spring*out
        pitch=-5*coil*(1-spring)+11*spring*out
        jaw+=46*ease(.25,.6,p)*(1-ease(.96,1,p))+(22 if charge else 14)*ease(.16,.3,s)*(1-ease(.4,.7,s))
        hood+=-15*max(tall,coil)*(1-spring)+30*spring*out
        loose=-5*coil*(1-spring)+15*spring*(1-ease(.1,.7,s))
        shake=sin(tau*20*p*.75)
        neck[3]+=1.3*buzz*shake
    pose('Root',pitch,0,9*pace*wave,up=up-.26*fall,forward=forward)
    pose('Neck',neck[0],9*sway,up=bob*calm)
    pose('Neck1',neck[1]); pose('Neck2',neck[2])
    pose('Head',neck[3],0,12*sway+(2*buzz*sin(tau*20*p*.75+1) if buzz else 0))
    pose('Jaw',jaw)
    for d in [-1,1]:
        # Rattles like a rattlesnake's tail, the two sides a quarter beat apart.
        r=buzz*sin(tau*20*p*.75+d*.8) if buzz else 0
        pose('Hood'+str(d),0,6*r,d*(hood+13*r))
    for i in range(4):
        pose('Coil%d'%i,-.35*max(0,loose),0,loose*(.6+.35*i))

def flow(i,p):
    """0 at the tip of the tail, .55 where the coil ends, 1 at the head."""
    return i//9/24*.55 if i<225 else .55+.45*min(1,max(0,(p.z-.36)/2.15))

def maw_motion(pose,w,wave,pace,fall,hurt):
    # Attack: contact is halfway. The script slides him back and hurls him forward.
    q=k=coil=lunge=gape=snap=0
    if rig.clip=='Attack':
        q,k=min(1,2*rig.t),max(0,2*rig.t-1)
        back=ease(.1,.85,k)
        lunge=rush((q-.5)/.46)*(1-back)
        coil=ease(0,.46,q)*(1-ease(.6,.9,q))-.35*sin(pi*ease(.45,1,k))
        snap=ease(.93,1,q)*(1-ease(.12,.55,k))
        gape=ease(.05,.4,q)*(1-ease(.93,1,q))
    shiver=sin(q*70)*max(0,coil)*ease(.3,.5,q)
    air=.85*sin(pi*lunge)+.3*lunge
    pose('Root',-16*coil+50*lunge-5*hurt,0,170*fall,up=-.05*pace*abs(wave)-.2*coil+air-2.84*fall)
    for j in range(13):
        a=j*tau/13
        f=70*lunge-16*coil+4*sin(w+a)+26*fall
        pose('Plate%d'%j,-sin(a)*f,cos(a)*f)
    for j in range(3):
        pose('Tail%d'%j,-9*lunge+6*coil,5*sin(w-j*.9))
    for j in range(6):
        ripple=sin(w-j*.75)
        # The lower rings rock back while the upper ones hook forward, like a spring.
        bend=[-17,-13,-3,8,12,11][j]*coil+[7,5,3,0,-3,-5][j]*lunge
        pose('Seg%d'%j if j else 'Neck',bend+(1.6+2.6*pace)*sin(w*2-j*.75)*(.5 if not pace else 1)-3.6*hurt+7*fall,
             (1.5+2.4*pace)*ripple+1.2*shiver*(-1)**j,1.5*ripple,up=.018*sin(w-j*.8)-.03*max(0,coil))
    pose('Head',15*coil-42*lunge+13*hurt+4*pace*sin(w*2-4.6),0,7*sin(w-4.2)+2*shiver)
    for i in range(8):
        a=i*tau/8
        f=5*sin(w+i*pi/4)+38*gape-46*snap+16*hurt-30*fall
        pose('Petal'+str(i),-sin(a)*f,0,cos(a)*f)

globals()[key]()
rig.export(animate,(('Charge',{'glass_stinger':48,'opal_cobra':120}[key]),) if key in ('glass_stinger','opal_cobra') else (),
    clip_lengths={'maw_of_dust':{'Attack':45},'glass_stinger':{'Attack':48},'opal_cobra':{'Attack':60}}.get(key),
    flow=flow if key=='opal_cobra' else None)
