from math import sin,cos,pi,tau,atan2,degrees
from .rig import ease,rush,bump,fall,step,strike
from .gait import wave,bend

def khepra(m):
    def arm(m,d,pitch=0,yaw=0,roll=0,ep=0,ey=0,wrist=0):
        m.turn(f'Arm{d}',pitch,d*yaw,d*roll); m.turn(f'Forearm{d}',ep,d*ey); m.turn(f'Claws{d}',wrist)
    def cloth(m,a,k=1.):
        m.turn('Tabard',pitch=-5*k+4*sin(a))
        for d in (1,-1): m.turn(f'Sash{d}',pitch=6*k*sin(a+d),roll=d*(5+4*k*sin(a*.7+d))); m.turn(f'Linen{d}',pitch=9*k*sin(a*1.2+d))
    def lash(m,p,s):
        # Draws the right arm back across himself and cracks a bandage like a whip.
        k=ease(0,.52,p)*(1-rush(.6,.8,p)); go=rush(.6,.8,p); rest=ease(.35,.95,s); on=go*(1-rest)
        m.move('Hover',y=.1*k-.05*on,z=-.18*k+.3*on); m.turn('Hover',yaw=-30*k+24*on,pitch=-6*k+11*on)
        m.turn('Chest',yaw=-20*k+18*on,pitch=-7*k+6*on); m.turn('Skull',yaw=42*k-34*on,pitch=6*k-10*on)
        arm(m,-1,-120*k-82*on,30*k-8*on,-16*k,-50*k-6*on,0,30*k-24*on)
        arm(m,1,-24*k+22*on,14*k+10*on,16*k+12*on,-46*k-20*on); cloth(m,p*12+s*12,1+2*on)
    def entomb(m,p,s):
        # Crosses his arms like a dead king, throws them open, then claps them shut.
        x=ease(0,.3,p); o=ease(.38,.62,p); c=rush(.76,1,p,4); rest=ease(.4,.95,s)
        a,b,on=x*(1-o),o*(1-c),c*(1-rest)
        m.move('Hover',y=.34*max(x,o)*(1-.5*c)*(1-rest)); m.turn('Hover',pitch=-7*b+8*on); m.turn('Chest',pitch=6*a-15*b+9*on); m.turn('Skull',pitch=14*a-20*b+8*on)
        for d in (1,-1): arm(m,d,-46*a-62*b-84*on,-42*a+44*b-8*on,-4*a+40*b-6*on,-86*a-22*b-14*on,-46*a+8*b-16*on,16*b-20*on)
        cloth(m,p*16+s*16,1+2.4*b)
    def walk(m,t,k=1.):
        a=tau*t
        # Drifts with one shoulder leading, arms dangling behind the beat.
        m.move('Hover',y=.06*sin(2*a),x=.04*sin(a)); m.turn('Hover',pitch=8*k,yaw=6*sin(a),roll=3*sin(a+.6))
        m.turn('Chest',yaw=-5*sin(a-.5),pitch=3+2*sin(2*a)); m.turn('Skull',yaw=5*sin(a-.9),pitch=-6*k,roll=5*sin(a))
        for d in (1,-1): arm(m,d,-20-15*sin(a+d*.8),4,5+3*sin(a+d),-32-12*sin(a+d*.8-.7),0,14+8*sin(a-1))
        cloth(m,2*a,1.6*k)
    def die(m,t):
        # Seizes, reaches up, then his bindings give out from the bottom.
        r=ease(0,.2,t)*(1-ease(.3,.46,t)); f=1-fall(.3,.56,t,.05); b=1-fall(.42,.72,t,.06)
        m.move('Hover',y=.22*r-.55*f); m.turn('Hover',pitch=-10*r-20*f*(1-b)+80*b,roll=4*sin(t*60)*r+7*b); m.turn('Chest',pitch=-16*r+34*f*(1-b)+7*b,yaw=10*b); m.turn('Skull',pitch=-26*r+30*f*(1-b)-12*b,roll=24*b)
        arm(m,1,-150*r-20*f+30*b,10,18*r,-30*r-24*b); arm(m,-1,-118*r-16*f-20*b,18,24*r+10*b,-50*r-10*b)
        cloth(m,t*26,1+2*r); m.turn('Tabard',pitch=-30*f*(1-b)); m.ground(0,ease(.34,.58,t))
    return dict(Attack=(1.5,strike(lash),0),Charge=(1.7,strike(entomb),0),Walk=(1.5,walk,1),Run=(1.,lambda m,t:walk(m,t,1.8),1),Death=(1.9,die,0))

