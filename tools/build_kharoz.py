"""Kharoz, the Eclipse King. Blender 5.3 -b --factory-startup -P tools/build_kharoz.py"""
import sys
from pathlib import Path
from mathutils import Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fauna_rig as rig
from fauna_rig import joint, tube, jewel, oval, spike, sin, cos, tau, pi

ink,lapis,red,gold,bone,sun=rig.setup('kharoz',('403065','b92640','df9335','ff5014'),'desert_fauna',fill=.33)
blue=rig.mat('Faience','18aab4',.3,.28,.39)
glare=rig.mat('Corona','ffcc59',glow=1.98)
eclipse=rig.mat('Occultation','1c0c2e',.23,.38)

def strip(points,r,c,n=5):
    tube(points,[r]*len(points),c,n)

def arc(center,r,a,b,width,color,n=12):
    x,y,z=center
    strip([(x+r*cos(a+(b-a)*j/n),y,z+r*sin(a+(b-a)*j/n)) for j in range(n+1)],width,color)

def setting(p,w,h,c):
    x,y,z=p
    jewel(p,w,h,gold)
    jewel((x,y-.35*w,z),.84*w,.83*h,ink)
    jewel((x,y-.65*w,z),.626*w,.7*h,c)

def fan(start,end,width,c,edge,hook=0.,nib=gold):
    # Tapered quill with a curved tip, an inlaid spine and a gilt leading edge.
    a,b=V(start),V(end)
    d=b-a
    cross=V((d.z,0,-d.x)).normalized()
    def at(t):
        return a+d*t+cross*hook*t*t
    tube([at(t) for t in (0,.33,.655,.76,.875,1)],
         [(.4*width,.083),(width,.143),(.88*width,.11),(.73*width,.084),(.48*width,.061),.006],
         [lapis,c,edge,c,nib],6,cross)
    tube([at(t)-V((0,y,0)) for t,y in ((.22,.079),(.55,.126),(.92,.058))],
         [.033,.026,.004],edge,4)
    if width>.32:
        tube([at(t)+V((0,y,0)) for t,y in ((.16,.101),(.46,.129),(.72,.106),(.88,.061))],
             [.022,.05,.033,.003],[gold,blue,gold],4)

joint('Root',(0,0,2.52))
# Pleated rear robe and two suspended side panels, edged with lozenges.
tube([(0,0,.61),(0,0,1.3),(0,0,2.54)],[(1.18,.81),(1.03,.82),(.78,.57)],ink,14)
for s in (-1,1):
    joint('Kilt'+str(s),(s*.58,0,2.52),'Root')
    for j in range(10):
        a=(j+.5)*pi/10
        x,y=s*sin(a),-cos(a)
        h=.19+.53*abs(x)+.153*(j%2)
        def pleat(r,z): return (x*r,y*r*.73+.12,z)
        tube([pleat(.82,2.58),pleat(1.13,1.72),pleat(1.39,h+.49),pleat(1.56,h+.38),pleat(1.8,h)],
             [(.17,.14),(.244,.167),(.264,.167),(.221,.137),.008],
             [lapis,red if j%2 else ink,gold,lapis],6,axis=(cos(a),s*sin(a),0))
        jewel(pleat(1.6,h+.59),.097,.178,blue if j%2 else gold)
    for i in range(2):
        x=s*(.55+i*.24)
        tube([(x,-.4,2.58),(x*1.65,-.72,1.91),(x*2.35,-.67,1.28),(x*2.77,-.33,.68+i*.42)],
             [(.21,.081),(.235,.083),(.15,.06),.005],[gold,lapis,gold],6)
joint('Stole',(0,-.55,2.61),'Root')
tube([(0,-.61,2.68),(0,-.92,1.89),(0,-1.13,.77),(0,-1.25,.25)],
     [(.53,.19),(.497,.125),(.42,.14),.008],[red,lapis,gold],8)
