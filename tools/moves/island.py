from math import sin,cos,pi,tau
from .rig import ease,rush,bump,fall,step,strike
from .gait import scuttle,curl,pegs,wave,bend

def spire_drake(m):
    L=[('Leg1-1',1,0.),('Leg-11',-1,.08),('Leg-1-1',-1,.5),('Leg11',1,.58)]; F=('Leg1-1','Leg-1-1')
    def bite(m,p,s):
        # Digs in, tail up like a scorpion, and drives his horns and jaws through.
        k=ease(0,.52,p)*(1-rush(.66,1,p)); go=rush(.66,1,p); rest=ease(.3,.95,s); on=go*(1-rest)
        m.move('Root',y=-.12*k+.04*on,z=-.3*k+.42*on); m.turn('Root',pitch=9*k-6*on,roll=1.6*sin(p*70)*k); m.turn('Head',pitch=17*k-19*on,yaw=-15*k+9*on,roll=-9*k+10*on); m.turn('Jaw',pitch=38*ease(.1,.6,p)*(1-ease(.92,1,p))+6*on)
        for n,d,_ in L: m.turn(n,pitch=(17*k-24*on)-(9*k-6*on),roll=d*5*k); m.move(n,y=.03*k)
        m.turn('Tail',pitch=42*k-20*on,yaw=15*sin(p*16)*k)
    def quake(m,p,s):
        # Rears, stamps, and the crystal he grew from answers in a row.
        up=ease(0,.4,p); d_=rush(.46,.62,p,3); rest=ease(.45,.95,s); k=up*(1-d_); on=d_*(1-rest)
        m.move('Root',y=.42*k-.14*on+.05*bump(.62,.76,p),z=-.26*k+.08*on); m.turn('Root',pitch=-34*k+7*on); m.turn('Head',pitch=-9*k+16*on-20*ease(.66,.9,p)*on); m.turn('Jaw',pitch=26*k+30*ease(.64,.85,p)*on)
        for n,d,_ in L:
            if n in F: m.turn(n,pitch=-30*k+9*sin(p*36+d)*k-7*on,roll=d*(8*k+12*on))
            else: m.turn(n,pitch=34*k-7*on,roll=d*7*on); m.move(n,y=-.02*k)
        m.turn('Tail',pitch=16*k+44*on,yaw=12*sin(p*22))
    def walk(m,t,k=1.):
        a=tau*t; run=k>1; dt,du=(.65,.46) if run else (1.1,.62); pegs(m,t,L,dt,du,.84,2.8 if run else 1.1,.18,.7 if run else 1.)
        m.move('Root',y=.04*k*sin(2*a+.5)); m.turn('Root',roll=4*sin(a),yaw=5*cos(a),pitch=2*k*sin(2*a)); m.turn('Head',yaw=-7*cos(a-.4),pitch=5*sin(2*a+.7),roll=-4*sin(a)); m.turn('Jaw',pitch=5+4*sin(2*a+1)); m.turn('Tail',yaw=19*sin(a-.7),pitch=6+5*sin(2*a))
    def die(m,t):
        # Shakes his head, his knees go, and he topples onto his flank like a felled stone.
        w=bump(0,.34,t); k=ease(.1,.32,t); f=1-fall(.32,.56,t,.05)
        m.turn('Root',pitch=11*k*(1-f),roll=5*sin(t*26)*w-88*f,yaw=9*f); m.turn('Head',yaw=22*sin(t*32)*w-12*f,pitch=-12*w+10*k*(1-f)+6*f,roll=-14*f); m.turn('Jaw',pitch=26*w+15*f)
        for n,d,_ in L: q=n in F; m.turn(n,pitch=(-30 if q else 26)*k+7*sin(t*50+d+q)*bump(.5,.85,t),roll=d*7*k)
        m.turn('Tail',yaw=24*sin(t*14)*(1-ease(.5,.9,t))-12*f,pitch=26*w-8*f); m.ground(0)
    return dict(Attack=(1.4,strike(bite),0),Charge=(1.7,strike(quake),0),Walk=(1.1,walk,1),Run=(.65,lambda m,t:walk(m,t,1.5),1),Death=(1.8,die,0))