def siltmaw(m):
    N=[f'Ring{i}' for i in range(12)]
    def mouth(m,open): m.turn('Jaw',pitch=34*open); m.turn('Pincer1',yaw=30*open); m.turn('Pincer-1',yaw=-30*open)
    def bite(m,p,s):
        k=ease(0,.55,p)*(1-rush(.7,1,p)); go=rush(.7,1,p); rest=ease(.3,.95,s); on=go*(1-rest)
        m.move('Burrow',y=.16*k-.02*on,z=-.5*k+.55*on); m.turn('Burrow',pitch=-20*k+10*on)
        m.turn('Ring0',pitch=-16*k+6*on,yaw=9*sin(p*11)*k); m.turn('Skull',pitch=22*k-10*on,yaw=6*sin(p*11-1)*k)
        mouth(m,ease(.1,.6,p)*(1-ease(.94,1,p))+.35*bump(.05,.35,s)); wave(m,N[1:],p*14,yaw=7*(k+.3),lag=.6)
    def breach(m,p,s):
        # Dives, runs under the sand, and comes up mouth first where the victim stands.
        dive=ease(.06,.36,p); rise=rush(.86,1,p,2.); down=ease(.3,.58,s); home=ease(.64,.95,s)
        if s<=0:
            m.move('Burrow',y=.25*bump(0,.2,p)-3.2*dive+(3.5)*rise,z=.4*dive*(1-ease(.4,.5,p))); m.turn('Burrow',pitch=-24*bump(0,.2,p)+66*dive*(1-ease(.42,.5,p))-82*ease(.42,.5,p),roll=200*rise)
            mouth(m,ease(.5,.8,p)*(1-.0))
        elif down<1:
            m.move('Burrow',y=.3+.35*bump(0,.3,s)-3.6*down); m.turn('Burrow',pitch=-82,roll=200+160*ease(0,.5,s)); mouth(m,1-ease(0,.08,s)+.0)
        else: m.move('Burrow',y=-3.*(1-home)); m.turn('Burrow',pitch=-34*bump(.62,.97,s)); mouth(m,.5*bump(.7,.95,s))
        away=ease(.36,.42,p)*(1-ease(.6,.64,s)); last=0. # A straight spear while he is under the ground.
        for a,b in zip(N[1:],N[2:]):
            q=m.P[m.name[b]]-m.P[m.name[a]]; way=degrees(atan2(-q[0],-q[2])); m.turn(a,yaw=-(way-last)*away); last=way
        wave(m,N[1:],s*26,yaw=5*away,lag=.8)
    def walk(m,t,k=1.):
        a=tau*t
        m.move('Burrow',y=.05*sin(2*a),x=.09*sin(a)); m.turn('Burrow',yaw=8*k*sin(a+.7),roll=3*sin(a))
        m.turn('Ring0',yaw=-7*sin(a),pitch=4*sin(2*a)); m.turn('Skull',yaw=-9*k*sin(a-.3),pitch=-4*sin(2*a)); mouth(m,.22+.16*sin(2*a))
        wave(m,N[1:],a-.6,yaw=8.5*k,lag=.72); wave(m,N[1:],2*a,pitch=2.6*k,lag=.9)
    def die(m,t):
        # Rears up thrashing, then crashes over onto his side.
        r=ease(0,.22,t)*(1-ease(.3,.48,t)); f=1-fall(.3,.52,t,.05)
        m.turn('Burrow',pitch=-44*r,roll=26*f,yaw=14*sin(t*30)*r); m.turn('Ring0',pitch=-20*r,yaw=22*f); m.turn('Skull',yaw=18*sin(t*40)*r+16*f,pitch=-10*r+12*f)
        mouth(m,.9*r+.55*f+.2*bump(.7,.9,t)); wave(m,N[1:],t*30,yaw=9*(r+.5*bump(.4,.8,t)),lag=.8); bend(m,N[2:9],yaw=-46*f); m.ground(0,ease(.24,.4,t))
    return dict(Attack=(1.5,strike(bite),0),Charge=(1.9,strike(breach),0),Walk=(1.2,walk,1),Run=(.8,lambda m,t:walk(m,t,1.5),1),Death=(1.9,die,0))

