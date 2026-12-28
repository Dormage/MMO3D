"""Blender 5.3 -b --factory-startup -P tools/build_sky_fauna.py -- cloudhart
Run once per species in a fresh Blender process to preserve action names.
"""
import sys
key=sys.argv[-1]
palette={
 'cloudhart':('295448','80bb95','ffca62','60ffdf'),
 'vesper_owl':('352858','7966af','ffbb63','ff64ef'),
 'spire_drake':('324964','adbdce','f3bf54','26deff'),
 'tideclaw':('104660','1fa2a8','fc794c','ffe156'),
 'aurora_ray':('342370','7354bb','5be7ff','ff78c4')}
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fauna_rig as rig
from math import exp, radians
from fauna_rig import limb, joint, tube, eye, jewel, oval, spike, feather, V, sin, cos, tau, pi
ink,dark,stone,edge,ivory,light=rig.setup(key,palette[key],'sky_fauna')
def legs(length,hip,drake=False,knees=False):
    for d in (-1,1):
        for f in (-1,1):
            x,y=d*(.37 if drake else .29),length*f
            joint('Leg%d%d'%(d,f),(x,y,hip),'Root')
            h=hip*.44
            name=rig.part
            if knees: joint(name.replace('Leg','Shin'),(x*1.21,y+.15,h),name)
            shin=rig.part
            tube([(x,y,hip+.09),(x*1.14,y-.12,hip*.8),(x*1.21,y+.15,h),
                  (x*1.28,y,.23),(x*1.28,y,.12)],[.16,.21,.115,.076,.114],[stone,dark,ink,edge],7,
                 bones=[name,name,{name:.5,shin:.5} if knees else name,shin,shin])
            oval((x*1.28,y-.04,.119),(.138,.18,.115),dark)
            if drake:
                for k in (-1,0,1):
                    spike((x*1.28+k*.077,y-.14,.13),(x*1.28+k*.098,y-.34,.025),.051,ivory)
            else:
                jewel((x*1.21,y+.04,h),.055,.128)

def cloudhart():
    # Antlers have their own materials so the game can charge them from root to tip.
    horn=[rig.mat('Antler0',palette[key][2],.35),rig.mat('Antler1','fff0cd'),rig.mat('Antler2',palette[key][3],glow=1.65)]
    joint('Root',(0,0,1.26))
    oval((0,0,1.3),(.45,.86,.49),dark,10)
    oval((0,.49,1.36),(.44,.49,.43),stone)
    spike((0,.76,1.4),(0,1.19,1.92),.205,ivory)
    joint('Neck',(0,-.5,1.42),'Root')
    tube([(0,-.46,1.3),(0,-.64,1.7),(0,-.95,2.1)],[.41,.335,.245],[stone,ivory],
         bones=[{'Root':.7,'Neck':.3},'Neck','Neck'])
    rig.part='Root'
    for d in [-1,1]:
        for i in range(6):
            spike((d*.31,-.57+i*.164,1.53),(d*.48,-.36+i*.16,1.11+.088*i),.135,[edge,stone,ivory][i%3])
        rig.part='Neck'
        for i in range(3):
            spike((d*.17,-.43,1.52+i*.18),(d*.29,.16-i*.1,1.65+i*.23),.137,light if i==1 else edge)
        rig.part='Root'
    joint('Head',(0,-.91,2),'Neck')
    oval((0,-1.04,2.1),(.318,.36,.33),ivory)
    tube([(0,-1.14,2.08),(0,-1.45,1.91),(0,-1.54,1.9)],[.23,.154,.126],[stone,ink],7)
    jewel((0,-1.34,2.24),.108,.2)
    for d in [-1,1]:
        eye((d*.22,-1.25,2.105),.091)
        spike((d*.23,-1,2.17),(d*.64,-.83,2.44),.12,stone)
        tube([(d*.16,-1,2.31),(d*.37,-.95,2.58),(d*.62,-.82,2.82),
              (d*.7,-.59,3.16),(d*.61,-.4,3.45)],[.105,.097,.079,.049,.004],[horn[0],horn[0],horn[1],horn[2]],6)
        for k in range(3):
            x=.32+k*.16
            spike((d*x,-1+k*.13,2.5+.2*k),(d*(x+.13),-1.28+k*.09,2.93+.22*k),.065,horn[1])
        jewel((d*.82,-.67,2.82),.076,.164,horn[2])
    legs(.49,1.28,knees=True)

