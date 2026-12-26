"""Veyl, the Debt Collector. Blender 5 -b --factory-startup -P tools/build_veyl.py"""
import sys
from pathlib import Path
from mathutils import Vector as V, Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fauna_rig as rig
from fauna_rig import joint, tube, oval, spike, jewel, sin, cos, tau, pi

ink,plum,wine,gold,ivory,soul=rig.setup('veyl',('39224f','991a46','e7a554','1de9b2'),'black_market',fill=.21)
silk=rig.mat('Taffeta','713362',.22,.43,.24)
glass=rig.mat('Malachite','075963',.38,.22,.38)

def trim(path,w,m=gold,n=5):
    tube(path,[w]*len(path),m,n)

def bezel(p,r,w,m=gold,n=16,squash=1.):
    x,y,z=p
    trim([(x+r*cos(tau*i/n),y,z+r*squash*sin(tau*i/n)) for i in range(n+1)],w,m,5)

def brooch(p,w,h,stone=soul):
    x,y,z=p
    jewel(p,w,h,gold)
    jewel((x,y-.45*w,z),w*.82,h*.83,ink)
    jewel((x,y-.69*w,z),w*.58,h*.67,stone)

def chain(a,b,n,drop):
    for i in range(n):
        t=i/(n-1)
        p=V(a).lerp(V(b),t)-V((0,.114,4*t*(1-t)*drop))
        bezel(p,.095,.028,gold,6,1.14 if i%2 else .54)

def vane(path,widths,colors,axis=(1,0,0),quill=gold):
    # Section widths taper on both sides of a raised spine.
    tube(path,[(w,min(.115,w*.42)) for w in widths],colors,6,axis)
    if quill is not None:
        tube([V(p)-V((0,min(.108,w*.45),0)) for p,w in zip(path,widths)],
             [.029 if i<len(path)-1 else .002 for i in range(len(path))],quill,4)

joint('Root',(0,0,2.77))
# The lining shows through the cutaway at the front of the frock coat.
tube([(0,0,.5),(0,0,1.44),(0,0,2.43),(0,0,3.04)],
     [(.034,.033),(.86,.61),(1.,.72),(.91,.67)],[ink,ink,plum],12)
joint('Fob',(0,-.685,2.671),'Root')
for s in (-1,1):
    x=s*.48
    vane([(s*.18,-.611,2.778),(x,-.723,2.199),(x*1.14,-.781,1.411),
          (x*1.61,-.844,.654)],[.213,.375,.327,.005],[wine,plum,wine])
    trim([(s*.09,-.745,2.41),(s*.325,-.866,1.668),(s*.58,-.881,1.283)],.032)
vane([(0,-.747,2.646),(0,-.811,2.024),(0,-.84,1.272),(0,-.875,.246)],
     [.187,.413,.321,.004],[ink,glass,plum],quill=None)
brooch((0,-.992,1.509),.239,.391)
spike((0,-1.,1.16),(0,-1.,.446),.042,gold)
for side in [-1,1]:
    joint('Train'+str(side),(side*.7,.19,2.93),'Root')
    for i in range(9):
        a=(i+.5)*pi/9
        x,y=side*sin(a),-cos(a)
        h=.27+1.48*max(0.,-y)**3+.38*(i%2)
        def pleat(r,z,trail):
            return (x*r,y*r*.72+trail,z)
        path=[pleat(.87,3.04,.04),pleat(1.16,2.31,.13),pleat(1.56,h+.53,.39),
              pleat(1.73,h+.4,.49),pleat(1.89,h,.7)]
        tube(path,[(.18,.13),(.278,.155),(.355,.179),(.28,.155),.007],
             [plum,silk if i%2 else wine,gold if i%2 else ink,plum],6,(cos(a),side*sin(a),0))
        if i%2:
            jewel(pleat(1.68,h+.68,.37),.081,.19,gold)
    # Rear streamers leave a split silhouette when he glides.
    for i in range(3):
        x=side*(.4+i*.51)
        vane([(side*.41,.71,2.94),(x,1.36,2.31),(x*1.35,1.86,1.11+i*.32),
              (x*1.63,2.27,.14+i*.39)],[.18,.47,.29,.005],[wine,plum,wine],quill=None)
tube([(0,0,2.66),(0,0,2.97),(0,0,3.15)],[(1.05,.81),(1.05,.82),(.92,.74)],[ink,gold],14)
for s in (-1,1):
    chain((s*.22,-.76,2.92),(s*1.03,-.39,3.),6,.33)
