from math import sin,cos,pi,tau
import numpy as np
from .rig import ease,rush,bump,fall,step,strike
from .gait import wave,bend

# The five bandits share one build: hips, knees, shoulders, elbows, a cape.
class Bandit:
    def __init__(b,m): b.m=m; b.feet={d:np.array([d*.17,.09,.08]) for d in (1,-1)}; b.lean=0
    def body(b,pitch=0,yaw=0,roll=0,y=0,z=0,x=0,chest=0,twist=0,tilt=0):
        m=b.m; m.move('Root',x,y,z); m.turn('Root',pitch,yaw,roll); m.turn('Chest',chest,twist,tilt); b.lean=pitch+chest
        m.turn('Head',-.6*b.lean,-.7*(yaw+twist),-.5*(roll+tilt))
    def arm(b,d,pitch=0,yaw=0,roll=0,elbow=0,eyaw=0): b.m.turn(f'Arm{d}',pitch,d*yaw,d*roll); b.m.turn(f'Grip{d}',elbow,d*eyaw); b.angle={**getattr(b,'angle',{}),d:b.lean+pitch+elbow}
    def aim(b,d,k,to,yaw=0,roll=0):
        """Point the weapon: 0 is upright, 90 forward, -90 over the shoulder. k blends it in."""
        b.m.turn(f'Weapon{d}',k*(to-b.angle[d]),d*yaw*k,d*roll*k)
    def stand(b,l=0,r=0,wide=0,lift=0,liftr=0):
        """Planted feet, moved forward by l and r."""
        for d,z,up in ((1,l,lift),(-1,r,liftr)): b.m.leg(f'Leg{d}',f'Boot{d}',b.feet[d],x=d*wide,y=up,z=z)
    def legs(b,l=(0,0),r=(0,0),wide=0):
        for d,(hip,knee) in ((1,l),(-1,r)): b.m.turn(f'Leg{d}',hip,0,d*wide); b.m.turn(f'Boot{d}',knee)
    def cape(b,a,k=1.,lift=0): b.m.turn('Cape',pitch=lift+5*k+5*k*sin(a),roll=4*k*sin(a*.6))
    def walk(b,t,k=1.,heavy=1.,arms=22,crouch=0,run=False):
        a=tau*t; dt,du=(.62,.42) if run else (1.0,.6); far=b.m.stride(dt,du,2.8 if run else 1.1)*(.8 if run else 1)
        for d,ph in ((1,.5),(-1,0)):
            f,up=step(t+ph,du); b.m.leg(f'Leg{d}',f'Boot{d}',b.feet[d],z=far*f-.03,y=(.34 if run else .15)*up*(1.3 if f<0 else .8))
        b.body(pitch=(15 if run else 5),yaw=7*sin(a),roll=2.6*heavy*sin(a),y=-.05-crouch-(.05 if run else 0)+(.045*heavy if not run else .07)*cos(2*a+.3),chest=3+crouch*50,twist=-13*sin(a)*(1.3 if run else 1),tilt=-2*heavy*sin(a))
        for d in (1,-1):
            w=sin(a+(0 if d>0 else pi)); b.arm(d,pitch=arms*w,roll=5,elbow=(-75 if run else -16)-10*w)
        b.cape(2*a,1.6*(2 if run else 1),16 if run else 0)

def hands(m,*parts):
    """Weapon joints: (side, pivot)."""
    for d,pivot in parts: m.weapon(f'Weapon{d}',f'Grip{d}',pivot,lambda mats,n,lo,hi:n!=112 and not (n==300 and mats=={'Oiled hide'}))