for s in (-1,1):
    strip([(s*.43,-.73,2.57),(s*.493,-.942,1.9),(s*.416,-1.138,.77),(0,-1.251,.25)],.042,gold)
    strip([(s*.31,-1.136,1.26),(0,-1.26,.905),(s*.238,-1.211,.74)],.036,blue)
arc((0,-1.136,1.846),.184,0,tau,.041,gold)
strip([(0,-1.164,1.67),(0,-1.26,1.13)],.041,gold)
strip([(-.24,-1.19,1.58),(.24,-1.19,1.58)],.041,gold)
rig.part='Root'
tube([(0,0,2.26),(0,0,2.43),(0,0,2.68),(0,0,2.8)],
     [(1.076,.851),(1.09,.865),(.989,.778),(.927,.73)],[gold,blue,gold],14)
for i in range(14):
    a=tau*i/14
    jewel((1.042*sin(a),-.835*cos(a),2.56),.126,.196,gold)
setting((0,-.93,2.55),.372,.48,sun)

joint('Chest',(0,0,2.64),'Root')
tube([(0,0,2.48),(0,0,3.05),(0,0,4.12),(0,0,4.49),(0,0,4.79)],
     [(.814,.64),(.84,.71),(1.46,.82),(1.416,.769),(.63,.49)],[lapis,ink,lapis,gold],12)
# Each scale wraps the chest. The back carries a second scarab seal.
for s in (-1,1):
    for i in range(4):
        h=3.0+i*.273
        w=.88+.156*i
        tube([(0,-.754-i*.032,h-.226),(s*w*.703,-.59-i*.046,h+.012),
              (s*w,-.08,h+.26),(s*w*.75,.47,h+.18),(0,.74,h-.04)],
             [.121,.178,.133,.153,.102],[gold if i%2 else lapis,red,lapis,gold],6)
        strip([(0,-.86-i*.034,h-.31),(s*w*.698,-.77-i*.042,h-.068),
               (s*w,-.238,h+.23)],.039,blue if i==2 else gold)
for i in range(4):
    r=1.48-.184*i
    oval((0,0,4.405+i*.128),(r,.946-i*.078,.145),[gold,blue,lapis,gold][i],16)
for j in range(15):
    a=(j-7)*.189
    jewel((1.305*sin(a),-.913*cos(a),4.531),.098,.124,glare if j%3==1 else gold)
for s in (-1,1):
    for i in range(4):
        fan((0,-.954,4.08),(s*(1.34-.18*i),-.754,4.61-.23*i),.134,blue,gold)
    strip([(s*.105,-1.029,4.28),(s*.399,-1.053,4.479),(s*.32,-1.035,4.712)],.038,gold)
arc((0,-1.,4.09),.414,0,tau,.058,gold,18)
oval((0,-1.04,4.09),(.315,.18,.39),ink,10)
setting((0,-1.14,4.09),.255,.397,sun)
jewel((0,-1.,3.45),.09,.198,blue)
setting((0,.802,4.1),.398,.552,blue)


# The dial turns independently. The 12 outer teeth align with the nova pylons.
joint('Dial',(0,1.53,5.56),'Root')
tube([(0,1.493,5.56),(0,1.545,5.56)],[1.56,1.56],eclipse,40)
arc((0,1.5,5.56),1.565,0,tau,.078,sun,44)
arc((0,1.5,5.56),1.634,0,tau,.034,glare,44)
for i in range(12):
    a=i*tau/12
    def spoke(r,y=1.51): return (r*cos(a),y,5.56+r*sin(a))
    arc((0,1.51,5.56),1.945,a+.029,a+tau/12-.029,.086,gold,5)
    arc((0,1.51,5.56),1.81,a+.048,a+tau/12-.048,.033,blue,4)
    h=2.62-.32*(i%2)
    tube([spoke(1.59),spoke(1.955),spoke(2.07),spoke(h)],
         [.041,(.201,.133),(.183,.138),.004],[gold,ink,gold],6,axis=(-sin(a),0,cos(a)))
    spike(spoke(1.776,1.377),spoke(h-.135,1.393),.088,glare if i%2==0 else blue)
    spike(spoke(1.776,1.632),spoke(h-.135,1.624),.088,blue)
    for k in (-1,1):
        a+=k*.116
        spike(spoke(1.916),spoke(2.177),.044,gold)
        a-=k*.116