# A brass pocket watch held by the belt.
oval((0,-.84,2.81),(.416,.136,.42),ink,12)
bezel((0,-.97,2.81),.386,.053)
for i in range(12):
    a=tau*i/12
    trim([(.302*cos(a),-1.,2.81+.302*sin(a)),(.243*cos(a),-1.,2.81+.243*sin(a))],.018)
joint('Watch',(0,-1.,2.81),'Root')
jewel((0,-1.02,2.81),.064,.083,soul)
spike((0,-1.03,2.75),(0,-1.03,3.1),.039,ivory)

joint('Chest',(0,0,3.01),'Root')
tube([(0,0,2.95),(0,0,3.53),(0,0,4.52),(0,0,4.96),(0,0,5.25)],
     [(.92,.72),(1.12,.84),(1.58,.99),(1.5,.84),(.63,.59)],[wine,wine,plum,ink],14)
for s in (-1,1):
    for i in range(5):
        oval((s*(.12+i*.029),-.75-i*.052,3.23+.259*i),(.069,.075,.071),gold,5)
    # Raised notched lapels, with tails of raven feathers framing the back.
    tube([(s*.215,-.826,3.08),(s*.748,-.913,4.077),(s*1.44,-.63,4.956),
          (s*1.763,-.19,5.43),(s*1.857,.548,6.072)],
         [.012,(.294,.169),(.512,.235),(.366,.171),.004],[gold,plum,wine,gold],6)
    trim([(s*.26,-.86,3.22),(s*.66,-1.06,4.087),(s*1.28,-.85,4.97),
          (s*1.55,-.4,5.43),(s*1.857,.548,6.072)],.049)
    chain((s*.236,-.923,4.58),(s*1.39,-.815,4.86),8,.434)
    joint('Mantle'+str(s),(s*1.16,.5,4.9),'Chest')
    for i in range(6):
        x=s*(.47+i*.438)
        vane([(s*1.12,.352,4.983),(x*.827,.869,4.261+i*.081),
              (x,1.287,2.7+.3*i),(x*1.11,1.596,1.35+i*.492)],
             [.23,.521,.384,.003],[plum,ink,plum if i%2 else silk],quill=None)
        tube([(x*.89,1.173,3.519+i*.19),(x,1.405,2.7+.3*i),
              (x*1.09,1.56,1.62+i*.476)],[.014,.055,.003],[gold,glass],4)
        jewel((x,1.417,2.7+.3*i),.069,.14,gold)
    for i in range(3):
        x=s*(.41+i*.548)
        vane([(s*.85,.52,5.1),(x,1.09,4.65),(x*1.436,1.372,3.31+i*.358)],
             [.18,.52,.008],[wine,plum],quill=None)
joint('Cravat',(0,-.86,5.016),'Chest')
for s in (-1,1):
    for i in range(3):
        x=.672-.13*i
        vane([(s*.26,-.86,5.-i*.24),(s*x*.59,-1.043,4.69-i*.28),(s*x,-1.19,4.42-i*.29)],
             [.09,.29,.007],[ivory,ivory],quill=None)
brooch((0,-1.124,4.629),.344,.496)
# Crossed keys and seal on the back of the mantle.
joint('Seal',(0,1.183,4.15),'Chest')
for s in (-1,1):
    bezel((s*.489,1.418,4.725),.226,.054)
    trim([(s*.36,1.418,4.603),(-s*.77,1.418,3.329)],.055)
    for delta in [0.,.16]:
        x=s*(-.726+delta)
        trim([(x,1.418,3.38+delta),(x-s*.19,1.418,3.543+delta)],.053)
bezel((0,1.45,4.167),.457,.093)
jewel((0,1.499,4.167),.291,.459,soul)