def road_breaker(m):
    hands(m,(1,(.51,.92,.315))); b=Bandit(m)
    def slam(m,p,s):
        # Heaves the maul over his head with both hands and brings it straight down.
        k=ease(0,.5,p)*(1-rush(.68,1,p,4)); go=rush(.68,1,p,4); rest=ease(.35,.95,s); on=go*(1-rest); h=ease(0,.35,p)*(1-rest)
        b.body(pitch=-7*k+17*on,chest=-17*k+30*on,yaw=-8*k,y=.02*k-.2*on,z=-.1*k+.2*on); b.stand(.34*on+.05*k,-.2*k-.16*on,wide=.07*h)
        b.arm(1,-158*k-48*on,-16*h,4*h,-46*k-8*on); b.aim(1,h,-60*k+104*on+0); b.arm(-1,-150*k-44*on,-30*h,-8*h,-58*k-16*on); b.cape(p*12+s*10,1+2*on,20*k)
    def whirl(m,p,s):
        # Two full turns with the maul at arm's length, then the same slam.
        wind=ease(0,.2,p); spin=720*(.35*ease(.12,.74,p)+.65*rush(.12,.74,p,1.4)); out=ease(.1,.24,p)*(1-ease(.70,.8,p)); up=ease(.72,.84,p)*(1-rush(.88,1,p,3)); on=rush(.88,1,p,3)*(1-ease(.4,.95,s)); h=wind*(1-ease(.4,.95,s))
        b.body(yaw=-40*wind*(1-ease(.1,.3,p))+spin,pitch=5*out-6*up+17*on,roll=-6*out,chest=-16*up+32*on,y=-.1*out+.16*up-.22*on,z=.2*on)
        if out>.02: a=spin/57.3; b.legs((-12+16*sin(a*2),18),(6-16*sin(a*2),18),wide=14*out); m.ground(0,ease(.05,.2,out))
        else: b.stand(.34*on,-.18*on,wide=.07*h,lift=.1*up,liftr=.1*up)
        b.arm(1,-86*out-156*up-48*on,-10*out-16*(up+on),14*out,-4*out-46*up-8*on); b.aim(1,h,92*out-60*up+104*on)
        b.arm(-1,-78*out-150*up-44*on,-34*h,-6*h,-10*out-58*up-16*on); b.cape(p*20,1.5,44*out)
    def die(m,t):
        # The maul slips first; then his knees go and he falls on his face.
        a=ease(0,.18,t); k=1-fall(.18,.36,t,.05); f=1-fall(.44,.68,t,.05)
        b.body(pitch=-7*a*(1-k)+12*k*(1-f)+86*f,roll=5*f,chest=-10*a*(1-k)+16*k*(1-f)-3*f,twist=7*f); b.legs((-14*a*(1-f),14*a+82*k*(1-f)+9*f),(6*a*(1-f),12*a+88*k*(1-f)+4*f),6)
        b.arm(1,8*k-24*f*0,0,12+34*f,-20*a*(1-f)); b.arm(-1,-34*a*(1-k)-70*f,8,16+20*f,-54*a*(1-f)-10*f)
        d=ease(.12,.34,t); m.turn('Weapon1',pitch=92*d*(1-f)+4*f,roll=22*d); m.move('Weapon1',x=.18*d); b.cape(0,0,-4*f); m.ground(0)
    return dict(Attack=(1.4,strike(slam),0),Charge=(1.8,strike(whirl),0),Walk=(1.,lambda m,t:b.walk(t,heavy=1.8,arms=13),1),Run=(.62,lambda m,t:b.walk(t,heavy=1.6,arms=24,run=True),1),Death=(1.8,die,0))