# The sun hawk fans spread from hinged wrists. Primary feathers overlap
# the coverts, with a second layer of enamel and gold in front.
for s in (-1,1):
    side=str(s)
    joint('Wing'+side,(s*.75,.59,4.27),'Chest')
    tube([(s*.86,.64,4.23),(s*1.89,.83,4.411),(s*2.83,.856,5.125)],
         [.34,.416,.239],[lapis,gold],8)
    for i in range(7):
        a=i/6
        fan((s*1.44,.786,4.32),(s*(1.71+1.86*a),1.317,.771+1.786*a),
            .342,lapis if i%2 else ink,gold,.19*s,blue)
    joint('Flight'+side,(s*2.41,.84,4.81),'Wing'+side)
    for i in range(10):
        a=i/9
        start=(s*(1.822+.494*a),.938-.133*a,4.337+.413*a)
        tip=(s*(3.46+1.58*sin(a*2.03)),1.294+.53*a,2.1+4.57*a)
        fan(start,tip,.397,ink if i%2 else lapis,blue if i%3==0 else gold,-s*.29,blue if i%3==1 else gold)
    for i in range(9):
        a=i/8
        fan((s*1.838,.69,4.39),(s*(2.73+1.483*sin(a*1.98)),.753+.478*a,2.42+3.428*a),
            .312,blue if i%2 else lapis,gold,-s*.19)
    rig.part='Wing'+side
    for i in range(8):
        fan((s*1.26,.59,4.29),(s*(1.785+.213*i),.6,.797+.61*i),.261,red if i%2 else ink,gold,.12*s)
    for j in range(2):
        strip([(s*1.58,.44,4.31-j*.18),(s*2.499,.506,4.92-j*.21),
               (s*3.348,.74,5.332-j*.13)],.069 if j else .097,blue if j else gold)
    setting((s*2.646,.458,4.9),.306,.49,glare)

# Faceted jackal mask, gilded muzzle and striped lappets.
joint('Head',(0,0,4.761),'Chest')
tube([(0,-.224,4.796),(0,-.24,5.14),(0,-.19,5.605),(0,-.093,6.169),(0,0,6.443)],
     [(.42,.482),(.824,.692),(.925,.813),(.756,.621),(.38,.424)],lapis,12)
tube([(0,-.53,5.486),(0,-1.03,5.385),(0,-1.674,5.158),(0,-1.956,5.171)],
     [(.483,.53),(.403,.344),(.296,.272),(.309,.218)],[ink,lapis,ink],8)