def wings(z,span):
    for d in [-1,1]:
        joint('Wing'+str(d),(d*.32,0,z),'Root')
        tube([(d*.23,0,z),(d*.82,-.23,z+.34),(d*span*.75,-.16,z+.25),
              (d*span,.35,z+.13)],[.19,.166,.11,.005],[dark,edge,ivory],6)
        for row in range(2):
            for i in range(7):
                f=i/7
                x=.38+f*(span-.47)
                end=x+(.32+.45*f)*(1-row*.44)
                p=(d*x,-.12+f*f*.26,z+.18+.11*row)
                q=(d*end,1.17-.52*f-.51*row,z-.42+.39*f+.38*row)
                feather(p,q,.205 if not row else .15,[stone,dark,stone,ivory][(i+row)%4])
                if row and i%2==0:jewel((d*x,-.235+f*f*.26,z+.24),.067,.106)

def vesper_owl():
    joint('Root',(0,0,1.46))
    oval((0,0,1.48),(.56,.51,.73),dark)
    for j in range(3):
        for k in range(-2,3):
            spike((.177*k,-.41+.042*k*k,1.27+.172*j),(.19*k,-.45+.042*k*k,.94+.177*j+.052*abs(k)),.121,[stone,ivory,edge][j])
    for d in [-1,1]:
        for i in [-1,0,1]:
            tube([(d*.25,0,1.04),(d*.25+i*.08,-.14,.81),(d*.25+i*.11,-.33,.75),(d*.25+i*.1,-.32,.62)],[.08,.056,.04,.003],[edge,edge,ivory],5)
    joint('Head',(0,-.08,1.84),'Root')
    oval((0,-.11,2.06),(.675,.465,.52),stone,10)
    for d in [-1,1]:
        oval((d*.267,-.47,2.06),(.333,.16,.34),ivory,10)
        eye((d*.265,-.564,2.07),.228)
        tube([(0,-.68,2.15),(d*.32,-.64,2.36),(d*.57,-.41,2.43),(d*.82,-.14,2.83)],[.062,.129,.135,.002],[edge,edge,stone],6)
        for i in range(3):
            spike((d*.49,-.34,2.18-i*.14),(d*(.89-.05*i),-.29,2.27-i*.24),.105,dark)
    spike((0,-.57,2.01),(0,-.79,1.72),.116,edge)
    jewel((0,-.6,2.38),.117,.236)
    wings(1.59,1.96)

