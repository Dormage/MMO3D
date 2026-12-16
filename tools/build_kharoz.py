"""Blender 5.3 -b --factory-startup -P tools/build_kharoz.py"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fauna_rig as rig
from fauna_rig import joint, tube, eye, jewel, oval, spike, feather, sin, cos, tau, pi
ink,lapis,red,gold,bone,sun=rig.setup('kharoz',('231638','aa1829','e9a43c','ff5415'),'desert_fauna',fill=.22)
turquoise=rig.mat('Faience','18abbf',glow=.52)
glare=rig.mat('Corona','ffca38',glow=2.3)

def arc(center,r,a,b,width,color,n=12):
    x,y,z=center
    tube([(x+r*cos(a+(b-a)*j/n),y,z+r*sin(a+(b-a)*j/n)) for j in range(n+1)],[width]*(n+1),color,6)

joint('Root',(0,0,2.52))
# Fluted burial mantle, split down the front.
for i in range(20):
    a=i*tau/20
    h=.14+.36*(i%2)+.9*max(0,-sin(a))
    tube([(.76*cos(a),.58*sin(a),2.87),(1.05*cos(a),.85*sin(a),1.85),
          (1.42*cos(a),1.22*sin(a)+.21,h+.4),(1.58*cos(a),1.31*sin(a)+.17,h)],
         [.22,.232,.207,.007],[gold,lapis if i%2 else red,gold],5)
tube([(0,0,1.9),(0,0,2.67),(0,0,3.01),(0,0,4.27),(0,0,4.69)],
     [(.68,.46),(.97,.64),(.73,.58),(1.53,.81),(.78,.57)],[lapis,gold,ink,lapis],12)
for i in range(5):
    h=2.86+i*.29
    for d in (-1,1):
        tube([(0,-.61-i*.047,h-.19),(d*(.66+i*.12),-.39-i*.066,h+.05),(d*(.79+i*.11),.14,h+.32)],
             [.094,.18,.04],[gold if i%2 else red,lapis],6)
for i in range(3):
    oval((0,0,4.49+i*.122),(1.43-i*.193,.895-i*.08,.16),[gold,turquoise,gold][i],12)
for h,r in [(2.63,.24),(4.13,.37)]:
    arc((0,-.87,h),r,0,tau,.071,gold,16)
    jewel((0,-.93,h),r*.81,r*1.14,sun)
spike((0,-.84,2.66),(0,-1.34,.34),.355,gold)
jewel((0,-1.16,1.82),.228,.71,turquoise)
# Eclipse dial suspended behind the shoulders.
joint('Dial',(0,.94,5.51),'Root')
for j in range(12):
    a=j*tau/12
    arc((0,.94,5.51),2.08,a+.042,a+.47,.098,gold,6)
    arc((0,.94,5.51),1.91,a+.013,a+.5,.039,sun,6)
    spike((1.99*cos(a),.94,5.51+1.99*sin(a)),((2.72-.33*(j%2))*cos(a),.94,5.51+(2.72-.33*(j%2))*sin(a)),.154,glare if j%3==0 else gold)
joint('Head',(0,0,4.76),'Root')
oval((0,-.155,5.38),(.863,.767,.912),lapis,10)
tube([(0,-.49,5.42),(0,-1.13,5.19),(0,-1.84,5.1),(0,-2.05,5.13)],
     [(.632,.48),(.418,.322),(.283,.211),(.234,.158)],[ink,lapis,ink],8)
for d in (-1,1):
    tube([(d*.461,.05,5.77),(d*.795,.099,6.35),(d*1.014,.29,7.36)],
         [(.316,.36),(.33,.209),.009],[gold,ink],6)
    spike((d*.69,-.169,6.11),(d*.982,.102,7.088),.166,red)
    eye((d*.463,-.831,5.527),.211)
    tube([(d*.109,-1.041,5.43),(d*.653,-.827,5.834),(d*1.17,-.36,5.99)],[.033,.146,.008],[gold,gold])
    for j in range(5):
        y=-1.05-j*.188
        x=d*(.369-.034*j)
        spike((x,y,5.036),(x,y-.071,4.82-(.253 if j==2 else 0)),.077,bone)
    for j in range(6):
        tube([(d*.678,-.04,5.68),(d*(.864+j*.083),.104*j,5.1),(d*(1.106+j*.125),-.16+j*.166,4.32-j*.09)],
             [.199,.229,.057],[gold if j%2 else lapis,turquoise if j%2 else gold],5)
jewel((0,-.961,5.957),.161,.43,glare)
joint('Jaw',(0,-.646,5.02),'Head')
tube([(0,-.71,4.98),(0,-1.32,4.72),(0,-1.85,4.73)],[.385,.229,.16],[ink,gold],7)
for d in (-1,1):
    for j in range(4):spike((d*.176,-1.22-j*.16,4.77),(d*.163,-1.316-j*.16,4.986),.057,bone)
    joint('Wing'+str(d),(d*.72,.55,4.26),'Root')
    for j in range(11):
        a=j/10
        x=1.72+2.86*a
        z=.86+4.81*a*a
        feather((d*1.16,.71,4.18),(d*x,1.36,z),.331,lapis if j%2 else ink)
        feather((d*1.19,.52,4.14),(d*(x*.83),1.04,z*.76+.99),.226,gold if j%2 else red)
        jewel((d*(.782+x*.48),.809,2.51+.419*z),.084,.18,turquoise)
    joint('Arm'+str(d),(d*1.245,0,4.293),'Root')
    oval((d*1.52,0,4.29),(.649,.648,.63),gold)
    oval((d*1.65,-.221,4.354),(.608,.561,.486),red)
    for i in range(3):spike((d*(1.44+i*.24),-.183,4.51),(d*(1.74+i*.493),-.131,5.34-i*.192),.183,gold)
    tube([(d*1.46,0,4.18),(d*1.94,.04,3.18),(d*2.045,-.54,2.976),(d*2.146,-1.05,2.733)],
         [.439,.331,.488,.318],[ink,gold,lapis],8)
    oval((d*2.14,-1.03,2.75),(.414,.276,.304),gold)
    joint('Palm'+str(d),(d*2.14,-1.06,2.73),'Arm'+str(d))
    oval((d*2.13,-1.25,2.492),(.424,.301,.422),ink)
    jewel((d*2.13,-1.543,2.54),.168,.26,sun)
    for i in range(4):
        x=d*(1.834+i*.194)
        tube([(x,-1.283,2.36),(x,-1.482,2.041),(x,-1.759,1.978),(x,-1.943,2.228)],
             [.119,.108,.073,.003],[lapis,gold,bone],6)

def animate(pose,w,wave,pace,fall,hurt,ready,hit,bob):
    nova=rig.act.name=='Nova'
    pose('Root',7*pace-10*hurt-15*ready+hit*(31 if nova else 14)+75*fall,
         up=.13*wave+.46*ready-.44*hit-2.37*fall,forward=.45*hit)
    pose('Head',5*wave-22*ready+hit*(0 if nova else 12),0,11*wave)
    pose('Jaw',6+4*wave+21*ready+hit*(16 if nova else 39))
    pose('Dial',0,30*w/tau+45*ready+113*hit,0,up=-2*fall)
    for d in [-1,1]:
        pose('Wing'+str(d),0,d*(6*wave-27*ready+19*hit+47*fall),-d*(9*wave+21*hit))
        pose('Arm'+str(d),d*6*wave-ready*(134 if nova else 54)+hit*(13 if nova else -64),
             d*(22*ready-17*hit),d*(29*ready-hit*(8 if nova else 42)))
        pose('Palm'+str(d),-14*wave-21*ready+24*hit,d*31*hit)

rig.export(animate,[('Nova',48)])