# Two winding drums sit proud of the mantle. The ring at the end of each
# drum is the actual anchor for the green weapon that unspools in game.
for s in (-1,1):
    x=s*1.52
    trim([(s*.35,1.43,4.14),(s*.9,1.68,3.83),(x,1.72,3.37)],.119,ink,8)
    trim([(s*.35,1.53,4.14),(s*.9,1.78,3.83),(x,1.82,3.37)],.044,gold)
    joint('Lock'+str(s),(x,1.89,3.32),'Seal')
    tube([(x,y,3.32) for y in (1.14,1.51,1.61,1.81,1.86)],
         [.28,.536,.571,.493,.344],[ink,gold,plum,ink],12)
    bezel((x,1.834,3.32),.429,.064)
    bezel((x,1.87,3.32),.308,.028,soul)
    jewel((x,1.9,3.32),.149,.261,soul)
    for i in range(8):
        a=i*pi/4
        jewel((x+.48*cos(a),1.838,3.32+.48*sin(a)),.067,.099,ivory)
    for i in range(6):
        bezel((x+s*.094*sin(i*.69),1.78,2.88-i*.124),.113,.033,gold,8,.59 if i%2 else 1.16)
    spike((x,1.78,2.262),(x,1.78,1.848),.124,gold)

# Ivory raven mask, outlined sockets, a loupe with a fine chain.
joint('Head',(0,0,5.032),'Chest')
oval((0,-.157,5.717),(.95,.894,.978),ink,12)
for s in (-1,1):
    x=s*.48
    oval((x,-.728,5.87),(.538,.376,.556),ivory,10)
    oval((x,-1.031,5.884),(.409,.216,.372),ink,10)
    oval((x,-1.205,5.865),(.239,.104,.177),glass)
    oval((x,-1.309,5.867),(.17,.067,.117),soul)
    jewel((x,-1.369,5.868),.037,.122,ink)
    tube([(s*.115,-1.308,5.85),(s*.457,-1.387,6.029),(s*.77,-1.171,6.126),
          (s*1.208,-.595,6.297)],[.052,.124,.145,.004],ink,6)
    trim([(s*.109,-1.391,5.895),(s*.476,-1.481,6.096),(s*.799,-1.268,6.203),
          (s*1.19,-.634,6.294)],.046)
    vane([(s*.889,-.85,5.981),(s*.777,-1.03,5.557),(s*.522,-1.198,5.078)],
         [.144,.199,.009],[ivory,ivory])
    for i in range(3):
        vane([(s*.79,-.49,5.939-i*.142),(s*1.018,-.22,5.647-i*.191),
              (s*(1.498-i*.149),.26,5.452-i*.272)],
             [.1,.238,.003],[plum,ink],axis=(0,0,1),quill=None)
bezel((.48,-1.298,5.86),.343,.045,gold,16)
chain((.802,-1.157,5.85),(.993,-.371,5.99),6,.523)
# A swept blade for the beak with nostrils, studs and a gilt hook.
tube([(0,-.963,6.029),(0,-1.407,5.911),(0,-1.836,5.589),(0,-2.047,5.213),
      (0,-2.08,5.032),(0,-2.032,4.866)],
     [(.347,.344),(.324,.38),(.255,.294),(.15,.168),(.086,.09),.005],
     [ivory,ivory,ivory,gold,gold],8)
trim([(0,-1.143,6.279),(0,-1.572,6.226),(0,-2.022,5.797),(0,-2.182,5.278),(0,-2.14,5.08)],.042)
for s in (-1,1):
    tube([(s*.277,-1.464,6.036),(s*.245,-1.691,5.809),(s*.195,-1.906,5.565)],
         [.029,.067,.01],ink,6)
    for i in range(3):
        jewel((s*(.302-i*.039),-1.583-i*.128,5.737-i*.145),.032,.044,gold)
# A curled brim and a battered, flared crown with a cut velvet hatband.
def brim(r,h,m):
    points=[]
    for i in range(25):
        a=tau*i/24
        points.append((r*cos(a),r*.858*sin(a),h+.168*cos(a*2.)-.129*cos(a)))
    trim(points,.041,m)
for i in range(24):
    a=tau*i/24
    b=tau*(i+1)/24
    def corner(r,t):
        return rig.vert((r*cos(t),r*.858*sin(t),6.575+.168*cos(2*t)-.129*cos(t)))
    rig.face([corner(.73,a),corner(1.812,a),corner(1.812,b),corner(.73,b)],ink)
brim(1.812,6.575,gold)
brim(1.628,6.563,wine)
def crown():
    # Offset the rings without tilting the cap into its inlaid clock face.
    prev=[]
    for x,y,z,r,c in [(0,0,6.274,.96,ink),(0,0,6.645,1.05,ink),(-.052,0,6.745,1.085,gold),
                      (-.129,.052,7.045,1.069,wine),(-.175,.113,7.241,1.02,wine),
                      (-.294,.158,7.95,1.245,plum),(-.312,.162,8.043,1.267,gold),
                      (-.316,.16,8.064,1.196,ink)]:
        row=[rig.vert((x+r*cos(a*pi/8),y+r*.92*sin(a*pi/8),z)) for a in range(16)]
        if prev:
            for i in range(16):
                rig.face([prev[i-1],prev[i],row[i],row[i-1]],c)
        else:
            rig.face(row[::-1],ink)
        prev=row
    rig.face(prev,ink)