def road_bowyer(m):
    b=Bandit(m); hand=np.array([.065,1.35,.41])
    def draw(m,k,x=0,y=0,z=0): # Right hand on the string.
        m.leg('Arm-1','Grip-1',hand,x=-.10*k+x,y=.03*k+y,z=-.40*k+z,pole=(-1,-.1,-.2),held=True)
    def shoot(m,p,s):
        k=ease(.1,.56,p); loose=ease(.735,.75,p); rest=ease(.3,.95,s); d=k*(1-loose); h=k*(1-rest); rec=bump(.74,1,p)+0*s
        b.body(yaw=-34*h,twist=-16*h,chest=-3*h-4*rec,pitch=2*h,y=-.07*h,z=-.05*d); m.turn('Head',yaw=14*h); b.stand(.24*h,-.2*h,wide=.03*h)
        m.turn('Arm1',yaw=40*h,pitch=-3*h-5*rec); m.turn('Grip1',pitch=7*rec)
        m.move('String',z=-.40*d,x=-.02*d); draw(m,k*(1-rest)*(1+.12*loose),x=-.12*loose*h,y=.05*loose*h); b.cape(p*9,1,8*loose*(1-rest))
    def hawk(m,p,s):
        # Drops to one knee, draws until the bow shakes, and is thrown back by the shot.
        dn=ease(0,.28,p); k=ease(.2,.66,p); loose=ease(.735,.75,p); rest=ease(.4,.95,s); d=k*(1-loose); h=dn*(1-rest); rec=ease(.735,.8,p)*(1-ease(.05,.4,s)); sh=d*ease(.4,.66,p)
        b.body(yaw=-38*h,twist=-20*h,chest=-7*h-15*rec,pitch=1*h-7*rec,y=-.27*h,z=-.06*d-.16*rec,x=.006*sin(p*180)*sh); m.turn('Head',yaw=20*h,pitch=5*h); b.stand(.34*h,-.36*h,wide=.05*h)
        m.turn('Arm1',yaw=46*h,pitch=-8*h-26*rec); m.turn('Grip1',pitch=10*rec)
        m.move('String',z=-.46*d,x=-.02*d); draw(m,1.15*k*(1-rest),x=-.16*loose*h,y=.10*loose*h,z=-.06*loose*h); b.cape(p*14,1+2*rec,30*rec)
    def walk(m,t,run=False):
        b.walk(t,arms=0,run=run,heavy=.8); a=tau*t
        m.turn('Arm1',pitch=34+8*sin(a),yaw=8); m.turn('Arm-1',pitch=30-12*sin(a),yaw=14,roll=4); m.turn('Grip-1',pitch=(-0 if not run else -10)); m.move('String',y=0)
        m.D[m.name['Grip1']]=np.eye(3); m.turn('Grip1',pitch=4*sin(a))
    def die(m,t):
        # Struck from the front: two steps back and flat on his back, bow across him.
        a=bump(0,.36,t); f=1-fall(.24,.52,t,.05)
        b.body(pitch=-10*a*(1-f)-88*f,roll=4*f,chest=-8*a-4*f,twist=9*f,z=-.3*f); b.legs((-26*a-14*f,30*a+22*f),(12*a*(1-f)-4*f,22*a+6*f),5)
        m.turn('Arm1',pitch=-46*a+30*f,yaw=34*f,roll=30*a); m.turn('Grip1',pitch=20*f,yaw=-40*f); m.turn('Arm-1',pitch=-60*a+20*f,yaw=-60*f-30*a,roll=-20*f); m.turn('Grip-1',yaw=-40*f); b.cape(0,0,-8*f); m.ground(0)
    return dict(Attack=(1.4,strike(shoot),0),Charge=(1.7,strike(hawk),0),Walk=(1.,walk,1),Run=(.62,lambda m,t:walk(m,t,True),1),Death=(1.7,die,0))