oval((0,-1.938,5.179),(.335,.247,.18),ink,8)
for s in (-1,1):
    rig.part='Head'
    side=str(s)
    for j in range(7):
        a=j/6
        tube([(s*.592,-.06+.05*j,6.12),(s*(.992+.088*a),-.38+.19*j,5.471),
              (s*(1.126+.21*a),-.46+.221*j,4.976),(s*(1.467+.251*a),-.681+.244*j,4.152-.225*a)],
             [.216,.241,.234,.177],[lapis,gold if j%2==0 else blue,gold if j%2 else lapis],6)
    strip([(s*.276,-1.878,5.111),(s*.356,-1.526,5.182),(s*.56,-.88,5.266),
           (s*.89,-.59,5.304),(s*1.059,-.518,4.823)],.057,gold)
    spike((s*.631,-.815,5.239),(s*.856,-.79,4.805),.124,blue)
    tube([(s*.169,-.984,5.431),(s*.485,-.93,5.611),(s*.79,-.67,5.739)],
         [.045,.268,.093],ink,8)
    tube([(s*.193,-1.086,5.44),(s*.46,-1.122,5.596),(s*.758,-.866,5.747)],
         [.015,.137,.011],glare,6)
    jewel((s*.449,-1.252,5.598),.046,.129,ink)
    tube([(s*.107,-1.102,5.56),(s*.441,-1.163,5.775),(s*.797,-.84,5.962),(s*1.158,-.539,6.101)],
         [.051,.129,.163,.006],[gold,gold,blue],7)
    strip([(s*.32,-1.096,5.386),(s*.57,-1.039,5.389),(s*.767,-.906,5.566)],.037,blue)
    spike((s*.161,-2.14,5.241),(s*.092,-2.149,5.142),.039,lapis)
    for j in range(6):
        x=s*(.306-.014*j)
        y=-.99-j*.171
        spike((x,y,5.045),(x,y-.068,4.856-.182*(j==2)),.084,bone)
    arc((s*.927,-.832,5.026),.159,0,tau,.037,gold,10)
    setting((s*.923,-.84,4.698),.123,.243,blue)
    joint('Ear'+side,(s*.588,.064,5.979),'Head')
    tube([(s*.532,.11,5.881),(s*.782,.129,6.235),(s*1.043,.31,6.951),(s*1.233,.45,7.451)],
         [(.317,.252),(.37,.302),(.214,.142),.004],[gold,lapis,ink],7)
    tube([(s*.628,-.143,6.079),(s*.823,-.18,6.371),(s*1.184,.29,7.297)],
         [.113,(.211,.064),.004],[blue,red],6)
    strip([(s*.52,-.122,6.202),(s*.773,.062,6.865),(s*1.207,.363,7.38)],.046,gold)
rig.part='Head'
for i in range(2):
    tube([(0,-.082,5.988+.211*i),(0,-.082,6.139+.211*i)],
         [(.909-.122*i,.808-.1*i),(.893-.122*i,.796-.1*i)],gold if not i else blue,16)
setting((0,-.939,6.047),.261,.46,sun)
# Uraeus with a flared hood and a tiny solar bead.
tube([(0,-.789,6.258),(0,-.623,6.52),(0,-.502,6.731),(0,-.671,6.89),(0,-.92,6.872)],
     [.074,(.224,.106),(.262,.101),.122,.087],[gold,gold,blue,gold],7)
jewel((0,-.691,6.656),.088,.183,ink)
oval((0,-.63,7.068),(.156,.146,.155),glare)
joint('Jaw',(0,-.623,5.012),'Head')
tube([(0,-.673,5.018),(0,-1.22,4.701),(0,-1.78,4.68),(0,-1.926,4.763)],
     [(.359,.215),(.316,.185),(.213,.148),.083],[ink,lapis,gold],8)
for s in (-1,1):
    for j in range(5):
        x=s*(.22-.013*j)
        y=-1.074-j*.154
        spike((x,y,4.799),(x,y-.06,4.946+.079*(j==3)),.062,bone)
    strip([(s*.273,-1.22,4.69),(s*.199,-1.713,4.559),(0,-1.836,4.514)],.045,gold)
# The emitter follows the upper jaw, independently of the lower fangs.
joint('Muzzle',(0,-2.12,4.956),'Head')