def tideclaw(m):
    L=[(f'Leg{d}{i}',d,(i%2)*.5+(.5 if d>0 else 0)) for d in (1,-1) for i in range(3)]
    def arm(m,d,pitch=0,yaw=0,roll=0,cp=0,cy=0): m.turn(f'Arm{d}',pitch,d*yaw,d*roll); m.turn(f'Pincer{d}',cp,d*cy)
    def hook(m,p,s):
        # A boxer's hook: the guard claw stays up while the other comes round.
        k=ease(0,.5,p)*(1-rush(.64,1,p)); go=rush(.64,1,p); rest=ease(.28,.95,s); on=go*(1-rest); h=ease(0,.35,p)*(1-rest)
        m.move('Root',y=-.1*k+.1*on,z=-.18*k+.34*on,x=.08*k); m.turn('Root',yaw=-32*k+36*on,roll=8*k-9*on,pitch=-4*k+6*on)
        arm(m,-1,-14*k-6*on,62*k-48*on,14*k+10*on,-10*k,40*k-44*on); arm(m,1,-26*h,-24*h,8*h,-22*h,-20*h)
        for n,d,ph in L: m.turn(n,yaw=(22*k-24*on),roll=d*(5*k-4*on))
    def surge(m,p,s):
        # Scoops both claws up from behind him as if lifting the sea, and brings it down.
        low=ease(0,.24,p)*(1-ease(.3,.5,p)); up=ease(.28,.56,p)*(1-rush(.8,1,p,3)); on=rush(.8,1,p,3)*(1-ease(.35,.95,s))
        m.move('Root',y=-.16*low+.4*up-.24*on,z=-.2*low-.26*up+.3*on); m.turn('Root',pitch=14*low-27*up+19*on,roll=2*sin(p*70)*up)
        for d in (1,-1): arm(m,d,26*low-74*up+8*on,34*low+6*up-14*on,10*low+20*up,12*low-30*up+16*on,24*low-8*up)
        for n,d,ph in L: i=int(n[-1]); m.turn(n,yaw=d*(10*low if i else 24*up),roll=d*(9*low-(-20 if i==0 else 15)*up+7*on))
    def walk(m,t,k=1.):
        a=tau*t
        # Crabs go sideways: he quarters across the way he is heading, claws swaying.
        m.move('Root',y=.04*k*abs(sin(a))*1.4,x=.09*sin(a)); m.turn('Root',yaw=17*sin(a),roll=4*sin(a+.7),pitch=2*sin(2*a)); scuttle(m,t,L,19*k,16*k)
        for d in (1,-1): arm(m,d,-8-9*sin(2*a+d),6*sin(a),4,-6-6*sin(2*a+d-.6),8*sin(2*a+d))
    def die(m,t):
        # Tries to put his guard up once more; it is too heavy, and he settles around it.
        u=bump(0,.42,t); f=1-fall(.3,.52,t,.06)
        m.turn('Root',pitch=-13*u+9*f,roll=6*sin(t*28)*u-13*f,yaw=9*f); m.move('Root',y=.1*u)
        for d,x in ((1,.26),(-1,.36)): j=1-fall(x,x+.22,t,.1); arm(m,d,-52*u*(1-j)+15*j,14*u+26*j,16*u,-26*u*(1-j)+10*j,-16*j)
        for i,(n,d,ph) in enumerate(L): m.turn(n,roll=d*(50*ease(.24+.03*(i%3),.5,t)+3*sin(t*60+i)*bump(.5,.8,t)),yaw=d*(14 if i%3==0 else -16*(i%3-1))*f)
        m.ground(0,ease(.26,.4,t))
    return dict(Attack=(1.4,strike(hook),0),Charge=(1.7,strike(surge),0),Walk=(1.,walk,1),Run=(.62,lambda m,t:walk(m,t,1.35),1),Death=(1.7,die,0))

