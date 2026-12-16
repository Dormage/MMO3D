"""blender -b --factory-startup -P tools/build_veyl.py"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fauna_rig as rig
from fauna_rig import joint, tube, eye, jewel, oval, spike, feather, sin, cos, tau, pi
ink,velvet,wine,brass,bone,ghost=rig.setup('veyl',('351b47','921541','eea954','19ffc4'),'black_market',fill=.23)
silk=rig.mat('Hem','69306f',glow=.18)
def chain(a,b,n,drop=0):
    for i in range(n):
        t=i/(n-1)
        x,y,z=[u*(1-t)+v*t for u,v in zip(a,b)]
        z-=4*t*(1-t)*drop
        w=.104 if i%2 else .042
        tube([(x+w*cos(j*pi/4),y,z+.15*sin(j*pi/4)) for j in range(9)],[.034]*9,brass,4)

joint('Root',(0,0,3))
# Tattered frock coat and striped waistcoat
for i in range(24):
    a=tau*i/24
    h=.25+.42*(i%2)+1.4*max(0,-sin(a))**4
    tube([(.87*cos(a),.62*sin(a),3.7),(1.14*cos(a),.83*sin(a),2.52),
          (1.59*cos(a),1.37*sin(a)+.32,h+.51),(1.85*cos(a),1.58*sin(a)+.47,h)],
         [.22,.29,.26,.01],[velvet,wine if i%3==0 else silk,ink],6)
tube([(0,0,1.3),(0,0,3),(0,0,4.75),(0,0,5.08)],
     [(.49,.51),(.98,.77),(1.77,.97),(.73,.59)],[ink,wine,velvet],14)
for i in range(6):
    oval((0,-.8-.033*i,3.05+.28*i),(.093,.1,.093),brass)
for d in (-1,1):
    tube([(d*.21,-.85,3.13),(d*.86,-.87,4.45),(d*1.48,-.42,5.09),(d*1.95,.36,5.99)],
         [.035,.38,.55,.005],[brass,velvet,wine],6)
    chain((d*.04,-1,4.73),(d*1.57,-.8,4.94),11,.56)
    chain((0,-.82,3.18),(d*1.02,-.58,3.41),9,.57)
    for i in range(6):
        feather((d*1.44,.38,4.98),(d*(1.71+i*.29),1.09,1.09+i*.46),.42,velvet if i%2 else wine)
jewel((0,-1.13,4.68),.38,.54,brass)
jewel((0,-1.29,4.68),.29,.43,ghost)
# White raven mask with brass stitching and a crooked stovepipe
joint('Head',(0,0,5),'Root')
oval((0,-.23,5.74),(.89,.82,.95),ink,12)
for d in (-1,1):
    oval((d*.43,-.77,5.8),(.485,.35,.517),bone)
    oval((d*.43,-1.037,5.81),(.35,.22,.295),ink)
    eye((d*.43,-1.24,5.8),.152)
    spike((d*.06,-1.28,5.88),(d*1.24,-.81,6.27),.168,brass)
    spike((d*.65,-.83,5.69),(d*.62,-1.22,5.09),.22,bone)
tube([(0,-.96,5.91),(0,-1.46,5.63),(0,-1.88,5.22),(0,-1.99,4.8)],
     [.32,.29,.17,.008],[bone,bone,brass],7)
oval((0,0,6.32),(1.71,1.39,.17),brass,16)
oval((0,0,6.38),(1.76,1.44,.162),ink,16)
tube([(0,0,6.32),(0,0,6.8),(-.17,.08,7.53),(-.23,.08,7.7)],[.99,.93,1.14,1.17],[wine,velvet,brass],14)
jewel((0,-1,6.73),.22,.33,ghost)
for i in range(3):
    feather((.76,0,6.51),(1.37+i*.48,.18,8.48-i*.43),.23,wine if i!=1 else ghost)
for d in (-1,1):
    joint('Arm'+str(d),(d*1.35,0,4.68),'Root')
    oval((d*1.74,0,4.74),(.81,.8,.67),brass)
    oval((d*1.79,0,4.85),(.83,.82,.62),velvet)
    for i in range(5):
        jewel((d*(1.29+i*.239),-.78,4.61),.106,.215,brass)
    tube([(d*1.68,0,4.69),(d*2.39,0,3.55),(d*2.68,-.94,3.96),(d*2.81,-1.39,4.26)],
         [.53,.36,.61,.65],[velvet,wine,brass],9)
    oval((d*2.83,-1.52,4.36),(.44,.48,.42),ink)
    for i in range(4):
        x=d*(2.5+.2*i)
        tube([(x,-1.72,4.36),(x,-1.96,4.77),(x,-1.78,5.09),(x,-1.54,5.19)],
             [.121,.106,.08,.008],[bone,brass,bone],6)
    # Floating soul scales
    joint('Scale'+str(d),(d*2.91,-1.55,5.67),'Arm'+str(d))
    x=d*2.91
    jewel((x,-1.58,5.73),.32,.56,ghost)
    for k in (-1,1):
        chain((x,-1.58,5.86),(x+k*.74,-1.58,5.22),6)
    oval((x,-1.58,5.17),(.87,.75,.115),brass,12)
    oval((x,-1.58,5.26),(.69,.58,.082),ghost,12)
    # Second pair of grasping arms
    joint('Claw'+str(d),(d*.91,.15,3.78),'Root')
    tube([(d*.91,.15,3.78),(d*1.78,-.46,2.88),(d*1.49,-1.63,2.57)],
         [.32,.232,.36],[ink,brass],7)
    for i in range(4):
        x=d*(1.21+.171*i)
        tube([(x,-1.6,2.58),(x,-1.94,2.24),(x,-2.36,2.14),(x,-2.61,2.47)],
             [.112,.092,.068,.001],[ink,brass,ghost],5)

def animate(pose,w,wave,pace,fall,hurt,ready,hit,bob):
    toll=rig.act.name=='Nova'
    pose('Root',6*pace-11*hurt-12*ready+hit*(26 if toll else 10)+74*fall,
         up=.135*wave+.34*ready-.31*hit-2.7*fall,forward=.45*hit)
    pose('Head',5*wave-17*ready+19*hit,7*wave,12*wave)
    for d in (-1,1):
        pose('Arm'+str(d),6*d*wave-ready*(48 if toll else 18)+hit*(49 if toll else -22),d*13*ready,d*24*hit)
        pose('Scale'+str(d),3*wave,0,d*w*180/pi,up=.18*d*wave+.48*ready)
        pose('Claw'+str(d),d*7*wave+34*ready-57*hit,d*23*ready,d*(32*ready-24*hit))
rig.export(animate,[('Nova',48)])