def spire_drake():
    joint('Root',(0,0,.81))
    oval((0,0,.87),(.575,1,.57),dark)
    for i in range(6):
        y=i*.27-.7
        oval((0,y,1.1),(.565,.292,.315),stone)
        spike((0,y,1.24),(0,y+.19,1.88-.06*i),.145,edge if i%2 else light)
    joint('Tail',(0,.66,.85),'Root')
    tube([(0,.65,.89),(0,1.29,.68),(.18,1.82,.48),(.36,2.23,.7),(.4,2.54,.9)],[.36,.29,.16,.11,.004],[stone,dark,edge,light])
    for i in range(4):spike((i*.065,1+i*.28,.83-i*.05),(i*.065,1.19+i*.28,1.21-i*.089),.094,ivory)
    joint('Head',(0,-.58,1.05),'Root')
    oval((0,-.97,1.13),(.528,.62,.49),stone)
    tube([(0,-1.17,1.19),(0,-1.63,1.04),(0,-1.85,1.03)],[.397,.294,.215],[stone,ivory])
    for d in [-1,1]:
        eye((d*.359,-1.34,1.24),.116)
        tube([(d*.17,-1.56,1.32),(d*.44,-1.25,1.42),(d*.53,-.82,1.61),(d*.59,-.3,1.97)],[.068,.15,.135,.003],[ivory,edge,ivory],6)
        for i in range(3):
            spike((d*.41,-1.15+.18*i,1.11),(d*.82,-.81+.22*i,1.52-.22*i),.166,ivory)
            spike((d*.22,-1.41-.15*i,.91),(d*.216,-1.43-.15*i,.68),.054,ivory)
    jewel((0,-1.42,1.465),.12,.196)
    joint('Jaw',(0,-1.11,.88),'Head')
    tube([(0,-1.04,.89),(0,-1.54,.72),(0,-1.81,.765)],[.295,.177,.09],[dark,edge])
    legs(.54,.84,True)

def tideclaw():
    joint('Root',(0,0,.82))
    oval((0,0,.8),(.925,.727,.43),dark,12)
    oval((0,0,.985),(.94,.74,.36),edge,12)
    oval((0,0,1.08),(.907,.7,.41),stone,12)
    for k in range(7):
        a=k*tau/7
        spike((.52*cos(a),.44*sin(a),1.25),(.78*cos(a),.69*sin(a),1.73+.16*cos(3*a)),.175,ivory)
    jewel((0,0,1.57),.356,.65)
    for d in [-1,1]:
        tube([(d*.21,-.51,1.07),(d*.34,-.78,1.38)],[.104,.061],dark)
        eye((d*.34,-.78,1.38),.167)
        for k in range(3):
            y=(k-1)*.43
            joint('Leg%d%d'%(d,k),(d*.57,y,.81),'Root')
            tube([(d*.55,y,.79),(d*1.24,y*1.62,1.01),(d*1.49,y*1.8,.52),(d*1.59,y*2,.015)],[.18,.185,.115,.008],[dark,stone,edge],6)
            jewel((d*1.24,y*1.62,1.04),.133,.182,ivory)
        joint('Arm'+str(d),(d*.59,-.34,.9),'Root')
        tube([(d*.59,-.34,.9),(d*1.08,-.84,.85),(d*1.07,-1.23,1.02)],[.176,.214,.131],[dark,ivory])
        oval((d*1.07,-1.34,1.11),(.427,.396,.44),edge)
        jewel((d*1.07,-1.71,1.09),.136,.222)
        for f in [-1,1]:
            if f==1:joint('Pincer'+str(d),(d*1.09,-1.34,1.23),'Arm'+str(d))
            tube([(d*1.11,-1.41,1.13+f*.23),(d*.87,-1.61,1.14+f*.39),(d*.58,-1.76,1.16+f*.34),(d*.39,-1.88,1.15+f*.08)],[.205,.18,.114,.002],[edge,edge,ivory],7)