for s in (-1,1):
    side=str(s)
    # Pauldrons float over the joint while the upper arms rotate underneath.
    rig.part='Chest'
    oval((s*1.52,0,4.271),(.731,.685,.638),lapis,10)
    for j in range(3):
        x=s*(1.558+.109*j)
        h=4.581-.214*j
        tube([(x,0,h+.153),(x,0,h),(x,0,h-.051)],
             [(.545,.546),(.682,.647),(.692,.662)],[red if j==0 else lapis,gold],10)
        spike((x+s*.378,-.276,h+.028),(x+s*(.56+.22*j),-.25,h+.88-j*.151),.181,gold)
    setting((s*1.708,-.644,4.259),.423,.49,blue)
    jewel((s*1.707,-.976,4.26),.086,.198,glare)
    joint('Arm'+side,(s*1.454,0,4.208),'Chest')
    tube([(s*1.536,0,4.268),(s*1.806,.03,3.8),(s*2.016,.138,3.373),(s*2.05,.08,3.134)],
         [.457,.43,.305,.33],[ink,lapis,gold],9)
    oval((s*2.05,.08,3.134),(.367,.361,.351),ink)
    joint('Elbow'+side,(s*2.05,.08,3.134),'Arm'+side)
    tube([(s*2.05,.08,3.134),(s*2.111,-.214,2.978),(s*2.145,-.311,2.939),
          (s*2.244,-.739,2.654),(s*2.277,-.864,2.604),(s*2.297,-1.13,2.499)],
         [.347,.529,.479,.41,.42,.31],[ink,gold,lapis,blue,gold],9)
    for k in (-1,1):
        spike((s*(2.256+.201*k),-.331,3.243),(s*(2.517+.34*k),.341,3.992),.132,gold)
    setting((s*2.234,-.748,3.069),.219,.3,glare)
    joint('Palm'+side,(s*2.299,-1.103,2.518),'Elbow'+side)
    oval((s*2.309,-1.324,2.302),(.468,.287,.444),lapis)
    setting((s*2.31,-1.586,2.373),.228,.294,sun)
    tube([(s*1.986,-1.301,2.392),(s*1.761,-1.574,2.298),(s*1.681,-1.813,2.036),
          (s*1.762,-1.997,1.976)],[.153,.14,.101,.005],[ink,gold,bone],6)
    joint('Talons'+side,(s*2.289,-1.427,2.129),'Palm'+side)
    for i in range(4):
        x=s*(1.988+i*.212)
        h=1.644+.095*abs(1.47-i)
        tube([(x,-1.385,2.227),(x,-1.56,2.006),(x,-1.713,h),(x,-1.905,h+.019),(x,-2.131,h+.307)],
             [.121,.125,.101,.09,.003],[ink,gold,lapis,bone],6)

# Do not let the final hand in a bilateral loop inherit the opposite teeth.
for s in (-1,1):
    for limb in ('Palm','Arm','Elbow','Talons','Flight','Ear'):
        assert all(s*rig.verts[i].x>0 for i,w in rig.weights[limb+str(s)]), limb
assert len(rig.weights['Jaw'])>200

def ease(a,b,v):
    t=min(1.,max(0.,(v-a)/(b-a)))
    return t*t*(3.-2.*t)