def road_hexer(m):
    hands(m,(1,(.475,1.22,.26)),(-1,(-.475,1.38,.26))); b=Bandit(m)
    def cards(m,p,s):
        # Deals the hex: gathers it across his body, then throws it open-handed.
        k=ease(0,.5,p)*(1-rush(.56,.72,p)); go=rush(.56,.72,p); rest=ease(.35,.95,s); on=go*(1-rest); h=ease(0,.4,p)*(1-rest)
        b.body(yaw=26*k-24*on,twist=22*k-20*on,chest=5*k+9*on,pitch=-3*k+5*on,y=-.05*h,z=.08*on); b.stand(-.12*h,.22*h,wide=.04*h)
        b.arm(-1,-66*k-74*on,-54*k+18*on,-8*k+6*on,-64*k-4*on); m.move('Weapon-1',y=.10*k+.06*on+.04*sin(p*18)*h,z=.16*on); m.turn('Weapon-1',yaw=700*ease(0,1,p))
        b.arm(1,-20*h,14*h,12*h,-10*h); b.aim(1,h,-6*k+8*on); b.cape(p*10,1.4,14*on)
    def chains(m,p,s):
        # Staff high, orb circling it, then the butt comes down and the chains come up.
        up=ease(0,.36,p); d_=rush(.55,.7,p,3); pull=ease(.76,1,p); rest=ease(.42,.95,s); k=up*(1-d_); on=d_*(1-rest); h=up*(1-rest)
        b.body(chest=-13*k+13*on,pitch=-3*k+5*on,y=.03*k-.15*on,twist=-10*k); b.stand(.16*on,-.14*on,wide=.07*h,lift=0)
        b.arm(1,-150*k-52*on,-10*h,10*k,-14*k-30*on); b.aim(1,h,0); m.move('Weapon1',y=-.16*on)
        g=ease(.7,.78,p)*(1-rest)*(1-0*pull); b.arm(-1,-140*k*(1-0)-84*on+34*pull*on,26*k-8*on,20*k,-24*k-26*on-50*pull*on)
        q=p*22; m.move('Weapon-1',x=.24*cos(q)*k,y=.16*k+.08*on,z=.24*sin(q)*k); m.turn('Weapon-1',yaw=900*ease(0,1,p)); b.cape(p*16,1.3,30*k)
    def walk(m,t,run=False):
        b.walk(t,arms=9,heavy=.7,run=run); a=tau*t
        for q in ('Arm1','Grip1','Arm-1','Grip-1'): m.D.pop(m.name[q],None)
        w=sin(a) if not run else .5*sin(a); b.arm(1,-14-16*w,4,6,-6+6*w); b.aim(1,1,5+7*w); b.arm(-1,-16+8*w,0,6,-20); m.move('Weapon-1',y=.03+.03*sin(2*a))
    def die(m,t):
        # Clings to his staff as he sinks, then rolls off it onto his side.
        a=ease(0,.4,t); f=1-fall(.46,.7,t,.05)
        b.body(pitch=9*a*(1-f),roll=-80*f,yaw=20*f,chest=20*a,twist=14*f); b.legs((-30*a*(1-f)-24*f,86*a-20*f),(-4*a-10*f,84*a-40*f),4)
        b.arm(1,-112*a*(1-f)-40*f,-6*a,6,-10*a); b.arm(-1,-20*a-50*f,10,14*a,-30*a)
        m.turn('Weapon1',pitch=92*a*(1-f)*0+(112*a-20*a)*(1-f)+30*f,roll=-6*f); o=1-fall(.3,.56,t,.12); m.move('Weapon-1',x=-.1*o,z=.24*o,y=-.55*o*(1-f)); b.cape(0,0,10*a); m.ground(0)
    return dict(Attack=(1.4,strike(cards),0),Charge=(1.7,strike(chains),0),Walk=(1.,walk,1),Run=(.62,lambda m,t:walk(m,t,True),1),Death=(1.8,die,0))