def aurora_ray():
    joint('Root',(0,0,1.53))
    oval((0,0,1.52),(.53,1.14,.36),dark)
    oval((0,-.22,1.69),(.542,.81,.29),stone)
    for i in range(5):jewel((0,-.71+i*.32,1.92-.07*abs(2-i)),.15-.018*i,.21,edge)
    for d in [-1,1]:
        rig.part='Root'
        eye((d*.313,-.825,1.66),.119)
        # The horns open around the ball of energy he charges between them.
        joint('Horn'+str(d),(d*.29,-.71,1.49),'Root')
        tube([(d*.29,-.71,1.49),(d*.53,-1.09,1.41),(d*.581,-1.42,1.46),(d*.42,-1.66,1.73)],[.174,.116,.076,.002],[stone,edge,light])
        joint('Wing'+str(d),(d*.31,0,1.55),'Root')
        joint('Fin'+str(d),(d*1.2,.05,1.6),'Wing'+str(d))
        tube([(d*.28,-.04,1.54),(d*.72,0,1.56),(d*1.39,.14,1.64),(d*2.35,.61,1.94)],
            [(.86,.206),(.87,.194),(.525,.13),(.008,.009)],[stone,dark,stone],8,(0,1,0),
            bones=['Wing'+str(d),'Wing'+str(d),{'Wing'+str(d):.5,'Fin'+str(d):.5},'Fin'+str(d)])
        for i in range(6):
            rig.part=('Wing' if i<3 else 'Fin')+str(d)
            x=.48+i*.265
            z=1.66+i*.028
            spike((d*x,-.76+i*.17,z),(d*(x+.48),.43+i*.06,z+.15),.104,edge if i%2 else ivory)
            feather((d*x,.36,z-.11),(d*(x+.4),1.58-i*.144,z-.35),.199,stone if i%2 else dark)
            jewel((d*x,-.75+i*.17,z),.075,.117)
    rig.part='Root'
    oval((0,-.98,1.47),(.17,.15,.075),light) # Glow inside the mouth.
    for d in [-1,1]:
        for k in range(3):spike((d*(.06+.09*k),-1.13+.07*k,1.48),(d*(.055+.09*k),-1.17+.07*k,1.32),.036,ivory)
    joint('Jaw',(0,-.52,1.39),'Root')
    tube([(0,-.48,1.36),(0,-.85,1.31),(0,-1.17,1.36)],[(.34,.10),(.29,.085),(.10,.035)],[stone,edge],8,(1,0,0))
    for d in [-1,1]:
        for k in range(2):spike((d*(.09+.1*k),-1.08+.1*k,1.36),(d*(.09+.1*k),-1.12+.1*k,1.49),.032,ivory)
    parent='Root'
    for i in range(3):
        y=.7+i*.615
        joint('Tail'+str(i),(0,y,1.51),parent)
        parent=rig.part
        tube([(0,y,1.51),(0,y+.34,1.49),(0,y+.63,1.51)],[.144-.03*i,.11-.02*i,.106-.027*i],[dark,edge],6)
        jewel((0,y+.42,1.5),.09,.148)
    spike((0,2.52,1.51),(0,3.21,1.57),.172,light)

def ease(a,b,x):
    x=min(1,max(0,(x-a)/(b-a)))
    return x*x*(3-2*x)
def rush(x,k=3.5):
    x=min(1,max(0,x))
    return (exp(k*x)-1)/(exp(k)-1)
windup=rig.windup_clock(.5,1.3)
SLAM=.64 # Shared with scripts/antler_slam.gd.