crown()
for r in [.857,1.042]:
    trim([(-.316+r*cos(i*tau/20),.16+r*.92*sin(i*tau/20),8.097) for i in range(21)],.024,gold)
for i in range(12):
    a=i*pi/6
    trim([(-.316+r*cos(a),.16+r*.92*sin(a),8.097) for r in (.711,.962)],.028,gold)
for s in (-1,1):
    trim([(-.316+k*.352,.16+.49*s,8.092) for k in (-1,1)],.045)
    trim([(-.316+.352*k,.16+s*.49*k,8.092) for k in (-1,1)],.044)
jewel((-.32,.16,8.132),.163,.095,soul)
brooch((-.109,-1.011,6.908),.284,.387)
joint('Plume',(.957,-.305,6.935),'Head')
for i in range(3):
    x=1.111+i*.349
    vane([(.798,-.567,6.853),(x,-.296,7.438-i*.17),
          (x+.207,-.232,8.078-i*.337),(x+.648,.012,8.475-i*.386)],
         [.08,.213,.222,.004],[plum,wine if i!=1 else glass,silk if i!=1 else soul],
         axis=(1,0,-.48))

# Upper hands weigh the two souls. The lower arms fire and reel in the chains.
for s in (-1,1):
    side=str(s)
    joint('Arm'+side,(s*1.382,.023,4.728),'Chest')
    tube([(s*1.526,.018,4.79),(s*1.965,.11,4.314),(s*2.451,.037,3.546)],
         [.591,.554,.368],[plum,wine],9)
    oval((s*1.835,.06,4.758),(.906,.879,.685),gold,10)
    oval((s*1.836,.068,4.89),(.931,.894,.643),plum,10)
    oval((s*1.84,.069,5.074),(.804,.781,.549),wine,10)
    brooch((s*1.877,-.814,4.909),.211,.305)
    for i in range(7):
        a=i*pi/8
        x,y=s*(1.835+.817*sin(a)),-.807*cos(a)
        jewel((x,y,4.528),.111,.222,gold)
    joint('Elbow'+side,(s*2.416,.041,3.59),'Arm'+side)
    tube([(s*2.449,.102,3.58),(s*2.7,-.471,3.646),(s*2.894,-1.013,3.96),
          (s*2.915,-1.087,4.008),(s*2.973,-1.34,4.137)],
         [.376,.534,.633,.642,.492],[wine,plum,gold,ivory],10)
    for i in [-1,0,1]:
        spike((s*(2.717+i*.337),-.873,3.689),(s*(2.23+i*.45),-.271,3.399),.118,gold)
    x=s*2.999
    joint('Hand'+side,(x,-1.236,4.158),'Elbow'+side)
    oval((x,-1.488,4.327),(.464,.453,.321),ink)
    for i in range(4):
        k=(i-1.5)*.212
        tube([(x+k,-1.585,4.29),(x+k*1.36,-1.994,4.43),
              (x+k*1.51,-2.066,4.757),(x+k*1.49,-1.953,4.922)],
             [.114,.119,.078,.003],[ivory,ink,gold],6)
    tube([(x-s*.31,-1.43,4.257),(x-s*.564,-1.495,4.57),(x-s*.525,-1.507,4.849)],
         [.154,.112,.003],[ivory,gold],6)
    joint('Scale'+side,(x,-1.624,5.046),'Hand'+side)
    y=-1.624
    tube([(x,y,4.882),(x,y,5.048),(x,y,5.168),(x,y,5.231),(x,y,5.262)],
         [.069,.551,.813,.822,.674],[gold,glass,gold,ink],12)
    for k in (-1,1):
        p=(x+k*.724,y,5.211)
        vane([p,(x+k*.711,y,5.536),(x+k*.407,y,5.993),(x,y,6.263)],
             [.048,.086,.073,.023],[gold,ink,gold])
        jewel((x+k*.697,y-.041,5.537),.078,.124,soul)
    bezel((x,y,6.34),.141,.036)
    joint('Wisp'+side,(x,y,5.66),'Scale'+side)
    tube([(x,y,5.308),(x-s*.159,y,5.458),(x,y,5.692),(x+s*.041,y,5.883),
          (x-s*.134,y,6.119)],[.005,.146,.271,.148,.004],[soul,glass,soul,soul],7)
    for k in (-1,1):
        jewel((x+k*.103,y-.224,5.694),.043,.088,soul)
    # Smaller brass forearms with a spool at the wrist.
    joint('Claw'+side,(s*.968,.075,3.697),'Chest')
    tube([(s*.924,.011,3.729),(s*1.305,-.013,3.427),(s*1.775,-.523,2.875)],
         [.376,.325,.267],[ink,plum],8)
    oval((s*1.759,-.531,2.846),(.321,.301,.311),gold)
    joint('Reel'+side,(s*1.743,-.529,2.864),'Claw'+side)
    tube([(s*1.781,-.53,2.859),(s*1.808,-.912,2.788),(s*1.707,-1.36,2.699),
          (s*1.701,-1.448,2.694),(s*1.699,-1.565,2.678)],
         [.255,.271,.416,.421,.329],[gold,ink,gold,glass],8)
    joint('Hook'+side,(s*1.673,-1.782,2.674),'Reel'+side)
    oval((s*1.679,-1.75,2.678),(.446,.368,.414),ink)
    bezel((s*1.675,-2.079,2.694),.206,.056,gold,10)
    jewel((s*1.676,-2.141,2.693),.126,.223,soul)
    for i in range(4):
        k=i*pi*.5+.62
        a,b=cos(k),sin(k)
        def finger(r,y):
            return (s*(1.676+a*r),y,2.693+b*r)
        tube([finger(.286,-1.797),finger(.515,-2.069),finger(.487,-2.369),
              finger(.228,-2.583)],[.153,.125,.095,.005],[ink,gold,ivory],6)
    joint('Port'+side,(s*1.676,-2.18,2.693),'Hook'+side)