def road_knife(m):
    hands(m,(1,(.295,.92,.315)),(-1,(-.295,.92,.315))); b=Bandit(m)
    def cut(m,p,s):
        # Coils low, then one blade down across and the other up across it.
        k=ease(0,.45,p)*(1-rush(.55,.8,p)); a=rush(.55,.8,p); c=rush(.72,1,p); rest=ease(.3,.9,s); h=ease(0,.35,p)*(1-rest); A,C=a*(1-rest),c*(1-rest)
        b.body(pitch=6*k+12*C,chest=12*k+7*C,yaw=-22*k+20*A-24*C,twist=-20*k+22*A-26*C,y=-.2*k-.13*A,z=-.16*k+.22*C); b.stand(-.12*k+.3*C,.14*k-.2*C,wide=.06*h)
        b.arm(-1,-126*k-54*A,34*k-46*A,20*k-6*A,-40*k-10*A); b.aim(-1,h,-30*k+100*A,roll=30*A); b.arm(1,28*k*(1-c)+22*A*(1-c)-88*C,20*k-40*C,14*k,-44*k-16*C); b.aim(1,h,60*k+40*A*(1-c)+72*C,roll=-26*C); b.cape(p*14,1.3,30*C)
    def back(m,p,s):
        # Drops a smoke, is gone, and stabs three times from behind. The effect moves him.
        dn=ease(0,.2,p)*(1-ease(.3,.38,p)); h=ease(.42,.5,p)*(1-ease(.35,.8,s)); out=ease(.42,.52,p)*(1-ease(.4,.5,s))
        def stab(c,w=.055): return bump(c-w*1.3,c+w,p) if c<1 else rush(.93,1,p)*(1-ease(.06,.25,s))
        x,y,z=stab(.67),stab(.81),stab(1.); both=z
        b.body(pitch=22*dn+9*out+8*both,chest=28*dn+10*out+13*both,yaw=16*x-16*y,twist=18*x-18*y,y=-.34*dn-.13*out,z=.10*(x+y)+.2*both); b.stand(.2*out,-.22*out,wide=.05*h+.04*dn)
        b.arm(-1,-40*dn-60*out-34*(x+both)+0,-10*out,6,-70*dn-62*out+58*(x+both)); b.arm(1,-30*dn-60*out-34*(y+both),-10*out,6,-60*dn-62*out+58*(y+both))
        for d in (1,-1): b.aim(d,max(h,out)*1.,96)
        b.cape(p*20,1.3,26*out)
    def walk(m,t,run=False):
        b.walk(t,arms=15,crouch=.07,heavy=.6,run=run); a=tau*t
        for d in (1,-1): m.turn(f'Weapon{d}',pitch=(150 if run else 24),yaw=0)
    def die(m,t):
        # Spun round by the blow, he drops to a knee and rolls onto his back.
        a=ease(0,.3,t); k=1-fall(.14,.36,t,.05); f=1-fall(.42,.66,t,.05)
        b.body(yaw=150*a,pitch=14*k*(1-f)-86*f,roll=9*f,chest=22*k*(1-f)-4*f,twist=20*bump(0,.34,t)); b.legs((-74*k*(1-f)-34*f,76*k*(1-f)+52*f),(6*k,92*k*(1-f)+10*f),5)
        b.arm(1,-50*bump(0,.4,t)+14*f,20*f,20+44*f,-40*k*(1-f)); b.arm(-1,-70*k*(1-f)-20*f,-34*k*(1-f),10+30*f,-86*k*(1-f)-30*f)
        for d in (1,-1): m.turn(f'Weapon{d}',pitch=80*f,roll=d*50*f)
        b.cape(0,0,-6*f); m.ground(0)
    return dict(Attack=(1.3,strike(cut,.9),0),Charge=(1.7,strike(back,.9),0),Walk=(1.,walk,1),Run=(.62,lambda m,t:walk(m,t,True),1),Death=(1.8,die,0))