def hart(pose,w,wave,pace,fall,hurt):
    p=k=0
    if rig.clip=='Attack':
        p,k=windup(min(1,2*rig.t)),max(0,2*rig.t-1)
    back=1-ease(.22,.95,k)
    slam=rush((p-SLAM)/(1-SLAM))
    crouch=ease(0,.13,p)*(1-ease(.12,.34,p))
    rear=ease(.1,.46,p)*(1-slam)
    hang=ease(.4,.64,p)*(1-slam)
    down=slam*back
    # The body turns about the hind hips, so those hooves carry all his weight.
    pitch=-60*rear-7*hang+6*crouch+17*down-10*hurt+2*pace*sin(2*w)
    lunge=.62*down
    hip=V((0,.49-.05*rear-lunge+.12*crouch,1.28-.16*crouch+.02*hang-.10*down-.05*hurt+.034*wave*(pace==0)*.5+.05*pace*sin(2*w+.8)))
    if fall:
        pose('Root',8*fall,86*fall,0,up=-.8*fall)
        turned=None
    else:
        a=radians(pitch)
        def turned(v): return V((v[0],v[1]*cos(a)-v[2]*sin(a),v[1]*sin(a)+v[2]*cos(a)))
        base=V((0,0,1.26))
        move=hip-turned(V((0,.49,1.28))-base)-base
        pose('Root',pitch,0,0,up=move.z,forward=-move.y)
        def inside(q):
            v=V(q)-base-move
            return V((v[0],v[1]*cos(a)+v[2]*sin(a),-v[1]*sin(a)+v[2]*cos(a)))+base
    pose('Neck',16*rear+10*hang+44*down-14*hurt-3*wave*(1+pace)*back+12*fall,0,4*wave*(1-min(1,p*6)))
    pose('Head',26*rear-12*hang+50*down+10*hurt-3*wave,0,6*wave*(1-min(1,p*6)))
    for d in [-1,1]:
        for f in [-1,1]:
            tag='%d%d'%(d,f)
            x,y=d*.29*1.28,.49*f
            rest=V((x,y,.12))
            if fall:
                target=rest+V((0,-.16*f*fall,.2*fall*(1 if d>0 else .4)))
            else:
                step=d*f*(1 if pace<1.2 else 1)
                foot=rest+V((0,.36*pace*step*wave,.22*pace*max(0,-step*cos(w))))
                if f>0:
                    # Hind hooves hop forward with the slam and step back after it.
                    foot+=V((0,-lunge,.16*sin(pi*slam)+.10*sin(pi*(1-back))*(k>0)))
                    target=inside(foot)
                else:
                    foot+=V((0,-lunge*1.15,.10*sin(pi*(1-back))*(k>0)))
                    paw=.22*sin(p*26+d*1.4)*hang
                    tuck=V((x*.9,y-.5-.10*d*hang+paw*.4,.74+.10*d+paw))
                    target=inside(foot).lerp(tuck,rear if p<SLAM else 1-ease(.35,.98,slam))
            limb('Leg'+tag,'Shin'+tag,(x,y,.12),target,(0,1 if f<0 or rear<.5 else -.2,0) if f<0 else (0,1,0))

# Windup fractions, shared with scripts/aurora_volley.gd.
SPIT,SHOT=.68,.78
def ray(pose,w,wave,pace,fall,hurt):
    p=k=0
    attack,charge=rig.clip=='Attack',rig.clip=='Charge'
    if attack or charge:
        p,k=windup(min(1,2*rig.t)),max(0,2*rig.t-1)
    pitch=7*pace-17*hurt+75*fall
    roll=9*wave
    up=.15*wave-1.09*fall
    forward=0
    jaw=3+2*wave+20*hurt+14*fall
    flap=(13+12*pace)*sin(w*(2 if pace else 1))+63*fall
    lag=(9+9*pace)*sin(w*(2 if pace else 1)-.9)+20*fall
    fold=curl=horn=0
    tail,sweep=0,17
    calm=ease(.35,1,k)
    if attack or charge:
        roll,sweep=5*wave*calm,9*(1-p)+17*calm
        flap=13*sin(w)*max(1-ease(0,.2,p),calm)
        lag=9*sin(w-.9)*max(1-ease(0,.2,p),calm)
        up*=max(1-ease(0,.2,p),calm)
    if attack:
        # Breathe in with the wings high, then whip the head forward and spit.
        draw=ease(0,.46,p)
        snap=rush((p-.5)/(SPIT-.5))
        out=1-ease(.12,.8,k)
        kick=sum(exp(-(p-SPIT-i*.05)*26) for i in range(5) if p>SPIT+i*.05)
        pitch+=-30*draw*(1-snap)+15*snap*out-5.5*kick*out
        up+=.30*draw*(1-snap)-.05*snap*out
        forward=-.42*draw*(1-snap)+(.5*snap-.09*kick)*out
        jaw+=12*draw*(1-snap)+34*snap*(1-ease(0,.45,k))
        flap+=-44*draw*(1-snap)+27*snap*out
        lag+=-30*draw*(1-rush((p-.56)/.2))+16*snap*out
        fold=-22*draw*(1-snap)+20*snap*out
        tail=-30*draw*(1-snap)+16*snap*out
        horn=-10*draw*(1-snap)+8*snap*out
    elif charge:
        # Cup both wings around the growing ball, sink back under its weight, then throw them open.
        cup=ease(.02,.30,p)
        load=ease(.2,.72,p)
        burst=rush((p-.68)/(SHOT-.68))
        held=1-burst
        out=1-ease(.15,.85,k)
        shake=sin(p*170)*load*held
        pitch+=-15*cup*held-9*load*held+17*burst*out+.9*shake
        up+=(.16*cup+.12*load)*held+.02*burst*out+.012*shake
        forward=-(.25*cup+.42*load)*held+.72*burst*out
        jaw+=9*cup*held+33*burst*out
        flap+=(-14*cup-8*load)*held+30*burst*out+2.2*shake
        lag+=-6*cup*held+25*burst*out
        fold=(58*cup+7*load)*held-34*burst*out
        curl=(44*cup+13*load)*held-30*burst*out
        horn=(20*cup+7*load)*held-9*burst*out
        tail=(-24*cup-15*load)*held+25*burst*out
    pose('Root',pitch,roll,0,up=up,forward=forward)
    pose('Jaw',jaw)
    for d in [-1,1]:
        # Positive fold brings a wing tip forward.
        pose('Wing'+str(d),0,d*flap,-d*fold)
        pose('Fin'+str(d),0,d*lag,-d*curl)
        pose('Horn'+str(d),0,0,d*horn)
    for i in range(3):
        idle=max(1-p,calm)
        pose('Tail'+str(i),11*sin(w-i*.79)*idle+tail,0,sweep*cos(w-i*.69))