# An individual pose curve for the body, sleeves and delayed cloth and wrists.
def ease(a,b,v):
    t=min(1.,max(0.,(v-a)/(b-a)))
    return t*t*(3.-2.*t)

# Positions are authored in chest space. Rotate each segment into place,
# preserving its length. Carry roll through the bend at the back of the coat.
bone_space=Quaternion((1,0,0),pi/2)
def align(name,q):
    b=rig.rig.pose.bones[name]
    # The other clips use XYZ too. Keep consecutive keys on the same
    # Euler branch when the wrist rolls through the back-facing pose.
    rot=bone_space.inverted() @ q @ bone_space
    b.rotation_mode='XYZ'
    b.rotation_euler=rot.to_euler('XYZ',b.rotation_euler)
    b.keyframe_insert('rotation_euler',frame=rig.frame)

def lash(side,s,p):
    # Shoulder-to-elbow and elbow-to-palm vectors. The staggered heights
    # keep the hands apart as they pass across the breastplate.
    upper=V((s*.775,-.604,-.833))
    lower=V((-s*.07,-1.253,-.19))
    elbow=upper.copy()
    wrist=lower.copy()
    for a,b,arm,fore in [
        (0.,.16,(1.24,.08,-.32),(.97,.56,-.52)),
        (.14,.32,(.99,.53,-.69),(-.29,1.13,.14)),
        (.375,.555,(1.11,.57,-.16),(.92,.97,.31)),
        (.52,.75,(1.21,-.19,.33),(1.,-.66,.49)),
        (.735,.91,(.64,-.99,.08),(-.29,-1.22,.08)),
        (.87,1.072,(-.63,-1.01,-.21+.32*s),(-1.18,-.43,-.41+.34*s)),
        (1.115,1.31,(.17,-.87,-.91),(-.05,-1.21,-.46)),
        (1.26,1.425,(.775,-.604,-.833),(-.07,-1.253,-.19))]:
        weight=ease(a,b,p)
        elbow=elbow.lerp(V((s*arm[0],arm[1],arm[2])),weight)
        wrist=wrist.lerp(V((s*fore[0],fore[1],fore[2])),weight)
    qa=upper.rotation_difference(elbow)
    qb=wrist.to_track_quat('-Y','Z') @ lower.to_track_quat('-Y','Z').inverted()
    align('Claw'+side,qa)
    align('Reel'+side,qa.inverted() @ qb)
    align('Hook'+side,Quaternion((0,1,0),s*.61*sin(p*pi*2.)))