def animate(pose,w,wave,pace,fall,hurt,_ready,_hit,_bob):
    action=rig.act.name
    nova=action=='Nova'
    # Windup ends at frame 46 (breath) or 60 (eclipse). All casts have
    # twenty frames of recoil. The server can shorten either anticipation.
    frame=rig.frame if action in ('Attack','Nova') else 0
    peak=60 if nova else 46
    p=frame/peak
    def arc_pose(lag):
        lift=ease(.03+lag,.635+lag,p)*(1-ease(.703+lag,.99+lag,p))
        strike=ease(.709+lag,.99+lag,p)*(1-ease(peak+1+lag*peak,peak+20,frame))
        return lift,strike
    draw,snap=arc_pose(0.)
    late,follow=arc_pose(.106)
    if action=='Death':
        fall=ease(.14,.949,rig.t)
        hurt=ease(0.,.132,rig.t)*(1.-ease(.153,.52,rig.t))
    if action=='Hit':
        hurt=ease(0.,.209,rig.t)*(1.-ease(.209,1.,rig.t))
    # The king hovers. Let the heavy wing stroke lead his ascent, then
    # hinge the quills a beat later to scoop sand under the returning fan.
    moving=action in ('Walk','Run')
    beat=w if moving else 2*w
    if frame:
        beat=tau*(.97*draw+.43*snap)+w*.5
    def stroke(angle):
        return sin(angle-.4*sin(angle))+.24*sin(2*angle-.5)
    sweep=stroke(beat)
    drift=stroke(beat-.91)
    bank=sin(w)*min(pace,1.)
    wind=sin(w+.7)
    sway=sin(w-.95)
    flap=sin(beat-.87)
    twist=(6 if nova else 27)*draw-(4 if nova else 19)*snap
    # Sink into a crouch before throwing the sun. The first pulse lifts the
    # body. Its inertia carries the headdress beyond the stopped shoulders.
    load=ease(.01,.17,p)*(1-ease(.17,.37,p))
    air=ease(.18,.72,p)*(1-ease(.79,.995,p))
    land=ease(.82,1.,p)*(1-ease(1.,1.+14/peak,p))
    rebound=ease(1.,1.+10/peak,p)*(1-ease(1.+10/peak,1.+20/peak,p))
    lift=(2.18 if nova else .63)*air-.25*load+.22*rebound
    pose('Root',7*pace-5*hurt-8*draw+7*snap+41*fall,5*bank,2*wave,
         up=.39+.155*drift+.11*pace*flap+lift-.23*land-3.13*fall,
         forward=(.33 if nova else .75)*snap-.33*draw)
    pose('Chest',5*pace+2.6*wind-11*hurt-11*draw+(26 if nova else 14)*snap+35*fall,3*sway+3*bank,twist)
    pose('Stole',-2+4*wave+7*pace+16*follow-10*late,6*sway)
    pose('Head',5+5*sway-9*pace-(15 if nova else 10)*draw+(-13 if nova else 10)*snap-14*hurt+16*fall,
         4*wave-5*bank,-.93*twist+7*sway*(1-snap))
    pose('Jaw',3+3*wind+(18 if nova else 32)*draw+(16 if nova else 28)*snap+12*hurt+17*fall)
    pose('Muzzle')
    spin=ease(.12,.79,p)*81+ease(.78,1.16,p)*99
    pose('Dial',-5*pace+8*draw-7*snap,60*rig.t+spin*(2 if nova else 1),0,
         up=(2.23 if nova else .48)*draw+.35*late-2.25*fall,forward=-.155*draw)
    for s in (-1,1):
        side=str(s)
        a,b=arc_pose(.019*s if nova else .057*s)
        ripple=sin(w+.418*s)
        pose('Ear'+side,-9*flap-16*hurt-16*late,s*(7*ripple+18*follow),s*7*wind)
        pose('Kilt'+side,6*wind+pace*14+22*follow-9*late,-s*(7+5*ripple+11*draw),7*wave)
        pose('Wing'+side,4*wave+7*pace,-s*((10+5*pace)*sweep+(32 if nova else 17)*a-14*b-29*fall),
             s*(13*sweep+17*pace+12*a-28*b))
        pose('Flight'+side,7*wind,s*(14*drift-15*late+21*follow+26*fall),s*(20*drift+13*pace-24*late))
        # Two upturned palms cradle the eclipse before the downstroke.
        # Verdict instead pulls the throwing arm back and braces the other.
        reach=113 if nova else (56 if s==1 else 12)
        drive=11 if nova else (67 if s==1 else -9)
        pose('Arm'+side,13*ripple-9*pace-7*hurt-reach*a-drive*b+16*fall,
             -s*(7+6*wave+(29 if nova else 17)*a+13*b),-s*17*b)
        pose('Elbow'+side,-11*wind-(32 if nova else 57)*a+(58 if nova else 12)*b+12*fall,
             s*(7*ripple-7*draw),-s*(6+(26 if not nova else 6)*draw))
        pose('Palm'+side,-12*sway-27*late+26*follow,s*(32*late-23*follow),s*9*flap)
        pose('Talons'+side,11+10*ripple+37*late-31*follow+26*hurt)

rig.export(animate,[('Nova',80)],clip_lengths={'Idle':120,'Walk':56,'Run':36,'Attack':66,'Hit':16,'Death':72})
print('Kharoz',len(rig.joints),'joints',len(rig.verts),'vertices',len(rig.rig.children[0].data.loop_triangles),'triangles')