def ice_queen(m):
    def arm(m,q,pitch=0,yaw=0,roll=0,ep=0,ey=0,palm=0):
        d=1 if q=='L' else -1; m.turn('Arm.'+q,pitch,d*yaw,d*roll); m.turn('Sleeve.'+q,ep,d*ey); m.turn('Palm.'+q,palm); m.turn('Drape.'+q,pitch=-.4*(pitch+ep))
    def cloth(m,a,blow=0,k=1.):
        for i,q in enumerate('LR'): m.turn('Train.'+q,pitch=blow+3*k*sin(a+i),roll=(1 if i==0 else -1)*(3+3*k*sin(a*.8+i))); m.turn('Shards.'+q,yaw=14*k*sin(a*.7+i),roll=8*k*sin(a+i))
        m.turn('Mane',pitch=.5*blow+4*k*sin(a-.6))
    def lances(m,p,s):
        # A single backhand sweep; the lances leave from her fingers in order.
        k=ease(0,.46,p)*(1-rush(.54,.74,p)); go=rush(.54,.74,p); rest=ease(.2,.56,s); on=go*(1-rest)
        m.move('Grace',y=.12*k,z=-.1*k+.14*on); m.turn('Grace',yaw=22*k-20*on); m.turn('Torso',yaw=20*k-22*on,pitch=-5*k+7*on); m.turn('Head',yaw=-34*k+34*on,pitch=4*k-5*on)
        arm(m,'R',-24*k-30*on,-86*k+26*on,16*k+4*on,-20*k,-50*k+16*on,14*k-26*on); arm(m,'L',14*k+18*on,-8*k,-22*k+6*on,-16*k); m.turn('Diadem',yaw=0); cloth(m,p*11+s*10,-7*k+13*on)
    def cage(m,p,s):
        # Raises winter in both hands and slowly closes them; the last inch is a snap.
        up=ease(0,.38,p)*(1-ease(.5,.9,p)*.55-.45*rush(.88,1,p)); shut=ease(.45,.9,p)*.6+.4*rush(.88,1,p); rest=ease(.24,.56,s); on=shut*(1-rest); sh=ease(.5,.9,p)*(1-rush(.95,1,p))
        m.move('Grace',y=.32*max(up,.7*ease(.1,.4,p))*(1-rest)*(1-.5*rush(.9,1,p))); m.turn('Torso',pitch=-11*up+11*on); m.turn('Head',pitch=-9*up+8*on)
        for q in 'LR': arm(m,q,-62*up-54*on+1.2*sin(p*150)*sh,(26*up-34*on),30*up,-28*up-24*on,-30*on,-22*up+36*on)
        m.turn('Diadem',yaw=360*ease(0,1,p)); cloth(m,p*14+s*10,-5*up+9*on,1.5); m.turn('Seal',yaw=180*ease(0,1,p))
    def walk(m,t,k=1.):
        a=tau*t
        # Glides without a step, gown and hair a beat behind her.
        m.move('Grace',y=.07*sin(a),x=.05*sin(a+.8)); m.turn('Grace',pitch=5*k,roll=2.5*sin(a+.8),yaw=4*sin(a)); m.turn('Torso',yaw=-5*sin(a-.4),pitch=2+1.5*sin(a)); m.turn('Head',yaw=4*sin(a-.8),pitch=-5*k)
        for q in 'LR': d=1 if q=='L' else -1; arm(m,q,10*k+7*sin(a+d*.6),0,-9+4*sin(a),-8+6*sin(a+d*.6-.6),0,8*sin(a-1))
        cloth(m,a,13*k,1.6); m.turn('Diadem',yaw=360*t); m.turn('Seal',yaw=-60*sin(a)*0+0)
    def die(m,t):
        # Reaches for her crown, sinks through her own gown, and bows until she is still.
        r=ease(0,.24,t)*(1-ease(.36,.5,t)); f=ease(.22,.6,t); b=ease(.5,.82,t)
        m.move('Grace',y=.14*r-1.35*f*f*(3-2*f)); m.turn('Grace',pitch=5*b,roll=2*sin(t*46)*r); m.turn('Torso',pitch=-13*r+27*b,yaw=8*b); m.turn('Head',pitch=-22*r+24*b,roll=13*b)
        arm(m,'R',-120*r-20*b,-20*r,20*r-30*b,-50*r-10*b,0,-20*b); arm(m,'L',-26*r-34*b,10*r,-30*b,-20*r-10*b,0,-20*b)
        g=1-fall(.4,.66,t,.08)
        for q in 'LR': d=1 if q=='L' else -1; m.move('Shards.'+q,y=-2.0*g,x=d*.2*g); m.turn('Shards.'+q,roll=d*50*g); m.turn('Train.'+q,roll=d*20*f,pitch=8*f)
        m.move('Diadem',y=-.1*b,z=.3*b); m.turn('Diadem',pitch=34*b); m.turn('Mane',pitch=-12*b)
    return dict(Attack=(1.3,strike(lances,.56),0),Charge=(1.4,strike(cage,.56),0),Walk=(1.8,walk,1),Run=(1.05,lambda m,t:walk(m,t,1.9),1),Death=(2.,die,0))
MOVES=dict(spire_drake=spire_drake,tideclaw=tideclaw,ice_queen=ice_queen)