def animate(pose,w,wave,pace,fall,hurt,_ready,_hit,_bob):
    action=rig.act.name
    nova=action=='Nova'
    frame=rig.frame if action in ('Attack','Nova') else 0
    peak=60 if nova else 46
    p=frame/peak
    def drag(lag):
        lift=ease(.03+lag,.578+lag,p)*(1-ease(.653+lag,.983+lag,p))
        whip=ease(.693+lag,.984+lag,p)*(1-ease(peak+1+lag*peak,peak+20,frame))
        return lift,whip
    draw,snap=drag(0)
    late,follow=drag(.105)
    if action=='Death':
        fall=ease(.155,.931,rig.t)
        hurt=ease(0.,.132,rig.t)*(1.-ease(.153,.56,rig.t))
    if action=='Hit':
        hurt=ease(0.,.211,rig.t)*(1.-ease(.211,1.,rig.t))
    lift=sin(w+.65)
    sweep=sin(w-.72)
    sway=sin(w-1.61)
    twist=3*wave+(-11*draw+8*snap if not nova else 0.)
    pose('Root',3*pace-5*hurt-5*draw+7*snap+33*fall,2*sweep,twist*.42+21*fall,
         up=.158*wave+.105*pace*sin(2*w)+(1.13 if nova else .542)*draw-.27*snap-2.95*fall,
         forward=.79*snap-.294*draw)
    pose('Watch',0,360*rig.t+360*ease(.124,.991,p))
    pose('Fob',-4+3*sway+6*pace-11*late+14*follow,6*wave)
    pose('Chest',2*pace+1.6*lift-11*hurt-9*draw+(18 if nova else 8)*snap+32*fall,1.3*wave,twist)
    pose('Seal',1.78*sway,4*sweep)
    pose('Cravat',-4+3*sway+8*pace-13*late+15*follow,6*lift,3*sweep)
    pose('Head',1.7*lift-4*pace-9*draw+(6 if nova else 11)*snap-14*hurt+27*fall,
         4*wave+5*late,-twist+4*sweep)
    pose('Plume',6*sweep+13*pace+19*follow-9*late,7*sway,-8*lift)
    for s in (-1,1):
        side=str(s)
        pose('Lock'+side,0,s*185*draw,0)
        a,b=drag(s*.048)
        ripple=sin(w+s*.77)
        pose('Train'+side,3*sweep+8*pace+13*follow-11*late-32*fall,
             -s*(4+5*ripple+11*late),8*wave)
        pose('Mantle'+side,4*sway+9*pace+32*follow-12*late,
             -s*(4+6*lift+16*late+25*fall),6*sweep)
        # Scale pans hang level, one sinks as the other rises. On Tithe
        # both lift to the brim before the arms drive them into the ground.
        arm=6*s*wave+4*pace-7*hurt-(57 if nova else 37+s*7)*a+(48 if nova else -12)*b+27*fall
        elbow=4*sweep-(24 if nova else 14)*draw+(23 if nova else 2)*snap
        pose('Arm'+side,arm,-s*(4+4*ripple+24*a),s*(5*wave+14*b))
        pose('Elbow'+side,elbow,4*sway,-s*(3+7*late))
        pose('Hand'+side,-.58*(arm+elbow)+6*sway,s*9*late)
        pose('Scale'+side,-.42*(arm+elbow)-5*lift-22*b,
             s*(3*wave-6*late+9*follow),-s*13*sway,up=.121*ripple+.236*draw-.103*snap)
        pose('Wisp'+side,5*lift,9*sweep,s*12*ripple,up=.069*lift+.161*late)
        if action=='Attack':
            lash(side,s,p)
            pose('Port'+side)
            continue
        pose('Claw'+side,7*ripple+(17 if nova else 32)*a-(26 if nova else 63)*b,
             s*(4+15*a-8*b),s*(23*a-24*b))
        pose('Reel'+side,-7*sway-29*late+(44 if not nova else 24)*follow,s*7*lift)
        pose('Hook'+side,7*lift-9*draw+16*snap,s*(11*wave+21*late-45*follow))
        pose('Port'+side)

rig.export(animate,[('Nova',80)],clip_lengths={'Idle':120,'Walk':56,'Run':36,'Attack':66,'Hit':16,'Death':72})
print('Veyl',len(rig.joints),'joints',len(rig.verts),'vertices',len(rig.rig.children[0].data.loop_triangles),'triangles')