def pyre_herald(m):
    def arm(m,d,pitch=0,yaw=0,roll=0,w=0,wy=0): m.turn(f'Arm{d}',pitch,d*yaw,d*roll); m.turn(f'Wrist{d}',w,d*wy)
    def cloth(m,a,k=1.):
        for d in (1,-1): m.turn(f'Banner{d}',pitch=8*k*sin(a+d),roll=5*k*sin(a*.7+d))
    def hurl(m,p,s):
        # Pulls a coal out of his own furnace and lobs it overhand.
        dig=bump(0,.42,p); k=ease(.3,.58,p)*(1-rush(.62,.76,p)); go=rush(.62,.76,p); rest=ease(.3,.95,s); on=go*(1-ease(.9,1,p)*0)*(1-rest)
        m.move('Root',y=.06*k-.08*on,z=-.2*k+.3*on); m.turn('Root',yaw=-20*k+18*on,pitch=-5*k+9*on)
        m.turn('Chest',pitch=8*dig-13*k+14*on,yaw=-14*k+16*on); m.turn('Skull',pitch=16*dig-4*k-10*on,yaw=24*k-22*on)
        arm(m,-1,-34*dig-158*k-56*on,-22*dig-6*k-10*on,14*k,-72*dig-32*k-16*on,-40*dig)
        arm(m,1,-24*k+20*on,8*k,18*k+8*on,-32*k-20*on); m.turn('Furnace',roll=200*ease(0,.6,p)); m.turn('Shards',yaw=260*ease(0,1,p)); cloth(m,p*14+s*12,1+2*on)
    def meteor(m,p,s):
        # Calls it down with both arms to the sky, then beats the air with his fists.
        up=ease(0,.4,p); d_=rush(.72,.9,p,3); rest=ease(.4,.95,s); k=up*(1-d_); on=d_*(1-rest)
        m.move('Root',y=.36*k-.26*on,z=.14*on); m.turn('Root',pitch=-4*k+8*on); m.turn('Chest',pitch=-17*k+20*on); m.turn('Skull',pitch=-26*k+6*on,yaw=6*sin(p*30)*k)
        for d in (1,-1): arm(m,d,-158*k-40*on,16*k-8*on,24*k+3*on+3*sin(p*50+d)*k,-18*k-26*on,-10*k)
        m.turn('Furnace',roll=720*rush(0,1,p,2)); m.turn('Shards',yaw=540*ease(0,1,p)); m.move('Shards',y=.3*k); cloth(m,p*22,1+2.4*k)
    def walk(m,t,k=1.):
        a=tau*t
        m.move('Root',y=.08*sin(2*a)); m.turn('Root',pitch=6*k,roll=4*sin(a),yaw=5*sin(a+.5)); m.turn('Chest',roll=-3*sin(a-.5),yaw=-6*sin(a),pitch=3+3*sin(2*a))
        m.turn('Skull',pitch=-6*k,roll=-4*sin(a-.7)); m.turn('Furnace',roll=360*t); m.turn('Shards',yaw=360*t)
        for d in (1,-1): arm(m,d,-14*k-15*sin(a+(pi if d>0 else 0)),4,7+3*sin(2*a),-22-10*sin(a+(pi if d>0 else 0)-.6))
        cloth(m,2*a,1.5*k)
    def die(m,t):
        # The furnace chokes: he clutches it, drops to the ground and burns out bowed.
        c=ease(0,.26,t); f=1-fall(.34,.62,t,.05); b=ease(.55,.85,t)
        m.move('Root',y=.16*bump(0,.3,t)-1.0*f); m.turn('Root',pitch=5*sin(t*50)*c*(1-f)+10*b,roll=5*b); m.turn('Chest',pitch=20*c+22*f+10*b); m.turn('Skull',pitch=22*c+12*f,yaw=16*sin(t*34)*c*(1-f),roll=16*b)
        for d in (1,-1): arm(m,d,-40*c*(1-b)-4*b,-24*c*(1-b)+10*b,2+12*b,-84*c*(1-b)-14*b,-46*c*(1-b))
        m.turn('Furnace',roll=500*ease(0,.6,t)); m.move('Shards',y=-.3*f); m.turn('Shards',yaw=120*f)
        for d in (1,-1): m.turn(f'Banner{d}',pitch=34*b)
        m.ground(0,ease(.42,.62,t))
    return dict(Attack=(1.6,strike(hurl),0),Charge=(1.8,strike(meteor),0),Walk=(1.4,walk,1),Run=(.87,lambda m,t:walk(m,t,1.8),1),Death=(1.9,die,0))