def road_warden(m):
    hands(m,(1,(.43,.92,.315)),(-1,(-.43,.92,.36))); b=Bandit(m)
    def bash(m,p,s):
        # Sets his shoulder behind the shield and drives forward off the back foot.
        k=ease(0,.5,p)*(1-rush(.66,1,p)); go=rush(.66,1,p); rest=ease(.3,.95,s); on=go*(1-rest); h=ease(0,.4,p)*(1-rest)
        b.body(pitch=8*k+16*on,chest=8*k+4*on,yaw=-28*k+34*on,twist=-16*k+18*on,y=-.18*k-.13*on,z=-.2*k+.32*on); b.stand(.16*k-.24*on,-.2*k+.36*on,wide=.07*h)
        b.arm(-1,-52*k-78*on,-20*k+8*on,4,-58*k-14*on); m.turn('Weapon-1',pitch=(52+58-16)*k*.9+(78+14-20)*on,yaw=20*k-30*on); b.arm(1,34*k+12*on,14,16,-46*h); b.aim(1,h,12); b.cape(p*10,1.2,28*on)
    def throw(m,p,s):
        # Winds up like a discus thrower, lets the shield go and holds his sword out for it.
        k=ease(0,.42,p)*(1-rush(.54,.70,p)); go=rush(.54,.70,p); rest=ease(.55,.95,s); on=go*(1-rest); h=ease(0,.3,p)*(1-rest)
        b.body(yaw=62*k-50*on,twist=34*k-28*on,chest=10*k+6*on,pitch=4*k+6*on,y=-.2*k-.09*on,z=.1*on); b.stand(-.16*k-.18*on,.14*k+.3*on,wide=.08*h)
        b.arm(-1,-70*k-88*on,-62*k+34*on,-4,-46*k-4*on); m.turn('Weapon-1',pitch=20*k+92*on,roll=-60*k); gone=(p>.70 and s<.42)
        if gone: m.move('Weapon-1',y=-9)
        b.arm(1,24*k+46*on,18*h,30*h,-30*h); b.aim(1,h,-14); c=bump(.4,.62,s); m.move('Root',z=-.10*c); b.cape(p*14,1.3,34*on)
    def walk(m,t,run=False):
        b.walk(t,arms=10,heavy=1.4,run=run); a=tau*t
        for q in ('Arm-1','Grip-1','Arm1','Grip1'): m.D.pop(m.name[q],None)
        w=sin(a); b.arm(-1,-26-5*w,4,8,-30); m.turn('Weapon-1',pitch=48); b.arm(1,(-10 if not run else 20)+15*w,0,8,-34 if run else -14); b.aim(1,1,4+6*w)
    def die(m,t):
        # Goes down on one knee and holds himself up on his sword until it gives way.
        k=1-fall(.05,.26,t,.05); f=1-fall(.54,.76,t,.04); q=3*sin(t*46)*bump(.26,.56,t)
        b.body(pitch=11*k*(1-f)+q*.4,roll=-82*f,chest=23*k*(1-f)+q*.4,yaw=14*f); b.legs((-80*k*(1-f)-30*f,80*k*(1-f)+46*f),(4*k-6*f,88*k*(1-f)+20*f),6)
        b.arm(1,-58*k*(1-f)-104*f,-6*k,6,-14*k*(1-f)); m.turn('Weapon1',pitch=(172-34+72-30)*k*(1-f)+60*f+0*q); b.arm(-1,-10*k-26*f,8-30*f,22*k*(1-f)-30*f,-24*k); m.turn('Weapon-1',pitch=36*k*(1-f),yaw=0); b.cape(0,0,4); m.ground(0)
    return dict(Attack=(1.4,strike(bash),0),Charge=(1.7,strike(throw),0),Walk=(1.05,walk,1),Run=(.64,lambda m,t:walk(m,t,True),1),Death=(1.9,die,0))

