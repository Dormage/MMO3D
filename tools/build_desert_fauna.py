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
from fauna_rig import joint, tube, eye, jewel, oval, spike, feather, V, sin, cos, tau, pi
ink,dark,stone,edge,ivory,light=rig.setup(key,palette[key],'desert_fauna',fill=.29)

def sun(p,r):
    x,y,z=p
    tube([(x,y+.09,z),(x,y,z),(x,y-.06,z)],[r,r,r*.79],[edge,dark],12)
    oval((x,y-.07,z),(r*.65,r*.25,r*.65),light)
    for i in range(12):
        a=i*tau/12
        spike((x+r*cos(a),y,z+r*sin(a)),(x+1.32*r*cos(a),y,z+1.32*r*sin(a)),r*.109,edge)

def legs(n):
    for d in (-1,1):
        for i in range(n):
            y=(i-(n-1)*.5)*.44
            joint('Leg%d%d'%(d,i),(d*.45,y,.69),'Root')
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
    tube(pts,[.021+j*.014 for j in range(25)],[edge if j%4==0 else dark for j in range(24)],9)
    joint('Neck',(0,.29,.49),'Root')
    tube([(0,-.18,.36),(0,.2,.79),(0,.4,1.25),(0,.26,1.74),(0,-.19,2.14)],
         [.39,.341,.254,.33,.32],[stone,edge,stone,dark])
    for d in (-1,1):
        joint('Hood'+str(d),(0,.12,1.8),'Neck')
        for j in range(8):
            f=j/7
            q=(d*(.46+.47*sin(f*2.35)),.09,1.03+1.33*f)
            tube([(0,.17,1.52+f*.56),q,(q[0]*1.17,.08,q[2]+.057)],
                 [.11,.151,.02],[stone if j%3 else dark,edge],6)
        oval((d*.678,-.071,1.79),(.212,.084,.307),dark)
        jewel((d*.678,-.139,1.79),.146,.225)
    joint('Head',(0,-.17,2.13),'Neck')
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
    jewel(path[-1],.203,.282)
    spike(path[-1],(0,-.615,1.793),.122,ivory)
    legs(4)

def maw_of_dust():
    joint('Root',(0,0,.13))
    for j in range(13):
        a=j*tau/13
        spike((.62*cos(a),.62*sin(a),-.064),(1.2*cos(a),1.2*sin(a),.24+.24*(j%3)),.228,edge if j%2 else stone)
    joint('Neck',(0,0,.32),'Root')
    for j in range(6):
        z=.219+j*.296
        y=.389*sin(j*.675)
        r=.81-j*.047
        tube([(0,y,z-.19),(0,y,z+.077),(0,y,z+.273)],[r*.75,r,r*.772],[stone,dark],10)
        for d in [-1,1]:spike((d*r*.79,y,z),(d*(r+.253),y+.21,z+.352),.123,edge)
    joint('Head',(0,-.02,1.718),'Neck')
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
    if key in ['sun_scarab','glass_stinger']:
        beetle=key=='sun_scarab'
        pose('Root',-9*hurt-17*ready+12*hit+93*fall,3*wave,up=bob-.31*fall+.23*ready,forward=hit*(.65 if beetle else .21))
        for d in [-1,1]:
            for j in range(3 if beetle else 4):
                step=pace*d*(-1)**j
                pose('Leg%d%d'%(d,j),0,-d*max(0,step*wave)*16+d*fall*67,step*17*cos(w))
            if beetle:
                pose('Shell'+str(d),8*wave+24*ready,0,-d*(9+5*wave+39*ready+18*hit))
                pose('Fan'+str(d),6*wave+23*ready,0,-d*(11+7*pace+6*wave+76*ready+53*hit))
            else:
                pose('Claw'+str(d),-9*wave-17*ready,0,d*(25*ready-17*hit))
        if not beetle:
            for j in range(5):
                pose('Hook'+str(j),4*sin(w+j*.55)-9*ready+[41,38,-8,-18,-17][j]*hit-31*fall,4*wave)
    elif key=='opal_cobra':
        pose('Root',0,0,9*pace*wave,up=-.26*fall)
        pose('Neck',-21*ready+54*hit+76*fall-11*hurt,9*wave,up=bob,forward=hit*.35)
        pose('Head',16*ready-42*hit,0,12*wave)
        pose('Jaw',7+6*wave+45*ready+11*hit)
        for d in [-1,1]:pose('Hood'+str(d),0,0,d*(14*wave+36*hit-12*ready))
    elif key=='sirocco':
        pose('Root',5*pace-13*hurt+16*hit,0,-23*ready+28*hit,up=.127*wave+.227*ready-1.799*fall)
        pose('Orbit',11*wave,0,360*w/tau+90*hit)
        pose('Mask',-8*wave-19*hit,0,19*ready-24*hit)
        for d in [-1,1]:
            pose('Hand'+str(d),d*13*wave-47*ready-12*hit,0,d*(31*ready-44*hit+55*fall),forward=.567*hit)
    else:
        pose('Root',up=-.157*pace*abs(wave)-2.84*fall)
        pose('Neck',-9*hurt+44*hit-17*ready,6*wave,up=.107*wave-.367*ready+.291*hit)
        pose('Head',-26*hit+16*ready,0,11*wave)
        for i in range(8):
            a=i*tau/8
            f=5*wave+31*ready-36*hit
            pose('Petal'+str(i),-sin(a)*f,0,cos(a)*f)

globals()[key]()
rig.export(animate)