def slagback(m):
    L=[(f'Leg{i}{q}',1 if q=='L' else -1,i,(i%2)*.5+(.5 if q=='L' else 0)) for i in range(3) for q in 'LR']
    def bite(m,p,s):
        # Swings his head low to one side and hooks it up through the victim.
        k=ease(0,.5,p)*(1-rush(.66,1,p)); go=rush(.66,1,p); rest=ease(.3,.95,s); on=go*(1-rest)
        m.move('Root',y=-.12*k+.06*on,z=-.26*k+.34*on); m.turn('Root',pitch=5*k-7*on,yaw=-12*k+9*on,roll=5*k-6*on)
        m.turn('Skull',yaw=-32*k+20*on,pitch=20*k-22*on,roll=-16*k+20*on); m.turn('Jaw',pitch=34*ease(.1,.6,p)*(1-ease(.93,1,p))*(1-0)+8*on)
        for n,d,i,_ in L: m.turn(n,pitch=(14*k-19*on)*(1 if i else .6)-(5*k-7*on),yaw=12*k-9*on,roll=-(5*k-6*on)*.8)
        m.turn('Tail',yaw=26*k-24*on,pitch=-8*k)
    def stomp(m,p,s):
        # Heaves his front half up and drops it; the ground answers.
        up=ease(0,.46,p); d_=rush(.52,.68,p,3); rest=ease(.4,.95,s); k=up*(1-d_); on=d_*(1-rest); jolt=bump(.68,.8,p)
        m.move('Root',y=.62*k-.2*on+.07*jolt,z=-.3*k+.1*on); m.turn('Root',pitch=-31*k+5*on)
        for n,d,i,_ in L:
            if i==0: m.turn(n,pitch=-26*k+0*on+8*sin(p*40+d)*k,roll=d*(12*k+14*on))
            else: m.turn(n,pitch=31*k-5*on,roll=d*9*on); m.move(n,y=-.1*k*(i==1))
        m.turn('Skull',pitch=-14*k+20*on*(1-ease(.75,1,p))-16*on*ease(.75,1,p)); m.turn('Jaw',pitch=26*k+30*on*ease(.72,.86,p)); m.turn('Tail',pitch=30*k-12*on,yaw=12*sin(p*16))
    def walk(m,t,k=1.):
        from math import degrees,asin
        a=tau*t; run=k>1; dt=.8 if run else 1.3; du=.5 if run else .62; w=degrees(asin(min(.6,m.stride(dt,du,2.8 if run else 1.1)/1.05)))
        m.move('Root',y=.05*k*sin(2*a+.4)); m.turn('Root',roll=4.5*sin(a),yaw=4*cos(a),pitch=2*sin(2*a))
        for n,d,i,ph in L:
            f,up=step(t+ph,du); m.turn(n,pitch=-w*f,roll=d*9*up); m.move(n,y=.24*up)
        m.turn('Skull',yaw=-7*cos(a-.4),pitch=5*sin(2*a+.6),roll=-4*sin(a)); m.turn('Jaw',pitch=5+4*sin(2*a+1)); m.turn('Tail',yaw=16*sin(a-.8),pitch=4*sin(2*a))
    def die(m,t):
        # Tries to rear, comes down on his chin, and his legs slide out flat.
        r=bump(0,.32,t); f=1-fall(.22,.44,t,.07); b=1-fall(.36,.6,t,.05)
        m.turn('Root',pitch=-17*r+9*f*(1-b),roll=-8*b); m.move('Root',y=.24*r)
        for n,d,i,_ in L: g=f if i==0 else b; m.turn(n,pitch=(-52 if i==0 else 30 if i==2 else 8)*g,roll=d*(16+16*(i>0))*g)
        m.turn('Skull',pitch=-24*r+4*f,yaw=13*b,roll=14*b); m.turn('Jaw',pitch=30*r+13*b); m.turn('Tail',pitch=24*r-6*b,yaw=30*b); m.ground(0,ease(.2,.36,t))
    return dict(Attack=(1.4,strike(bite),0),Charge=(1.7,strike(stomp),0),Walk=(1.3,walk,1),Run=(.8,lambda m,t:walk(m,t,1.5),1),Death=(1.8,die,0))
MOVES=dict(khepra=khepra,siltmaw=siltmaw,pyre_herald=pyre_herald,slagback=slagback)