def giltwatch(m):
    def wings(m,lift=0,fold=0,sweep=0,twist=0,only=None):
        for d in (1,-1):
            if only in (None,d): m.turn(f'Fan{d}',pitch=twist,yaw=d*(sweep-0*fold),roll=d*lift); m.move(f'Fan{d}',x=-d*.0*fold)
    def tick(x,n,snap=.35):
        """n clockwork steps between 0 and 1, each with a small overshoot."""
        x=min(1,max(0,x))*n; i=int(x); u=min(1,(x-i)/snap); return (i+u+.16*sin(pi*u)*(u<1))/n if x<n else 1.
    def gear(m,p,s):
        # Winds his head back tick by tick while a gear spins up, then fires it with a wingbeat.
        w=tick(p/.62,5); k=ease(0,.5,p)*(1-rush(.66,.78,p)); go=rush(.66,.78,p); rest=ease(.35,.95,s); on=go*(1-rest)
        m.turn('Mask',roll=-90*w*(1-ease(.66,.76,p)),pitch=-6*k+12*on); m.move('Root',y=.16*k-.1*on,z=-.2*k+.26*on); m.turn('Root',pitch=-13*k+15*on)
        wings(m,38*k-30*on,0,34*k-52*on,-12*k+22*on)
    def midnight(m,p,s):
        # The hour strikes: wings held like clock hands, twelve ticks of the head, then a clap.
        up=ease(0,.25,p); w=tick((p-.12)/.8,12,.45); go=rush(.92,1,p); rest=ease(.45,.95,s); k=up*(1-go); on=go*(1-rest)
        m.turn('Mask',roll=-360*w,pitch=5*on); m.move('Root',y=.42*k-.12*on,z=.18*on); m.turn('Root',pitch=-5*k+13*on)
        beat=4*sin(p*tau*12)*k
        m.turn('Fan1',roll=48*k-34*on+beat,yaw=-48*on+12*k); m.turn('Fan-1',roll=-48*k+34*on-beat,yaw=48*on-12*k)
    def walk(m,t,k=1.):
        a=tau*t; f=sin(a)
        m.move('Root',y=-.10*sin(a-1.1)*k,z=.03*cos(a)); m.turn('Root',pitch=7*k+3*cos(a),roll=2.5*sin(a*1)); wings(m,8+28*f,0,-10*cos(a),-16*cos(a)*k); m.turn('Mask',pitch=-6*k,yaw=16*(tick(bump(0,1,t),3)),roll=0)
    def die(m,t):
        # The spring goes: head whirling, wings in jerks, then he drops and rattles to a stop.
        z=ease(0,.42,t); f=1-fall(.34,.58,t,.06); r=bump(.58,.95,t)
        m.turn('Mask',roll=-720*z*(2-z)*.5-26*f,pitch=20*f,yaw=9*sin(t*80)*r); m.move('Root',y=.22*bump(0,.36,t)); m.turn('Root',pitch=10*sin(t*50)*z*(1-f)-68*f,roll=9*sin(t*37)*z*(1-f)+7*f)
        jerk=tick(t/.5,6)
        for d in (1,-1): m.turn(f'Fan{d}',roll=d*(44*sin(jerk*13+d)*(1-f)-16*f+4*sin(t*90)*r),yaw=d*(-20*f),pitch=-14*f)
        m.ground(0,ease(.36,.6,t))
    return dict(Attack=(1.5,strike(gear),0),Charge=(1.9,strike(midnight),0),Walk=(.95,walk,1),Run=(.6,lambda m,t:walk(m,t,1.6),1),Death=(1.9,die,0))