def animate(pose,w,wave,pace,fall,hurt,ready,hit,bob):
    if key=='cloudhart':
        hart(pose,w,wave,pace,fall,hurt)
    elif key=='aurora_ray':
        ray(pose,w,wave,pace,fall,hurt)
    elif key=='spire_drake':
        pose('Root',-10*ready+8*hit+65*fall-12*hurt,up=bob+.14*ready-.11*hit-.45*fall,forward=.41*hit)
        pose('Head',-4*wave-22*ready+10*hit,0,8*wave+19*ready-11*hit)
        pose('Jaw',4+3*wave+47*ready)
        pose('Tail',8*wave,0,23*wave-37*hit)
    elif key=='tideclaw':
        pose('Root',5*hit+83*fall-9*hurt,4*wave,11*ready,up=bob-.46*fall,forward=.36*hit)
        for d in [-1,1]:
            pose('Arm'+str(d),-32*ready+12*hit,0,d*(33*ready-24*hit))
            pose('Pincer'+str(d),-32*ready+29*hit)
            for k in range(3):
                step=wave*d*(-1)**k*pace
                pose('Leg%d%d'%(d,k),0,-d*max(step,0)*15,18*step)
    else:
        pose('Root',7*pace-19*ready+34*hit-17*hurt+75*fall,9*wave,up=.15*wave+.374*ready-.48*hit-1.09*fall,forward=1.07*hit)
        pose('Head',-6*wave-22*hit,0,29*wave)
        for d in [-1,1]:
            pose('Wing'+str(d),0,d*((13+12*pace)*sin(w*(2 if pace else 1))-39*ready+48*hit+63*fall),-d*47*hit)
    if key=='spire_drake':
        for d in [-1,1]:
            for f in [-1,1]:
                step=d*f*pace
                pose('Leg%d%d'%(d,f),23*wave*step+(-26*ready if f<0 else 15*ready),up=.164*max(step*cos(w),0))

globals()[key]()
rig.export(animate,(('Charge',60),) if key=='aurora_ray' else (),
    clip_lengths={'cloudhart':{'Attack':45},'aurora_ray':{'Attack':60}}.get(key))