def gloomfang(m):
    P=[(d,i,m.sole(f'Shin{d}_{i}')) for d in (1,-1) for i in (0,1)]
    def feet(m,front=(0,0),back=(0,0),wide=0):
        for d,i,q in P: y,z=(back if i else front); m.leg(f'Thigh{d}_{i}',f'Shin{d}_{i}',q,x=d*wide,y=y,z=z)
    def maul(m,p,s):
        # Flattens himself, hackles up, then clears the whole distance in one bound.
        k=ease(0,.5,p)*(1-ease(.6,.72,p)); air=bump(.62,1.04,p) if s<=0 else 0.; go=ease(.62,1,p); hit=1-ease(0,.3,s); rest=ease(.3,.95,s)
        m.move('Root',y=-.24*k+.42*air-.08*go*hit,z=-.22*k); m.turn('Root',pitch=7*k-20*bump(.6,.85,p)+15*ease(.84,1,p)*hit); m.turn('Neck',pitch=17*k-18*air+12*go*hit,yaw=7*sin(p*13)*k); m.turn('Skull',pitch=-20*k-10*air+16*go*hit)
        m.turn('Jaw',pitch=14*k+46*ease(.64,.86,p)*(1-ease(.96,1,p))+6*go*hit); m.turn('Tail',pitch=16*k+30*air,yaw=12*sin(p*40)*k)
        feet(m,(.34*air,.30*air),(.26*air,-.34*air),.05*k)
    def rift(m,p,s):
        # Sits back and howls at a violet moon, then runs clean through his prey.
        h=ease(0,.26,p)*(1-ease(.6,.70,p)); c=ease(.6,.70,p)*(1-ease(.74,.8,p)); run=ease(.74,.8,p)*(1-ease(.1,.25,s)); q=6*sin(p*90)*h*ease(.2,.3,p)
        m.move('Root',y=-.03*h-.2*c+.05*run,z=-.08*h-.12*c); m.turn('Root',pitch=-17*h+7*c+4*run); m.turn('Neck',pitch=-36*h+18*c+12*run); m.turn('Skull',pitch=-28*h+q*.4-12*c); m.turn('Jaw',pitch=30*h+q+34*run); m.turn('Tail',pitch=-14*h+30*run)
        g=p*30; feet(m,(.10*h*0+.2*run*max(0,sin(g)),.28*run*cos(g)),(.2*run*max(0,sin(g+2.4)),.28*run*cos(g+2.4)),.04*c)
    def walk(m,t,k=1.):
        a=tau*t; run=k>1; dt,du=(.55,.42) if run else (1.,.62); far=m.stride(dt,du,2.8 if run else 1.1)*(.62 if run else .92)
        for d,i,q in P:
            ph=((0 if i else .5)+(.08 if d>0 else 0)) if run else (i*.25+(.5 if d>0 else 0))
            f,up=step(t+ph,du); m.leg(f'Thigh{d}_{i}',f'Shin{d}_{i}',q,z=far*f,y=(.24 if run else .15)*up)
        # A stalking slouch: shoulders rolling, head low and level; a gallop when he runs.
        m.move('Root',y=-.06*1+(.07*sin(a+.5) if run else .02*sin(2*a))); m.turn('Root',pitch=7*sin(a+1.6) if run else 1.5*sin(2*a),yaw=0 if run else 4*sin(a),roll=0 if run else 3*sin(a+.7))
        m.turn('Neck',pitch=13-(7*sin(a+1.2) if run else 2*sin(2*a+.5)),yaw=0 if run else -5*sin(a-.4)); m.turn('Skull',pitch=-9+3*sin(2*a),yaw=0 if run else -2*sin(a)); m.turn('Jaw',pitch=(16 if run else 5)+3*sin(2*a)); m.turn('Tail',yaw=13*sin(a-.6),pitch=(18 if run else -4)+4*sin(2*a))
    def die(m,t):
        # Rears off the blow with a yelp, legs fold, and he slides onto his flank.
        r=bump(0,.3,t); f=1-fall(.24,.5,t,.05)
        m.move('Root',y=.12*r); m.turn('Root',pitch=-20*r,roll=86*f,yaw=-16*f); m.turn('Neck',pitch=-30*r+4*f,yaw=14*f,roll=6*f); m.turn('Skull',pitch=-14*r-8*f); m.turn('Jaw',pitch=34*r+13*f+6*bump(.6,.86,t)); m.turn('Tail',yaw=-26*f,pitch=20*r+8*bump(.5,.9,t))
        for d,i,q in P:
            j=ease(.18,.6,t); w=5*sin(t*56+i*2+d)*bump(.45,.8,t); m.turn(f'Thigh{d}_{i}',pitch=(-34*r if i==0 else 10*r)+(-20 if i==0 else 24)*j+w,roll=-7*j*(d>0)); m.turn(f'Shin{d}_{i}',pitch=(40 if i==0 else -30)*r+(26 if i==0 else -16)*j+w)
        m.ground(0)
    return dict(Attack=(1.5,strike(maul),0),Charge=(1.8,strike(rift),0),Walk=(1.,walk,1),Run=(.55,lambda m,t:walk(m,t,1.6),1),Death=(1.8,die,0))
MOVES=dict(giltwatch=giltwatch,gloomfang=gloomfang,road_breaker=road_breaker,road_bowyer=road_bowyer,road_hexer=road_hexer,road_knife=road_knife,road_warden=road_warden)
